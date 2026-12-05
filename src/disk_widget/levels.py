from __future__ import annotations

from enum import Enum


class Level(str, Enum):
    OK = "ok"
    WARN = "warn"
    CRIT = "crit"
    ERROR = "error"


def level_for(percent: int, warn: int = 80, crit: int = 90) -> Level:
    if not 0 < warn < crit <= 100:
        raise ValueError(f"need 0 < warn < crit <= 100, got warn={warn} crit={crit}")
    if percent >= crit:
        return Level.CRIT
    if percent >= warn:
        return Level.WARN
    return Level.OK
