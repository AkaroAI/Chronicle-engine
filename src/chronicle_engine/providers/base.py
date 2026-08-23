from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from chronicle_engine.schemas import ChatMessage


@dataclass(slots=True)
class ProviderResult:
    text: str
    model: str


class ModelProvider(ABC):
    id: str

    @abstractmethod
    async def generate(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
    ) -> ProviderResult:
        raise NotImplementedError

    async def health(self) -> dict[str, object]:
        return {"ok": True, "provider": self.id}

    async def load_model(self, model: str) -> None:
        """Optionally load a model into memory."""

    async def unload_model(self, model: str) -> None:
        """Optionally release a model from memory."""
