#!/usr/bin/env bash
# Add (or with --uninstall, remove) a "Disk Widget" entry in the app grid.
# The entry runs scripts/disk-widget.sh from this checkout.
set -euo pipefail

usage() {
    echo "usage: $(basename -- "$0") [--uninstall]" >&2
    exit 2
}

script_path=$(readlink -f -- "${BASH_SOURCE[0]}")
scripts_dir=$(dirname -- "$script_path")
project_dir=$(dirname -- "$scripts_dir")
apps_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
desktop_file="$apps_dir/disk-widget.desktop"

refresh_menu() {
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$apps_dir" >/dev/null 2>&1 || true
    fi
}

case "${1:-}" in
    "") ;;
    --uninstall)
        if [[ -e "$desktop_file" ]]; then
            rm -f -- "$desktop_file"
            refresh_menu
            echo "Removed $desktop_file"
        else
            echo "Nothing to remove."
        fi
        exit 0
        ;;
    *) usage ;;
esac
[[ $# -le 1 ]] || usage

launcher="$scripts_dir/disk-widget.sh"
icon="$project_dir/src/disk_widget/icons/disk-widget-ok.svg"

# Exec= needs quoting rules for these characters that a plain path never uses;
# refuse rather than write an entry that launches the wrong thing.
if [[ "$launcher" == *[\"\`\$\\]* || "$launcher" == *$'\n'* ]]; then
    echo "install-launcher: project path contains \", \`, \$, \\ or a newline: $project_dir" >&2
    echo "Move the project to a plainer path and rerun." >&2
    exit 1
fi

chmod +x -- "$launcher"
mkdir -p -- "$apps_dir"
cat > "$desktop_file" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Disk Widget
Comment=Top-bar disk usage indicator
Exec="$launcher"
Icon=$icon
Terminal=false
Categories=Utility;System;
Keywords=disk;storage;space;usage;df;
StartupNotify=false
DESKTOP

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$desktop_file"
fi
refresh_menu
echo "Wrote $desktop_file"
echo "Search for \"Disk Widget\" in the app grid. Rerun this script if you move the project."
