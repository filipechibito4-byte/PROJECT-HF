"""Servidor HTTP que simula os endpoints do ComfyUI usados pelo PROJECT HF."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PNG = b"\x89PNG\r\n\x1a\nimagem-simulada"


class FakeComfyUI:
    def __init__(self):
        self.reset()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body, content_type="application/json"):
                if not isinstance(body, bytes):
                    body = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                url = urlparse(self.path)
                if not fake.online:
                    self._send(500, {"error": "indisponível"})
                elif url.path == "/system_stats":
                    self._send(200, {"devices": [{"name": "GPU simulada"}]})
                elif url.path.startswith("/history/"):
                    job_id = url.path.rsplit("/", 1)[1]
                    self._send(200, {job_id: fake.history[job_id]} if job_id in fake.history else {})
                elif url.path == "/queue":
                    self._send(200, {
                        "queue_running": [[0, job_id] for job_id in fake.running],
                        "queue_pending": [[0, job_id] for job_id in fake.pending],
                    })
                elif url.path == "/view":
                    fake.views.append({key: values[0] for key, values in parse_qs(url.query).items()})
                    self._send(200, PNG, "image/png")
                else:
                    self._send(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if not fake.online:
                    self._send(500, {"error": "indisponível"})
                elif self.path == "/prompt":
                    fake.prompts.append(body["prompt"])
                    job_id = f"job-{len(fake.prompts)}"
                    fake.pending.append(job_id)
                    self._send(200, {"prompt_id": job_id})
                elif self.path == "/interrupt":
                    fake.interrupts.append(body)
                    self._send(200, {})
                else:
                    self._send(404, {})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def reset(self):
        self.online = True
        self.prompts, self.pending, self.running = [], [], []
        self.history, self.views, self.interrupts = {}, [], []

    def start(self, job_id):
        self.pending.remove(job_id)
        self.running.append(job_id)

    def finish(self, job_id, *, error=False):
        for queue in (self.pending, self.running):
            if job_id in queue:
                queue.remove(job_id)
        self.history[job_id] = {
            "status": {"status_str": "error" if error else "success", "completed": not error},
            "outputs": {} if error else {
                "8": {"images": [{"filename": "project_hf_1.png", "subfolder": "", "type": "output"}]}
            },
        }
