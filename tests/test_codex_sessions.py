import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collectors.codex import sessions as codex_sessions  # noqa: E402


def _write_codex_session(base: Path, rel_path: str, records: list[dict]) -> Path:
    path = base / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return path


def test_codex_collect_uses_task_lifecycle_custom_tools_and_patch_signals(tmp_path: Path):
    home = tmp_path / "home"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/07/03/rollout.jsonl",
        [
            {
                "timestamp": "2026-07-03T06:00:00Z",
                "type": "session_meta",
                "payload": {
                    "id": "S1",
                    "timestamp": "2026-07-03T06:00:00Z",
                    "git": {
                        "commit_hash": "bd57e7421684a800af3d06c97e1040e123313389",
                        "branch": "master",
                        "repository_url": "https://github.com/openai/scrape-data.git",
                    },
                },
            },
            {
                "timestamp": "2026-07-03T06:00:01Z",
                "type": "event_msg",
                "payload": {
                    "type": "task_started",
                    "turn_id": "T1",
                    "started_at": 1783058401,
                },
            },
            {
                "timestamp": "2026-07-03T06:00:02Z",
                "type": "turn_context",
                "payload": {
                    "turn_id": "T1",
                    "cwd": "/tmp/project",
                    "approval_policy": "on-request",
                    "collaboration_mode": {"mode": "default"},
                },
            },
            {
                "timestamp": "2026-07-03T06:00:03Z",
                "type": "event_msg",
                "payload": {"type": "user_message", "message": "hello"},
            },
            {
                "timestamp": "2026-07-03T06:00:04Z",
                "type": "response_item",
                "payload": {
                    "type": "custom_tool_call",
                    "name": "exec_command",
                    "input": {"cmd": "git commit -m test && git push"},
                },
            },
            {
                "timestamp": "2026-07-03T06:00:05Z",
                "type": "response_item",
                "payload": {
                    "type": "function_call",
                    "name": "apply_patch",
                    "arguments": "*** Begin Patch\n*** Update File: src/main.py\n+print('x')\n-print('y')\n*** End Patch\n",
                },
            },
            {
                "timestamp": "2026-07-03T06:00:06Z",
                "type": "event_msg",
                "payload": {
                    "type": "patch_apply_end",
                    "patch": "*** Update File: src/extra.ts\n+const x = 1;\n-const y = 2;\n",
                },
            },
            {
                "timestamp": "2026-07-03T06:00:07Z",
                "type": "response_item",
                "payload": {
                    "type": "custom_tool_call_output",
                    "output": "exited with code 2",
                },
            },
            {
                "timestamp": "2026-07-03T06:00:08Z",
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {"total_token_usage": {"input_tokens": 10, "output_tokens": 5}},
                },
            },
            {
                "timestamp": "2026-07-03T06:00:09Z",
                "type": "event_msg",
                "payload": {"type": "agent_message", "message": "done", "phase": "final_answer"},
            },
            {
                "timestamp": "2026-07-03T06:00:10Z",
                "type": "event_msg",
                "payload": {
                    "type": "task_complete",
                    "turn_id": "T1",
                    "completed_at": 1783058410,
                    "duration_ms": 9000,
                },
            },
            {
                "timestamp": "2026-07-03T06:00:11Z",
                "type": "event_msg",
                "payload": {"type": "turn_aborted"},
            },
        ],
    )

    raw = codex_sessions.collect_one(session_path, developer_map=[], home=home)

    meta = raw["session_metas"][0]
    turn = raw["turn_events"][0]
    segment = raw["busy_segments"][0]

    assert meta["project_path"] == "/tmp/project"
    assert meta["git_org"] == "openai"
    assert meta["git_project"] == "scrape-data"
    assert meta["team"] == "openai/scrape-data"
    assert meta["start_dt"].isoformat() == "2026-07-03T06:00:00+00:00"
    assert meta["tool_counts"] == {"exec_command": 1, "apply_patch": 1}
    assert meta["git_commits"] == 1
    assert meta["git_pushes"] == 1
    assert meta["tool_errors"] == 1
    assert meta["user_interruptions"] == 1
    assert meta["input_tokens"] == 10
    assert meta["output_tokens"] == 5
    assert meta["last_prompt_ts"] == "2026-07-03T06:00:03+00:00"
    assert meta["lines_added"] == 2
    assert meta["lines_removed"] == 2
    assert meta["files_modified"] == 2
    assert meta["languages"] == {"py": 1, "ts": 1}

    assert turn["tool_uses"] == ["exec_command", "apply_patch"]
    assert turn["assistant_ts"] == "2026-07-03T06:00:09+00:00"
    assert turn["agent_ms"] == 6000.0
    assert turn["permission_mode"] == "default"

    assert segment["start_ts"] == "2026-07-03T06:00:01+00:00"
    assert segment["end_ts"] == "2026-07-03T06:00:10+00:00"


def test_codex_collect_falls_back_without_task_lifecycle(tmp_path: Path):
    home = tmp_path / "home"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/07/03/rollout-fallback.jsonl",
        [
            {
                "timestamp": "2026-07-03T07:00:00Z",
                "type": "session_meta",
                "payload": {
                    "id": "S2",
                    "timestamp": "2026-07-03T07:00:00Z",
                    "cwd": "/tmp/project",
                },
            },
            {
                "timestamp": "2026-07-03T07:00:01Z",
                "type": "turn_context",
                "payload": {
                    "turn_id": "T2",
                    "approval_policy": "never",
                    "collaboration_mode": {"mode": "default"},
                },
            },
            {
                "timestamp": "2026-07-03T07:00:02Z",
                "type": "event_msg",
                "payload": {"type": "user_message", "message": "fallback"},
            },
            {
                "timestamp": "2026-07-03T07:00:05Z",
                "type": "event_msg",
                "payload": {"type": "agent_message", "message": "done", "phase": "final_answer"},
            },
        ],
    )

    raw = codex_sessions.collect_one(session_path, developer_map=[], home=home)

    turn = raw["turn_events"][0]
    segment = raw["busy_segments"][0]

    assert turn["agent_ms"] == 3000.0
    assert turn["permission_mode"] == "bypassPermissions"
    assert segment["start_ts"] == "2026-07-03T07:00:02+00:00"
    assert segment["end_ts"] == "2026-07-03T07:00:05+00:00"


def test_codex_turn_metrics_ignore_response_item_assistant_and_task_complete(tmp_path: Path):
    home = tmp_path / "home"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/07/03/rollout-turn-metrics.jsonl",
        [
            {
                "timestamp": "2026-07-03T08:00:00Z",
                "type": "session_meta",
                "payload": {"id": "S3", "timestamp": "2026-07-03T08:00:00Z"},
            },
            {
                "timestamp": "2026-07-03T08:00:01Z",
                "type": "event_msg",
                "payload": {"type": "user_message", "message": "question"},
            },
            {
                "timestamp": "2026-07-03T08:00:02Z",
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "mirror only"}],
                },
            },
            {
                "timestamp": "2026-07-03T08:00:03Z",
                "type": "event_msg",
                "payload": {
                    "type": "task_complete",
                    "turn_id": "T3",
                    "completed_at": 1783065603,
                    "duration_ms": 2000,
                },
            },
        ],
    )

    raw = codex_sessions.collect_one(session_path, developer_map=[], home=home)
    turn = raw["turn_events"][0]

    assert turn["user_ts"] == "2026-07-03T08:00:01+00:00"
    assert turn["assistant_ts"] is None
    assert turn["agent_ms"] is None


def test_codex_collect_builds_single_turn_from_event_msg_when_response_items_mirror_it(tmp_path: Path):
    home = tmp_path / "home"
    session_path = _write_codex_session(
        home,
        ".codex/sessions/2026/07/03/rollout-mirrored.jsonl",
        [
            {
                "timestamp": "2026-07-03T09:00:00Z",
                "type": "session_meta",
                "payload": {"id": "S4", "timestamp": "2026-07-03T09:00:00Z"},
            },
            {
                "timestamp": "2026-07-03T09:00:01Z",
                "type": "event_msg",
                "payload": {"type": "user_message", "message": "hello"},
            },
            {
                "timestamp": "2026-07-03T09:00:01Z",
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "hello"}],
                },
            },
            {
                "timestamp": "2026-07-03T09:00:03Z",
                "type": "event_msg",
                "payload": {"type": "agent_message", "message": "done", "phase": "final_answer"},
            },
            {
                "timestamp": "2026-07-03T09:00:03Z",
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "done"}],
                },
            },
        ],
    )

    raw = codex_sessions.collect_one(session_path, developer_map=[], home=home)

    assert len(raw["turn_events"]) == 1
    turn = raw["turn_events"][0]
    assert turn["user_ts"] == "2026-07-03T09:00:01+00:00"
    assert turn["assistant_ts"] == "2026-07-03T09:00:03+00:00"
    assert turn["agent_ms"] == 2000.0
