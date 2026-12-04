"""Chargement d'une tuile Sen1Floods11 (image Sentinel-2 + masque de référence)."""
from __future__ import annotations

from pathlib import Path
import os

import numpy as np
import rasterio

RACINE = Path(__file__).resolve().parents[1]
DATA_RAW = Path(os.environ.get("G2_DATA_RAW", str(RACINE / "data" / "raw")))

# Position (0 = première) des bandes dans le fichier S2Hand (PROTOCOLE.md, section 1)
BANDES = {"vert": 2, "nir": 7, "swir": 11}


def lire_ids(chemin_liste) -> list[str]:
    """Lit un fichier de liste (un identifiant de tuile par ligne)."""
    lignes = Path(chemin_liste).read_text(encoding="utf-8").splitlines()
    return [l.strip() for l in lignes if l.strip()]


def charger_tuile(tile_id: str, racine=DATA_RAW) -> dict:
    """Renvoie {"id", "bands", "truth"}.

    - bands : tableau (13, H, W) en réflectance (float32, valeurs / 10000)
    - truth : tableau (H, W), 1 = eau, 0 = pas d'eau, -1 = pas de donnée
    """
    racine = Path(racine)
    with rasterio.open(racine / "S2Hand" / f"{tile_id}_S2Hand.tif") as src:
        bands = src.read().astype(np.float32) / 10000.0
    with rasterio.open(racine / "LabelHand" / f"{tile_id}_LabelHand.tif") as src:
        truth = src.read(1).astype(np.int16)
    return {"id": tile_id, "bands": bands, "truth": truth}
