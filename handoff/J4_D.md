# Passation — Jour 4 — D (Améliorations par traitement d'image)

Destinataire : B, C    Date/heure de fin : [à compléter]

## 1. Ce qui est fait

- Les 5 versions de D évaluées sur les 89 tuiles du lot de réglage (`lancer_d.py`), puis comparées à `v0_commun` avec la forêt de E dans un seul appel de `compare.py` (famille de Holm de 6 versions).
- Décision selon le critère de `PROTOCOLE.md` (gain médian d'IoU ≥ 0,02 et p Holm < 0,05) : aucune version de D n'est conservée.

## 2. Comment le relancer (commandes exactes, depuis la racine du dépôt)

    python scripts/lancer_d.py --split reglage --regler
    python scripts/lancer_d.py --split reglage --comparer-seulement

Durée approximative : [à mesurer]    Machine utilisée : Google Colab (Linux, [RAM], Python [..])

## 3. Résultats obtenus (chiffres du journal.csv)

Comparaison à `v0_commun` : 80 tuiles comparées, 9 écartées.
  v1 : gain −0,040 [−0,054 ; −0,008], p Holm 0,326, rejeter
  v2 : gain −0,000 [−0,001 ; +0,000], p Holm 0,326, rejeter
  v3_tuile : gain +0,000 [+0,000 ; +0,000], p Holm 0,328, rejeter
  v3_local : gain −0,029 [−0,044 ; −0,003], p Holm 0,002, rejeter (surface dégradée, −13 ha)
  v5 (exploratoire) : gain −0,036 [−0,055 ; −0,010], p Holm 0,326, rejeter
  v4 (E, pour mémoire) : gain +0,037 [+0,017 ; +0,073], p Holm < 0,001, garder
IoU moy. / médiane : v0_commun 0,505 / 0,589 ; v3_local 0,461 / 0,448 ; v5 0,510 / 0,533 ; v1, v2, v3_tuile [..] (journal).

## 4. Décisions prises et pourquoi

- Hypothèses : v1 non confirmée, v2 et v3_tuile sans effet, v3_local infirmée. Toutes rejetées selon le critère écrit d'avance.
- Pas de cumul : aucune modification n'est retenue, donc `v5_cumul.py` n'est pas figé comme candidate. Les fichiers restent dans le dépôt comme résultats négatifs documentés.

## 5. Pièges et problèmes connus

- Le gain nul de v3_tuile suggère que son garde-fou renvoie presque toujours au seuil commun : non vérifié (pas de comptage des tuiles dont le seuil change).
- Chaque essai supplémentaire sur reglage augmente le risque de gain dû au hasard : tout nouveau réglage doit être noté et comparé avec la même famille de Holm.

## 6. Causes d'échec observées (pour la typologie)

- Pas encore regardées sur les images. Pistes : tuiles où v1 et v3_local perdent le plus (voir `results/per_tile/`), tuiles sans eau (9 écartées de la comparaison d'IoU).

## 7. À faire ensuite (par le destinataire)

- Le groupe décide si les versions rejetées sont aussi évaluées sur le test (une seule fois, après le gel) pour le graphique performance contre temps, une ligne par version.
- Gel des méthodes et tag `gel-v1` (groupe) ; mesure des temps au jour 5 sur la machine de référence.

## 8. Ce que je ne sais pas / à vérifier

- Pourquoi le MNDWI baisse l'IoU alors qu'il réduit la moyenne de l'erreur de surface (+36 ha) : à regarder sur les images.

## 9. Section du rapport rédigée

Fichier : report/sections/D.md    État : brouillon (tableaux à compléter depuis le journal, analyse des échecs à faire)
