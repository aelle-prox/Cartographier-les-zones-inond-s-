# Passation — Jour 1 — A (Données et protocole)



Destinataire : C



## 1. Ce qui est fait

- Données Sen1Floods11 (S2Hand et LabelHand) téléchargées : 446 fichiers dans chaque dossier, sur le Drive personnel de A (non partageable).

- Listes officielles dans data/splits/officiel/ ; train.txt, reglage.txt et test.txt remplis (252, 89, 90) ; Bolivie (15) à part.

- data/README.md : faits vérifiés, sources, comptages, empreintes de contrôle. dev_sample : 10 identifiants dans data/dev_sample/dev_sample.txt.

- PROTOCOLE.md : sections 1 à 5 (données, pixels sans donnée, découpage, tuiles sans eau, hectares).



## 2. Comment le relancer

Les données brutes ne sont pas dans Git : il faut les télécharger (environ 974 Mio, ou seulement dev_sample). Depuis Colab, depuis la racine du dépôt :

    gsutil -m rsync -r gs://sen1floods11/v1.1/data/flood_events/HandLabeled/S2Hand data/raw/S2Hand

    gsutil -m rsync -r gs://sen1floods11/v1.1/data/flood_events/HandLabeled/LabelHand data/raw/LabelHand

Vérification : 446 fichiers dans chaque dossier, puis comparer les empreintes de data/README.md.

Pour dev_sample seul : copier les 10 tuiles listées (commande non testée par A).

Durée et machine : Windows pour Git, Google Colab pour les données.



## 3. Résultats obtenus

Aucune méthode évaluée. Faits mesurés : listes 252 / 89 / 90 / 15 sans doublon ni chevauchement ; tuiles sans eau 33 / 12 / 7 / 0 ; pixel de 0,00758 à 0,00991 ha sur 10 tuiles.



## 4. Décisions prises et pourquoi

- reglage = valid officiel, test = test officiel, Bolivie à part : décision provisoire de A, en attente de B.

- Références uniquement dans LabelHand (pas les étiquettes faibles automatiques).



## 5. Pièges et problèmes connus

- Les pixels à -1 sont exclus (présents dans la plupart des tuiles).

- Indices des bandes : B3 = 2, B8 = 7, B11 = 11 (l'indice n'est pas le numéro de la bande).

- Le pixel n'a pas toujours 0,01 ha (voir PROTOCOLE.md section 5).

- Les listes officielles citent S1Hand : on garde l'identifiant et on lit S2Hand et LabelHand.



## 6. Causes d'échec observées

Aucune : pas de méthode évaluée.



## 7. À faire ensuite (par C)

- Récupérer les données (section 2) ou au moins dev_sample.

- Lire PROTOCOLE.md puis lancer python scripts/00_check_env.py.

- Appliquer NDWI + Otsu sur reglage.txt, évaluer avec metrics.py, écrire handoff/J2_C.md.



## 8. Ce que je ne sais pas / à vérifier

- « Eau » = eau totale ou inondation seulement ; rôle de la Bolivie ; 90 ou 105 tuiles d'évaluation ; aire d'un pixel (fixe ou par tuile) ; règle pour les tuiles sans eau ; test de scripts/00_check_env.py (non fait par A).



## 9. Section du rapport rédigée

Aucune pour l'instant.

