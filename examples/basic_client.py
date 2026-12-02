"""Exemple minimal : connexion + emploi du temps personnel."""

from __future__ import annotations

import os
import sys

from isenlib import Client, load_config


def main() -> int:
    user = os.environ.get("ISEN_USERNAME", "").strip()
    password = os.environ.get("ISEN_PASSWORD", "").strip()
    if not user or not password:
        print("Définir ISEN_USERNAME et ISEN_PASSWORD", file=sys.stderr)
        return 2

    client = Client(user, password, config=load_config())
    print("classe :", client.getMyClass())
    planning = client.planning()
    print("événements :", len(planning.data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
