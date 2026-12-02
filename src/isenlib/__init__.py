"""
isenlib — client WebAurion limité en débit pour l’ISEN-Ouest.

Basé sur le projet non officiel ISENpy (MIT © CorentinMre), avec
limitation de débit, cache disque et export des EDT de groupes.
"""

__title__ = "isenlib"
__author__ = "isenlib contributors"
__license__ = "MIT"
__copyright__ = "Copyright (c) CorentinMre and isenlib contributors"
__version__ = "0.9.3"

from .client import Client
from .config import load_config
from .dump import dump_all_group_plannings
from . import cache_store
from .campuses import KNOWN_CAMPUSES, filter_leaves_by_campuses

__all__ = [
    "Client",
    "load_config",
    "dump_all_group_plannings",
    "cache_store",
    "KNOWN_CAMPUSES",
    "filter_leaves_by_campuses",
    "__version__",
]
