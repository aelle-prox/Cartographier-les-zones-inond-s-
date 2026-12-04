"""
stats.py — Statistiques pour décider si une méthode est vraiment meilleure.

TROIS OUTILS
------------
1. bootstrap_ci   : intervalle de confiance d'un score (ex. IoU médian), obtenu en
                    rééchantillonnant les TUILES (jamais les pixels : les pixels
                    d'une même tuile se ressemblent, la tuile est l'unité indépendante).
2. wilcoxon_paired: test apparié "nouvelle méthode vs baseline" sur les MÊMES tuiles.
                    Répond à : "ce gain est-il dû au hasard ?" (p-valeur).
3. holm_correction: quand on fait plusieurs comparaisons, corrige les p-valeurs
                    pour limiter les faux positifs.

ET DEUX FONCTIONS QUI LES ASSEMBLENT
------------------------------------
compare_versions       : critère de conservation (à figer dans PROTOCOLE.md) :
                         garder si gain d'IoU médian >= MIN_GAIN ET p corrigée (Holm) < ALPHA.
compare_surface_errors : garde-fou sur l'erreur de surface, sur TOUTES les tuiles.
⚠️ MIN_GAIN = 0,02 est une PROPOSITION du document, pas une valeur normative.

RÈGLES IMPORTANTES
------------------
- Entrées : dictionnaires {tile_id: score}. L'appariement se fait par identifiant de tuile.
- La baseline et TOUTES les candidates doivent contenir exactement les mêmes tuiles
  (sinon erreur : c'est le signe d'une exécution partielle). Les comparaisons se font
  ensuite sur l'ensemble COMMUN de tuiles : une tuile est écartée si son score est NaN
  dans au moins une série, donc toutes les candidates sont jugées sur les mêmes tuiles.
- Holm ne corrige que les comparaisons passées DANS LE MÊME APPEL. Pour une décision
  officielle, toutes les candidates de la phase doivent donc figurer dans un seul appel
  (c'est ce que fait src/compare.py).
- La graine aléatoire est lue dans config.yaml (clé `seed`), jamais écrite en dur.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np
from scipy import stats as sps

MIN_GAIN = 0.02   # proposition du document, à confirmer par le groupe
ALPHA = 0.05      # seuil de signification
DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config.yaml"


# ---------------------------------------------------------------------------
# Graine (lue dans config.yaml)
# ---------------------------------------------------------------------------
def read_seed(config_path=None) -> int:
    """Lit la clé `seed` de config.yaml. Erreur claire si le fichier ou la clé manque."""
    import yaml

    path = Path(config_path) if config_path else DEFAULT_CONFIG
    if not path.exists():
        raise FileNotFoundError(f"config.yaml introuvable : {path}")
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if "seed" not in cfg:
        raise KeyError(f"clé 'seed' absente de {path}")
    return int(cfg["seed"])


def _seed(seed) -> int:
    return read_seed() if seed is None else int(seed)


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


def align_all(baseline: dict, candidates: dict):
    """Même ensemble de tuiles pour la baseline ET toutes les candidates.

    - Les identifiants doivent être identiques partout, sinon ValueError.
    - Une tuile est écartée si son score est NaN dans AU MOINS une série.
    Renvoie (ids, tableau_baseline, {nom: tableau}, n_ecartees).
    """
    ref = set(baseline)
    for name, scores in candidates.items():
        if set(scores) != ref:
            manquantes = sorted(ref - set(scores))[:5]
            en_trop = sorted(set(scores) - ref)[:5]
            raise ValueError(
                f"'{name}' n'a pas les mêmes tuiles que la baseline "
                f"(manquantes : {manquantes}, en trop : {en_trop}) : exécution partielle ?")
    series = [baseline, *candidates.values()]
    ids = [t for t in sorted(ref) if not any(math.isnan(s[t]) for s in series)]
    if not ids:
        raise ValueError("Aucune tuile avec des scores définis dans toutes les séries")
    base_arr = np.array([baseline[t] for t in ids], dtype=float)
    cand_arr = {n: np.array([s[t] for t in ids], dtype=float) for n, s in candidates.items()}
    return ids, base_arr, cand_arr, len(ref) - len(ids)


# ---------------------------------------------------------------------------
# 1. Bootstrap sur les tuiles
# ---------------------------------------------------------------------------
def bootstrap_ci(values, stat=np.median, n_boot: int = 10000,
                 alpha: float = ALPHA, seed=None) -> dict:
    """Intervalle de confiance (1 - alpha) de `stat` par bootstrap.

    Principe : tirer N tuiles AVEC remise parmi les N tuiles, calculer la
    statistique, répéter n_boot fois, puis prendre les percentiles alpha/2 et
    1 - alpha/2 des résultats. `stat` doit accepter l'argument axis (np.median,
    np.mean...). Graine : `seed`, ou à défaut la clé `seed` de config.yaml.
    """
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        raise ValueError("Aucune valeur exploitable")
    rng = np.random.default_rng(_seed(seed))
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
                     alpha: float = ALPHA, n_boot: int = 10000, seed=None) -> list[dict]:
    """Compare chaque version candidate à la baseline sur l'IoU par tuile.

    baseline   : {tile_id: iou}
    candidates : {nom_version: {tile_id: iou}}
    Toutes les candidates sont jugées sur LES MÊMES tuiles (ensemble commun, IoU défini
    partout). `n_ecartees` donne le nombre de tuiles écartées : si > 0, regarder aussi
    compare_surface_errors (une fausse alerte sur une tuile sans eau s'y cache peut-être).
    Holm s'applique à l'ensemble des candidates de CET appel.
    """
    seed = _seed(seed)
    _, base_arr, cand_arrs, n_ecartees = align_all(baseline, candidates)
    rows = []
    for name, cand_arr in cand_arrs.items():
        ci = bootstrap_ci(cand_arr - base_arr, np.median, n_boot=n_boot, seed=seed)
        w = wilcoxon_paired(cand_arr, base_arr)
        rows.append({"version": name, "n_tiles": w["n_tiles"], "n_ecartees": n_ecartees,
                     "gain_median": ci["estimate"], "gain_ci_low": ci["ci_low"],
                     "gain_ci_high": ci["ci_high"], "p_value": w["p_value"]})
    p_holm = holm_correction([r["p_value"] for r in rows])
    for r, ph in zip(rows, p_holm):
        r["p_holm"] = float(ph)
        r["n_comparaisons_holm"] = len(rows)
        r["keep"] = bool(r["gain_median"] >= min_gain and ph < alpha)
    return rows


def compare_surface_errors(baseline: dict, candidates: dict, alpha: float = ALPHA,
                           n_boot: int = 10000, seed=None) -> list[dict]:
    """GARDE-FOU : compare l'erreur de surface ABSOLUE (ha) sur TOUTES les tuiles.

    Pourquoi : l'IoU est indéfini (NaN) sur une tuile sans eau quand la méthode ne
    prédit rien ; la comparaison d'IoU écarte alors la tuile, et une fausse alerte de
    l'autre méthode devient invisible. L'erreur absolue en ha est définie partout.

    baseline / candidates : {tile_id: err_abs_ha}  (colonne err_abs_ha de evaluate_tile).
    reduction = erreur_baseline - erreur_candidate (positif = la candidate se trompe moins).
    Verdict : "améliorée" ou "dégradée" si la p-valeur corrigée (Holm, famille propre à
    cette métrique) est < alpha, sinon "sans différence nette". Ce n'est PAS le critère de
    conservation (qui repose sur l'IoU) : c'est un contrôle affiché à côté.
    """
    seed = _seed(seed)
    _, base_arr, cand_arrs, _ = align_all(baseline, candidates)
    rows = []
    for name, cand_arr in cand_arrs.items():
        reduction = base_arr - cand_arr
        ci = bootstrap_ci(reduction, np.median, n_boot=n_boot, seed=seed)
        w = wilcoxon_paired(cand_arr, base_arr)
        rows.append({"version": name, "n_tiles": w["n_tiles"],
                     "reduction_mediane_ha": ci["estimate"],
                     "reduction_moyenne_ha": float(np.mean(reduction)),
                     "reduction_ci_low": ci["ci_low"], "reduction_ci_high": ci["ci_high"],
                     "p_value": w["p_value"]})
    p_holm = holm_correction([r["p_value"] for r in rows])
    for r, ph in zip(rows, p_holm):
        r["p_holm"] = float(ph)
        if ph < alpha:
            # Le sens est donné par la moyenne : la médiane peut valoir 0 quand beaucoup
            # de tuiles ont une erreur nulle des deux côtés.
            r["verdict"] = "améliorée" if r["reduction_moyenne_ha"] > 0 else "dégradée"
        else:
            r["verdict"] = "sans différence nette"
    return rows


# ---------------------------------------------------------------------------
# Auto-test (cas dont on connaît la réponse)
# ---------------------------------------------------------------------------
def run_self_test() -> None:
    """Lève une AssertionError si un outil statistique est faux."""
    # Graine lue dans un config.yaml temporaire ; erreurs claires si absente
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "config.yaml"
        cfg.write_text("seed: 123\n", encoding="utf-8")
        assert read_seed(cfg) == 123
        cfg.write_text("autre: 1\n", encoding="utf-8")
        try:
            read_seed(cfg)
            raise AssertionError("une graine absente aurait dû provoquer une erreur")
        except KeyError:
            pass
        try:
            read_seed(Path(tmp) / "nexiste_pas.yaml")
            raise AssertionError("un config.yaml absent aurait dû provoquer une erreur")
        except FileNotFoundError:
            pass

    # Bootstrap : valeurs toutes identiques -> intervalle réduit à un point
    r = bootstrap_ci([0.6] * 20, n_boot=500, seed=1)
    assert r["ci_low"] == r["ci_high"] == r["estimate"] == 0.6

    # Bootstrap : l'intervalle encadre l'estimation, et la graine rend le calcul reproductible
    vals = np.linspace(0.3, 0.9, 40)
    r1 = bootstrap_ci(vals, n_boot=1000, seed=1)
    r2 = bootstrap_ci(vals, n_boot=1000, seed=1)
    assert r1 == r2
    assert r1["ci_low"] <= r1["estimate"] <= r1["ci_high"]

    # Bootstrap : les NaN sont écartés
    assert bootstrap_ci([0.5, float("nan"), 0.5], n_boot=100, seed=1)["n_tiles"] == 2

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

    # Alignement par paires : l'ordre des dictionnaires ne compte pas, les NaN sont retirés
    ids, a, b = align_by_tile({"t2": 0.4, "t1": 0.5, "t3": float("nan")},
                              {"t1": 0.6, "t3": 0.9, "t2": 0.5})
    assert ids == ["t1", "t2"] and np.allclose(a, [0.5, 0.4]) and np.allclose(b, [0.6, 0.5])

    # Alignement commun : toutes les séries sur les mêmes tuiles, NaN d'une seule série suffit à écarter
    nan = float("nan")
    ids, b0, cs, n_ec = align_all({"t1": 0.5, "t2": 0.5, "t3": 0.5},
                                  {"A": {"t1": 0.6, "t2": nan, "t3": 0.7},
                                   "B": {"t1": 0.4, "t2": 0.9, "t3": 0.5}})
    assert ids == ["t1", "t3"] and n_ec == 1
    assert len(cs["A"]) == len(cs["B"]) == len(b0) == 2

    # Alignement commun : tuiles différentes (exécution partielle) -> erreur explicite
    try:
        align_all({"t1": 0.5, "t2": 0.5}, {"A": {"t1": 0.6}})
        raise AssertionError("des tuiles manquantes auraient dû provoquer une erreur")
    except ValueError as exc:
        assert "t2" in str(exc)

    # compare_versions : gain net et régulier -> gardée ; gain minuscule -> rejetée
    tiles = [f"t{i:02d}" for i in range(30)]
    rng = np.random.default_rng(0)
    base = {t: float(0.5 + 0.1 * rng.random()) for t in tiles}
    noise = rng.normal(0, 0.005, size=30)
    good = {t: base[t] + 0.05 + noise[i] for i, t in enumerate(tiles)}
    tiny = {t: base[t] + 0.004 + noise[i] for i, t in enumerate(tiles)}
    rows = {r["version"]: r for r in compare_versions(base, {"bonne": good, "minime": tiny},
                                                      n_boot=500, seed=1)}
    assert rows["bonne"]["keep"] is True
    assert rows["minime"]["keep"] is False
    assert rows["bonne"]["gain_ci_low"] <= rows["bonne"]["gain_median"] <= rows["bonne"]["gain_ci_high"]
    assert rows["bonne"]["n_ecartees"] == 0 and rows["bonne"]["n_comparaisons_holm"] == 2

    # Tuile sans eau où la baseline ne prédit rien (IoU NaN) et la candidate fait une
    # fausse alerte (IoU 0) : la tuile est écartée de l'IoU, et le compte le montre.
    base_v = {**base, "vide": nan}
    cand_v = {**good, "vide": 0.0}
    r_v = compare_versions(base_v, {"bonne": cand_v}, n_boot=200, seed=1)[0]
    assert r_v["n_ecartees"] == 1 and r_v["n_tiles"] == 30

    # Toutes les candidates sont jugées sur les mêmes tuiles, même si une seule a un NaN
    r_a = {r["version"]: r for r in compare_versions(
        base_v, {"bonne": cand_v, "minime": {**tiny, "vide": nan}}, n_boot=200, seed=1)}
    assert r_a["bonne"]["n_tiles"] == r_a["minime"]["n_tiles"] == 30

    # Garde-fou sur l'erreur de surface (définie sur TOUTES les tuiles, y compris la vide)
    err_base = {t: float(0.05 + 0.15 * rng.random()) for t in tiles}
    err_base["vide"] = 0.0                                    # baseline : aucune fausse alerte
    err_mieux = {t: v * 0.5 for t, v in err_base.items()}     # moitié moins d'erreur
    err_pire = {t: v * 2 for t, v in err_base.items()}        # deux fois plus d'erreur
    err_pire["vide"] = 0.16                                   # + une fausse alerte sur la tuile vide
    err_pareil = dict(err_base)
    verdicts = {r["version"]: r["verdict"] for r in compare_surface_errors(
        err_base, {"mieux": err_mieux, "pire": err_pire, "pareil": err_pareil}, n_boot=200, seed=1)}
    assert verdicts == {"mieux": "améliorée", "pire": "dégradée", "pareil": "sans différence nette"}


if __name__ == "__main__":
    run_self_test()
    print("stats.py : auto-test OK")