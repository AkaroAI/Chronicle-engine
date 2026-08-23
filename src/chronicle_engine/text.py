from __future__ import annotations

import unicodedata


def normalize_utf8(value: str) -> str:
    """Return stable Unicode text and replace unpaired surrogates safely."""
    repaired = value.encode("utf-8", errors="replace").decode("utf-8")
    return unicodedata.normalize("NFC", repaired.lstrip("\ufeff"))
