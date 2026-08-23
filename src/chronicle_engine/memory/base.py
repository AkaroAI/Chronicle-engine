from __future__ import annotations

from abc import ABC, abstractmethod

from chronicle_engine.schemas import CampaignFact


class MemoryStore(ABC):
    """Retrieval boundary. Persistent implementation arrives in v0.2."""

    @abstractmethod
    async def search(self, campaign_id: str, query: str, limit: int = 12) -> list[CampaignFact]:
        raise NotImplementedError


class NullMemoryStore(MemoryStore):
    async def search(self, campaign_id: str, query: str, limit: int = 12) -> list[CampaignFact]:
        return []
