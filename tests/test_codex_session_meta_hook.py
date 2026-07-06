import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from central_store import CentralStore  # noqa: E402
from collectors.codex import sessions as codex_sessions  # noqa: E402
from hooks.codex_session_meta_hook import run_hook  # noqa: E402


def _write_codex_session(base: Path, rel_path: str, records: list[dict]) -> Path:
    path = base / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return path


def _records(prompt: str = "hello", tool_name: str = "exec_command") -> list[dict]:
    return [
        {
            "timestamp": "2026-06-30T06:00:01Z",
            "type": "session_meta",
            "payload": {
                "id": "S1",
                "timestamp": "2026-06-30T06:00:00Z",
                "cwd": "/tmp/project",
                "source": "cli",
                "model_provider": "openai",
            },
        },
        {
            "timestamp": "2026-06-30T06:00:02Z",
            "type": "turn_context",
            "payload": {
                "turn_id": "T1",
                "cwd": "/tmp/project",
                "approval_policy": "on-request",
                "collaboration_mode": {"mode": "default"},
            },
        },
        {
            "timestamp": "2026-06-30T06:00:03Z",
            "type": "event_msg",
            "payload": {"type": "user_message", "message": prompt},
        },
        {
            "timestamp": "2026-06-30T06:00:04Z",
            "type": "response_item",
            "payload": {
                "type": "function_call",
                "name": tool_name,
                "arguments": '{"cmd":"echo hi"}',
                "call_id": "C1",
            },
        },
        {
            "timestamp": "2026-06-30T06:00:05Z",
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {"total_token_usage": {"input_tokens": 10, "output_tokens": 5}},
            },
        },
        {
            "timestamp": "2026-06-30T06:00:06Z",
            "type": "event_msg",
            "payload": {"type": "agent_message", "message": "done", "phase": "final_answer"},
        },
    ]


def test_collect_one_supports_active_and_archived(tmp_path: Path):
    home = tmp_path / "home"
    active = _write_codex_session(
        home,
        ".codex/sessions/2026/06/30/rollout-active.jsonl",
        _records(prompt="active"),
    )
    archived = _write_codex_session(
        home,
        ".codex/archived_sessions/rollout-archived.jsonl",
        _records(prompt="archived"),
    )

    active_raw = codex_sessions.collect_one(active, developer_map=[], home=home)
    archived_raw = codex_sessions.collect_one(archived, developer_map=[], home=home)

    assert len(active_raw["session_metas"]) == 1
    assert active_raw["session_metas"][0]["first_prompt"] == "active"
    assert len(archived_raw["session_metas"]) == 1
    assert archived_raw["session_metas"][0]["first_prompt"] == "archived"


def test_run_hook_upserts_and_replaces_session_meta(tmp_path: Path):
    home = tmp_path / "home"
    db_path = tmp_path / "central.db"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/06/30/rollout.jsonl",
        _records(prompt="first prompt"),
    )

    result1 = run_hook(session_path, central_db=db_path, home=home)
    assert result1["session_id"] == "S1"

    store = CentralStore(db_path)
    try:
        raw1 = store.pull_raw()
        pragma = store._fetchall("PRAGMA table_info(session_metas)")
    finally:
        store.close()
    metas1 = raw1["session_metas"]
    assert len(metas1) == 1
    assert metas1[0]["source"] == "codex"
    assert metas1[0]["first_prompt"] == "first prompt"
    assert metas1[0]["last_prompt_ts"] == "2026-06-30T06:00:03+00:00"
    assert metas1[0]["input_tokens"] == 10
    assert raw1["turn_events"] == []
    assert raw1["busy_segments"] == []
    assert any(row[1] == "last_prompt_ts" for row in pragma)

    session_path.write_text("".join(json.dumps(r) + "\n" for r in _records(prompt="updated prompt")))
    run_hook(session_path, central_db=db_path, home=home)

    store = CentralStore(db_path)
    try:
        raw2 = store.pull_raw()
    finally:
        store.close()
    metas2 = raw2["session_metas"]
    assert len(metas2) == 1
    assert metas2[0]["first_prompt"] == "updated prompt"


def test_run_hook_can_optionally_include_turns_and_segments(tmp_path: Path):
    home = tmp_path / "home"
    db_path = tmp_path / "central.db"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/06/30/rollout.jsonl",
        _records(prompt="with extras"),
    )

    run_hook(session_path, central_db=db_path, include_turns=True, include_segments=True, home=home)

    store = CentralStore(db_path)
    try:
        raw = store.pull_raw()
    finally:
        store.close()
    assert len(raw["session_metas"]) == 1
    assert len(raw["turn_events"]) == 1
    assert len(raw["busy_segments"]) == 1
