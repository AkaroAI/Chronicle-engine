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
        return NarrativeOutput(narrative=normalize_utf8(text).strip())
