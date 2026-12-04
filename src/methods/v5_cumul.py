"""V5 : cumul des modifications de traitement d'image retenues par D.

Chaque option correspond à une modification testée seule (v1, v2, v3). On ne garde
activées que celles qui passent le critère de PROTOCOLE.md, section 9 : gain d'IoU
médian d'au moins 0,02 et p-valeur de Wilcoxon corrigée (Holm) inférieure à 0,05.
Pour retirer une modification rejetée, on change l'option correspondante ci-dessous
(ou on la passe avec --option de scripts/run_d.py) ; le code ne change pas.

  indice : "mndwi" (v1 retenue) ou "ndwi" (v1 rejetée)
  seuil  : "tuile" ou "local" (v3 retenue), "commun" (v3 rejetée)
  morpho : True (v2 retenue) ou False (v2 rejetée)
"""
from __future__ import annotations

from src.methods.chaine_d import fabriquer_segment

HYPOTHESE = (
    "Les modifications retenues (indice, seuil, nettoyage) se combinent : on attend un gain "
    "au moins egal a celui de la meilleure modification seule. A verifier sur le lot de "
    "reglage, car deux modifications peuvent corriger les memes erreurs."
)

# À ajuster d'après le tableau de décisions du lot de réglage.
OPTIONS_CUMUL = {"indice": "mndwi", "seuil": "tuile", "morpho": True}

# Interface commune : tuile -> masque 0/1 (seuil commun de l'indice lu dans results/).
segment = fabriquer_segment(**OPTIONS_CUMUL)


def fabriquer_segment_cumul(options: dict | None = None, seuil_commun: float | None = None,
                            params=None):
    """Renvoie segment(tile) pour les options données (celles de OPTIONS_CUMUL par défaut)."""
    config = dict(OPTIONS_CUMUL)
    config.update(options or {})
    return fabriquer_segment(seuil_commun=seuil_commun, params=params, **config)
