from __future__ import annotations

import argparse
import sys

from . import autostart
from .config import load_config
from .fmt import summary
from .levels import Level, level_for
from .usage import read_usage

EXIT_CODES = {Level.OK: 0, Level.WARN: 1, Level.CRIT: 2, Level.ERROR: 3}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="disk-widget",
                                description="Top-bar disk usage indicator for /")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--once", action="store_true",
                   help="print usage and exit (exit code 0 ok, 1 warn, 2 crit, 3 error)")
    g.add_argument("--install-autostart", action="store_true")
    g.add_argument("--uninstall-autostart", action="store_true")
    args = p.parse_args(argv)

    if args.install_autostart:
        print(f"Wrote {autostart.install()}")
        return 0
    if args.uninstall_autostart:
        print("Removed." if autostart.uninstall() else "Nothing to remove.")
        return 0

    cfg = load_config()
    if args.once:
        try:
            u = read_usage(cfg.path)
        except OSError as e:
            print(f"disk-widget: cannot read {cfg.path}: {e}", file=sys.stderr)
            return EXIT_CODES[Level.ERROR]
        lvl = level_for(u.percent, cfg.warn_percent, cfg.crit_percent)
        print(f"{summary(u)}  [{lvl.value}]")
        return EXIT_CODES[lvl]

    from .indicator import run  # only this path needs GTK
    return run(cfg)
