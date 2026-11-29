#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${SCRIPT_DIR}/src"

exec python3 -m todo_list \
  --host "${TODO_HOST:-127.0.0.1}" \
  --port "${TODO_PORT:-8000}" \
  --data-file "${TODO_DATA_FILE:-${SCRIPT_DIR}/data/tasks.json}" \
  "$@"
