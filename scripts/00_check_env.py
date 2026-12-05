"""
00_check_env.py — Test de démarrage (environ 1 minute).

À lancer depuis la racine du dépôt, par chaque membre, à chaque prise de poste :
    python scripts/00_check_env.py

Vérifie : version de Python, paquets installés, structure du dépôt, config.yaml,
métriques (auto-test), puis affiche les infos machine à recopier dans la note
de passation. Code de sortie 0 si tout est OK, 1 sinon.
"""

from __future__ import annotations

import importlib
import platform
import sys
from pathlib import Path

# Racine du dépôt = dossier parent de scripts/ (fonctionne sous Windows et Linux)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# (nom pour pip, nom pour import) — à ajuster si l'équipe change de bibliothèques
PACKAGES = [
    ("numpy", "numpy"),
    ("scipy", "scipy"),
    ("pandas", "pandas"),
    ("matplotlib", "matplotlib"),
    ("scikit-image", "skimage"),
    ("scikit-learn", "sklearn"),
    ("rasterio", "rasterio"),
    ("pyyaml", "yaml"),
]

MIN_PYTHON = (3, 9)

# Dossiers/fichiers attendus (obligatoires) et optionnels (simple avertissement)
REQUIRED_PATHS = ["src", "scripts", "data/splits", "results", "handoff", "config.yaml"]
OPTIONAL_PATHS = ["data/dev_sample", "PROTOCOLE.md", "requirements.txt", "results/journal.csv"]

errors: list[str] = []
warnings: list[str] = []


def ok(msg: str) -> None:
    print(f"  [OK]   {msg}")


def fail(msg: str) -> None:
    print(f"  [ERR]  {msg}")
    errors.append(msg)


def warn(msg: str) -> None:
    print(f"  [WARN] {msg}")
    warnings.append(msg)


def check_python() -> None:
    print("1. Python")
    v = sys.version_info
    if (v.major, v.minor) >= MIN_PYTHON:
        ok(f"Python {v.major}.{v.minor}.{v.micro}")
    else:
        fail(f"Python {v.major}.{v.minor} trop ancien (minimum {MIN_PYTHON[0]}.{MIN_PYTHON[1]})")


def check_packages() -> None:
    print("2. Paquets")
    for pip_name, import_name in PACKAGES:
        try:
            mod = importlib.import_module(import_name)
            ok(f"{pip_name} {getattr(mod, '__version__', '(version inconnue)')}")
        except ImportError:
            fail(f"{pip_name} manquant -> pip install -r requirements.txt")


def check_structure() -> None:
    print("3. Structure du dépôt")
    print(f"     racine : {ROOT}")
    for rel in REQUIRED_PATHS:
        (ok if (ROOT / rel).exists() else fail)(rel if (ROOT / rel).exists() else f"{rel} introuvable")
    for rel in OPTIONAL_PATHS:
        if (ROOT / rel).exists():
            ok(rel)
        else:
            warn(f"{rel} absent (pas bloquant pour l'instant)")


def check_data() -> None:
    print("3b. Données")
    for name, role in (("data/raw", "données complètes, à demander à A : nécessaires à evaluate.py"),
                       ("data/dev_sample", "échantillon léger : suffit pour `evaluate.py --dev`")):
        tifs = list((ROOT / name / "S2Hand").glob("*_S2Hand.tif")) if (ROOT / name / "S2Hand").exists() else []
        if tifs:
            ok(f"{name} : {len(tifs)} tuiles")
        else:
            warn(f"{name} sans tuile ({role})")


def check_config() -> None:
    print("4. config.yaml")
    cfg_path = ROOT / "config.yaml"
    if not cfg_path.exists():
        fail("config.yaml introuvable")
        return
    try:
        import yaml

        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        ok(f"lisible ({len(cfg)} clés de premier niveau)")
        if "seed" not in cfg:
            warn("pas de clé 'seed' (graine aléatoire) dans config.yaml")
        if (cfg.get("data") or {}).get("nodata_value") is None:
            warn("data.nodata_value non renseigné : -1 sera utilisé (valeur de la documentation Sen1Floods11)")
        if not cfg.get("n_threads"):
            warn("n_threads non renseigné : les temps ne seront pas comparables entre machines")
        if not (cfg.get("evaluation") or {}).get("reference_machine"):
            warn("evaluation.reference_machine non désignée (machine de référence des temps)")
    except Exception as exc:  # noqa: BLE001
        fail(f"config.yaml illisible : {exc}")


def _self_test(module_name: str, success_msg: str, optional: bool = False) -> None:
    """Importe src.<module_name> et lance son auto-test (run_self_test)."""
    import importlib.util

    if optional and importlib.util.find_spec(f"src.{module_name}") is None:
        warn(f"src/{module_name}.py introuvable (vérifie le nom exact et l'emplacement)")
        return
    try:
        mod = importlib.import_module(f"src.{module_name}")
        mod.run_self_test()
        ok(f"src/{module_name}.py : {success_msg}")
    except Exception as exc:  # noqa: BLE001
        fail(f"src/{module_name}.py : {exc!r}")


def check_metrics() -> None:
    print("5. Code d'évaluation (auto-tests)")
    _self_test("metrics", "formules correctes sur l'exemple calculé à la main")
    _self_test("stats", "bootstrap, Wilcoxon, Holm et alignement corrects", optional=True)
    _self_test("evaluate", "évaluation, journal sans écrasement et splits protégés corrects", optional=True)
    _self_test("compare", "comparaison des candidates en un seul appel correcte", optional=True)


def check_areas() -> None:
    print("5b. Aires de pixel par tuile (data/aires_pixel.csv)")
    path = ROOT / "data" / "aires_pixel.csv"
    if not path.exists():
        warn("data/aires_pixel.csv absent : evaluate.py ne pourra pas tourner sans ce tableau")
        return
    try:
        from src import evaluate

        areas = evaluate.load_pixel_areas(path)
        vals = list(areas.values())
        ok(f"{len(areas)} tuiles ; aire de {min(vals):.4f} à {max(vals):.4f} ha")
        for split in ("train", "reglage", "test"):
            lst = ROOT / "data" / "splits" / f"{split}.txt"
            if lst.exists():
                manquantes = [t for t in evaluate.read_split(lst) if evaluate.norm_id(t) not in areas]
                (fail if manquantes else ok)(
                    f"{split}.txt : {len(manquantes)} tuile(s) sans aire {manquantes[:3]}" if manquantes
                    else f"{split}.txt : toutes les tuiles ont une aire")
    except Exception as exc:  # noqa: BLE001
        fail(f"data/aires_pixel.csv : {exc}")


def print_machine_info() -> None:
    print("6. Machine (à recopier dans la note de passation)")
    import os

    print(f"     OS    : {platform.system()} {platform.release()}")
    print(f"     CPU   : {platform.processor() or platform.machine()} ({os.cpu_count()} coeurs logiques)")
    try:
        import psutil  # optionnel

        print(f"     RAM   : {psutil.virtual_memory().total / 1e9:.1f} Go")
    except ImportError:
        print("     RAM   : à noter à la main (psutil non installé)")
    print(f"     Python: {platform.python_version()}")


def main() -> int:
    print("=== Test de démarrage G2 ===")
    check_python()
    check_packages()
    check_structure()
    check_data()
    check_config()
    check_metrics()
    check_areas()
    print_machine_info()
    print()
    if errors:
        print(f"ÉCHEC : {len(errors)} problème(s) à corriger.")
        return 1
    print("SUCCÈS : environnement prêt." + (f" ({len(warnings)} avertissement(s))" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())