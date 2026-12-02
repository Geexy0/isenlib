"""Points d’entrée en ligne de commande."""

from __future__ import annotations

import argparse
import os
import sys

from .campuses import KNOWN_CAMPUSES, campuses_from_cli_flags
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
        help=(
            "Reprise rapide : ignorer les groupes déjà présents en cache "
            "(sans comparer le contenu). Par défaut, chaque groupe est "
            "retéléchargé et mis à jour seulement s’il diffère."
        ),
    )
    parser.add_argument(
        "--include-old",
        action="store_true",
        help="Inclure la branche Plannings OLD",
    )
    parser.add_argument(
        "--campus",
        action="append",
        default=[],
        metavar="NAME",
        help=(
            "Limiter à un campus (répétable ou liste séparée par des virgules). "
            f"Connus : {', '.join(sorted(KNOWN_CAMPUSES))}."
        ),
    )
    for key, label in sorted(KNOWN_CAMPUSES.items()):
        parser.add_argument(
            f"--{key}",
            action="store_true",
            help=f"Limiter aux plannings {label} (équivalent à --campus {key})",
        )
    args = parser.parse_args(argv)

    campus_flags = {key: bool(getattr(args, key)) for key in KNOWN_CAMPUSES}
    campuses = campuses_from_cli_flags(campus=args.campus, **campus_flags)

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

    # Défaut : télécharger + comparer au cache (mettre à jour si différent).
    # --missing-only : reprise rapide (skip si fichier présent, sans comparaison).
    # --force : tout écraser.
    skip_cached = bool(args.missing_only) and not args.force

    try:
        client = Client(username=username, password=password, config=config)
        dump_all_group_plannings(
            client,
            start_date=args.start,
            end_date=args.end,
            skip_cached=skip_cached,
            include_old=True if args.include_old else None,
            force=args.force,
            campuses=campuses or None,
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
