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

    async def check(
        self,
        response: str,
        campaign: CampaignContext | None,
        *,
        player_input: str = "",
        player_character_names: set[str] | None = None,
    ) -> LoreCheck:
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

        source_dialogue = player_input.casefold()
        for name in player_character_names or set():
            for paragraph in re.split(r"\n\s*\n", normalized):
                if name.casefold() not in paragraph.casefold():
                    continue
                quotes = re.findall(r'"([^"\n]{2,})"|“([^”\n]{2,})”', paragraph)
                quotes += [
                    (quote, "")
                    for quote in re.findall(r"(?<!\w)'([^'\n]{2,})'(?!\w)", paragraph)
                ]
                for quote_parts in quotes:
                    quote = next((part for part in quote_parts if part), "")
                    if quote.strip().casefold() not in source_dialogue:
                        issues.append(
                            f"Possible invented dialogue for player-controlled character {name}."
                        )
                        break

        movement = (
            r"(?:walk(?:s|ed|ing)?|travel(?:s|ed|ing)?|move(?:s|d|ing)?|"
            r"go(?:es|ne|ing)?|head(?:s|ed|ing)?|leave(?:s|ing)?|left|"
            r"enter(?:s|ed|ing)?|arrive(?:s|d|ing)?|return(?:s|ed|ing)?|step(?:s|ped|ping)?)"
        )
        input_has_movement = re.search(rf"\b{movement}\b", source_dialogue)
        if not input_has_movement:
            for name in player_character_names or set():
                if re.search(
                    rf"\b{re.escape(name.casefold())}\b(?:\s+\w+){{0,3}}\s+{movement}\b",
                    narrator_only,
                ):
                    issues.append(
                        f"Possible unrequested movement for player-controlled character {name}."
                    )

        # A secret appearing verbatim is a high-signal leak. This is deliberately
        # conservative; semantic contradiction detection can build on this boundary.
        if campaign:
            for character in campaign.characters:
                for secret in character.secrets:
                    if len(secret.strip()) >= 8 and secret.casefold() in lowered:
                        issues.append(f"Possible secret leak involving {character.name}.")

        issues = list(dict.fromkeys(issues))
        return LoreCheck(
            passed=not issues,
            confidence=0.9 if issues else (0.75 if campaign else 0.6),
            issues=issues,
        )
