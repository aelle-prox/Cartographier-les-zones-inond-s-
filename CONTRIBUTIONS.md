# Contributions du groupe G2

Projet : cartographie des zones inondées (Sen1Floods11), Traitement d'images avancé (EPD-SDIA-4211).
Ce tableau est tenu à partir de l'historique Git (`git log --author=...`) ; chaque membre complète sa ligne « Déclaration » avant la remise.

| Membre | Compte GitHub | Rôle (planning) |
|---|---|---|
| A | aelle-prox | Données et protocole |
| B | loicedgerunner | Évaluation et statistiques |
| C | yvan-cabrel | Baseline et analyse d'erreur |
| D | Cyrielle Mene | Améliorations de traitement d'image (V1 à V3) |
| E | albane614 | Forêt aléatoire (V4) et rapport |

## A : données et protocole
- Dépôt et arborescence demandée (`b17ad37`), environnement commun : `requirements.txt`, `config.yaml`, test de démarrage.
- Données : téléchargement de S2Hand et LabelHand (446 tuiles chacun), empreintes SHA-256, listes `data/splits/` (train 252, réglage 89, test 90, Bolivie 15), `dev_sample`, comptages par liste.
- Aire d'un pixel par tuile (`scripts/02_aires_pixel.py`, `data/aires_pixel.csv`) : l'aire varie de 0,00762 à 0,00992 ha, donc la constante 0,01 ha était fausse jusqu'à environ 31 %.
- `PROTOCOLE.md` (sections 1 à 5, 10 à 13), `data/README.md`, `README.md`, `scripts/run_all.py`, `handoff/J1_A.md`, `handoff/J6_A.md`.
- Revue croisée du dépôt : écarts d'interface entre méthodes et `evaluate.py`, résultats de D recalculés avec la constante 0,01 ha.
- Déclaration (A) : [à compléter : section du rapport rédigée, difficultés].

## B : évaluation et statistiques
- `src/metrics.py` (IoU, Dice, surfaces avec aire par tuile obligatoire), `src/stats.py` (bootstrap sur les tuiles, Wilcoxon apparié, Holm), `src/evaluate.py`, `src/compare.py`, `scripts/00_check_env.py`.
- `PROTOCOLE.md` sections 6 à 9, notes `handoff/J1_B.md`, `J2_B.md`.
- Déclaration (B) : [à compléter : machine de référence, graphique performance contre temps, évaluation finale sur le test].

## C : baseline et analyse d'erreur
- `src/io_tiles.py`, `src/methods/v0_ndwi_otsu.py` (NDWI + Otsu par tuile, NDWI + seuil commun −0,11), `scripts/run_v0.py`, `scripts/download_data.py`.
- Résultats `results/per_tile/v0_*`, `results/seuil_commun_v0.json`, note `handoff/J2_C.md`, section `report/sections/baseline_ndwi_otsu.md`.
- Déclaration (C) : [à compléter : typologie des échecs avec exemples visuels, analyse d'erreur par pays].

## D : améliorations de traitement d'image
- `src/methods/chaine_d.py`, `v1_mndwi.py` (MNDWI), `v2_morpho.py` (nettoyage morphologique), `v3_adaptatif.py` (seuil adaptatif par tuile et local), `v5_cumul.py`, `scripts/run_d.py`, `tests/test_methods_d.py`.
- Résultats `results/per_tile/v1_*`, `v2_*`, `v3_*`, `v5_*`, `results/seuils_d.json`, note `handoff/J3_D.md`, section `report/sections/D.md`.
- Déclaration (D) : [à compléter : verdict de chaque version selon le critère du protocole, résultats à refaire avec l'aire par tuile].

## E : forêt aléatoire et rapport
- `src/methods/v4_foret.py` (15 caractéristiques : 13 bandes, NDWI, MNDWI ; entraînement sur train uniquement, garde-fous anti-fuite), `handoff/J3_E.md`, `report/sections/E_foret.md`.
- Déclaration (E) : [à compléter : entraînement, résultats, assemblage du rapport].

## Usage d'outils d'IA
[À compléter par chaque membre selon les règles du cours : outil utilisé, pour quelles tâches, ce qui a été vérifié à la main. Règle du groupe : tout code ou chiffre produit avec une aide automatique est relu et testé par le membre qui le dépose.]
