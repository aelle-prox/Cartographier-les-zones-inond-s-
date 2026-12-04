"""V1 : MNDWI + seuil commun réglé sur le lot de réglage.

Seul l'indice change par rapport à la baseline (NDWI + seuil commun, v0) : le
protocole de seuillage reste identique, ce qui isole l'effet de l'indice.
"""
from __future__ import annotations

from src.methods.chaine_d import fabriquer_segment, regler_seuil_commun  # noqa: F401

HYPOTHESE = (
    "Le MNDWI remplace le proche infrarouge par le SWIR-1 : le bati et le sol nu "
    "reflechissent davantage le SWIR que l'eau, donc moins de fausses detections "
    "que le NDWI, a seuil commun regle de la meme facon sur le lot de reglage."
)

# Interface commune : tuile -> masque 0/1. Le seuil commun du MNDWI est lu dans
# results/seuils_d.json (écrit par : python scripts/run_d.py --version v1 --split reglage).
segment = fabriquer_segment("mndwi", seuil="commun", morpho=False)


def fabriquer_segment_seuil(seuil: float, params=None):
    """Variante à seuil imposé (essais rapides, sans fichier de résultats)."""
    return fabriquer_segment("mndwi", seuil="commun", morpho=False,
                             seuil_commun=seuil, params=params)
