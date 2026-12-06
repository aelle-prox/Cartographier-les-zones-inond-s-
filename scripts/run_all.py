"""
run_all.py - Rejoue toute l'évaluation du projet G2 depuis les listes de tuiles.

    python scripts/run_all.py                 # contrôle de l'environnement, V0 à V4 sur le lot de réglage, comparaison
    python scripts/run_all.py --final         # + test et Bolivie (une seule fois, après le tag gel-v1)
    python scripts/run_all.py --versions v0 v1 --skip-check
    python scripts/run_all.py --dry-run       # affiche les commandes sans rien lancer
    python scripts/run_all.py --official      # écrit dans results/ (journal officiel) au lieu de results/run_all/

Par défaut, TOUT est écrit dans results/run_all/ (journal, scores par tuile, journal de bord), dossier
vidé à chaque lancement : on rejoue sans toucher aux résultats officiels du groupe. Les données brutes (data/raw) doivent déjà
être présentes : voir README.md, étape 4.

Options utiles :
    --no-timing        ne chronomètre pas (rejeu rapide des scores ; les temps ne sont alors pas vérifiés)
    --seulement-final  passe officielle unique : n'évalue QUE test et Bolivie (sans refaire le réglage), à
                       lancer avec --official sur la machine de référence, une seule fois, après gel-v1
    --masques          enregistre les masques binaires prédits (test et Bolivie) dans <sorties>/masks/

Étapes : 1. test de démarrage  2. vérification des données  3. evaluate.py par version sur le réglage
4. compare.py (un seul appel, correction de Holm)  5. CONTRÔLE : les scores rejoués sont identiques à ceux de
results/per_tile/ (tolérance explicite pour la forêt réentraînée)  6. avec --final : test et Bolivie, puis
compare.py sur le test  7. figures  8. résumé results/run_all/resume.md.
Les versions de D (v1, v2, v3_tuile, v3_local, v5) et leurs paramètres sont lus dans scripts/lancer_d.py :
une seule source de vérité.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

# Versions rejouées : (nom de version, module de méthode dans src/methods, paramètres JSON).
# À ALIGNER sur la liste figée au gel (PROTOCOLE.md, section 10). v0 est la baseline.
BASELINE = "v0_commun"      # baseline officielle : seuil NDWI commun (voir PROTOCOLE.md, section 10)
SEUIL_JSON = "results/seuil_commun_v0.json"


def seuil_commun() -> str:
    """Lit le seuil commun gelé par C (clé 'seuil' ou première valeur numérique)."""
    p = ROOT / SEUIL_JSON
    if not p.exists():
        return '{"seuil": -0.11}'
    d = json.loads(p.read_text(encoding="utf-8"))
    v = d.get("seuil", next((x for x in d.values() if isinstance(x, (int, float))), -0.11)) if isinstance(d, dict) else d
    return json.dumps({"seuil": float(v)})


def versions_de_d() -> list[tuple[str, str, str]]:
    """Versions de D avec EXACTEMENT les paramètres de scripts/lancer_d.py (seuils relus, jamais re-réglés)."""
    fichier = ROOT / "scripts" / "lancer_d.py"
    if not fichier.exists():
        return []
    try:
        spec = importlib.util.spec_from_file_location("lancer_d", fichier)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        seuil_ndwi = mod.chaine_d.charger_seuil("ndwi")
        seuil_mndwi = mod.chaine_d.charger_seuil("mndwi")
        return [(cle, mod.MODULES[cle],
                 json.dumps(mod.parametres_version(cle, seuil_ndwi, seuil_mndwi, {}, {})))
                for cle in mod.VERSIONS]
    except Exception as erreur:  # noqa: BLE001 - on signale et on continue sans D
        print(f"ATTENTION : versions de D non chargées depuis lancer_d.py : {erreur!r}")
        return []


def construire_runs() -> list[tuple[str, str, str]]:
    """(version, module de méthode, paramètres JSON) : baselines, puis D, puis la forêt de E."""
    return ([("v0_commun", "v0", seuil_commun()),
             ("v0_tuile", "v0", "{}")]           # Otsu par tuile : référence descriptive, pas la baseline
            + versions_de_d()
            + [("v4", "v4", "{}")])


def module_pret(module: str) -> bool:
    """Vrai si src/methods/<module>_*.py existe et n'est pas vide."""
    fichiers = sorted((ROOT / "src" / "methods").glob(f"{module}_*.py"))
    return bool(fichiers) and fichiers[0].stat().st_size > 0


SPLITS_FINAUX = ["test", "bolivie"]


COLONNES_CONTROLE = ("iou", "dice", "pred_ha", "true_ha", "err_abs_ha")
TOLERANCE = 1e-9
# Forêt réentraînée ici : scikit-learn et Python peuvent différer de la machine d'origine, donc on tolère
# un petit écart sur l'IoU moyen (E annonce 0,5997 ; réentraînée ici 0,5998). Toute autre version doit
# redonner des scores identiques.
TOLERANCE_REENTRAINE = {"v4": 0.005}


def liste_split(cfg: dict, split: str) -> Path:
    """Même règle que src/evaluate.py : config.yaml (bloc splits), sinon <paths.splits>/<split>.txt."""
    declare = (cfg.get("splits") or {}).get(split)
    return ROOT / declare if declare else ROOT / (cfg.get("paths") or {}).get("splits", "data/splits") / f"{split}.txt"


def tuiles_manquantes(cfg: dict, split: str) -> tuple[Path, list[str], int]:
    liste = liste_split(cfg, split)
    ids = [Path(l.strip()).stem for l in liste.read_text(encoding="utf-8").splitlines()
           if l.strip() and not l.strip().startswith("#")]
    brut = ROOT / (cfg.get("paths") or {}).get("data_raw", "data/raw")
    manque = [t for t in ids if not (brut / "S2Hand" / f"{t}_S2Hand.tif").exists()
              or not (brut / "LabelHand" / f"{t}_LabelHand.tif").exists()]
    return liste, manque, len(ids)


def verifier_splits(log, cfg: dict, splits: list[str]) -> bool:
    """Vérifie AVANT de lancer quoi que ce soit que listes et tuiles existent (le test ne s'évalue qu'une fois)."""
    ok = True
    for split in splits:
        liste = liste_split(cfg, split)
        if not liste.exists():
            log(f"ERREUR : liste de tuiles introuvable pour '{split}' : {liste.relative_to(ROOT)}. "
                f"Déclarez-la dans config.yaml (bloc splits).")
            ok = False
            continue
        _, manque, n = tuiles_manquantes(cfg, split)
        if manque:
            log(f"ERREUR : {len(manque)}/{n} tuile(s) de '{split}' absentes de data/raw (ex. {manque[:2]}). "
                f"Télécharger : python scripts/download_data.py {liste.relative_to(ROOT)}")
            ok = False
    return ok


def lire_par_tuile(chemin: Path) -> dict:
    with open(chemin, encoding="utf-8", newline="") as f:
        return {r["tile_id"]: {k: (float(v) if v not in ("", None) else float("nan"))
                               for k, v in r.items() if k != "tile_id"} for r in csv.DictReader(f)}


def controler(log, versions: list[str], split: str, rejeu: Path, officiel: Path) -> list[str]:
    """Les scores par tuile rejoués sont-ils identiques à ceux de results/per_tile/ ? Renvoie les problèmes."""
    problemes = []
    log(f"\n== Contrôle : scores rejoués contre results/per_tile/ ({split})")
    for version in versions:
        nom = f"{version}_{split}.csv"
        a_chemin, b_chemin = rejeu / nom, officiel / nom
        if not b_chemin.exists():
            log(f"   {version:<10} pas de référence officielle ({nom}) : contrôle impossible")
            continue
        if not a_chemin.exists():
            log(f"   {version:<10} ECHEC : fichier rejoué absent")
            problemes.append(f"controle/{version}")
            continue
        a, b = lire_par_tuile(a_chemin), lire_par_tuile(b_chemin)
        if set(a) != set(b):
            log(f"   {version:<10} ECHEC : {len(set(a) ^ set(b))} tuile(s) non appariée(s)")
            problemes.append(f"controle/{version}")
            continue
        pire = 0.0
        for t in a:
            for col in COLONNES_CONTROLE:
                x, y = a[t].get(col, float("nan")), b[t].get(col, float("nan"))
                if math.isnan(x) and math.isnan(y):
                    continue
                pire = max(pire, float("inf") if math.isnan(x) != math.isnan(y) else abs(x - y))
        if pire <= TOLERANCE:
            log(f"   {version:<10} OK : scores identiques sur {len(a)} tuiles")
            continue
        paires = [(a[t]["iou"], b[t]["iou"]) for t in a
                  if not math.isnan(a[t]["iou"]) and not math.isnan(b[t]["iou"])]
        ecart_moy = abs(sum(p for p, _ in paires) / len(paires) - sum(q for _, q in paires) / len(paires)) if paires else float("inf")
        tol = TOLERANCE_REENTRAINE.get(version)
        if tol is not None and ecart_moy <= tol:
            log(f"   {version:<10} OK (réentraînée) : IoU moyen à {ecart_moy:.4f} près, tolérance {tol}")
        else:
            log(f"   {version:<10} ECHEC : écart maximal {pire:.3g} (IoU moyen à {ecart_moy:.4f} près)")
            problemes.append(f"controle/{version}")
    return problemes


def lire_config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def config_de_rejeu(cfg: dict, dossier: Path) -> Path:
    """Copie de config.yaml dont les sorties vont dans `dossier` ; renvoie son chemin."""
    cfg = dict(cfg)
    rel = dossier.relative_to(ROOT).as_posix()
    cfg["paths"] = {**cfg.get("paths", {}), "per_tile": f"{rel}/per_tile",
                    "masks": f"{rel}/masks", "journal": f"{rel}/journal.csv",
                    "figures": f"{rel}/figures"}
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / "config_run_all.yaml"
    chemin.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return chemin


class Journal:
    """Écrit tout ce qui est affiché dans results/run_all/run_all.log."""
    def __init__(self, chemin: Path):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(chemin, "w", encoding="utf-8")

    def __call__(self, texte: str = ""):
        print(texte, flush=True)
        self.f.write(texte + "\n")
        self.f.flush()


def lancer(log: Journal, titre: str, cmd: list[str], dry: bool) -> bool:
    log(f"\n== {titre}\n   $ {' '.join(cmd)}")
    if dry:
        return True
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    sortie = (p.stdout or "") + (p.stderr or "")
    for ligne in sortie.rstrip().splitlines()[-25:]:
        log("   " + ligne)
    ok = p.returncode == 0
    log(f"   -> {'OK' if ok else 'ECHEC (code ' + str(p.returncode) + ')'} en {time.perf_counter() - t0:.1f} s")
    return ok


def resume(journal: Path, sortie: Path, machine: str) -> None:
    """Tableau des lignes du journal de rejeu, en Markdown."""
    if not journal.exists():
        return
    with open(journal, encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    cols = ["version", "split", "iou_moy", "iou_mediane", "dice_mediane", "err_surface_abs_ha", "temps_median_ms"]
    def fmt(v):
        try:
            return f"{float(v):.3f}"
        except (TypeError, ValueError):
            return v or ""
    out = [f"# Résumé du rejeu ({machine})", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in lignes:
        out.append("| " + " | ".join(fmt(r.get(c, "")) if c not in ("version", "split") else r.get(c, "") for c in cols) + " |")
    sortie.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--versions", nargs="+", help="sous-ensemble de versions (défaut : toutes)")
    ap.add_argument("--final", action="store_true", help="évalue aussi test et Bolivie (après gel-v1)")
    ap.add_argument("--seulement-final", action="store_true",
                    help="n'évalue que test et Bolivie (implique --final) : passe officielle unique, avec --official")
    ap.add_argument("--masques", action="store_true", help="enregistre les masques prédits pour test et Bolivie")
    ap.add_argument("--no-timing", action="store_true", help="ne pas chronométrer (rejeu rapide des scores)")
    ap.add_argument("--skip-check", action="store_true", help="ne pas relancer scripts/00_check_env.py")
    ap.add_argument("--official", action="store_true", help="écrire dans results/ au lieu de results/run_all/")
    ap.add_argument("--dry-run", action="store_true", help="afficher les commandes sans les lancer")
    a = ap.parse_args()

    cfg = lire_config()
    dossier = ROOT / "results" if a.official else ROOT / "results" / "run_all"
    if not a.official and not a.dry_run and dossier.exists():
        shutil.rmtree(dossier)       # rejeu « de zéro » : seul results/run_all/ est effacé, jamais results/
    log = Journal(dossier / "run_all.log")
    a.final = a.final or a.seulement_final
    RUNS = construire_runs()
    runs = [r for r in RUNS if not a.versions or r[0] in a.versions]
    absents = [r[0] for r in runs if not module_pret(r[1])]
    if absents:
        log(f"ATTENTION : versions ignorées (module vide ou absent sur cette branche) : {absents}")
    runs = [r for r in runs if module_pret(r[1])]
    if not runs:
        log(f"ERREUR : aucune version parmi {[r[0] for r in RUNS]}")
        return 2
    if a.official:
        config = ROOT / "config.yaml"
    else:
        config = config_de_rejeu(cfg, dossier)
    machine = f"{platform.node()} ({platform.system()} {platform.release()}, Python {platform.python_version()})"
    log(f"run_all.py - {time.strftime('%Y-%m-%d %H:%M')} - {machine}")
    log(f"Sorties : {dossier.relative_to(ROOT)}   Versions : {[r[0] for r in runs]}   Final : {a.final}")
    sans_couleur = [r[0] for r in runs if r[0] not in (cfg.get("versions") or {})]
    if sans_couleur:
        log(f"ATTENTION : versions absentes du bloc 'versions' de config.yaml (figures) : {sans_couleur}")
    splits_utiles = ([] if a.seulement_final else ["reglage"]) + (["test", "bolivie"] if a.final else [])
    if not verifier_splits(log, cfg, splits_utiles):
        log("\nArrêt : listes ou données manquantes (rien n'a été évalué).")
        return 2

    echecs = []
    if not a.skip_check and not lancer(log, "1. Test de démarrage", [PY, "scripts/00_check_env.py"], a.dry_run):
        log("\nArrêt : l'environnement n'est pas prêt (voir README.md, étape 2).")
        return 1

    def evaluer(split: str, final: bool):
        for version, module, params in runs:
            cmd = [PY, "src/evaluate.py", "--version", version, "--module", module, "--params", params,
                   "--split", split, "--auteur", "run_all", "--config", str(config)]
            if final:
                cmd.append("--final")
                if a.masques:
                    cmd.append("--save-masks")
            if a.no_timing:
                cmd.append("--no-timing")
            if not lancer(log, f"evaluate {version} sur {split}", cmd, a.dry_run):
                echecs.append(f"{version}/{split}")

    def comparer(split: str):
        cands = [r[0] for r in runs if r[0] not in (BASELINE, "v0_tuile")]
        if BASELINE not in [r[0] for r in runs] or not cands:
            log(f"\n(comparaison sur {split} ignorée : il faut la baseline {BASELINE} et au moins une candidate)")
            return
        if any(e.endswith("/" + split) for e in echecs):
            log(f"\n(comparaison sur {split} ignorée : une évaluation a échoué)")
            return
        cmd = [PY, "src/compare.py", "--split", split, "--baseline", BASELINE, "--candidates", *cands,
               "--config", str(config)]
        if not lancer(log, f"compare sur {split} (un seul appel, Holm)", cmd, a.dry_run):
            echecs.append(f"compare/{split}")

    # La forêt aléatoire (V4) n'est pas versionnée (models/*.joblib est ignoré par Git) : on la réentraîne
    # sur train.txt si le fichier manque, avec la graine de config.yaml.
    modele = ROOT / cfg.get("paths", {}).get("models", "models") / "v4_foret.joblib"
    if "v4" in [r[0] for r in runs] and not modele.exists():
        if not lancer(log, "Entraînement de la forêt aléatoire (V4)",
                      [PY, "-m", "src.methods.v4_foret", "--train"], a.dry_run):
            echecs.append("entrainement/v4")

    if not a.seulement_final:
        evaluer("reglage", final=False)
        comparer("reglage")
        if not a.official and not a.dry_run:
            officiel = ROOT / cfg.get("paths", {}).get("per_tile", "results/per_tile")
            echecs += controler(log, [r[0] for r in runs], "reglage", dossier / "per_tile", officiel)
    if a.final:
        for split in SPLITS_FINAUX:
            evaluer(split, final=True)
        comparer("test")

    fig = ROOT / "src" / "figures.py"
    if fig.exists() and fig.stat().st_size > 0:
        for sp in [x for x in splits_utiles if x in ("reglage", "test")]:
            cmd = [PY, "src/figures.py", "--split", sp, "--baseline", BASELINE,
                   "--versions", *[r[0] for r in runs], "--config", str(config)]
            if not lancer(log, f"figures ({sp})", cmd, a.dry_run):
                echecs.append(f"figures/{sp}")
            cmd2 = [PY, "src/fig_perf_temps.py", "--split", sp, "--config", str(config),
                    "--versions", *[r[0] for r in runs]]
            if not lancer(log, f"performance/temps ({sp})", cmd2, a.dry_run):
                echecs.append(f"perf_temps/{sp}")
    else:
        log("\n== figures : src/figures.py absent ou vide, étape ignorée.")

    if not a.dry_run:
        resume(dossier / "journal.csv", dossier / "resume.md", machine)
        log(f"\nRésumé : {(dossier / 'resume.md').relative_to(ROOT)}   Journal de bord : {(dossier / 'run_all.log').relative_to(ROOT)}")
    if echecs:
        log(f"\nTERMINÉ AVEC ÉCHECS : {echecs}")
        return 1
    log("\nTERMINÉ SANS ÉCHEC.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
