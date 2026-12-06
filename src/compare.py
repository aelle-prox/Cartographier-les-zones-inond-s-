"""
compare.py — Compare des versions candidates à la baseline, EN UN SEUL APPEL.

    python src/compare.py --split reglage --baseline v0_commun --candidates v1 v2 v3 v4
    python src/compare.py --split test --baseline v0_commun --candidates v1 v2 --min-gain 0.02

Lit results/per_tile/<version>_<split>.csv (écrits par evaluate.py), puis applique :
  1. le critère de conservation sur l'IoU (src/stats.compare_versions) ;
  2. le garde-fou sur l'erreur de surface absolue, toutes tuiles (compare_surface_errors).

POURQUOI UN SEUL APPEL
La correction de Holm ne protège que les comparaisons faites ensemble. Pour une décision
officielle (fin du jour 4, puis évaluation du jour 5), TOUTES les candidates de la phase
doivent figurer dans cette même commande. Les lancements partiels (jour 3, chacun de son
côté) sont exploratoires : le script rappelle la liste de la famille de Holm.

Réglages lus dans config.yaml : seed, evaluation.{bootstrap_n, alpha, gain_iou_min} et
paths.per_tile ; les options --n-boot, --alpha et --min-gain les remplacent ponctuellement.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import evaluate, stats  # noqa: E402


def read_per_tile(path: Path, column: str) -> dict:
    """{tile_id: valeur} pour une colonne d'un CSV par tuile ; cellule vide = NaN."""
    if not path.exists():
        raise evaluate.EvaluationError(f"fichier introuvable : {path} (lancer evaluate.py d'abord)")
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if column not in (reader.fieldnames or []) or "tile_id" not in reader.fieldnames:
            raise evaluate.EvaluationError(f"{path.name} : colonnes 'tile_id' et '{column}' attendues")
        return {r["tile_id"]: (float(r[column]) if r[column] != "" else float("nan")) for r in reader}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Compare des versions à la baseline (un seul appel = une famille de Holm).")
    p.add_argument("--split", required=True)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidates", nargs="+", required=True)
    p.add_argument("--min-gain", type=float, help="remplace evaluation.gain_iou_min")
    p.add_argument("--n-boot", type=int, help="remplace evaluation.bootstrap_n")
    p.add_argument("--alpha", type=float, help="remplace evaluation.alpha")
    p.add_argument("--out", help="écrit aussi le tableau dans ce fichier, en UTF-8 (évite les accents corrompus de `>` sous Windows)")
    p.add_argument("--config")
    a = p.parse_args(argv)
    if a.out:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = _compare(a)
        texte = buf.getvalue()
        print(texte, end="")
        if code == 0:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(texte, encoding="utf-8")
        return code
    return _compare(a)


def _compare(a) -> int:
    try:
        cfg_file = Path(a.config) if a.config else ROOT / "config.yaml"
        cfg = evaluate.load_config(cfg_file)
        seed = stats.read_seed(cfg_file)
        per_tile_dir = evaluate.cfg_path(cfg, "per_tile", "results/per_tile")
        min_gain = a.min_gain if a.min_gain is not None else float(evaluate.eval_cfg(cfg, "gain_iou_min", stats.MIN_GAIN))
        alpha = a.alpha if a.alpha is not None else float(evaluate.eval_cfg(cfg, "alpha", stats.ALPHA))
        n_boot = a.n_boot if a.n_boot is not None else int(evaluate.eval_cfg(cfg, "bootstrap_n", 10000))

        def scores(version, column):
            return read_per_tile(per_tile_dir / f"{version}_{a.split}.csv", column)

        iou_rows = stats.compare_versions(
            scores(a.baseline, "iou"), {v: scores(v, "iou") for v in a.candidates},
            min_gain=min_gain, alpha=alpha, n_boot=n_boot, seed=seed)
        surf_rows = stats.compare_surface_errors(
            scores(a.baseline, "err_abs_ha"), {v: scores(v, "err_abs_ha") for v in a.candidates},
            alpha=alpha, n_boot=n_boot, seed=seed)
    except (evaluate.EvaluationError, ValueError, KeyError, FileNotFoundError) as exc:
        print(f"ERREUR : {exc}")
        return 2

    n_tiles, n_ec = iou_rows[0]["n_tiles"], iou_rows[0]["n_ecartees"]
    print(f"Split '{a.split}' — baseline {a.baseline} — seuil de gain {min_gain} — alpha {alpha} — {n_boot} tirages")
    print(f"Famille de Holm : {', '.join(a.candidates)} ({len(a.candidates)} comparaisons)")
    print(f"Tuiles comparées : {n_tiles} ; écartées (IoU indéfini dans au moins une série) : {n_ec}\n")
    print("1) CRITÈRE DE CONSERVATION (IoU, gain = médiane des différences par tuile)")
    print(f"{'version':<16}{'gain médian':>12}{'IC 95 %':>20}{'p':>10}{'p Holm':>10}  décision")
    for r in iou_rows:
        ic = f"[{r['gain_ci_low']:+.4f} ; {r['gain_ci_high']:+.4f}]"
        print(f"{r['version']:<16}{r['gain_median']:>+12.4f}{ic:>20}{r['p_value']:>10.4f}"
              f"{r['p_holm']:>10.4f}  {'GARDER' if r['keep'] else 'rejeter'}")
    print("\n2) GARDE-FOU : erreur de surface absolue (ha), TOUTES les tuiles (réduction > 0 = mieux)")
    print(f"{'version':<16}{'réd. médiane':>13}{'réd. moyenne':>14}{'p Holm':>10}  verdict")
    for r in surf_rows:
        print(f"{r['version']:<16}{r['reduction_mediane_ha']:>+13.4f}{r['reduction_moyenne_ha']:>+14.4f}"
              f"{r['p_holm']:>10.4f}  {r['verdict']}")
    if n_ec:
        print(f"\n⚠ {n_ec} tuile(s) écartée(s) de la comparaison d'IoU : regarder le garde-fou ci-dessus.")
    print("\nRappel : une décision officielle exige TOUTES les candidates de la phase dans cet appel.")
    return 0


def run_self_test() -> None:
    """Fabrique des CSV par tuile fictifs et vérifie les décisions affichées."""
    import numpy as np

    rng = np.random.default_rng(3)
    tiles = [f"t{i:02d}" for i in range(30)]
    base = 0.5 + 0.1 * rng.random(30)
    noise = rng.normal(0, 0.005, 30)
    versions = {"v0": base, "v1": base + 0.05 + noise, "v2": base + 0.004 + noise}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "config.yaml").write_text(
            f"seed: 5\npaths:\n  per_tile: '{tmp / 'res' / 'per_tile'}'\n"
            "evaluation:\n  bootstrap_n: 300\n  alpha: 0.05\n  gain_iou_min: 0.02\n", encoding="utf-8")
        d = tmp / "res" / "per_tile"
        d.mkdir(parents=True)
        for name, iou in versions.items():
            with open(d / f"{name}_reglage.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["tile_id", "iou", "err_abs_ha"])
                for t, v in zip(tiles, iou):
                    w.writerow([t, f"{v:.8f}", f"{(1 - v) * 0.1:.8f}"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["--config", str(tmp / "config.yaml"), "--split", "reglage",
                         "--baseline", "v0", "--candidates", "v1", "v2"])
        out = buf.getvalue()
        assert code == 0 and "Famille de Holm : v1, v2 (2 comparaisons)" in out
        assert "300 tirages" in out and "seuil de gain 0.02" in out       # réglages lus dans config.yaml
        line = {}
        for ln in out.splitlines():                       # 1re occurrence = tableau de conservation
            if ln.startswith(("v1", "v2")):
                line.setdefault(ln.split()[0], ln)
        assert "GARDER" in line["v1"] and "rejeter" in line["v2"]
        assert "améliorée" in out                                    # v1 réduit l'erreur de surface
        # --out : fichier UTF-8 lisible (accents intacts) ; rien d'écrit si la comparaison échoue
        sortie = tmp / "sortie" / "comparaison.txt"
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["--config", str(tmp / "config.yaml"), "--split", "reglage",
                         "--baseline", "v0", "--candidates", "v1", "v2", "--out", str(sortie)])
        ecrit = sortie.read_text(encoding="utf-8")
        assert code == 0 and "CRITÈRE DE CONSERVATION" in ecrit and "Famille de Holm" in ecrit
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["--config", str(tmp / "config.yaml"), "--split", "reglage", "--baseline", "v0",
                         "--candidates", "v9", "--out", str(tmp / "ne_doit_pas_exister.txt")])
        assert code == 2 and not (tmp / "ne_doit_pas_exister.txt").exists()
        # fichier manquant -> erreur claire, pas de trace
        with contextlib.redirect_stdout(io.StringIO()) as err:
            code = main(["--config", str(tmp / "config.yaml"), "--split", "reglage",
                         "--baseline", "v0", "--candidates", "v9"])
        assert code == 2 and "introuvable" in err.getvalue()
        # tuiles différentes (exécution partielle) -> erreur claire
        short = (d / "v1_reglage.csv").read_text(encoding="utf-8").splitlines()[:-3]
        (d / "v1_reglage.csv").write_text("\n".join(short) + "\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as err:
            code = main(["--config", str(tmp / "config.yaml"), "--split", "reglage",
                         "--baseline", "v0", "--candidates", "v1"])
        assert code == 2 and "mêmes tuiles" in err.getvalue()
    assert not math.isnan(stats.MIN_GAIN)


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
        print("compare.py : auto-test OK")
        sys.exit(0)
    sys.exit(main())