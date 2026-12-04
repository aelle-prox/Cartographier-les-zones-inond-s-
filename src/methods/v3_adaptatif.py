"""V3 : seuil adaptatif, ancré sur le seuil commun.

Deux définitions possibles (le groupe en choisit une et l'écrit dans PROTOCOLE.md) :

  mode "tuile" : un seuil par tuile (Otsu), gardé seulement si l'histogramme de la
      tuile montre deux populations, et borné autour du seuil commun.
  mode "local" : un seuil par pixel, à partir de la moyenne de l'indice dans une
      fenêtre glissante, borné autour du seuil commun.

Testé seul : indice NDWI, comme la baseline (seul le seuil change).
Testé en cumul : indice MNDWI (voir v5_cumul.py).
"""
from __future__ import annotations

from src.methods.chaine_d import fabriquer_segment

HYPOTHESES = {
    "tuile": (
        "Le seuil optimal varie d'une tuile a l'autre (J2_C.md). Un seuil d'Otsu par tuile, "
        "garde seulement si l'histogramme est bimodal et borne autour du seuil commun, devrait "
        "s'adapter sans reproduire l'echec d'Otsu sur les tuiles presque sans eau."
    ),
    "local": (
        "Le niveau de l'indice varie dans une meme tuile (eau turbide, zones sombres). Un seuil "
        "qui suit la moyenne locale, borne autour du seuil commun, devrait mieux s'adapter."
    ),
}

# Interface commune : tuile -> masque 0/1 (mode "tuile" par défaut, NDWI, seuil commun de C).
segment = fabriquer_segment("ndwi", seuil="tuile", morpho=False)


def fabriquer_segment_adaptatif(mode: str = "tuile", indice: str = "ndwi",
                                seuil_commun: float | None = None, params=None):
    """Renvoie segment(tile) pour le mode ("tuile" ou "local") et l'indice demandés."""
    if mode not in ("tuile", "local"):
        raise ValueError("mode doit valoir 'tuile' ou 'local', reçu : %r" % mode)
    return fabriquer_segment(indice, seuil=mode, morpho=False,
                             seuil_commun=seuil_commun, params=params)
