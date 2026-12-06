"""
analyse_visuelle.py - Typologie chiffrée des erreurs et figures des pires tuiles d'une version.

Lit results/per_tile/<version>_<split>.csv (produit par evaluate.py) et les masques
results/masks/<version>_<split>/<tuile>.npz (clé 'mask'). Ne calcule AUCUNE métrique officielle :
tout vient du fichier par tuile. Les images viennent de data/raw (S2Hand, LabelHand).

Catégories (règles chiffrées, sans interprétation) :
  fausse_alerte_sans_eau : référence sans eau (tp+fn = 0) et prédiction non vide (fp > 0)
  eau_manquee            : référence avec eau, fn > tp  (la méthode rate plus d'eau qu'elle n'en trouve)
  sur_detection          : référence avec eau, fp > tp  (beaucoup d'eau en trop)
  correcte               : le reste (IoU défini, ni manque ni excès dominant)
Une tuile peut cumuler eau_manquee et sur_detection. La CAUSE (nuage, ombre, sol humide...) n'est
PAS déduite : elle se juge en regardant les figures, et se note à la main.

Usage :
  python scripts/analyse_visuelle.py --version v4 --split test --n 4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RGB = (3, 2, 1)  # B4, B3, B2 (indice = position dans le fichier)


def categoriser(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    ref_eau = (df["tp"] + df["fn"]) > 0
    df["cat_fausse_alerte_sans_eau"] = (~ref_eau) & (df["fp"] > 0)
    df["cat_eau_manquee"] = ref_eau & (df["fn"] > df["tp"])
    df["cat_sur_detection"] = ref_eau & (df["fp"] > df["tp"])
    df["cat_correcte"] = ref_eau & ~df["cat_eau_manquee"] & ~df["cat_sur_detection"]
    return df


def resume(df: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    for nom in ("fausse_alerte_sans_eau", "eau_manquee", "sur_detection", "correcte"):
        s = df[df[f"cat_{nom}"]]
        lignes.append({
            "categorie": nom, "tuiles": len(s),
            "err_abs_ha_mediane": round(float(s["err_abs_ha"].median()), 2) if len(s) else np.nan,
            "iou_mediane": round(float(s["iou"].median()), 4) if s["iou"].notna().any() else np.nan,
        })
    return pd.DataFrame(lignes)


def charger_image(data_root: Path, tid: str):
    import rasterio
    with rasterio.open(data_root / "S2Hand" / f"{tid}_S2Hand.tif") as f:
        bands = f.read().astype("float32")
    with rasterio.open(data_root / "LabelHand" / f"{tid}_LabelHand.tif") as f:
        label = f.read(1)
    return bands, label


def rgb(bands: np.ndarray) -> np.ndarray:
    im = np.stack([bands[i] for i in RGB], axis=-1) / 10000.0
    lo, hi = np.percentile(im, 2), np.percentile(im, 98)
    return np.clip((im - lo) / max(hi - lo, 1e-6), 0, 1)


def figure(ids, titre, version, split, data_root, masks_dir, df, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    n = len(ids)
    fig, axes = plt.subplots(n, 4, figsize=(13, 3.2 * n), squeeze=False)
    cmap_err = ListedColormap(["#d9d9d9", "#ffffff", "#2ca02c", "#d62728", "#1f77b4"])  # nodata, TN, TP, FP, FN
    for r, tid in enumerate(ids):
        bands, label = charger_image(data_root, tid)
        pred = np.load(masks_dir / f"{tid}.npz")["mask"].astype(int)
        valide = label != -1
        err = np.full(label.shape, 0)                      # 0 = sans donnée
        err[valide & (label == 0) & (pred == 0)] = 1       # vrai négatif
        err[valide & (label == 1) & (pred == 1)] = 2       # vrai positif
        err[valide & (label == 0) & (pred == 1)] = 3       # fausse alerte
        err[valide & (label == 1) & (pred == 0)] = 4       # eau manquée
        ligne = df[df["tile_id"] == tid].iloc[0]
        axes[r][0].imshow(rgb(bands))
        axes[r][0].set_title(f"{tid}\nIoU={ligne['iou']:.2f}  err={ligne['err_abs_ha']:.1f} ha", fontsize=9)
        axes[r][1].imshow(np.where(valide, label, np.nan), cmap="Blues", vmin=0, vmax=1)
        axes[r][1].set_title(f"Référence ({ligne['true_ha']:.1f} ha)", fontsize=9)
        axes[r][2].imshow(np.where(valide, pred, np.nan), cmap="Blues", vmin=0, vmax=1)
        axes[r][2].set_title(f"Prédiction {version} ({ligne['pred_ha']:.1f} ha)", fontsize=9)
        axes[r][3].imshow(err, cmap=cmap_err, vmin=0, vmax=4, interpolation="nearest")
        axes[r][3].set_title("Erreurs", fontsize=9)
        for a in axes[r]:
            a.axis("off")
    fig.legend(handles=[Patch(color="#2ca02c", label="eau trouvée"), Patch(color="#d62728", label="fausse alerte"),
                        Patch(color="#1f77b4", label="eau manquée"), Patch(color="#d9d9d9", label="sans donnée")],
               loc="lower center", ncol=4, fontsize=9)
    fig.suptitle(f"{titre} - {version} sur {split}", fontsize=11)
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110)
    plt.close(fig)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", default="v4")
    p.add_argument("--split", default="test")
    p.add_argument("--n", type=int, default=4, help="tuiles par figure")
    p.add_argument("--data-root", default=str(ROOT / "data" / "raw"))
    p.add_argument("--results", default=str(ROOT / "results"))
    p.add_argument("--out", default=None, help="dossier de sortie (défaut : results/analyse_visuelle)")
    a = p.parse_args(argv)

    res = Path(a.results)
    csv = res / "per_tile" / f"{a.version}_{a.split}.csv"
    masks_dir = res / "masks" / f"{a.version}_{a.split}"
    if not csv.exists():
        print(f"ERREUR : {csv} introuvable."); return 2
    if not masks_dir.exists():
        print(f"ERREUR : masques {masks_dir} introuvables (passe officielle avec --masques)."); return 2
    df = categoriser(pd.read_csv(csv))
    out = Path(a.out) if a.out else res / "analyse_visuelle"
    out.mkdir(parents=True, exist_ok=True)

    r = resume(df)
    r.to_csv(out / f"{a.version}_{a.split}_typologie.csv", index=False)
    print(f"\n{a.version} sur {a.split} : {len(df)} tuiles")
    print(r.to_string(index=False))

    groupes = {
        "fausse_alerte_sans_eau": df[df["cat_fausse_alerte_sans_eau"]].sort_values("pred_ha", ascending=False),
        "eau_manquee": df[df["cat_eau_manquee"]].sort_values("fn", ascending=False),
        "sur_detection": df[df["cat_sur_detection"]].sort_values("fp", ascending=False),
        "meilleures": df[df["iou"].notna()].sort_values("iou", ascending=False),
    }
    pires = []
    for nom, g in groupes.items():
        ids = list(g["tile_id"].head(a.n))
        if not ids:
            print(f"- {nom} : aucune tuile")
            continue
        g.head(a.n).assign(groupe=nom).to_csv(out / f"{a.version}_{a.split}_{nom}.csv", index=False)
        try:
            figure(ids, nom.replace("_", " "), a.version, a.split, Path(a.data_root), masks_dir, df,
                   out / f"{a.version}_{a.split}_{nom}.png")
            print(f"- {nom} : {len(ids)} tuiles -> {out / (a.version + '_' + a.split + '_' + nom + '.png')}")
        except Exception as exc:  # image absente, rasterio manquant...
            print(f"- {nom} : figure impossible ({type(exc).__name__}: {exc})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
