# IMPLEMENTATION_PLAN: Disk Widget v1

Read `SPEC.md` first. This plan is test-first: for each step, write the tests, run
them and watch them fail, then write the code and watch them pass. Commit after
each step.

Everything except the GTK step (Step 8) was dry-run in a scratch Ubuntu 24.04
sandbox with uv: all 41 tests pass, ruff is clean, and `disk-widget --once`
printed exactly what `df -h /` printed on that machine. The sandbox has no desktop,
so Steps 8 and 9 are checked by hand on the laptop.

## Ground rules

- **No GTK in tests.** Only `indicator.py` imports `gi`. Every decision (numbers,
  levels, label text, icon name, menu rows) lives in plain modules that tests cover.
- **Use the system Python.** PyGObject and the AppIndicator bindings come from
  Ubuntu's apt packages, not PyPI. Building PyGObject from PyPI needs a pile of `-dev`
  headers and still can't provide the AppIndicator typelib. So the venv is created
  with `--system-site-packages` on `/usr/bin/python3`, and `pyproject.toml` tells uv
  to prefer system Pythons. Dry-run confirmed `uv sync` keeps that setting.
- **No runtime dependencies on PyPI.** Only `pytest` as a dev dependency. Use
  `uv run --with ruff ruff check src tests` for linting rather than adding ruff.
- Installing apt packages and logging out/in happen on Jamie's laptop; ask before
  running `sudo`.

## Step 0: Preflight on the laptop

Run these one at a time and check each answer:

```bash
lsb_release -d                     # expect Ubuntu 24.04 or newer
echo $XDG_SESSION_TYPE             # wayland (x11 is fine too)
/usr/bin/python3 --version         # 3.12 or newer
gnome-extensions list --enabled | grep -i appindicator   # ubuntu-appindicators@ubuntu.com
df -h /                            # note the numbers to compare later
```

If the AppIndicators extension isn't listed, enable it:
`gnome-extensions enable ubuntu-appindicators@ubuntu.com`.

Install the GTK bindings (needs `sudo`; ask Jamie first):

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

If apt can't find the AppIndicator package on a newer release, `apt search ayatana`
shows the current name.

Check they load with the system Python:

```bash
/usr/bin/python3 -c "import gi; gi.require_version('AyatanaAppIndicator3','0.1'); from gi.repository import AyatanaAppIndicator3; print('ok')"
```

Expected: `ok`.

## Step 1: Scaffold with uv

```bash
cd ~/code            # or wherever projects live
uv init --package --name disk-widget disk-widget   # also runs git init
cd disk-widget
rm -f .python-version
mkdir -p tests src/disk_widget/icons
```

Edit `pyproject.toml` **before** creating the venv (if `requires-python` asks for a
newer Python than the system one, uv would quietly build the venv on its own Python
instead, without the GTK bindings):

- set `description = "Top-bar disk usage indicator for Ubuntu"`
- set `requires-python = ">=3.12"`
- append:

```toml
[tool.uv]
python-preference = "only-system"
```

Then create the venv on the system Python and add pytest:

```bash
uv venv --python /usr/bin/python3 --system-site-packages
uv add --dev pytest
```

Check the venv sees system packages:

```bash
grep include-system-site-packages .venv/pyvenv.cfg    # = true
uv sync
grep include-system-site-packages .venv/pyvenv.cfg    # still = true
uv run python -c "import gi; print(gi.__file__)"      # a /usr/lib/python3/dist-packages path
```

Replace `src/disk_widget/__init__.py` and add `__main__.py` (the entry point only
imports the CLI when called, so importing the package stays cheap):

`src/disk_widget/__init__.py`:

```python
def main() -> None:
    from .cli import main as _main
    raise SystemExit(_main())
```

`src/disk_widget/__main__.py`:

```python
from . import main

main()
```

Commit: `chore: scaffold disk-widget with uv`.

## Step 2: Disk reading, levels and formatting

These three small modules are the heart of the app and carry most of the tests.

Write `tests/test_core.py`:

`tests/test_core.py`:

```python
import subprocess

import pytest

from disk_widget.fmt import human, label
from disk_widget.levels import Level, level_for
from disk_widget.usage import DiskUsage, read_usage

GIB = 1024**3


@pytest.mark.parametrize("pct,expected", [
    (0, Level.OK), (79, Level.OK), (80, Level.WARN),
    (89, Level.WARN), (90, Level.CRIT), (100, Level.CRIT),
])
def test_level_boundaries(pct, expected):
    assert level_for(pct) is expected


def test_custom_thresholds():
    assert level_for(70, warn=70, crit=85) is Level.WARN


@pytest.mark.parametrize("warn,crit", [(90, 80), (80, 80), (0, 90), (80, 101)])
def test_bad_thresholds_rejected(warn, crit):
    with pytest.raises(ValueError):
        level_for(50, warn, crit)


def test_percent_rounds_up_like_df():
    # df figures from a real machine: 24% (23.2 rounded up)
    u = DiskUsage("/", 270553174016, 9372372992, 30999707648)
    assert u.percent == 24


def test_percent_ignores_reserved_blocks():
    # 100G fs, 5G reserved for root, 95G used -> user sees 100% full
    u = DiskUsage("/", 100 * GIB, 95 * GIB, 0)
    assert u.percent == 100


def test_percent_empty_fs():
    assert DiskUsage("/", 0, 0, 0).percent == 0


@pytest.mark.parametrize("n,expected", [
    (512, "512B"), (8.728 * GIB, "8.8G"), (28.87 * GIB, "29G"),
    (251.97 * GIB, "252G"), (9.99 * GIB, "10G"), (1023.6 * GIB, "1.0T"),
])
def test_human_matches_df(n, expected):
    assert human(int(n)) == expected


def test_label_modes():
    u = DiskUsage("/", 250 * GIB, 200 * GIB, 38 * GIB)
    assert label(u) == "85%"
    assert label(u, "free") == "38G free"
    assert label(u, "both") == "85% · 38G free"
    with pytest.raises(ValueError):
        label(u, "nope")


def test_read_usage_matches_df_on_this_machine():
    out = subprocess.run(["df", "-B1", "--output=used,avail,pcent", "/"],
                         capture_output=True, text=True, check=True).stdout
    used, _avail, pcent = out.splitlines()[1].split()
    u = read_usage("/")
    # disk can change a little between the two calls
    assert abs(u.used - int(used)) < 64 * 1024**2
    assert abs(u.percent - int(pcent.rstrip("%"))) <= 1


def test_read_usage_missing_path():
    with pytest.raises(OSError):
        read_usage("/definitely/not/here")
```

Run `uv run pytest -q tests/test_core.py`: it fails at import (no modules yet).

Write `src/disk_widget/usage.py`. Note the percent formula: it must be
`used / (used + free)` rounded **up**, like `df`, not `used / total`.

`src/disk_widget/usage.py`:

```python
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
```

Write `src/disk_widget/levels.py`:

`src/disk_widget/levels.py`:

```python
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
```

Write `src/disk_widget/fmt.py`. Rounding up (not to nearest) is what makes `8.73G`
print as `8.8G`, the same as `df -h`.

`src/disk_widget/fmt.py`:

```python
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
```

Run again. Expected: **23 passed**. The last-but-one test compares against the real
`df` on the laptop, so it proves the formula on Jamie's actual drive.

Commit: `feat: read disk usage like df, with levels and df-style sizes`.

## Step 3: Config file

Write `tests/test_config.py`:

`tests/test_config.py`:

```python
import pytest

from disk_widget.config import Config, load_config


def test_defaults_when_no_file(tmp_path):
    assert load_config(tmp_path / "missing.toml") == Config()


def test_reads_overrides(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('interval_seconds = 60\nwarn_percent = 75\nlabel_mode = "both"\n')
    cfg = load_config(f)
    assert (cfg.interval_seconds, cfg.warn_percent, cfg.crit_percent) == (60, 75, 90)
    assert cfg.label_mode == "both"


@pytest.mark.parametrize("body", [
    "interval_seconds = 1\n", 'label_mode = "huge"\n',
    "warn_percent = 95\n", "typo_key = 3\n",
])
def test_rejects_bad_config(tmp_path, body):
    f = tmp_path / "c.toml"
    f.write_text(body)
    with pytest.raises(ValueError):
        load_config(f)
```

Run: fails at import. Write `src/disk_widget/config.py` (stdlib `tomllib`, no
dependency):

`src/disk_widget/config.py`:

```python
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
```

Expected: **6 passed** (29 total).

Commit: `feat: optional TOML config with validation`.

## Step 4: View model (what the top bar shows)

This is the seam that keeps GTK thin: given a reading (or an error), it returns the
label, icon name and menu rows. The indicator just copies them onto the screen.

Write `tests/test_view.py`:

`tests/test_view.py`:

```python
from disk_widget.config import Config
from disk_widget.levels import Level
from disk_widget.usage import DiskUsage
from disk_widget.view import build_view

GIB = 1024**3


def usage(used_gib, free_gib):
    return DiskUsage("/", 250 * GIB, used_gib * GIB, free_gib * GIB)


def test_ok_view():
    v = build_view(usage(100, 138), Config())
    assert (v.level, v.label, v.icon_name) == (Level.OK, "43%", "disk-widget-ok")
    assert v.lines[2] == "Free  138G"


def test_warn_and_crit_icons():
    assert build_view(usage(200, 38), Config()).icon_name == "disk-widget-warn"
    assert build_view(usage(220, 18), Config()).icon_name == "disk-widget-crit"


def test_error_view():
    v = build_view(None, Config(), "No such file")
    assert (v.level, v.label, v.icon_name) == (Level.ERROR, "?", "disk-widget-error")
    assert "No such file" in v.lines


def test_label_mode_flows_through():
    assert build_view(usage(100, 138), Config(label_mode="free")).label == "138G free"
```

Write `src/disk_widget/view.py`:

`src/disk_widget/view.py`:

```python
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
```

Expected: **4 passed** (33 total).

Commit: `feat: view model for label, icon and menu rows`.

## Step 5: Single-instance lock

Autostart plus a manual launch would otherwise put two icons in the top bar.

Write `tests/test_single.py`:

`tests/test_single.py`:

```python
from disk_widget.single import acquire


def test_second_copy_is_refused(tmp_path):
    lock = tmp_path / "w.lock"
    first = acquire(lock)
    assert first is not None
    assert acquire(lock) is None
    first.close()
    again = acquire(lock)
    assert again is not None
    again.close()
```

Write `src/disk_widget/single.py`. `flock` is released by the kernel when the
process exits, even on a crash, so there's no stale-lock cleanup to write.

`src/disk_widget/single.py`:

```python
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
```

Expected: **1 passed** (34 total).

Commit: `feat: single-instance lock`.

## Step 6: Autostart entry

Write `tests/test_autostart.py`:

`tests/test_autostart.py`:

```python
import pytest

from disk_widget import autostart


def test_autostart_install_and_uninstall(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = autostart.install(python="/home/j/My Code/.venv/bin/python")
    assert path == tmp_path / "autostart" / "disk-widget.desktop"
    text = path.read_text()
    assert 'Exec="/home/j/My Code/.venv/bin/python" -m disk_widget' in text
    assert "X-GNOME-Autostart-enabled=true" in text
    assert autostart.uninstall() is True
    assert not path.exists()
    assert autostart.uninstall() is False


@pytest.mark.parametrize("arg,expected", [
    ("/usr/bin/python3", "/usr/bin/python3"),
    ("/a b/py", '"/a b/py"'),
    ('/a"$b/py', '"/a\\"\\$b/py"'),
])
def test_desktop_quote(arg, expected):
    assert autostart.desktop_quote(arg) == expected
```

Write `src/disk_widget/autostart.py`. The Desktop Entry spec only allows **double**
quotes in `Exec=`, so `shlex.quote` (single quotes) is wrong here; that's why
there's a small `desktop_quote`.

`src/disk_widget/autostart.py`:

```python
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
```

Expected: **4 passed** (38 total).

Commit: `feat: install and remove the login autostart entry`.

## Step 7: Command line

Write `tests/test_cli.py`. The first test also proves `--once` never imports GTK.

`tests/test_cli.py`:

```python
import sys

from disk_widget import cli


def test_once_prints_summary_and_never_imports_gtk(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    code = cli.main(["--once"])
    out = capsys.readouterr().out
    assert out.startswith("/  ") and "used of" in out
    assert code in (0, 1, 2)
    assert "gi" not in sys.modules


def test_once_missing_path_is_error(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "disk-widget").mkdir()
    (tmp_path / "disk-widget" / "config.toml").write_text('path = "/nope/nope"\n')
    assert cli.main(["--once"]) == 3
    assert "cannot read /nope/nope" in capsys.readouterr().err


def test_autostart_flags(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert cli.main(["--install-autostart"]) == 0
    assert (tmp_path / "autostart" / "disk-widget.desktop").exists()
    assert cli.main(["--uninstall-autostart"]) == 0
    assert "Removed." in capsys.readouterr().out
```

Write `src/disk_widget/cli.py`:

`src/disk_widget/cli.py`:

```python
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
```

Expected: **3 passed, 41 total**. Then try it for real and compare:

```bash
uv run disk-widget --once; echo "exit=$?"
df -h /
```

Used, Avail (shown as "free") and Use% must match.

Commit: `feat: CLI with --once and autostart flags`.

## Step 8: Placeholder icons and the indicator (manual test)

Add four placeholder icons in `src/disk_widget/icons/`. They get replaced by the
Claude Design versions later; the names must stay the same. Dry-run confirmed
uv_build ships files in the package folder inside the wheel.

`src/disk_widget/icons/disk-widget-ok.svg`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <!-- placeholder: replace with the Claude Design version -->
  <circle cx="8" cy="8" r="6.5" fill="#3ddc97" stroke="#1b1b1b" stroke-width="1"/>
  
</svg>
```

`src/disk_widget/icons/disk-widget-warn.svg`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <!-- placeholder: replace with the Claude Design version -->
  <circle cx="8" cy="8" r="6.5" fill="#ffb000" stroke="#1b1b1b" stroke-width="1"/>
  <rect x="7" y="4" width="2" height="5" fill="#1b1b1b"/>
</svg>
```

`src/disk_widget/icons/disk-widget-crit.svg`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <!-- placeholder: replace with the Claude Design version -->
  <circle cx="8" cy="8" r="6.5" fill="#e5484d" stroke="#1b1b1b" stroke-width="1"/>
  <rect x="7" y="3.5" width="2" height="6" fill="#ffffff"/><rect x="7" y="10.5" width="2" height="2" fill="#ffffff"/>
</svg>
```

`src/disk_widget/icons/disk-widget-error.svg`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <!-- placeholder: replace with the Claude Design version -->
  <circle cx="8" cy="8" r="6.5" fill="#8a8f98" stroke="#1b1b1b" stroke-width="1"/>
  <text x="8" y="12" font-size="10" font-family="sans-serif" text-anchor="middle" fill="#ffffff">?</text>
</svg>
```

Write `src/disk_widget/indicator.py`. This is the one file the sandbox couldn't
run (no desktop); it compiles and follows the AyatanaAppIndicator3 API. Things to
know:

- An indicator with no menu is never shown, so the menu is set before anything else
  matters.
- `set_label(text, guide)`: the guide string is the widest expected label, so the
  top bar doesn't shift as the number changes.
- `set_icon_theme_path` points at the package's `icons/` folder; icons are then
  referred to by name.
- `GLib.timeout_add_seconds` callbacks must return `True` to keep repeating.
- `GLib.unix_signal_add` makes Ctrl+C and `kill` quit cleanly (GTK's main loop
  otherwise swallows Ctrl+C).

`src/disk_widget/indicator.py`:

```python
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
```

Manual test, on the laptop:

1. `uv run disk-widget`: icon and `NN%` appear in the top bar.
2. Click it: the menu shows path and percent, Used, Free, Size, then Refresh now,
   Open Disk Usage Analyzer, Quit.
3. Force the states without filling the disk: write
   `~/.config/disk-widget/config.toml` with `warn_percent = <current% - 5>` and
   `crit_percent = <current% + 5>`, restart, see Warning; then set crit below the
   current percent, restart, see Critical. Delete the file afterwards.
4. Error state: config `path = "/nope"`, restart, see the grey icon and `?`, and the
   error text in the menu. Delete the file.
5. Live update: `fallocate -l 5G ~/disk-widget-test.bin`, wait up to 30 s, the
   percent rises; `rm ~/disk-widget-test.bin`, it falls back.
6. Run `uv run disk-widget` in a second terminal: prints "already running", exits.
7. Ctrl+C in the first terminal: the icon disappears, no traceback.

If the icon shows but the label doesn't, check the AppIndicators extension settings
(some versions have a "show labels" option).

Commit: `feat: top-bar indicator`.

## Step 9: Autostart (manual test)

```bash
uv run disk-widget --install-autostart
cat ~/.config/autostart/disk-widget.desktop
```

The `Exec=` line should point at `.../disk-widget/.venv/bin/python -m disk_widget`.
Log out and back in: the indicator appears with no terminal. If GNOME Tweaks is
installed, it's also listed under Startup Applications there. Note: moving or deleting the project
folder breaks autostart; rerun `--install-autostart` after moving it.

## Step 10: Finish

- `uv run pytest -q` → 41 passed.
- `uv run --with ruff ruff check src tests` → clean.
- Write a short `README.md`: what it is, the apt line from Step 0, the uv venv line
  from Step 1, `--install-autostart`, the config keys, and a screenshot.
- Commit: `docs: README`.
- Optional: push to GitHub as a portfolio piece.

## Optional stretch goals

Each is independent. Same test-first rhythm: logic in a plain module with tests,
GTK only in `indicator.py`.

### A. Critical notification

- New pure function in `levels.py`: `should_notify(prev: Level | None, new: Level) -> bool`,
  true only when `new is Level.CRIT` and `prev is not Level.CRIT`. Tests: OK→CRIT
  true, WARN→CRIT true, CRIT→CRIT false, CRIT→WARN false, None→CRIT true.
- In `indicator.py`, keep `self.last_level`; when `should_notify` is true run
  `subprocess.Popen(["notify-send", "-i", "drive-harddisk", "Disk almost full", view.lines[0]])`
  (`notify-send` ships with Ubuntu via `libnotify-bin`).

### B. "Clean up…" hook for Workstation Tidy

- Config: `cleanup_command: tuple[str, ...] = ()`. Validate it's a list of
  non-empty strings (tests for good list, empty default, non-list, list with a
  number). `Config` is frozen, so convert the TOML list to a tuple in
  `load_config`.
- Menu: add "Clean up…" above Quit only when set; run it with `subprocess.Popen`
  (no shell). Workstation Tidy has a terminal UI, so the command opens a terminal,
  for example `["gnome-terminal", "--", "<command that starts Workstation Tidy>"]`
  (on Ubuntu 25.10+ the default terminal is Ptyxis: `["ptyxis", "--", ...]`).
- Refresh 5 seconds after it exits isn't needed; the normal interval catches it.

### C. Details window

- A `Gtk.Window` (GTK 3, same as the indicator) opened from a "Details…" menu item,
  styled with a `Gtk.CssProvider` using the Claude Design mockup: big percent,
  Used/Free/Size, a `Gtk.LevelBar` or a drawn ring. Reuse `build_view` for the text.
- On Wayland GNOME places the window; don't try to position it. Reuse one window
  instance rather than opening a new one per click.

### D. Live gauge icon

- New pure module `gauge.py` with `gauge_svg(percent: int, level: Level) -> str`
  returning an SVG ring filled to `percent`. Test that 0, 50 and 100 produce valid
  SVG (parse with `xml.etree.ElementTree`) and that the arc length grows.
- Write it to `$XDG_RUNTIME_DIR/disk-widget/gauge-<percent>.svg` and
  `set_icon_full` that path. Use a new file name per percent: some hosts cache icons
  by name and won't redraw if the file changes under the same name.
