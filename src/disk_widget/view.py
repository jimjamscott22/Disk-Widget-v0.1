"""Turn a reading into exactly what the top bar shows. No GTK here."""
from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .fmt import human, label
from .levels import Level, level_for
from .usage import DiskUsage


@dataclass(frozen=True)
class View:
    level: Level
    label: str
    icon_name: str
    lines: tuple[str, ...]  # read-only rows at the top of the menu


def build_view(u: DiskUsage | None, cfg: Config, error: str = "") -> View:
    if u is None:
        return View(Level.ERROR, "?", "disk-widget-error",
                    (f"Can't read {cfg.path}", error or "unknown error"))
    lvl = level_for(u.percent, cfg.warn_percent, cfg.crit_percent)
    return View(
        level=lvl,
        label=label(u, cfg.label_mode),
        icon_name=f"disk-widget-{lvl.value}",
        lines=(
            f"{cfg.path}  ·  {u.percent}% used",
            f"Used  {human(u.used)}",
            f"Free  {human(u.free)}",
            f"Size  {human(u.total)}",
        ),
    )
