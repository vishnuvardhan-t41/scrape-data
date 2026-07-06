import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collectors.codex import sessions as codex_sessions  # noqa: E402


def _write_session(base: Path, rel_path: str, session_id: str, prompt: str) -> None:
    path = base / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "timestamp": "2026-06-08T10:00:00Z",
            "type": "session_meta",
            "payload": {"id": session_id, "timestamp": "2026-06-08T10:00:00Z", "cwd": "/tmp/project"},
        },
        {
            "timestamp": "2026-06-08T10:00:01Z",
            "type": "event_msg",
            "payload": {"type": "user_message", "message": prompt},
        },
        {
            "timestamp": "2026-06-08T10:00:02Z",
            "type": "event_msg",
            "payload": {"type": "agent_message", "message": "done", "phase": "final_answer"},
        },
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def test_collect_ignores_broken_codex_roots(tmp_path: Path):
    home = tmp_path / "home"
    _write_session(
        home,
        ".codex/sessions/2026/06/08/live-overlap.jsonl",
        "OVERLAP",
        "live copy",
    )
    _write_session(
        home,
        ".codex.broken.20260608_152723/sessions/2026/06/08/broken-overlap.jsonl",
        "OVERLAP",
        "broken copy",
    )
    _write_session(
        home,
        ".codex.broken.20260608_152723/sessions/2026/06/07/broken-only.jsonl",
        "BROKEN_ONLY",
        "broken only",
    )

    raw = codex_sessions.collect(
        developer_map=[],
        processed_sessions=set(),
        since=datetime(2026, 6, 1, tzinfo=timezone.utc),
        home=home,
    )

    metas = {m["session_id"]: m for m in raw["session_metas"]}
    assert set(metas) == {"OVERLAP"}
    assert metas["OVERLAP"]["claude_dir"] == str(home / ".codex")
    assert len([t for t in raw["turn_events"] if t["session_id"] == "OVERLAP"]) == 1
    assert "BROKEN_ONLY" not in {t["session_id"] for t in raw["turn_events"]}
