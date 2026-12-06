"""Relance les versions du projet sur le lot de réglage, puis éventuellement les splits finaux.

Exemples (depuis la racine du dépôt) :
    python scripts/run_all.py --dry-run
    python scripts/run_all.py --download --no-timing
    python scripts/run_all.py --no-timing --verify-official
    python scripts/run_all.py --final --download --save-masks

Les rejeux de réglage vont dans un nouveau dossier results/reproduction/. La passe finale
nécessite gel-v1, vérifie test et Bolivie avant de toucher au split test, et écrit dans results/.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import lancer_d  # noqa: E402
from src.methods import chaine_d  # noqa: E402

PY = sys.executable
BASELINE = "v0_commun"
FINAL_SPLITS = ("test", "bolivie")
EXACT_COLUMNS = ("tp", "fp", "fn", "tn", "n_valid")
SCORE_COLUMNS = ("iou", "dice", "pred_ha", "true_ha", "bias_ha", "err_abs_ha",
                 "err_rel_pct", "pixel_area_ha")


def build_runs() -> list[tuple[str, str, str]]:
    """Reprend les paramètres NDWI/MNDWI et les variantes de D depuis leurs modules communs."""
    seuil_ndwi = float(chaine_d.charger_seuil("ndwi"))
    seuil_mndwi = float(chaine_d.charger_seuil("mndwi"))
    runs = [
        ("v0_commun", "v0", json.dumps({"seuil": seuil_ndwi})),
        ("v0_tuile", "v0", json.dumps({"seuil": "tuile"})),
    ]
    for version in lancer_d.VERSIONS:
        params = lancer_d.parametres_version(version, seuil_ndwi, seuil_mndwi, {}, {})
        runs.append((version, lancer_d.MODULES[version], json.dumps(params, sort_keys=True)))
    runs.append(("v4", "v4", "{}"))
    return runs


class Journal:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("w", encoding="utf-8")

    def __call__(self, message: str = ""):
        print(message, flush=True)
        self.file.write(message + "\n")
        self.file.flush()

    def close(self):
        self.file.close()


def log_command(log: Journal, title: str, cmd: list[str], dry_run: bool) -> bool:
    log(f"\n== {title}\n   $ {' '.join(cmd)}")
    if dry_run:
        return True
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    start = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    output = (proc.stdout or "") + (proc.stderr or "")
    for line in output.rstrip().splitlines()[-35:]:
        log("   " + line)
    log(f"   -> {'OK' if proc.returncode == 0 else f'ECHEC ({proc.returncode})'} en {time.perf_counter()-start:.1f} s")
    return proc.returncode == 0


def read_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def config_for_replay(cfg: dict, output: Path) -> Path:
    rel = output.relative_to(ROOT).as_posix()
    copy = json.loads(json.dumps(cfg))
    copy["paths"] = {**(copy.get("paths") or {}),
                     "per_tile": f"{rel}/per_tile", "masks": f"{rel}/masks",
                     "figures": f"{rel}/figures", "journal": f"{rel}/journal.csv"}
    output.mkdir(parents=True, exist_ok=True)
    path = output / "config_run_all.yaml"
    path.write_text(yaml.safe_dump(copy, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def missing_data(cfg: dict, splits: list[str]) -> dict[str, list[str]]:
    raw = ROOT / (cfg.get("paths") or {}).get("data_raw", "data/raw")
    absent = {}
    for split in splits:
        ids = lancer_d.evaluate.read_split(lancer_d.evaluate.split_file(cfg, split))
        miss = []
        for name in ids:
            tile = lancer_d.evaluate.norm_id(name)
            for folder, suffix in (("S2Hand", "S2Hand"), ("LabelHand", "LabelHand")):
                path = raw / folder / f"{tile}_{suffix}.tif"
                if not path.is_file() or path.stat().st_size == 0:
                    miss.append(str(path.relative_to(ROOT)))
        if miss:
            absent[split] = miss
    return absent


def check_final_gate(cfg: dict, log: Journal) -> bool:
    tag = (cfg.get("evaluation") or {}).get("freeze_tag", "gel-v1")
    proc = subprocess.run(["git", "tag", "--list", tag], cwd=ROOT,
                          capture_output=True, text=True)
    if proc.returncode or tag not in proc.stdout.splitlines():
        log(f"ARRÊT : le tag {tag!r} n’existe pas; aucune évaluation finale lancée.")
        return False
    expected = (cfg.get("evaluation") or {}).get("reference_machine")
    if expected and platform.node() != expected:
        log(f"ARRÊT : machine attendue {expected!r}, machine active {platform.node()!r}.")
        return False
    journal = ROOT / (cfg.get("paths") or {}).get("journal", "results/journal.csv")
    if journal.exists():
        with journal.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        done = [r.get("split", "") for r in rows if r.get("split", "") in FINAL_SPLITS]
        if done:
            log(f"ARRÊT : le journal contient déjà des résultats finaux ({sorted(set(done))}); vérifie avant toute relance.")
            return False
    return True


def verify_scores(replay: Path, official: Path, version: str, log: Journal) -> bool:
    if not official.is_file():
        log(f"ERREUR : référence absente pour {version} : {official.relative_to(ROOT)}")
        return False
    try:
        def load(path):
            with path.open(encoding="utf-8-sig", newline="") as f:
                return {r["tile_id"]: r for r in csv.DictReader(f)}
        new, ref = load(replay), load(official)
    except (OSError, KeyError, csv.Error) as exc:
        log(f"ERREUR : lecture CSV {version} : {exc}")
        return False
    if new.keys() != ref.keys():
        log(f"ERREUR : les tuiles diffèrent pour {version}.")
        return False
    for tile, nr in new.items():
        rr = ref[tile]
        for col in EXACT_COLUMNS:
            if nr.get(col, "") != rr.get(col, ""):
                log(f"ÉCART {version}/{tile}/{col} : {nr.get(col)} vs {rr.get(col)}")
                return False
        for col in SCORE_COLUMNS:
            try:
                a, b = float(nr.get(col, "")), float(rr.get(col, ""))
            except (TypeError, ValueError):
                if nr.get(col, "") != rr.get(col, ""):
                    log(f"ÉCART {version}/{tile}/{col} : {nr.get(col)} vs {rr.get(col)}")
                    return False
                continue
            if math.isnan(a) and math.isnan(b):
                continue
            if not math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6):
                log(f"ÉCART {version}/{tile}/{col} : {a} vs {b}")
                return False
    log(f"Scores identiques à la référence pour {version} (temps ignoré).")
    return True


def summarize(journal: Path, output: Path, machine: str):
    if not journal.is_file():
        return
    with journal.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cols = ("version", "split", "iou_moy", "iou_mediane", "dice_mediane",
            "err_surface_abs_ha", "temps_median_ms")
    lines = [f"# Résumé du rejeu ({machine})", "", "| " + " | ".join(cols) + " |",
             "|" + "---|" * len(cols)]
    for row in rows:
        values = []
        for col in cols:
            value = row.get(col, "")
            if col not in ("version", "split"):
                try:
                    value = f"{float(value):.3f}"
                except (TypeError, ValueError):
                    pass
            values.append(value)
        lines.append("| " + " | ".join(values) + " |")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    cfg = read_config(ROOT / "config.yaml")
    all_runs = build_runs()
    names = [r[0] for r in all_runs]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--versions", nargs="+", choices=names)
    parser.add_argument("--final", "--with-test", dest="final", action="store_true",
                        help="évalue test puis Bolivie une seule fois, après le tag gel-v1")
    parser.add_argument("--download", action="store_true", help="télécharge les tuiles manquantes des splits concernés")
    parser.add_argument("--save-masks", action="store_true", help="enregistre les masques prédits (forcé avec --final)")
    parser.add_argument("--no-timing", action="store_true", help="saute les répétitions de chronométrage")
    parser.add_argument("--skip-check", action="store_true", help="saute scripts/00_check_env.py")
    parser.add_argument("--verify-official", action="store_true", help="compare les scores du réglage aux CSV officiels")
    parser.add_argument("--dry-run", action="store_true", help="affiche les commandes sans les exécuter")
    args = parser.parse_args(argv)
    selected = set(args.versions or names)
    if args.final and (selected != set(names) or args.verify_official):
        print("ERREUR : --final exige toutes les versions et ne s’utilise pas avec --verify-official.")
        return 2
    if args.verify_official and selected != set(names):
        print("ERREUR : --verify-official exige toutes les versions de la comparaison commune.")
        return 2
    runs = [r for r in all_runs if r[0] in selected]

    stamp = time.strftime("%Y%m%d_%H%M%S")
    if args.final:
        output = ROOT / "results"
        cfg_path = ROOT / "config.yaml"
        log_path = ROOT / "results" / "reproduction" / f"final_{stamp}.log"
        summary_path = ROOT / "results" / "reproduction" / f"final_{stamp}_resume.md"
        splits = list(FINAL_SPLITS)
    else:
        output = ROOT / "results" / "reproduction" / f"reglage_{stamp}"
        output.mkdir(parents=True, exist_ok=False)
        cfg_path = config_for_replay(cfg, output)
        log_path, summary_path = output / "run_all.log", output / "resume.md"
        splits = ["reglage"]
        if not (ROOT / (cfg.get("paths") or {}).get("models", "models") / "v4_foret.joblib").exists():
            splits.insert(0, "train")

    log = Journal(log_path)
    try:
        machine = f"{platform.node()} ({platform.system()} {platform.release()}, Python {platform.python_version()})"
        log(f"run_all.py — {time.strftime('%Y-%m-%d %H:%M')} — {machine}")
        log(f"Sortie : {output.relative_to(ROOT)} ; versions : {[r[0] for r in runs]}")
        if args.final and not check_final_gate(cfg, log):
            return 1
        if not args.skip_check and not log_command(log, "Test de démarrage", [PY, "scripts/00_check_env.py"], args.dry_run):
            return 1
        if args.download:
            for split in splits:
                list_path = lancer_d.evaluate.split_file(cfg, split)
                if not log_command(log, f"Téléchargement {split}",
                                   [PY, "scripts/download_data.py", str(list_path)], args.dry_run):
                    return 2
        if not args.dry_run:
            missing = missing_data(cfg, splits)
            if missing:
                examples = {k: v[:3] for k, v in missing.items()}
                log(f"ARRÊT : données manquantes : {examples}")
                return 2
        if args.final and not args.dry_run:
            # Recheck after optional download, before the first one-time test evaluation.
            if not check_final_gate(cfg, log):
                return 1

        if "v4" in selected and not (ROOT / (cfg.get("paths") or {}).get("models", "models") / "v4_foret.joblib").exists():
            if not log_command(log, "Entraînement V4 sur train", [PY, "-m", "src.methods.v4_foret", "--train"], args.dry_run):
                return 1

        errors = []
        def evaluate_split(split: str, is_final: bool):
            for version, module, params in runs:
                cmd = [PY, "src/evaluate.py", "--version", version, "--module", module,
                       "--params", params, "--split", split, "--auteur", "run_all", "--config", str(cfg_path)]
                if is_final:
                    cmd.extend(("--final", "--save-masks"))
                elif args.save_masks:
                    cmd.append("--save-masks")
                if args.no_timing:
                    cmd.append("--no-timing")
                if not log_command(log, f"Évaluation {version}/{split}", cmd, args.dry_run):
                    errors.append(f"{version}/{split}")

        def compare_split(split: str):
            candidates = [r[0] for r in runs if r[0] not in (BASELINE, "v0_tuile")]
            if not candidates or BASELINE not in [r[0] for r in runs]:
                log("ERREUR : la baseline commune et des candidates sont requises pour comparer.")
                errors.append(f"compare/{split}")
                return
            if any(e.endswith("/" + split) for e in errors):
                return
            cmd = [PY, "src/compare.py", "--split", split, "--baseline", BASELINE,
                   "--candidates", *candidates, "--config", str(cfg_path)]
            if not log_command(log, f"Comparaison {split} (Holm)", cmd, args.dry_run):
                errors.append(f"compare/{split}")

        if args.final:
            evaluate_split("test", True)
            compare_split("test")
            if not errors:
                evaluate_split("bolivie", True)
        else:
            evaluate_split("reglage", False)
            compare_split("reglage")
            if args.verify_official and not args.dry_run and not errors:
                refdir = ROOT / (cfg.get("paths") or {}).get("per_tile", "results/per_tile")
                repdir = output / "per_tile"
                for version, _, _ in runs:
                    if not verify_scores(repdir / f"{version}_reglage.csv",
                                         refdir / f"{version}_reglage.csv", version, log):
                        errors.append(f"verify/{version}")
                        break
        if not args.dry_run:
            journal = ROOT / (cfg.get("paths") or {}).get("journal", "results/journal.csv") if args.final else output / "journal.csv"
            summarize(journal, summary_path, machine)
        if errors:
            log(f"TERMINÉ AVEC ÉCHECS : {errors}")
            return 1
        log("TERMINÉ SANS ÉCHEC.")
        return 0
    finally:
        log.close()


if __name__ == "__main__":
    raise SystemExit(main())
