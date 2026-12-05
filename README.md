# G2 : cartographie des zones inondées (Sen1Floods11)

Projet du groupe G2, Traitement d'images avancé (EPD-SDIA-4211). On compare des méthodes de segmentation de l'eau sur des images Sentinel-2 (jeu Sen1Floods11) : une baseline NDWI + Otsu (V0), des améliorations de traitement d'image (V1 à V3) et une forêt aléatoire (V4). Échéance : 05/12/2026.

## Relancer en 5 commandes
Prérequis : Python 3.11 dans un environnement dédié, par exemple `conda create -n g2-inondations python=3.11` puis `conda activate g2-inondations`.

```
git clone https://github.com/aelle-prox/Cartographier-les-zones-inond-s-.git
pip install -r requirements.txt
python scripts/00_check_env.py
python scripts/download_data.py data/splits/reglage.txt
python scripts/run_v0.py --split reglage
```

Lancer les commandes depuis la racine du dépôt (après `cd Cartographier-les-zones-inond-s-`). Le test de démarrage doit afficher `SUCCÈS` avant de continuer. Pour essayer rapidement sur 10 tuiles, remplacer `data/splits/reglage.txt` par `data/dev_sample/dev_sample.txt` et `--split reglage` par `--split dev_sample`.

À venir (jour 6) : `python scripts/run_all.py` reproduira tous les tableaux et figures en une seule commande.

## Où est quoi
- `PROTOCOLE.md` : règles figées (données, découpage, pixels sans donnée, métriques, critère de conservation). À lire en premier.
- `data/README.md` : source des données, tailles, empreintes de contrôle SHA-256. `data/splits/` : listes de tuiles (train, reglage, test).
- `src/` : chargement des tuiles, métriques (`metrics.py`), statistiques (`stats.py`), méthodes (`src/methods/`).
- `scripts/` : test de démarrage, téléchargement, évaluation de la baseline.
- `results/` : journal d'expériences (`journal.csv`), scores par tuile, figures.
- `handoff/` : une note de passation par personne et par jour. `report/` : sections du rapport et diapositives.

## Règles de travail
- Les réglages se font sur `reglage.txt`. Le test (`test.txt`) n'est évalué qu'une seule fois, après le gel des méthodes (tag `gel-v1`).
- Les données brutes (`data/raw/`) ne sont jamais versionnées. Chemins relatifs uniquement, lus dans `config.yaml`.
- Une branche par personne et par jour (exemple `j3-D-mndwi`), fusionnée dans `main` en fin de journée après `00_check_env.py`.
- Commits au format `[Vx] ce qui change`. Surfaces en hectares, temps en ms par tuile.

## Références
Bonafilia et al. (2020), Sen1Floods11 ; McFeeters (1996), NDWI ; Xu (2006), MNDWI ; Otsu (1979). Les références complètes sont à vérifier avant de les citer dans le rapport.
