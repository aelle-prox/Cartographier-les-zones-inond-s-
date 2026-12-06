# Données et protocole d'évaluation

## 1. Données

Nous utilisons le sous-ensemble annoté à la main de Sen1Floods11 v1.1 (Bonafilia et al., 2020). Il compte 446 tuiles de 512 × 512 pixels : des images Sentinel-2 niveau L1C à 13 bandes (réflectance au sommet de l'atmosphère multipliée par 10 000, résolution de 10 m, projection EPSG:4326) et des masques de référence LabelHand. Dans les masques, 1 désigne l'eau, 0 l'absence d'eau et -1 l'absence de donnée. Les images ne comportent pas de masque de nuages. Nous n'utilisons que les références LabelHand, et non les étiquettes faibles produites automatiquement.

Trois bandes servent aux méthodes (indice = position dans le fichier, et non numéro de la bande) : B3 vert (2), B8 proche infrarouge (7) et B11 SWIR-1 (11).

**Partitions.** Nous reprenons les listes officielles et nous gardons les identifiants des tuiles, puisque les listes citent les fichiers S1Hand alors que nous lisons S2Hand et LabelHand. Aucune tuile n'est en double et aucune liste ne chevauche une autre.

| Usage dans le projet | Liste officielle | Tuiles | Sans eau | Avec pixels -1 |
|---|---|---|---|---|
| Entraînement (forêt) | train | 252 | 33 | 205 |
| Réglage et décisions | valid | 89 | 12 | 70 |
| Test (évalué une seule fois) | test | 90 | 7 | 74 |
| Généralisation (jamais utilisée pour régler) | Bolivie | 15 | 0 | 14 |

Un échantillon de développement de 10 tuiles, tirées du seul lot d'entraînement, sert à vérifier le code. Les tuiles sont triées par part d'eau croissante, puis prises à intervalles réguliers, sans hasard.

**Aires.** Un pixel ne vaut pas toujours 0,01 ha : les images sont en degrés. Nous calculons l'aire de chaque pixel pour les 446 tuiles (`data/aires_pixel.csv`, de 0,0076 à 0,0099 ha). Toutes les surfaces en hectares s'appuient sur ces aires, et non sur une valeur fixe.

**Reproductibilité des données.** Les données brutes ne sont pas versionnées. Elles se téléchargent depuis le bucket officiel avec `scripts/download_data.py`. Une empreinte SHA-256 de référence (S2Hand et LabelHand, 446 fichiers chacun) figure dans `data/README.md`.

## 2. Protocole

**Pixels sans donnée.** Les pixels à -1 sont exclus de toutes les métriques.

**Métriques.** Nous calculons l'IoU et le Dice par tuile, puis leur médiane, leur moyenne et leur écart interquartile. Nous calculons aussi une IoU globale, l'erreur de surface en hectares (absolue, relative et biais signé) et le temps de calcul par tuile. La tuile est l'unité statistique : les pixels d'une même tuile se ressemblent et ne sont pas indépendants.

**Tuiles sans eau.** L'IoU n'y est pas définie lorsque la référence ou la prédiction ne contient aucune eau. Ces tuiles sont donc écartées de la comparaison d'IoU (80 tuiles comparées sur 89 pour le lot de réglage). En revanche, l'erreur de surface est évaluée sur toutes les tuiles, ce qui évite de récompenser une méthode qui rate les tuiles sans eau.

**Baseline.** La baseline officielle est le NDWI à seuil commun (`v0_commun`), réglé sur le seul lot de réglage (seuil -0,11). Nous l'avons préférée à l'Otsu par tuile (IoU médian de 0,08 sur le réglage contre 0,59), qui est trop faible pour qu'un gain ait un sens. L'Otsu par tuile (`v0_tuile`) reste une référence descriptive, sans test statistique.

**Critère de conservation.** Le gain d'une version est la médiane, sur les tuiles, des différences d'IoU avec la baseline. Une version est conservée si ce gain atteint au moins 0,02 et si le test de Wilcoxon apparié, avec correction de Holm sur l'ensemble des candidates comparées en un seul appel, donne une p-valeur corrigée inférieure à 0,05. L'intervalle de confiance du gain est obtenu par bootstrap sur les tuiles (10 000 tirages). Un garde-fou sur l'erreur de surface, évaluée sur toutes les tuiles, signale les versions dont la surface se dégrade. Le seuil de 0,02 est une proposition du groupe et non une valeur normative.

**Gel et évaluation finale.** Les décisions se prennent sur le lot de réglage. Le tag `gel-v1` fige ensuite le code, et le test et la Bolivie ne sont évalués qu'une fois, avec toutes les versions ; `evaluate.py` refuse de les évaluer sans ce tag ou une seconde fois.

**Temps de calcul.** Tous les temps sont mesurés en une seule session sur une machine unique (Tchactchouang : Windows 11, Python 3.12.9, un seul thread). La machine initialement prévue étant injoignable, elle a été remplacée.

## 3. Limites

- Nous n'avons pas pu confirmer si la valeur 1 du masque inclut l'eau permanente ou seulement l'inondation.
- Les images sont en degrés avec 10 m annoncés au sol, d'où le calcul d'une aire par tuile.
- La décision de gel et la passe finale ont été prises par une seule personne, les autres membres étant indisponibles, sans validation collective.
- Le lot de réglage et la baseline ont été réglés sur les mêmes tuiles, ce qui favorise légèrement la baseline sur ce lot. Le critère est donc plus sévère pour les candidates.
- La Bolivie ne compte que 15 tuiles et sert seulement à observer la généralisation à un événement jamais vu.
