# Fiche des contributions

Cette fiche est établie à partir de l'historique Git (`git shortlog -sne --all`, état du 6 décembre 2026 après l'évaluation finale), des branches et messages de commit, et des notes de passation (`handoff/`). Le nombre de commits n'est pas une mesure de la charge de travail. **L'association des lettres A à E aux personnes est déduite des branches et doit être confirmée par chaque membre.**

## Contributions documentées

| Lettre | Identité Git | Commits | Contribution (traces dans le dépôt) |
|---|---|---|---|
| A | Aelle (`aelle-prox`) | 32 | Arborescence du dépôt, environnement commun (`requirements.txt`, `config.yaml`, test de démarrage), données Sen1Floods11 (listes officielles, documentation, empreintes SHA-256, échantillon de développement, aires de pixel par tuile, téléchargement), rédaction initiale de `PROTOCOLE.md`, fusions des branches des autres membres. |
| B | `loicedgerunner` | 8 | Métriques (IoU, Dice, surface en hectares), outils statistiques (bootstrap par tuile, test de Wilcoxon apparié, correction de Holm), script d'évaluation `src/evaluate.py` avec journal sans écrasement et garde-fous sur les splits protégés, `src/compare.py`, notes `J1_B` et `J2_B`. |
| C | `yvan-cabrel` | 19 | Baseline V0 (NDWI avec seuil d'Otsu par tuile, puis seuil commun de −0,11 réglé sur le lot de réglage), résultats par tuile, intégration des travaux de B et C au jour 2, section de rapport sur la baseline. Plusieurs commits étiquetés `[B]` ou `[B/C]` (figures d'évaluation, graphique performance contre temps, section statistique, noms `v0_commun` et `v0_tuile`) montrent que C a aussi repris des tâches de B. |
| D | Cyrielle Mene | 4 | Variantes MNDWI (`v1`), morphologie (`v2`), seuil adaptatif par tuile et local (`v3`) et cumul (`v5`), chaîne commune `chaine_d.py`, `scripts/lancer_d.py`, tests `tests/test_methods_d.py`, évaluation sur le lot de réglage et comparaison avec la forêt de E, notes `J3_D` et `J4_D`, section de rapport `D.md`. |
| E | `albane614` | 5 | Forêt aléatoire `v4` (15 caractéristiques par pixel : 13 bandes, NDWI, MNDWI), script d'entraînement, résultats sur le lot de réglage, note `J3_E`, section de rapport `E_foret.md`. |

## Intégration finale (5 et 6 décembre 2026)

En l'absence des autres membres, l'intégration finale a été faite depuis le compte Aelle, avec l'aide d'un assistant d'IA (voir `report/sections/declaration_ia.md`) :

- fusion des branches `j2-integration-B-C`, `j5-b-evaluate`, `j3-D-mndwi`, `j5-BC-coherence` et de la correction d'interface de la baseline ;
- correction de l'incompatibilité d'interface entre `evaluate.py` (qui passe le tableau des bandes) et la baseline de C (qui attendait la tuile entière) ;
- régénération des fichiers par tuile des cinq versions de D avec `evaluate.py` (aire de pixel par tuile) ;
- réécriture de `scripts/run_all.py` (versions de D, Bolivie, contrôle des scores rejoués) ;
- gel des méthodes, évaluation officielle unique du test et de la Bolivie, enregistrement des masques, README et fiche des contributions.

Les vérifications ont été faites sur la machine de référence par les commandes affichées dans `results/run_all.log` et `results/journal.csv`.

## Décision de gel

Le tag `gel-v1` a été posé le 6 décembre 2026, vers 18 h 30, par le compte Aelle, **sans validation collective** : les autres membres n'étaient pas joignables. Il pointe sur le commit `f996f1e`. Il a été déplacé deux fois **avant** l'évaluation du test (pour y inclure `scripts/run_all.py`, la configuration et la liste de la Bolivie), et jamais après. Les méthodes, leurs paramètres et le critère de décision n'ont pas changé entre la décision sur le lot de réglage et le gel.

## Écarts au protocole

1. **Machine de référence.** `config.yaml` désignait `DESKTOP-AE7F9NB`, injoignable, puis `colab`, dont l'identité n'est pas stable. La machine retenue est `Tchactchouang` (Windows 11, 8 cœurs logiques, 8,4 Go de RAM, Python 3.12.9). Tous les temps du test et de la Bolivie ont été mesurés en une seule session sur cette machine, avec cinq répétitions par version. Les temps du lot de réglage n'ont pas été mesurés dans la même session.
2. **Versions évaluées sur le test.** Les huit versions, y compris les cinq variantes rejetées de D, ont été évaluées sur le test et la Bolivie, pour tracer le graphique performance contre temps. Aucune décision ne repose sur le test : la sélection de `v4` vient du lot de réglage et le test la confirme.
3. **Résultats de D régénérés.** Les fichiers par tuile de D avaient été calculés avec une aire de pixel fixe de 0,01 ha (colonne `pixel_area_ha` vide) et sortaient de Colab. Ils ont été remplacés par les sorties d'`evaluate.py` (aire par tuile). Les scores d'IoU et de Dice sont identiques à ceux annoncés par D ; seule l'erreur de surface change.
4. **Forêt de E réentraînée.** Les poids ne sont pas versionnés. Le modèle de l'évaluation finale a été réentraîné sur la machine de référence (scikit-learn 1.5.2, Python 3.12.9) et diffère légèrement de celui de Colab (IoU moyen de 0,5998 contre 0,5997 sur le lot de réglage).
5. **Journal.** Les premières lignes de C (script `run_v0.py`) résument l'erreur de surface par la moyenne, les lignes d'`evaluate.py` par la médiane. Elles restent dans le journal, qui n'est jamais réécrit. Les comparaisons se font sur `results/per_tile/`.
6. **Correctif après le gel.** Le commit `b7b0997` modifie `scripts/run_all.py` pour forcer l'UTF-8 dans les sous-processus, après un plantage d'affichage de `compare.py` sous Windows (le tableau était déjà complet). Il ne touche ni aux méthodes ni aux paramètres.

## À valider par chaque membre

- [ ] A : confirmer le rôle indiqué et relire la section « Intégration finale ».
- [ ] B : confirmer les tâches attribuées, dont celles qui ont été reprises par C.
- [ ] C : confirmer les tâches de B qu'il a reprises (figures, section statistique).
- [ ] D : confirmer ses contributions et la régénération de ses résultats (écart n° 3).
- [ ] E : confirmer ses contributions et le réentraînement de la forêt (écart n° 4).
- [ ] Chaque membre : compléter la déclaration d'usage d'outils d'IA, et indiquer sa part de rédaction du rapport et de préparation de la soutenance.
