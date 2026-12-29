"""Garante que /storage só publica imagens e vídeos, nunca a base de dados.

Executar a partir de backend/: python -m unittest discover -s tests -t .
"""
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# A configuração é lida no import da aplicação: usar sempre uma pasta temporária.
# No Windows, o SQLite pode ainda ter o ficheiro aberto na limpeza.
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
STORAGE = Path(_tmp.name).resolve()
PNG = b"\x89PNG\r\n\x1a\nimagem"
MP4 = b"\x00\x00\x00\x18ftypmp42video"


class FakeComfyUI(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.end_headers()
        self.wfile.write(PNG)

    def log_message(self, *args):
        pass


comfyui = HTTPServer(("127.0.0.1", 0), FakeComfyUI)
os.environ.update(
    STORAGE_DIR=str(STORAGE),
    DATABASE_PATH=str(STORAGE / "project_hf.sqlite3"),
    GENERATION_MODE="local",
    LOCAL_COMFYUI_URL=f"http://127.0.0.1:{comfyui.server_port}",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.db import connect  # noqa: E402
from app.main import app  # noqa: E402


def tearDownModule():
    comfyui.server_close()
    _tmp.cleanup()


class StorageTest(unittest.TestCase):
    def setUp(self):
        client = TestClient(app)
        self.client = client.__enter__()  # corre o startup, que cria a base de dados
        self.addCleanup(client.__exit__, None, None, None)

    def test_database_is_not_downloadable(self):
        self.assertTrue((STORAGE / "project_hf.sqlite3").is_file())
        for suffix in ("-wal", "-shm", "-journal"):
            (STORAGE / f"project_hf.sqlite3{suffix}").write_bytes(b"")
            self.addCleanup((STORAGE / f"project_hf.sqlite3{suffix}").unlink, missing_ok=True)
        for path in (
            "/storage/project_hf.sqlite3",
            "/storage/project_hf.sqlite3-wal",
            "/storage/project_hf.sqlite3-shm",
            "/storage/project_hf.sqlite3-journal",
            "/storage/images/../project_hf.sqlite3",
            "/storage/images/%2e%2e/project_hf.sqlite3",
            "/storage/images/..%2fproject_hf.sqlite3",
            "/storage/videos/..%5cproject_hf.sqlite3",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_generated_media_keeps_its_links(self):
        (STORAGE / "images" / "a.png").write_bytes(PNG)
        (STORAGE / "videos" / "b.mp4").write_bytes(MP4)
        for path, content in (("/storage/images/a.png", PNG), ("/storage/videos/b.mp4", MP4)):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, content)

    def test_generation_image_still_loads(self):
        with connect() as db:
            db.execute(
                "INSERT INTO generations(request_id,model,mode,prompt,status,provider,output_image)"
                " VALUES('g1','sd15','text_to_image','p','completed','comfyui_local','{\"filename\": \"a.png\"}')"
            )
        server = threading.Thread(target=comfyui.handle_request)
        server.start()
        response = self.client.get("/api/generations/g1/image")
        server.join(timeout=5)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, PNG)


if __name__ == "__main__":
    unittest.main()
