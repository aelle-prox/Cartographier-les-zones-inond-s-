"""Évalue la baseline V0 (Otsu par tuile et seuil commun) sur une liste de tuiles.

Exemples (depuis la racine du dépôt) :
    python scripts/run_v0.py --split dev_sample --seuil 0.0   # essai rapide sur 10 tuiles
    python scripts/run_v0.py --split reglage                  # règle le seuil commun puis évalue
    python scripts/run_v0.py --split test --autoriser-test    # UNE SEULE FOIS, après le gel
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path
import time

import numpy as np
import pandas as pd
import yaml

RACINE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(RACINE))  # permet "from src import ..." quelle que soit la façon de lancer

from src import metrics
from src.io_tiles import charger_tuile, lire_ids
from src.methods import v0_ndwi_otsu as v0

FICHIER_SEUIL = RACINE / "results" / "seuil_commun_v0.json"

FICHIER_AIRES = RACINE / "data" / "aires_pixel.csv"


def charger_aires_pixel() -> dict[str, float]:
    """Retourne l'aire en hectares associée à chaque tuile."""
    df = pd.read_csv(FICHIER_AIRES)

    if df["tuile"].duplicated().any():
        raise ValueError("Identifiants de tuiles dupliqués dans aires_pixel.csv")

    if df["aire_pixel_ha"].isna().any() or (df["aire_pixel_ha"] <= 0).any():
        raise ValueError("Aire de pixel manquante ou invalide")

    return dict(zip(df["tuile"], df["aire_pixel_ha"]))



def chemin_liste(split: str, cfg: dict) -> Path:
    if split == "dev_sample":
        return RACINE / cfg["paths"]["dev_sample"] / "dev_sample.txt"
    if split == "bolivie":
        return RACINE / "data" / "splits" / "officiel" / "bolivia.txt"
    return RACINE / cfg["splits"][split]          # train, reglage, test


def evaluer(segment, ids, repetitions: int, data_raw: Path) -> pd.DataFrame:
    """Une ligne par tuile : métriques et temps médian en ms."""
    aires = charger_aires_pixel()
    lignes = []

    for tid in ids:
        if tid not in aires:
            raise ValueError(f"Aire de pixel introuvable pour la tuile {tid}")

        tile = charger_tuile(tid, racine=data_raw)
        temps = []

        for _ in range(repetitions):
            t0 = time.perf_counter()
            masque = segment(tile)
            temps.append((time.perf_counter() - t0) * 1000)

        lignes.append({
            "tile_id": tid,
            **metrics.evaluate_tile(
                masque,
                tile["truth"],
                pixel_area_ha=float(aires[tid])
            ),
            "temps_ms": float(np.median(temps))
        })

    return pd.DataFrame(lignes)

def obtenir_seuil(args, ids, data_raw: Path) -> tuple[float, str]:
    """Seuil commun : donné à la main, réglé (split reglage), ou relu depuis le fichier figé."""
    if args.seuil is not None:
        return args.seuil, "manuel"
    if args.split == "reglage":
        seuil, iou, grille, courbe = v0.regler_seuil_commun(ids, racine=data_raw)
        FICHIER_SEUIL.parent.mkdir(parents=True, exist_ok=True)
        FICHIER_SEUIL.write_text(json.dumps({"seuil": seuil, "iou_moy_reglage": iou}, indent=2))
        pd.DataFrame({"seuil": grille, "iou_moy": courbe}).to_csv(
            RACINE / "results" / "seuil_commun_v0_courbe.csv", index=False)
        if seuil in (grille[0], grille[-1]):
            print("ATTENTION : le seuil optimal est au bord de la grille, élargir la grille.")
        return seuil, "regle_sur_reglage"
    if not FICHIER_SEUIL.exists():
        sys.exit("Seuil commun absent : lancer d'abord --split reglage (ou donner --seuil).")
    return json.loads(FICHIER_SEUIL.read_text())["seuil"], "relu_fichier"


def ecrire_journal(ligne: dict, chemin: Path) -> None:
    """Ajoute une nouvelle expérience sans jamais remplacer les précédentes."""
    colonnes = [
        "date", "auteur", "version", "split", "hypothese", "parametres",
        "iou_moy", "iou_mediane", "iou_iqr", "iou_globale",
        "dice_moy", "dice_mediane", "err_surface_abs_ha",
        "err_surface_rel_pct", "biais_ha", "temps_median_ms",
        "machine", "commit", "verdict", "commentaire"
    ]

    nouveau = pd.DataFrame([ligne], columns=colonnes)

    if chemin.exists() and chemin.stat().st_size > 0:
        journal = pd.read_csv(chemin)

        if journal.columns.tolist() != colonnes:
            raise ValueError(
                "Schéma du journal incompatible avec les 20 colonnes attendues."
            )

        journal = pd.concat([journal, nouveau], ignore_index=True)
    else:
        journal = nouveau

    chemin.parent.mkdir(parents=True, exist_ok=True)
    journal.to_csv(chemin, index=False)

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", required=True, choices=["dev_sample", "train", "reglage", "test", "bolivie"])
    p.add_argument("--seuil", type=float, default=None, help="seuil commun imposé (sinon réglé/relu)")
    p.add_argument("--autoriser-test", action="store_true")
    p.add_argument("--data-raw", type=Path, default=None,
                   help="dossier contenant S2Hand/ et LabelHand/")
    args = p.parse_args()

    if args.split == "test" and not args.autoriser_test:
        sys.exit("Le test n'est évalué qu'une fois, après le gel. Ajouter --autoriser-test si c'est le moment.")

    cfg = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))

    # Par défaut, utiliser paths.data_raw dans config.yaml.
    data_raw = args.data_raw if args.data_raw is not None else Path(cfg["paths"]["data_raw"])
    if not data_raw.is_absolute():
        data_raw = RACINE / data_raw
    data_raw = data_raw.resolve()

    ids = lire_ids(chemin_liste(args.split, cfg))
    manquants = [t for t in ids if not (data_raw / "S2Hand" / f"{t}_S2Hand.tif").exists()
                 or not (data_raw / "LabelHand" / f"{t}_LabelHand.tif").exists()]
    if manquants:
        sys.exit(f"{len(manquants)} tuile(s) absente(s) de data/raw, ex. {manquants[:3]}")

    seuil, origine = obtenir_seuil(args, ids, data_raw)
    print(f"Seuil commun = {seuil:.2f} ({origine})")
    repetitions = cfg["evaluation"]["timing_repeats"]
    methodes = {"otsu_tuile": v0.segment, "seuil_commun": v0.fabriquer_segment_seuil(seuil)}

    (RACINE / "results" / "per_tile").mkdir(parents=True, exist_ok=True)
    for nom, segment in methodes.items():
        df = evaluer(segment, ids, repetitions, data_raw)
        df.to_csv(RACINE / "results" / "per_tile" / f"v0_{nom}_{args.split}.csv", index=False)
        resume = metrics.summarize_tiles(df.to_dict("records"))
        hypothese = (
            "Baseline NDWI avec seuil Otsu calculé par tuile"
            if nom == "otsu_tuile"
            else "Baseline NDWI avec seuil commun"
        )

        parametres = {
            "methode": nom,
            "seuil": float(seuil) if nom == "seuil_commun" else None,
            "origine_seuil": origine if nom == "seuil_commun" else None,
            "n_tuiles": int(resume["n_tuiles"]),
            "n_tuiles_iou_defini": int(resume["n_tuiles_iou_defini"])
        }

        if args.split == "reglage" and nom == "seuil_commun":
            commentaire = (
                "Seuil réglé et évalué sur le même lot reglage ; "
                "résultat exploratoire, non indépendant."
            )
        else:
            commentaire = f"Résultat descriptif sur le split {args.split}."

        ligne = {
            "date": date.today().isoformat(),
            "auteur": "C",
            "version": "V0",
            "split": args.split,
            "hypothese": hypothese,
            "parametres": json.dumps(parametres, ensure_ascii=False),
            **resume,
            "temps_median_ms": float(df["temps_ms"].median()),
            "machine": "",
            "commit": "",
            "verdict": "baseline descriptive",
            "commentaire": commentaire
        }

        ecrire_journal(ligne, RACINE / "results" / "journal.csv")
        print(f"{nom:13s} IoU moy {resume['iou_moy']:.3f} | médiane {resume['iou_mediane']:.3f} | "
              f"Dice moy {resume['dice_moy']:.3f} | biais {resume['biais_ha']:.2f} ha | "
              f"{ligne['temps_median_ms']:.1f} ms/tuile")


if __name__ == "__main__":
    main()