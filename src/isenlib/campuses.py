"""Filtrage des feuilles de planning par campus."""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, TypeVar

# Clés CLI / API (minuscules) → libellé affiché dans WebAurion.
KNOWN_CAMPUSES: dict[str, str] = {
    "brest": "Brest",
    "caen": "Caen",
    "nantes": "Nantes",
    "paris": "Paris",
    "rennes": "Rennes",
}

T = TypeVar("T")


def normalize_campus_name(name: str) -> str:
    return name.strip().lower()


def leaf_matches_campuses(path: Sequence[str], campuses: Sequence[str]) -> bool:
    """True si un segment du chemin contient un campus demandé (mot entier)."""
    wanted = {normalize_campus_name(c) for c in campuses if c and str(c).strip()}
    if not wanted:
        return True
    joined = " / ".join(path)
    for key in wanted:
        label = KNOWN_CAMPUSES.get(key, key)
        if re.search(rf"\b{re.escape(label)}\b", joined, flags=re.IGNORECASE):
            return True
        if key != label.lower() and re.search(
            rf"\b{re.escape(key)}\b", joined, flags=re.IGNORECASE
        ):
            return True
    return False


def filter_leaves_by_campuses(
    leaves: List[T], campuses: Optional[Sequence[str]]
) -> List[T]:
    """Garde les feuilles dont le path correspond à au moins un campus.

    campuses vide / None → aucune filtration (tout garder).
    """
    if not campuses:
        return leaves
    out: List[T] = []
    for leaf in leaves:
        path = getattr(leaf, "path", None)
        if path is None:
            continue
        if leaf_matches_campuses(path, campuses):
            out.append(leaf)
    return out


def campuses_from_cli_flags(
    *,
    campus: Optional[Sequence[str]] = None,
    **flags: bool,
) -> List[str]:
    """Fusionne --campus NAME et les booléens --caen/--brest/..."""
    selected: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        key = normalize_campus_name(raw)
        if not key or key in seen:
            return
        seen.add(key)
        selected.append(key)

    for name, enabled in flags.items():
        if enabled:
            add(name)

    if campus:
        for item in campus:
            for part in str(item).split(","):
                add(part)

    return selected
