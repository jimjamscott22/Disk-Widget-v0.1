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
