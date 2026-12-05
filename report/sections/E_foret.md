# Approche apprise : forêt aléatoire (E)

## Motivation
Les méthodes à seuil (NDWI, MNDWI + Otsu) n'utilisent qu'un ou deux canaux. Une forêt aléatoire exploite les 13 bandes Sentinel-2 et peut apprendre des signatures que les indices séparent mal (ombres, sol humide).

## Méthode
- Données : Sen1Floods11 v1.1 (Bonafilia et al., 2020), S2Hand 13 bandes L1C, masques LabelHand (1 eau, 0 non-eau, -1 sans donnée).
- Caractéristiques par pixel : 13 bandes, NDWI (B3, B8 ; McFeeters, 1996), MNDWI (B3, B11 ; Xu, 2006).
- Entraînement : sous-échantillon de [N] pixels par tuile sur les 252 tuiles de train.txt ; pixels à -1 exclus ; classes pondérées.
- Hyperparamètres fixés : [n_arbres] arbres, profondeur [..], threads [..], graine [..].
- Aucune tuile de réglage, de test ni de Bolivie dans l'entraînement. Limite : train, réglage et test partagent les mêmes 10 pays, donc l'approche apprise est favorisée sur le réglage ; la Bolivie (15 tuiles, un événement absent) sert de test de généralisation, avec des statistiques fragiles.

## Résultats (lot de réglage, puis test après gel-v1)
[tableau : IoU moy./médiane [IC95 % bootstrap sur les tuiles], Dice, erreur de surface (ha, aire de pixel par tuile), temps ms/tuile ; gain médian d'IoU vs baseline >= 0,02 et Wilcoxon + Holm p < 0,05 ; Bolivie à part]

## Limites et échecs
[typologie : nuages, ombres, bâti, sol humide ; un exemple visuel par cas]

## Répondre à la soutenance
1. Pourquoi : [..]  2. Gain et incertitude : [..]  3. Quand ça échoue : [..]
