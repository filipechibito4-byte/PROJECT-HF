import os
import sys
import tempfile
from pathlib import Path

import pytest

from fake_comfyui import FakeComfyUI

# app.config lê o ambiente no momento do import, por isso isto tem de vir antes
# de importar a aplicação. As variáveis já definidas prevalecem sobre backend/.env.
_comfyui = FakeComfyUI()
_storage = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update({
    "GENERATION_MODE": "local",
    "GENERATION_ROUTING": "local_first",
    "LOCAL_COMFYUI_URL": _comfyui.url,
    "REMOTE_COMFYUI_URL": "",
    "COMFYUI_WORKFLOW_DIR": str(Path(__file__).resolve().parents[1] / "workflows"),
    "STORAGE_DIR": _storage.name,
    "DATABASE_PATH": str(Path(_storage.name) / "test.sqlite3"),
    "NO_PROXY": "127.0.0.1,localhost",
    "no_proxy": "127.0.0.1,localhost",
})

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.main import app  # noqa: E402


def pytest_collectstart(collector):
    """Dá a cada ficheiro de testes a sua própria aplicação.

    A configuração é lida no import, por isso um ficheiro que defina outro
    ambiente receberia a aplicação já configurada pelo anterior.
    """
    if isinstance(collector, pytest.Module):
        for name in [name for name in sys.modules if name == "app" or name.startswith("app.")]:
            del sys.modules[name]


@pytest.fixture
def comfyui():
    _comfyui.reset()
    return _comfyui


@pytest.fixture
def client(comfyui, tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client
