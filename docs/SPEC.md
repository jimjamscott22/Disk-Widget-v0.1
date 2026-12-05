# SPEC: Disk Widget, a top-bar disk usage indicator for Ubuntu

Working name: **Disk Widget** (repo `disk-widget`, package `disk_widget`). Rename freely.

## Why

The laptop's SSD is only 250 GB and fills with junk fast. Checking means opening a
terminal and typing `df -h /`. The widget puts that number on screen all the time,
turns amber or red before the drive is full, and is a small, complete Python app to
learn from.

## What it does (v1)

1. Shows how full the root drive (`/`) is, always visible, without opening anything.
2. Shows **used, free and percent**. The top-bar label is short (default `62%`); the
   click menu shows the full breakdown.
3. Refreshes every **30 seconds** (configurable, minimum 5).
4. Changes state at **80% (warning)** and **90% (critical)**, configurable.
5. Starts automatically on login.
6. Numbers match `df -h /` exactly, so it never disagrees with the terminal.
7. Never crashes on a read error: it shows a grey `?` state and the error text.

Out of scope for v1: deleting files, scanning folders, multiple drives, history
graphs. (See "Optional stretch goals".)

## Approach: an AppIndicator in the top bar, in Python

The widget is a **status icon with a text label in the GNOME top bar** (right side,
next to the clock area), built in Python with PyGObject and
`AyatanaAppIndicator3`. Clicking it opens a small menu with the details.

```
 Activities          Thu 27 Nov  21:30          [◔ 62%]  🔊 🔋 ⏻
                                                   │
                                     ┌─────────────┴──────────────┐
                                     │ /  ·  62% used             │  (grey, info only)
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

### Why this approach

- **It works on Wayland.** Ubuntu's default session is Wayland. Ubuntu ships the
  "Ubuntu AppIndicators" GNOME extension turned on by default, so indicator icons
  show in the top bar on both Wayland and X11 with nothing extra to install.
- **It's always visible.** The top bar is never covered by windows. A desktop-pinned
  widget is hidden whenever a window is maximized, which is most of the time.
- **It's Python with uv**, so it's normal practice code: modules, tests, config,
  packaging. The GTK part is about 80 lines; everything else is plain, testable
  Python.
- **It survives GNOME upgrades.** AppIndicator is a stable D-Bus protocol. A GNOME
  Shell extension is tied to each GNOME version and often breaks on upgrade.

### Alternatives considered

| Option | Verdict |
| --- | --- |
| **GNOME Shell top-bar extension** (JavaScript/GJS) | Best-looking, fully native. But it's JavaScript, not Python, has to be ported on most GNOME upgrades, and on Wayland you must log out to reload it while developing. Good later project, wrong first one. |
| **Always-on-top or desktop-pinned GTK window** | Doesn't really work on Wayland. Apps can't choose their own position, keep themselves on top, or sit "on the desktop" below other windows; GTK 4 removed those calls. You'd have to right-click the title bar and pick "Always on Top" by hand every login, and it would still cover your work. |
| **Conky** | The classic desktop widget, configured rather than coded. On Wayland it runs through XWayland and desktop placement is unreliable. Not much to learn in Python terms. |
| **Existing tools** (the Vitals extension, `indicator-sysmonitor`) | These already show disk usage. Worth knowing they exist. Building your own is the point here: it's practice, and it can grow (Workstation Tidy hook, details window). |

## Platform assumptions

Defaults chosen; check them in Step 0 of the plan:

- Ubuntu **24.04 LTS** or newer, stock GNOME desktop, Wayland session.
- System Python 3.12+ at `/usr/bin/python3`.
- "Ubuntu AppIndicators" extension enabled (it is by default on Ubuntu).
- `baobab` (Disk Usage Analyzer) is installed by default; the menu item hides itself
  if it isn't.

## How the numbers are computed (must match `df`)

Read with `os.statvfs(path)`:

- **Size** = `f_blocks × f_frsize`
- **Used** = `(f_blocks − f_bfree) × f_frsize`
- **Free** = `f_bavail × f_frsize` (space a normal user can actually write)
- **Percent** = `ceil(used × 100 / (used + free))`

That percent is **not** `used / size`. ext4 reserves about 5% of the drive for root,
and `df` leaves it out, so `df` hits 100% while `used / size` would still say 95%.
`df` also rounds **up**, so 23.2% shows as 24%.

Human-readable sizes match `df -h`: powers of 1024, rounded up, one decimal below 10
(`8.8G`, `29G`, `252G`). This was checked against a real `df -h /`.

## States

| State | When | Icon name | Notes |
| --- | --- | --- | --- |
| Normal | percent < warn (80) | `disk-widget-ok` | |
| Warning | warn ≤ percent < crit (90) | `disk-widget-warn` | |
| Critical | percent ≥ crit | `disk-widget-crit` | |
| Error | path can't be read | `disk-widget-error` | label shows `?` |

Boundaries are inclusive at the threshold: exactly 80% is Warning, exactly 90% is
Critical. Thresholds must satisfy `0 < warn < crit ≤ 100`.

## Configuration

Optional file `~/.config/disk-widget/config.toml` (honours `$XDG_CONFIG_HOME`).
Missing file means all defaults. Unknown keys are an error, so typos don't fail
silently.

```toml
path = "/"                # filesystem to watch
interval_seconds = 30     # refresh rate, minimum 5
warn_percent = 80
crit_percent = 90
label_mode = "percent"    # "percent" -> 62%   "free" -> 86G free   "both" -> 62% · 86G free
```

Config is read at startup; restart the widget to apply changes.

## Command line

```
disk-widget                        run the top-bar indicator
disk-widget --once                 print one line and exit
disk-widget --install-autostart    start on login
disk-widget --uninstall-autostart  stop starting on login
```

`--once` prints e.g. `/  136G used of 234G  86G free  (62%)  [ok]` and exits
**0** ok, **1** warn, **2** crit, **3** error, so it also works in scripts. It must
never import GTK.

## Autostart

`--install-autostart` writes `~/.config/autostart/disk-widget.desktop` with
`Exec=<this venv's python> -m disk_widget`, quoted per the Desktop Entry spec
(double quotes only), with a 5-second start delay so the top bar is ready first.
Pointing at the venv's own Python means no wrapper script and no dependence on
`uv` being on `PATH` at login.

Only one copy runs at a time: a lock file in `$XDG_RUNTIME_DIR` makes a second
launch print "already running" and exit 0.

## Design brief (paste into Claude Design)

> Design the look of a tiny disk-usage indicator that lives in the Ubuntu GNOME top
> bar. Show a few directions I can choose from.
>
> **Where it lives.** Right side of the GNOME top bar, beside the system icons. It
> is one small **icon plus a short text label**, e.g. `[icon] 62%`. Clicking it
> opens a plain drop-down menu.
>
> **What I control:**
> - The **icon**: an SVG drawn at a 16×16 viewBox, shown at about 16 px (32 px on
>   HiDPI). One icon per state.
> - The **label text format**: `62%`, `86G free`, or `62% · 86G free`.
> - The **wording** of the menu rows.
>
> **What I don't control** (the top bar and menu are drawn by GNOME, not my app):
> - The label's font, size and colour. It's always the top bar's own white text, so
>   the label **can't** turn red. State has to show in the **icon**.
> - The menu's look: GNOME's own menu style, text rows only, no custom colours,
>   fonts, bars or charts.
> - Top-bar space is tight; keep the label to a few characters.
>
> **States to design (one icon each):**
> 1. **Normal** (under 80% full)
> 2. **Warning** (80 to 89%)
> 3. **Critical** (90% and up), should catch the eye without being alarming all day
> 4. **Error** (can't read the drive), label shows `?`
>
> **Numbers shown:** percent used in the bar; Used, Free and Size (like `136G`) plus
> percent in the menu.
>
> **Light and dark.** Ubuntu's top bar is dark in both light and dark mode by
> default, but some themes make it light. Each icon must read clearly on dark
> **and** light backgrounds at 16 px (a thin outline or a solid shape helps), and
> states shouldn't rely on colour alone (shape, fill level, or a mark like `!`), for
> colour-blind readability.
>
> **Ideas to explore, not requirements:** a ring or pie gauge, a drive glyph that
> fills up, a bar that fills; my jamielab look (dark terminal feel, phosphor
> green/teal/amber). Please also mock the optional **details window** below, where
> my own fonts and colours *can* be used.
>
> **Optional details window** (stretch goal): a small normal window opened from the
> menu. Full control of the look: big percent, a gauge, Used/Free/Size. On Wayland
> GNOME decides where it opens (usually centred) and it can't float on top or stick
> to the desktop, so design it as a quick look-and-close panel, roughly 320×200.

Deliverable from the design pass: four SVGs named `disk-widget-ok.svg`,
`disk-widget-warn.svg`, `disk-widget-crit.svg`, `disk-widget-error.svg`, dropped
into `src/disk_widget/icons/` to replace the placeholders. Non-symbolic names on
purpose: icons ending in `-symbolic` get recoloured to plain white by GNOME, which
would erase the state colours.

## Optional stretch goals (not v1)

Each is independent; pick any, in any order.

- **A. Critical notification.** One desktop notification when the level rises into
  Critical (not again until it drops below and comes back).
- **B. "Clean up…" hook for Workstation Tidy.** New config key `cleanup_command`, a
  list of strings (e.g. a terminal command that starts Workstation Tidy). When set,
  the menu gets a "Clean up…" item that runs it. Hidden when unset.
- **C. Details window.** A small GTK window with CSS styling (the design brief's
  optional window), opened from a "Details…" menu item.
- **D. Live gauge icon.** Generate the icon from the current percent (for example a
  ring filled to 62%) instead of four fixed icons.

## Acceptance criteria

1. `uv run pytest` passes (41 tests at the end of v1) and needs no GTK.
2. `disk-widget --once` prints the same Used, Avail and Use% as `df -h /`.
3. The icon and label appear in the top bar on a Wayland session and update within
   one interval after the disk changes.
4. Filling the disk past 80% and 90% (or lowering the thresholds in config to test)
   switches the icon.
5. After `--install-autostart` and a log out/in, it's in the top bar with no terminal
   open. Launching a second copy prints "already running".
6. Ctrl+C in the terminal quits cleanly.
