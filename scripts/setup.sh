#!/usr/bin/env bash
# Create (or repair) the project's .venv so it can see Ubuntu's GTK bindings.
# Safe to rerun: a working .venv is kept and only synced.
set -euo pipefail

if [[ $# -gt 0 ]]; then
    echo "usage: $(basename -- "$0")" >&2
    exit 2
fi

script_path=$(readlink -f -- "${BASH_SOURCE[0]}")
project_dir=$(dirname -- "$(dirname -- "$script_path")")
venv="$project_dir/.venv"
# Overridable for the tests; apt installs the bindings for /usr/bin/python3 only.
system_python="${DISK_WIDGET_SYSTEM_PYTHON:-/usr/bin/python3}"

fail() {
    echo "setup: $1" >&2
    exit 1
}

# Succeeds if the given Python can find gi and both typelibs indicator.py needs.
check_bindings() {
    "$1" -c '
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
'
}

command -v uv >/dev/null 2>&1 || fail "uv is not on PATH. See README, Installation."

check_bindings "$system_python" || fail "$system_python cannot load the GTK bindings. Install them, then rerun:
    sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1"

if check_bindings "$venv/bin/python" 2>/dev/null; then
    echo "Keeping $venv (it can see the GTK bindings)."
else
    echo "Building $venv with system packages visible."
    uv venv --clear --python "$system_python" --system-site-packages "$venv"
fi

# Sync the same .venv we checked, whatever the caller's environment says.
UV_PROJECT_ENVIRONMENT="$venv" uv sync --project "$project_dir"

check_bindings "$venv/bin/python" || fail "$venv still cannot load the GTK bindings."
echo "Ready. Start the widget with: $project_dir/scripts/disk-widget.sh"
