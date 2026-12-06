"""Graphique performance contre temps de calcul : un point par version.

  python src/fig_perf_temps.py --split reglage --versions v0_commun v0_tuile v4
Axe x : temps médian par tuile (ms, échelle log) ; axe y : IoU médian (barres : écart interquartile).
Tuiles : communes à toutes les versions, avec IoU défini partout (comme figures.py).
Les temps ne se comparent que s'ils viennent de la même session sur la machine de référence.
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figures import ROOT, couleur, lire


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="reglage")
    ap.add_argument("--versions", nargs="+", required=True)
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8")) or {}
    paths = cfg.get("paths", {})
    pt = ROOT / paths.get("per_tile", "results/per_tile")
    out = Path(a.out) if a.out else ROOT / paths.get("figures", "results/figures")
    out.mkdir(parents=True, exist_ok=True)

    data = {v: lire(pt / f"{v}_{a.split}.csv") for v in a.versions}
    communes = set.intersection(*[set(d) for d in data.values()])
    valides = sorted(t for t in communes if all(not np.isnan(data[v][t]["iou"]) for v in a.versions))

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    n_trace = 0
    for i, v in enumerate(a.versions):
        temps = np.array([data[v][t].get("time_ms", np.nan) for t in valides])
        if np.all(np.isnan(temps)):
            print(f"ATTENTION : {v} sans colonne time_ms exploitable, ignorée.")
            continue
        iou = np.array([data[v][t]["iou"] for t in valides])
        m, q1, q3 = np.median(iou), *np.percentile(iou, [25, 75])
        ax.errorbar(np.nanmedian(temps), m, yerr=[[m - q1], [q3 - m]], fmt="o", ms=9, capsize=4,
                    color=couleur(v, cfg, i), label=f"{v} (IoU méd. {m:.3f})")
        n_trace += 1
    if not n_trace:
        print("Aucune version avec des temps : figure non écrite.")
        return 1
    ax.set_xscale("log")
    ax.set_xlabel("temps médian par tuile (ms, échelle log)")
    ax.set_ylabel("IoU médian par tuile")
    ax.set_title(f"Performance contre temps de calcul ({a.split}, {len(valides)} tuiles)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / f"fig6_performance_temps_{a.split}.png", dpi=200)
    plt.close(fig)
    print(f"Écrit : {out / f'fig6_performance_temps_{a.split}.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
