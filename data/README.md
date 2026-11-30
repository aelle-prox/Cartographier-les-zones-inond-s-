\# Données : Sen1Floods11 (sous-ensemble annoté à la main)



\## Source

\- Jeu : Sen1Floods11 v1.1, Bonafilia et al. (2020), CVPR Workshops.

\- Dépôt officiel : https://github.com/cloudtostreet/Sen1Floods11

\- Bucket : gs://sen1floods11/v1.1/ (hébergé par Google Cloud Storage)



\## Ce qui est confirmé

| Information | Valeur | Source |

|---|---|---|

| Images utilisées | S2Hand : 446 tuiles Sentinel-2 niveau L1C | docs/README.md, section Data |

| Masques | LabelHand : 446 tuiles, valeurs -1 (pas de donnée), 0 (pas d'eau), 1 (eau) | README.md, section Dataset Information |

| Format | GeoTIFF 512 x 512, 13 bandes UInt16, réflectance (TOA) multipliée par 10 000 | README.md, section Dataset Information |

| Nuages | Pas de masque de nuages dans les images | README.md, section Dataset Information |

| Résolution et projection | 10 m au sol, EPSG:4326 | README.md, section Dataset Information |

| Bandes (indice = position) | 0:B1, 1:B2, 2:B3 (vert), 3:B4, 4:B5, 5:B6, 6:B7, 7:B8 (proche IR), 8:B8A, 9:B9, 10:B10, 11:B11 (SWIR-1), 12:B12 | README.md, ligne S2 |

| Taille téléchargée | S2Hand 971,42 Mio ; LabelHand 2,44 Mio | commande `gsutil du` |

| Fichiers copiés | 446 dans S2Hand, 446 dans LabelHand | commande `ls` + comptage |



\## Partitions officielles

Fichiers : gs://sen1floods11/v1.1/splits/flood\_handlabeled/

| Liste | Tuiles | Utilisation dans le projet (provisoire) |

|---|---|---|

| flood\_train\_data.csv | 252 | train.txt |

| flood\_valid\_data.csv | 89 | reglage.txt |

| flood\_test\_data.csv | 90 | test.txt |

| flood\_bolivia\_data.csv | 15 | gardée à part, jamais utilisée pour régler |



Total 446. Aucune tuile en double, aucun chevauchement entre les listes, tous les fichiers existent (contrôle fait par script).

Les listes officielles citent les fichiers S1Hand : nous gardons l'identifiant (ex. Ghana\_313799) et lisons S2Hand et LabelHand.

Événements (pays) : train, valid et test contiennent les mêmes 10 pays ; la Bolivie est absente des trois autres listes.



\## À confirmer

\- Si « eau » (valeur 1) inclut l'eau permanente (dossier JRCWaterHand séparé).

\- Conversion en hectares : images en degrés (EPSG:4326) avec 10 m annoncés au sol.

\- Rôle exact de la Bolivie et nombre d'« environ 100 tuiles » de l'énoncé (90 ou 105).

\- Décision valid = reglage



\## Retrouver les données (Windows ou autre machine)

Les données brutes ne sont jamais versionnées (data/raw/ est dans .gitignore).

Depuis Google Colab, avec un dossier de destination à adapter :

&#x20;   gsutil -m rsync -r gs://sen1floods11/v1.1/data/flood\_events/HandLabeled/S2Hand <dossier>/data/raw/S2Hand

&#x20;   gsutil -m rsync -r gs://sen1floods11/v1.1/data/flood\_events/HandLabeled/LabelHand <dossier>/data/raw/LabelHand

Vérification : 446 fichiers dans chaque dossier.

