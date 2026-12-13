#!/usr/bin/env bash
# Start Disk Widget from this checkout. Any arguments go to disk-widget
# (e.g. --once). Works from any directory, and through a symlink.
set -euo pipefail

script_path=$(readlink -f -- "${BASH_SOURCE[0]}")
project_dir=$(dirname -- "$(dirname -- "$script_path")")
venv_python="$project_dir/.venv/bin/python"

fail() {
    echo "disk-widget: $1" >&2
    # Started from the app grid there is no terminal, so also show a notification.
    if [[ ! -t 2 ]] && command -v notify-send >/dev/null 2>&1; then
        notify-send --app-name="Disk Widget" "Disk Widget could not start" "$1" || true
    fi
    exit 1
}

if [[ -x "$venv_python" ]]; then
    exec "$venv_python" -m disk_widget "$@"
fi

if command -v uv >/dev/null 2>&1; then
    exec uv run --project "$project_dir" disk-widget "$@"
fi

fail "no virtual environment at $project_dir/.venv and uv is not on PATH. See README, Installation step 3."
