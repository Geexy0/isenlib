"""Tests du CLI (sans réseau)."""

from __future__ import annotations

from pathlib import Path

import pytest

from isenlib import cli


def test_cli_missing_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    # Isoler du .env.local du dépôt pour éviter une vraie connexion WebAurion.
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ISEN_USERNAME", raising=False)
    monkeypatch.delenv("ISEN_PASSWORD", raising=False)
    monkeypatch.delenv("ISENLIB_CONFIG", raising=False)

    code = cli.main_dump_timetables([])
    assert code == 2
    err = capsys.readouterr().err
    assert "ISEN_USERNAME" in err


def test_cli_help_exits_zero():
    with pytest.raises(SystemExit) as exc:
        cli.main_dump_timetables(["--help"])
    assert exc.value.code == 0


def test_cli_rejects_start_end_flags():
    with pytest.raises(SystemExit) as exc:
        cli.main_dump_timetables(["--start", "01-12-2026", "--end", "15-12-2026"])
    assert exc.value.code == 2


def test_cli_success_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ISEN_USERNAME", "user")
    monkeypatch.setenv("ISEN_PASSWORD", "pass")

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

    calls: list[dict] = []

    def fake_dump(client, **kwargs):
        calls.append(kwargs)
        return {"ok": True}

    monkeypatch.setattr(cli, "Client", FakeClient)
    monkeypatch.setattr(cli, "dump_all_group_plannings", fake_dump)

    assert cli.main_dump_timetables(["--force"]) == 0
    assert calls and calls[0]["force"] is True
    assert calls[0]["skip_cached"] is False

    calls.clear()
    assert cli.main_dump_timetables([]) == 0
    assert calls[0]["skip_cached"] is False

    calls.clear()
    assert cli.main_dump_timetables(["--missing-only"]) == 0
    assert calls[0]["skip_cached"] is True


def test_cli_campus_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ISEN_USERNAME", "user")
    monkeypatch.setenv("ISEN_PASSWORD", "pass")

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

    calls: list[dict] = []

    def fake_dump(client, **kwargs):
        calls.append(kwargs)
        return {"ok": True}

    monkeypatch.setattr(cli, "Client", FakeClient)
    monkeypatch.setattr(cli, "dump_all_group_plannings", fake_dump)

    assert cli.main_dump_timetables(["--caen", "--brest"]) == 0
    assert set(calls[0]["campuses"]) == {"caen", "brest"}

    calls.clear()
    assert cli.main_dump_timetables(["--campus", "rennes,paris"]) == 0
    assert set(calls[0]["campuses"]) == {"rennes", "paris"}


def test_cli_keyboard_interrupt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ISEN_USERNAME", "user")
    monkeypatch.setenv("ISEN_PASSWORD", "pass")

    def boom(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "Client", boom)
    assert cli.main_dump_timetables([]) == 130


def test_cli_fatal_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ISEN_USERNAME", "user")
    monkeypatch.setenv("ISEN_PASSWORD", "pass")

    def boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(cli, "Client", boom)
    assert cli.main_dump_timetables([]) == 1
    assert "FATAL" in capsys.readouterr().out
