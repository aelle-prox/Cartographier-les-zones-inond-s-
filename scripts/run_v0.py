"""Remplacé : ce script évaluait V0 en dehors de src/evaluate.py (journal et test non protégés).

Commandes à utiliser, depuis la racine du dépôt :
  python scripts/regler_seuil_v0.py
  python src/evaluate.py --version v0_commun --module v0 --params '{"seuil": -0.11}' --split reglage
  python src/evaluate.py --version v0_tuile  --module v0 --split reglage
Le test et la Bolivie ne s'évaluent qu'avec --final, après le tag gel-v1.
"""
import sys

sys.exit(__doc__)
