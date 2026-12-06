# Passation — Jour 2 — B
Destinataires : D et E
Révisée au jour 5 : valeurs vérifiées avec `src/compare.py` ; p-valeurs exactes non reprises (affichage à 4 décimales) ; résultats du jour 2 inchangés.

## 1. Travail effectué
- `src/stats.py` : bootstrap sur les tuiles, Wilcoxon apparié, correction de Holm ; alignement par identifiant de tuile, IoU indéfini exclu des comparaisons appariées.
- `results/journal.csv` ouvert au schéma à 20 colonnes, écriture en ajout seulement.
- Tests : auto-tests de `stats.py` et `metrics.py` OK. Il n'existe pas de dossier `tests/` (pytest).

## 2. Comment le relancer (depuis la racine du dépôt)
- `python scripts/00_check_env.py`, puis `python src/stats.py` (attendu : `stats.py : auto-test OK`).
- `python src/compare.py --split reglage --baseline v0_tuile --candidates v0_commun` reproduit la comparaison ci-dessous.

## 3. Résultats obtenus (reglage)
- Seuil commun contre Otsu par tuile : 83 tuiles comparées, 6 écartées (IoU indéfini).
- Gain médian d'IoU +0,1087, IC bootstrap à 95 % [+0,0350 ; +0,2160], p Holm < 0,0001 : critère de conservation satisfait (gain ≥ 0,02).
- Erreur de surface absolue, toutes tuiles : réduction médiane 392,45 ha, moyenne 441,84 ha, p Holm < 0,0001 : améliorée.

## 4. Décisions prises et pourquoi
- Le seuil commun est meilleur qu'Otsu sur `reglage`, mais il a été réglé et évalué sur le même lot : résultat exploratoire.
- Bootstrap sur les tuiles et non sur les pixels (10 000 tirages, graine 42 dans `config.yaml`) ; comparaisons appariées.

## 5. Pièges et problèmes connus
- `compare.py` exige les mêmes tuiles pour toutes les versions ; une décision officielle exige toutes les candidates dans un seul appel (Holm).
- Machine et durée de la session non consignées dans la note d'origine.

## 7. À faire ensuite (par le destinataire)
- Appliquer `src/compare.py` aux candidates de D et E sur `reglage` avant le gel.
