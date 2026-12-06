"""
Tests des méthodes du membre D sur des tuiles synthétiques (aucune donnée à télécharger).

Lancement depuis la racine du dépôt :
    python tests/test_methods_d.py
ou, avec pytest :
    pytest tests/test_methods_d.py

Les tuiles de test ont le même format que celles de io_tiles.charger_tuile :
{"id", "bands" (13, H, W) en réflectance, "truth" (H, W) avec -1 = sans donnée}.
Les méthodes sont appelées comme le fait src/evaluate.py : segment(bands, **params),
sans la vérité terrain.
"""
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from src import evaluate, metrics  # noqa: E402
from src.io_tiles import BANDES  # noqa: E402
from src.methods import chaine_d, v0_ndwi_otsu as v0  # noqa: E402
from src.methods import v1_mndwi, v2_morpho, v3_adaptatif, v5_cumul  # noqa: E402

SEUIL_NDWI = -0.11   # ordre de grandeur du seuil commun de la baseline
SEUIL_MNDWI = 0.0
AIRE_PIXEL_HA = 0.0098  # aire de pixel d'une tuile type ; metrics.evaluate_tile l'exige (data/aires_pixel.csv)


def creer_tuile(taille=128, graine=0, avec_eau=True, bruit_isole=True):
    """
    Tuile synthétique : un plan d'eau circulaire sur un fond de sol, du bruit
    de mesure, quelques pixels isolés qui ressemblent à de l'eau, et une bande
    de pixels sans donnée dans la vérité.
    """
    rng = np.random.default_rng(graine)
    y, x = np.mgrid[0:taille, 0:taille]
    eau = ((x - 64) ** 2 + (y - 64) ** 2 < 30 ** 2) if avec_eau else np.zeros((taille, taille), bool)

    bands = np.full((13, taille, taille), 0.2, dtype=np.float32)
    # Réflectances typiques : l'eau est sombre en PIR et en SWIR, le sol est clair
    bands[BANDES["vert"]] = np.where(eau, 0.08, 0.10)
    bands[BANDES["nir"]] = np.where(eau, 0.03, 0.25)
    bands[BANDES["swir"]] = np.where(eau, 0.02, 0.30)
    bands += rng.normal(0, 0.003, bands.shape).astype(np.float32)
    bands = np.clip(bands, 0.001, None)

    if bruit_isole:  # pixels isolés de fausse eau, dans le coin haut gauche
        for i, j in rng.integers(0, 20, size=(15, 2)):
            bands[BANDES["nir"], i, j] = 0.03
            bands[BANDES["swir"], i, j] = 0.02

    truth = eau.astype(np.int16)
    truth[:, -5:] = -1  # colonnes sans donnée
    return {"id": "synthetique", "bands": bands, "truth": truth}


def appels():
    """Les cinq versions, appelées avec des bandes et des paramètres, comme evaluate.py."""
    return {
        "v1": lambda b: v1_mndwi.segment(b, seuil=SEUIL_MNDWI),
        "v2": lambda b: v2_morpho.segment(b, seuil=SEUIL_NDWI),
        "v3_tuile": lambda b: v3_adaptatif.segment(b, mode="tuile", indice="ndwi", seuil=SEUIL_NDWI),
        "v3_local": lambda b: v3_adaptatif.segment(b, mode="local", indice="ndwi", seuil=SEUIL_NDWI),
        "v5": lambda b: v5_cumul.segment(b, seuil=SEUIL_MNDWI),
    }


def test_indice_identique_a_la_baseline():
    """Le NDWI de D doit être exactement celui de la baseline de C."""
    tile = creer_tuile()
    assert np.array_equal(chaine_d.calculer_indice(tile, "ndwi"), v0.calculer_ndwi(tile), equal_nan=True)


def test_interface_format_et_scores():
    """Chaque version, appelée avec les bandes seules, renvoie un masque uint8 0/1 compatible avec metrics.py."""
    tile = creer_tuile()
    for nom, appel in appels().items():
        masque = appel(tile["bands"])
        assert masque.dtype == np.uint8 and masque.shape == tile["truth"].shape, nom
        assert set(np.unique(masque)) <= {0, 1}, nom
        assert np.array_equal(masque, appel(tile)), nom + " : tuile et bandes doivent donner le même masque"
        resultat = metrics.evaluate_tile(masque, tile["truth"], pixel_area_ha=AIRE_PIXEL_HA)
        print("%-9s IoU = %.3f" % (nom, resultat["iou"]))
        assert resultat["iou"] > 0.9, nom


def test_chargement_par_evaluate():
    """evaluate.py retrouve la fonction segment de chaque version (par préfixe de nom de fichier)."""
    dossier = RACINE / "src" / "methods"
    for module in ("v1", "v2", "v3", "v5"):
        assert callable(evaluate.load_method(module, dossier)), module


def test_morphologie_retire_le_bruit():
    tile = creer_tuile()
    base = v0.segment(tile["bands"], seuil=SEUIL_NDWI)
    propre = v2_morpho.segment(tile["bands"], seuil=SEUIL_NDWI)
    iou_base = metrics.evaluate_tile(base, tile["truth"], pixel_area_ha=AIRE_PIXEL_HA)["iou"]
    iou_propre = metrics.evaluate_tile(propre, tile["truth"], pixel_area_ha=AIRE_PIXEL_HA)["iou"]
    assert propre.sum() < base.sum()
    assert iou_propre >= iou_base


def test_morphologie_equivaut_a_la_chaine():
    """Nettoyage appliqué à v0 = chaîne (NDWI, seuil commun, morpho) : même résultat."""
    tile = creer_tuile()
    via_v2 = v2_morpho.segment(tile["bands"], seuil=SEUIL_NDWI)
    via_chaine = chaine_d.segment_chaine(tile["bands"], indice="ndwi", mode="commun",
                                         morpho=True, seuil=SEUIL_NDWI)
    assert np.array_equal(via_v2, via_chaine)


def test_comblement_des_trous_et_suppression_des_objets():
    masque = np.zeros((40, 40), dtype=bool)
    masque[5:35, 5:35] = True
    masque[20, 20] = False   # trou d'un pixel : comblé
    masque[1, 1] = True      # pixel isolé : supprimé
    resultat = chaine_d.nettoyer_masque(masque, np.ones_like(masque))
    assert resultat[20, 20] and not resultat[1, 1]


def test_tuile_sans_eau_pas_de_fausse_alerte():
    """Sur une tuile sans eau, le seuil adaptatif retombe sur le seuil commun (pas de fausse eau)."""
    tile = creer_tuile(avec_eau=False, bruit_isole=False)
    for mode in ("tuile", "local"):
        assert not v3_adaptatif.segment(tile["bands"], mode=mode, seuil=SEUIL_NDWI).any(), mode


def test_tuile_sans_pixel_exploitable():
    vide = np.zeros((13, 32, 32), dtype=np.float32)
    for nom, appel in appels().items():
        assert not appel(vide).any(), nom


def test_seuil_absent_message_clair():
    ancien = chaine_d.FICHIER_SEUILS_D
    chaine_d.FICHIER_SEUILS_D = RACINE / "results" / "inexistant_test.json"
    chaine_d.charger_seuil.cache_clear()
    try:
        v1_mndwi.segment(creer_tuile()["bands"])
        assert False, "FileNotFoundError attendue"
    except FileNotFoundError as erreur:
        assert "lancer_d.py" in str(erreur)
    finally:
        chaine_d.FICHIER_SEUILS_D = ancien
        chaine_d.charger_seuil.cache_clear()


def test_reglage_du_seuil_commun():
    """
    Le réglage retrouve un seuil sur le plateau où l'IoU est maximal (lecture des tuiles simulée).
    Comme pour la baseline, en cas d'égalité, le plus petit seuil de la grille est retenu.
    """
    tuiles = {"a": creer_tuile(graine=1), "b": creer_tuile(graine=2)}
    original = chaine_d.charger_tuile
    chaine_d.charger_tuile = lambda tid, racine=None: tuiles[tid]
    try:
        seuil, iou, _, _ = chaine_d.regler_seuil_commun(["a", "b"], "mndwi")
    finally:
        chaine_d.charger_tuile = original
    assert -0.5 < seuil < 0.6 and iou > 0.9


def test_parametre_inconnu_refuse():
    tile = creer_tuile()
    for appel in (lambda: chaine_d.fusionner_params({"rayon": 3}),
                  lambda: v2_morpho.segment(tile["bands"], seuil=SEUIL_NDWI, rayon=3)):
        try:
            appel()
            assert False, "KeyError attendue"
        except KeyError:
            pass


if __name__ == "__main__":
    test_indice_identique_a_la_baseline()
    test_interface_format_et_scores()
    test_chargement_par_evaluate()
    test_morphologie_retire_le_bruit()
    test_morphologie_equivaut_a_la_chaine()
    test_comblement_des_trous_et_suppression_des_objets()
    test_tuile_sans_eau_pas_de_fausse_alerte()
    test_tuile_sans_pixel_exploitable()
    test_seuil_absent_message_clair()
    test_reglage_du_seuil_commun()
    test_parametre_inconnu_refuse()
    print("Tous les tests passent.")
