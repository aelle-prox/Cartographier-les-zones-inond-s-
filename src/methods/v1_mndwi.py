"""V1 : MNDWI + seuil commun réglé sur le lot de réglage.

Seul l'indice change par rapport à la baseline (NDWI + seuil commun, v0_commun) :
le protocole de seuillage reste identique, ce qui isole l'effet de l'indice.

Lancement : python src/evaluate.py --version v1 --split reglage --params '{"seuil": <seuil MNDWI>}'
(le seuil MNDWI est réglé par scripts/lancer_d.py --regler et écrit dans results/seuils_d.json).
"""
from __future__ import annotations

from src.methods.chaine_d import regler_seuil_commun, segment_chaine  # noqa: F401

HYPOTHESE = (
    "Le MNDWI remplace le proche infrarouge par le SWIR-1 : le bati et le sol nu "
    "reflechissent davantage le SWIR que l'eau, donc moins de fausses detections "
    "que le NDWI, a seuil commun regle de la meme facon sur le lot de reglage."
)


def segment(tile, seuil=None, **params):
    """Interface commune : tuile (dict ou bandes) -> masque 0/1.

    seuil : seuil commun du MNDWI ; par défaut, lu dans results/seuils_d.json.
    """
    return segment_chaine(tile, indice="mndwi", mode="commun", morpho=False,
                          seuil=seuil, **params)
