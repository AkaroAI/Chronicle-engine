from __future__ import annotations

from chronicle_engine.core.prompts import (
    BASE_DM_PROMPT,
    REPAIR_PROMPT,
    STRUCTURED_OUTPUT_PROMPT,
    render_campaign_context,
)
from chronicle_engine.dm.output import parse_narrative_output
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers.base import ModelProvider
from chronicle_engine.schemas import ChatMessage, GenerateRequest, GenerateResponse


class DmPipeline:
    def __init__(
        self,
        provider: ModelProvider,
        lorekeeper: Lorekeeper,
        model: str,
        repair_attempts: int = 1,
        structured_output: bool = True,
    ) -> None:
        self.provider = provider
        self.lorekeeper = lorekeeper
        self.model = model
        self.repair_attempts = repair_attempts
        self.structured_output = structured_output

    async def generate(
        self, request: GenerateRequest, *, model_override: str | None = None
    ) -> GenerateResponse:
        model = model_override or self.model
        system_parts = [BASE_DM_PROMPT]
        if self.structured_output:
            system_parts.append(STRUCTURED_OUTPUT_PROMPT)
        if request.system_prompt.strip():
            system_parts.append(request.system_prompt.strip())
        campaign_context = render_campaign_context(request.campaign)
        if campaign_context:
            system_parts.append(campaign_context)

        messages = [
            ChatMessage(role="system", content="\n\n".join(system_parts)),
            *request.messages,
        ]
        result = await self.provider.generate(
            messages=messages,
            model=model,
            temperature=request.temperature,
        )
        output = parse_narrative_output(result.text)
        lore_check = await self.lorekeeper.check(output.narrative, request.campaign)
        attempts = 0
        while not lore_check.passed and attempts < self.repair_attempts:
            attempts += 1
            repair = REPAIR_PROMPT.format(
                issues="\n".join(f"- {issue}" for issue in lore_check.issues),
                draft=result.text,
            )
            result = await self.provider.generate(
                messages=[messages[0], ChatMessage(role="user", content=repair)],
                model=model,
                temperature=min(request.temperature, 0.3),
            )
            output = parse_narrative_output(result.text)
            lore_check = await self.lorekeeper.check(output.narrative, request.campaign)

        lore_check.repair_attempts = attempts
        lore_check.repaired = attempts > 0 and lore_check.passed
        return GenerateResponse(
            response=output.narrative,
            proposals=output.state_proposals,
            lore_check=lore_check,
            provider=self.provider.id,
            model=result.model,
        )
