"""Single-instance lock, so autostart plus a manual launch never shows two icons."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path
from typing import IO


def lock_path() -> Path:
    """Where the lock lives: $XDG_RUNTIME_DIR, else a per-user cache folder.

    Never a shared folder like /tmp, where another local user could plant a
    directory or symlink at the expected name first.
    """
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        base = Path(runtime)
    else:
        cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
        base = Path(cache) / "disk-widget"
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
    return base / "disk-widget.lock"


def acquire(path: Path | None = None) -> IO[str] | None:
    """Return an open, locked file to keep alive, or None if another copy runs.

    The file is opened without following symlinks and without truncating, so a
    planted symlink can't redirect the open or empty some other file.
    `flock` is released by the kernel when the process exits, even on a crash.
    """
    fd = os.open(path or lock_path(), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    f = os.fdopen(fd, "r+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f
