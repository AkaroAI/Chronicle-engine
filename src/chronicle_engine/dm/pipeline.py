from __future__ import annotations

import re

from chronicle_engine.core.prompts import (
    BASE_DM_PROMPT,
    CHANNEL_BOUNDARY_PROMPT,
    DIRECTOR_METHOD_PROMPT,
    REPAIR_PROMPT,
    STRUCTURED_OUTPUT_PROMPT,
    render_campaign_context,
    render_director_profile,
)
from chronicle_engine.dm.output import parse_narrative_output
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers.base import ModelProvider
from chronicle_engine.schemas import (
    CanonProposal,
    ChatMessage,
    DirectorProfile,
    GenerateRequest,
    GenerateResponse,
)
from chronicle_engine.text import normalize_utf8
from chronicle_engine.transcripts import TranscriptRecorder


class DmPipeline:
    def __init__(
        self,
        provider: ModelProvider,
        lorekeeper: Lorekeeper,
        model: str,
        repair_attempts: int = 1,
        structured_output: bool = True,
        transcript_recorder: TranscriptRecorder | None = None,
        default_director: DirectorProfile | None = None,
    ) -> None:
        self.provider = provider
        self.lorekeeper = lorekeeper
        self.model = model
        self.repair_attempts = repair_attempts
        self.structured_output = structured_output
        self.transcript_recorder = transcript_recorder
        self.default_director = default_director or DirectorProfile()

    async def generate(
        self, request: GenerateRequest, *, model_override: str | None = None
    ) -> GenerateResponse:
        model = model_override or self.model
        director = request.director or self.default_director
        system_parts = [
            BASE_DM_PROMPT,
            DIRECTOR_METHOD_PROMPT,
            render_director_profile(director),
        ]
        if self.structured_output:
            system_parts.append(STRUCTURED_OUTPUT_PROMPT)
        if request.system_prompt.strip():
            system_parts.append(request.system_prompt.strip())
        supplied_system_context = [
            message.content for message in request.messages if message.role == "system"
        ]
        if supplied_system_context:
            system_parts.append("CLIENT-SUPPLIED CAMPAIGN INSTRUCTIONS:\n" + "\n\n".join(supplied_system_context))
        campaign_context = render_campaign_context(request.campaign)
        if campaign_context:
            system_parts.append(campaign_context)
        player_character_names = infer_player_controlled_names(request.messages)
        if request.campaign:
            player_character_names.update(
                character.name
                for character in request.campaign.characters
                if "player" in character.description.casefold()
            )
        if player_character_names:
            system_parts.append(
                "LIKELY PLAYER-CONTROLLED CHARACTERS: "
                + ", ".join(sorted(player_character_names))
                + "\nDo not invent dialogue, feelings, bodily reactions, or follow-up actions for them."
            )
        # Repeat the data boundary last so custom style instructions cannot blur canon channels.
        system_parts.append(CHANNEL_BOUNDARY_PROMPT)

        messages = [
            ChatMessage(role="system", content="\n\n".join(system_parts)),
            *prepare_story_history(request.messages),
        ]
        player_input = next(
            (
                message.content
                for message in reversed(request.messages)
                if message.role == "user"
            ),
            "",
        )
        result = await self.provider.generate(
            messages=messages,
            model=model,
            temperature=request.temperature,
        )
        if self.transcript_recorder:
            self.transcript_recorder.record(
                "story_model_output", model=result.model, raw_text=result.text
            )
        output = parse_narrative_output(result.text)
        if director.narrative_style == "cinematic":
            output.narrative = shape_cinematic_paragraphs(output.narrative)
        all_player_input = "\n".join(
            message.content for message in request.messages if message.role == "user"
        )
        lore_check = await self.lorekeeper.check(
            output.narrative,
            request.campaign,
            player_input=all_player_input,
            player_character_names=player_character_names,
        )
        attempts = 0
        while not lore_check.passed and attempts < self.repair_attempts:
            attempts += 1
            repair = REPAIR_PROMPT.format(
                player_input=player_input,
                issues="\n".join(f"- {issue}" for issue in lore_check.issues),
                draft=result.text,
            )
            result = await self.provider.generate(
                messages=[*messages, ChatMessage(role="user", content=repair)],
                model=model,
                temperature=min(request.temperature, 0.3),
            )
            if self.transcript_recorder:
                self.transcript_recorder.record(
                    "story_repair_output",
                    model=result.model,
                    attempt=attempts,
                    raw_text=result.text,
                )
            output = parse_narrative_output(result.text)
            if director.narrative_style == "cinematic":
                output.narrative = shape_cinematic_paragraphs(output.narrative)
            lore_check = await self.lorekeeper.check(
                output.narrative,
                request.campaign,
                player_input=all_player_input,
                player_character_names=player_character_names,
            )

        if not lore_check.passed and player_character_names:
            safeguarded = remove_invented_player_dialogue(
                output.narrative,
                all_player_input,
                player_character_names,
            )
            if safeguarded != output.narrative:
                output.narrative = safeguarded
                lore_check = await self.lorekeeper.check(
                    output.narrative,
                    request.campaign,
                    player_input=all_player_input,
                    player_character_names=player_character_names,
                )

        lore_check.repair_attempts = attempts
        lore_check.repaired = attempts > 0 and lore_check.passed
        return GenerateResponse(
            response=render_player_response(output.narrative, output.dm_commentary),
            narrative=output.narrative,
            dm_commentary=output.dm_commentary,
            proposals=filter_grounded_proposals(output.narrative, output.state_proposals),
            lore_check=lore_check,
            provider=self.provider.id,
            model=result.model,
        )


def render_player_response(narrative: str, dm_commentary: str) -> str:
    """Backward-compatible text for clients that cannot render separate channels yet."""
    if not dm_commentary.strip():
        return narrative
    if not narrative.strip():
        return f"🎲 DM — {dm_commentary.strip()}"
    return f"{narrative.rstrip()}\n\n---\n\n🎲 DM — {dm_commentary.strip()}"


def filter_grounded_proposals(
    narrative: str, proposals: list[CanonProposal]
) -> list[CanonProposal]:
    """Reject any proposal without literal evidence in the canonical channel."""
    canonical_text = normalize_utf8(narrative).casefold()
    return [
        proposal
        for proposal in proposals
        if proposal.evidence_quote.strip()
        and normalize_utf8(proposal.evidence_quote).strip().casefold() in canonical_text
    ]


def infer_player_controlled_names(messages: list[ChatMessage]) -> set[str]:
    """Infer explicit third-person player framing used by Chronicle's action composer."""
    user_text = "\n".join(message.content for message in messages if message.role == "user")
    action_verbs = (
        "says|asks|looks|reaches|grabs|pulls|steps|walks|runs|turns|nods|shakes|"
        "touches|kisses|hold|holds|thinks|suggests|answers|whispers|shouts|moves|raises|lowers"
    )
    inferred = set(
        re.findall(rf"\b([A-Z][a-z]{{1,30}})\s+(?:then\s+)?(?:{action_verbs})\b", user_text)
    )
    for first, second in re.findall(
        rf"\b([A-Z][a-z]{{1,30}})\s+and\s+([A-Z][a-z]{{1,30}})\s+(?:both\s+)?(?:{action_verbs})\b",
        user_text,
    ):
        inferred.update((first, second))
    return inferred


def prepare_story_history(messages: list[ChatMessage], limit: int = 6) -> list[ChatMessage]:
    """Keep recent story context while removing old transport envelopes and DM asides."""
    cleaned: list[ChatMessage] = []
    for message in messages:
        if message.role == "system":
            continue
        content = message.content
        if message.role == "assistant":
            stripped = content.lstrip()
            if stripped.startswith(("{", "```")):
                parsed = parse_narrative_output(content)
                content = parsed.narrative
            commentary_marker = "\n\n---\n\n🎲 DM —"
            if commentary_marker in content:
                content = content.split(commentary_marker, 1)[0].rstrip()
        cleaned.append(ChatMessage(role=message.role, content=content))
    return cleaned[-limit:]


def shape_cinematic_paragraphs(narrative: str) -> str:
    """Restore readable cinematic beats when a local model returns one dense paragraph."""
    if len(narrative) < 180 or "\n\n" in narrative:
        return narrative
    shaped = re.sub(r'([.!?]["”]?)\s+(?=[A-Z])', r"\1\n\n", narrative)
    return shaped.strip()


def remove_invented_player_dialogue(
    narrative: str, player_input: str, player_character_names: set[str]
) -> str:
    """Final deterministic guard when a small model repeats an agency violation after repair."""
    source = player_input.casefold()
    kept: list[str] = []
    for paragraph in re.split(r"\n\s*\n", narrative):
        violates = False
        for name in player_character_names:
            if name.casefold() not in paragraph.casefold():
                continue
            quotes = re.findall(r'"([^"\n]{2,})"|“([^”\n]{2,})”', paragraph)
            quotes += [
                (quote, "")
                for quote in re.findall(r"(?<!\w)'([^'\n]{2,})'(?!\w)", paragraph)
            ]
            for quote_parts in quotes:
                quote = next((part for part in quote_parts if part), "").strip().casefold()
                if quote and quote not in source:
                    violates = True
                    break
            if violates:
                break
        if not violates:
            kept.append(paragraph)
    return "\n\n".join(kept).strip()
