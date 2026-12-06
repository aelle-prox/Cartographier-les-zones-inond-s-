"""Règle le seuil commun de V0 sur le lot de réglage UNIQUEMENT.
Écrit results/seuil_commun_v0.json et la courbe. N'écrit PAS dans le journal :
l'évaluation se fait ensuite avec src/evaluate.py."""
import json
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from src.io_tiles import DATA_RAW, lire_ids
from src.methods import v0_ndwi_otsu as v0

ids = lire_ids(RACINE / "data" / "splits" / "reglage.txt")
seuil, iou, grille, courbe = v0.regler_seuil_commun(ids, racine=DATA_RAW)

(RACINE / "results").mkdir(exist_ok=True)
(RACINE / "results" / "seuil_commun_v0.json").write_text(
    json.dumps({"seuil": round(seuil, 2), "iou_moy_reglage": iou}, indent=2))
pd.DataFrame({"seuil": grille, "iou_moy": courbe}).to_csv(
    RACINE / "results" / "seuil_commun_v0_courbe.csv", index=False)
if seuil in (grille[0], grille[-1]):
    print("ATTENTION : le seuil optimal est au bord de la grille, élargir la grille.")
print(f"Seuil commun = {seuil:.2f} (IoU moyen sur reglage : {iou:.3f})")
print("Évaluer ensuite avec :")
print(f"  python src/evaluate.py --version v0_commun --module v0 --params '{{\"seuil\": {seuil:.2f}}}' --split reglage")
