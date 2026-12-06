# Déclaration d'usage de l'IA

Un assistant d'IA générative (Claude, Anthropic) a été utilisé par Aelle (membre A) pendant le projet. Il a servi à :

- auditer le dépôt et les contributions des autres membres, et repérer les incohérences entre fichiers ;
- écrire ou corriger du code : `scripts/run_all.py`, `preparer_gel.py`, le générateur de figures, le carnet Colab d'entraînement de V4 ;
- calculer des analyses à partir des fichiers par tuile (erreur de surface par catégorie de tuiles) ;
- rédiger des brouillons de sections du rapport, de fiches de passation et de messages de coordination ;
- expliquer des notions (rôle du lot de réglage, de la Bolivie, aire de pixel, bootstrap, Wilcoxon).

Contrôles humains : les commandes ont été exécutées par Aelle sur son poste ou sur Colab ; les résultats chiffrés du rapport proviennent de `results/journal.csv` et de `results/per_tile/`, non de l'IA ; le code produit avec l'assistant a été testé sur des données synthétiques avant exécution. Les décisions du projet (baseline, critère de conservation, gel) sont celles du groupe, consignées dans `PROTOCOLE.md`.

Limites connues : la durée d'entraînement de V4 indiquée dans `J3_E.md` est une estimation non mesurée ; les causes visuelles des échecs ne sont pas vérifiées sur les images.

Les autres membres (B, C, D, E) doivent ajouter ici leur propre usage de l'IA s'il y en a eu.
