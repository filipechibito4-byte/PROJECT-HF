import json
import secrets
import uuid
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .config import (
    FRONTEND_ORIGIN, STORAGE_DIR, GENERATION_MODE, GENERATION_ROUTING,
    LOCAL_COMFYUI_URL, REMOTE_COMFYUI_URL, COMFYUI_WORKFLOW_DIR,
)
from .db import connect, init_db
from .providers import wan22
from .providers.router import HybridRouter, ProviderUnavailable

app = FastAPI(title="PROJECT HF API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"],
)
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
(STORAGE_DIR / "videos").mkdir(parents=True, exist_ok=True)
(STORAGE_DIR / "images").mkdir(parents=True, exist_ok=True)
app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")
router = HybridRouter(GENERATION_MODE, GENERATION_ROUTING, LOCAL_COMFYUI_URL, REMOTE_COMFYUI_URL, COMFYUI_WORKFLOW_DIR)

VIDEO_EXTENSIONS = (".mp4", ".webm", ".mkv", ".mov")


@app.on_event("startup")
def startup():
    init_db()
    with connect() as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(generations)").fetchall()}
        if "provider" not in columns:
            db.execute("ALTER TABLE generations ADD COLUMN provider TEXT")
        if "provider_job_id" not in columns:
            db.execute("ALTER TABLE generations ADD COLUMN provider_job_id TEXT")
        if "output_image" not in columns:
            db.execute("ALTER TABLE generations ADD COLUMN output_image TEXT")
        if "output_video" not in columns:
            db.execute("ALTER TABLE generations ADD COLUMN output_video TEXT")


class GenerateImage(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    negative_prompt: str = Field(default="blurry, low quality, distorted, watermark, text", max_length=2000)
    model: str = "sd15_text_to_image"
    width: int = Field(default=512, ge=256, le=768)
    height: int = Field(default=512, ge=256, le=768)
    steps: int = Field(default=20, ge=1, le=40)
    cfg: float = Field(default=7.0, ge=1, le=15)
    seed: int | None = None


class Generate(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    model: str = "wan2_2_ti2v_5b"
    mode: str = Field(default="text_to_video", pattern="^(text_to_video|image_to_video)$")
    duration: int = Field(default=5, ge=1, le=30)
    resolution: str = Field(default="720p", pattern="^(480p|720p|1080p)$")
    aspect_ratio: str = Field(default="16:9", pattern="^(16:9|9:16|1:1|4:3|3:4|21:9)$")
    seed: int | None = None


@app.get("/api/health")
async def health():
    providers = await router.health()
    return {
        "status": "ok", "architecture": "hybrid", "generation_mode": GENERATION_MODE,
        "routing": GENERATION_ROUTING, "providers": providers,
        "local_online": any(p["online"] and p["id"] == "comfyui_local" for p in providers),
        "remote_online": any(p["online"] and p["id"] == "comfyui_remote" for p in providers),
    }


@app.get("/api/providers")
async def get_providers():
    return {"providers": await router.health(), "mode": GENERATION_MODE, "routing": GENERATION_ROUTING}


@app.get("/api/models")
def models():
    return {"models": [
        {"id": "sd15_text_to_image", "name": "Stable Diffusion 1.5", "kind": "open_weight", "active": True, "task": "text_to_image", "note": "Workflow local ComfyUI validado."},
        {"id": "wan2_2_ti2v_5b", "name": "Wan 2.2 TI2V 5B", "kind": "open_weight", "active": False, "note": "Workflow ligado; falta validar com uma geração real."},
        {"id": "ltx_video", "name": "LTX-Video", "kind": "open_weight", "active": False, "note": "Workflow e requisitos de hardware por validar."},
    ]}


@app.post("/api/images/generate")
async def generate_image(body: GenerateImage):
    request = body.model_dump()
    if request["seed"] is None:
        request["seed"] = __import__("secrets").randbelow(2**32)
    internal_id = str(uuid.uuid4())
    try:
        result = await router.submit(request)
    except ProviderUnavailable as exc:
        raise HTTPException(503, str(exc))
    with connect() as db:
        db.execute(
            "INSERT INTO generations(request_id,model,mode,prompt,status,settings,provider,provider_job_id) VALUES(?,?,?,?,?,?,?,?)",
            (internal_id, body.model, "text_to_image", body.prompt, result.get("status", "queued"),
             json.dumps(request), result["provider"], result["provider_job_id"]),
        )
    return {"request_id": internal_id, "status": result.get("status", "queued"),
            "provider": result["provider"], "seed": request["seed"]}


@app.get("/api/generations/{generation_id}/image")
async def get_generation_image(generation_id: str):
    with connect() as db:
        row = db.execute("SELECT provider,output_image,status FROM generations WHERE request_id=?", (generation_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Geração não encontrada.")
    if not row["output_image"]:
        raise HTTPException(409, f"Imagem ainda não disponível (estado: {row['status']}).")
    image_info = json.loads(row["output_image"])
    provider = router.get(row["provider"])
    params = {"filename": image_info["filename"], "subfolder": image_info.get("subfolder", ""), "type": image_info.get("type", "output")}
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(f"{provider.base_url}/view", params=params)
        response.raise_for_status()
    from fastapi.responses import Response
    return Response(content=response.content, media_type=response.headers.get("content-type", "image/png"), headers={"Cache-Control": "no-store"})


@app.get("/api/generations/{generation_id}/video")
async def get_generation_video(generation_id: str, request: Request):
    with connect() as db:
        row = db.execute("SELECT provider,output_video,status FROM generations WHERE request_id=?", (generation_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Geração não encontrada.")
    if not row["output_video"]:
        raise HTTPException(409, f"Vídeo ainda não disponível (estado: {row['status']}).")
    video = json.loads(row["output_video"])
    params = {"filename": video["filename"], "subfolder": video.get("subfolder", ""), "type": video.get("type", "output")}
    # O leitor do browser pede o vídeo por partes; o cabeçalho Range segue para o ComfyUI.
    headers = {"Range": request.headers["range"]} if "range" in request.headers else {}
    client = httpx.AsyncClient(timeout=60)
    try:
        upstream = await client.send(
            client.build_request("GET", f"{router.get(row['provider']).base_url}/view", params=params, headers=headers),
            stream=True,
        )
        upstream.raise_for_status()
    except (httpx.HTTPError, ProviderUnavailable) as exc:
        await client.aclose()
        raise HTTPException(502, f"Não foi possível obter o vídeo do motor: {exc}")

    async def content():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    forwarded = {k: upstream.headers[k] for k in ("content-length", "content-range", "accept-ranges") if k in upstream.headers}
    return StreamingResponse(content(), status_code=upstream.status_code, headers=forwarded,
                             media_type=upstream.headers.get("content-type", "video/mp4"))


@app.post("/api/generations")
async def generate(body: Generate):
    if body.mode == "image_to_video":
        raise HTTPException(422, "Vídeo a partir de imagem ainda não está disponível.")
    internal_id = str(uuid.uuid4())
    request = body.model_dump()
    if request["seed"] is None:
        request["seed"] = secrets.randbelow(2**32)
    if body.model == wan22.MODEL_ID:
        request.update(wan22.video_params(body.duration, body.resolution, body.aspect_ratio))
    try:
        result = await router.submit(request)
    except ProviderUnavailable as exc:
        raise HTTPException(503, str(exc))
    provider_name = result["provider"]
    provider_job_id = result["provider_job_id"]
    with connect() as db:
        db.execute(
            "INSERT INTO generations(request_id,model,mode,prompt,status,settings,provider,provider_job_id) VALUES(?,?,?,?,?,?,?,?)",
            (internal_id, body.model, body.mode, body.prompt, result.get("status", "queued"),
             json.dumps(request), provider_name, provider_job_id),
        )
    return {"request_id": internal_id, "status": result.get("status", "queued"), "provider": provider_name}


@app.get("/api/generations")
def list_generations():
    with connect() as db:
        rows = db.execute("SELECT * FROM generations ORDER BY id DESC LIMIT 100").fetchall()
    return {"generations": [dict(row) for row in rows]}


@app.get("/api/generations/{generation_id}")
async def get_generation(generation_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM generations WHERE request_id=?", (generation_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Geração não encontrada.")
    provider_name = row["provider"]
    if not provider_name:
        return {"request_id": generation_id, "status": row["status"], "video_url": row["video_url"], "local_video": row["local_video"], "error": row["error"]}
    try:
        provider = router.get(provider_name)
        data = await provider.get_status(row["provider_job_id"])
    except Exception as exc:
        raise HTTPException(502, f"Não foi possível consultar o motor: {exc}")
    outputs = data.get("outputs", {})
    image_info = video_info = None
    if data.get("status") == "completed":
        for node_output in outputs.values():
            images = node_output.get("images", []) if isinstance(node_output, dict) else []
            if images:
                # O nó SaveVideo também devolve o ficheiro em "images"; só a extensão os distingue.
                if images[0]["filename"].lower().endswith(VIDEO_EXTENSIONS):
                    video_info = images[0]
                else:
                    image_info = images[0]
                break
    local_video = f"/api/generations/{generation_id}/video" if video_info else row["local_video"]
    with connect() as db:
        db.execute("UPDATE generations SET status=?,error=?,output_image=COALESCE(?,output_image),output_video=COALESCE(?,output_video),local_video=?,updated_at=CURRENT_TIMESTAMP WHERE request_id=?",
                   (data.get("status", row["status"]), data.get("error"), json.dumps(image_info) if image_info else None,
                    json.dumps(video_info) if video_info else None, local_video, generation_id))
    return {"request_id": generation_id, "status": data.get("status", row["status"]),
            "provider": provider_name, "image_url": f"/api/generations/{generation_id}/image" if image_info else None,
            "local_video": local_video,
            "outputs": outputs, "error": data.get("error")}


@app.post("/api/generations/{generation_id}/cancel")
async def cancel_generation(generation_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM generations WHERE request_id=?", (generation_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Geração não encontrada.")
    if not row["provider"]:
        raise HTTPException(409, "Esta geração antiga não está associada a um motor ComfyUI.")
    try:
        result = await router.get(row["provider"]).cancel(row["provider_job_id"])
    except Exception as exc:
        raise HTTPException(502, str(exc))
    with connect() as db:
        db.execute("UPDATE generations SET status='canceled',updated_at=CURRENT_TIMESTAMP WHERE request_id=?", (generation_id,))
    return {"request_id": generation_id, **result}
