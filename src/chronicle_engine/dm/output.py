from __future__ import annotations

import json

from pydantic import ValidationError

from chronicle_engine.schemas import NarrativeOutput
from chronicle_engine.text import normalize_utf8


def parse_narrative_output(text: str) -> NarrativeOutput:
    """Parse the v0.2 envelope while remaining compatible with plain-text providers."""
    cleaned = text.strip()
    if cleaned.startswith("```json") and cleaned.endswith("```"):
        cleaned = cleaned[7:-3].strip()
    elif cleaned.startswith("```") and cleaned.endswith("```"):
        cleaned = cleaned[3:-3].strip()

    try:
        payload = json.loads(cleaned)
        return NarrativeOutput.model_validate(payload)
    except (json.JSONDecodeError, ValidationError, TypeError):
        recovered = recover_json_string_field(cleaned, "narrative")
        if recovered is not None:
            return NarrativeOutput(narrative=normalize_utf8(recovered).strip())
        return NarrativeOutput(narrative=normalize_utf8(text).strip())


def recover_json_string_field(text: str, field: str) -> str | None:
    """Salvage player-facing text from a truncated envelope without leaking JSON."""
    marker = f'"{field}"'
    marker_index = text.find(marker)
    if marker_index < 0:
        return None
    colon_index = text.find(":", marker_index + len(marker))
    quote_index = text.find('"', colon_index + 1)
    if colon_index < 0 or quote_index < 0:
        return None

    escaped = False
    chars: list[str] = []
    for char in text[quote_index + 1 :]:
        if escaped:
            chars.extend(("\\", char))
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == '"':
            break
        else:
            chars.append(char)
    if not chars:
        return None
    encoded = "".join(chars)
    encoded = encoded.removesuffix("\\")
    try:
        return json.loads(f'"{encoded}"')
    except json.JSONDecodeError:
        return encoded.replace("\\n", "\n").replace('\\"', '"')
