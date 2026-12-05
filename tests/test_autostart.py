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
