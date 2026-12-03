"""Disk cache for group timetables (read / write / force refresh)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import classification
from .config import AppConfig


def slug(parts: List[str]) -> str:
    text = "__".join(parts)
    text = re.sub(r"[^\w\-]+", "_", text, flags=re.UNICODE)
    return text.strip("_")[:180] or "group"


def range_key(start_date: str, end_date: str) -> str:
    """Identifiant de fenêtre (métadonnées / summary), pas pour les noms de fichiers."""
    return f"{start_date}_{end_date}"


def cache_file_for(
    config: AppConfig,
    path: List[str],
    group_name: str,
) -> Path:
    # Pas de dates dans le nom : la fenêtre glissante ne doit pas créer un nouveau fichier
    # chaque jour pour le même groupe.
    name = slug(list(path) + [group_name])
    return config.cache_path() / f"{name}.json"


def dump_file_for(
    config: AppConfig,
    path: List[str],
    group_name: str,
) -> Path:
    name = slug(list(path) + [group_name])
    return config.output_path() / f"{name}.json"


_EVENT_COMPARE_KEYS = (
    "id",
    "start",
    "end",
    "class_name",
    "type",
    "subject",
    "description",
    "instructors",
    "start_time",
    "end_time",
    "room",
    "class_info",
)


def event_to_dict(event: Any) -> Dict[str, Any]:
    return {k: getattr(event, k, None) for k in _EVENT_COMPARE_KEYS}


def _event_compare_tuple(event: Any) -> tuple:
    return tuple(getattr(event, k, None) for k in _EVENT_COMPARE_KEYS)


def plannings_equal(
    left: classification.PlanningReport | None,
    right: classification.PlanningReport | None,
) -> bool:
    """Compare two plannings by event content (order-independent)."""
    if left is None or right is None:
        return left is right
    left_events = sorted(_event_compare_tuple(e) for e in (left.data or []))
    right_events = sorted(_event_compare_tuple(e) for e in (right.data or []))
    return left_events == right_events


def planning_from_payload(payload: Dict[str, Any]) -> classification.PlanningReport:
    events = []
    for raw in payload.get("events") or []:
        events.append(
            classification.Event(
                id=raw.get("id"),
                start=raw.get("start"),
                end=raw.get("end"),
                class_name=raw.get("class_name") or "",
                type=raw.get("type") or "",
                subject=raw.get("subject") or "",
                description=raw.get("description") or "",
                instructors=raw.get("instructors") or "",
                start_time=raw.get("start_time") or "",
                end_time=raw.get("end_time") or "",
                room=raw.get("room") or "",
                class_info=raw.get("class_info") or "",
            )
        )
    return classification.PlanningReport(events=events)


def load_cached(
    config: AppConfig,
    path: List[str],
    group_name: str,
    start_date: str = "",
    end_date: str = "",
) -> Optional[Tuple[Dict[str, Any], classification.PlanningReport]]:
    # start_date/end_date gardés pour compat d’appel ; le fichier est stable par groupe.
    del start_date, end_date
    path_file = cache_file_for(config, path, group_name)
    if not path_file.is_file():
        path_file = dump_file_for(config, path, group_name)
    if not path_file.is_file():
        return None
    payload = json.loads(path_file.read_text(encoding="utf-8"))
    return payload, planning_from_payload(payload)


def save_cached(
    config: AppConfig,
    path: List[str],
    group: Dict[str, str],
    start_date: str,
    end_date: str,
    report: classification.PlanningReport,
) -> Path:
    config.cache_path().mkdir(parents=True, exist_ok=True)
    config.output_path().mkdir(parents=True, exist_ok=True)
    payload = {
        "path": path,
        "group": group,
        "start_date": start_date,
        "end_date": end_date,
        "events": [event_to_dict(e) for e in report.data],
    }
    cache_path = cache_file_for(config, path, group["name"])
    dump_path = dump_file_for(config, path, group["name"])
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    cache_path.write_text(text, encoding="utf-8")
    dump_path.write_text(text, encoding="utf-8")
    return cache_path


def list_cached_group_names(
    config: AppConfig,
    path: List[str],
    start_date: str = "",
    end_date: str = "",
) -> set[str]:
    """Group names already cached for this leaf (indépendant de la fenêtre de dates)."""
    del start_date, end_date
    prefix = slug(list(path)) + "__"
    names: set[str] = set()
    for folder in (config.cache_path(), config.output_path()):
        if not folder.is_dir():
            continue
        for f in folder.glob(f"{prefix}*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                name = (data.get("group") or {}).get("name")
                if name:
                    names.add(name)
            except Exception:
                continue
    return names
