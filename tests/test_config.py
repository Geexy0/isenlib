"""Tests unitaires de la configuration."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from isenlib.config import AppConfig, load_config


def test_load_defaults_from_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ISENLIB_CONFIG", raising=False)
    cfg = load_config()
    assert isinstance(cfg, AppConfig)
    assert cfg.http.min_delay_seconds > 0
    assert cfg.dump.cache_dir == "cache"
    assert cfg.dump.days_before == 14
    assert cfg.dump.days_after == 14
    assert cfg.root == tmp_path


def test_load_config_from_explicit_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "custom.toml"
    conf.write_text(
        """
[http]
min_delay_seconds = 2.5
max_delay_seconds = 3.0

[dump]
cache_dir = "mon-cache"
days_before = 7
days_after = 21
""",
        encoding="utf-8",
    )
    cfg = load_config(conf)
    assert cfg.http.min_delay_seconds == 2.5
    assert cfg.dump.cache_dir == "mon-cache"
    assert cfg.dump.days_before == 7
    assert cfg.dump.days_after == 21
    assert cfg.cache_path() == tmp_path / "mon-cache"


def test_legacy_default_range_days_maps_to_both_sides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "legacy.toml"
    conf.write_text(
        """
[dump]
default_range_days = 10
""",
        encoding="utf-8",
    )
    cfg = load_config(conf)
    assert cfg.dump.days_before == 10
    assert cfg.dump.days_after == 10


def test_env_file_sets_missing_vars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ISEN_USERNAME", raising=False)
    monkeypatch.delenv("ISEN_PASSWORD", raising=False)
    (tmp_path / ".env").write_text(
        "ISEN_USERNAME=alice\nISEN_PASSWORD=secret\n",
        encoding="utf-8",
    )
    conf = tmp_path / "config.toml"
    conf.write_text(
        '[paths]\nenv_file = ".env"\n',
        encoding="utf-8",
    )
    load_config(conf)
    assert os.environ["ISEN_USERNAME"] == "alice"
    assert os.environ["ISEN_PASSWORD"] == "secret"


def test_env_file_does_not_override_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ISEN_USERNAME", "already")
    (tmp_path / ".env").write_text(
        "ISEN_USERNAME=fromfile\n",
        encoding="utf-8",
    )
    conf = tmp_path / "config.toml"
    conf.write_text('[paths]\nenv_file = ".env"\n', encoding="utf-8")
    load_config(conf)
    assert os.environ["ISEN_USERNAME"] == "already"


def test_absolute_cache_path(tmp_path: Path):
    abs_cache = tmp_path / "abs-cache"
    cfg = AppConfig(root=tmp_path)
    cfg.dump.cache_dir = str(abs_cache)
    assert cfg.cache_path() == abs_cache
