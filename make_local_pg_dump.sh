#!/usr/bin/env bash
# Start a local PostgreSQL container, push local scrape data into it,
# then create a PostgreSQL dump file from that local database.
#
# Usage:
#   ./make_local_pg_dump.sh
#   ./make_local_pg_dump.sh 30d

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

SINCE="${1:-30d}"
PG_CONTAINER="${PG_CONTAINER:-scrape-data-pg}"
PG_PORT="${PG_PORT:-55432}"
PG_USER="${PG_USER:-scrape}"
PG_PASSWORD="${PG_PASSWORD:-scrapepass}"
PG_DB="${PG_DB:-scrape_data_local}"
PG_IMAGE="${PG_IMAGE:-postgres:16}"
LOCAL_URL="postgresql://${PG_USER}:${PG_PASSWORD}@localhost:${PG_PORT}/${PG_DB}"
DUMP_FILE="${PG_DB}.dump"

require_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "ERROR: missing required command: $1" >&2
        exit 1
    fi
}

require_cmd docker
require_cmd pg_dump
require_cmd pg_isready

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

container_exists() {
    docker ps -a --format '{{.Names}}' | grep -Fx "$PG_CONTAINER" >/dev/null 2>&1
}

container_running() {
    docker ps --format '{{.Names}}' | grep -Fx "$PG_CONTAINER" >/dev/null 2>&1
}

if container_exists; then
    if ! container_running; then
        echo "[pg] Starting existing container ${PG_CONTAINER}"
        docker start "$PG_CONTAINER" >/dev/null
    else
        echo "[pg] Reusing running container ${PG_CONTAINER}"
    fi
else
    echo "[pg] Creating container ${PG_CONTAINER}"
    docker run -d \
        --name "$PG_CONTAINER" \
        -e POSTGRES_USER="$PG_USER" \
        -e POSTGRES_PASSWORD="$PG_PASSWORD" \
        -e POSTGRES_DB="$PG_DB" \
        -p "${PG_PORT}:5432" \
        "$PG_IMAGE" >/dev/null
fi

echo "[pg] Waiting for PostgreSQL on localhost:${PG_PORT}"
for _ in $(seq 1 60); do
    if pg_isready -h localhost -p "$PG_PORT" -U "$PG_USER" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done

if ! pg_isready -h localhost -p "$PG_PORT" -U "$PG_USER" >/dev/null 2>&1; then
    echo "ERROR: PostgreSQL did not become ready" >&2
    exit 1
fi

if [ ! -d ".venv" ]; then
    "$PYTHON" -m venv .venv
fi

VENV_PIP=".venv/bin/pip"
VENV_PYTHON=".venv/bin/python"

echo "[push] Installing dependencies"
"$VENV_PIP" install -q -r requirements.txt

echo "[push] Loading local data into ${LOCAL_URL}"
"$VENV_PYTHON" push.py --central "$LOCAL_URL" --since "$SINCE"

echo "[dump] Writing ${DUMP_FILE}"
PGPASSWORD="$PG_PASSWORD" pg_dump -Fc \
    -h localhost \
    -p "$PG_PORT" \
    -U "$PG_USER" \
    -d "$PG_DB" \
    -f "$DUMP_FILE"

echo "[done] Database URL: ${LOCAL_URL}"
echo "[done] Dump file   : ${SCRIPT_DIR}/${DUMP_FILE}"
