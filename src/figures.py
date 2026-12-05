"""Figures du projet G2 (à la place de B) : lit results/per_tile/<version>_<split>.csv.

Usage :
  python src/figures.py --split reglage --baseline v0_commun
  python src/figures.py --split test --baseline v0_commun --out report/figures_finales
Options : --versions a b c (sinon toutes les versions trouvées pour ce split), --config config.yaml, --out dossier.
Sorties (PNG, 200 dpi) : fig1_iou_boxplot, fig2_gain_pairé, fig3_surface, fig4_temps, fig5_courbe_seuil (si le fichier existe),
et pires_tuiles_<split>.csv (les 10 plus mauvaises tuiles par version, pour la typologie des échecs).
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
GRIS, SUITE = "#7f7f7f", ["#1f77b4", "#2ca02c", "#ff7f0e", "#d62728", "#9467bd", "#8c564b"]


def lire(path: Path) -> dict:
    """tile_id -> dict de colonnes (float ou nan)."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            d = {}
            for k, v in r.items():
                if k == "tile_id":
                    continue
                try:
                    d[k] = float(v)
                except (TypeError, ValueError):
                    d[k] = np.nan
            out[r["tile_id"]] = d
    return out


def couleur(version: str, cfg: dict, i: int) -> str:
    cv = cfg.get("versions", {}) or {}
    cle = version.split("_")[0]
    if version in cv:
        return cv[version]["color"]
    if version.startswith("v0"):
        return GRIS if "otsu" in version or "tuile" in version else "#17becf"
    if cle in cv:
        return cv[cle]["color"]
    return SUITE[i % len(SUITE)]


def col(data: dict, tuiles: list, nom: str) -> np.ndarray:
    return np.array([data[t][nom] for t in tuiles])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="reglage")
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--versions", nargs="*")
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8")) or {}
    paths = cfg.get("paths", {}) or {}
    pt = ROOT / paths.get("per_tile", "results/per_tile")
    out = Path(a.out) if a.out else ROOT / paths.get("figures", "results/figures")
    out.mkdir(parents=True, exist_ok=True)

    trouvees = sorted(p.name[: -len(f"_{a.split}.csv")] for p in pt.glob(f"*_{a.split}.csv"))
    versions = a.versions or trouvees
    versions = [v for v in versions if v in trouvees]
    if not versions:
        print(f"Aucun fichier *_{a.split}.csv dans {pt}")
        return 1
    base = a.baseline if a.baseline in versions else None
    if a.baseline and not base:
        print(f"Baseline {a.baseline} introuvable ; figure de gain ignorée.")
    data = {v: lire(pt / f"{v}_{a.split}.csv") for v in versions}
    cols = {v: couleur(v, cfg, i) for i, v in enumerate(versions)}
    # tuiles communes à toutes les versions, avec IoU défini (eau présente dans la vérité ou la prédiction)
    communes = sorted(set.intersection(*[set(d) for d in data.values()]))
    valides = [t for t in communes if all(not np.isnan(data[v][t]["iou"]) for v in versions)]
    n = len(valides)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # 1. Boîtes à moustaches de l'IoU par tuile
    fig, ax = plt.subplots(figsize=(1.6 * len(versions) + 3, 4.5))
    vals = [col(data[v], valides, "iou") for v in versions]
    bp = ax.boxplot(vals, patch_artist=True, widths=0.55, medianprops=dict(color="black"))
    for patch, v in zip(bp["boxes"], versions):
        patch.set_facecolor(cols[v]); patch.set_alpha(0.75)
    ax.scatter(range(1, len(versions) + 1), [x.mean() for x in vals], marker="D", color="white", edgecolor="black", zorder=3, label="moyenne")
    ax.set_xticks(range(1, len(versions) + 1)); ax.set_xticklabels(versions, rotation=20, ha="right")
    ax.set_ylabel("IoU par tuile"); ax.set_title(f"IoU par tuile — {a.split} ({n} tuiles)"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(out / f"fig1_iou_boxplot_{a.split}.png", dpi=200); plt.close(fig)

    # 2. Gain apparié par rapport à la baseline
    if base:
        autres = [v for v in versions if v != base]
        if autres:
            fig, axs = plt.subplots(1, len(autres), figsize=(4.2 * len(autres), 3.8), squeeze=False, sharey=True)
            b = col(data[base], valides, "iou")
            for ax, v in zip(axs[0], autres):
                g = col(data[v], valides, "iou") - b
                ax.hist(g, bins=30, color=cols[v], alpha=0.8)
                ax.axvline(0, color="black", lw=0.8)
                ax.axvline(np.median(g), color="red", ls="--", label=f"médiane {np.median(g):+.3f}")
                ax.axvline(0.02, color="green", ls=":", label="seuil 0,02")
                ax.set_title(f"{v} − {base}"); ax.set_xlabel("différence d'IoU par tuile"); ax.legend(frameon=False, fontsize=8)
            axs[0][0].set_ylabel("nombre de tuiles")
            fig.tight_layout(); fig.savefig(out / f"fig2_gain_paire_{a.split}.png", dpi=200); plt.close(fig)

    # 3. Surface d'eau : prédite vs réelle (log) + biais relatif
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.3))
    th = np.array([data[versions[0]][t]["true_ha"] for t in communes])
    m = max(th.max(), 1) * 1.1
    ax1.plot([0.1, m], [0.1, m], color="black", lw=0.8)
    for v in versions:
        x = col(data[v], communes, "true_ha"); y = col(data[v], communes, "pred_ha")
        ok = (x > 0) & (y > 0)
        ax1.scatter(x[ok], y[ok], s=10, alpha=0.6, color=cols[v], label=v)
    ax1.set_xscale("log"); ax1.set_yscale("log")
    ax1.set_xlabel("surface en eau réelle (ha)"); ax1.set_ylabel("surface prédite (ha)"); ax1.set_title("Surface par tuile"); ax1.legend(frameon=False, fontsize=8)
    ax2.boxplot([col(data[v], communes, "bias_ha") for v in versions], patch_artist=True,
                boxprops=dict(facecolor="#dddddd"), medianprops=dict(color="black"))
    ax2.axhline(0, color="black", lw=0.8)
    ax2.set_xticks(range(1, len(versions) + 1)); ax2.set_xticklabels(versions, rotation=20, ha="right")
    ax2.set_ylabel("biais (prédit − réel, ha)"); ax2.set_title("Biais de surface (>0 : surestime)")
    ax2.set_yscale("symlog", linthresh=10)
    fig.tight_layout(); fig.savefig(out / f"fig3_surface_{a.split}.png", dpi=200); plt.close(fig)

    # 4. Temps par tuile
    if all("time_ms" in next(iter(data[v].values())) for v in versions):
        fig, ax = plt.subplots(figsize=(1.4 * len(versions) + 3, 4))
        t = [col(data[v], communes, "time_ms") for v in versions]
        ax.bar(range(len(versions)), [np.nanmedian(x) for x in t], color=[cols[v] for v in versions])
        ax.set_xticks(range(len(versions))); ax.set_xticklabels(versions, rotation=20, ha="right")
        ax.set_yscale("log"); ax.set_ylabel("temps médian (ms/tuile, échelle log)"); ax.set_title("Temps de calcul (machine d'exécution)")
        fig.tight_layout(); fig.savefig(out / f"fig4_temps_{a.split}.png", dpi=200); plt.close(fig)

    # 5. Courbe IoU moyen vs seuil (réglage du seuil commun)
    courbe = ROOT / "results" / "seuil_commun_v0_courbe.csv"
    js = ROOT / "results" / "seuil_commun_v0.json"
    if courbe.exists():
        xs, ys = [], []
        with open(courbe, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                xs.append(float(r["seuil"])); ys.append(float(r["iou_moy"]))
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot(xs, ys, color=GRIS)
        if js.exists():
            d = json.loads(js.read_text(encoding="utf-8"))
            s = d.get("seuil") if isinstance(d, dict) else None
            if s is not None:
                ax.axvline(s, color="red", ls="--", label=f"seuil retenu {s:.3f}"); ax.legend(frameon=False)
        ax.set_xlabel("seuil NDWI"); ax.set_ylabel("IoU moyen (tuiles de réglage)"); ax.set_title("Réglage du seuil commun de V0")
        fig.tight_layout(); fig.savefig(out / "fig5_courbe_seuil.png", dpi=200); plt.close(fig)

    # 6. Pires tuiles (pour la typologie des échecs)
    with open(out / f"pires_tuiles_{a.split}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["version", "tile_id", "iou", "true_ha", "pred_ha", "bias_ha"])
        for v in versions:
            vs = sorted([t for t in communes if not np.isnan(data[v][t]["iou"])], key=lambda t: data[v][t]["iou"])[:10]
            for t in vs:
                d = data[v][t]
                w.writerow([v, t, round(d["iou"], 4), round(d["true_ha"], 2), round(d["pred_ha"], 2), round(d["bias_ha"], 2)])
    print(f"Figures écrites dans {out} ({len(versions)} versions, {n} tuiles avec IoU défini)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
