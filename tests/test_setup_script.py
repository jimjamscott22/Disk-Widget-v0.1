"""scripts/setup.sh, run in a throwaway project with stub uv and Python commands."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SETUP = Path(__file__).resolve().parent.parent / "scripts" / "setup.sh"
GOOD_PYTHON = "#!/bin/sh\nexit 0\n"
BAD_PYTHON = "#!/bin/sh\necho \"No module named 'gi'\" >&2\nexit 1\n"

# Logs each call; `uv venv` creates a venv whose Python can see the bindings.
FAKE_UV = """#!/bin/sh
echo "$*" >> "$UV_LOG"
if [ "$1" = venv ]; then
    for venv; do :; done
    mkdir -p "$venv/bin"
    cp "$DISK_WIDGET_SYSTEM_PYTHON" "$venv/bin/python"
fi
"""


def write_exe(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "my proj"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(SETUP, root / "scripts")
    write_exe(tmp_path / "bin" / "uv", FAKE_UV)
    write_exe(tmp_path / "system-python", GOOD_PYTHON)
    return root


def run_setup(project, *args):
    tmp = project.parent
    env = {
        **os.environ,
        "PATH": f"{tmp / 'bin'}:/usr/bin:/bin",
        "UV_LOG": str(tmp / "uv.log"),
        "DISK_WIDGET_SYSTEM_PYTHON": str(tmp / "system-python"),
    }
    return subprocess.run(
        [str(project / "scripts" / "setup.sh"), *args],
        check=False, capture_output=True, text=True, env=env, cwd=tmp,
    )


def uv_calls(project):
    log = project.parent / "uv.log"
    return log.read_text().splitlines() if log.exists() else []


def test_creates_venv_with_system_packages_then_syncs(project):
    r = run_setup(project)
    assert r.returncode == 0, r.stderr
    venv_call, sync_call = uv_calls(project)
    assert venv_call.startswith("venv ")
    assert "--system-site-packages" in venv_call
    assert f"--python {project.parent / 'system-python'}" in venv_call
    assert sync_call.startswith("sync ")


def test_keeps_a_working_venv(project):
    write_exe(project / ".venv" / "bin" / "python", GOOD_PYTHON)
    r = run_setup(project)
    assert r.returncode == 0, r.stderr
    assert [c.split()[0] for c in uv_calls(project)] == ["sync"]


def test_rebuilds_a_venv_that_cannot_see_gi(project):
    write_exe(project / ".venv" / "bin" / "python", BAD_PYTHON)
    r = run_setup(project)
    assert r.returncode == 0, r.stderr
    assert [c.split()[0] for c in uv_calls(project)] == ["venv", "sync"]
    assert (project / ".venv" / "bin" / "python").read_text() == GOOD_PYTHON


def test_missing_apt_packages_stops_before_touching_the_venv(project):
    write_exe(project.parent / "system-python", BAD_PYTHON)
    write_exe(project / ".venv" / "bin" / "python", BAD_PYTHON)
    r = run_setup(project)
    assert r.returncode == 1
    assert "sudo apt install python3-gi" in r.stderr
    assert "No module named 'gi'" in r.stderr
    assert uv_calls(project) == []


def test_missing_uv_is_reported(project):
    if shutil.which("uv", path="/usr/bin:/bin"):
        pytest.skip("uv is installed system-wide")
    (project.parent / "bin" / "uv").unlink()
    r = run_setup(project)
    assert r.returncode == 1
    assert "uv is not on PATH" in r.stderr


def test_rejects_arguments(project):
    r = run_setup(project, "--nope")
    assert r.returncode == 2
    assert uv_calls(project) == []
