"""V3 : seuil adaptatif, ancré sur le seuil commun.

Deux définitions possibles (le groupe en choisit une et l'écrit dans PROTOCOLE.md) :

  mode "tuile" : un seuil par tuile (Otsu), gardé seulement si l'histogramme de la
      tuile montre deux populations, et borné autour du seuil commun.
  mode "local" : un seuil par pixel, à partir de la moyenne de l'indice dans une
      fenêtre glissante, borné autour du seuil commun.

Testé seul : indice NDWI, comme la baseline (seul le seuil change).
Testé en cumul : indice MNDWI (voir v5_cumul.py).

Lancement :
    python src/evaluate.py --version v3_tuile --module v3 --split reglage --params '{"mode": "tuile", "seuil": <seuil NDWI>}'
    python src/evaluate.py --version v3_local --module v3 --split reglage --params '{"mode": "local", "seuil": <seuil NDWI>}'
"""
from __future__ import annotations

from src.methods.chaine_d import segment_chaine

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


def segment(tile, mode="tuile", indice="ndwi", seuil=None, **params):
    """Interface commune : tuile (dict ou bandes) -> masque 0/1.

    mode   : "tuile" ou "local".
    indice : "ndwi" (défaut, test seul) ou "mndwi" (cumul).
    seuil  : seuil commun de l'indice (ancrage) ; par défaut, lu dans results/.
    params : marge_seuil, eta_min, fenetre_locale, offset_local (voir chaine_d.PARAMS_DEFAUT).
    """
    if mode not in ("tuile", "local"):
        raise ValueError("mode doit valoir 'tuile' ou 'local', reçu : %r" % mode)
    return segment_chaine(tile, indice=indice, mode=mode, morpho=False,
                          seuil=seuil, **params)
