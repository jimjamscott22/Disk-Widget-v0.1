"""The Bash launcher scripts in scripts/. Headless: only --once and file writes."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "scripts" / "disk-widget.sh"
INSTALLER = ROOT / "scripts" / "install-launcher.sh"


def run(cmd, env=None, cwd=None):
    return subprocess.run(
        [str(c) for c in cmd], capture_output=True, text=True, env=env, cwd=cwd
    )


@pytest.mark.skipif(not (ROOT / ".venv").exists(), reason="needs the project venv")
def test_launcher_passes_args_through(tmp_path):
    r = run([LAUNCHER, "--once"], cwd=tmp_path)
    assert r.returncode in (0, 1, 2, 3), r.stderr
    assert r.stdout.startswith("/")


@pytest.mark.skipif(not (ROOT / ".venv").exists(), reason="needs the project venv")
def test_launcher_works_through_a_symlink(tmp_path):
    link = tmp_path / "dw"
    link.symlink_to(LAUNCHER)
    r = run([link, "--once"], cwd=tmp_path)
    assert r.returncode in (0, 1, 2, 3), r.stderr


def test_launcher_fails_clearly_without_venv_or_uv(tmp_path):
    copy = tmp_path / "proj"
    (copy / "scripts").mkdir(parents=True)
    shutil.copy(LAUNCHER, copy / "scripts")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    if shutil.which("uv", path=env["PATH"]):
        pytest.skip("uv is installed system-wide")
    r = run([copy / "scripts" / "disk-widget.sh"], env=env)
    assert r.returncode == 1
    assert "no virtual environment" in r.stderr


def env_with_data_home(tmp_path):
    return {**os.environ, "XDG_DATA_HOME": str(tmp_path)}


def test_install_writes_desktop_entry(tmp_path):
    r = run([INSTALLER], env=env_with_data_home(tmp_path))
    assert r.returncode == 0, r.stderr
    text = (tmp_path / "applications" / "disk-widget.desktop").read_text()
    assert f'Exec="{LAUNCHER}"\n' in text
    assert f"Icon={ROOT}/src/disk_widget/icons/disk-widget-ok.svg\n" in text
    assert "Terminal=false\n" in text


def test_uninstall_removes_entry(tmp_path):
    env = env_with_data_home(tmp_path)
    run([INSTALLER], env=env)
    r = run([INSTALLER, "--uninstall"], env=env)
    assert r.returncode == 0
    assert not (tmp_path / "applications" / "disk-widget.desktop").exists()
    r = run([INSTALLER, "--uninstall"], env=env)
    assert "Nothing to remove." in r.stdout


def test_install_rejects_unknown_args(tmp_path):
    r = run([INSTALLER, "--bogus"], env=env_with_data_home(tmp_path))
    assert r.returncode == 2
    assert not (tmp_path / "applications").exists()
