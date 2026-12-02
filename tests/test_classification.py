"""Tests des structures de données planning."""

from __future__ import annotations

from isenlib import cache_store, classification


def test_planning_report_getitem():
    ev = classification.Event(
        id="1",
        start="a",
        end="b",
        class_name="c",
        type="CM",
        subject="s",
        description="",
        instructors="",
        start_time="",
        end_time="",
        room="",
        class_info="",
    )
    report = classification.PlanningReport(events=[ev])
    assert report["data"] is report.data
    assert len(report.data) == 1


def test_event_to_dict_and_back():
    ev = classification.Event(
        id="9",
        start="2026-12-01T08:00:00",
        end="2026-12-01T10:00:00",
        class_name="A1",
        type="TD",
        subject="Maths",
        description="desc",
        instructors="Prof",
        start_time="08:00",
        end_time="10:00",
        room="B12",
        class_info="info",
    )
    raw = cache_store.event_to_dict(ev)
    report = cache_store.planning_from_payload({"events": [raw]})
    assert report.data[0].subject == "Maths"
    assert report.data[0].room == "B12"


def test_planning_from_payload_empty():
    report = cache_store.planning_from_payload({})
    assert report.data == []
