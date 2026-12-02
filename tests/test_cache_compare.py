"""Comparaison cache vs planning distant."""

from __future__ import annotations

from isenlib import cache_store, classification


def _event(**kwargs):
    base = dict(
        id="1",
        start="2026-12-01",
        end="2026-12-01",
        class_name="A1",
        type="CM",
        subject="Algo",
        description="",
        instructors="Dupont",
        start_time="08:00",
        end_time="10:00",
        room="Amphi",
        class_info="",
    )
    base.update(kwargs)
    return classification.Event(**base)


def test_plannings_equal_same_events_different_order():
    a = classification.PlanningReport(events=[_event(id="1"), _event(id="2", subject="B")])
    b = classification.PlanningReport(events=[_event(id="2", subject="B"), _event(id="1")])
    assert cache_store.plannings_equal(a, b) is True


def test_plannings_equal_detects_difference():
    a = classification.PlanningReport(events=[_event(room="A")])
    b = classification.PlanningReport(events=[_event(room="B")])
    assert cache_store.plannings_equal(a, b) is False


def test_plannings_equal_empty():
    empty = classification.PlanningReport(events=[])
    assert cache_store.plannings_equal(empty, empty) is True
    assert (
        cache_store.plannings_equal(empty, classification.PlanningReport(events=[_event()]))
        is False
    )


def test_plannings_equal_ignores_payload_wrapper_fields():
    report = classification.PlanningReport(events=[_event()])
    payload = {
        "path": ["x"],
        "group": {"id": "1", "name": "G"},
        "events": [cache_store.event_to_dict(report.data[0])],
    }
    assert cache_store.plannings_equal(report, cache_store.planning_from_payload(payload))
