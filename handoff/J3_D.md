

Destinataire : E

## 1. Ce qui est fait

- Code écrit et testé sur tuiles synthétiques : v1 (MNDWI), v2 (morphologie), v3 (seuil adaptatif, modes tuile et local), v5 (cumul), `scripts/run_d.py`, `tests/test_methods_d.py`.
- Pas encore fait : évaluation sur les vraies tuiles du lot de réglage (données pas encore téléchargées au moment d'écrire cette note).

## 2. Comment le relancer (commandes exactes, depuis la racine du dépôt)

    python scripts/00_check_env.py
    python tests/test_methods_d.py
    python scripts/download_data.py data/splits/reglage.txt
    python scripts/run_d.py --version all --split reglage
    python scripts/run_d.py --comparer --split reglage

Durée approximative : [à mesurer]    Machine utilisée : [OS, RAM, CPU/GPU]

## 3. Résultats obtenus (chiffres du journal.csv)

Aucun chiffre pour l'instant : à recopier depuis `results/journal.csv` après le premier lancement sur reglage.

  Version | Split | IoU moy. | IoU médiane | Dice | Err. surface (ha) | Temps (ms/tuile)
  V1 mndwi | reglage | [..] | [..] | [..] | [..] | [..]
  V2 morpho | reglage | [..] | [..] | [..] | [..] | [..]
  V3 adaptatif_tuile / adaptatif_local | reglage | [..] | [..] | [..] | [..] | [..]
  V5 cumul | reglage | [..] | [..] | [..] | [..] | [..]

## 4. Décisions prises et pourquoi

- Baseline de comparaison : NDWI + seuil commun (−0,11), retenue par C dans `J2_C.md`. Le MNDWI reçoit lui aussi un seuil commun réglé sur reglage, pour isoler l'effet de l'indice.
- Seuil adaptatif ancré sur le seuil commun (écart maximal ±0,06) : Otsu seul échoue sur les tuiles pauvres en eau (`J2_C.md`). Ouverture morphologique désactivée par défaut (elle supprime les rivières de 1 à 2 pixels).
- Hypothèses testées : V1 (le SWIR réduit les fausses détections en zone bâtie), V2 (le nettoyage retire le bruit et les petits trous), V3 (un seuil adapté à la tuile ou au voisinage améliore l'IoU). Texte complet dans la colonne `hypothese` du journal.
- Verdict : non conclue pour les trois (pas encore évaluées). Gardée ou rejetée : à décider au jour 4 avec `--comparer` (gain d'IoU médian ≥ 0,02 et p Holm < 0,05, `PROTOCOLE.md` section 9).

## 5. Pièges et problèmes connus

- Le premier lancement sur reglage règle le seuil MNDWI et écrit `results/seuils_d.json` : à ajouter dans Git pour que E retrouve les mêmes chiffres.
- Ne jamais évaluer sur le test avant le gel (`--autoriser-test` obligatoire). Les paramètres se règlent avec `--param`, sur reglage seulement.
- Les surfaces utilisent encore 0,01 ha par pixel (comme `run_v0.py`), alors que `PROTOCOLE.md` section 9 prévoit l'aire par tuile : à régler avec B.

## 6. Causes d'échec observées (pour la typologie)

- Aucune observée par D pour l'instant. Voir `J2_C.md` (Pakistan, Somalia) ; à compléter après le premier lancement.

## 7. À faire ensuite (par le destinataire)

- Télécharger le lot de réglage, lancer `run_d.py --version all --split reglage`, puis `--comparer`, et recopier les chiffres dans la section 3.
- Noter les causes d'échec (nuage, ombre, bâti, sol humide) pour les tuiles les plus mal classées, et régler au besoin les paramètres sur reglage.
- Au jour 4 : finaliser, décider garder ou rejeter, configurer `v5_cumul.py` selon les décisions, geler et poser le tag `gel-v1`.

## 8. Ce que je ne sais pas / à vérifier

- Les valeurs par défaut des paramètres ne sont pas encore réglées. Le gain possible d'un seuil adaptatif est plafonné à environ 0,06 d'après l'oracle de C. Le choix tuile ou local reste à écrire dans `PROTOCOLE.md`.