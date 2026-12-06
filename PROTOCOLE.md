# Protocole figé (jour 1) : G2



Statut : données, partitions, métriques, méthodes et comparaison commune du lot de réglage documentées. Le gel final et l’évaluation test/Bolivie restent à réaliser ; voir les tâches de `CONTRIBUTIONS.md`.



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

- Mesure sur les 446 tuiles (scripts/02_aires_pixel.py, résultat dans data/aires_pixel.csv) : toutes en EPSG:4326 et 512 x 512 ; aire d'un pixel calculée sur l'ellipsoïde WGS84, de 0,00762 à 0,00992 ha selon la latitude (médiane 0,00905 ha ; Bolivie 0,00959 à 0,00972 ha).

- Une constante de 0,01 ha par pixel surestime donc les surfaces d'environ 10 % pour la tuile médiane et jusqu'à environ 31 % pour les tuiles les plus au nord (aire de 0,00762 ha).

- Décision à prendre avec B : aire fixe de 0,01 ha (à signaler comme approximation) ou aire calculée par tuile. À contrôler avec une méthode rigoureuse (par exemple pyproj).



## 6. Métriques par tuile
 
Calculées sur les pixels valides uniquement, avec TP, FP, FN, TN :
 
- **IoU** = TP / (TP + FP + FN) ; **Dice** = 2·TP / (2·TP + FP + FN).
- **Surface** prédite et réelle (ha) = nombre de pixels d'eau × aire du pixel de la tuile.
- **Biais signé** = surface prédite − surface réelle (positif = surestimation) ; **erreur absolue** (ha) = |biais| ; **erreur relative** (%) = erreur absolue / surface réelle.
- **Tuiles sans eau** :
  - aucune eau dans la vérité ni dans la prédiction : IoU et Dice sont **indéfinis (NaN)**, exclus des résumés d'IoU et de Dice ;
  - fausse alerte (eau prédite sans eau réelle) : IoU = 0, défini ;
  - l'erreur relative est indéfinie sans eau réelle ; l'erreur absolue reste définie et **toutes** les tuiles comptent dans l'erreur de surface absolue.
## 7. Résumé des scores sur un lot de tuiles
 
- IoU et Dice : moyenne, **médiane** et dispersion (écart interquartile) calculées tuile par tuile. L'**IoU global** (tous pixels cumulés) est rapporté à part.
- Erreur de surface (absolue en ha, relative en %) et biais : **moyenne et médiane** ; la médiane est la valeur de référence (robuste aux petites inondations). L'erreur relative n'est calculée que sur les tuiles avec eau.
- **Colonnes du journal** (`results/journal.csv`, colonnes fixées par le document) : `iou_moy`, `iou_mediane`, `iou_iqr`, `iou_globale`, `dice_moy`, `dice_mediane` comme ci-dessus ; `err_surface_abs_ha`, `err_surface_rel_pct` et `biais_ha` contiennent les **médianes** par tuile. Les moyennes, les effectifs et le nombre de fausses alertes sont ajoutés automatiquement à la fin de `commentaire`. Le journal n'est jamais réécrit : on ajoute une ligne.
- Toujours rapporter : nombre de tuiles, nombre de tuiles à IoU défini, nombre de tuiles sans eau et nombre de **fausses alertes sur tuiles sans eau**.
## 8. Comparaison statistique
 
- **Bootstrap** : rééchantillonnage des **tuiles** (jamais des pixels), avec remise, 10 000 tirages (`evaluation.bootstrap_n`), intervalle à 95 %, graine lue dans `config.yaml` (`seed`).
- **Gain** d'une version = **médiane des différences par tuile** (IoU de la version moins IoU de la baseline), sur les tuiles où l'IoU est défini des deux côtés. Ce n'est pas la différence des médianes.
- **Wilcoxon** apparié, bilatéral, version améliorée contre baseline, mêmes tuiles. Avec peu de tuiles les résultats sont à interpréter avec prudence (le test ne peut pas conclure avec très peu de tuiles).
- **Holm** : une seule famille par phase, soit toutes les versions candidates contre la baseline, comparées **ensemble en un seul appel**. Pour le réglage, la comparaison commune du 06/12/2026 comprend v1, v2, v3_tuile, v3_local, v5 et v4. Les lancements séparés antérieurs sont exploratoires. La famille du test sera distincte et réalisée une seule fois après le gel.
- **Mêmes tuiles pour tout le monde** : baseline et candidates doivent avoir exactement les mêmes tuiles (sinon erreur : exécution partielle) ; une tuile est écartée de la comparaison d'IoU si son IoU est indéfini dans au moins une série, et le nombre de tuiles écartées est affiché.
- **Critère de conservation** : une modification est gardée si le **gain d'IoU médian ≥ 0,02** (`evaluation.gain_iou_min`) et si la p-valeur de Wilcoxon corrigée par Holm est **< 0,05**. Ce critère est fixé avant la comparaison commune.
- **Garde-fou sur l'erreur de surface** : `compare_surface_errors` compare l'erreur absolue (ha) sur **toutes** les tuiles, y compris sans eau. Son verdict (améliorée / dégradée / sans différence nette) est rapporté à côté du critère, mais ne constitue pas un veto de conservation.
## 9. Chronométrage
 
- Mesuré : calcul des indices ou caractéristiques, segmentation, post-traitement, c'est-à-dire la fonction `segment(tile)` de la méthode. **Exclu : lecture disque** (les tuiles sont chargées avant chaque appel chronométré).
- Procédure (`evaluate.py`) : une passe **à vide** (c'est la passe d'évaluation), puis N répétitions chronométrées (N = 5 *(proposé)*, `evaluation.timing_repeats` dans `config.yaml`). Le temps d'une tuile est la **médiane** de ses N répétitions ; `temps_median_ms` du journal est la **médiane de ces temps sur toutes les tuiles du split**, en ms par tuile. Les temps par tuile sont dans la colonne `time_ms` de `results/per_tile/`.
- Mêmes réglages de threads pour toutes les versions : `n_threads` dans `config.yaml` (1 par défaut), appliqué avant le chargement de numpy.
- Toutes les versions doivent être chronométrées **dans une même session** sur la machine de référence indiquée dans `config.yaml` (`evaluation.reference_machine`), avec `n_threads: 1`. La machine retenue est **Tchactchouang** (Windows 11, Python 3.12.9), car DESKTOP-AE7F9NB est injoignable et les ressources processeur de Colab varient entre sessions. Le nom du processeur et l’environnement sont inscrits dans le journal. Le chronométrage officiel du test et de la Bolivie a été fait en une seule session sur cette machine, après le gel (voir « Décisions et écarts de fin de projet »).


## 10. Décisions validées avec B (remplacent les mentions « à confirmer » des sections 4 et 5)

- Tuiles sans eau : IoU indéfini (NaN) si la vérité et la prédiction n'ont aucune eau, ignoré du résumé de l'IoU ; IoU = 0 si la vérité n'a pas d'eau mais que la prédiction en contient (fausse alerte). L'erreur de surface est calculée pour toutes les tuiles. Règle validée par A et B.
- Comparaison des versions : en plus de l'IoU, on compare l'erreur de surface par tuile, pour que les fausses alertes sur tuiles sans eau soient visibles. B corrige align_by_tile en conséquence. Toutes les versions candidates sont comparées sur le même ensemble de tuiles.
- Correction de Holm : toutes les versions candidates passent dans un seul appel de compare_versions.
- Critère de conservation : gain = médiane, sur les tuiles, des différences d'IoU (version candidate moins baseline). Une version est conservée si ce gain est d'au moins 0,02 et si la p-valeur du test de Wilcoxon apparié, corrigée par Holm, est inférieure à 0,05. Ces seuils sont un choix du groupe, pas une valeur issue de la littérature.
- Surface en hectares : l'aire d'un pixel est calculée par tuile sur l'ellipsoïde WGS84 par `scripts/02_aires_pixel.py` et lue dans `data/aires_pixel.csv` (colonnes `tuile`, `partition`, `lat_centre`, `aire_pixel_ha`). La constante 0,01 ha n'est plus utilisée : elle surestimerait d'environ 31 % les surfaces des tuiles à 40 degrés de latitude.
- Résumé des erreurs de surface : moyenne et médiane (médiane ajoutée par B).

## 11. Limites et menaces à la validité

1. Événements partagés : train, valid et test contiennent les mêmes 10 pays. Un réglage sur valid reste plus favorable qu'un réglage sur un événement jamais vu. La Bolivie (15 tuiles, un seul événement) sert de test de généralisation, mais ses statistiques sont fragiles.
2. Nuages : les images n'ont pas de masque de nuages (README officiel). Nuages et ombres sont des causes d'échec probables, à documenter dans la typologie des échecs.
3. Classe « eau » : valeur 1 de LabelHand. À confirmer si elle inclut l'eau permanente. En attendant, on parle de « surface en eau », pas de « surface inondée ».
4. Qualité des annotations : LabelHand est annoté à la main ; son taux d'erreur n'est pas quantifié ici.
5. Petit échantillon : le test principal compte 90 tuiles. La Bolivie compte 15 tuiles et constitue un jeu de généralisation séparé ; les deux résultats ne sont pas fusionnés.
6. Nombre d'essais : chaque essai sur le réglage augmente le risque de gain dû au hasard. Les versions candidates sont comparées dans un même appel, avec correction de Holm.
7. Temps de calcul : à mesurer dans une seule session sur Tchactchouang (voir section 9). Les temps d'autres machines ne se comparent pas.


## Baseline (décision du groupe)

La baseline officielle est V0 à seuil NDWI commun : la valeur est dans `results/seuil_commun_v0.json`, fixée sur les tuiles de réglage. Le V0 Otsu par tuile n'est qu'une référence descriptive. Les comparaisons se font contre la baseline commune, avec la règle du §8 (gain médian d'IoU ≥ 0,02 et p de Wilcoxon corrigée Holm < 0,05).

Limite : le seuil est réglé et évalué sur les mêmes tuiles de réglage. Le test final, évalué une seule fois après le gel, donne la mesure sans biais.

## Noms de versions et lignes du journal (ajouté au jour 5)

| Nom actuel | Méthode | Anciens noms |
| --- | --- | --- |
| `v0_commun` | NDWI, seuil commun −0,11 (baseline officielle) | `V0` (variante seuil commun, J2), `v0_seuil_commun` |
| `v0_tuile` | NDWI, Otsu par tuile (référence descriptive) | `V0` (variante Otsu, J2), `v0`, `v0_otsu_tuile` |

- Le journal est append-only. Ses quatre premières lignes (version `V0`, auteur C) datent d'avant `evaluate.py` : leurs colonnes d'erreur de surface sont des **moyennes**, alors que les lignes produites par `evaluate.py` contiennent des **médianes**. Seules ces dernières servent aux comparaisons.
- La ligne `v0` du journal correspond à `v0_tuile` ; elle est conservée sous son nom d'origine.
- La ligne `v0_commun` du journal (commit `bb364a7-dirty`) a été produite avec du code non commité : elle n'a pas été remplacée : la passe officielle finale n'a produit que les lignes du test et de la Bolivie (commit propre). Les scores du réglage de cette ligne ont été revérifiés par le rejeu de `run_all.py` (scores identiques aux fichiers de `results/per_tile/`).
- Les CSV par tuile de l'ancien format sont dans `results/archive_j2/`.

## Décisions et écarts de fin de projet (06/12/2026)

- **Gel.** Le tag `gel-v1` a été posé le 06/12/2026, puis déplacé deux fois avant toute évaluation du test (dépôt non propre au premier tag, puis mise à jour de `run_all.py`). Il est resté sur le commit `f996f1e` ensuite. Le test et la Bolivie ont été évalués une seule fois, après ce dernier placement.
- **Décision.** La décision de gel et la passe finale ont été prises par une seule personne (A), les autres membres étant indisponibles. Il n'y a pas eu de validation collective.
- **Machine de référence.** Tchactchouang remplace DESKTOP-AE7F9NB (injoignable). Colab a été écarté, car ses ressources varient d'une session à l'autre.
- **Correctif après gel.** `run_all.py` force l'UTF-8 dans les sous-processus pour éviter un plantage d'affichage sur Windows. Ce correctif ne modifie ni les méthodes ni les paramètres.
- **Lignes de D dans le journal.** Les cinq lignes du 06/12/2026 (v1, v2, v3_tuile, v3_local, v5) ont été régénérées avec `evaluate.py` (aire de pixel par tuile), avec le commit `b6a0734-dirty` (code non commité au moment du lancement). Elles remplacent dans les faits les chiffres obtenus sur Colab, qui ne sont pas versionnés.
- **Journal.** Les anciennes lignes de C contiennent des moyennes pour les erreurs de surface, celles d'`evaluate.py` des médianes. Seules les secondes font référence.
