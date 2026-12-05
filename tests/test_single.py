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
