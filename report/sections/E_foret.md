# Approche apprise : forêt aléatoire (E)

## Motivation
Les méthodes à seuil (NDWI, MNDWI + Otsu) n'utilisent qu'un ou deux canaux. Une forêt aléatoire exploite les 13 bandes Sentinel-2 et peut apprendre des signatures que les indices séparent mal (ombres, sol humide).

## Méthode
- Données : Sen1Floods11 v1.1 (Bonafilia et al., 2020), S2Hand 13 bandes L1C, masques LabelHand (1 eau, 0 non-eau, -1 sans donnée).
- Caractéristiques par pixel : 13 bandes, NDWI (B3, B8 ; McFeeters, 1996), MNDWI (B3, B11 ; Xu, 2006).
- Entraînement : sous-échantillon de 199 043 pixels au total (environ 790 par tuile) sur les 252 tuiles de train.txt, dont 9,5 % d'eau ; pixels à -1 exclus ; classes pondérées.
- Hyperparamètres fixés : 100 arbres, profondeur 12, 5 pixels minimum par feuille, seuil de probabilité 0,5, 1 thread, graine 42.
- Aucune tuile de réglage, de test ni de Bolivie dans l'entraînement. Limite : train, réglage et test partagent les mêmes 10 pays, donc l'approche apprise est favorisée sur le réglage ; la Bolivie (15 tuiles, un événement absent) sert de test de généralisation, avec des statistiques fragiles.

## Résultats (lot de réglage ; test après gel-v1)
| Version | IoU moyen | IoU médiane | Dice moyen | Erreur de surface (ha, médiane) | Erreur relative |
|---|---|---|---|---|---|
| V0 seuil commun (baseline) | 0,505 | 0,589 | 0,601 | 12,9 | 26,8 % |
| V4 forêt aléatoire | 0,600 | 0,657 | 0,691 | 8,0 | 17,1 % |

Gain médian d'IoU par tuile de V4 sur la baseline : +0,035, IC à 95 % [+0,016 ; +0,073] (bootstrap sur les tuiles), p de Wilcoxon corrigé par Holm < 0,001, sur 81 tuiles (8 tuiles écartées car l'IoU est indéfini dans au moins une série). Le critère du protocole (gain médian ≥ 0,02 et p Holm < 0,05) est rempli ; le garde-fou sur l'erreur de surface est aussi satisfait (réduction médiane de 1,5 ha, p Holm = 0,004). Les surfaces utilisent l'aire de pixel propre à chaque tuile.
Temps : 1,35 s par tuile en médiane sur Colab (2 coeurs) ; cette mesure n'est pas comparable à la machine de référence Tchactchouang. Le rejeu local du 06/12/2026 avec scikit-learn 1.5.2 obtient IoU moyen 0,5998 et médian 0,657 ; une tuile (Ghana_895194) diffère du CSV de référence de E (Colab, scikit-learn 1.6.1) dans les prédictions de quelques pixels. La cause exacte n'est pas établie, et le contrôle strict de correspondance V4 échoue. Résultats sur le test et la Bolivie : à compléter après gel-v1.
Attention : le seuil de la baseline est réglé sur ces mêmes tuiles et la forêt est entraînée sur les mêmes pays ; ces chiffres sont donc exploratoires.

## Limites et échecs
- Les pires tuiles de V4 sont surtout des fausses alertes sur des tuiles sans eau (Paraguay_284928 : 174,6 ha prédits à tort ; Pakistan_336228 ; Paraguay_7894 ; Somalia_61368), et une petite surface d'eau manquée (Paraguay_252217, 2,7 ha). Sur le lot, V4 a 4 tuiles sans eau avec fausse alerte, contre 6 pour la baseline.
- La cause visuelle de chaque échec (nuage, ombre, bâti, sol humide) reste à confirmer sur les images : il n'y a pas de masque de nuages dans les données.
- Train, réglage et test partagent les mêmes 10 pays : les résultats du réglage sont favorables à la forêt.

## Répondre à la soutenance
1. Pourquoi : un seuil sur un seul indice ne sépare pas toujours l'eau de l'ombre ou du sol humide ; la forêt apprend sur 15 caractéristiques à partir des 252 tuiles d'entraînement.
2. Gain et incertitude : +0,035 d'IoU en médiane par tuile sur la baseline, IC à 95 % [+0,016 ; +0,073]. Le gain est modeste et la borne basse est sous le seuil de 0,02 ; il est mesuré sur le lot de réglage et doit être confirmé sur le test.
3. Quand ça échoue : surtout sur des tuiles sans eau ou à très petite surface d'eau, où quelques pixels mal classés donnent un IoU nul ; la cause exacte reste à vérifier sur les images.
