"""Geração de vídeo Wan 2.2 contra um ComfyUI falso, servido por HTTP real."""
import importlib
import json
import socket
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
WORKFLOW = BACKEND / "workflows" / "wan2_2_ti2v_5b.json"
EDITOR_WORKFLOW = BACKEND.parent / "video_wan2_2_5B_ti2v.json"
VIDEO_BYTES = bytes(range(256)) * 8


class FakeComfyUI:
    def __init__(self, video_path: Path):
        self.prompts = []
        self.history = {}
        self.view_params = None
        self.rejection = None
        app = FastAPI()

        @app.post("/prompt")
        async def prompt(request: Request):
            if self.rejection:
                return JSONResponse(self.rejection, status_code=400)
            self.prompts.append((await request.json())["prompt"])
            return {"prompt_id": "job-1"}

        @app.get("/history/{job_id}")
        def history(job_id: str):
            return self.history

        @app.get("/queue")
        def queue():
            return {"queue_running": [[0, "job-1"]], "queue_pending": []}

        @app.get("/view")
        def view(request: Request):
            self.view_params = dict(request.query_params)
            return FileResponse(video_path, media_type="video/mp4")

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.01)

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=5)

    def finish_video(self):
        # Forma que o nó SaveVideo do ComfyUI devolve em /history.
        self.history = {"job-1": {
            "status": {"status_str": "success", "completed": True, "messages": []},
            "outputs": {"58": {
                "images": [{"filename": "project_hf_00001_.mp4", "subfolder": "video", "type": "output"}],
                "animated": [True],
            }},
        }}


@pytest.fixture
def comfy(tmp_path):
    video = tmp_path / "video.mp4"
    video.write_bytes(VIDEO_BYTES)
    fake = FakeComfyUI(video)
    fake.start()
    yield fake
    fake.stop()


@pytest.fixture
def client(comfy, tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("GENERATION_MODE", "local")
    monkeypatch.setenv("LOCAL_COMFYUI_URL", comfy.url)
    monkeypatch.setenv("COMFYUI_WORKFLOW_DIR", str(BACKEND / "workflows"))
    monkeypatch.syspath_prepend(str(BACKEND))
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name)
    with TestClient(importlib.import_module("app.main").app) as test_client:
        yield test_client


def submit(client, **overrides):
    return client.post("/api/generations", json={"prompt": "um farol ao pôr do sol", **overrides})


def nodes_of(comfy, class_type):
    return [n["inputs"] for n in comfy.prompts[-1].values() if n["class_type"] == class_type]


def test_api_workflow_keeps_the_links_and_values_of_the_editor_workflow():
    editor = json.loads(EDITOR_WORKFLOW.read_text(encoding="utf-8"))
    api = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    skipped = {n["id"] for n in editor["nodes"] if n["type"] == "MarkdownNote" or n["mode"] == 4}
    active = {str(n["id"]): n for n in editor["nodes"] if n["id"] not in skipped}

    assert {k: v["class_type"] for k, v in api.items()} == {k: n["type"] for k, n in active.items()}
    expected_links = set()
    for _, source, source_slot, target, target_slot, _ in editor["links"]:
        if source not in skipped and target not in skipped:
            name = active[str(target)]["inputs"][target_slot]["name"]
            expected_links.add((str(source), source_slot, str(target), name))
    api_links = {
        (value[0], value[1], node_id, name)
        for node_id, node in api.items()
        for name, value in node["inputs"].items() if isinstance(value, list)
    }
    assert api_links == expected_links
    sampler = api["3"]["inputs"]
    assert [sampler[k] for k in ("steps", "cfg", "sampler_name", "scheduler", "denoise")] == [20, 5, "uni_pc", "simple", 1]


def test_video_request_fills_prompt_size_and_length(client, comfy):
    response = submit(client, duration=5, resolution="720p", aspect_ratio="16:9", seed=42)

    assert response.status_code == 200, response.text
    latent = nodes_of(comfy, "Wan22ImageToVideoLatent")[0]
    assert (latent["width"], latent["height"], latent["length"]) == (1280, 704, 121)
    assert nodes_of(comfy, "KSampler")[0]["seed"] == 42
    positive_id = nodes_of(comfy, "KSampler")[0]["positive"][0]
    assert comfy.prompts[-1][positive_id]["inputs"]["text"] == "um farol ao pôr do sol"


@pytest.mark.parametrize("resolution,ratio,size", [
    ("720p", "9:16", (704, 1280)),
])
def test_resolution_and_ratio_become_pixels(client, comfy, resolution, ratio, size):
    submit(client, resolution=resolution, aspect_ratio=ratio)
    latent = nodes_of(comfy, "Wan22ImageToVideoLatent")[0]
    assert (latent["width"], latent["height"]) == size


@pytest.mark.parametrize("seconds", [1, 4, 15])
def test_duration_matches_the_fps_of_the_video(client, comfy, seconds):
    submit(client, duration=seconds)
    length = nodes_of(comfy, "Wan22ImageToVideoLatent")[0]["length"]
    assert length == seconds * nodes_of(comfy, "CreateVideo")[0]["fps"] + 1
    assert (length - 1) % 4 == 0


def test_requests_without_seed_get_different_seeds(client, comfy):
    submit(client)
    first = nodes_of(comfy, "KSampler")[0]["seed"]
    submit(client)
    assert nodes_of(comfy, "KSampler")[0]["seed"] != first


def test_image_to_video_is_refused_instead_of_ignoring_the_image(client, comfy):
    response = submit(client, mode="image_to_video")
    assert response.status_code == 422
    assert "imagem" in response.json()["detail"]
    assert comfy.prompts == []


def test_finished_video_is_returned_and_stays_in_the_library(client, comfy):
    generation_id = submit(client).json()["request_id"]
    comfy.finish_video()

    data = client.get(f"/api/generations/{generation_id}").json()

    assert data["status"] == "completed"
    assert data["local_video"] == f"/api/generations/{generation_id}/video"
    assert data["image_url"] is None
    listed = client.get("/api/generations").json()["generations"][0]
    assert listed["local_video"] == data["local_video"]


def test_video_file_is_served_with_range_support(client, comfy):
    generation_id = submit(client).json()["request_id"]
    comfy.finish_video()
    url = client.get(f"/api/generations/{generation_id}").json()["local_video"]

    full = client.get(url)
    assert (full.status_code, full.content) == (200, VIDEO_BYTES)
    assert full.headers["content-type"] == "video/mp4"
    assert comfy.view_params == {"filename": "project_hf_00001_.mp4", "subfolder": "video", "type": "output"}

    part = client.get(url, headers={"Range": "bytes=10-19"})
    assert (part.status_code, part.content) == (206, VIDEO_BYTES[10:20])
    assert part.headers["content-range"] == f"bytes 10-19/{len(VIDEO_BYTES)}"


def test_video_is_not_available_before_it_finishes(client):
    generation_id = submit(client).json()["request_id"]
    assert client.get(f"/api/generations/{generation_id}/video").status_code == 409


def test_comfyui_rejection_says_what_is_missing(client, comfy):
    comfy.rejection = {
        "error": {"message": "Prompt outputs failed validation"},
        "node_errors": {"37": {"errors": [{"message": "Value not in list", "details": "unet_name: 'wan2.2_ti2v_5B_fp16.safetensors' not in []"}]}},
    }
    response = submit(client)
    assert response.status_code == 503
    assert "wan2.2_ti2v_5B_fp16.safetensors" in response.json()["detail"]


def test_execution_error_reaches_the_user(client, comfy):
    generation_id = submit(client).json()["request_id"]
    comfy.history = {"job-1": {"outputs": {}, "status": {
        "status_str": "error", "completed": False,
        "messages": [["execution_error", {"exception_message": "Allocation on device failed"}]],
    }}}
    data = client.get(f"/api/generations/{generation_id}").json()
    assert (data["status"], data["error"]) == ("failed", "Allocation on device failed")


@pytest.mark.parametrize("resolution", ["480p", "1080p", "4k"])
def test_only_the_native_resolution_is_accepted(client, resolution):
    """O TI2V 5B só suporta 720p; tamanhos muito abaixo dão imagens distorcidas sem erro no ComfyUI."""
    assert submit(client, resolution=resolution).status_code == 422
