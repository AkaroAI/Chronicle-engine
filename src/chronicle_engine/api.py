from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from chronicle_engine import __version__
from chronicle_engine.config import Settings, get_settings
from chronicle_engine.dm.pipeline import DmPipeline
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers import build_provider
from chronicle_engine.schemas import ChatMessage, DirectorProfile, GenerateRequest, GenerateResponse
from chronicle_engine.transcripts import TranscriptRecorder


class OpenAiChatRequest(BaseModel):
    model: str | None = None
    messages: list[ChatMessage]
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)
    stream: bool = False


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    provider = build_provider(settings)
    lorekeeper = Lorekeeper()
    transcript_recorder = TranscriptRecorder(
        enabled=settings.debug_transcript_log,
        path=settings.debug_transcript_path,
        max_bytes=settings.debug_transcript_max_bytes,
    )
    default_director = DirectorProfile(
        player_name=settings.director_player_name,
        narrative_style=settings.director_narrative_style,
        dm_commentary=settings.director_dm_commentary,
        romance_intensity=settings.director_romance_intensity,
        all_intimate_characters_are_adults=(
            settings.director_all_intimate_characters_are_adults
        ),
    )
    pipeline = DmPipeline(
        provider=provider,
        lorekeeper=lorekeeper,
        model=settings.model,
        repair_attempts=settings.lorekeeper_repair_attempts,
        structured_output=settings.output_mode == "structured",
        transcript_recorder=transcript_recorder,
        default_director=default_director,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if settings.ollama_preload_model and provider.id == "ollama":
            await provider.load_model(settings.model)
        yield
        if settings.ollama_unload_on_shutdown and provider.id == "ollama":
            await provider.unload_model(settings.model)

    app = FastAPI(
        title="Chronicle Engine",
        version=__version__,
        description="Local-first AI backend for Chronicle.",
        lifespan=lifespan,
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
            "ollama_keep_alive": settings.ollama_keep_alive,
            "ollama_context_window": settings.ollama_context_window,
            "ollama_think": settings.ollama_think,
            "ollama_max_output_tokens": settings.ollama_max_output_tokens,
            "output_mode": settings.output_mode,
            "director_narrative_style": settings.director_narrative_style,
            "director_dm_commentary": settings.director_dm_commentary,
            "director_romance_intensity": settings.director_romance_intensity,
            "debug_transcript_log": settings.debug_transcript_log,
        }

    @app.post("/api/v1/models/load")
    async def load_model() -> dict[str, Any]:
        await provider.load_model(settings.model)
        return {"ok": True, "model": settings.model, "loaded": True}

    @app.post("/api/v1/models/unload")
    async def unload_model() -> dict[str, Any]:
        await provider.unload_model(settings.model)
        return {"ok": True, "model": settings.model, "loaded": False}

    @app.post("/api/v1/generate", response_model=GenerateResponse)
    async def generate(request: GenerateRequest) -> GenerateResponse:
        request_id = uuid.uuid4().hex
        transcript_recorder.record(
            "native_generate_request",
            request_id=request_id,
            request=request.model_dump(),
        )
        try:
            result = await pipeline.generate(request)
            transcript_recorder.record(
                "native_generate_response",
                request_id=request_id,
                response=result.model_dump(),
            )
            return result
        except Exception as exc:
            transcript_recorder.record(
                "native_generate_error",
                request_id=request_id,
                error=type(exc).__name__,
                detail=str(exc),
            )
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/v1/chat/completions")
    async def openai_chat(request: OpenAiChatRequest) -> dict[str, Any]:
        if request.stream:
            raise HTTPException(status_code=400, detail="Streaming is not implemented in v0.2.")
        model = request.model or settings.model
        request_id = uuid.uuid4().hex
        transcript_recorder.record(
            "openai_request",
            request_id=request_id,
            model=model,
            messages=[message.model_dump() for message in request.messages],
            temperature=request.temperature,
        )
        try:
            if is_machine_readable_request(request.messages):
                raw_result = await provider.generate(
                    messages=request.messages,
                    model=model,
                    temperature=request.temperature,
                )
                content = raw_result.text
                response_model = raw_result.model
                response_mode = "machine_readable"
            else:
                result = await pipeline.generate(
                    GenerateRequest(
                        messages=request.messages,
                        temperature=request.temperature,
                        director=default_director,
                    ),
                    model_override=model,
                )
                content = result.response
                response_model = result.model
                response_mode = "story"
        except Exception as exc:
            transcript_recorder.record(
                "openai_error", request_id=request_id, error=type(exc).__name__, detail=str(exc)
            )
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        transcript_recorder.record(
            "openai_response",
            request_id=request_id,
            mode=response_mode,
            model=response_model,
            content=content,
        )

        now = int(time.time())
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex}",
            "object": "chat.completion",
            "created": now,
            "model": response_model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    return app


def is_machine_readable_request(messages: list[ChatMessage]) -> bool:
    """Let Chronicle's analyzers receive the exact JSON shape they requested."""
    system_text = "\n".join(
        message.content for message in messages if message.role == "system"
    ).casefold()
    json_only_markers = (
        "return only a json",
        "return only one json",
        "return only valid json",
        "output only a json",
        "output only valid json",
        "continuity and canonical-record change detector",
        "external campaign migration analyzer",
    )
    return any(marker in system_text for marker in json_only_markers)
