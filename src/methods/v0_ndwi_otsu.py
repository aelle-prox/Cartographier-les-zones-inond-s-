"""V0 : baseline NDWI. Deux variantes : Otsu par tuile, et seuil commun réglé sur le lot de réglage."""
from __future__ import annotations

import numpy as np
from skimage.filters import threshold_otsu

from src.io_tiles import BANDES, DATA_RAW, charger_tuile
from src.metrics import NODATA_VALUE

GRILLE_PAR_DEFAUT = np.linspace(-0.5, 0.5, 101)  # seuils testés, pas de 0,01


def _bandes(tile):
    """Accepte le dictionnaire d'une tuile ou directement le tableau (13, H, W)."""
    return tile["bands"] if isinstance(tile, dict) else tile


def calculer_ndwi(tile) -> np.ndarray:
    """NDWI = (Vert - NIR) / (Vert + NIR). NaN là où le dénominateur est nul."""
    bands = _bandes(tile)
    vert = bands[BANDES["vert"]]
    nir = bands[BANDES["nir"]]
    somme = vert + nir
    ndwi = np.full(vert.shape, np.nan, dtype=np.float32)
    np.divide(vert - nir, somme, out=ndwi, where=somme > 0)
    return ndwi


def segment(tile, seuil="tuile") -> np.ndarray:
    """seuil="tuile" : Otsu par tuile ; sinon seuil fixe (variante seuil commun)."""
    ndwi = calculer_ndwi(tile)
    valides = np.isfinite(ndwi)
    masque = np.zeros(ndwi.shape, dtype=np.uint8)
    if valides.sum() == 0:
        return masque
    if seuil == "tuile":
        if np.ptp(ndwi[valides]) == 0:
            return masque
        s = threshold_otsu(ndwi[valides])
    else:
        s = float(seuil)
    masque[valides & (ndwi > s)] = 1
    return masque


def fabriquer_segment_seuil(seuil: float):
    """Variante 2 : renvoie une fonction tuile -> masque qui applique un seuil FIXE (le même pour toutes les tuiles)."""
    def segment_seuil(tile: dict) -> np.ndarray:
        ndwi = calculer_ndwi(tile)
        masque = np.zeros(ndwi.shape, dtype=np.uint8)
        masque[np.isfinite(ndwi) & (ndwi > seuil)] = 1
        return masque
    return segment_seuil


def regler_seuil_commun(ids, racine=DATA_RAW, grille=GRILLE_PAR_DEFAUT):
    """Cherche le seuil qui maximise l'IoU moyen (tuile par tuile) sur les tuiles `ids`.

    À appeler UNIQUEMENT avec la liste de réglage, jamais avec le test.
    Astuce de calcul : on trie, par tuile, les NDWI des pixels d'eau et de non-eau.
    Le nombre de pixels au-dessus d'un seuil s'obtient alors avec searchsorted,
    pour tous les seuils d'un coup, sans boucle sur les seuils.
    """
    ious = np.full((len(ids), len(grille)), np.nan)
    for i, tid in enumerate(ids):
        tile = charger_tuile(tid, racine)
        ndwi, truth = calculer_ndwi(tile), tile["truth"]
        valide = truth != NODATA_VALUE                      # pixels sans donnée exclus
        fini = np.isfinite(ndwi)
        eau = np.sort(ndwi[valide & fini & (truth == 1)])
        non_eau = np.sort(ndwi[valide & fini & (truth == 0)])
        n_eau_total = int((valide & (truth == 1)).sum())    # y compris NDWI indéfini (jamais prédit eau)

        tp = len(eau) - np.searchsorted(eau, grille, side="right")      # eau réelle avec NDWI > s
        fp = len(non_eau) - np.searchsorted(non_eau, grille, side="right")
        fn = n_eau_total - tp
        with np.errstate(divide="ignore", invalid="ignore"):
            ious[i] = tp / (tp + fp + fn)                   # 0/0 = NaN : tuile ignorée à ce seuil
    iou_moy = np.nanmean(ious, axis=0)
    k = int(np.nanargmax(iou_moy))
    return float(grille[k]), float(iou_moy[k]), grille, iou_moy