# Passation — Jour 2 — B
Destinataires : D et E

## 1. Travail effectué
- Script statistique `src/stats.py` : bootstrap par tuile, Wilcoxon apparié et correction de Holm.
- Alignement des résultats par identifiant de tuile ; les valeurs IoU indéfinies sont exclues des comparaisons appariées.
- Journal `results/journal.csv` migré vers le schéma à 20 colonnes et écriture append-only.

## 2. Relancer et vérifier
- Depuis la racine : `python scripts/00_check_env.py`
- Test statistique : `python -u src/stats.py`
- Auto-test attendu : `stats.py : auto-test OK`.

## 3. Résultats sur reglage
- Comparaison seuil commun / Otsu : 83 tuiles appariées, 6 exclues.
- Gain médian d’IoU : +0,1087 ; IC bootstrap à 95 % : [0,0350 ; 0,2160].
- Wilcoxon : p = 3,07 × 10⁻⁹ ; p ajustée Holm identique ; critère de conservation satisfait.
- Erreur absolue de surface : réduction médiane de 392,45 ha ; IC à 95 % : [290,13 ; 482,30] ha.
- Réduction moyenne : 441,84 ha ; Wilcoxon : p = 2,44 × 10⁻¹³.

## 4. Décision et limites
- Sur `reglage`, le seuil commun est meilleur que l’Otsu par tuile selon les comparaisons effectuées.
- Attention : le seuil commun a été réglé et évalué sur le même lot ; ces résultats ne prouvent pas sa généralisation.
- Le bootstrap rééchantillonne les tuiles, et non les pixels ; les comparaisons sont appariées.
- Les résultats détaillés sont dans les CSV `results/per_tile/` et le journal `results/journal.csv`.
- Durée et machine de référence : non renseignées dans cette note.

## 5. À faire ensuite
- Appliquer le script statistique aux versions candidates de D et E sur `reglage`.
- Vérifier les résultats et les décisions avant le gel des méthodes.
