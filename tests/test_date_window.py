"""Fenêtre de dates dynamique autour d’aujourd’hui."""

from __future__ import annotations

from datetime import date

from isenlib.config import DumpConfig, resolve_dump_window


def test_resolve_dump_window_14_before_14_after():
    today = date(2026, 12, 2)
    start, end = resolve_dump_window(
        DumpConfig(days_before=14, days_after=14),
        today=today,
    )
    assert start == "18-11-2026"
    assert end == "16-12-2026"


def test_resolve_dump_window_asymmetric():
    today = date(2026, 6, 15)
    start, end = resolve_dump_window(
        DumpConfig(days_before=7, days_after=3),
        today=today,
    )
    assert start == "08-06-2026"
    assert end == "18-06-2026"


def test_resolve_dump_window_clamps_negative_to_zero():
    today = date(2026, 1, 10)
    start, end = resolve_dump_window(
        DumpConfig(days_before=-5, days_after=2),
        today=today,
    )
    assert start == "10-01-2026"
    assert end == "12-01-2026"
