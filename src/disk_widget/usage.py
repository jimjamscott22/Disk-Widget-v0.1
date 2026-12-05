"""Read disk usage the same way `df` does. Pure Python, no GTK."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class DiskUsage:
    path: str
    total: int  # bytes, whole filesystem (f_blocks)
    used: int   # bytes, f_blocks - f_bfree (includes nothing reserved)
    free: int   # bytes, available to a normal user (f_bavail)

    @property
    def percent(self) -> int:
        """Use% exactly like df: used / (used + avail), rounded UP."""
        denom = self.used + self.free
        if denom == 0:
            return 0
        return math.ceil(self.used * 100 / denom)


def read_usage(path: str = "/") -> DiskUsage:
    st = os.statvfs(path)
    total = st.f_blocks * st.f_frsize
    used = (st.f_blocks - st.f_bfree) * st.f_frsize
    free = st.f_bavail * st.f_frsize
    return DiskUsage(path=path, total=total, used=used, free=free)
