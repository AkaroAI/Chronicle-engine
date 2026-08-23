from __future__ import annotations

import httpx

from chronicle_engine.providers.base import ModelProvider, ProviderResult
from chronicle_engine.schemas import ChatMessage


class OllamaProvider(ModelProvider):
    id = "ollama"

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 180.0,
        keep_alive: str = "10m",
        context_window: int = 32768,
        think: bool = False,
        max_output_tokens: int = 768,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.keep_alive = keep_alive
        self.context_window = context_window
        self.think = think
        self.max_output_tokens = max_output_tokens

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
            "think": self.think,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": self.context_window,
                "num_predict": self.max_output_tokens,
            },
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
        except Exception as exc:  # noqa: BLE001 - health reports failures instead of crashing
            return {"ok": False, "provider": self.id, "error": str(exc)}

    async def _lifecycle_request(self, model: str, keep_alive: str) -> None:
        payload = {"model": model, "prompt": "", "stream": False, "keep_alive": keep_alive}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(f"{self.base_url}/api/generate", json=payload)
            response.raise_for_status()

    async def load_model(self, model: str) -> None:
        await self._lifecycle_request(model, self.keep_alive)

    async def unload_model(self, model: str) -> None:
        await self._lifecycle_request(model, "0")
