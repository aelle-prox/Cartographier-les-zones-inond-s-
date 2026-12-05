"""
metrics.py — Métriques d'évaluation pour la cartographie des zones inondées.

IDÉE GÉNÉRALE
-------------
Pour chaque tuile on a deux images de même taille :
  - `truth` : le masque de référence (vérité terrain)
  - `pred`  : le masque produit par une méthode (NDWI+Otsu, forêt aléatoire...)
On compare les deux pixel par pixel. Chaque pixel valide tombe dans 4 cases :

                        vérité = eau        vérité = pas eau
    prédit = eau        TP (vrai positif)   FP (faux positif : fausse alerte)
    prédit = pas eau    FN (faux négatif : eau ratée)   TN (vrai négatif)

Toutes les métriques ci-dessous se calculent à partir de TP, FP, FN, TN.

  IoU  = TP / (TP + FP + FN)         "recouvrement" entre eau prédite et eau réelle
  Dice = 2·TP / (2·TP + FP + FN)     proche de l'IoU, un peu plus indulgent
  Surface = nombre de pixels d'eau × aire d'un pixel (en hectares)

CONVENTIONS (voir PROTOCOLE.md)
-------------------------------
  - Pixels sans donnée dans le masque de référence : NODATA_VALUE (-1, valeur
    donnée par la documentation de Sen1Floods11). Ils sont EXCLUS de tout :
    métriques ET surfaces.
  - Eau = 1, pas eau = 0 dans la vérité.
  - L'aire d'un pixel n'est PAS une constante : les images sont en EPSG:4326, donc
    un pixel de "10 m" couvre moins de 0,01 ha dès qu'on s'éloigne de l'équateur
    (≈ 100 m² × cos(latitude)). Elle est fournie PAR TUILE (tableau de A) et
    DOIT être passée à evaluate_tile : il n'y a volontairement pas de valeur par
    défaut, pour qu'un oubli provoque une erreur plutôt qu'un résultat faux.
    Elle n'affecte que les grandeurs en hectares (surfaces, biais, erreur absolue) ;
    IoU, Dice et erreur relative n'en dépendent pas.
  - Biais signé = surface prédite − surface réelle (positif = la méthode surestime).
  - IoU / Dice indéfinis (union vide = aucune eau ni dans la vérité ni dans la
    prédiction) : on renvoie NaN. Le résumé les ignore, la surface les garde.
    Une fausse alerte sur une tuile sans eau donne IoU = 0 (défini).
"""

from __future__ import annotations

import math

import numpy as np

NODATA_VALUE = -1  # Sen1Floods11 : -1 = sans donnée / non valide, 0 = pas eau, 1 = eau


# ---------------------------------------------------------------------------
# Briques de base
# ---------------------------------------------------------------------------
def _prepare(pred, truth, nodata: int = NODATA_VALUE):
    """Aligne pred et truth, retire les pixels sans donnée, renvoie deux
    tableaux booléens 1D (p = prédit eau, t = vraiment eau) sur pixels valides."""
    pred = np.asarray(pred)
    truth = np.asarray(truth)
    if pred.shape != truth.shape:
        raise ValueError(f"Tailles différentes : pred {pred.shape} vs truth {truth.shape}")
    valid = truth != nodata          # True là où la vérité est connue
    p = pred[valid] > 0              # masque binaire prédit (0/1, bool, 0/255 : tout > 0 = eau)
    t = truth[valid] == 1            # eau réelle
    return p, t


def confusion_counts(pred, truth, nodata: int = NODATA_VALUE) -> dict:
    """Compte TP, FP, FN, TN sur les pixels valides."""
    p, t = _prepare(pred, truth, nodata)
    tp = int(np.sum(p & t))
    fp = int(np.sum(p & ~t))
    fn = int(np.sum(~p & t))
    tn = int(np.sum(~p & ~t))
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def iou_from_counts(tp: int, fp: int, fn: int) -> float:
    """IoU = TP / (TP + FP + FN). NaN si l'union est vide (tuile sans eau des deux côtés)."""
    union = tp + fp + fn
    return float("nan") if union == 0 else tp / union


def dice_from_counts(tp: int, fp: int, fn: int) -> float:
    """Dice = 2·TP / (2·TP + FP + FN). NaN si le dénominateur est nul."""
    denom = 2 * tp + fp + fn
    return float("nan") if denom == 0 else 2 * tp / denom


def water_area_ha(n_water_pixels: int, pixel_area_ha: float) -> float:
    """Surface en hectares = nombre de pixels d'eau × aire d'un pixel (propre à la tuile)."""
    return n_water_pixels * pixel_area_ha


# ---------------------------------------------------------------------------
# Évaluation d'UNE tuile
# ---------------------------------------------------------------------------
def evaluate_tile(pred, truth, *, pixel_area_ha: float, nodata: int = NODATA_VALUE) -> dict:
    """Toutes les métriques d'une tuile dans un dictionnaire (une ligne de per_tile/*.csv).

    `pixel_area_ha` est OBLIGATOIRE et se passe par mot-clé :
        evaluate_tile(pred, truth, pixel_area_ha=aires[tile_id])
    """
    if not (math.isfinite(pixel_area_ha) and pixel_area_ha > 0):
        raise ValueError(f"pixel_area_ha invalide : {pixel_area_ha!r}")

    c = confusion_counts(pred, truth, nodata)
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]

    pred_ha = water_area_ha(tp + fp, pixel_area_ha)   # eau prédite (pixels valides seulement)
    true_ha = water_area_ha(tp + fn, pixel_area_ha)   # eau réelle
    bias_ha = pred_ha - true_ha                       # signé : > 0 = surestimation
    err_abs_ha = abs(bias_ha)
    # Erreur relative : impossible à définir si la tuile n'a pas d'eau réelle.
    err_rel_pct = 100.0 * err_abs_ha / true_ha if true_ha > 0 else float("nan")

    return {
        **c,
        "n_valid": tp + fp + fn + tn,
        "pixel_area_ha": pixel_area_ha,
        "iou": iou_from_counts(tp, fp, fn),
        "dice": dice_from_counts(tp, fp, fn),
        "pred_ha": pred_ha,
        "true_ha": true_ha,
        "bias_ha": bias_ha,
        "err_abs_ha": err_abs_ha,
        "err_rel_pct": err_rel_pct,
    }


# ---------------------------------------------------------------------------
# Résumé sur PLUSIEURS tuiles (colonnes du journal.csv)
# ---------------------------------------------------------------------------
def _nan_stat(func, values):
    """Applique une statistique en ignorant les NaN ; NaN si rien d'exploitable."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    return float("nan") if arr.size == 0 else float(func(arr))


def summarize_tiles(tile_results: list[dict]) -> dict:
    """Résume une liste de résultats par tuile.

    - iou_moy / iou_mediane / iou_iqr : calculés TUILE PAR TUILE (chaque tuile pèse pareil).
    - iou_globale : calculée sur tous les pixels cumulés (les grandes tuiles dominent).
    - Les IoU indéfinis (NaN) sont ignorés dans le résumé de l'IoU ; ils restent
      comptés dans l'erreur de surface.
    - Erreurs de surface : moyenne ET médiane (la médiane est plus robuste : une
      petite inondation peut donner une erreur relative énorme). L'erreur relative
      n'est définie que sur les tuiles avec eau.
    - n_fausses_alertes_sans_eau : nombre de tuiles SANS eau réelle où la méthode a
      pourtant prédit de l'eau (invisible dans l'IoU quand l'autre méthode est NaN).
    """
    if not tile_results:
        raise ValueError("Liste de tuiles vide")

    iou = [r["iou"] for r in tile_results]
    dice = [r["dice"] for r in tile_results]
    err_abs = [r["err_abs_ha"] for r in tile_results]
    err_rel = [r["err_rel_pct"] for r in tile_results]
    bias = [r["bias_ha"] for r in tile_results]
    tp = sum(r["tp"] for r in tile_results)
    fp = sum(r["fp"] for r in tile_results)
    fn = sum(r["fn"] for r in tile_results)
    sans_eau = [r for r in tile_results if r["true_ha"] == 0]

    return {
        "n_tuiles": len(tile_results),
        "n_tuiles_iou_defini": int(np.sum(~np.isnan(np.asarray(iou, dtype=float)))),
        "n_tuiles_sans_eau": len(sans_eau),
        "n_fausses_alertes_sans_eau": sum(1 for r in sans_eau if r["pred_ha"] > 0),
        "iou_moy": _nan_stat(np.mean, iou),
        "iou_mediane": _nan_stat(np.median, iou),
        "iou_iqr": _nan_stat(lambda a: np.percentile(a, 75) - np.percentile(a, 25), iou),
        "iou_globale": iou_from_counts(tp, fp, fn),
        "dice_moy": _nan_stat(np.mean, dice),
        "dice_mediane": _nan_stat(np.median, dice),
        "err_surface_abs_ha": _nan_stat(np.mean, err_abs),
        "err_surface_abs_ha_mediane": _nan_stat(np.median, err_abs),
        "err_surface_rel_pct": _nan_stat(np.mean, err_rel),
        "err_surface_rel_pct_mediane": _nan_stat(np.median, err_rel),
        "biais_ha": _nan_stat(np.mean, bias),
        "biais_ha_mediane": _nan_stat(np.median, bias),
    }


# ---------------------------------------------------------------------------
# Auto-test sur un exemple calculé À LA MAIN
# ---------------------------------------------------------------------------
def run_self_test() -> None:
    """Lève une AssertionError si une formule est fausse.

    Exemple 4x4 (-1 = sans donnée) :

        vérité        prédiction
        1  1  0  0    1  0  0  0
        1  1  0  0    1  1  1  0
        0  0  0 -1    0  0  0  1   <- pixel ignoré (vérité = -1)
        0  0  0 -1    1  0  0  0   <- (col. 4 ignorée ; le 1 de gauche est un FP)

    Calcul à la main sur les 14 pixels valides :
        TP = 3, FN = 1, FP = 2, TN = 8
        IoU  = 3 / (3+1+2)   = 0,5
        Dice = 6 / (6+1+2)   = 2/3
    Avec une aire de pixel de TEST de 0,01 ha (valeur choisie pour simplifier le calcul) :
        Surface prédite = 5 px = 0,05 ha ; réelle = 4 px = 0,04 ha
        Biais = +0,01 ha ; erreur absolue = 0,01 ha ; relative = 25 %
    """
    truth = np.array([[1, 1, 0, 0],
                      [1, 1, 0, 0],
                      [0, 0, 0, -1],
                      [0, 0, 0, -1]])
    pred = np.array([[1, 0, 0, 0],
                     [1, 1, 1, 0],
                     [0, 0, 0, 1],
                     [1, 0, 0, 0]])

    r = evaluate_tile(pred, truth, pixel_area_ha=0.01)
    assert (r["tp"], r["fn"], r["fp"], r["tn"]) == (3, 1, 2, 8), r
    assert r["n_valid"] == 14
    assert math.isclose(r["iou"], 0.5)
    assert math.isclose(r["dice"], 2 / 3)
    assert math.isclose(r["pred_ha"], 0.05)
    assert math.isclose(r["true_ha"], 0.04)
    assert math.isclose(r["bias_ha"], 0.01, abs_tol=1e-12)
    assert math.isclose(r["err_rel_pct"], 25.0)

    # L'aire par tuile ne change que les hectares : IoU, Dice et erreur relative restent identiques
    r77 = evaluate_tile(pred, truth, pixel_area_ha=0.0077)
    assert math.isclose(r77["pred_ha"], 5 * 0.0077) and math.isclose(r77["true_ha"], 4 * 0.0077)
    assert math.isclose(r77["iou"], r["iou"]) and math.isclose(r77["err_rel_pct"], 25.0)

    # L'aire est obligatoire (pas de valeur par défaut) et doit être valide
    try:
        evaluate_tile(pred, truth)
        raise AssertionError("evaluate_tile aurait dû exiger pixel_area_ha")
    except TypeError:
        pass
    for mauvaise in (0.0, -0.01, float("nan")):
        try:
            evaluate_tile(pred, truth, pixel_area_ha=mauvaise)
            raise AssertionError(f"aire invalide acceptée : {mauvaise}")
        except ValueError:
            pass

    # Tuile sans eau, bien prédite : IoU indéfini (NaN), surface = 0
    vide = np.zeros((4, 4), dtype=int)
    r0 = evaluate_tile(vide, vide, pixel_area_ha=0.01)
    assert math.isnan(r0["iou"]) and math.isnan(r0["err_rel_pct"])
    assert r0["bias_ha"] == 0

    # Tuile sans eau mais fausse alerte (16 px) : IoU = 0 (défini), erreur relative indéfinie
    r1 = evaluate_tile(np.ones((4, 4), dtype=int), vide, pixel_area_ha=0.01)
    assert r1["iou"] == 0 and math.isnan(r1["err_rel_pct"])
    assert math.isclose(r1["err_abs_ha"], 0.16)

    # Résumé de 2 tuiles : la tuile sans eau (IoU NaN) est ignorée dans la moyenne d'IoU
    s = summarize_tiles([r, r0])
    assert s["n_tuiles"] == 2 and s["n_tuiles_iou_defini"] == 1
    assert math.isclose(s["iou_moy"], 0.5)

    # Résumé de 3 tuiles (r, r0 sans alerte, r1 avec fausse alerte)
    s3 = summarize_tiles([r, r0, r1])
    assert s3["n_tuiles_iou_defini"] == 2 and math.isclose(s3["iou_mediane"], 0.25)
    assert s3["n_tuiles_sans_eau"] == 2 and s3["n_fausses_alertes_sans_eau"] == 1
    assert math.isclose(s3["err_surface_abs_ha_mediane"], 0.01)   # médiane de [0,01 ; 0 ; 0,16]
    assert math.isclose(s3["err_surface_rel_pct_mediane"], 25.0)  # seule tuile avec eau
    assert math.isclose(s3["biais_ha_mediane"], 0.01)


if __name__ == "__main__":
    run_self_test()
    print("metrics.py : auto-test OK")