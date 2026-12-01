# Passation — Jour 2 — C (Baseline, erreur de surface)

Destinataire : D, E

## 1. Ce qui est fait
- V0 évaluée sur le lot de réglage (89 tuiles) : NDWI + Otsu par tuile, et NDWI + seuil commun.
- `src/methods/v0_ndwi_otsu.py`, `scripts/run_v0.py`, résultats dans `results/` (journal, CSV par tuile).
- Pas encore fait : validation du seuil commun sur train, typologie visuelle des échecs.

## 2. Comment le relancer
    python scripts/download_data.py data/splits/reglage.txt
    python scripts/run_v0.py --split reglage
Durée : [à mesurer]. Machine : Google Colab (CPU).

## 3. Résultats (journal.csv, split reglage)
| méthode | IoU moy | IoU médiane | IoU globale | biais (ha) | temps médian (ms/tuile) |
|---|---|---|---|---|---|
| otsu_tuile | 0,295 | 0,084 | 0,283 | +573 | 8,9 |
| seuil_commun (−0,11) | 0,505 | 0,589 | 0,663 | +71 | 1,3 |
Comparaison appariée sur 83 tuiles : gain médian d'IoU +0,109 (IC95 % bootstrap 0,035 à 0,216), p ≈ 3·10⁻⁹.

## 4. Décisions prises et pourquoi
- Seuil commun = −0,11, réglé sur le lot de réglage seulement (plateau de −0,13 à −0,09 à 0,01 d'IoU près).
- Seuil commun gardé comme baseline de référence pour D : critère de B satisfait (gain ≥ 0,02, p corrigé < 0,05).

## 5. Pièges et problèmes connus
- Le seuil commun est réglé et évalué sur les mêmes tuiles : score optimiste. Validation sur train à faire.
- 6 tuiles à IoU indéfini pour le seuil commun (3 pour Otsu) : écartées de la comparaison appariée.
- Erreur relative moyenne inutilisable (19 101 % et 2 058 %) à cause des tuiles presque sans eau : utiliser la médiane ou des classes de taille.
- Surface calculée avec 0,01 ha/pixel, surestimée d'après PROTOCOLE §5.
- Colab efface le disque à la fin de la session.

## 6. Causes d'échec observées
- Otsu : surestime l'eau sur les tuiles pauvres en eau (médiane d'erreur de 540 à 755 ha sous 100 ha d'eau réelle) ; il coupe l'histogramme en deux même sans eau.
- Seuil commun, par surestimation (eau franche) : Spain_7604243, India_1018317, Spain_1199913, Pakistan_1027214.
- Seuil commun, par sous-estimation (eau à faible NDWI) : USA_225017, India_118868.
- Très forte hétérogénéité par pays (IoU médian du seuil commun : 0,83 Ghana, 0,79 Mekong, 0,03 Pakistan, 0,01 Somalia ; 4 à 14 tuiles par pays). Cause non vérifiée visuellement.
- Les 16 « pires » comptent aussi des différences négligeables (≤ 0,02) et des tuiles à presque aucune eau où les deux méthodes échouent.
- Comparaison appariée (83 tuiles, seuil commun contre Otsu) : gain d'IoU > 0,02 sur 52 tuiles, perte > 0,02 sur 8, ±0,02 sur 23.
- Pakistan (6 tuiles) et Somalia (5) : IoU médian ≈ 0 pour Otsu comme pour le seuil commun. Cause non établie ; AUC du NDWI à mesurer.
- Médianes par pays calculées sur des ensembles de tuiles différents selon la méthode (IoU indéfini) : à comparer avec prudence.
- AUC du NDWI par tuile (tuiles avec ≥ 50 pixels d'eau et ≥ 50 hors eau) : médiane de 0,87 à 1,00 dans les 10 pays. Le NDWI sépare l'eau à l'intérieur d'une tuile ; l'échec de Pakistan/Somalia vient plutôt du placement du seuil et/ou de la faible part d'eau (non vérifié).
- Oracle (seuil NDWI choisi par tuile avec la vérité, 77 tuiles avec eau) : IoU médian 0,66, contre 0,60 pour le seuil commun et 0,15 pour Otsu. Plafond optimiste pour tout seuil adaptatif : gain possible ≤ ~0,06.
- Seuil optimal par tuile : médiane −0,10, quartiles −0,14 et −0,05.
- Pakistan et Somalia : oracle médian de 0,34 et 0,19. Le NDWI seul ne suffit pas sur ces tuiles, quel que soit le seuil.
- IoU par part d'eau (médianes, 77 tuiles avec eau) : < 1 % : oracle 0,45 / seuil commun 0,20 / Otsu 0,01 ; 1–5 % : 0,58 / 0,55 / 0,07 ; 5–20 % : 0,76 / 0,61 / 0,38 ; > 20 % : 0,93 / 0,85 / 0,87.
- Marge d'un seuil adaptatif (oracle − seuil commun) : 0,25 sous 1 % d'eau (optimiste, seuil ajusté sur quelques pixels), 0,03 de 1 à 5 %, 0,15 de 5 à 20 %, 0,08 au-dessus de 20 %.
- Pakistan/Somalia : 5 des 8 tuiles ont ≤ 2,4 % d'eau. Restent à examiner visuellement Somalia_12849 (oracle 0,39) et Pakistan_1027214 (seuil optimal −0,03 contre −0,11).

## 7. À faire ensuite (D, E)
- Comparer chaque amélioration à V0 seuil_commun sur reglage, avec `compare_versions`.
- Ne jamais toucher au test avant le gel.

## 8. Ce que je ne sais pas / à vérifier
- Valeur du seuil commun hors du lot de réglage (à vérifier sur train).
- Pourquoi l'eau a un NDWI négatif.
- Règle finale pour les tuiles sans eau (PROTOCOLE §4).

## 9. Section du rapport rédigée
[à compléter après la validation sur train]