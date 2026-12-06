# Passation — Jour 5 — D (variantes), complétée par A

Destinataire : le groupe. Cette note a été rédigée par A le 06/12/2026, D étant indisponible. Elle ne rapporte que des faits présents dans le dépôt.

## 1. Ce qui est fait
- Les cinq variantes de D (v1, v2, v3_tuile, v3_local, v5) ont été régénérées avec `evaluate.py` (aire de pixel par tuile) et comparées à la baseline `v0_commun`, dans un seul appel de Holm avec v4.
- Elles ont été évaluées une seule fois sur le test et sur la Bolivie (passe officielle, tag `gel-v1`), avec leurs masques et leurs temps.
- Analyse des échecs ajoutée à `report/sections/D.md`.

## 2. Comment le relancer
- Réglage : `python scripts/lancer_d.py --split reglage` (ajoute des lignes au journal : ne le lancer qu'une fois).
- Rejeu sans écrire dans le journal officiel : `python scripts/run_all.py --no-timing`.
- Examen des erreurs : `python scripts/analyse_visuelle.py --version v3_local --split test --n 4`.

## 3. Résultats obtenus
Test (IoU médian, gain médian par rapport à la baseline à 0,604) : v2 0,583 (0,000), v3_tuile 0,589 (0,000), v1 0,555 (−0,017), v5 0,547 (−0,017), v3_local 0,430 (−0,038, p de Holm < 0,001, surface dégradée). Aucune variante n'est conservée.

## 4. Décisions prises et pourquoi
- Les cinq variantes sont rejetées selon le critère écrit dans `PROTOCOLE.md` (gain d'IoU médian ≥ 0,02 et p de Holm < 0,05).
- Les versions rejetées ont été évaluées sur le test pour le graphique performance contre temps. Aucune décision ne repose sur le test.

## 5. Pièges et problèmes connus
- Les lignes de D dans `journal.csv` portent le commit `b6a0734-dirty` (code non commité au moment de la régénération).
- Les anciens fichiers par tuile de D (aire de pixel fixe à 0,01 ha) ont été remplacés par ceux d'`evaluate.py`.
- Le gain nul de v3_tuile suggère un retour presque systématique au seuil commun : non vérifié (pas de comptage des tuiles dont le seuil change).

## 6. Causes d'échec observées
v3_local surestime la surface d'eau sur 37 tuiles sur 90 (erreur de surface médiane de 154 ha sur ces tuiles). Sa cause n'a pas été examinée image par image : hypothèse non vérifiée.

## 7. À faire ensuite
- Regarder les planches de v3_local et noter la cause visible.
- Compter les tuiles où le seuil de v3_tuile diffère du seuil commun.

## 8. Ce que je ne sais pas
- Les intentions de D au-delà de ses notes `J3_D.md` et `J4_D.md`. Les chiffres qu'elle avait obtenus sur Colab ne sont pas versionnés.

## 9. Section du rapport rédigée
`report/sections/D.md` (analyse des échecs complétée par A).
