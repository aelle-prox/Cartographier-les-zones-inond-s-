# Passation — Jour 2 — B (Évaluation et statistiques)

Destinataire : D, E  

## 1. Ce qui est fait (3-5 lignes)

- `src/stats.py` écrit et testé : `bootstrap_ci` (sur les tuiles), `wilcoxon_paired`, `holm_correction`, `align_by_tile` et `compare_versions` (applique le critère de conservation).
- `scripts/00_check_env.py` lance maintenant les auto-tests de `metrics.py` et de `stats.py`.
- Pas encore fait : `results/journal.csv`, test sur les vrais scores par tuile de la baseline de C.

## 2. Comment le relancer (commandes exactes, depuis la racine du dépôt)

    python scripts/00_check_env.py
    python src/stats.py

Utilisation : `compare_versions(baseline, {"v1": scores_v1, "v2": scores_v2})`, où chaque score est un dictionnaire `{tile_id: iou}`.
Durée approximative : 1 min    

## 3. Résultats obtenus (chiffres du journal.csv)

Aucun chiffre : `stats.py` est un outil, il ne produit pas de score.
## 4. Décisions prises et pourquoi

- Hypothèse testée : les outils statistiques sont corrects. Verdict : confirmée par l'auto-test (Holm : 0,03 / 0,06 / 0,06 ; Wilcoxon sur 5 tuiles : p = 0,125, calculés à la main). Gardée.
- Critère de conservation provisoire (proposition du document, à valider dans `PROTOCOLE.md` avant le jour 3) : gain d'IoU médian ≥ 0,02 et p-valeur de Wilcoxon corrigée par Holm < 0,05.

## 5. Pièges et problèmes connus

- Les scores doivent être des dictionnaires `{tile_id: iou}` : l'appariement se fait par identifiant de tuile, jamais par position. Les tuiles à IoU indéfini (NaN) sont écartées.
- Passer toutes les candidates en un seul appel à `compare_versions` : la correction de Holm ne se fait que sur les candidates passées ensemble.
- La graine (42) est une constante dans `stats.py`, pas encore lue depuis `config.yaml`. Avec très peu de tuiles, Wilcoxon ne peut pas conclure (5 tuiles : p ≥ 0,0625).

## 6. Causes d'échec observées (pour la typologie)

Aucune : pas encore de méthode évaluée.

## 7. À faire ensuite (par le destinataire)

- Lancer `python scripts/00_check_env.py`, lire `J2_C.md` et `J1_B.md`.
- Lancer `compare_versions` pour chaque candidate contre la baseline, sur le lot de réglage uniquement (jamais sur le test), et noter les causes d'échec rencontrées.
- Écrire `handoff/J3_D.md` et `handoff/J3_E.md`.

## 8. Ce que je ne sais pas / à vérifier

`stats.py` n'a pas été testé sur les vrais fichiers par tuile : le format exact de `results/per_tile/` (colonnes `tile_id`, `iou`) est à confirmer avec C. Le seuil de 0,02 reste à valider par le groupe.

