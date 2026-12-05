# Protocole figé (jour 1) : G2

Version fusionnée le 05/12/2026 : sections 1 à 5, 10 à 13 par A ; sections 6 à 9 par B (reprises de `src/metrics.py`, `src/stats.py`, `src/evaluate.py`). Les règles des sections 4 et 6 à 8 sont validées par A et B. Les points encore ouverts sont rassemblés en section 12.

## 1. Données
- Jeu : Sen1Floods11 v1.1 (Bonafilia et al., 2020), sous-ensemble annoté à la main.
- Images : S2Hand, 446 tuiles Sentinel-2 niveau L1C, GeoTIFF 512 x 512, 13 bandes UInt16, réflectance multipliée par 10 000. Pas de masque de nuages.
- Masques : LabelHand, 446 tuiles. C'est la seule référence : les étiquettes faibles automatiques ne sont pas utilisées.
- Projection EPSG:4326 (mesurée sur les 446 tuiles) ; résolution annoncée de 10 m au sol.
- Indices des bandes (position dans le fichier, pas numéro de bande) : B3 vert = 2, B8 proche infrarouge = 7, B11 SWIR-1 = 11.
- Sources : README et docs/README de https://github.com/cloudtostreet/Sen1Floods11. Détails, comptages et empreintes de contrôle : data/README.md.

## 2. Classe « eau » et pixels sans donnée
- Valeurs du masque : 1 = eau, 0 = pas d'eau, -1 = pas de donnée (README officiel).
- Les pixels à -1 sont exclus de l'IoU, du Dice et des surfaces (prédite et réelle). Ils ne sont jamais comptés comme « pas d'eau ».
- Fréquence (comptage par script) : 205 des 252 tuiles d'entraînement, 70 des 89 de réglage, 74 des 90 de test et 14 des 15 de la Bolivie contiennent des pixels à -1.
- « Eau » = la valeur 1 de LabelHand. **[VÉRIFIÉ dans l'article]** Bonafilia et al. (2020) construisent les masques à la main en corrigeant la classification Sentinel-2 de référence, et écrivent que le jeu « flooded water » contient eau permanente et eau d'inondation. La valeur 1 est donc traitée comme eau permanente + eau d'inondation : le rapport parle de **« surface en eau »**, pas de « surface inondée ». Le README officiel ne le dit pas explicitement pour LabelHand : formulation à citer prudemment (« d'après Bonafilia et al. 2020 »).
- Conséquence : « eau permanente » n'est pas une cause d'échec « fausse alerte » dans la typologie ; un plan d'eau permanent manqué est une omission.

## 3. Découpage
- Source : listes officielles de gs://sen1floods11/v1.1/splits/flood_handlabeled/.
- train.txt = train officiel (252 tuiles) ; reglage.txt = valid officiel (89) ; test.txt = test officiel (90).
- La Bolivie (15 tuiles, un événement absent des autres listes) est gardée à part (data/splits/officiel/bolivia.txt). Elle ne sert jamais à régler ; ses scores sont rapportés séparément.
- Contrôles faits par script : aucun doublon, aucun chevauchement entre les listes, tous les fichiers existent.
- Limite : train, valid et test contiennent les mêmes 10 pays (événements). Un réglage sur valid reste plus favorable qu'un réglage sur un événement jamais vu.
- **Décision (A, à valider par le professeur)** : le test officiel (90 tuiles) correspond aux « environ 100 tuiles d'évaluation » ; la Bolivie (15 tuiles) n'est pas ajoutée au test. Elle est évaluée une seule fois, après le gel, et rapportée à part comme test de généralisation à un événement absent des autres listes.
- **Décision** : le valid officiel (89 tuiles) sert de lot de réglage (listes comparables à la littérature).
- Échantillon de développement : data/dev_sample/dev_sample.txt, 10 identifiants tirés de train (triés par part d'eau puis pris à intervalles réguliers, sans hasard).

## 4. Tuiles sans eau
- Tuiles sans aucun pixel d'eau dans la vérité : 33 (train), 12 (réglage), 7 (test), 0 (Bolivie).
- IoU indéfini (NaN) si la vérité et la prédiction n'ont aucune eau : la tuile est ignorée du résumé de l'IoU.
- IoU = 0 si la vérité n'a pas d'eau mais que la prédiction en contient (fausse alerte).
- L'erreur de surface est calculée pour toutes les tuiles.

## 5. Surface en hectares
- Surface = nombre de pixels d'eau valides x aire d'un pixel.
- L'aire d'un pixel est calculée par tuile sur l'ellipsoïde WGS84 (scripts/02_aires_pixel.py) et lue dans data/aires_pixel.csv (colonnes tuile, partition, lat_centre, aire_pixel_ha).
- Mesure sur les 446 tuiles : de 0,00762 à 0,00992 ha selon la latitude (médiane 0,00905 ha ; Bolivie 0,00959 à 0,00972 ha).
- La constante 0,01 ha ne doit plus être utilisée : elle surestime les surfaces d'environ 10 % pour la tuile médiane et jusqu'à environ 31 % pour les tuiles les plus au nord.
- Erreur de surface : absolue (ha), relative (%) et biais signé (prédit moins réel). Résumé par moyenne et médiane (la médiane, car l'erreur relative explose sur les tuiles presque sans eau).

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
- **Holm** : une seule famille par phase, soit toutes les versions candidates contre la baseline, comparées **ensemble en un seul appel** : `python src/compare.py --split reglage --baseline v0 --candidates v1 v2 v3 v4`. Les lancements partiels du jour 3 (chacun de son côté) sont **exploratoires** ; la décision officielle se prend au jour 4 avec toutes les candidates dans le même appel, puis une seconde fois (famille distincte) sur le test au jour 5.
- **Mêmes tuiles pour tout le monde** : baseline et candidates doivent avoir exactement les mêmes tuiles (sinon erreur : exécution partielle) ; une tuile est écartée de la comparaison d'IoU si son IoU est indéfini dans au moins une série, et le nombre de tuiles écartées est affiché.
- **Critère de conservation** *(proposé)* : une modification est gardée si le **gain d'IoU médian ≥ 0,02** (`evaluation.gain_iou_min`) et si la p-valeur de Wilcoxon corrigée par Holm est **< 0,05**. Ce seuil est fixé avant de voir les résultats.
- **Garde-fou sur l'erreur de surface** : `compare_surface_errors` compare l'erreur absolue (ha) sur **toutes** les tuiles, y compris sans eau, car une fausse alerte sur une tuile sans eau est invisible dans la comparaison d'IoU. Son verdict (améliorée / dégradée / sans différence nette) est affiché à côté du critère ; il ne décide pas de la conservation. **[À CONFIRMER : le groupe veut-il en faire un veto ?]**

## 9. Chronométrage
- Mesuré : calcul des indices ou caractéristiques, segmentation, post-traitement, c'est-à-dire la fonction `segment(tile)` de la méthode. **Exclu : lecture disque** (les tuiles sont chargées avant chaque appel chronométré).
- Procédure (`evaluate.py`) : une passe **à vide** (c'est la passe d'évaluation), puis N répétitions chronométrées (N = 5 *(proposé)*, `evaluation.timing_repeats` dans `config.yaml`). Le temps d'une tuile est la **médiane** de ses N répétitions ; `temps_median_ms` du journal est la **médiane de ces temps sur toutes les tuiles du split**, en ms par tuile. Les temps par tuile sont dans la colonne `time_ms` de `results/per_tile/`.
- Mêmes réglages de threads pour toutes les versions : `n_threads` dans `config.yaml` (1 par défaut), appliqué avant le chargement de numpy.
- Toutes les versions mesurées **en une seule session** (jour 5) sur la **machine de référence**, désignée dans `config.yaml` (`evaluation.reference_machine`) : `DESKTOP-AE7F9NB`. Caractéristiques relevées par `00_check_env.py` : OS Windows 11, CPU Intel64 Family 6 Model 78 Stepping 3 (4 cœurs logiques), RAM 8,4 Go, threads : 1 (`n_threads`), Python 3.12.4. `evaluate.py` avertit quand la machine courante n'est pas la machine de référence.

## 10. Baseline et améliorations prévues (liste écrite à l'avance)
- V0 : NDWI + Otsu par tuile, et NDWI + seuil commun réglé sur reglage.txt. Baseline de référence retenue par C : le seuil commun (J2_C.md), à confirmer par le groupe.
- V1 : MNDWI. V2 : nettoyage morphologique. V3 : seuil adaptatif (par tuile ou local, à définir par écrit par D avant les essais). V4 : forêt aléatoire pixel par pixel (E).
- Une hypothèse écrite par modification (D, E), avant de tester. Les modifications sont testées seules, puis cumulées, sur le lot de réglage.

## 11. Règles du jeu
- Les réglages se font sur reglage.txt, jamais sur le test. Le test n'est évalué qu'une seule fois, après le gel des méthodes (tag gel-v1).
- data/splits/ et PROTOCOLE.md ne se modifient plus, sauf accord de tout le groupe.
- Graine dans config.yaml. Surfaces en ha, temps en ms par tuile. Chemins relatifs uniquement.

## 12. Points encore à confirmer
- Bolivie hors du test (test = 90 tuiles) : décision de A de la section 3, à valider par le professeur.
- valid officiel = lot de réglage : décision retenue, à confirmer par le groupe.
- Veto sur l'erreur de surface (section 8) : le groupe en fait-il un critère de rejet ?
- Aires de pixel : contrôle avec une méthode indépendante (pyproj).
- Machine de référence (section 9) : celle de B est sous Python 3.12.4 alors que l'environnement commun est en 3.11 : à aligner.
- Baseline officielle : NDWI + Otsu par tuile ou NDWI + seuil commun (section 10).
- Découpage par événement pour l'approche apprise (E) : à fournir, sinon à citer comme limite.
- Usage d'outils d'IA : à déclarer selon les règles du cours (professeur).

## 13. Limites et menaces à la validité
1. Événements partagés entre train, valid et test (10 pays) : un réglage sur valid est plus favorable qu'un réglage sur un événement jamais vu. La Bolivie (15 tuiles, un seul événement) sert de test de généralisation, mais ses statistiques sont fragiles.
2. Nuages et ombres : pas de masque de nuages ; causes d'échec probables, à documenter dans la typologie.
3. Classe « eau » : eau permanente + eau d'inondation (d'après Bonafilia et al. 2020) ; on ne mesure pas la seule inondation.
4. Qualité des annotations : LabelHand est annoté à la main, taux d'erreur non quantifié.
5. Petit échantillon : 90 tuiles de test ; intervalles de confiance prudents.
6. Nombre d'essais : chaque essai sur le réglage augmente le risque de gain dû au hasard ; Holm et un seul appel de comparaison limitent ce risque.
7. Temps de calcul : une seule machine de référence ; les temps d'autres machines ne se comparent pas.
8. Aire de pixel : calculée sur l'ellipsoïde WGS84 à partir de la latitude de la tuile, pas d'un contrôle indépendant.
