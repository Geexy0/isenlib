# isenlib

[![CI](https://github.com/Geexy0/isenlib/actions/workflows/ci.yml/badge.svg)](https://github.com/Geexy0/isenlib/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/isenlib.svg)](https://pypi.org/project/isenlib/)
[![Python](https://img.shields.io/pypi/pyversions/isenlib.svg)](https://pypi.org/project/isenlib/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Client Python non officiel pour **WebAurion ISEN-Ouest** : connexion, données personnelles, et découverte / export des **emplois du temps de groupes**, avec limitation de débit et cache disque.

Inspiré de [ISENpy](https://github.com/CorentinMre/ISENpy) (MIT). Non affilié à l’ISEN ni à WebAurion.

| | |
|---|---|
| **GitHub** | [github.com/Geexy0/isenlib](https://github.com/Geexy0/isenlib) |
| **PyPI** | [pypi.org/project/isenlib](https://pypi.org/project/isenlib/) |

## Installation

```bash
pip install isenlib
# ou depuis un clone local :
pip install .
```

Nécessite Python 3.10+.

## Développement

```bash
pip install -e ".[dev]"
pytest -q --cov=isenlib
```

## Identifiants

Définir les variables d’environnement (ou un fichier `.env` dans le répertoire de travail) :

```bash
export ISEN_USERNAME="votre.login"
export ISEN_PASSWORD="votre-mot-de-passe"
```

Copier `.env.example` → `.env` si vous préférez un fichier. Ne jamais committer les identifiants.

## Configuration (optionnelle)

Les valeurs par défaut sont livrées dans le paquet. Surcharge via `./config.toml`, `~/.config/isenlib/config.toml`, ou `ISENLIB_CONFIG=/chemin/vers.toml`.

```toml
[http]
min_delay_seconds = 0.5
max_delay_seconds = 1.0

[dump]
cache_dir = "cache"
output_dir = "dumps"
default_range_days = 14
# Fenêtre fixe (jj-mm-aaaa) — dans le config, pas en CLI :
start_date = "01-12-2026"
end_date = "15-12-2026"
```

Voir `config.example.toml`. Autre fichier : `isen-dump-timetables --config /chemin/vers.toml`.

Les chemins relatifs `cache` / `dumps` sont résolus depuis le **répertoire de travail courant**.

## CLI

```bash
# retélécharger et mettre à jour seulement si le contenu a changé
isen-dump-timetables

# reprise rapide : ne toucher que les groupes absents du cache (pas de diff)
isen-dump-timetables --missing-only

# tout écraser
isen-dump-timetables --force

# un ou plusieurs campus seulement
isen-dump-timetables --caen
isen-dump-timetables --caen --brest
isen-dump-timetables --campus rennes --campus paris
isen-dump-timetables --campus nantes,brest

# avec un config précis (dates start_date / end_date dedans)
isen-dump-timetables --config ./config.toml
```

Campus reconnus : `brest`, `caen`, `nantes`, `paris`, `rennes`.

La fenêtre de dates se règle dans le **config** (`start_date` / `end_date`, ou `default_range_days`).  
Par défaut le dump **compare** le planning distant au JSON en cache et n’écrit que s’il diffère (ou s’il manque).

## Bibliothèque

```python
import os
from isenlib import Client, load_config

cfg = load_config()
client = Client(os.environ["ISEN_USERNAME"], os.environ["ISEN_PASSWORD"], config=cfg)

print(client.getMyClass())
print(len(client.planning().data))

report = client.getOtherPlanning(
    path=["Plannings des groupes", "Plannings Années 1", "Plannings A1 Caen"],
    group_name="A1C EXP 2026-2027",
    use_cache=True,
)

# reprendre les groupes manquants dans ./cache et ./dumps
client.redownload_timetables(only_missing=True)

# écraser le cache
client.redownload_timetables(force=True)
```

D’autres exemples dans `examples/`.

## Remarques

- Le trafic est limité ; ne pas supprimer les délais si vous tenez à votre IP et nen souhaitez pas envoyer un mail aà la DSI.
- Le téléchargement des bulletins ne fonctionne que si WebAurion expose des PDF pour le compte.
- Ce client interroge un portail scolaire privé — à utiliser uniquement avec des identifiants que vous êtes autorisé à utiliser.
