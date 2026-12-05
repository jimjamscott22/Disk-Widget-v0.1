from __future__ import annotations

import fcntl
import os
from pathlib import Path
from typing import IO


def lock_path() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/disk-widget-{os.getuid()}"
    Path(base).mkdir(parents=True, exist_ok=True)
    return Path(base) / "disk-widget.lock"


def acquire(path: Path | None = None) -> IO[str] | None:
    """Return an open, locked file to keep alive, or None if another copy runs."""
    f = open(path or lock_path(), "w")  # noqa: SIM115 - must outlive this call
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f
