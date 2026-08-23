from __future__ import annotations

from chronicle_engine.core.prompts import BASE_DM_PROMPT, render_campaign_context
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers.base import ModelProvider
from chronicle_engine.schemas import ChatMessage, GenerateRequest, GenerateResponse


class DmPipeline:
    def __init__(self, provider: ModelProvider, lorekeeper: Lorekeeper, model: str) -> None:
        self.provider = provider
        self.lorekeeper = lorekeeper
        self.model = model

    async def generate(self, request: GenerateRequest) -> GenerateResponse:
        system_parts = [BASE_DM_PROMPT]
        if request.system_prompt.strip():
            system_parts.append(request.system_prompt.strip())
        campaign_context = render_campaign_context(request.campaign)
        if campaign_context:
            system_parts.append(campaign_context)

        messages = [ChatMessage(role="system", content="\n\n".join(system_parts)), *request.messages]
        result = await self.provider.generate(
            messages=messages,
            model=self.model,
            temperature=request.temperature,
        )
        lore_check = await self.lorekeeper.check(result.text, request.campaign)

        # v0.1 never mutates canon automatically. Structured proposal extraction is
        # intentionally introduced after the retrieval/provenance layer exists.
        return GenerateResponse(
            response=result.text,
            proposals=[],
            lore_check=lore_check,
            provider=self.provider.id,
            model=result.model,
        )
