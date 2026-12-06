"""V2 : nettoyage morphologique du masque de la baseline (NDWI + seuil commun).

Lancement : python src/evaluate.py --version v2 --split reglage --params '{"seuil": <seuil NDWI>}'
Pour tester d'autres réglages (sur reglage uniquement) :
    --params '{"seuil": -0.11, "rayon_ouverture": 1, "taille_min_objet": 20}'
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


def segment(tile, seuil=None, **params):
    """Interface commune : baseline v0 (NDWI + seuil commun), puis nettoyage morphologique.

    seuil  : seuil commun du NDWI ; par défaut, celui de C (results/seuil_commun_v0.json).
    params : rayon_ouverture, taille_min_objet, taille_min_trou (voir chaine_d.PARAMS_DEFAUT).
    """
    t = charger_seuil("ndwi") if seuil is None else float(seuil)
    masque = v0.segment(tile, seuil=t)
    propre = nettoyer_masque(masque > 0, pixels_valides(tile), params)
    return propre.astype(np.uint8)
