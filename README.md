# Disk Widget

A tiny **top-bar disk usage indicator for Ubuntu**, written in Python.

It sits in the GNOME top bar next to the system icons, shows how full your root
drive is (`62%`), and changes its icon to amber or red before the drive fills up.
Click it for the full breakdown. The numbers always match `df -h /`.

```
 Activities          Thu 27 Nov  21:30          [◔ 62%]  🔊 🔋 ⏻
                                                   │
                                     ┌─────────────┴──────────────┐
                                     │ /  ·  62% used             │
                                     │ Used  136G                 │
                                     │ Free  86G                  │
                                     │ Size  234G                 │
                                     ├────────────────────────────┤
                                     │ Refresh now                │
                                     │ Open Disk Usage Analyzer   │
                                     ├────────────────────────────┤
                                     │ Quit                       │
                                     └────────────────────────────┘
```

<!-- TODO: replace the diagram above with a real screenshot: docs/screenshot.png -->

## Features

- **Always visible.** Lives in the top bar, which is never covered by windows.
- **Used, free and percent.** Short label in the bar; full breakdown in the menu.
- **Matches `df` exactly.** Same formula, same rounding, same `df -h` size format.
- **Warning and critical states** at 80% and 90% (configurable), shown in the icon.
- **Never crashes on a read error.** Shows a grey `?` and the error text instead.
- **Refreshes every 30 seconds** (configurable, minimum 5).
- **Starts on login** with one command, and only one copy ever runs.
- **Works on Wayland and X11** via the AppIndicator protocol.
- **Scriptable.** `disk-widget --once` prints one line and exits with a status code.

## Requirements

| What | Version / package |
| --- | --- |
| Ubuntu | 24.04 LTS or newer, stock GNOME desktop |
| Python | System Python 3.12+ at `/usr/bin/python3` |
| GNOME extension | "Ubuntu AppIndicators" (enabled by default on Ubuntu) |
| GTK bindings | `python3-gi`, `gir1.2-gtk-3.0`, `gir1.2-ayatanaappindicator3-0.1` (apt) |
| Tooling | [uv](https://docs.astral.sh/uv/) |
| Optional | `baobab` (Disk Usage Analyzer); the menu item hides itself if missing |

There are **no runtime dependencies from PyPI**. PyGObject and the AppIndicator
bindings come from Ubuntu's apt packages, so the virtual environment is built on
the system Python with access to system site-packages.

## Installation

### 1. Check the desktop

```bash
lsb_release -d
```

```bash
echo $XDG_SESSION_TYPE
```

```bash
gnome-extensions list --enabled | grep -i appindicator
```

If the AppIndicators extension isn't listed, enable it:

```bash
gnome-extensions enable ubuntu-appindicators@ubuntu.com
```

### 2. Install the GTK bindings

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

Check they load with the system Python (expected output: `ok`):

```bash
/usr/bin/python3 -c "import gi; gi.require_version('AyatanaAppIndicator3','0.1'); from gi.repository import AyatanaAppIndicator3; print('ok')"
```

If apt can't find the AppIndicator package on a newer release, `apt search ayatana`
shows the current name.

### 3. Create the environment

From the project folder:

```bash
./scripts/setup.sh
```

It checks the GTK bindings, builds `.venv` if it is missing or can't see them, and
syncs the dependencies. It is safe to rerun.

To do the same by hand, build the venv on the **system** Python with system
site-packages visible, then sync:

```bash
uv venv --python /usr/bin/python3 --system-site-packages
```

```bash
uv sync
```

Confirm the venv can see the system GTK bindings (should print a
`/usr/lib/python3/dist-packages/...` path):

```bash
uv run python -c "import gi; print(gi.__file__)"
```

> `pyproject.toml` sets `python-preference = "only-system"` so uv never quietly
> swaps in its own managed Python, which wouldn't have the GTK bindings.

## Usage

```
disk-widget                        run the top-bar indicator
disk-widget --once                 print one line and exit
disk-widget --install-autostart    start on login
disk-widget --uninstall-autostart  stop starting on login
```

### Run the indicator

```bash
uv run disk-widget
```

Press **Ctrl+C** in the terminal, or pick **Quit** from the menu, to stop it.
Launching a second copy prints `disk-widget is already running.` and exits.

### Startup script

`scripts/disk-widget.sh` starts the widget from any directory without typing
`uv run`. It uses the project's `.venv` directly and passes any arguments through.
If the venv is missing, it stops and tells you to run `scripts/setup.sh`:

```bash
./scripts/disk-widget.sh
```

```bash
./scripts/disk-widget.sh --once
```

It also works through a symlink, so you can put it on your `PATH`:

```bash
ln -s "$PWD/scripts/disk-widget.sh" ~/.local/bin/disk-widget
```

### Desktop launcher

To start the widget from the app grid (Super key, then type "Disk Widget"):

```bash
./scripts/install-launcher.sh
```

This writes `~/.local/share/applications/disk-widget.desktop`, which runs the
startup script above. If the widget can't start, you get a desktop notification
saying why. To remove the entry:

```bash
./scripts/install-launcher.sh --uninstall
```

> Like autostart, the launcher points at this folder. Rerun the install after
> moving the project.

### One-shot mode (scripts)

```bash
uv run disk-widget --once
```

```
/  136G used of 234G  86G free  (62%)  [ok]
```

The exit code reflects the state, so it works in scripts and cron jobs. This mode
never imports GTK, so it also works over SSH or in a headless shell.

| Exit code | State |
| --- | --- |
| `0` | OK |
| `1` | Warning |
| `2` | Critical |
| `3` | Error (path can't be read) |

### Start on login

```bash
uv run disk-widget --install-autostart
```

This writes `~/.config/autostart/disk-widget.desktop`, which launches this
project's venv Python directly (`<venv>/bin/python -m disk_widget`) with a
5-second delay so the top bar is ready first. No wrapper script, and `uv` doesn't
need to be on `PATH` at login. Log out and back in to see it.

> **Moving or deleting the project folder breaks autostart.** Rerun
> `--install-autostart` after moving it.

To remove it:

```bash
uv run disk-widget --uninstall-autostart
```

## Configuration

Optional file: `~/.config/disk-widget/config.toml` (honours `$XDG_CONFIG_HOME`).
A missing file means all defaults. **Unknown keys are an error**, so typos never
fail silently. Config is read at startup; restart the widget to apply changes.

```toml
path = "/"                # filesystem to watch
interval_seconds = 30     # refresh rate, minimum 5
warn_percent = 80         # Warning at or above this
crit_percent = 90         # Critical at or above this
label_mode = "percent"    # "percent" -> 62%   "free" -> 86G free   "both" -> 62% · 86G free
```

| Key | Default | Rules |
| --- | --- | --- |
| `path` | `"/"` | Any mounted path |
| `interval_seconds` | `30` | `>= 5` |
| `warn_percent` | `80` | `0 < warn < crit` |
| `crit_percent` | `90` | `crit <= 100` |
| `label_mode` | `"percent"` | `percent`, `free` or `both` |

## States

| State | When | Icon | Label |
| --- | --- | --- | --- |
| Normal | percent < warn | `disk-widget-ok` (green) | `62%` |
| Warning | warn ≤ percent < crit | `disk-widget-warn` (amber, `!` bar) | `84%` |
| Critical | percent ≥ crit | `disk-widget-crit` (red, `!`) | `93%` |
| Error | path can't be read | `disk-widget-error` (grey, `?`) | `?` |

Thresholds are inclusive: exactly 80% is Warning, exactly 90% is Critical.

The top-bar label is drawn by GNOME in its own white text and can't change colour,
so **state is shown by the icon**. The icons in `src/disk_widget/icons/` are
placeholders; replace them with any SVGs of the same names. Names deliberately
avoid the `-symbolic` suffix, because GNOME recolours symbolic icons to plain white.

## How the numbers are computed

Read with `os.statvfs(path)`, exactly like `df`:

| Figure | Formula |
| --- | --- |
| Size | `f_blocks × f_frsize` |
| Used | `(f_blocks − f_bfree) × f_frsize` |
| Free | `f_bavail × f_frsize` (what a normal user can actually write) |
| Percent | `ceil(used × 100 / (used + free))` |

Two details make it agree with `df`:

1. **Percent is not `used / size`.** ext4 reserves about 5% of the drive for root,
   and `df` leaves it out, so `df` reaches 100% while `used / size` would still say
   95%.
2. **Everything rounds up.** `df` shows 23.2% as `24%`, and 8.73 GiB as `8.8G`.
   Sizes use powers of 1024 with one decimal below 10 (`8.8G`, `29G`, `252G`).

## Project layout

```
.
├── docs/
│   ├── SPEC.md                  what the app does and why
│   └── IMPLEMENTATION_PLAN.md   step-by-step, test-first build plan
├── src/disk_widget/
│   ├── __init__.py              entry point (lazy-imports the CLI)
│   ├── __main__.py              enables `python -m disk_widget`
│   ├── cli.py                   argument parsing, --once, autostart flags
│   ├── usage.py                 reads disk usage like df (statvfs)
│   ├── levels.py                OK / WARN / CRIT / ERROR thresholds
│   ├── fmt.py                   df-style sizes and label text
│   ├── config.py                optional TOML config with validation
│   ├── view.py                  turns a reading into label, icon and menu rows
│   ├── single.py                single-instance flock in $XDG_RUNTIME_DIR
│   ├── autostart.py             writes/removes the login .desktop entry
│   ├── indicator.py             the only GTK code: the top-bar AppIndicator
│   └── icons/                   one SVG per state
├── scripts/
│   ├── setup.sh                 creates or repairs .venv
│   ├── disk-widget.sh           startup script (uses .venv)
│   └── install-launcher.sh      adds/removes the app-grid launcher
└── tests/                       57 tests, none need GTK or a desktop
```

### Design: keep GTK thin

Only `indicator.py` imports `gi`. Every decision (numbers, levels, label text, icon
name, menu rows) lives in plain Python modules that the test suite covers. The
indicator just copies a `View` onto the screen. That keeps the app testable in a
headless shell and makes the GTK layer about 80 lines.

## Development

Run the tests (no desktop or GTK needed):

```bash
uv run pytest -q
```

Lint (ruff is run on demand, not added as a dependency):

```bash
uv run --with ruff ruff check src tests
```

Compare against `df` by hand:

```bash
uv run disk-widget --once; echo "exit=$?"; df -h /
```

### Manual checks for the indicator

1. `uv run disk-widget`: the icon and `NN%` appear in the top bar.
2. Click it: path and percent, Used, Free, Size, then Refresh now, Open Disk Usage
   Analyzer, Quit.
3. **Force Warning/Critical** without filling the disk: set `warn_percent` a few
   points below the current percent in `config.toml`, restart; then set
   `crit_percent` below it too, restart. Delete the file afterwards.
4. **Error state**: set `path = "/nope"`, restart, see the grey `?` and the error
   text in the menu.
5. **Live update**: `fallocate -l 5G ~/disk-widget-test.bin`, wait one interval,
   the percent rises; delete the file and it falls back.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Nothing appears in the top bar | Make sure the AppIndicators extension is enabled (see Installation step 1). |
| Icon shows but no label | Some AppIndicators extension versions have a "show labels" option; turn it on. |
| `ModuleNotFoundError: No module named 'gi'` | The venv wasn't built on the system Python with `--system-site-packages`. Run `scripts/setup.sh` to rebuild it. |
| `ValueError: unknown config keys` | A typo in `config.toml`. Check key names against the Configuration table. |
| Autostart stopped working | The project folder moved. Rerun `--install-autostart`. |
| App-grid launcher does nothing | The project folder moved, or `.venv` is missing. Rerun `scripts/install-launcher.sh`, or redo Installation step 3. |
| Warning `libayatana-appindicator is deprecated` in the terminal | Harmless message from the system library; the widget works normally. |

## Roadmap (stretch goals)

Not in v1; each is independent. See `docs/IMPLEMENTATION_PLAN.md` for details.

- **A. Critical notification**: one desktop notification on entering Critical.
- **B. "Clean up…" hook**: a configurable command (e.g. Workstation Tidy) in the menu.
- **C. Details window**: a small styled GTK window with a big percent and a gauge.
- **D. Live gauge icon**: generate the icon from the current percent.

## Why an AppIndicator?

| Option | Why not (for v1) |
| --- | --- |
| GNOME Shell extension (JS) | Not Python, needs porting on most GNOME upgrades, and on Wayland you log out to reload it. |
| Always-on-top / desktop GTK window | Wayland doesn't let apps position themselves or stay on top; it would be hidden or in the way. |
| Conky | Configured, not coded; desktop placement is unreliable on Wayland. |
| Vitals, `indicator-sysmonitor` | Already exist; building your own is the point. |

AppIndicator is a stable D-Bus protocol that works on Wayland and X11, the top bar
is always visible, and it keeps the project in plain, testable Python. Full
reasoning is in [docs/SPEC.md](docs/SPEC.md).
