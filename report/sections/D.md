# Section D : Améliorations de la baseline par traitement d'image

Auteur : D. Statut : brouillon (jour 4).
Les décisions viennent de la comparaison commune de toutes les candidates sur le lot de réglage (`src/compare.py`). Les statistiques descriptives ci-dessous proviennent du rejeu du 06/12/2026 ; la comparaison enregistrée dans `results/comparaison_officielle_reglage.txt` et le nouveau rejeu donnent les mêmes décisions.

## 1. Question posée

La baseline (NDWI avec un seuil commun) peut-elle être améliorée par des traitements d'image classiques, et à quel coût en temps de calcul ? Trois modifications sont testées chacune seule, contre la baseline, puis cumulées si elles sont retenues :

- v1 : remplacer le NDWI par le MNDWI ;
- v2 : nettoyer le masque par morphologie mathématique ;
- v3 : adapter le seuil à chaque tuile ou à chaque voisinage.

Une version cumulée, v5, regroupe les modifications retenues.

## 2. Point de départ : la baseline (travail de C)

- NDWI = (B3 − B8) / (B3 + B8), seuil commun de −0,11 réglé sur le lot de réglage (89 tuiles).
- Sur le lot de réglage (journal, version `v0_commun`) : IoU moyen 0,505, IoU médian 0,589, erreur de surface absolue médiane de 12,9 ha, 4,7 ms par tuile (temps mesuré avec `evaluate.py`, hors machine de référence). Le seuil d'Otsu calculé tuile par tuile donne un IoU moyen de 0,295 : il surestime l'eau sur les tuiles qui en contiennent peu. C'est pourquoi le seuil commun est la référence de D.
- Le seuil optimal par tuile a pour médiane −0,10 (quartiles −0,14 et −0,05). Avec un seuil choisi tuile par tuile grâce à la vérité (oracle), le gain possible reste d'environ 0,06 d'IoU : c'est un plafond optimiste pour tout seuil adaptatif.
- Les scores varient fortement selon le pays (IoU médian de 0,83 au Ghana, mais proche de 0 au Pakistan et en Somalie), cause non établie.

## 3. Méthodes

Toutes les méthodes respectent l'interface commune du dépôt : `segment(tile)` prend une tuile et renvoie un masque 0/1. Aucune n'utilise la vérité de la tuile ; elle ne sert qu'à régler le seuil commun, sur le lot de réglage.

### 3.1 v1 : MNDWI (Xu, 2006)

MNDWI = (B3 − B11) / (B3 + B11), calculé avec le vert (B3) et le SWIR-1 (B11). Hypothèse : le bâti et le sol nu réfléchissent davantage le SWIR que l'eau, donc le MNDWI devrait donner moins de fausses détections que le NDWI. Pour isoler l'effet de l'indice, le MNDWI reçoit lui aussi un seuil commun, réglé exactement comme celui de la baseline : grille de −0,5 à 0,5 par pas de 0,01, IoU moyen maximal sur le lot de réglage.

### 3.2 v2 : nettoyage morphologique

Appliqué au masque de la baseline, en trois étapes :

1. ouverture (désactivée par défaut, car elle supprime aussi les rivières de 1 à 2 pixels de large) ;
2. suppression des composantes d'eau de moins de 10 pixels ;
3. comblement des trous de moins de 10 pixels à l'intérieur de l'eau.

Hypothèse : le seuillage laisse des pixels isolés et des petits trous ; les corriger améliore l'IoU sans abîmer les grandes surfaces. Risque : supprimer de vraies petites mares sur les tuiles qui contiennent peu d'eau.

### 3.3 v3 : seuil adaptatif

Les deux variantes restent ancrées sur le seuil commun, car Otsu seul échoue sur les tuiles pauvres en eau :

- **par tuile** : seuil d'Otsu de la tuile, conservé seulement si l'histogramme présente deux populations (séparabilité d'au moins 0,80), sinon retour au seuil commun ; il est borné à ±0,06 autour du seuil commun ;
- **local** : seuil par pixel, égal à la moyenne de l'indice dans une fenêtre de 101 pixels, borné à ±0,06 autour du seuil commun.

Testé seul, v3 utilise le NDWI (seul le seuil change). Choix final entre « tuile » et « local » : à écrire dans `PROTOCOLE.md`.

### 3.4 v5 : cumul

Chaîne indice, puis seuil, puis nettoyage, avec uniquement les modifications qui passent le critère de conservation. Les options se changent sans modifier le code (`--option` de `scripts/lancer_d.py`). La version v5 évaluée au jour 3 regroupe les trois modifications (MNDWI, seuil adaptatif par tuile, nettoyage) à titre exploratoire : aucune modification n'étant retenue (section 5), il n'y a pas de cumul à figer.

### 3.5 Paramètres de départ

| Paramètre | Valeur | Rôle |
|---|---|---|
| marge_seuil | 0,06 | écart maximal autour du seuil commun |
| eta_min | 0,80 | séparabilité minimale pour garder le seuil d'Otsu |
| fenetre_locale | 101 px | taille de la fenêtre du seuil local |
| offset_local | 0,0 | décalage de la moyenne locale |
| rayon_ouverture | 0 | rayon de l'ouverture (0 = désactivée) |
| taille_min_objet | 10 px | petits objets supprimés |
| taille_min_trou | 10 px | petits trous comblés |

Ce sont des points de départ. Toute modification se fait sur le lot de réglage uniquement, et la valeur retenue est inscrite dans `config.yaml` et dans la colonne `parametres` du journal.

## 4. Protocole d'évaluation

- Les décisions se prennent sur le lot de réglage (89 tuiles). Le test (90 tuiles) n'est évalué qu'une fois, après le gel des méthodes et des paramètres (tag `gel-v1`).
- Gain = médiane, sur les tuiles, des différences d'IoU entre la version candidate et la baseline. Intervalle de confiance par bootstrap sur les tuiles ; test de Wilcoxon apparié, correction de Holm appliquée à toutes les versions candidates dans un seul appel.
- Critère de conservation (`PROTOCOLE.md`, section 9) : gain d'au moins 0,02 et p-valeur corrigée inférieure à 0,05. Ces seuils sont un choix du groupe, pas une valeur issue de la littérature.
- L'erreur de surface est comparée en plus de l'IoU, pour que les fausses alertes sur les tuiles sans eau restent visibles.
- Temps de calcul : médiane de plusieurs répétitions, chargement des fichiers exclu, sur la machine de référence.
- Outils : chaque version est évaluée avec `src/evaluate.py` (une version sur un split, ligne ajoutée au journal), puis toutes les candidates sont comparées à la baseline officielle `v0_commun` avec `src/compare.py`, en un seul appel (une seule famille de Holm, avec la forêt de E). `scripts/lancer_d.py` enchaîne ces appels pour les versions de D.

## 5. Résultats sur le lot de réglage

Comparaison officielle contre `v0_commun` : 80 tuiles comparées, 9 écartées (IoU indéfini dans au moins une série, surtout des tuiles sans eau), famille de Holm de 6 versions (celles de D et la forêt de E), 10 000 tirages bootstrap, seuil de gain 0,02, alpha 0,05.

| Version | Gain médian d'IoU [IC 95 %] | p (Holm) | Erreur de surface (réduction médiane, ha) | Décision |
|---|---|---|---|---|
| v1 MNDWI | −0,040 [−0,054 ; −0,008] | 0,326 | −1,68 (sans différence nette) | rejeter |
| v2 morphologie | −0,000 [−0,001 ; +0,000] | 0,326 | 0,00 (sans différence nette) | rejeter |
| v3 adaptatif (tuile) | +0,000 [+0,000 ; +0,000] | 0,328 | 0,00 (sans différence nette) | rejeter |
| v3 adaptatif (local) | −0,029 [−0,044 ; −0,003] | 0,002 | −13,19 (dégradée) | rejeter |
| v5 cumul exploratoire | −0,036 [−0,055 ; −0,010] | 0,326 | −0,98 (sans différence nette) | rejeter |
| v4 forêt aléatoire (E, pour mémoire) | +0,037 [+0,017 ; +0,073] | < 0,001 | +1,51 (améliorée) | garder |

| Version | IoU moyen | IoU médian | Dice moyen | Biais médian (ha) | Temps (ms/tuile) |
|---|---|---|---|---|---|
| v0_commun (baseline) | 0,505 | 0,589 | 0,601 | +1,1 | 4,7 |
| v1 MNDWI | 0,507 | 0,529 | 0,604 | +2,83 | non mesuré |
| v2 morphologie | 0,506 | 0,590 | 0,601 | 0,00 | non mesuré |
| v3 adaptatif (tuile) | 0,507 | 0,589 | 0,602 | +0,34 | non mesuré |
| v3 adaptatif (local) | 0,461 | 0,448 | 0,560 | +29,70 | non mesuré |
| v5 cumul exploratoire | 0,510 | 0,533 | 0,606 | +1,69 | non mesuré |

Les biais sont les médianes par tuile du journal. Les scores de ce tableau proviennent du rejeu commun du 06/12/2026 sous Python 3.12.9 ; les temps ne sont pas mesurés, car ce rejeu a été lancé avec `--no-timing`.

### Verdict par hypothèse

- **v1 (MNDWI) : non conservée ; dégradation probable.** Le gain médian est négatif (−0,040) et l'intervalle bootstrap est entièrement négatif [−0,054 ; −0,008], mais la p-valeur corrigée de Holm (0,326) ne permet pas de conclure à une différence statistiquement significative. La réduction moyenne de l'erreur de surface est positive alors que sa médiane est négative ; ce contraste doit être étudié sur les tuiles, sans en déduire une cause avant inspection.
- **v2 (morphologie) : sans effet.** Le gain médian est nul : avec les valeurs par défaut (objets et trous de moins de 10 pixels, sans ouverture), le masque de la baseline change très peu. Rejetée.
- **v3 par tuile : sans effet.** Le gain est nul sur la médiane, ce qui indique que le seuil adaptatif retombe presque toujours sur le seuil commun (garde-fou de séparabilité à 0,80). Cette explication n'est pas encore vérifiée : il faudrait compter les tuiles dont le seuil diffère du seuil commun.
- **v3 local : infirmée.** Dégradation de l'IoU (−0,029) et de l'erreur de surface (médiane −13 ha), significative après Holm. Cela correspond à la limite prévue : dans un grand plan d'eau, la moyenne locale monte et le seuil perd des pixels d'eau. Cause non vérifiée sur les images.
- **v5 (cumul) :** aucune modification n'ayant passé le critère, il n'y a pas de cumul retenu ; la version exploratoire qui combine les trois est moins bonne que la baseline.

### Conclusion

Aucune des modifications classiques testées par D ne remplit le critère de conservation (gain médian d'au moins 0,02 et p de Holm inférieure à 0,05). Pour les versions de D, la baseline NDWI avec seuil commun reste donc la référence sur ce lot, et la seule version conservée dans cette phase est la forêt aléatoire de E. Ce résultat est cohérent avec le plafond calculé par C (un seuil adaptatif idéal gagnerait au plus 0,06 d'IoU) : sur ces données, les erreurs du NDWI (nuages, ombres, sol humide, absence d'eau) ne se corrigent pas par un simple changement de seuil ou d'indice.

## 6. Analyse des échecs `[à compléter]`

Typologie à remplir avec un exemple visuel par catégorie : nuages, ombres, bâti, sol humide, eau permanente (si le protocole l'exclut de la classe « eau »). Pistes déjà identifiées par C : tuiles du Pakistan et de la Somalie, et tuiles avec moins de 1 % d'eau. À faire avec `results/per_tile/` : repérer les tuiles où v1 et v3 (local) perdent le plus par rapport à la baseline, puis regarder les images.

## 7. Limites

1. Le seuil commun est réglé et évalué sur les mêmes tuiles : les scores du lot de réglage sont optimistes. La validation sur le test et sur la Bolivie vient après le gel.
2. Train, réglage et test partagent les mêmes 10 pays : un réglage sur le lot de réglage reste plus favorable qu'un réglage sur un événement jamais vu.
3. Le plafond d'un seuil adaptatif est d'environ 0,06 d'IoU (oracle de C) : un gain faible est attendu et ne signale pas un défaut de la méthode.
4. Plus on essaie de réglages, plus le risque de gain dû au hasard augmente : les paramètres sont réglés en nombre limité et les versions sont comparées avec la correction de Holm.
5. Les images n'ont pas de masque de nuages ; nuages et ombres sont des causes d'échec probables.
6. Surfaces : l'aire du pixel est lue tuile par tuile dans `data/aires_pixel.csv` (`PROTOCOLE.md`, section 9). La baseline a été réévaluée avec `evaluate.py` (versions `v0` et `v0_commun`) : les comparaisons se font sur `results/per_tile/`, et non sur les premières lignes du journal écrites par `run_v0.py`, qui résument l'erreur de surface par la moyenne.
7. Le temps de calcul est mesuré sur une seule machine de référence ; il ne se compare pas d'une machine à l'autre.

## 8. Pour que le groupe travaille avec le même code

- Toute version expose `segment(tile)` et renvoie un masque 0/1 ; les fonctions de D réutilisent `io_tiles.py`, `metrics.py`, `stats.py` et les fonctions de `run_v0.py`.
- Les résultats par tuile sont dans `results/per_tile/` (un fichier par version) : la comparaison de toutes les versions, y compris v4 de E, se fait en une commande, avec une seule correction de Holm.
- Commandes (depuis la racine du dépôt) :

```
python tests/test_methods_d.py
python scripts/lancer_d.py --split reglage --regler     # règle le seuil MNDWI, évalue v1 à v5, compare (jour 3, exploratoire)
python src/compare.py --split reglage --baseline v0_commun --candidates v1 v2 v3_tuile v3_local v5 v4   # décision officielle (jour 4)
```

- La baseline à indiquer est `v0_commun` (seuil commun). La version `v0` est l'Otsu par tuile, qui n'est qu'une référence descriptive.

## 9. Références

Références complètes à vérifier avant la version finale :

- McFeeters (1996), indice NDWI.
- Xu (2006), indice MNDWI.
- Otsu (1979), méthode de seuillage.
- Bonafilia et al. (2020), jeu de données Sen1Floods11.

Déclaration de l'usage d'outils d'IA : à renseigner selon les règles du cours (`PROTOCOLE.md`, section 10, point 8).
