# Passation — Jour 2 — C
Destinataires : D et E

## 1. Travail effectué
- Baseline NDWI avec deux variantes : seuil Otsu calculé par tuile et seuil commun.
- Évaluation effectuée sur les 89 tuiles du lot `reglage`.
- Surfaces calculées avec l’aire réelle des pixels issue de `data/aires_pixel.csv`, et non une aire fixe de 0,01 ha.
- Résultats enregistrés dans `results/per_tile/` et `results/journal.csv`.
- Section de rapport : `report/sections/baseline_ndwi_otsu.md`.

## 2. Vérifier l’environnement et le script
- Depuis la racine : `python scripts/00_check_env.py`
- Consulter les options du script : `python scripts/run_v0.py --help`
- Le script accepte `--data-raw` ; sinon, le chemin provient de `config.yaml`.
- Ne pas relancer l’évaluation sur `reglage` sans vérifier l’impact sur les CSV et le journal append-only.

## 3. Résultats sur reglage
- Otsu par tuile : IoU moyen 0,2952 ; IoU médian 0,0838 ; Dice moyen 0,3559.
- Otsu : erreur absolue moyenne de surface 525,61 ha ; biais +509,48 ha ; temps médian 6,825 ms/tuile.
- Seuil commun : seuil retenu −0,11 ; IoU moyen 0,5052 ; IoU médian 0,5889 ; Dice moyen 0,6011.
- Seuil commun : erreur absolue moyenne 83,77 ha ; biais +62,46 ha ; temps médian 2,118 ms/tuile.
- IoU défini pour 86 tuiles avec Otsu et 83 avec le seuil commun.

## 4. Décision et limites
- Le seuil commun donne de meilleurs résultats descriptifs que l’Otsu par tuile sur ce lot.
- Le seuil −0,11 a été réglé puis évalué sur `reglage` : ne pas présenter cette comparaison comme une validation indépendante.
- Les temps dépendent de la machine et du protocole de mesure ; la machine et la durée totale ne sont pas consignées ici. Détails : `report/sections/baseline_ndwi_otsu.md`.

## 5. À faire ensuite
- D et E peuvent comparer leurs variantes à cette baseline avec `src/stats.py`.
- Conserver les mêmes tuiles pour les comparaisons appariées et documenter les causes d’échec observées.
