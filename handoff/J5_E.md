# Passation — Jour 5 — E (forêt aléatoire), complétée par A

Destinataire : le groupe. Cette note a été rédigée par A le 06/12/2026, E étant indisponible. Elle ne rapporte que des faits présents dans le dépôt.

## 1. Ce qui est fait
- La forêt (v4) est la seule version conservée par la comparaison du réglage, puis confirmée sur le test.
- Elle a été réentraînée par A sur les 252 tuiles d'entraînement (IoU moyen sur le réglage : 0,5998, contre 0,5997 annoncé).
- Évaluée une seule fois sur le test et sur la Bolivie, avec masques et temps (passe officielle, tag `gel-v1`).
- Résultats finaux et analyse des erreurs ajoutés à `report/sections/E_foret.md`.

## 2. Comment le relancer
- Poids : `python scripts/download_data.py data/splits/train.txt` puis `python -m src.methods.v4_foret --train`. Le fichier `models/v4_foret.joblib` n'est pas versionné.
- Réglage : `python src/evaluate.py --version v4 --split reglage --dry-run`.
- Examen des erreurs : `python scripts/analyse_visuelle.py --version v4 --split test --n 4`.

## 3. Résultats obtenus
Test : IoU médian 0,722 contre 0,604 pour la baseline, gain +0,060 (de +0,024 à +0,086), p de Holm < 0,001. Bolivie : 0,693 contre 0,645. Temps : 1 534 ms par tuile, soit environ 460 fois la baseline (3,3 ms). Sur le test, 64 tuiles sur 90 sont correctes (IoU médian 0,79).

## 4. Décisions prises et pourquoi
- Conservée, car elle satisfait le critère écrit dans `PROTOCOLE.md`.
- Les temps officiels viennent de la passe finale sur Tchactchouang, pas de Colab.

## 5. Pièges et problèmes connus
- Les poids ne sont pas dans Git : sans réentraînement, v4 ne se reproduit pas.
- L'entraînement et le test partagent les mêmes 10 pays (listes officielles) : le réglage reste favorable à la forêt.
- Une tuile du test (Paraguay_34417) a une image entièrement vide : aucune méthode ne peut y détecter d'eau.
- `CONTRIBUTIONS.md` mentionne un écart de prédiction sur une tuile entre deux environnements : la tuile n'est pas identifiée dans cette note.

## 6. Causes d'échec observées
Sur le test : eau fine manquée (13 tuiles, rivières et canaux étroits), eau en trop (10 tuiles, nuages et bords de rivières), une fausse alerte sur les 7 tuiles sans eau (Pakistan_528249, près de nuages). Ce sont des constats visuels, pas des mesures.

## 7. À faire ensuite
- Identifier la tuile de l'écart de prédiction entre environnements.
- Confirmer les causes des tuiles du réglage citées dans `J3_E.md` (Paraguay_284928, Pakistan_336228, Paraguay_252217) avec la même analyse visuelle.

## 8. Ce que je ne sais pas
- Les choix d'E au-delà de `J3_E.md` (paramètres et repli éventuels).

## 9. Section du rapport rédigée
`report/sections/E_foret.md` (résultats finaux complétés par A).
