from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from .levels import level_for


@dataclass(frozen=True)
class Config:
    path: str = "/"
    interval_seconds: int = 30
    warn_percent: int = 80
    crit_percent: int = 90
    label_mode: str = "percent"  # percent | free | both


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "disk-widget"


def load_config(file: Path | None = None) -> Config:
    file = file or config_dir() / "config.toml"
    if not file.exists():
        return Config()
    data = tomllib.loads(file.read_text())
    known = {f.name for f in fields(Config)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown config keys: {sorted(unknown)}")
    cfg = Config(**data)
    if cfg.interval_seconds < 5:
        raise ValueError("interval_seconds must be at least 5")
    if cfg.label_mode not in {"percent", "free", "both"}:
        raise ValueError(f"bad label_mode: {cfg.label_mode!r}")
    level_for(0, cfg.warn_percent, cfg.crit_percent)  # validates thresholds
    return cfg
