# Passation — Jour 3 — E / forêt aléatoire

Destinataire : D, E (jour 4)   Date/heure de fin : 05/12/2026, 23h (reprise par A)

## 1. Ce qui est fait
- v4_foret.py : forêt aléatoire pixel par pixel, 15 caractéristiques (13 bandes S2 + NDWI + MNDWI), interface `segment(tile) -> masque binaire`.
- Entraînement sur un sous-échantillon de pixels de train.txt (252 tuiles). Pixels à -1 exclus. Graine fixée. Bolivie exclue.
- Poids dans models/v4_foret.joblib (hors Git si lourds).

## 2. Comment le relancer
python scripts/00_check_env.py
python -m src.methods.v4_foret --train
python src/evaluate.py --version v4 --split reglage
Durée approximative : entraînement ≈ 1-2 min, évaluation ≈ 5 min   Machine utilisée : Google Colab (Linux, 2 coeurs, 13,6 Go de RAM, Python 3.13, scikit-learn 1.6.1)

## 3. Résultats obtenus (chiffres du journal.csv)
Version | Split | IoU moy. | IoU médiane | Dice | Err. surface (ha) | Temps (ms/tuile)
v4 | reglage | 0,5997 | 0,6566 | 0,6906 | médiane 7,98 (relative 17,1 %) | 1348 (Colab, non comparable)
Baseline v0_commun (même lot) : IoU moy. 0,5052 ; médiane 0,5889 ; Dice 0,6011 ; erreur de surface médiane 12,9 ha.

## 4. Décisions prises et pourquoi
- Hypothèse testée : un classifieur appris sur les 13 bandes sépare mieux l'eau que les seuils sur indices (ombres, sol humide).
- Verdict : confirmée sur le lot de réglage (gain médian d'IoU +0,0345, IC95 % [+0,016 ; +0,073], p Holm < 0,001, 81 tuiles comparées ; erreur de surface améliorée, p Holm = 0,004).
- Gardée (sur le réglage ; décision définitive au gel, avec toutes les candidates dans un seul appel de compare.py). Critère du protocole (§9) : gain = médiane des différences d'IoU par tuile (v4 moins baseline) >= 0,02 et p Wilcoxon corrigée Holm < 0,05.

## 5. Pièges et problèmes connus
- Train, réglage et test partagent les mêmes 10 pays : un découpage par événement n'est pas possible avec les listes officielles (PROTOCOLE.md §10). Le réglage reste favorable à la forêt.
- Pas de masque de nuages : nuages et ombres = échecs probables.
- Surface en ha : utiliser data/aires_pixel.csv, pas 0,01 ha.

## 6. Causes d'échec observées (pour la typologie)
- Les pires tuiles de V4 (pires_tuiles_reglage.csv) sont surtout des fausses alertes sur des tuiles sans eau (ex. Paraguay_284928 : 174,6 ha prédits à tort ; Pakistan_336228 ; Paraguay_7894 ; Somalia_61368) et un cas de petite eau manquée (Paraguay_252217, 2,7 ha). La cause (nuage, ombre, sol humide) reste à confirmer en regardant les images.

## 7. À faire ensuite
- Jour 4 : figer paramètres, évaluer sur reglage dans un seul appel compare_versions (Holm), tag gel-v1. Scores Bolivie à part.

## 8. Ce que je ne sais pas / à vérifier
- Eau permanente : la classe « eau » est appelée « surface en eau » (décision du groupe, d'après Bonafilia et al. 2020).
- Test principal : 90 tuiles ; Bolivie (15 tuiles) évaluée à part, une seule fois après gel-v1.
- Les temps de V4 ont été mesurés sur Colab : à refaire sur la machine de référence.

## 9. Section du rapport rédigée
Fichier : report/sections/E_foret.md   État : brouillon
