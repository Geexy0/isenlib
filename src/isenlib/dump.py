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
    skip_cached=True (default from config when force is False) → resume.
    campuses → ne garder que les feuilles dont le chemin contient ces campus
    (ex. caen, brest). None / vide = tous les campus.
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
        skip_cached = cfg.dump.skip_cached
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
        "force": force,
        "campuses": campus_filter or [],
        "leaves": len(leaves),
        "groups_total": 0,
        "fetched": 0,
        "from_cache": 0,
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

            for group, report, error in client.iter_leaf_group_plannings(
                leaf,
                start_date=start_date,
                end_date=end_date,
                skip_group_ids=cached_names,
                use_cache=True,
                force=force,
            ):
                summary["groups_total"] += 1
                out_file = cache_store.dump_file_for(
                    cfg, leaf.path, group["name"], start_date, end_date
                )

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

                if report is None:
                    # skipped via skip_group_ids
                    summary["skipped_cached"] += 1
                    print(f"  - skip cached {group['name']}")
                    continue

                # Iterator already saved when fetching; if loaded from cache inside
                # iterator, report is non-None and already on disk.
                if group["name"] in cached_names and not force:
                    summary["from_cache"] += 1
                    print(f"  · cache hit {group['name']}: {len(report.data)} events")
                else:
                    summary["fetched"] += 1
                    summary["files"].append(str(out_file))
                    print(f"  + {group['name']}: {len(report.data)} events")
        except Exception as exc:
            summary["errors"].append({"path": leaf.path, "error": str(exc)})
            print(f"  ! leaf failed: {exc}")

    summary_path = out_dir / f"summary_{range_key}.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[dump] done fetched={summary['fetched']} "
        f"skipped={summary['skipped_cached']} "
        f"cache_hits={summary['from_cache']} errors={len(summary['errors'])}"
    )
    print(f"[dump] summary -> {summary_path}")
    return summary
