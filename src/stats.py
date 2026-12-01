"""
Statistiques pour décider si une méthode est vraiment meilleure.

TROIS OUTILS
------------
1. bootstrap_ci   : intervalle de confiance d'un score (ex. IoU médian), obtenu en
                    rééchantillonnant les TUILES (jamais les pixels : les pixels
                    d'une même tuile se ressemblent, la tuile est l'unité indépendante).
2. wilcoxon_paired: test apparié "nouvelle méthode vs baseline" sur les MÊMES tuiles.
                    Répond à : "ce gain est-il dû au hasard ?" (p-valeur).
3. holm_correction: quand on fait plusieurs comparaisons, corrige les p-valeurs
                    pour limiter les faux positifs.

ET UNE FONCTION QUI LES ASSEMBLE
--------------------------------
compare_versions applique le critère de conservation (à figer dans PROTOCOLE.md) :
    garder une modification si  gain d'IoU médian >= MIN_GAIN
                          ET    p-valeur de Wilcoxon corrigée (Holm) < ALPHA.

ENTRÉES
-------
Les scores par tuile sont donnés sous forme de dictionnaires {tile_id: score}.
Cela évite l'erreur classique : comparer deux listes dans un ordre différent.
Les scores NaN (IoU indéfini, tuile sans eau) sont écartés de la comparaison.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats as sps

MIN_GAIN = 0.02   #  à confirmer par le groupe
ALPHA = 0.05      # seuil de signification
SEED = 42         # en pratique : lire la graine dans config.yaml


# ---------------------------------------------------------------------------
# Alignement des tuiles
# ---------------------------------------------------------------------------
def align_by_tile(scores_a: dict, scores_b: dict):
    """Garde les tuiles présentes dans A et B avec un score défini (non NaN) des
    deux côtés. Renvoie (ids, tableau_a, tableau_b) dans le même ordre."""
    common = sorted(set(scores_a) & set(scores_b))
    ids, a, b = [], [], []
    for tid in common:
        if not (math.isnan(scores_a[tid]) or math.isnan(scores_b[tid])):
            ids.append(tid)
            a.append(scores_a[tid])
            b.append(scores_b[tid])
    if not ids:
        raise ValueError("Aucune tuile commune avec des scores définis")
    return ids, np.array(a, dtype=float), np.array(b, dtype=float)


# ---------------------------------------------------------------------------
# 1. Bootstrap sur les tuiles
# ---------------------------------------------------------------------------
def bootstrap_ci(values, stat=np.median, n_boot: int = 10000,
                 alpha: float = ALPHA, seed: int = SEED) -> dict:
    """Intervalle de confiance (1 - alpha) de `stat` par bootstrap.

    Principe : tirer N tuiles AVEC remise parmi les N tuiles, calculer la
    statistique, répéter n_boot fois, puis prendre les percentiles alpha/2 et
    1 - alpha/2 des résultats. `stat` doit accepter l'argument axis (np.median,
    np.mean...). Avec la même graine, le résultat est identique à chaque exécution.
    """
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        raise ValueError("Aucune valeur exploitable")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_boot, arr.size))   # n_boot tirages de N tuiles
    boots = stat(arr[idx], axis=1)                              # une statistique par tirage
    lo, hi = np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"estimate": float(stat(arr)), "ci_low": float(lo), "ci_high": float(hi),
            "n_tiles": int(arr.size), "n_boot": n_boot}


# ---------------------------------------------------------------------------
# 2. Wilcoxon apparié
# ---------------------------------------------------------------------------
def wilcoxon_paired(new, baseline, alternative: str = "two-sided") -> dict:
    """Test de Wilcoxon des rangs signés sur les différences (new - baseline), tuile par tuile.

    `new` et `baseline` : tableaux alignés (mêmes tuiles, même ordre).
    Si toutes les différences sont nulles, p = 1 (aucune différence détectable).
    Avec très peu de tuiles, le test ne peut pas conclure (5 tuiles : p >= 0,0625 en bilatéral).
    """
    new = np.asarray(new, dtype=float)
    baseline = np.asarray(baseline, dtype=float)
    if new.shape != baseline.shape:
        raise ValueError("Les deux séries doivent avoir la même longueur (mêmes tuiles)")
    diff = new - baseline
    n_nonzero = int(np.sum(diff != 0))
    out = {"n_tiles": int(diff.size), "n_diff_non_nulles": n_nonzero,
           "diff_mediane": float(np.median(diff)), "diff_moyenne": float(np.mean(diff))}
    if n_nonzero == 0:
        out.update({"statistic": 0.0, "p_value": 1.0})
    else:
        res = sps.wilcoxon(diff, alternative=alternative)
        out.update({"statistic": float(res.statistic), "p_value": float(res.pvalue)})
    return out


# ---------------------------------------------------------------------------
# 3. Correction de Holm
# ---------------------------------------------------------------------------
def holm_correction(pvalues) -> np.ndarray:
    """p-valeurs ajustées (Holm), renvoyées dans l'ordre d'origine.

    On trie les p-valeurs, on multiplie la plus petite par m, la suivante par
    m-1, etc. (jusqu'à 1), on plafonne à 1, et on impose que les valeurs ne
    baissent jamais en montant dans le tri.
    Exemple : [0,01 ; 0,04 ; 0,03] -> [0,03 ; 0,06 ; 0,06].
    """
    p = np.asarray(pvalues, dtype=float)
    if np.any(np.isnan(p)):
        raise ValueError("p-valeur NaN : impossible d'appliquer Holm")
    m = p.size
    adjusted = np.empty(m)
    running_max = 0.0
    for rank, i in enumerate(np.argsort(p)):
        running_max = max(running_max, min(1.0, (m - rank) * p[i]))
        adjusted[i] = running_max
    return adjusted


# ---------------------------------------------------------------------------
# Assemblage : critère de conservation
# ---------------------------------------------------------------------------
def compare_versions(baseline: dict, candidates: dict, min_gain: float = MIN_GAIN,
                     alpha: float = ALPHA, n_boot: int = 10000, seed: int = SEED) -> list[dict]:
    """Compare chaque version candidate à la baseline sur l'IoU par tuile.

    baseline   : {tile_id: iou}
    candidates : {nom_version: {tile_id: iou}}
    Renvoie une ligne par candidate : gain médian + intervalle bootstrap, p-valeur
    brute et corrigée (Holm sur l'ensemble des candidates), et la décision `keep`.
    """
    rows = []
    for name, scores in candidates.items():
        _, base_arr, cand_arr = align_by_tile(baseline, scores)
        diff = cand_arr - base_arr
        ci = bootstrap_ci(diff, np.median, n_boot=n_boot, seed=seed)
        w = wilcoxon_paired(cand_arr, base_arr)
        rows.append({"version": name, "n_tiles": w["n_tiles"],
                     "gain_median": ci["estimate"], "gain_ci_low": ci["ci_low"],
                     "gain_ci_high": ci["ci_high"], "p_value": w["p_value"]})
    p_holm = holm_correction([r["p_value"] for r in rows])
    for r, ph in zip(rows, p_holm):
        r["p_holm"] = float(ph)
        r["keep"] = bool(r["gain_median"] >= min_gain and ph < alpha)
    return rows


# ---------------------------------------------------------------------------
# Auto-test (cas dont on connaît la réponse)
# ---------------------------------------------------------------------------
def run_self_test() -> None:
    """Lève une AssertionError si un outil statistique est faux."""
    # Bootstrap : valeurs toutes identiques -> intervalle réduit à un point
    r = bootstrap_ci([0.6] * 20, n_boot=500)
    assert r["ci_low"] == r["ci_high"] == r["estimate"] == 0.6

    # Bootstrap : l'intervalle encadre l'estimation, et la graine rend le calcul reproductible
    vals = np.linspace(0.3, 0.9, 40)
    r1 = bootstrap_ci(vals, n_boot=1000, seed=1)
    r2 = bootstrap_ci(vals, n_boot=1000, seed=1)
    assert r1 == r2
    assert r1["ci_low"] <= r1["estimate"] <= r1["ci_high"]

    # Bootstrap : les NaN sont écartés
    assert bootstrap_ci([0.5, float("nan"), 0.5], n_boot=100)["n_tiles"] == 2

    # Wilcoxon : séries identiques -> p = 1
    same = [0.5, 0.6, 0.7, 0.4]
    assert wilcoxon_paired(same, same)["p_value"] == 1.0

    # Wilcoxon : exemple à 5 tuiles (différences +0,05 +0,02 +0,10 -0,01 +0,03).
    # Somme des rangs des pertes = 1 -> p bilatérale exacte = 2*2/32 = 0,125 (non significatif)
    base5 = np.array([0.50, 0.50, 0.50, 0.50, 0.50])
    new5 = base5 + np.array([0.05, 0.02, 0.10, -0.01, 0.03])
    w5 = wilcoxon_paired(new5, base5)
    assert math.isclose(w5["p_value"], 0.125) and w5["statistic"] == 1.0

    # Wilcoxon : 20 tuiles toutes en gain -> très significatif (p exact = 2/2^20)
    base20 = np.full(20, 0.5)
    w20 = wilcoxon_paired(base20 + np.linspace(0.01, 0.1, 20), base20)
    assert w20["p_value"] < 1e-4

    # Holm : exemple calculé à la main
    adj = holm_correction([0.01, 0.04, 0.03])
    assert np.allclose(adj, [0.03, 0.06, 0.06])
    assert np.allclose(holm_correction([0.5]), [0.5])        # une seule comparaison : inchangée
    assert holm_correction([0.6, 0.7]).max() <= 1.0          # plafonné à 1

    # Alignement : l'ordre des dictionnaires ne compte pas, les NaN sont retirés
    ids, a, b = align_by_tile({"t2": 0.4, "t1": 0.5, "t3": float("nan")},
                              {"t1": 0.6, "t3": 0.9, "t2": 0.5})
    assert ids == ["t1", "t2"] and np.allclose(a, [0.5, 0.4]) and np.allclose(b, [0.6, 0.5])

    # compare_versions : gain net et régulier -> gardée ; gain minuscule -> rejetée
    tiles = [f"t{i:02d}" for i in range(30)]
    rng = np.random.default_rng(0)
    base = {t: float(0.5 + 0.1 * rng.random()) for t in tiles}
    noise = rng.normal(0, 0.005, size=30)
    good = {t: base[t] + 0.05 + noise[i] for i, t in enumerate(tiles)}
    tiny = {t: base[t] + 0.004 + noise[i] for i, t in enumerate(tiles)}
    rows = {r["version"]: r for r in compare_versions(base, {"bonne": good, "minime": tiny}, n_boot=500)}
    assert rows["bonne"]["keep"] is True
    assert rows["minime"]["keep"] is False
    assert rows["bonne"]["gain_ci_low"] <= rows["bonne"]["gain_median"] <= rows["bonne"]["gain_ci_high"]


if __name__ == "__main__":
    run_self_test()
    print("stats.py : auto-test OK")
