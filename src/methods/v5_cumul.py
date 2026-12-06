"""V5 : cumul des modifications de traitement d'image retenues par D.

Chaque option correspond à une modification testée seule (v1, v2, v3). On ne garde
activées que celles qui passent le critère de PROTOCOLE.md, section 9 : gain d'IoU
médian d'au moins 0,02 et p-valeur de Wilcoxon corrigée (Holm) inférieure à 0,05.
Pour retirer une modification rejetée, on change l'option correspondante ci-dessous
(ou on la passe par --params, sans modifier le code) :

  indice : "mndwi" (v1 retenue) ou "ndwi" (v1 rejetée)
  mode   : "tuile" ou "local" (v3 retenue), "commun" (v3 rejetée)
  morpho : true (v2 retenue) ou false (v2 rejetée)

Lancement : python src/evaluate.py --version v5 --split reglage --params '{"seuil": <seuil de l'indice>}'
"""
from __future__ import annotations

from src.methods.chaine_d import segment_chaine

HYPOTHESE = (
    "Les modifications retenues (indice, seuil, nettoyage) se combinent : on attend un gain "
    "au moins egal a celui de la meilleure modification seule. A verifier sur le lot de "
    "reglage, car deux modifications peuvent corriger les memes erreurs."
)

# À ajuster d'après le tableau de décisions du lot de réglage.
OPTIONS_CUMUL = {"indice": "mndwi", "mode": "tuile", "morpho": True}


def segment(tile, indice=None, mode=None, morpho=None, seuil=None, **params):
    """Interface commune : tuile (dict ou bandes) -> masque 0/1.

    Les options non précisées prennent les valeurs de OPTIONS_CUMUL.
    seuil : seuil commun de l'indice choisi ; par défaut, lu dans results/.
    """
    choix = {"indice": indice, "mode": mode, "morpho": morpho}
    config = {cle: (OPTIONS_CUMUL[cle] if val is None else val) for cle, val in choix.items()}
    return segment_chaine(tile, seuil=seuil, **config, **params)
