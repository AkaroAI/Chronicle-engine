from __future__ import annotations

import httpx

from chronicle_engine.providers.base import ModelProvider, ProviderResult
from chronicle_engine.schemas import ChatMessage


class OllamaProvider(ModelProvider):
    id = "ollama"

    def __init__(self, base_url: str, timeout_seconds: float = 180.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def generate(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
    ) -> ProviderResult:
        payload = {
            "model": model,
            "messages": [message.model_dump() for message in messages],
            "stream": False,
            "options": {"temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

        text = data.get("message", {}).get("content", "").strip()
        if not text:
            raise RuntimeError("Ollama returned an empty response.")
        return ProviderResult(text=text, model=data.get("model") or model)

    async def health(self) -> dict[str, object]:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                models = [item.get("name") for item in response.json().get("models", [])]
            return {"ok": True, "provider": self.id, "models": models}
        except Exception as exc:  # health endpoint should report rather than crash
            return {"ok": False, "provider": self.id, "error": str(exc)}
