# Cartographier les zones en eau — thème 2

Comparaison de méthodes de segmentation de l'eau sur des images Sentinel-2 (jeu Sen1Floods11, tuiles de 512 × 512 pixels). Chaque méthode produit, pour chaque tuile, un masque binaire, la surface en eau en hectares, les scores IoU et Dice, l'erreur de surface et le temps de calcul.

Le protocole (partitions, métriques, critère de décision) est dans `PROTOCOLE.md`. Les contributions et les écarts au protocole sont dans `CONTRIBUTIONS.md`.

## Résultat

Huit versions ont été évaluées une seule fois sur le test officiel (90 tuiles) puis, à part, sur la Bolivie (15 tuiles, événement absent de l'entraînement). La décision de conservation a été prise sur le lot de réglage (89 tuiles), puis confirmée sur le test :

- **Gardée : `v4`**, forêt aléatoire pixel par pixel (13 bandes + NDWI + MNDWI). Gain d'IoU médian de +0,060 sur la baseline, intervalle de confiance à 95 % [+0,024 ; +0,086], p corrigée de Holm inférieure à 0,001. Elle est environ 460 fois plus lente que la baseline.
- **Rejetées : `v1` (MNDWI), `v2` (morphologie), `v3_tuile` et `v3_local` (seuil adaptatif), `v5` (cumul).** Aucune ne remplit le critère (gain médian d'au moins 0,02 et p de Holm inférieure à 0,05). `v3_local` dégrade nettement l'IoU et l'erreur de surface.
- **Baseline : `v0_commun`**, NDWI avec un seuil commun de −0,11 réglé sur le lot de réglage. `v0_tuile` (seuil d'Otsu calculé tuile par tuile) n'est qu'une référence descriptive.

Test (90 tuiles) ; l'erreur de surface est la médiane de l'erreur absolue par tuile :

| Version | IoU moyen | IoU médian | Dice médian | Erreur de surface (ha) | Temps (ms/tuile) |
|---|---|---|---|---|---|
| `v0_commun` (baseline) | 0,527 | 0,604 | 0,753 | 19,2 | 3,3 |
| `v0_tuile` | 0,274 | 0,077 | 0,143 | 516,4 | 9,5 |
| `v1` MNDWI | 0,517 | 0,555 | 0,714 | 15,0 | 2,7 |
| `v2` morphologie | 0,524 | 0,583 | 0,737 | 18,5 | 14,1 |
| `v3_tuile` | 0,518 | 0,589 | 0,742 | 23,3 | 8,0 |
| `v3_local` | 0,454 | 0,430 | 0,601 | 42,7 | 9,2 |
| `v5` cumul | 0,512 | 0,547 | 0,707 | 13,7 | 19,4 |
| **`v4` forêt** | **0,633** | **0,722** | **0,839** | **10,5** | 1534 |

Bolivie (15 tuiles, présentée séparément, aucune décision n'en dépend) :

| Version | IoU médian | Erreur de surface (ha) |
|---|---|---|
| `v0_commun` | 0,645 | 34,0 |
| `v0_tuile` | 0,379 | 231,0 |
| `v1` | 0,458 | 81,5 |
| `v2` | 0,649 | 35,6 |
| `v3_tuile` | 0,645 | 29,3 |
| `v3_local` | 0,617 | 72,0 |
| `v5` | 0,463 | 43,6 |
| `v4` | 0,693 | 17,1 |

L'avantage de la forêt est plus faible sur la Bolivie que sur le test : l'écart de généralisation à un événement jamais vu est une limite à discuter. Les temps ont été mesurés en une seule session sur une seule machine (voir `CONTRIBUTIONS.md`) et ne se comparent pas d'une machine à l'autre.

Sources des chiffres : `results/journal.csv` (une ligne par évaluation, jamais réécrite), `results/per_tile/` (scores par tuile), `results/comparaison_officielle_reglage.txt` et `results/comparaison_officielle_test.txt` (comparaison de Holm), `results/figures/`, et `results/masks/<version>_<split>/<tuile>.npz` (masques binaires, tableau `mask` de 0 et 1).

## Installation

Testé avec Python 3.12.9 sous Windows 11. Les versions des bibliothèques sont figées dans `requirements.txt`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/00_check_env.py
```

Le test de démarrage vérifie les paquets, la structure du dépôt, les auto-tests des métriques et des statistiques, et la présence des aires de pixel. Il doit se terminer par « SUCCÈS ». Un avertissement sur `data/raw` est normal tant que les données ne sont pas téléchargées.

## Données

Les images et les masques ne sont pas dans Git (`data/raw/` est ignoré). Les listes officielles sont dans `data/splits/` et `data/splits/officiel/`, et `data/aires_pixel.csv` donne l'aire réelle d'un pixel pour chaque tuile. Le téléchargement se fait en HTTPS, sans outil supplémentaire :

```powershell
python scripts/download_data.py data/splits/train.txt
python scripts/download_data.py data/splits/reglage.txt
python scripts/download_data.py data/splits/test.txt
python scripts/download_data.py data/splits/officiel/bolivia.txt
```

L'ensemble des 446 tuiles représente environ 1 Go. Si une tuile échoue (« connexion coupée »), relancer la même commande. Les sources et les empreintes SHA-256 sont dans `data/README.md`.

## Reproduire les résultats

Toutes les commandes se lancent depuis la racine du dépôt.

```powershell
python scripts/run_all.py --dry-run          # affiche les commandes sans rien lancer
python scripts/run_all.py --no-timing        # rejeu du lot de réglage, environ 5 minutes
```

`run_all.py` enchaîne le test de démarrage, la vérification des données, l'évaluation des huit versions avec `src/evaluate.py`, une seule comparaison de Holm avec `src/compare.py`, puis un **contrôle** : les scores par tuile rejoués doivent être identiques à ceux de `results/per_tile/`. La forêt (`v4`) est réentraînée et tolérée avec un écart de 0,005 sur l'IoU moyen. Le script doit finir par `TERMINÉ SANS ÉCHEC.`.

Les sorties du rejeu vont dans `results/run_all/` (ignoré par Git, vidé à chaque lancement) : **les résultats officiels ne sont pas modifiés**. Le journal de bord est `results/run_all/run_all.log` et le tableau récapitulatif `results/run_all/resume.md`. Sans `--no-timing`, les temps sont aussi mesurés, mais ils ne sont comparables qu'à ceux de la machine de référence.

Pour rejouer aussi le test et la Bolivie (exige le tag `gel-v1` et les données correspondantes) :

```powershell
python scripts/run_all.py --final
```

La passe **officielle** (journal, scores et masques de `results/`) a été faite une seule fois, après le gel, avec `python scripts/run_all.py --official --seulement-final --masques`. Elle ne peut pas être relancée : `evaluate.py` refuse d'évaluer deux fois une même version sur le test ou la Bolivie.

Sous Windows, pour lancer `src/compare.py` directement et enregistrer sa sortie, définir d'abord l'encodage :

```powershell
$env:PYTHONIOENCODING = "utf-8"
python src/compare.py --split reglage --baseline v0_commun --candidates v1 v2 v3_tuile v3_local v5 v4
```

### Forêt aléatoire (`v4`)

Les poids du modèle (`models/v4_foret.joblib`, environ 4,5 Mo) ne sont pas versionnés. `run_all.py` réentraîne le modèle s'il manque, avec la graine de `config.yaml`, en environ 2 minutes :

```powershell
python -m src.methods.v4_foret --train
```

Les résultats finaux utilisent le modèle réentraîné sur la machine de référence (Python 3.12.9, scikit-learn 1.5.2). Il donne sur le lot de réglage un IoU moyen de 0,5998, contre 0,5997 pour le premier entraînement (Colab, scikit-learn 1.6.1) : un écart infime, mais les deux modèles ne sont pas identiques à l'octet près.

## Organisation

- `src/` : méthodes (`src/methods/`), évaluation (`evaluate.py`), métriques, statistiques, comparaison (`compare.py`) et figures.
- `scripts/` : test de démarrage, téléchargement, aires de pixel, relance commune (`run_all.py`) et lanceur des variantes de D (`lancer_d.py`).
- `tests/` : tests des variantes de D (`python tests/test_methods_d.py`).
- `data/` : listes de tuiles, aires de pixel et échantillon de développement (`dev_sample.txt`, dix tuiles).
- `results/` : journal, scores par tuile, masques, figures et comparaisons officielles. `results/archive_j2/` conserve d'anciens fichiers de la baseline.
- `report/sections/` : sections du rapport. `handoff/` : notes de passation de chaque membre.

## Limites principales

- Le seuil commun est réglé et évalué sur les mêmes tuiles du lot de réglage : ces scores sont optimistes. Le test et la Bolivie sont les chiffres à retenir.
- Train, réglage et test partagent les mêmes dix pays (partition officielle) : seule la Bolivie mesure vraiment la généralisation à un événement nouveau.
- Les images n'ont pas de masque de nuages : nuages et ombres sont des causes d'échec probables.
- Neuf tuiles du lot de réglage (surtout sans eau) ont un IoU indéfini et sont écartées de la comparaison d'IoU, mais pas du garde-fou sur l'erreur de surface.
- Le détail des écarts au protocole figure dans `CONTRIBUTIONS.md`.
