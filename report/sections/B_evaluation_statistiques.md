# Protocole d'évaluation et méthodes statistiques

## Métriques par tuile
Les métriques sont calculées sur les pixels valides uniquement : les pixels sans donnée (valeur −1 du masque) sont exclus de l'IoU, du Dice et des surfaces. Avec TP, FP et FN les pixels d'eau bien classés, faussement classés eau et manqués : IoU = TP / (TP + FP + FN) et Dice = 2·TP / (2·TP + FP + FN).

La surface en eau est le nombre de pixels d'eau valides multiplié par l'aire du pixel de la tuile. Cette aire est calculée sur l'ellipsoïde WGS84 (de 0,00762 à 0,00992 ha selon la latitude) et non fixée à 0,01 ha : cette constante surestimerait les surfaces d'environ 10 % pour la tuile médiane et jusqu'à environ 31 % pour les tuiles les plus au nord. L'erreur de surface est exprimée en biais signé (prédit moins réel), en erreur absolue (ha) et en erreur relative (%), cette dernière n'étant définie que pour les tuiles contenant de l'eau.

## Tuiles sans eau
L'IoU est indéfini (exclu des résumés) si ni la vérité ni la prédiction ne contiennent d'eau, et vaut 0 en cas de fausse alerte (eau prédite sans eau réelle). L'erreur de surface est calculée sur toutes les tuiles, car une fausse alerte est invisible dans la comparaison d'IoU. Le lot de réglage compte 12 tuiles sans eau sur 89.

## Résumé des scores
Pour chaque version, l'IoU et le Dice sont résumés par la moyenne, la médiane et l'écart interquartile, calculés tuile par tuile ; l'IoU global (pixels cumulés, dominé par les grandes tuiles) est rapporté à part. Pour la surface, la médiane est la valeur de référence, car elle est robuste aux petites inondations.

## Comparaison statistique
Les tuiles étant l'unité d'observation, le bootstrap rééchantillonne les tuiles avec remise (10 000 tirages, graine fixée dans `config.yaml`) et donne un intervalle à 95 %. Le gain d'une version est la médiane des différences d'IoU par tuile (version moins baseline) sur les tuiles où l'IoU est défini des deux côtés ; ce n'est pas la différence des médianes. Un test de Wilcoxon apparié bilatéral est appliqué sur les mêmes tuiles, avec la correction de Holm, toutes les candidates d'une phase étant comparées dans un seul appel.

Le critère de conservation, fixé avant de voir les résultats, est : gain médian d'IoU ≥ 0,02 et p corrigée < 0,05. Ces seuils sont un choix du groupe, pas une valeur issue de la littérature. Un garde-fou compare en outre l'erreur de surface absolue sur toutes les tuiles ; il est affiché avec le critère mais ne décide pas de la conservation.

## Chronométrage
On mesure la fonction de segmentation seule (indices, seuillage ou prédiction, post-traitement), lecture disque exclue. La passe d'évaluation sert d'exécution à vide, puis cinq répétitions chronométrées donnent, pour chaque tuile, un temps médian ; la valeur rapportée est la médiane sur les tuiles. Le nombre de threads est fixé à 1 et toutes les versions doivent être mesurées dans une seule session sur la machine de référence.

## Application à la baseline (lot de réglage)
Le seuil commun est comparé à Otsu par tuile sur 83 tuiles (6 écartées pour IoU indéfini) : gain médian d'IoU de +0,1087, IC à 95 % [+0,0350 ; +0,2160], p corrigée inférieure à 0,0001 ; la réduction de l'erreur de surface absolue est de 392,45 ha en médiane et de 441,84 ha en moyenne (p corrigée inférieure à 0,0001).

## Limites
Le seuil commun a été réglé et évalué sur le même lot : ces résultats sont exploratoires et seule l'évaluation sur le test les validera. Les partitions entraînement, réglage et test contiennent les mêmes pays ; avec 89 tuiles, les intervalles restent prudents. Les temps ne se comparent que dans une même session sur la même machine.

## Vérification du code
Les modules `metrics.py`, `stats.py`, `compare.py` et `evaluate.py` ont chacun un auto-test (exemple calculé à la main pour les métriques, tuiles fictives pour l'évaluation) exécuté par le test de démarrage.
