import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parents[1]
load_dotenv(BASE / ".env")

DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE / "storage" / "project_hf.sqlite3"))
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", str(BASE / "storage"))).resolve()
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

# Execução híbrida: ComfyUI local e/ou ComfyUI num servidor GPU remoto.
GENERATION_MODE = os.getenv("GENERATION_MODE", "both").strip().lower()
GENERATION_ROUTING = os.getenv("GENERATION_ROUTING", "local_first").strip().lower()
LOCAL_COMFYUI_URL = os.getenv("LOCAL_COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
REMOTE_COMFYUI_URL = os.getenv("REMOTE_COMFYUI_URL", "").rstrip("/")
COMFYUI_WORKFLOW_DIR = Path(
    os.getenv("COMFYUI_WORKFLOW_DIR", str(BASE / "workflows"))
).resolve()

# Adaptador externo opcional; não é necessário para executar a arquitectura própria.
HF_API_KEY_ID = os.getenv("HF_API_KEY_ID", "").strip()
HF_API_KEY_SECRET = os.getenv("HF_API_KEY_SECRET", "").strip()
HF_API_BASE = os.getenv("HF_API_BASE", "https://api.higgsfield.ai").rstrip("/")
