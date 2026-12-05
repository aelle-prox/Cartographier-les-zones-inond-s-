"""v4 - Forêt aléatoire pixel par pixel (membre E).

Interface commune : segment(tile) -> masque binaire (H, W), 1 = eau.
Entraînement : python -m src.methods.v4_foret --train   (depuis la racine du dépôt)
Les poids vont dans models/ (hors Git si lourds).

Conforme à PROTOCOLE.md (§1, §2, §3, §9) :
 - S2Hand : 13 bandes L1C UInt16 (réflectance x 10 000), B3 vert = 2, B8 PIR = 7, B11 SWIR-1 = 11,
 - masque LabelHand : 1 = eau, 0 = pas d'eau, -1 = pas de donnée (exclu de l'entraînement),
 - train.txt (252 tuiles) pour l'entraînement ; reglage.txt pour les décisions ; test.txt une seule fois ;
   la Bolivie (data/splits/officiel/bolivia.txt) n'est jamais utilisée pour entraîner ni régler.
Utilise io_tiles.charger_tuile / lire_ids (bandes déjà divisées par 10 000) ; segment accepte le dict d'une tuile ou un tableau (13, H, W).
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import joblib
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:      # permet aussi `python src/methods/v4_foret.py --train`
    sys.path.insert(0, str(ROOT))
CFG = yaml.safe_load((ROOT / "config.yaml").read_text())

# Hyperparamètres : section « forest » de config.yaml (figés par E au jour 3)
F = {"n_estimators": 100, "max_depth": 12, "n_pixels_sample": 200000, **(CFG.get("forest") or {})}
P = {
    "min_samples_leaf": 5,
    "seuil_proba": 0.5,
}
SEED = CFG.get("seed", 42)
N_THREADS = CFG.get("n_threads", 1)          # même réglage partout (mesure des temps)
_data = CFG.get("data") or {}
NODATA = _data.get("nodata_value")
NODATA = -1 if NODATA is None else NODATA    # PROTOCOLE.md §2
_bi = _data.get("band_index") or {}
MODEL_PATH = ROOT / CFG.get("paths", {}).get("models", "models") / "v4_foret.joblib"

# indices des bandes (Sentinel-2 L1C, 13 bandes) : à vérifier
B_GREEN = _bi.get("green", 2)   # PROTOCOLE.md §1 : B3 = 2, B8 = 7, B11 = 11
B_NIR = _bi.get("nir", 7)
B_SWIR1 = _bi.get("swir1", 11)
EPS = 1e-6

_model = None


def _bands(tile) -> np.ndarray:
    """Accepte le dict de io_tiles.charger_tuile ou directement un tableau (13, H, W)."""
    return tile["bands"] if isinstance(tile, dict) else tile


def features(tile) -> np.ndarray:
    """tuile -> matrice (H*W, 15) : 13 bandes + NDWI + MNDWI."""
    t = _bands(tile).astype("float32")
    ndwi = (t[B_GREEN] - t[B_NIR]) / (t[B_GREEN] + t[B_NIR] + EPS)
    mndwi = (t[B_GREEN] - t[B_SWIR1]) / (t[B_GREEN] + t[B_SWIR1] + EPS)
    X = np.concatenate([t, ndwi[None], mndwi[None]], axis=0)
    return X.reshape(X.shape[0], -1).T


def _load():
    global _model
    if _model is None:
        _model = joblib.load(MODEL_PATH)
    return _model


def segment(tile: dict) -> np.ndarray:
    """Interface unique : tuile -> masque binaire uint8 (H, W)."""
    h, w = _bands(tile).shape[1:]
    proba = _load().predict_proba(features(tile))[:, 1]
    return (proba >= P["seuil_proba"]).reshape(h, w).astype("uint8")


# ---------------------------------------------------------------- entraînement
def evenement(nom_tuile: str) -> str:
    """Événement = préfixe du nom (ex. Bolivia_103757 -> Bolivia)."""
    return nom_tuile.split("_")[0]


def train():
    from sklearn.ensemble import RandomForestClassifier
    from src.io_tiles import charger_tuile, lire_ids
    from src.metrics import NODATA_VALUE  # même valeur que les métriques (v0 l'utilise aussi)

    rng = np.random.default_rng(SEED)
    random.seed(SEED)
    tuiles = lire_ids(ROOT / CFG["splits"]["train"])

    # garde-fou anti-fuite : aucune tuile de train dans réglage/test
    autres = set()
    for f in ("reglage.txt", "test.txt"):
        autres |= set(lire_ids(ROOT / Path(CFG["splits"]["train"]).parent / f))
    assert not (set(tuiles) & autres), "Fuite : tuile d'entraînement présente dans réglage/test"
    bolivie_f = ROOT / "data/splits/officiel/bolivia.txt"
    if bolivie_f.exists():
        bol = set(lire_ids(bolivie_f))
        assert not (set(tuiles) & bol), "La Bolivie ne doit pas servir à l'entraînement"
    ev_train = {evenement(t) for t in tuiles}
    ev_autres = {evenement(t) for t in autres}
    # PROTOCOLE.md §10 : train/valid/test partagent les mêmes 10 pays (limite à écrire dans le rapport)
    print("Événements communs train/(réglage+test) :", ev_train & ev_autres or "aucun")

    Xs, ys = [], []
    par_tuile = max(1, F["n_pixels_sample"] // len(tuiles))   # budget total réparti sur les tuiles
    for nom in tuiles:
        t = charger_tuile(nom)
        X = features(t)
        y = t["truth"].reshape(-1)
        valides = np.flatnonzero(y != NODATA_VALUE)       # pixels sans donnée exclus
        if valides.size == 0:
            continue
        choix = rng.choice(valides, size=min(par_tuile, valides.size), replace=False)
        Xs.append(X[choix])
        ys.append((y[choix] == 1).astype("uint8"))
    X, y = np.vstack(Xs), np.concatenate(ys)
    print(f"{X.shape[0]} pixels, part d'eau = {y.mean():.3f}")

    rf = RandomForestClassifier(
        n_estimators=F["n_estimators"], max_depth=F["max_depth"],
        min_samples_leaf=P["min_samples_leaf"], class_weight="balanced",
        n_jobs=N_THREADS, random_state=SEED,
    )
    rf.fit(X, y)
    rf.set_params(n_jobs=N_THREADS)   # prédiction/chronométrage avec les threads de config.yaml
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(rf, MODEL_PATH, compress=3)
    print("Modèle écrit :", MODEL_PATH, f"({MODEL_PATH.stat().st_size/1e6:.1f} Mo)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    if ap.parse_args().train:
        train()
