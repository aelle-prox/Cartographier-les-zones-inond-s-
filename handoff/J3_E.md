# Passation — Jour 3 — E / forêt aléatoire

Destinataire : D, E (jour 4)   Date/heure de fin : [à remplir]

## 1. Ce qui est fait
- v4_foret.py : forêt aléatoire pixel par pixel, 15 caractéristiques (13 bandes S2 + NDWI + MNDWI), interface `segment(tile) -> masque binaire`.
- Entraînement sur un sous-échantillon de pixels de train.txt (252 tuiles). Pixels à -1 exclus. Graine fixée. Bolivie exclue.
- Poids dans models/v4_foret.joblib (hors Git si lourds).

## 2. Comment le relancer
python scripts/00_check_env.py
python src/methods/v4_foret.py --train
python src/evaluate.py --version v4 --split reglage
Durée approximative : [..] min   Machine utilisée : [OS, RAM, CPU]

## 3. Résultats obtenus (chiffres du journal.csv)
Version | Split | IoU moy. | IoU médiane | Dice | Err. surface (ha) | Temps (ms/tuile)
v4 | reglage | [..] | [..] | [..] | [..] | [..]

## 4. Décisions prises et pourquoi
- Hypothèse testée : un classifieur appris sur les 13 bandes sépare mieux l'eau que les seuils sur indices (ombres, sol humide).
- Verdict : [confirmée / infirmée / non conclue]
- Gardée ou rejetée : [..]. Critère du protocole (§9) : gain = médiane des différences d'IoU par tuile (v4 moins baseline) >= 0,02 et p Wilcoxon corrigée Holm < 0,05.

## 5. Pièges et problèmes connus
- Train, réglage et test partagent les mêmes 10 pays : un découpage par événement n'est pas possible avec les listes officielles (PROTOCOLE.md §10). Le réglage reste favorable à la forêt.
- Pas de masque de nuages : nuages et ombres = échecs probables.
- Surface en ha : utiliser data/aires_pixel.csv, pas 0,01 ha.

## 6. Causes d'échec observées (pour la typologie)
- Tuile [id] : [nuage / ombre / bâti / sol humide / eau permanente]

## 7. À faire ensuite
- Jour 4 : figer paramètres, évaluer sur reglage dans un seul appel compare_versions (Holm), tag gel-v1. Scores Bolivie à part.

## 8. Ce que je ne sais pas / à vérifier
- La classe « eau » inclut-elle l'eau permanente (parler de « surface en eau » en attendant).
- Nombre de tuiles de test retenu : 90 ou 105 avec la Bolivie.

## 9. Section du rapport rédigée
Fichier : report/sections/E_foret.md   État : brouillon
