"""Selecção de motor local/remoto para o PROJECT HF."""
from pathlib import Path
from typing import Any
import httpx
from .comfyui import ComfyUIProvider


class ProviderUnavailable(RuntimeError):
    pass


class HybridRouter:
    def __init__(self, mode: str, routing: str, local_url: str, remote_url: str, workflow_dir: Path):
        self.mode = mode if mode in {"local", "remote", "both"} else "both"
        self.routing = routing if routing in {"local_first", "remote_first"} else "local_first"
        self.workflow_dir = workflow_dir
        self.providers: dict[str, ComfyUIProvider] = {}
        if self.mode in {"local", "both"}:
            self.providers["comfyui_local"] = ComfyUIProvider(local_url, workflow_dir)
        if self.mode in {"remote", "both"} and remote_url:
            self.providers["comfyui_remote"] = ComfyUIProvider(remote_url, workflow_dir)

    def _candidates(self, model: str) -> list[tuple[str, ComfyUIProvider]]:
        names = list(self.providers)
        if self.routing == "remote_first":
            names.sort(key=lambda n: 0 if n.endswith("remote") else 1)
        else:
            names.sort(key=lambda n: 0 if n.endswith("local") else 1)
        workflow = self.workflow_dir / f"{model}.json"
        mapping = self.workflow_dir / f"{model}.mapping.json"
        if not workflow.is_file() or not mapping.is_file():
            raise ProviderUnavailable(
                f"O modelo '{model}' ainda não tem workflow validado. "
                f"Coloca {model}.json e {model}.mapping.json em {self.workflow_dir}."
            )
        return [(name, self.providers[name]) for name in names]

    async def health(self) -> list[dict[str, Any]]:
        result = []
        for name, provider in self.providers.items():
            online = False
            detail = "Não foi possível contactar o motor."
            try:
                async with httpx.AsyncClient(timeout=3) as client:
                    response = await client.get(f"{provider.base_url}/system_stats")
                    response.raise_for_status()
                    stats = response.json()
                online, detail = True, "ComfyUI disponível"
                devices = stats.get("devices", [])
                if devices:
                    detail += f" · {len(devices)} dispositivo(s)"
            except Exception:
                pass
            result.append({"id": name, "url": provider.base_url, "online": online, "detail": detail})
        return result

    async def submit(self, request: dict[str, Any]) -> dict[str, Any]:
        candidates = self._candidates(request["model"])
        failures = []
        for name, provider in candidates:
            try:
                result = await provider.submit(request)
                return {**result, "provider": name}
            except Exception as exc:
                failures.append(f"{name}: {exc}")
        raise ProviderUnavailable("Nenhum motor conseguiu aceitar a geração. " + " | ".join(failures))

    def get(self, provider_name: str) -> ComfyUIProvider:
        try:
            return self.providers[provider_name]
        except KeyError as exc:
            raise ProviderUnavailable(f"Motor de geração desconhecido ou desactivado: {provider_name}") from exc
