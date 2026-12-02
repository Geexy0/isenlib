"""Filtres de campus pour l’export d’EDT."""

from __future__ import annotations

import pytest

from isenlib.campuses import (
    KNOWN_CAMPUSES,
    filter_leaves_by_campuses,
    leaf_matches_campuses,
    normalize_campus_name,
)


def test_known_campuses_include_main_sites():
    for name in ("caen", "brest", "rennes", "nantes", "paris"):
        assert name in KNOWN_CAMPUSES


def test_normalize_campus_name():
    assert normalize_campus_name("Caen") == "caen"
    assert normalize_campus_name("  BREST ") == "brest"


@pytest.mark.parametrize(
    "path,campuses,expected",
    [
        (["Plannings des groupes", "Plannings A1 Caen"], ["caen"], True),
        (["Plannings des groupes", "Plannings A1 Caen"], ["brest"], False),
        (["Plannings des groupes", "Plannings M2 Brest"], ["brest", "caen"], True),
        (["Plannings des groupes", "Plannings BTS Prépa 1"], ["caen"], False),
        (["Plannings des groupes", "Plannings A1 Rennes"], ["rennes"], True),
        (["Plannings des groupes", "Plannings A2 Paris"], ["paris"], True),
        (["Plannings des groupes", "Plannings A3 Nantes"], ["nantes"], True),
    ],
)
def test_leaf_matches_campuses(path, campuses, expected):
    assert leaf_matches_campuses(path, campuses) is expected


def test_filter_leaves_by_campuses():
    class Leaf:
        def __init__(self, path):
            self.path = path

    leaves = [
        Leaf(["Plannings des groupes", "Plannings A1 Caen"]),
        Leaf(["Plannings des groupes", "Plannings A1 Brest"]),
        Leaf(["Plannings des groupes", "Plannings FISA 3"]),
    ]
    out = filter_leaves_by_campuses(leaves, ["caen"])
    assert [x.path[-1] for x in out] == ["Plannings A1 Caen"]


def test_filter_leaves_empty_campuses_returns_all():
    class Leaf:
        def __init__(self, path):
            self.path = path

    leaves = [Leaf(["a", "b"])]
    assert filter_leaves_by_campuses(leaves, None) is leaves
    assert filter_leaves_by_campuses(leaves, []) is leaves
