from chronicle_engine.config import Settings
from chronicle_engine.providers.base import ModelProvider
from chronicle_engine.providers.mock import MockProvider
from chronicle_engine.providers.ollama import OllamaProvider


def build_provider(settings: Settings) -> ModelProvider:
    provider = settings.provider.strip().lower()
    if provider == "mock":
        return MockProvider()
    if provider == "ollama":
        return OllamaProvider(
            base_url=settings.ollama_base_url,
            timeout_seconds=settings.request_timeout_seconds,
        )
    raise ValueError(f"Unsupported provider: {settings.provider}")
