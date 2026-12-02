"""Points d’entrée en ligne de commande."""

from __future__ import annotations

import argparse
import os
import sys

from .client import Client
from .config import load_config
from .dump import dump_all_group_plannings


def main_dump_timetables(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Exporter tous les emplois du temps de groupes WebAurion "
            "(limité en débit, mis en cache, reprenable)."
        )
    )
    parser.add_argument("--config", default=None, help="Chemin vers config.toml")
    parser.add_argument("--start", default=None, help="Date de début jj-mm-aaaa")
    parser.add_argument("--end", default=None, help="Date de fin jj-mm-aaaa")
    parser.add_argument(
        "--force",
        "--redownload",
        action="store_true",
        help="Ignorer le cache et retélécharger chaque groupe",
    )
    parser.add_argument(
        "--missing-only",
        action="store_true",
        help="Ne récupérer que les groupes absents du cache (défaut sauf --force)",
    )
    parser.add_argument(
        "--include-old",
        action="store_true",
        help="Inclure la branche Plannings OLD",
    )
    args = parser.parse_args(argv)

    # Charger la config (peut remplir l’env depuis .env) avant de vérifier.
    config = load_config(args.config)
    username = os.environ.get("ISEN_USERNAME", "").strip()
    password = os.environ.get("ISEN_PASSWORD", "").strip()
    if not username or not password:
        print(
            "ISEN_USERNAME / ISEN_PASSWORD manquants (définir l’env ou créer ./.env)",
            file=sys.stderr,
        )
        return 2

    skip_cached = True
    if args.force:
        skip_cached = False
    elif args.missing_only:
        skip_cached = True

    try:
        client = Client(username=username, password=password, config=config)
        dump_all_group_plannings(
            client,
            start_date=args.start,
            end_date=args.end,
            skip_cached=skip_cached,
            include_old=True if args.include_old else None,
            force=args.force,
        )
    except KeyboardInterrupt:
        print("[dump] interrompu", flush=True)
        return 130
    except Exception:
        import traceback

        print("[dump] FATAL :", flush=True)
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main_dump_timetables())
