# Protocole figé (jour 1) : G2



Statut : sections 1 à 5 rédigées par A. Les points marqués « à confirmer » ne sont pas définitifs.



## 1. Données

- Jeu : Sen1Floods11 v1.1 (Bonafilia et al., 2020), sous-ensemble annoté à la main.

- Images : S2Hand, 446 tuiles Sentinel-2 niveau L1C, GeoTIFF 512 x 512, 13 bandes UInt16, réflectance multipliée par 10 000. Pas de masque de nuages.

- Masques : LabelHand, 446 tuiles.

- Résolution : 10 m annoncés au sol, projection EPSG:4326 (confirmé sur 10 tuiles, voir section 5).

- Indices des bandes (position dans le fichier) : B3 vert = 2, B8 proche infrarouge = 7, B11 SWIR-1 = 11.

- Sources : README et docs/README du dépôt https://github.com/cloudtostreet/Sen1Floods11

- Détails, comptages et empreintes de contrôle : data/README.md



## 2. Classe « eau » et pixels sans donnée

- Valeurs du masque : 1 = eau, 0 = pas d'eau, -1 = pas de donnée (README officiel).

- Règle : les pixels à -1 sont exclus de l'IoU, du Dice et des surfaces (prédite et réelle). Ils ne sont jamais comptés comme « pas d'eau ».

- Fréquence (comptage par script sur les masques) : 205 des 252 tuiles d'entraînement, 70 des 89 de réglage, 74 des 90 de test et 14 des 15 de la Bolivie contiennent des pixels à -1.

- Définition de « eau » : la valeur 1 de LabelHand. À confirmer : si elle regroupe eau permanente et eau d'inondation (l'eau permanente JRC est un dossier séparé, JRCWaterHand). En attendant, le rapport parle de « surface en eau » et non de « surface inondée ».



## 3. Découpage

- Source : listes officielles de gs://sen1floods11/v1.1/splits/flood_handlabeled/

- train.txt = train officiel (252 tuiles) ; reglage.txt = valid officiel (89) ; test.txt = test officiel (90).

- La Bolivie (15 tuiles, un événement absent des autres listes) est gardée à part dans data/splits/officiel/bolivia.txt. Elle ne sert jamais à régler. Ses scores sont rapportés séparément.

- Contrôles faits : aucun doublon, aucun chevauchement entre les listes, tous les fichiers existent.

- Limite à écrire dans le rapport : train, valid et test contiennent les mêmes 10 pays (événements). Un réglage sur valid reste un peu plus favorable qu'un réglage sur un événement jamais vu.

- Les réglages se font sur reglage.txt. Le test n'est évalué qu'une seule fois, après le gel des méthodes.

- À confirmer : rôle de la Bolivie, et « environ 100 tuiles d'évaluation » = 90 ou 105.



## 4. Tuiles sans eau (proposition de B, à valider)

- Tuiles sans aucun pixel d'eau dans la vérité : 33 (train), 12 (réglage), 7 (test), 0 (Bolivie).

- Proposition : IoU indéfini (NaN) si aucune eau ni dans la vérité ni dans la prédiction, ignoré du résumé de l'IoU ; l'erreur de surface est calculée pour toutes les tuiles. À confirmer : cas où la vérité n'a pas d'eau mais la prédiction en a.



## 5. Surface en hectares

- Mesure sur les 10 tuiles de data/dev_sample/ : EPSG:4326, pixel de 0,0000898 degré, aire estimée de 0,00758 à 0,00991 ha selon la latitude, avec une formule sphérique simplifiée.

- Une constante de 0,01 ha par pixel surestime donc les surfaces (jusqu'à environ 24 % vers 40 degrés de latitude).

- Décision à prendre avec B : aire fixe de 0,01 ha (à signaler comme approximation) ou aire calculée par tuile. À contrôler avec une méthode rigoureuse (par exemple pyproj).



## 6. Autres sections (hors périmètre de A)

- Baseline (Otsu par tuile ou seuil commun), formules de comparaison, bootstrap et Wilcoxon, chronométrage, améliorations prévues et critère de conservation : à compléter par B, C et le groupe.

