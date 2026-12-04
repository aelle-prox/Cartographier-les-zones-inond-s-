"""Évalue les versions (V1 à V3 et V5) et les compare à la baseline.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "scripts"))

from run_v0 import chemin_liste, ecrire_journal, evaluer  # noqa: E402  (fonctions de C, réutilisées)
from src import metrics, stats  # noqa: E402
from src.io_tiles import DATA_RAW, lire_ids  # noqa: E402
from src.methods import chaine_d, v0_ndwi_otsu as v0  # noqa: E402
from src.methods import v1_mndwi, v2_morpho, v3_adaptatif, v5_cumul  # noqa: E402

VERSIONS = ["v1", "v2", "v3_tuile", "v3_local", "v5"]
DOSSIER_PER_TILE = RACINE / "results" / "per_tile"


def convertir(valeur: str):
    """Convertit une valeur de la ligne de commande : entier, réel, booléen ou texte."""
    if valeur.lower() in ("true", "false"):
        return valeur.lower() == "true"
    for type_ in (int, float):
        try:
            return type_(valeur)
        except ValueError:
            pass
    return valeur


def lire_couples(liste) -> dict:
    """Transforme ['cle=valeur', ...] en dictionnaire."""
    couples = {}
    for element in liste or []:
        if "=" not in element:
            sys.exit("Format attendu : cle=valeur (reçu : %r)" % element)
        cle, valeur = element.split("=", 1)
        couples[cle] = convertir(valeur)
    return couples


def preparer_seuil_mndwi(args, ids):
    """Seuil commun du MNDWI : imposé, réglé sur le lot de réglage, ou relu depuis le fichier."""
    if args.seuil_mndwi is not None:
        return args.seuil_mndwi, "manuel"
    fichier = chaine_d.FICHIER_SEUILS_D
    if args.regler or (args.split == "reglage" and not fichier.exists()):
        if args.split != "reglage":
            sys.exit("Le seuil commun ne se règle que sur --split reglage.")
        seuil, iou, grille, courbe = chaine_d.regler_seuil_commun(ids, "mndwi")
        fichier.parent.mkdir(parents=True, exist_ok=True)
        donnees = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
        donnees["mndwi"] = {"seuil": seuil, "iou_moy_reglage": iou}
        fichier.write_text(json.dumps(donnees, indent=2), encoding="utf-8")
        pd.DataFrame({"seuil": grille, "iou_moy": courbe}).to_csv(
            RACINE / "results" / "seuil_commun_mndwi_courbe.csv", index=False)
        if seuil in (grille[0], grille[-1]):
            print("ATTENTION : le seuil optimal est au bord de la grille, élargir la grille.")
        chaine_d.charger_seuil.cache_clear()
        return seuil, "regle_sur_reglage"
    if not fichier.exists():
        sys.exit("Seuil MNDWI absent : lancer d'abord --split reglage (ou donner --seuil-mndwi).")
    return chaine_d.charger_seuil("mndwi"), "relu_fichier"


def construire_versions(seuil_ndwi, seuil_mndwi, params, options_cumul):
    """Dictionnaire version -> (étiquette du journal, nom de méthode, segment, hypothèse, seuil)."""
    base_v0 = v0.fabriquer_segment_seuil(seuil_ndwi)
    cumul = dict(v5_cumul.OPTIONS_CUMUL)
    cumul.update(options_cumul)
    seuil_cumul = seuil_mndwi if cumul["indice"] == "mndwi" else seuil_ndwi
    return {
        "v1": ("V1", "mndwi", v1_mndwi.fabriquer_segment_seuil(seuil_mndwi, params),
               v1_mndwi.HYPOTHESE, seuil_mndwi),
        "v2": ("V2", "morpho", v2_morpho.fabriquer_segment_morpho(base_v0, params),
               v2_morpho.HYPOTHESE, seuil_ndwi),
        "v3_tuile": ("V3", "adaptatif_tuile",
                     v3_adaptatif.fabriquer_segment_adaptatif("tuile", "ndwi", seuil_ndwi, params),
                     v3_adaptatif.HYPOTHESES["tuile"], seuil_ndwi),
        "v3_local": ("V3", "adaptatif_local",
                     v3_adaptatif.fabriquer_segment_adaptatif("local", "ndwi", seuil_ndwi, params),
                     v3_adaptatif.HYPOTHESES["local"], seuil_ndwi),
        "v5": ("V5", "cumul", v5_cumul.fabriquer_segment_cumul(cumul, seuil_cumul, params),
               v5_cumul.HYPOTHESE, seuil_cumul),
    }


def evaluer_versions(args) -> None:
    if args.split == "test" and not args.autoriser_test:
        sys.exit("Le test n'est évalué qu'une fois, après le gel. Ajouter --autoriser-test si c'est le moment.")

    cfg = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))
    ids = lire_ids(chemin_liste(args.split, cfg))
    manquants = [t for t in ids if not (DATA_RAW / "S2Hand" / f"{t}_S2Hand.tif").exists()
                 or not (DATA_RAW / "LabelHand" / f"{t}_LabelHand.tif").exists()]
    if manquants:
        sys.exit(f"{len(manquants)} tuile(s) absente(s) de data/raw, ex. {manquants[:3]}")

    params = lire_couples(args.param)
    try:
        chaine_d.fusionner_params(params)  # refuse tout de suite une clé inconnue
    except KeyError as erreur:
        sys.exit("%s. Paramètres possibles : %s" % (erreur.args[0], sorted(chaine_d.PARAMS_DEFAUT)))
    options_cumul = lire_couples(args.option)

    seuil_ndwi = chaine_d.charger_seuil("ndwi")  # baseline de C, réglée sur reglage.txt
    seuil_mndwi, origine = preparer_seuil_mndwi(args, ids)
    print(f"Seuil commun NDWI = {seuil_ndwi:.2f} (fichier de C) | MNDWI = {seuil_mndwi:.2f} ({origine})")

    versions = construire_versions(seuil_ndwi, seuil_mndwi, params, options_cumul)
    choisies = VERSIONS if args.version == "all" else [args.version]
    repetitions = cfg["evaluation"]["timing_repeats"]

    DOSSIER_PER_TILE.mkdir(parents=True, exist_ok=True)
    for cle in choisies:
        etiquette, methode, segment, hypothese, seuil = versions[cle]
        df = evaluer(segment, ids, repetitions)
        df.to_csv(DOSSIER_PER_TILE / f"{cle.split('_')[0]}_{methode}_{args.split}.csv", index=False)
        resume = metrics.summarize_tiles(df.to_dict("records"))
        ligne = {"date": date.today().isoformat(), "version": etiquette, "methode": methode,
                 "split": args.split, "seuil": seuil,
                 "temps_median_ms": float(df["temps_ms"].median()), **resume,
                 "parametres": json.dumps({**params, **({"cumul": options_cumul} if cle == "v5" else {})}),
                 "hypothese": hypothese}
        ecrire_journal(ligne, RACINE / "results" / "journal.csv")
        print(f"{etiquette} {methode:16s} IoU moy {resume['iou_moy']:.3f} | médiane {resume['iou_mediane']:.3f} | "
              f"Dice moy {resume['dice_moy']:.3f} | biais {resume['biais_ha']:.2f} ha | "
              f"{ligne['temps_median_ms']:.1f} ms/tuile")


def comparer(args) -> None:
    """
    Critère de conservation (PROTOCOLE.md, section 9) : gain médian d'IoU >= gain_iou_min et
    p-valeur de Wilcoxon corrigée par Holm < alpha. Toutes les versions candidates dont le
    fichier par tuile existe passent dans UN SEUL appel de compare_versions (correction de Holm).
    """
    cfg = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))
    ev = cfg["evaluation"]
    fichier_base = DOSSIER_PER_TILE / f"v0_seuil_commun_{args.split}.csv"
    if not fichier_base.exists():
        sys.exit(f"Baseline absente : {fichier_base.name} (lancer scripts/run_v0.py --split {args.split}).")

    base = pd.read_csv(fichier_base)
    scores_base = dict(zip(base["tile_id"], base["iou"]))
    candidates, erreurs = {}, {}
    for f in sorted(DOSSIER_PER_TILE.glob(f"v[1-9]_*_{args.split}.csv")):
        nom = f.stem[: -len(args.split) - 1]
        df = pd.read_csv(f)
        candidates[nom] = dict(zip(df["tile_id"], df["iou"]))
        commun = base.merge(df, on="tile_id", suffixes=("_b", "_c"))
        erreurs[nom] = (commun["err_abs_ha_c"] - commun["err_abs_ha_b"]).median()
    if not candidates:
        sys.exit("Aucune version candidate évaluée : lancer d'abord --version ... --split " + args.split)

    lignes = stats.compare_versions(scores_base, candidates, min_gain=ev["gain_iou_min"],
                                    alpha=ev["alpha"], n_boot=ev["bootstrap_n"], seed=cfg["seed"])
    tableau = pd.DataFrame(lignes)
    tableau["diff_mediane_err_surface_ha"] = tableau["version"].map(erreurs)
    sortie = RACINE / "results" / f"comparaison_d_{args.split}.csv"
    tableau.to_csv(sortie, index=False)

    print(f"Baseline : NDWI + seuil commun ({len(scores_base)} tuiles). Critère : gain >= "
          f"{ev['gain_iou_min']} et p Holm < {ev['alpha']}")
    for r in lignes:
        verdict = "GARDER" if r["keep"] else "rejeter"
        print(f"{r['version']:24s} gain médian {r['gain_median']:+.3f} "
              f"[{r['gain_ci_low']:+.3f} ; {r['gain_ci_high']:+.3f}] | p Holm {r['p_holm']:.4f} | "
              f"{r['n_tiles']} tuiles | d.err.surface {erreurs[r['version']]:+.1f} ha | {verdict}")
    print(f"Tableau écrit dans {sortie.relative_to(RACINE)}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split", required=True, choices=["dev_sample", "train", "reglage", "test", "bolivie"])
    p.add_argument("--version", choices=VERSIONS + ["all"], help="version à évaluer")
    p.add_argument("--comparer", action="store_true", help="comparer les versions déjà évaluées à la baseline")
    p.add_argument("--seuil-mndwi", type=float, default=None, help="seuil commun MNDWI imposé")
    p.add_argument("--regler", action="store_true", help="refaire le réglage du seuil MNDWI (split reglage)")
    p.add_argument("--param", action="append", metavar="CLE=VALEUR",
                   help="paramètre de chaine_d.PARAMS_DEFAUT (répétable), ex. rayon_ouverture=1")
    p.add_argument("--option", action="append", metavar="CLE=VALEUR",
                   help="option de v5_cumul (indice, seuil, morpho), ex. morpho=0 (répétable)")
    p.add_argument("--autoriser-test", action="store_true")
    args = p.parse_args()

    if args.comparer:
        comparer(args)
    elif args.version:
        evaluer_versions(args)
    else:
        p.error("donner --version ou --comparer")


if __name__ == "__main__":
    main()
