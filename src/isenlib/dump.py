"""Bulk dump of every group timetable with resume-friendly disk cache."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

from . import cache_store
from .campuses import filter_leaves_by_campuses
from .client import Client


def dump_all_group_plannings(
    client: Client,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    skip_cached: Optional[bool] = None,
    include_old: Optional[bool] = None,
    *,
    force: bool = False,
    campuses: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Walk every leaf under Plannings des groupes and fetch each group calendar.

    force=True → redownload all groups and overwrite cache.
    skip_cached=True → reprise rapide : skip réseau si un fichier cache existe
    (présence seule).
    skip_cached=False (défaut) → toujours télécharger et comparer au cache ;
    n’écrire que s’il manque ou si les événements diffèrent.
    campuses → filtrer par campus (ex. caen, brest).
    """
    cfg = client.config
    start_date, end_date = (
        (start_date, end_date)
        if start_date and end_date
        else client.resolve_default_dates()
    )
    if force:
        skip_cached = False
    elif skip_cached is None:
        skip_cached = False
    include_old = cfg.dump.include_old if include_old is None else include_old
    campus_filter: Optional[List[str]] = (
        [str(c) for c in campuses] if campuses else None
    )

    cache_dir = cfg.cache_path()
    out_dir = cfg.output_path()
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    range_key = cache_store.range_key(start_date, end_date)
    print(
        f"[dump] discovering tree (throttled "
        f"{cfg.http.min_delay_seconds}-{cfg.http.max_delay_seconds}s) "
        f"force={force} skip_cached={skip_cached} "
        f"campuses={campus_filter or 'all'}..."
    )
    leaves = client.iter_group_leaves(include_old=include_old)
    leaves = filter_leaves_by_campuses(leaves, campus_filter)
    summary: Dict[str, Any] = {
        "start_date": start_date,
        "end_date": end_date,
        "range_key": range_key,
        "force": force,
        "campuses": campus_filter or [],
        "leaves": len(leaves),
        "groups_total": 0,
        "new": 0,
        "updated": 0,
        "unchanged": 0,
        "skipped_cached": 0,
        "errors": [],
        "files": [],
    }

    print(f"[dump] leaves={len(leaves)} range={start_date}..{end_date}")

    for leaf_index, leaf in enumerate(leaves, 1):
        print(f"[dump] ({leaf_index}/{len(leaves)}) leaf={' / '.join(leaf.path)}")
        try:
            cached_names = set()
            if skip_cached and not force:
                cached_names = cache_store.list_cached_group_names(
                    cfg, leaf.path, start_date, end_date
                )

            for group, report, error, status in client.iter_leaf_group_plannings(
                leaf,
                start_date=start_date,
                end_date=end_date,
                skip_group_ids=cached_names,
                use_cache=True,
                force=force,
                compare_cache=True,
            ):
                summary["groups_total"] += 1
                out_file = cache_store.dump_file_for(cfg, leaf.path, group["name"])

                if error:
                    summary["errors"].append(
                        {
                            "path": leaf.path,
                            "group": group,
                            "error": error,
                        }
                    )
                    print(f"  ! {group['name']}: {error}")
                    continue

                if status == "skipped" or report is None:
                    summary["skipped_cached"] += 1
                    print(f"  - skip cached {group['name']}")
                    continue

                if status == "unchanged":
                    summary["unchanged"] += 1
                    print(
                        f"  · unchanged {group['name']}: {len(report.data)} events"
                    )
                    continue

                if status == "updated":
                    summary["updated"] += 1
                    summary["files"].append(str(out_file))
                    print(f"  ~ updated {group['name']}: {len(report.data)} events")
                    continue

                summary["new"] += 1
                summary["files"].append(str(out_file))
                print(f"  + new {group['name']}: {len(report.data)} events")
        except Exception as exc:
            summary["errors"].append({"path": leaf.path, "error": str(exc)})
            print(f"  ! leaf failed: {exc}")

    # Summary stable (pas daté) pour ne pas empiler un fichier par jour.
    summary_path = out_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[dump] done new={summary['new']} updated={summary['updated']} "
        f"unchanged={summary['unchanged']} skipped={summary['skipped_cached']} "
        f"errors={len(summary['errors'])}"
    )
    print(f"[dump] summary -> {summary_path}")
    return summary
