# Passation — Jour 3 — D (Améliorations par traitement d'image)

Destinataire : E, puis D au jour 4    Date/heure de fin : [à compléter]

## 1. Ce qui est fait

- Code de D adapté à l'interface du dépôt (`segment(tile, **params)`, tuile ou tableau de bandes) et testé sur tuiles synthétiques : v1 (MNDWI), v2 (morphologie), v3 (seuil adaptatif, modes tuile et local), v5 (cumul).
- Évaluation par les outils officiels (`evaluate.py`, `compare.py`) vérifiée de bout en bout sur des tuiles synthétiques. L'évaluation sur les vraies tuiles du lot de réglage a été faite ensuite : voir `J4_D.md`.

## 2. Comment le relancer (commandes exactes, depuis la racine du dépôt)

    python scripts/00_check_env.py
    python tests/test_methods_d.py
    python scripts/download_data.py data/splits/reglage.txt
    python scripts/lancer_d.py --split reglage --regler
    python src/compare.py --split reglage --baseline v0_commun --candidates v1 v2 v3_tuile v3_local v5 v4

Durée approximative : [à mesurer]    Machine utilisée : [OS, RAM, CPU/GPU]

## 3. Résultats obtenus (chiffres du journal.csv)

Aucun chiffre de D pour l'instant : à recopier depuis `results/journal.csv` après le lancement sur reglage.
Baseline v0_commun (journal) : IoU moy. 0,5052 ; médiane 0,5889 ; Dice moy. 0,6011 ; erreur de surface médiane 12,9 ha.

  Version | Split | IoU moy. | IoU médiane | Dice | Err. surface (ha) | Temps (ms/tuile)
  v1 / v2 / v3_tuile / v3_local / v5 | reglage | [..] | [..] | [..] | [..] | [..]

## 4. Décisions prises et pourquoi

- Baseline de comparaison : `v0_commun` (NDWI + seuil commun −0,11), décision du groupe. Le MNDWI reçoit lui aussi un seuil commun réglé sur reglage, pour isoler l'effet de l'indice.
- Seuil adaptatif ancré sur le seuil commun (écart maximal ±0,06) : Otsu seul échoue sur les tuiles pauvres en eau (`J2_C.md`). Ouverture morphologique désactivée par défaut (elle supprime les rivières de 1 à 2 pixels).
- Hypothèses testées : v1 (le SWIR réduit les fausses détections en zone bâtie), v2 (le nettoyage retire le bruit et les petits trous), v3 (un seuil adapté à la tuile ou au voisinage améliore l'IoU). Texte complet dans la colonne `hypothese` du journal.
- Verdict : non conclue pour toutes (pas encore évaluées). Gardée ou rejetée : à décider au jour 4, avec toutes les candidates (dont v4 de E) dans un seul appel de `compare.py`.

## 5. Pièges et problèmes connus

- `PROTOCOLE.md` (section 9) cite `--baseline v0`, mais `v0` est l'Otsu par tuile : la baseline officielle est `v0_commun`. À corriger dans le protocole.
- `lancer_d.py` règle le seuil MNDWI (`results/seuils_d.json`, à ajouter dans Git) et écrit dans le journal à chaque lancement : ne relancer que pour un réglage voulu. Il refuse le test et la Bolivie (après le gel : `evaluate.py --final`).
- Les temps sont désactivés par défaut (Colab n'est pas la machine de référence) ; ils se mesurent au jour 5, en une seule session.

## 6. Causes d'échec observées (pour la typologie)

- Aucune observée par D pour l'instant. Pistes : `J2_C.md` (Pakistan, Somalie) et `J3_E.md` (fausses alertes sur tuiles sans eau, p. ex. Paraguay_284928).

## 7. À faire ensuite (par le destinataire)

- Lancer `lancer_d.py --split reglage --regler` sur les vraies tuiles et recopier les chiffres dans la section 3.
- Régler au besoin les paramètres sur reglage uniquement (`--param`), noter les causes d'échec des pires tuiles, puis décider au jour 4 : configurer `v5_cumul.py` selon les décisions, geler et poser le tag `gel-v1`.

## 8. Ce que je ne sais pas / à vérifier

- Les valeurs par défaut des paramètres ne sont pas encore réglées. Le gain possible d'un seuil adaptatif est plafonné à environ 0,06 d'après l'oracle de C. Le choix tuile ou local reste à écrire dans `PROTOCOLE.md`.

## 9. Section du rapport rédigée

Fichier : report/sections/D.md    État : brouillon (résultats à compléter)
