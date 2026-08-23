from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from chronicle_engine import __version__
from chronicle_engine.config import Settings, get_settings
from chronicle_engine.dm.pipeline import DmPipeline
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers import build_provider
from chronicle_engine.schemas import ChatMessage, GenerateRequest, GenerateResponse


class OpenAiChatRequest(BaseModel):
    model: str | None = None
    messages: list[ChatMessage]
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)
    stream: bool = False


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    provider = build_provider(settings)
    lorekeeper = Lorekeeper()
    pipeline = DmPipeline(provider=provider, lorekeeper=lorekeeper, model=settings.model)

    app = FastAPI(
        title="Chronicle Engine",
        version=__version__,
        description="Local-first AI backend for Chronicle.",
    )
    app.state.settings = settings
    app.state.provider = provider
    app.state.pipeline = pipeline

    @app.get("/")
    async def root() -> dict[str, Any]:
        return {
            "name": "Chronicle Engine",
            "version": __version__,
            "provider": provider.id,
            "model": settings.model,
            "docs": "/docs",
        }

    @app.get("/health")
    async def health() -> dict[str, Any]:
        provider_health = await provider.health()
        return {
            "ok": bool(provider_health.get("ok")),
            "engine": "Chronicle Engine",
            "version": __version__,
            "provider": provider_health,
        }

    @app.get("/api/v1/config")
    async def config() -> dict[str, Any]:
        # Deliberately exposes no secrets.
        return {
            "provider": provider.id,
            "model": settings.model,
            "host": settings.host,
            "port": settings.port,
        }

    @app.post("/api/v1/generate", response_model=GenerateResponse)
    async def generate(request: GenerateRequest) -> GenerateResponse:
        try:
            return await pipeline.generate(request)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/v1/chat/completions")
    async def openai_chat(request: OpenAiChatRequest) -> dict[str, Any]:
        if request.stream:
            raise HTTPException(status_code=400, detail="Streaming is not implemented in v0.1.")
        model = request.model or settings.model
        try:
            result = await provider.generate(
                messages=request.messages,
                model=model,
                temperature=request.temperature,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        now = int(time.time())
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex}",
            "object": "chat.completion",
            "created": now,
            "model": result.model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": result.text},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    return app
