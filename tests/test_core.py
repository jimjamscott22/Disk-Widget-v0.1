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
