"""Exporter ou reprendre tous les EDT de groupes dans ./cache et ./dumps."""

from __future__ import annotations

import os
import sys

from isenlib import Client, dump_all_group_plannings, load_config


def main() -> int:
    user = os.environ.get("ISEN_USERNAME", "").strip()
    password = os.environ.get("ISEN_PASSWORD", "").strip()
    if not user or not password:
        print("Définir ISEN_USERNAME et ISEN_PASSWORD", file=sys.stderr)
        return 2

    client = Client(user, password, config=load_config())
    summary = dump_all_group_plannings(client, skip_cached=True)
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
