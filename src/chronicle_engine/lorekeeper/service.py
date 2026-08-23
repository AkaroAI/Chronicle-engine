from __future__ import annotations

from chronicle_engine.schemas import CampaignContext, LoreCheck


class Lorekeeper:
    """Continuity boundary.

    v0.1 intentionally performs conservative structural checks only. A model-assisted
    contradiction pass and repair loop will be added after retrieval is stable.
    """

    async def check(self, response: str, campaign: CampaignContext | None) -> LoreCheck:
        if not response.strip():
            return LoreCheck(passed=False, confidence=1.0, issues=["Empty storyteller response."])
        return LoreCheck(passed=True, confidence=0.6 if campaign else 0.4, issues=[])
