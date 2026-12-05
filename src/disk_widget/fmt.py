from __future__ import annotations

import math

from .usage import DiskUsage

_UNITS = ["B", "K", "M", "G", "T", "P"]


def human(n: int) -> str:
    """Match `df -h`: powers of 1024, rounded UP, one decimal below 10."""
    value = float(n)
    unit = 0
    while value >= 1024 and unit < len(_UNITS) - 1:
        value /= 1024
        unit += 1
    if unit == 0:
        return f"{n}B"
    if value < 10:
        value = math.ceil(value * 10) / 10
        if value < 10:
            return f"{value:.1f}{_UNITS[unit]}"
    value = math.ceil(value)
    if value >= 1024 and unit < len(_UNITS) - 1:  # 1023.6G -> 1.0T, like df
        return f"1.0{_UNITS[unit + 1]}"
    return f"{int(value)}{_UNITS[unit]}"


def label(u: DiskUsage, mode: str = "percent") -> str:
    if mode == "percent":
        return f"{u.percent}%"
    if mode == "free":
        return f"{human(u.free)} free"
    if mode == "both":
        return f"{u.percent}% · {human(u.free)} free"
    raise ValueError(f"unknown label mode: {mode!r}")


def summary(u: DiskUsage) -> str:
    return (f"{u.path}  {human(u.used)} used of {human(u.total)}  "
            f"{human(u.free)} free  ({u.percent}%)")
