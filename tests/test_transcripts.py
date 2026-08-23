from __future__ import annotations

import json
from pathlib import Path

from chronicle_engine.transcripts import TranscriptRecorder


def test_disabled_recorder_writes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "transcripts.jsonl"
    TranscriptRecorder(False, str(path)).record("request", content="private")
    assert not path.exists()


def test_enabled_recorder_writes_utf8_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "transcripts.jsonl"
    TranscriptRecorder(True, str(path)).record("response", content="Asira — café 🌙")
    entry = json.loads(path.read_text(encoding="utf-8"))
    assert entry["event"] == "response"
    assert entry["content"] == "Asira — café 🌙"


def test_recorder_rotates_bounded_local_log(tmp_path: Path) -> None:
    path = tmp_path / "transcripts.jsonl"
    recorder = TranscriptRecorder(True, str(path), max_bytes=150)
    recorder.record("response", content="first" * 30)
    recorder.record("response", content="second" * 30)
    assert path.exists()
    assert path.with_suffix(".jsonl.previous").exists()
