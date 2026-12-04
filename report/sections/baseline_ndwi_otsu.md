# 3. Mise en place de la baseline : NDWI et seuillage

## 3.1. Objectif

L'objectif de cette étape est de construire une première méthode de détection des surfaces en eau à partir des images Sentinel-2 du jeu de données Sen1Floods11. Cette méthode constitue la baseline à laquelle seront comparées les améliorations proposées dans les étapes suivantes du projet.

Conformément au protocole expérimental, deux variantes sont étudiées sur le lot de réglage (`reglage`) :

- une segmentation utilisant le seuil d'Otsu calculé indépendamment pour chaque tuile ;
- une segmentation utilisant un seuil commun calibré sur l'ensemble du lot de réglage.

Les deux variantes reposent sur le même indice spectral, le NDWI.

## 3.2. Méthode utilisée

### 3.2.1. Calcul du NDWI

Le Normalized Difference Water Index (NDWI) est utilisé pour mettre en évidence les surfaces en eau à partir de la différence de comportement spectral entre le vert et le proche infrarouge.

L'indice est calculé selon la formule :

\[
NDWI = \frac{Green-NIR}{Green+NIR}
\]

Dans les images Sentinel-2 utilisées, les bandes B3 (vert) et B8 (proche infrarouge) sont employées.

Le calcul est effectué pixel par pixel. Les pixels sans données sont exclus de l'évaluation.

### 3.2.2. Variante 1 : seuil d'Otsu par tuile

La première variante applique la méthode d'Otsu indépendamment à chaque tuile.

Pour chaque image :

1. Le NDWI est calculé.
2. La distribution des valeurs de NDWI est analysée.
3. La méthode d'Otsu détermine automatiquement un seuil propre à la tuile.
4. Les pixels sont classés en deux catégories selon ce seuil : eau et non-eau.

Cette approche permet d'adapter le seuil aux caractéristiques de chaque image, sans imposer une valeur identique à toutes les tuiles.

### 3.2.3. Variante 2 : seuil commun calibré sur le lot de réglage

La seconde variante utilise un seuil unique pour toutes les tuiles.

Le seuil est déterminé à partir du lot de réglage, puis appliqué aux différentes images de ce même lot. La calibration réalisée a donné la valeur suivante :

\[
T = -0,11
\]

La classification est ensuite effectuée en comparant les valeurs du NDWI à ce seuil commun.

Cette approche permet de simplifier le traitement et d'obtenir une règle de segmentation identique pour toutes les images.

## 3.3. Protocole expérimental

Les deux variantes ont été exécutées sur les 89 tuiles disponibles dans le lot `reglage`.

Les performances sont évaluées à partir des métriques suivantes :

- **IoU (Intersection over Union)** : mesure le recouvrement entre la prédiction et le masque de référence.
- **Dice** : mesure également le recouvrement entre les deux masques.
- **Erreur de superficie** : compare la superficie en eau prédite à celle du masque de référence.
- **Biais de superficie** : différence signée entre la superficie prédite et la superficie réelle.

Les superficies sont exprimées en hectares. Le calcul utilise la superficie réelle d'un pixel associée à chaque tuile, plutôt qu'une valeur fixe supposée identique pour toutes les images.

### Protocole de mesure du temps

Le temps de lecture des fichiers sur le disque est exclu du chronométrage.

Pour chaque tuile et chaque méthode :

1. Une première exécution est effectuée à vide afin de permettre l'échauffement.
2. Plusieurs exécutions chronométrées sont réalisées.
3. La médiane des temps mesurés est retenue.

Le temps rapporté correspond au traitement effectué par la fonction de segmentation, comprenant le calcul du NDWI et la classification. Google Colab est retenu comme environnement de référence du groupe pour les chronométrages. Les mesures présentées ont été réalisées dans une session Colab disposant de deux processeurs logiques, avec les bibliothèques numériques limitées à un thread. Les variantes ont été exécutées dans la même session. Le modèle de processeur et les ressources attribuées par Colab devront être consignés à chaque session.

## 3.4. Résultats expérimentaux

Les résultats obtenus sur le lot de réglage sont présentés dans le tableau suivant.

| Indicateur | Otsu par tuile | Seuil commun |
| --- | ---: | ---: |
| Seuil | Variable | -0,11 |
| Nombre de tuiles traitées | 89 | 89 |
| Nombre de tuiles avec IoU défini | 86 | 83 |
| IoU moyen | 0,295 | **0,505** |
| IoU médian | 0,084 | **0,589** |
| Dice moyen | 0,356 | **0,601** |
| Erreur absolue de superficie moyenne (ha) | 525,61 | **83,77** |
| Biais de superficie (ha) | +509,48 | **+62,46** |
| Temps médian par tuile (ms) | 6,686 | **1,503** |

*Source : résultats enregistrés dans les fichiers CSV par tuile et dans le journal d'expériences du projet.*

## 3.5. Analyse et interprétation

Les résultats montrent une différence notable entre les deux variantes.

La méthode utilisant un seuil commun obtient un IoU moyen de 0,505, contre 0,295 pour la méthode d'Otsu par tuile. L'IoU médian passe également de 0,084 à 0,589. Le Dice moyen suit la même tendance, avec une valeur de 0,601 pour le seuil commun contre 0,356 pour Otsu par tuile.

Concernant l'estimation des superficies en eau, la méthode d'Otsu par tuile présente un biais positif de 509,48 ha, ce qui traduit une surestimation globale. Avec le seuil commun, ce biais diminue à 62,46 ha. L'erreur absolue moyenne de superficie diminue également, passant de 525,61 ha à 83,77 ha.

Enfin, le seuil commun présente un temps médian de 1,503 ms par tuile, contre 6,686 ms pour Otsu par tuile. Il est donc environ quatre fois plus rapide dans l'environnement de calcul utilisé.

Sur les indicateurs mesurés, la variante à seuil commun constitue ainsi la meilleure des deux baselines expérimentées.

## 3.6. Limites de l'expérimentation

Plusieurs précautions doivent être prises dans l'interprétation de ces résultats.

Premièrement, le seuil commun de -0,11 a été calibré sur le lot `reglage`, puis évalué sur ce même lot. Les performances obtenues ne constituent donc pas une mesure indépendante de sa capacité de généralisation.

Deuxièmement, toutes les tuiles traitées ne disposent pas d'un IoU défini. Le résumé de cette métrique repose sur 86 tuiles pour Otsu et 83 pour le seuil commun. Les tuiles sans pixels valides ou pour lesquelles l'IoU est indéfini ne doivent pas être interprétées comme des évaluations ordinaires.

Troisièmement, les temps de calcul dépendent de l'environnement matériel. Google Colab constitue l'environnement de référence commun retenu. Les ressources matérielles pouvant varier d'une session à l'autre, elles devront être consignées et les méthodes comparées dans une même session.

Une évaluation indépendante sera nécessaire pour apprécier la capacité de généralisation de la méthode, notamment lors de l'évaluation finale sur le lot de test, qui ne doit intervenir qu'après le gel des méthodes et des paramètres.

## 3.7. Conclusion

Cette première expérimentation a permis de construire et de mesurer deux variantes de la baseline NDWI.

Sur le lot de réglage, le seuil commun calibré à -0,11 obtient de meilleurs résultats que le seuil d'Otsu calculé indépendamment sur chaque tuile, aussi bien en termes de recouvrement des masques que d'estimation des superficies. Il présente également un temps de traitement inférieur.

La variante à seuil commun est donc retenue comme référence provisoire pour les comparaisons avec les méthodes améliorées qui seront développées dans la suite du projet. Sa performance devra toutefois être confirmée lors de l'évaluation indépendante sur le lot de test.
