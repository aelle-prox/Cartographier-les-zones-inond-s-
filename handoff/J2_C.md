# Passation J2 — Membre C

À destination de D et E.

- **Travail réalisé :** baseline NDWI avec deux variantes de seuillage.
- **Données :** 89 tuiles de la partition `reglage`.
- **Variante 1 :** seuillage Otsu calculé indépendamment sur chaque tuile.
- **Variante 2 :** seuillage commun calibré sur `reglage`, seuil = -0.11.
- **Otsu :** IoU moyen = 0.295, IoU médian = 0.084, Dice moyen = 0.356.
- **Seuil commun :** IoU moyen = 0.505, IoU médian = 0.589, Dice moyen = 0.601.
- **Erreur absolue de surface (journal) :** Otsu = 525.608 ha ; seuil commun = 83.767 ha.
- **Biais signé de surface :** Otsu = 509.480 ha ; seuil commun = 62.464 ha.
- **Temps médian :** Otsu = 6.686 ms/tuile ; seuil commun = 1.503 ms/tuile.
- **Protocole :** lecture disque exclue, un échauffement puis répétitions chronométrées ; médiane des temps retenue. Pour les prochaines comparaisons, exécuter les variantes dans la même session Colab et limiter les bibliothèques numériques à un thread lorsque cela est possible.
- **Environnement de référence :** Google Colab, retenu par le groupe pour les chronométrages. La session utilisée ici disposait de Python 3.13.18 et de 2 cœurs logiques.
- **Fichiers de résultats :** `results/per_tile/v0_otsu_tuile_reglage.csv` et `results/per_tile/v0_seuil_commun_reglage.csv`.
- **Journal :** `results/journal.csv` (historique conservé, nouvelles expériences ajoutées).
- **Interprétation provisoire :** sur `reglage`, le seuil commun obtient de meilleurs scores moyens et un temps médian inférieur.
- **Limite importante :** le seuil commun a été calibré et évalué sur `reglage` ; sa généralisation indépendante reste à vérifier.
- **Attention :** certaines tuiles ont un IoU non défini, notamment lorsqu'elles ne contiennent aucun pixel valide.
- **Suite proposée :** D peut étudier des améliorations du traitement ; E peut comparer avec son approche ; conserver une évaluation indépendante pour la suite.
- **Validation :** poursuivre l'évaluation sur les données prévues, sans utiliser `dev_sample` comme jeu de réglage.
