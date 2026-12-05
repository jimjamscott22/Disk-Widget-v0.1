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
