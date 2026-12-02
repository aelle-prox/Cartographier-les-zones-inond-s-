[J1_B.md](https://github.com/user-attachments/files/35643962/J1_B.md)
# Passation — Jour 1 — B (Évaluation et statistiques)

Destinataire : C 

## 1. Ce qui est fait 

- `src/metrics.py` écrit et testé : IoU, Dice, surface (ha), erreur absolue/relative, biais signé, résumé multi-tuiles (colonnes du journal).
- `scripts/00_check_env.py` écrit : vérifie Python, paquets, structure du dépôt, `config.yaml` et l'auto-test des métriques.
- Pas encore fait : test sur les 5 machines.

## 2. Comment le relancer (commandes exactes, depuis la racine du dépôt)

    python scripts/00_check_env.py
    python src/metrics.py

Durée approximative : 1 min   

## 3. Résultats obtenus (chiffres du journal.csv)

Aucun chiffre : pas de méthode évaluée, `journal.csv` pas encore ouvert. Auto-test de `metrics.py` OK (exemple 4×4 calculé à la main).

## 4. Décisions prises et pourquoi

- Hypothèse testée : les formules des métriques sont correctes. Verdict : confirmée (auto-test). Gardée.
- Conventions provisoires, à valider avec A : sans donnée = -1, pixel = 0,01 ha, IoU indéfini (NaN) si aucune eau ni dans la vérité ni dans la prédiction (ignoré du résumé), erreur de surface résumée par moyenne sur les tuiles.

## 5. Pièges et problèmes connus

- `NODATA_VALUE` et `PIXEL_AREA_HA` dans `metrics.py` ne sont pas vérifiés dans la documentation de Sen1Floods11.
- `pred` et `truth` doivent avoir la même taille, sinon erreur. Les pixels sans donnée de `truth` sont exclus de tout.

## 6. Causes d'échec observées (pour la typologie)

Aucune : pas encore de méthode évaluée.

## 7. À faire ensuite (par le destinataire)

- Lancer `python scripts/00_check_env.py` puis `python src/metrics.py` avant de commencer.
- Appliquer NDWI + Otsu sur le lot de réglage avec l'interface figée (une fonction qui prend une tuile et renvoie un masque binaire).
- Évaluer chaque tuile avec `metrics.evaluate_tile`, résumer avec `metrics.summarize_tiles`, puis écrire `handoff/J2_C.md`.

## 8. Ce que je ne sais pas / à vérifier

Valeur des pixels sans donnée, taille exacte d'un pixel, règle pour les tuiles sans eau, classe « eau » (totale ou inondation seulement) : à confirmer avec A dans `PROTOCOLE.md`.


