"""V2 : nettoyage morphologique appliqué au masque d'une méthode de base.

Testé seul : la base est la baseline v0 (NDWI + seuil commun).
Testé en cumul : la base est la version précédente (voir v5_cumul.py).
"""
from __future__ import annotations

import numpy as np

from src.methods import v0_ndwi_otsu as v0
from src.methods.chaine_d import charger_seuil, nettoyer_masque, pixels_valides

HYPOTHESE = (
    "Le seuillage laisse des pixels d'eau isoles et des petits trous dans les plans "
    "d'eau. Supprimer les petits objets et combler les petits trous devrait ameliorer "
    "l'IoU sans abimer les grandes surfaces ; l'ouverture est desactivee par defaut car "
    "elle supprime aussi les rivieres etroites."
)


def fabriquer_segment_morpho(segment_base, params=None):
    """Renvoie segment(tile) = nettoyage morphologique du masque de `segment_base`."""
    def segment(tile: dict) -> np.ndarray:
        masque = nettoyer_masque(segment_base(tile) > 0, pixels_valides(tile), params)
        return masque.astype(np.uint8)
    return segment


_cache = {}


def segment(tile: dict) -> np.ndarray:
    """Interface commune : baseline v0 (NDWI + seuil commun) puis nettoyage morphologique."""
    if "f" not in _cache:
        base = v0.fabriquer_segment_seuil(charger_seuil("ndwi"))
        _cache["f"] = fabriquer_segment_morpho(base)
    return _cache["f"](tile)
