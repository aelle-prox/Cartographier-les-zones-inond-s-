"""
evaluate.py — Applique UNE version à UN split, écrit les scores par tuile et
AJOUTE une ligne au journal d'expériences.

    python src/evaluate.py --version v0 --split reglage
    python src/evaluate.py --version v0_tuile --module v0 --params '{"seuil": "tuile"}' --split reglage
    python src/evaluate.py --version v1 --split test --final        # seulement après le gel
    python src/evaluate.py --version v0 --dev                       # test rapide sur data/dev_sample, n'écrit rien
    python src/evaluate.py --self-test

CE QUE FAIT LE SCRIPT
---------------------
1. Lit config.yaml, la liste des tuiles du split et l'aire de pixel de chaque tuile
   (data/aires_pixel.csv : aucune valeur par défaut, une tuile sans aire = erreur).
2. Charge la méthode : src/methods/<module>_*.py, fonction `segment(bands, **params)`
   qui reçoit les bandes (13, H, W) et renvoie un masque (H, W) de 0/1.
3. Passe d'évaluation (c'est aussi l'« exécution à vide » du chronométrage).
4. Chronométrage : N répétitions de segment() seule, lecture disque exclue ; temps d'une
   tuile = médiane des répétitions ; temps_median_ms = médiane de ces temps sur les tuiles.
5. Écrit results/per_tile/<version>_<split>.csv (fichier régénéré à chaque exécution).
6. AJOUTE une ligne à results/journal.csv : jamais d'écrasement, jamais de réécriture.

SPLITS PROTÉGÉS (test, Bolivie)
-------------------------------
Évalués UNE SEULE FOIS, après le gel : il faut --final, le tag Git de gel doit exister
(config : freeze_tag, par défaut gel-v1), et la paire (version, split) ne doit pas déjà
figurer dans le journal. Même --dry-run est refusé : regarder les scores, c'est déjà s'en servir.
Un lot non protégé (--tiles-file, --dev) est refusé s'il contient UNE seule tuile d'un split protégé.

COLONNES DU JOURNAL (celles du document du prof)
------------------------------------------------
iou_moy, iou_mediane, iou_iqr, iou_globale, dice_moy, dice_mediane : voir PROTOCOLE.md.
err_surface_abs_ha, err_surface_rel_pct, biais_ha : MÉDIANES par tuile (valeur de référence).
La moyenne, le nombre de tuiles, de tuiles sans eau et de fausses alertes sur tuiles sans
eau sont ajoutés automatiquement à la fin de `commentaire`.

INTERFACE ATTENDUE (adaptée à io_tiles.py et au config.yaml du groupe)
 - src/io_tiles.py : charger_tuile(tile_id, racine=...) -> {"id", "bands" (13, H, W), "truth" (H, W)}.
   Seules les `bands` sont données à la méthode : elle ne voit JAMAIS la vérité terrain.
 - src/methods/<version>_*.py : fonction `segment(bands, **params)` -> masque (H, W) de 0/1.
 - config.yaml : paths.*, splits.*, seed, n_threads, data.nodata_value (null -> -1) et,
   facultatifs, evaluation.{timing_repeats, freeze_tag, protected_splits, reference_machine}.
   Le nom de la fonction de chargement et celui de `segment` sont des constantes en haut du fichier.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import importlib.util
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _preset_threads() -> None:
    """Fixe le nombre de threads (config.yaml : threads) AVANT d'importer numpy, pour que
    toutes les versions soient chronométrées avec les mêmes réglages. Sans effet si numpy
    est déjà importé (ex. appel depuis un autre script)."""
    try:
        import yaml

        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
        n = cfg.get("n_threads") or cfg.get("threads")
        if n:
            for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
                os.environ.setdefault(var, str(int(n)))
    except Exception:  # noqa: BLE001 — config absente ou illisible : on continue
        pass


_preset_threads()

import numpy as np  # noqa: E402

from src import metrics  # noqa: E402

JOURNAL_COLUMNS = [
    "date", "auteur", "version", "split", "hypothese", "parametres",
    "iou_moy", "iou_mediane", "iou_iqr", "iou_globale",
    "dice_moy", "dice_mediane", "err_surface_abs_ha", "err_surface_rel_pct", "biais_ha",
    "temps_median_ms", "machine", "commit", "verdict", "commentaire",
]
PER_TILE_COLUMNS = [
    "tile_id", "time_ms", "iou", "dice", "pred_ha", "true_ha", "bias_ha",
    "err_abs_ha", "err_rel_pct", "pixel_area_ha", "tp", "fp", "fn", "tn", "n_valid",
]
METHOD_FUNCTION = "segment"
LOADER_FUNCTION = "charger_tuile"   # dans src/io_tiles.py
DEFAULT_PROTECTED = ("test", "bolivie", "bolivia")
DEFAULT_FREEZE_TAG = "gel-v1"
# Aire d'un pixel plausible en ha (≈ 0,0076 à 0,0099 aux latitudes du jeu de données).
# Hors de cette plage, c'est presque sûrement une erreur d'unité (m², degrés...).
AREA_MIN, AREA_MAX = 0.004, 0.01001


class EvaluationError(Exception):
    """Erreur attendue (donnée manquante, règle du protocole) : message lisible, pas de trace."""


# ---------------------------------------------------------------------------
# Configuration, listes de tuiles, aires
# ---------------------------------------------------------------------------
def load_config(path=None) -> dict:
    import yaml

    p = Path(path) if path else ROOT / "config.yaml"
    if not p.exists():
        raise EvaluationError(f"config.yaml introuvable : {p}")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def cfg_path(cfg: dict, key: str, default: str) -> Path:
    """Chemin lu dans config['paths'][key] (relatif à la racine du dépôt)."""
    return ROOT / (cfg.get("paths") or {}).get(key, default)


def eval_cfg(cfg: dict, key: str, default=None):
    """Valeur de config.yaml : bloc `evaluation` d'abord, racine du fichier en repli."""
    return (cfg.get("evaluation") or {}).get(key, cfg.get(key, default))


def split_file(cfg: dict, split: str) -> Path:
    """Liste de tuiles d'un split : bloc `splits` de config.yaml, sinon <paths.splits>/<split>.txt."""
    declared = (cfg.get("splits") or {}).get(split)
    return ROOT / declared if declared else cfg_path(cfg, "splits", "data/splits") / f"{split}.txt"


def nodata_value(cfg: dict) -> int:
    """Valeur des pixels sans donnée : data.nodata_value, ou -1 (documentation de Sen1Floods11) si null."""
    v = (cfg.get("data") or {}).get("nodata_value")
    return metrics.NODATA_VALUE if v is None else int(v)


def norm_id(tile_id) -> str:
    """Identifiant normalisé (sans dossier ni extension) pour apparier listes et tableaux."""
    return Path(str(tile_id).strip()).stem


def read_split(path: Path) -> list[str]:
    if not path.exists():
        raise EvaluationError(f"liste de tuiles introuvable : {path}")
    ids = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    ids = [i for i in ids if i and not i.startswith("#")]
    if not ids:
        raise EvaluationError(f"liste de tuiles vide : {path}")
    if len({norm_id(i) for i in ids}) != len(ids):
        raise EvaluationError(f"identifiants en double dans {path}")
    return ids


_ID_COLS = ("tile_id", "tuile", "tile", "id", "nom", "name", "fichier", "file")
_AREA_COLS = ("pixel_area_ha", "aire_pixel_ha", "aire_ha", "aire", "area_ha", "area",
              "surface_pixel_ha")


def load_pixel_areas(path: Path) -> dict:
    """Lit data/aires_pixel.csv -> {id_normalisé: aire en ha}.

    Tolère , ; ou tabulation comme séparateur, la virgule décimale, et plusieurs noms
    de colonnes usuels (une colonne latitude est ignorée). Refuse les valeurs hors de la
    plage plausible : c'est le filet contre une aire donnée en m² au lieu de ha.
    """
    if not path.exists():
        raise EvaluationError(f"tableau des aires introuvable : {path}")
    text = path.read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    id_col = next((h for h in header if h in _ID_COLS), None)
    area_col = next((h for h in header if h in _AREA_COLS), None)
    if id_col is None or area_col is None:
        raise EvaluationError(
            f"colonnes non reconnues dans {path.name} : {header}. "
            f"Attendu : une colonne parmi {_ID_COLS} et une parmi {_AREA_COLS}.")
    areas = {}
    for raw in reader:
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        try:
            value = float(row[area_col].replace(",", "."))
        except ValueError:
            raise EvaluationError(f"aire illisible pour la tuile {row[id_col]!r} : {row[area_col]!r}")
        if not (AREA_MIN <= value <= AREA_MAX):
            raise EvaluationError(
                f"aire hors plage pour {row[id_col]!r} : {value} (attendu {AREA_MIN}–{AREA_MAX} ha ; "
                f"unité en m² ou en degrés ?)")
        areas[norm_id(row[id_col])] = value
    if not areas:
        raise EvaluationError(f"aucune ligne dans {path}")
    return areas


# ---------------------------------------------------------------------------
# Méthode et chargement des tuiles
# ---------------------------------------------------------------------------
def load_method(module: str, methods_dir: Path):
    """Charge src/methods/<module>_*.py (ou <module>.py) et renvoie sa fonction segment."""
    found = sorted(p for p in methods_dir.glob("*.py")
                   if p.stem == module or p.stem.startswith(module + "_"))
    if len(found) != 1:
        raise EvaluationError(
            f"module '{module}' : {len(found)} fichier(s) trouvé(s) dans {methods_dir} "
            f"({[p.name for p in found]}). Utiliser --module pour désigner le bon.")
    spec = importlib.util.spec_from_file_location(f"methods_{found[0].stem}", found[0])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, METHOD_FUNCTION):
        raise EvaluationError(f"{found[0].name} n'expose pas de fonction '{METHOD_FUNCTION}'")
    return getattr(mod, METHOD_FUNCTION)


def default_loader(cfg: dict, root: Path | None = None):
    """Adapte src/io_tiles.py au contrat attendu : load(tile_id) -> (bands, truth).
    Seules les bandes seront données à la méthode ; la vérité sert uniquement aux métriques.
    `root` : dossier de données (par défaut paths.data_raw ; --dev utilise paths.dev_sample)."""
    try:
        io_tiles = importlib.import_module("src.io_tiles")
    except ImportError as exc:
        raise EvaluationError(f"src/io_tiles.py introuvable ou en erreur : {exc}")
    if not hasattr(io_tiles, LOADER_FUNCTION):
        raise EvaluationError(f"src/io_tiles.py n'expose pas {LOADER_FUNCTION}(tile_id, racine=...)")
    racine = root or cfg_path(cfg, "data_raw", "data/raw")

    def load(tile_id):
        try:
            tile = getattr(io_tiles, LOADER_FUNCTION)(tile_id, racine=racine)
        except OSError as exc:     # fichier absent ou illisible (rasterio.errors.RasterioIOError en fait partie)
            raise EvaluationError(
                f"tuile '{tile_id}' illisible dans {racine} : {exc}. Les données sont-elles présentes "
                f"(data/raw est vide tant que A n'a pas partagé une copie) ? "
                f"Pour tester sans elles : --dev (utilise data/dev_sample).")
        return tile["bands"], tile["truth"]

    return load


def discover_tiles(root: Path) -> list[str]:
    """Liste les tuiles d'un dossier de données (structure : S2Hand/<id>_S2Hand.tif)."""
    suffix = "_S2Hand.tif"
    ids = sorted(p.name[:-len(suffix)] for p in (root / "S2Hand").glob(f"*{suffix}"))
    if not ids:
        raise EvaluationError(f"aucune tuile trouvée dans {root / 'S2Hand'} (structure attendue : "
                              f"S2Hand/<id>{suffix}). Dossier vide ou mal rempli ?")
    return ids


# ---------------------------------------------------------------------------
# Évaluation et chronométrage
# ---------------------------------------------------------------------------
def evaluate_tiles(tile_ids, load, segment, areas: dict, params: dict, *,
                   nodata: int = metrics.NODATA_VALUE, mask_dir: Path | None = None) -> list[dict]:
    """Passe d'évaluation : une ligne de métriques par tuile.
    Si mask_dir est donné, le masque prédit de chaque tuile y est enregistré (.npz compressé)."""
    rows = []
    if mask_dir is not None:
        mask_dir.mkdir(parents=True, exist_ok=True)
    for i, tid in enumerate(tile_ids, 1):
        bands, truth = load(tid)
        pred = np.asarray(segment(bands, **params))
        truth = np.asarray(truth)
        if pred.shape != truth.shape:
            raise EvaluationError(f"tuile {tid} : masque prédit {pred.shape} ≠ référence {truth.shape}")
        if pred.dtype.kind == "f" and np.isnan(pred).any():
            raise EvaluationError(f"tuile {tid} : le masque prédit contient des NaN")
        row = metrics.evaluate_tile(pred, truth, pixel_area_ha=areas[norm_id(tid)], nodata=nodata)
        row["tile_id"] = tid
        rows.append(row)
        if mask_dir is not None:
            np.savez_compressed(mask_dir / f"{norm_id(tid)}.npz", mask=(pred > 0).astype(np.uint8))
        if i % 20 == 0 or i == len(tile_ids):
            print(f"  évaluation : {i}/{len(tile_ids)} tuiles", flush=True)
    return rows


def time_tiles(tile_ids, load, segment, params: dict, repeats: int) -> np.ndarray:
    """Temps (ms) de segment() seule, par tuile : médiane de `repeats` répétitions.
    La lecture disque n'est pas chronométrée ; l'exécution à vide est la passe d'évaluation."""
    t = np.empty((repeats, len(tile_ids)))
    for r in range(repeats):
        for i, tid in enumerate(tile_ids):
            bands, _ = load(tid)
            t0 = time.perf_counter()
            segment(bands, **params)
            t[r, i] = (time.perf_counter() - t0) * 1000.0
        print(f"  chronométrage : répétition {r + 1}/{repeats}", flush=True)
    return np.median(t, axis=0)


# ---------------------------------------------------------------------------
# Écriture : per_tile et journal (jamais d'écrasement du journal)
# ---------------------------------------------------------------------------
def _fmt(x) -> str:
    if isinstance(x, float):
        return "" if math.isnan(x) else f"{x:.8f}"
    return "" if x is None else str(x)


def write_per_tile(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, PER_TILE_COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt(r.get(k)) for k in PER_TILE_COLUMNS})


def append_journal(path: Path, row: dict) -> None:
    """Ajoute UNE ligne à la fin du journal. Les lignes existantes ne sont jamais réécrites.
    Refuse d'écrire si l'en-tête n'est pas exactement celui du document du prof."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size == 0:
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, JOURNAL_COLUMNS, lineterminator="\n").writeheader()
    else:
        with open(path, "r", encoding="utf-8", newline="") as f:
            header = next(csv.reader(f), [])
        if header != JOURNAL_COLUMNS:
            raise EvaluationError(
                f"{path} n'a pas les colonnes attendues (rien n'a été écrit). "
                f"Attendu : {JOURNAL_COLUMNS} ; trouvé : {header}")
    with open(path, "rb") as f:                      # si la dernière ligne n'a pas de retour à la ligne
        f.seek(-1, os.SEEK_END)
        needs_newline = f.read(1) not in (b"\n", b"\r")
    with open(path, "a", encoding="utf-8", newline="") as f:
        if needs_newline:
            f.write("\n")
        csv.DictWriter(f, JOURNAL_COLUMNS, lineterminator="\n").writerow(
            {k: _fmt(row.get(k, "")) for k in JOURNAL_COLUMNS})


def journal_has(path: Path, version: str, split: str) -> bool:
    if not path.exists():
        return False
    with open(path, "r", encoding="utf-8", newline="") as f:
        return any(r.get("version") == version and r.get("split") == split
                   for r in csv.DictReader(f))


# ---------------------------------------------------------------------------
# Git, machine, règle des splits protégés
# ---------------------------------------------------------------------------
def _git(args: list[str]):
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=15)
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def git_commit_label() -> str:
    """Hash court du commit courant ; suffixe -dirty si des fichiers sont modifiés
    (la ligne n'est alors pas reproductible à partir du hash seul)."""
    h = _git(["rev-parse", "--short", "HEAD"])
    if not h:
        return "inconnu"
    return h + ("-dirty" if _git(["status", "--porcelain"]) else "")


def git_tag_exists(tag: str):
    """True / False, ou None si Git est inutilisable."""
    out = _git(["tag", "--list", tag])
    return None if out is None else out == tag


def machine_id() -> str:
    """'colab' sur Google Colab (nom d'hôte instable), sinon le nom d'hôte."""
    if "COLAB_RELEASE_TAG" in os.environ or "COLAB_GPU" in os.environ:
        return "colab"
    return platform.node()


def _cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for ligne in f:
                if ligne.startswith("model name"):
                    return ligne.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def machine_label(cfg: dict) -> str:
    threads = cfg.get("n_threads") or cfg.get("threads") or os.cpu_count()
    parts = [machine_id(), f"{platform.system()} {platform.release()}",
             _cpu_model(), f"{threads} threads"]
    try:
        import psutil

        parts.append(f"{psutil.virtual_memory().total / 1e9:.0f} Go RAM")
    except ImportError:
        pass
    return " | ".join(parts)


def check_split_allowed(split: str, version: str, *, protected, final: bool,
                        journal_path: Path, freeze_tag: str, tag_exists=git_tag_exists) -> None:
    """Applique la règle « test et Bolivie : une seule fois, après le gel »."""
    if split not in protected:
        return
    if not final:
        raise EvaluationError(
            f"le split '{split}' est protégé : évalué une seule fois, après le gel des méthodes. "
            f"Relancer avec --final si c'est bien le moment (même --dry-run est refusé).")
    exists = tag_exists(freeze_tag)
    if exists is False:
        raise EvaluationError(f"le tag Git '{freeze_tag}' n'existe pas : les méthodes ne sont pas gelées.")
    if exists is None:
        print(f"ATTENTION : Git inutilisable, le tag '{freeze_tag}' n'a pas pu être vérifié.")
    if journal_has(journal_path, version, split):
        raise EvaluationError(
            f"'{version}' a déjà été évaluée sur '{split}' (voir le journal) : une seule fois. "
            f"Toute reprise exige l'accord de tout le groupe, à consigner dans PROTOCOLE.md.")


def check_no_protected_tiles(tile_ids, cfg: dict, protected, split: str) -> None:
    """Un lot qui n'est PAS un split protégé ne doit contenir aucune tuile de ceux-ci.
    Ferme le contournement par --tiles-file (ou un dev_sample qui piocherait dans le test)."""
    if split in protected:
        return
    mine = {norm_id(t) for t in tile_ids}
    for name in protected:
        path = split_file(cfg, name)
        if not path.exists():
            continue
        overlap = mine & {norm_id(t) for t in read_split(path)}
        if overlap:
            raise EvaluationError(
                f"{len(overlap)} tuile(s) du split protégé '{name}' dans ce lot (ex. {sorted(overlap)[:3]}) : "
                f"refusé avant le gel. Utiliser --split {name} --final au moment prévu.")


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Évalue une version sur un split et alimente le journal.")
    p.add_argument("--version", help="nom de la version (ex. v0_commun, v0_tuile, v1)")
    p.add_argument("--split", default="reglage", help="reglage (défaut), train, test, bolivie ou autre nom de liste")
    p.add_argument("--module", help="module de méthode si différent de --version (variantes)")
    p.add_argument("--params", default="{}", help="paramètres JSON passés à segment(), ex. '{\"seuil\": 0.1}'")
    p.add_argument("--tiles-file", help="liste de tuiles à utiliser à la place de data/splits/<split>.txt")
    p.add_argument("--repeats", type=int, help="répétitions de chronométrage (défaut : config timing_repeats, sinon 5)")
    p.add_argument("--no-timing", action="store_true", help="ne pas chronométrer (temps_median_ms vide)")
    p.add_argument("--auteur", default="")
    p.add_argument("--hypothese", default="")
    p.add_argument("--verdict", default="", help="confirmée / infirmée / non conclue")
    p.add_argument("--commentaire", default="")
    p.add_argument("--save-masks", action="store_true", help="enregistre les masques prédits dans paths.masks")
    p.add_argument("--dev", action="store_true",
                   help="test rapide sur paths.dev_sample : toutes ses tuiles, n'écrit RIEN, sans chronométrage sauf --repeats")
    p.add_argument("--final", action="store_true", help="requis pour test et Bolivie, après le gel")
    p.add_argument("--dry-run", action="store_true", help="calcule et affiche, n'écrit rien")
    p.add_argument("--config", help="chemin d'un autre config.yaml")
    p.add_argument("--self-test", action="store_true")
    return p.parse_args(argv)


def main(argv=None, *, loader=None) -> int:
    a = parse_args(argv)
    if a.self_test:
        run_self_test()
        print("evaluate.py : auto-test OK")
        return 0
    if not a.version:
        print("ERREUR : --version est obligatoire")
        return 2
    try:
        return _run(a, loader)
    except EvaluationError as exc:
        print(f"ERREUR : {exc}")
        return 2


def _run(a, loader) -> int:
    cfg = load_config(a.config)
    if a.dev:                                   # test rapide : jamais d'écriture
        a.dry_run, a.split = True, "dev"
    journal_path = cfg_path(cfg, "journal", "results/journal.csv")
    per_tile_path = cfg_path(cfg, "per_tile", "results/per_tile") / f"{a.version}_{a.split}.csv"
    mask_dir = cfg_path(cfg, "masks", "results/masks") / f"{a.version}_{a.split}" if a.save_masks else None
    protected = tuple(eval_cfg(cfg, "protected_splits") or DEFAULT_PROTECTED)
    try:
        params = json.loads(a.params)
        assert isinstance(params, dict)
    except (ValueError, AssertionError):
        raise EvaluationError(f"--params doit être un objet JSON : {a.params!r}")

    check_split_allowed(a.split, a.version, protected=protected, final=a.final,
                        journal_path=journal_path, freeze_tag=eval_cfg(cfg, "freeze_tag", DEFAULT_FREEZE_TAG))

    data_root = cfg_path(cfg, "dev_sample", "data/dev_sample") if a.dev else cfg_path(cfg, "data_raw", "data/raw")
    if a.tiles_file:
        tile_ids = read_split(Path(a.tiles_file))
    elif a.dev:
        tile_ids = discover_tiles(data_root)
    else:
        tile_ids = read_split(split_file(cfg, a.split))
    check_no_protected_tiles(tile_ids, cfg, protected, a.split)
    areas = load_pixel_areas(cfg_path(cfg, "areas", "data/aires_pixel.csv"))
    sans_aire = [t for t in tile_ids if norm_id(t) not in areas]
    if sans_aire:
        raise EvaluationError(f"{len(sans_aire)} tuile(s) sans aire de pixel, ex. {sans_aire[:5]}")
    segment = load_method(a.module or a.version, cfg_path(cfg, "methods", "src/methods"))
    load = loader or default_loader(cfg, data_root)

    print(f"Version {a.version} sur '{a.split}' : {len(tile_ids)} tuiles")
    rows = evaluate_tiles(tile_ids, load, segment, areas, params,
                          nodata=nodata_value(cfg), mask_dir=mask_dir)
    summary = metrics.summarize_tiles(rows)

    default_repeats = 0 if a.dev else int(eval_cfg(cfg, "timing_repeats", 5))
    repeats = 0 if a.no_timing else (a.repeats if a.repeats is not None else default_repeats)
    temps = float("nan")
    if repeats > 0:
        ref = eval_cfg(cfg, "reference_machine")
        if not ref:
            print("ATTENTION : aucune machine de référence désignée (config : evaluation.reference_machine) : "
                  "temps non comparables entre machines.")
        elif ref != machine_id():
            print(f"ATTENTION : cette machine n'est pas la machine de référence ('{ref}') : "
                  "temps non comparables.")
        per_tile_ms = time_tiles(tile_ids, load, segment, params, repeats)
        for r, ms in zip(rows, per_tile_ms):
            r["time_ms"] = float(ms)
        temps = float(np.median(per_tile_ms))

    auto = (f"[auto n={summary['n_tuiles']} iou_defini={summary['n_tuiles_iou_defini']} "
            f"sans_eau={summary['n_tuiles_sans_eau']} "
            f"fausses_alertes_sans_eau={summary['n_fausses_alertes_sans_eau']} "
            f"err_abs_ha_moy={summary['err_surface_abs_ha']:.4f}]")
    journal_row = {
        "date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "auteur": a.auteur,
        "version": a.version, "split": a.split, "hypothese": a.hypothese,
        "parametres": json.dumps(params, sort_keys=True, ensure_ascii=False),
        "iou_moy": summary["iou_moy"], "iou_mediane": summary["iou_mediane"],
        "iou_iqr": summary["iou_iqr"], "iou_globale": summary["iou_globale"],
        "dice_moy": summary["dice_moy"], "dice_mediane": summary["dice_mediane"],
        "err_surface_abs_ha": summary["err_surface_abs_ha_mediane"],
        "err_surface_rel_pct": summary["err_surface_rel_pct_mediane"],
        "biais_ha": summary["biais_ha_mediane"], "temps_median_ms": temps,
        "machine": machine_label(cfg), "commit": git_commit_label(), "verdict": a.verdict,
        "commentaire": (a.commentaire + " " if a.commentaire else "") + auto,
    }
    print("Résultat :", {k: (round(v, 4) if isinstance(v, float) else v)
                         for k, v in journal_row.items() if k.startswith(("iou", "dice", "err", "biais", "temps"))})
    if a.dry_run:
        print("--dry-run : rien n'a été écrit.")
        return 0
    if per_tile_path.exists():
        print(f"Note : {per_tile_path} est remplacé (fichier régénérable ; le journal, lui, n'est jamais réécrit).")
    write_per_tile(per_tile_path, rows)
    append_journal(journal_path, journal_row)
    print(f"Écrit : {per_tile_path}" + (f"\nMasques : {mask_dir}" if mask_dir else "")
          + f"\nLigne ajoutée à : {journal_path}")
    return 0


# ---------------------------------------------------------------------------
# Auto-test de bout en bout sur des tuiles fictives
# ---------------------------------------------------------------------------
def run_self_test() -> None:
    """Lève une AssertionError si une étape est fausse (aucune donnée réelle nécessaire)."""
    import contextlib
    import io
    import types

    def silent(fn, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            return fn(*args, **kwargs), buf.getvalue()

    # --- tuiles fictives 8x8 : bandes = 0,9 sur l'eau, 0,1 ailleurs ; le masque est bands > 0,5 ---
    def make(water, flip=0, fa=0):
        truth = np.zeros((8, 8), dtype=np.int16)
        truth[0, :] = -1                                   # une ligne sans donnée
        if water:
            truth[2:6, 2:6] = 1                            # 16 pixels d'eau
        bands = np.where(truth == 1, 0.9, 0.1).astype(np.float32)
        if flip:
            bands[2:4, 2:4] = 0.1                          # 4 pixels d'eau ratés (FN)
        if fa:
            bands[6, 1:1 + fa] = 0.9                       # fausses alertes (FP)
        return bands, truth

    data = {"a": make(True), "c": make(True, flip=1), "fa": make(False, fa=3), "vide": make(False),
            "t": make(True)}
    areas_vals = {"a": 0.0077, "c": 0.0077, "fa": 0.0090, "vide": 0.0090, "t": 0.0080}
    loader = lambda tid: data[tid]  # noqa: E731

    # --- helpers de configuration ---
    assert nodata_value({}) == -1 and nodata_value({"data": {"nodata_value": None}}) == -1
    assert nodata_value({"data": {"nodata_value": 5}}) == 5
    assert eval_cfg({"evaluation": {"x": 1}, "x": 2}, "x") == 1 and eval_cfg({"x": 2}, "x") == 2
    assert eval_cfg({}, "x", "défaut") == "défaut"
    assert split_file({"splits": {"t": "a/b.txt"}}, "t") == ROOT / "a/b.txt"
    assert split_file({"paths": {"splits": "s"}}, "reglage") == ROOT / "s" / "reglage.txt"
    assert "1 threads" in machine_label({"n_threads": 1})

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # --- projet fictif avec la MÊME structure de config.yaml que le groupe ---
        (tmp / "splits").mkdir()
        (tmp / "splits" / "reglage.txt").write_text("# commentaire\na\nc\nfa\nvide\n", encoding="utf-8")
        (tmp / "splits" / "test.txt").write_text("t\n", encoding="utf-8")
        (tmp / "aires.csv").write_text(
            "tuile;latitude;aire_ha\n" + "".join(f"{k};12,5;{str(v).replace('.', ',')}\n"
                                                  for k, v in areas_vals.items()), encoding="utf-8")
        (tmp / "methods").mkdir()
        (tmp / "methods" / "v0_seuil.py").write_text(
            "def segment(bands, seuil=0.5):\n    return bands > seuil\n", encoding="utf-8")
        cfg_file = tmp / "config.yaml"
        cfg_file.write_text(
            "seed: 7\nn_threads: 1\n"
            f"paths:\n  data_raw: '{tmp / 'raw'}'\n  dev_sample: '{tmp / 'dev'}'\n  splits: '{tmp / 'splits'}'\n"
            f"  methods: '{tmp / 'methods'}'\n  areas: '{tmp / 'aires.csv'}'\n"
            f"  per_tile: '{tmp / 'pt'}'\n  masks: '{tmp / 'mk'}'\n  journal: '{tmp / 'j' / 'journal.csv'}'\n"
            f"splits:\n  reglage: '{tmp / 'splits' / 'reglage.txt'}'\n"
            "data:\n  nodata_value: null\n"
            "evaluation:\n  timing_repeats: 2\n  freeze_tag: gel-test\n", encoding="utf-8")

        # --- chargeur : adapte charger_tuile (dict) au contrat (bands, truth), sans exposer la vérité à la méthode ---
        seen = {}
        fake = types.ModuleType("src.io_tiles")

        def charger_tuile(tile_id, racine=None):
            seen["racine"] = racine
            b, t = data[tile_id]
            return {"id": tile_id, "bands": b, "truth": t}

        fake.charger_tuile = charger_tuile
        original = sys.modules.get("src.io_tiles")
        sys.modules["src.io_tiles"] = fake
        try:
            bands, truth = default_loader(load_config(cfg_file))("a")
            assert bands is data["a"][0] and truth is data["a"][1] and seen["racine"] == tmp / "raw"
            fake2 = types.ModuleType("src.io_tiles")                 # module sans la bonne fonction
            sys.modules["src.io_tiles"] = fake2
            try:
                default_loader({})
                raise AssertionError("un chargeur absent aurait dû provoquer une erreur")
            except EvaluationError as exc:
                assert LOADER_FUNCTION in str(exc)
        finally:
            if original is None:
                sys.modules.pop("src.io_tiles", None)
            else:
                sys.modules["src.io_tiles"] = original

        # --- données absentes : message actionnable (et non une trace Python) ---
        manquant = types.ModuleType("src.io_tiles")

        def charger_absent(tile_id, racine=None):
            raise FileNotFoundError(f"{racine}/S2Hand/{tile_id}_S2Hand.tif")

        manquant.charger_tuile = charger_absent
        sys.modules["src.io_tiles"] = manquant
        try:
            default_loader(load_config(cfg_file))("a")
            raise AssertionError("des données absentes auraient dû provoquer une erreur")
        except EvaluationError as exc:
            assert "--dev" in str(exc) and "data/raw" in str(exc)
        finally:
            if original is None:
                sys.modules.pop("src.io_tiles", None)
            else:
                sys.modules["src.io_tiles"] = original

        # --- découverte des tuiles de dev_sample ---
        (tmp / "dev" / "S2Hand").mkdir(parents=True)
        for tid in ("c", "a"):
            (tmp / "dev" / "S2Hand" / f"{tid}_S2Hand.tif").write_bytes(b"")
        assert discover_tiles(tmp / "dev") == ["a", "c"]
        try:
            discover_tiles(tmp / "vide")
            raise AssertionError("un dossier vide aurait dû provoquer une erreur")
        except EvaluationError as exc:
            assert "aucune tuile" in str(exc)

        # --- lecture des aires : séparateur ';', virgule décimale ; erreur d'unité détectée ---
        areas = load_pixel_areas(tmp / "aires.csv")
        assert areas == areas_vals
        (tmp / "m2.csv").write_text("tile_id,pixel_area_ha\na,77.0\n", encoding="utf-8")
        try:
            load_pixel_areas(tmp / "m2.csv")
            raise AssertionError("une aire en m² aurait dû être refusée")
        except EvaluationError:
            pass
        (tmp / "bad.csv").write_text("x,y\n1,2\n", encoding="utf-8")
        try:
            load_pixel_areas(tmp / "bad.csv")
            raise AssertionError("des colonnes inconnues auraient dû être refusées")
        except EvaluationError:
            pass

        # --- exécution complète : journal créé à l'emplacement paths.journal, colonnes du prof ---
        base = ["--config", str(cfg_file), "--version", "v0", "--split", "reglage",
                "--auteur", "Test", "--hypothese", "h", "--commentaire", "ok"]
        (code, _) = silent(main, base + ["--save-masks"], loader=loader)
        assert code == 0
        journal = tmp / "j" / "journal.csv"
        lines = journal.read_text(encoding="utf-8").splitlines()
        assert lines[0].split(",") == JOURNAL_COLUMNS and len(lines) == 2
        first_run = journal.read_bytes()
        row = list(csv.DictReader(open(journal, encoding="utf-8")))[0]
        # tuiles : a IoU 1 ; c IoU 12/16 = 0,75 ; fa IoU 0 (fausse alerte) ; vide IoU indéfini
        assert math.isclose(float(row["iou_moy"]), (1 + 0.75 + 0) / 3, abs_tol=1e-6)
        assert math.isclose(float(row["iou_mediane"]), 0.75, abs_tol=1e-6)
        # erreur absolue par tuile : 0 ; 4×0,0077 ; 3×0,009 ; 0  -> médiane = (0 + 0,027) / 2
        assert math.isclose(float(row["err_surface_abs_ha"]), 0.0135, abs_tol=1e-6)
        assert math.isclose(float(row["err_surface_rel_pct"]), 12.5, abs_tol=1e-6)   # tuiles avec eau : 0 % et 25 %
        assert math.isclose(float(row["biais_ha"]), 0.0, abs_tol=1e-6)
        assert float(row["temps_median_ms"]) >= 0 and "1 threads" in row["machine"]
        assert "fausses_alertes_sans_eau=1" in row["commentaire"] and row["commentaire"].startswith("ok ")
        assert row["parametres"] == "{}" and row["auteur"] == "Test"
        per_tile = list(csv.DictReader(open(tmp / "pt" / "v0_reglage.csv", encoding="utf-8")))
        assert [r["tile_id"] for r in per_tile] == ["a", "c", "fa", "vide"]
        assert per_tile[3]["iou"] == "" and float(per_tile[2]["pixel_area_ha"]) == 0.009
        # masques enregistrés : un fichier par tuile, contenu = masque prédit
        masque_a = np.load(tmp / "mk" / "v0_reglage" / "a.npz")["mask"]
        assert masque_a.shape == (8, 8) and masque_a.dtype == np.uint8 and masque_a.sum() == 16
        assert len(list((tmp / "mk" / "v0_reglage").glob("*.npz"))) == 4

        # --- le journal n'est jamais écrasé : une 2e exécution AJOUTE une ligne ---
        (code, _) = silent(main, base + ["--params", '{"seuil": 0.3}'], loader=loader)
        assert code == 0
        second = journal.read_bytes()
        assert second.startswith(first_run) and len(second.splitlines()) == 3

        # --- un en-tête différent est refusé sans rien modifier ---
        bad = tmp / "autre_journal.csv"
        bad.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
        before = bad.read_bytes()
        try:
            append_journal(bad, {"version": "x"})
            raise AssertionError("un en-tête inattendu aurait dû être refusé")
        except EvaluationError:
            pass
        assert bad.read_bytes() == before

        # --- une dernière ligne sans retour à la ligne ne fusionne pas avec la suivante ---
        nonl = tmp / "sans_nl.csv"
        nonl.write_text(",".join(JOURNAL_COLUMNS), encoding="utf-8")        # en-tête sans \n final
        append_journal(nonl, {"version": "v9", "split": "reglage"})
        assert len(nonl.read_text(encoding="utf-8").splitlines()) == 2

        # --- splits protégés : refus sans --final, sans tag, ou si déjà évalué ---
        prot = ["--config", str(cfg_file), "--version", "v0", "--split", "test",
                "--no-timing", "--auteur", "T"]
        assert silent(main, prot, loader=loader)[0] == 2                      # sans --final
        assert silent(main, prot + ["--dry-run"], loader=loader)[0] == 2      # --dry-run ne contourne pas
        for tag, expected in ((False, "tag"), (True, "ok")):
            try:
                check_split_allowed("test", "v0", protected=("test",), final=True,
                                    journal_path=journal, freeze_tag="gel-test",
                                    tag_exists=lambda t, v=tag: v)
                assert expected == "ok"
            except EvaluationError as exc:
                assert expected == "tag" and "gel-test" in str(exc)
        # déjà évaluée : on simule une ligne test dans le journal
        append_journal(journal, {"version": "v0", "split": "test"})
        try:
            check_split_allowed("test", "v0", protected=("test",), final=True, journal_path=journal,
                                freeze_tag="gel-test", tag_exists=lambda t: True)
            raise AssertionError("une 2e évaluation sur le test aurait dû être refusée")
        except EvaluationError as exc:
            assert "une seule fois" in str(exc)
        check_split_allowed("test", "v1", protected=("test",), final=True, journal_path=journal,
                            freeze_tag="gel-test", tag_exists=lambda t: True)   # autre version : permis

        # --- un lot non protégé ne peut pas contenir de tuile du test (contournement par --tiles-file) ---
        cfg_loaded = load_config(cfg_file)
        check_no_protected_tiles(["a", "c"], cfg_loaded, ("test",), "reglage")           # lot propre : permis
        check_no_protected_tiles(["t"], cfg_loaded, ("test",), "test")                   # split protégé lui-même : géré ailleurs
        try:
            check_no_protected_tiles(["a", "t"], cfg_loaded, ("test",), "custom")
            raise AssertionError("une tuile du test dans un lot libre aurait dû être refusée")
        except EvaluationError as exc:
            assert "'test'" in str(exc) and "['t']" in str(exc)
        (tmp / "lot.txt").write_text("a\nt\n", encoding="utf-8")
        (code, out) = silent(main, ["--config", str(cfg_file), "--version", "v0", "--split", "custom",
                                    "--tiles-file", str(tmp / "lot.txt"), "--no-timing", "--dry-run"], loader=loader)
        assert code == 2 and "protégé" in out

        # --- erreurs claires : tuile sans aire, module introuvable, masque de mauvaise taille ---
        (tmp / "splits" / "inconnue.txt").write_text("a\nzzz\n", encoding="utf-8")
        err_args = ["--config", str(cfg_file), "--version", "v0", "--split", "inconnue", "--no-timing"]
        (code, out) = silent(main, err_args, loader=loader)
        assert code == 2 and "sans aire" in out
        (code, out) = silent(main, ["--config", str(cfg_file), "--version", "v9", "--no-timing"], loader=loader)
        assert code == 2 and "module 'v9'" in out
        try:
            evaluate_tiles(["a"], loader, lambda bands: np.zeros((3, 3)), areas, {})
            raise AssertionError("un masque de mauvaise taille aurait dû être refusé")
        except EvaluationError:
            pass

        # --- la méthode ne reçoit que les bandes : la vérité terrain ne lui est jamais transmise ---
        reçus = []
        silent(evaluate_tiles, ["a"], loader, lambda bands: reçus.append(bands) or (bands > 0.5), areas, {})
        assert reçus[0] is data["a"][0]

        # --- --dev : tourne sur dev_sample, n'écrit rien (ni journal, ni per_tile), pas de chronométrage ---
        avant = journal.read_bytes()
        (code, out) = silent(main, ["--config", str(cfg_file), "--version", "v0", "--dev"], loader=loader)
        assert code == 0 and "'dev' : 2 tuiles" in out and "chronométrage" not in out
        assert journal.read_bytes() == avant and not (tmp / "pt" / "v0_dev.csv").exists()

        # --- --dry-run n'écrit rien ---
        n_before = len(journal.read_bytes().splitlines())
        assert silent(main, base + ["--dry-run"], loader=loader)[0] == 0
        assert len(journal.read_bytes().splitlines()) == n_before


if __name__ == "__main__":
    sys.exit(main())