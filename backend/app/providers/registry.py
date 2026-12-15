from .base import GenerationProvider

class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, GenerationProvider] = {}

    def register(self, provider: GenerationProvider) -> None:
        self._providers[provider.name] = provider

    def get(self, name: str) -> GenerationProvider:
        try:
            return self._providers[name]
        except KeyError as exc:
            raise ValueError(f"Motor não configurado: {name}") from exc

    def available(self) -> list[str]:
        return sorted(self._providers)
