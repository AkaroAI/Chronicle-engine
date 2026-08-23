from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class TranscriptRecorder:
    """Opt-in local JSONL diagnostics. Never exposed through the Chronicle API."""

    def __init__(self, enabled: bool, path: str, max_bytes: int = 5_000_000) -> None:
        self.enabled = enabled
        self.path = Path(path)
        self.max_bytes = max_bytes
        self._lock = threading.Lock()

    def record(self, event: str, **data: Any) -> None:
        if not self.enabled:
            return
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
            **data,
        }
        line = json.dumps(entry, ensure_ascii=False, default=str) + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._rotate_if_needed(len(line.encode("utf-8")))
            with self.path.open("a", encoding="utf-8", newline="") as stream:
                stream.write(line)

    def _rotate_if_needed(self, incoming_bytes: int) -> None:
        if not self.path.exists() or self.path.stat().st_size + incoming_bytes <= self.max_bytes:
            return
        previous = self.path.with_suffix(self.path.suffix + ".previous")
        previous.unlink(missing_ok=True)
        self.path.replace(previous)
