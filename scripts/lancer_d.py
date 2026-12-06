"""Lance les versions du membre D avec les outils officiels du groupe.

Ce script n'évalue rien lui-même : il règle le seuil commun du MNDWI, appelle
src/evaluate.py (une version, un split, une ligne ajoutée au journal) pour chaque
version, puis src/compare.py (toutes les candidates en UN SEUL appel, donc une seule
famille de Holm) contre la baseline officielle v0_commun.

Exemples (depuis la racine du dépôt) :
    python scripts/lancer_d.py --split reglage --regler      # règle le seuil MNDWI, évalue, compare
    python scripts/lancer_d.py --split reglage               # relit le seuil MNDWI déjà réglé
    python scripts/lancer_d.py --split reglage --comparer-seulement
    python scripts/lancer_d.py --split reglage --versions v1 v2 --param rayon_ouverture=1
    python scripts/lancer_d.py --split reglage --option morpho=false     # v5 sans nettoyage

Le test et la Bolivie ne se lancent PAS ici : après le gel, utiliser directement
    python src/evaluate.py --version <v> --split test --final
Chaque lancement ajoute des lignes au journal (jamais d'écrasement) : ne relancer que
pour un réglage voulu, et en noter la raison dans --commentaire.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

# evaluate est importé en premier : il fixe le nombre de threads (config.yaml) avant numpy.
from src import compare, evaluate  # noqa: E402
from src.methods import chaine_d, v1_mndwi, v2_morpho, v3_adaptatif, v5_cumul  # noqa: E402

VERSIONS = ["v1", "v2", "v3_tuile", "v3_local", "v5"]
BASELINE = "v0_commun"          # baseline officielle (PROTOCOLE.md, « Baseline »)
HYPOTHESES = {
    "v1": v1_mndwi.HYPOTHESE,
    "v2": v2_morpho.HYPOTHESE,
    "v3_tuile": v3_adaptatif.HYPOTHESES["tuile"],
    "v3_local": v3_adaptatif.HYPOTHESES["local"],
    "v5": v5_cumul.HYPOTHESE,
}
MODULES = {"v1": "v1", "v2": "v2", "v3_tuile": "v3", "v3_local": "v3", "v5": "v5"}


def convertir(valeur: str):
    """Convertit une valeur de la ligne de commande : booléen, entier, réel ou texte."""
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
    """Seuil commun du MNDWI : imposé, relu depuis le fichier, ou réglé sur le lot de réglage."""
    fichier = chaine_d.FICHIER_SEUILS_D
    if args.seuil_mndwi is not None:
        return args.seuil_mndwi, "impose"
    if fichier.exists() and not args.regler:
        return chaine_d.charger_seuil("mndwi"), "relu dans results/seuils_d.json"
    if args.split != "reglage":
        sys.exit("Le seuil commun ne se règle que sur le lot de réglage (--split reglage), "
                 "ou doit être imposé avec --seuil-mndwi.")
    print("Réglage du seuil commun MNDWI sur %d tuiles de réglage..." % len(ids), flush=True)
    seuil, iou, grille, courbe = chaine_d.regler_seuil_commun(ids, "mndwi")
    fichier.parent.mkdir(parents=True, exist_ok=True)
    donnees = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    donnees["mndwi"] = {"seuil": seuil, "iou_moy_reglage": iou}
    fichier.write_text(json.dumps(donnees, indent=2), encoding="utf-8")
    with open(RACINE / "results" / "seuil_commun_mndwi_courbe.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(["seuil", "iou_moy"])
        ecrivain.writerows(zip(grille.tolist(), courbe.tolist()))
    if seuil in (grille[0], grille[-1]):
        print("ATTENTION : le seuil optimal est au bord de la grille, élargir la grille.")
    chaine_d.charger_seuil.cache_clear()
    return seuil, "réglé sur reglage (IoU moyen %.4f)" % iou


def parametres_version(cle, seuil_ndwi, seuil_mndwi, extra, options_cumul):
    """Paramètres JSON passés à segment() pour chaque version (le seuil est écrit dans le journal)."""
    if cle == "v1":
        return {"seuil": seuil_mndwi}
    if cle == "v2":
        return {"seuil": seuil_ndwi, **extra}
    if cle in ("v3_tuile", "v3_local"):
        return {"mode": cle.split("_")[1], "indice": "ndwi", "seuil": seuil_ndwi, **extra}
    indice = options_cumul.get("indice", v5_cumul.OPTIONS_CUMUL["indice"])
    seuil = seuil_mndwi if indice == "mndwi" else seuil_ndwi
    return {**options_cumul, "seuil": seuil, **extra}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split", default="reglage", help="reglage (défaut) ; test et bolivie sont refusés ici")
    p.add_argument("--versions", nargs="+", choices=VERSIONS, default=VERSIONS)
    p.add_argument("--regler", action="store_true", help="refaire le réglage du seuil MNDWI (split reglage)")
    p.add_argument("--seuil-mndwi", type=float, default=None, help="seuil commun MNDWI imposé")
    p.add_argument("--param", action="append", metavar="CLE=VALEUR",
                   help="paramètre de chaine_d.PARAMS_DEFAUT pour v2, v3, v5 (répétable)")
    p.add_argument("--option", action="append", metavar="CLE=VALEUR",
                   help="option de v5_cumul : indice, mode, morpho (répétable)")
    p.add_argument("--commentaire", default="exploratoire (jour 3)")
    p.add_argument("--temps", action="store_true",
                   help="chronométrer (à faire seulement sur la machine de référence)")
    p.add_argument("--comparer-seulement", action="store_true")
    args = p.parse_args()

    if args.split in ("test", "bolivie", "bolivia"):
        sys.exit("Test et Bolivie : après le gel seulement, avec src/evaluate.py --final.")

    extra = lire_couples(args.param)
    options_cumul = lire_couples(args.option)
    try:
        chaine_d.fusionner_params(extra)
    except KeyError as erreur:
        sys.exit("%s. Paramètres possibles : %s" % (erreur.args[0], sorted(chaine_d.PARAMS_DEFAUT)))

    cfg = evaluate.load_config()
    ids = evaluate.read_split(evaluate.split_file(cfg, args.split))

    if not args.comparer_seulement:
        seuil_ndwi = chaine_d.charger_seuil("ndwi")  # baseline de C, réglée sur reglage.txt
        seuil_mndwi, origine = preparer_seuil_mndwi(args, ids)
        print("Seuil commun NDWI = %.2f (fichier de C) | MNDWI = %.2f (%s)" % (seuil_ndwi, seuil_mndwi, origine))
        for cle in args.versions:
            params = parametres_version(cle, seuil_ndwi, seuil_mndwi, extra, options_cumul)
            argv = ["--version", cle, "--module", MODULES[cle], "--split", args.split,
                    "--params", json.dumps(params), "--auteur", "D",
                    "--hypothese", HYPOTHESES[cle], "--commentaire", args.commentaire]
            if not args.temps:
                argv.append("--no-timing")
            print("\n=== %s ===" % cle, flush=True)
            if evaluate.main(argv) != 0:
                sys.exit("Échec de l'évaluation de %s : voir le message ci-dessus." % cle)

    # Comparaison : toutes les candidates dans un seul appel (une seule famille de Holm).
    dossier = evaluate.cfg_path(cfg, "per_tile", "results/per_tile")
    candidates = [v for v in VERSIONS if (dossier / ("%s_%s.csv" % (v, args.split))).exists()]
    if (dossier / ("v4_%s.csv" % args.split)).exists():
        candidates.append("v4")  # forêt aléatoire de E : même famille de Holm
    if not candidates:
        sys.exit("Aucune version candidate évaluée sur %s." % args.split)
    print("\n=== Comparaison à la baseline %s ===" % BASELINE, flush=True)
    sys.exit(compare.main(["--split", args.split, "--baseline", BASELINE, "--candidates", *candidates]))


if __name__ == "__main__":
    main()
