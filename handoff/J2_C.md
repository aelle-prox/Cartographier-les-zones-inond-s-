# Passation — Jour 2 — C
Destinataires : D et E
Révisée au jour 5 : chiffres recalculés depuis `results/per_tile/` et alignés sur le protocole ; résultats du jour 2 inchangés.

## 1. Travail effectué
- Baseline NDWI, deux variantes : Otsu par tuile (`v0_tuile`) et seuil commun réglé sur `reglage` (`v0_commun`).
- Évaluation sur les 89 tuiles de `reglage`, pixels sans donnée exclus, surfaces avec l'aire réelle de chaque tuile (`data/aires_pixel.csv`, et non 0,01 ha).
- Fichiers : `results/per_tile/v0_tuile_reglage.csv`, `v0_commun_reglage.csv`, `results/journal.csv`, `report/sections/baseline_ndwi_otsu.md`.

## 2. Comment le relancer (depuis la racine du dépôt)
- `python scripts/00_check_env.py`, puis `python scripts/regler_seuil_v0.py` (réglage du seuil, écrit `results/seuil_commun_v0.json`).
- `python src/evaluate.py --version v0_commun --module v0 --params '{"seuil": -0.11}' --split reglage` ; idem `--version v0_tuile` sans `--params`. Chaque lancement ajoute une ligne au journal : ne relancer qu'au besoin.

## 3. Résultats obtenus (reglage, 89 tuiles ; la médiane est la valeur de référence du protocole)
- Otsu par tuile : IoU moyen 0,2952, médian 0,0838 ; Dice moyen 0,3559 ; erreur de surface absolue médiane 449,36 ha (moyenne 525,61) ; biais médian +425,57 ha (moyenne +509,48).
- Seuil commun (−0,11) : IoU moyen 0,5052, médian 0,5889 ; Dice moyen 0,6011 ; erreur absolue médiane 12,91 ha (moyenne 83,77) ; biais médian +1,12 ha (moyenne +62,46).
- IoU défini pour 86 et 83 tuiles ; 12 tuiles sans eau, dont 9 (Otsu) et 6 (seuil commun) avec fausse alerte.
- Temps : 6,8 ms (Otsu) et 2,1 ms (seuil commun) sur la machine de C, non consignée : non comparables, à remesurer sur la machine de référence.

## 4. Décisions prises et pourquoi
- Hypothèse : un seuil commun fait mieux qu'Otsu par tuile. Verdict : confirmée sur `reglage`. Gardé comme baseline.
- Limite : seuil réglé et évalué sur le même lot, donc exploratoire ; à valider sur le test. Otsu par tuile reste une référence descriptive.

## 5. Pièges et problèmes connus
- `run_v0.py` est remplacé par `evaluate.py` (journal unique, test protégé).
- Les lignes `V0` du journal, antérieures à `evaluate.py`, contiennent des moyennes de surface ; les lignes `v0` et `v0_commun` contiennent des médianes.

## 6. Causes d'échec observées (pour la typologie)
- Seuil commun, surestimation massive : Pakistan_210595 (0 ha réel, 922 ha prédits), Pakistan_43105 (2,3 ha réels, 829 ha prédits), Pakistan_336228 (0 ha réel, 279 ha prédits). Cause visuelle à identifier.

## 7. À faire ensuite (par le destinataire)
- Comparer les variantes de D et E à `v0_commun` avec `src/compare.py`, sur les mêmes tuiles.
