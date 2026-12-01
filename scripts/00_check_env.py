"""
Test de démarrage.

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
OPTIONAL_PATHS = ["data/dev_sample", "PROTOCOLE.md", "requirements.txt"]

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
    except Exception as exc:  # noqa: BLE001
        fail(f"config.yaml illisible : {exc}")


def check_metrics() -> None:
    print("5. Métriques (auto-test)")
    try:
        from src import metrics

        metrics.run_self_test()
        ok("src/metrics.py : formules correctes sur l'exemple calculé à la main")
    except Exception as exc:  # noqa: BLE001
        fail(f"src/metrics.py : {exc!r}")
    try:
        from src import stats

        stats.run_self_test()
        ok("src/stats.py : bootstrap, Wilcoxon et Holm corrects sur les exemples de test")
    except Exception as exc:  # noqa: BLE001
        fail(f"src/stats.py : {exc!r}")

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
    check_config()
    check_metrics()
    print_machine_info()
    print()
    if errors:
        print(f"ÉCHEC : {len(errors)} problème(s) à corriger.")
        return 1
    print("SUCCÈS : environnement prêt." + (f" ({len(warnings)} avertissement(s))" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
