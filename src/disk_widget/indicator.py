"""The only GTK code. Kept thin: all decisions live in view.py."""
from __future__ import annotations

import shutil
import signal
import subprocess
import sys
from importlib.resources import files

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as AppIndicator
from gi.repository import GLib, Gtk

from . import single
from .config import Config
from .usage import read_usage
from .view import build_view

LABEL_GUIDE = "100% · 999G free"  # widest label, keeps the bar from jumping


class DiskIndicator:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.ind = AppIndicator.Indicator.new(
            "disk-widget", "disk-widget-ok",
            AppIndicator.IndicatorCategory.HARDWARE,
        )
        self.ind.set_icon_theme_path(str(files("disk_widget") / "icons"))
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE)

        self.menu = Gtk.Menu()
        self.info_items = [self._add_item("", None, sensitive=False) for _ in range(4)]
        self.menu.append(Gtk.SeparatorMenuItem())
        self._add_item("Refresh now", lambda *_: self.refresh())
        if shutil.which("baobab"):
            self._add_item("Open Disk Usage Analyzer",
                           lambda *_: subprocess.Popen(["baobab", self.cfg.path]))
        self.menu.append(Gtk.SeparatorMenuItem())
        self._add_item("Quit", lambda *_: Gtk.main_quit())
        self.menu.show_all()
        self.ind.set_menu(self.menu)  # an indicator with no menu is never shown

        self.refresh()
        GLib.timeout_add_seconds(cfg.interval_seconds, self._tick)

    def _add_item(self, text, callback, sensitive=True):
        item = Gtk.MenuItem(label=text)
        item.set_sensitive(sensitive)
        if callback:
            item.connect("activate", callback)
        self.menu.append(item)
        return item

    def _tick(self) -> bool:
        self.refresh()
        return True  # keep the timer running

    def refresh(self) -> None:
        try:
            view = build_view(read_usage(self.cfg.path), self.cfg)
        except OSError as e:
            view = build_view(None, self.cfg, str(e))
        self.ind.set_icon_full(view.icon_name, f"Disk {view.level.value}")
        self.ind.set_label(view.label, LABEL_GUIDE)
        self.ind.set_title(f"Disk: {view.label}")
        for item, text in zip(self.info_items, (*view.lines, "", "", ""), strict=False):
            item.set_label(text)
            item.set_visible(bool(text))


def run(cfg: Config) -> int:
    lock = single.acquire()
    if lock is None:
        print("disk-widget is already running.", file=sys.stderr)
        return 0
    DiskIndicator(cfg)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, Gtk.main_quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, Gtk.main_quit)
    Gtk.main()
    lock.close()
    return 0
