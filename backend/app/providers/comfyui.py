"""Adaptador ComfyUI. Cada modelo precisa de workflow API-format e mapa próprios."""
import json
from pathlib import Path
from typing import Any
import httpx


def _rejection_reason(response: httpx.Response) -> str:
    """Resume os erros de validação do /prompt (ex.: ficheiro de modelo em falta)."""
    try:
        data = response.json()
        details = [
            f"nó {node_id}: {error.get('message', '')} ({error.get('details', '')})"
            for node_id, node in (data.get("node_errors") or {}).items()
            for error in node.get("errors", [])
        ]
        return "; ".join(details) or data["error"]["message"]
    except (ValueError, KeyError, TypeError, AttributeError):
        return response.text[:500]


def _execution_error(status_data: dict[str, Any]) -> str | None:
    for event, data in status_data.get("messages", []):
        if event == "execution_error":
            return data.get("exception_message")
    return None


class ComfyUIProvider:
    def __init__(self, base_url: str, workflow_dir: Path):
        self.name = "comfyui"
        self.base_url = base_url.rstrip("/")
        self.workflow_dir = workflow_dir

    async def submit(self, request: dict[str, Any]) -> dict[str, Any]:
        model = request.get("model", "")
        workflow_path = self.workflow_dir / f"{model}.json"
        mapping_path = self.workflow_dir / f"{model}.mapping.json"
        if not workflow_path.is_file() or not mapping_path.is_file():
            raise RuntimeError(f"Workflow ou mapa em falta para '{model}'.")
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        for field, target in mapping.items():
            if field in request:
                node_id, input_name = str(target["node"]), target["input"]
                if node_id not in workflow or "inputs" not in workflow[node_id]:
                    raise RuntimeError(f"Mapa inválido: nó {node_id} não existe no workflow.")
                workflow[node_id]["inputs"][input_name] = request[field]
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(f"{self.base_url}/prompt", json={"prompt": workflow})
            if response.status_code == 400:
                raise RuntimeError(f"ComfyUI recusou o workflow: {_rejection_reason(response)}")
            response.raise_for_status()
            data = response.json()
        if not data.get("prompt_id"):
            raise RuntimeError(f"ComfyUI não devolveu prompt_id: {data}")
        return {"provider_job_id": data["prompt_id"], "status": "queued"}

    async def get_status(self, provider_job_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(f"{self.base_url}/history/{provider_job_id}")
            response.raise_for_status()
            history = response.json()
            item = history.get(provider_job_id)
            if item:
                status_data = item.get("status", {})
                if status_data.get("status_str") == "error":
                    return {"status": "failed", "outputs": item.get("outputs", {}), "error": _execution_error(status_data)}
                if status_data.get("completed"):
                    return {"status": "completed", "outputs": item.get("outputs", {})}
            queue_response = await client.get(f"{self.base_url}/queue")
            queue_response.raise_for_status()
            queue = queue_response.json()
        running = any(str(x[1]) == provider_job_id for x in queue.get("queue_running", []))
        pending = any(str(x[1]) == provider_job_id for x in queue.get("queue_pending", []))
        return {"status": "processing" if running else "queued" if pending else "failed"}

    async def cancel(self, provider_job_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{self.base_url}/interrupt", json={"prompt_id": provider_job_id})
            response.raise_for_status()
        return {"status": "canceled"}
