from __future__ import annotations

import os
import sys
from pathlib import Path

DESKTOP_NAME = "disk-widget.desktop"


def autostart_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart" / DESKTOP_NAME


def desktop_quote(arg: str) -> str:
    """Quote one Exec= argument per the Desktop Entry spec (double quotes only)."""
    if arg and not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    escaped = "".join("\\" + c if c in '"`$\\' else c for c in arg)
    return f'"{escaped}"'


def desktop_entry(python: str | None = None) -> str:
    exe = desktop_quote(python or sys.executable)
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Disk Widget\n"
        "Comment=Shows how full the root drive is\n"
        f"Exec={exe} -m disk_widget\n"
        "Icon=drive-harddisk\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=5\n"
        "NoDisplay=true\n"
    )


def install(python: str | None = None) -> Path:
    path = autostart_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(desktop_entry(python))
    return path


def uninstall() -> bool:
    path = autostart_file()
    if path.exists():
        path.unlink()
        return True
    return False
