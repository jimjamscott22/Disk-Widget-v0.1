import pytest

from disk_widget.config import Config, load_config


def test_defaults_when_no_file(tmp_path):
    assert load_config(tmp_path / "missing.toml") == Config()


def test_reads_overrides(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('interval_seconds = 60\nwarn_percent = 75\nlabel_mode = "both"\n')
    cfg = load_config(f)
    assert (cfg.interval_seconds, cfg.warn_percent, cfg.crit_percent) == (60, 75, 90)
    assert cfg.label_mode == "both"


@pytest.mark.parametrize("body", [
    "interval_seconds = 1\n", 'label_mode = "huge"\n',
    "warn_percent = 95\n", "typo_key = 3\n",
])
def test_rejects_bad_config(tmp_path, body):
    f = tmp_path / "c.toml"
    f.write_text(body)
    with pytest.raises(ValueError):
        load_config(f)
