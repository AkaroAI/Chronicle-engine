from __future__ import annotations

import re

from chronicle_engine.schemas import CampaignContext, LoreCheck


class Lorekeeper:
    """Fast, deterministic checks before any model-assisted repair pass."""

    _agency_phrases = (
        "you decide to ",
        "you choose to ",
        "you agree to ",
        "you feel ",
        "you think ",
        "you say,",
        "you confess ",
    )

    async def check(self, response: str, campaign: CampaignContext | None) -> LoreCheck:
        normalized = response.strip()
        if not normalized:
            return LoreCheck(passed=False, confidence=1.0, issues=["Empty storyteller response."])

        issues: list[str] = []
        lowered = normalized.casefold()
        # NPC dialogue naturally contains phrases such as "you think" and "you feel".
        # Agency checks apply to narrator assertions, not quoted character speech.
        narrator_only = re.sub(
            r'"[^"\n]*"|“[^”\n]*”|(?<!\w)\u0027[^\u0027\n]+\u0027(?!\w)', "", lowered
        )
        for phrase in self._agency_phrases:
            if phrase in narrator_only:
                issues.append(f"Possible player-agency violation: '{phrase.strip()}'.")

        # A secret appearing verbatim is a high-signal leak. This is deliberately
        # conservative; semantic contradiction detection can build on this boundary.
        if campaign:
            for character in campaign.characters:
                for secret in character.secrets:
                    if len(secret.strip()) >= 8 and secret.casefold() in lowered:
                        issues.append(f"Possible secret leak involving {character.name}.")

        return LoreCheck(
            passed=not issues,
            confidence=0.9 if issues else (0.75 if campaign else 0.6),
            issues=issues,
        )
