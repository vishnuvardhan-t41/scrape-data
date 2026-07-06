#!/usr/bin/env bash
# Create a PostgreSQL dump file, then run push.py against the same database.
#
# Usage:
#   ./push_with_pg_dump.sh 'postgresql://user:pass@host:5432/db' 30d
#   ./push_with_pg_dump.sh "$POSTGRES_URL" 30d

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ "${1:-}" = "" ]; then
    echo "Usage: $0 <postgres-url> [since]" >&2
    exit 1
fi

CENTRAL_URL="$1"
SINCE="${2:-30d}"

case "$CENTRAL_URL" in
    postgresql://*|postgres://*)
        ;;
    *)
        echo "ERROR: first argument must be a PostgreSQL URL" >&2
        exit 1
        ;;
esac

if ! command -v pg_dump >/dev/null 2>&1; then
    echo "ERROR: pg_dump is not installed" >&2
    exit 1
fi

PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" >/dev/null 2>&1; then
        version=$("$cmd" -c "import sys; print(sys.version_info >= (3,11))" 2>/dev/null)
        if [ "$version" = "True" ]; then
            PYTHON="$cmd"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3.11+ not found." >&2
    exit 1
fi

if [ ! -d ".venv" ]; then
    "$PYTHON" -m venv .venv
fi

VENV_PIP=".venv/bin/pip"
VENV_PYTHON=".venv/bin/python"

"$VENV_PIP" install -q -r requirements.txt

host_port_and_path="${CENTRAL_URL#*://}"
host_port_and_path="${host_port_and_path#*@}"
dump_base="${host_port_and_path%%/*}"
dump_base="${dump_base//:/_}"
dump_file="${dump_base}.pg_dump.sql"

echo "[dump] Writing PostgreSQL dump to ${dump_file}"
pg_dump --no-owner --no-privileges --file "$dump_file" "$CENTRAL_URL"

echo "[push] Running push.py --central <url> --since ${SINCE}"
"$VENV_PYTHON" push.py --central "$CENTRAL_URL" --since "$SINCE"
