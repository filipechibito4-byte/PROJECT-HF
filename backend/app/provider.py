import httpx
from .config import HF_API_BASE, HF_API_KEY_ID, HF_API_KEY_SECRET
class ProviderError(Exception): pass
def headers():
    if not HF_API_KEY_ID or not HF_API_KEY_SECRET:
        raise ProviderError("Configura HF_API_KEY_ID e HF_API_KEY_SECRET em backend/.env")
    return {"Authorization": f"Key {HF_API_KEY_ID}:{HF_API_KEY_SECRET}", "Content-Type":"application/json"}
async def create_video(prompt, duration, resolution, aspect_ratio, generate_audio):
    payload = {"prompt":prompt,"duration":duration,"resolution":resolution,
               "aspect_ratio":aspect_ratio,"generate_audio":generate_audio}
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{HF_API_BASE}/bytedance/seedance-2.0/text-to-video",
                              headers=headers(), json=payload)
    if r.is_error: raise ProviderError(f"Higgsfield {r.status_code}: {r.text[:600]}")
    return r.json()
async def status(request_id):
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.get(f"{HF_API_BASE}/requests/{request_id}/status", headers=headers())
    if r.is_error: raise ProviderError(f"Higgsfield {r.status_code}: {r.text[:500]}")
    return r.json()
