import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collectors import session_index  # noqa: E402


def test_session_index_collects_last_prompt_ts(tmp_path: Path):
    claude_dir = tmp_path / ".claude"
    project_dir = claude_dir / "projects" / "-tmp-project"
    project_dir.mkdir(parents=True)

    session_file = project_dir / "session.jsonl"
    session_file.write_text(
        "\n".join(
            [
                '{"sessionId":"S1","timestamp":"2026-07-06T06:00:00Z","type":"user","message":{"content":"first"}}',
                '{"sessionId":"S1","timestamp":"2026-07-06T06:00:05Z","type":"assistant","message":{"content":"ok"}}',
                '{"sessionId":"S1","timestamp":"2026-07-06T06:01:00Z","type":"user","message":{"content":"second"}}',
            ]
        )
        + "\n"
    )

    records = session_index.collect(
        [{"developer_key": "DEV1", "claude_dirs": [str(claude_dir)]}],
        since=datetime(2026, 7, 1, tzinfo=timezone.utc),
    )

    assert len(records) == 1
    assert records[0]["first_prompt"] == "first"
    assert records[0]["last_prompt_ts"] == "2026-07-06T06:01:00+00:00"
