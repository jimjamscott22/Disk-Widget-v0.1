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


def test_lock_path_prefers_runtime_dir(tmp_path, monkeypatch):
    from disk_widget.single import lock_path

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    assert lock_path() == tmp_path / "disk-widget.lock"


def test_lock_path_falls_back_to_private_cache_not_tmp(tmp_path, monkeypatch):
    from disk_widget.single import lock_path

    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    p = lock_path()
    assert p == tmp_path / "disk-widget" / "disk-widget.lock"
    assert (p.parent.stat().st_mode & 0o777) == 0o700


def test_refuses_symlinked_lock_and_leaves_target_intact(tmp_path):
    import pytest

    target = tmp_path / "precious.txt"
    target.write_text("keep me")
    link = tmp_path / "w.lock"
    link.symlink_to(target)
    with pytest.raises(OSError):
        acquire(link)
    assert target.read_text() == "keep me"


def test_existing_lock_file_is_not_truncated(tmp_path):
    lock = tmp_path / "w.lock"
    lock.write_text("data")
    f = acquire(lock)
    assert f is not None
    f.close()
    assert lock.read_text() == "data"
