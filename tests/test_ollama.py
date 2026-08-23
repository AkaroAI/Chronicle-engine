from __future__ import annotations

import httpx

from chronicle_engine.providers.ollama import OllamaProvider
from chronicle_engine.schemas import ChatMessage


async def test_ollama_generation_uses_memory_controls(monkeypatch) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"model": "qwen", "message": {"content": "Ready"}})

    transport = httpx.MockTransport(handler)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: original(transport=transport, timeout=kwargs.get("timeout")),
    )
    provider = OllamaProvider(
        "http://ollama.test",
        keep_alive="15m",
        context_window=16384,
        think=False,
        max_output_tokens=512,
    )

    await provider.generate(
        messages=[ChatMessage(role="user", content="Hello")], model="qwen", temperature=0.4
    )
    await provider.unload_model("qwen")

    generation = __import__("json").loads(requests[0].content)
    unload = __import__("json").loads(requests[1].content)
    assert generation["keep_alive"] == "15m"
    assert generation["think"] is False
    assert generation["options"]["num_ctx"] == 16384
    assert generation["options"]["num_predict"] == 512
    assert unload["keep_alive"] == "0"
