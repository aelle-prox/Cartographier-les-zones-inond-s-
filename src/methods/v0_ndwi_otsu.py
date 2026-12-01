"""V0 : baseline NDWI + seuil d'Otsu calculé tuile par tuile."""
from __future__ import annotations

import numpy as np
from skimage.filters import threshold_otsu

from src.io_tiles import BANDES


def calculer_ndwi(tile: dict) -> np.ndarray:
    """NDWI = (Vert - NIR) / (Vert + NIR). NaN là où le dénominateur est nul."""
    vert = tile["bands"][BANDES["vert"]]
    nir = tile["bands"][BANDES["nir"]]
    somme = vert + nir
    ndwi = np.full(vert.shape, np.nan, dtype=np.float32)
    np.divide(vert - nir, somme, out=ndwi, where=somme > 0)
    return ndwi


def segment(tile: dict) -> np.ndarray:
    """Interface commune : prend une tuile, renvoie un masque binaire (1 = eau).

    Le seuil d'Otsu est calculé sur les pixels où le NDWI est défini.
    La vérité terrain n'est jamais utilisée ici.
    """
    ndwi = calculer_ndwi(tile)
    valides = np.isfinite(ndwi)
    masque = np.zeros(ndwi.shape, dtype=np.uint8)
    if valides.sum() == 0 or np.ptp(ndwi[valides]) == 0:
        return masque  # tuile sans information exploitable : pas d'eau
    seuil = threshold_otsu(ndwi[valides])
    masque[valides & (ndwi > seuil)] = 1
    return masque
