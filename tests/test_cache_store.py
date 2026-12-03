"""Tests unitaires du cache disque."""

from __future__ import annotations

from pathlib import Path

from isenlib import cache_store, classification
from isenlib.config import AppConfig, DumpConfig


def _cfg(tmp_path: Path) -> AppConfig:
    return AppConfig(
        dump=DumpConfig(cache_dir="cache", output_dir="dumps"),
        root=tmp_path,
    )


def test_slug_sanitizes_and_joins():
    assert cache_store.slug(["Plannings des groupes", "A1 Caen"]) == (
        "Plannings_des_groupes__A1_Caen"
    )


def test_slug_empty_falls_back():
    assert cache_store.slug(["???"]) == "group"


def test_cache_filename_ignores_date_window(tmp_path: Path):
    cfg = _cfg(tmp_path)
    path = ["Plannings des groupes", "Plannings A1 Caen"]
    a = cache_store.cache_file_for(cfg, path, "A1C EXP")
    b = cache_store.cache_file_for(cfg, path, "A1C EXP")
    assert a == b
    assert "01-12" not in a.name
    assert a.name.endswith("A1C_EXP.json") or "A1C_EXP" in a.name


def test_save_and_load_roundtrip_stable_across_windows(tmp_path: Path):
    cfg = _cfg(tmp_path)
    path = ["Plannings des groupes", "Plannings Années 1", "Plannings A1 Caen"]
    group = {"id": "42", "name": "A1C EXP 2026-2027"}
    report = classification.PlanningReport(
        events=[
            classification.Event(
                id="1",
                start="2026-12-01",
                end="2026-12-01",
                class_name="A1C",
                type="CM",
                subject="Algo",
                description="",
                instructors="Dupont",
                start_time="08:00",
                end_time="10:00",
                room="Amphi",
                class_info="",
            )
        ]
    )

    saved = cache_store.save_cached(
        cfg, path, group, "01-12-2026", "15-12-2026", report
    )
    assert saved.is_file()
    # Même fichier si la fenêtre glissante a bougé le lendemain.
    same = cache_store.cache_file_for(cfg, path, group["name"])
    assert saved == same

    loaded = cache_store.load_cached(
        cfg, path, group["name"], "02-12-2026", "16-12-2026"
    )
    assert loaded is not None
    payload, planning = loaded
    assert payload["group"]["name"] == group["name"]
    assert len(planning.data) == 1
    assert planning.data[0].subject == "Algo"


def test_load_cached_missing_returns_none(tmp_path: Path):
    cfg = _cfg(tmp_path)
    assert (
        cache_store.load_cached(cfg, ["x"], "missing", "01-01-2026", "02-01-2026")
        is None
    )


def test_list_cached_group_names(tmp_path: Path):
    cfg = _cfg(tmp_path)
    path = ["Plannings des groupes", "Campus"]
    report = classification.PlanningReport(events=[])
    cache_store.save_cached(
        cfg,
        path,
        {"id": "1", "name": "Groupe A"},
        "01-12-2026",
        "15-12-2026",
        report,
    )
    # list sans tenir compte de la fenêtre
    names = cache_store.list_cached_group_names(cfg, path)
    assert "Groupe A" in names
