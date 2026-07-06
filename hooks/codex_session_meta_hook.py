#!/usr/bin/env python3
"""
Single-session Codex hook.

Parses one Codex JSONL file and upserts its normalized session_meta into the
existing central store. This is trigger-oriented ingestion; metrics stay in the
normal batch/compute path.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from central_store import CentralStore
from collectors import discover
from collectors.codex import sessions as codex_sessions

logger = logging.getLogger(__name__)


def _load_dotenv() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def run_hook(
    path: str | Path,
    central_db=None,
    include_turns: bool = False,
    include_segments: bool = False,
    developer_map: list[dict] | None = None,
    home: Path | None = None,
) -> dict:
    """
    Parse one Codex session file and upsert its normalized records.

    Returns a small summary dict for CLI/tests.
    """
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Codex session file not found: {p}")

    codex_dir = codex_sessions.owning_codex_dir(p, home=home)
    if codex_dir is None:
        raise ValueError(f"Unsupported Codex session path: {p}")

    dev_map = developer_map or discover.build_developer_map(home=home)
    codex_sessions.augment_developer_map(dev_map, home=home)

    raw = codex_sessions.collect_one(p, developer_map=dev_map, home=home)
    if not raw["session_metas"]:
        raise ValueError(f"No usable Codex session metadata parsed from: {p}")

    store = CentralStore(central_db)
    try:
        store.upsert_developers(dev_map)
        payload = {
            "session_metas": raw["session_metas"],
            "turn_events": raw["turn_events"] if include_turns else [],
            "busy_segments": raw["busy_segments"] if include_segments else [],
            "facets": {},
            "app_state": {},
            "plans": {},
            "agent_tasks": {},
        }
        inserted = store.push(payload, force=True)
    finally:
        store.close()

    meta = raw["session_metas"][0]
    return {
        "session_id": meta["session_id"],
        "codex_dir": str(codex_dir),
        "inserted": inserted,
        "included_turns": include_turns,
        "included_segments": include_segments,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Upsert one Codex session into the central store")
    parser.add_argument("--path", required=True, help="Path to a Codex session JSONL file")
    parser.add_argument("--central", default=None,
                        help="SQLite path or PostgreSQL URL. Defaults to POSTGRES_URL env var if set.")
    parser.add_argument("--with-turns", action="store_true",
                        help="Also upsert normalized turn_events for this one session")
    parser.add_argument("--with-segments", action="store_true",
                        help="Also upsert normalized busy_segments for this one session")
    args = parser.parse_args()

    _load_dotenv()
    target = args.central or os.environ.get("POSTGRES_URL")
    if not target:
        logger.error("Error: provide --central <path/url> or set POSTGRES_URL env var")
        raise SystemExit(1)

    result = run_hook(
        path=args.path,
        central_db=target,
        include_turns=args.with_turns,
        include_segments=args.with_segments,
    )
    logger.info("[hook] Upserted Codex session %s", result["session_id"])
    logger.info("[hook] Included turns=%s segments=%s",
                result["included_turns"], result["included_segments"])


if __name__ == "__main__":
    main()
