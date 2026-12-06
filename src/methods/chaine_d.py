"""
Briques communes aux méthodes du membre D :
v1 (MNDWI), v2 (morphologie), v3 (seuil adaptatif) et v5 (cumul).

Interface du dépôt (celle de src/evaluate.py et des autres méthodes) :
    segment(tile, **params) -> masque uint8 de forme (H, W), 1 = eau, 0 = pas d'eau
    tile est soit le dictionnaire de io_tiles.charger_tuile ({"id", "bands", "truth"}),
    soit directement le tableau de bandes (13, H, W) de réflectances float32
    (valeurs / 10000) : evaluate.py ne transmet que les bandes.
    Les paramètres arrivent par --params '{"seuil": ...}' de evaluate.py.

Règles respectées (PROTOCOLE.md)
--------------------------------
- Les méthodes n'utilisent JAMAIS tile["truth"] : ni pour décider, ni pour régler
  un paramètre à l'intérieur de segment(). La vérité sert uniquement à régler le
  seuil commun, sur le lot de réglage, dans regler_seuil_commun().
- Les pixels sans donnée du masque (-1) sont exclus par metrics.py ; ici, les
  pixels invalides sont ceux dont l'indice n'est pas défini (dénominateur nul).
- La comparaison se fait contre la baseline retenue dans handoff/J2_C.md :
  NDWI + seuil commun (réglé sur reglage.txt). Pour que la comparaison soit
  équitable, un MNDWI avec seuil commun est lui aussi réglé sur reglage.txt.
"""

from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
from scipy import ndimage as ndi
from skimage.filters import threshold_otsu

from src.io_tiles import BANDES, DATA_RAW, RACINE, charger_tuile
from src.metrics import NODATA_VALUE

# Seuil commun du NDWI : écrit par scripts/run_v0.py (membre C).
FICHIER_SEUIL_NDWI = RACINE / "results" / "seuil_commun_v0.json"
# Seuil commun du MNDWI : écrit par scripts/lancer_d.py --regler (membre D).
FICHIER_SEUILS_D = RACINE / "results" / "seuils_d.json"

GRILLE_PAR_DEFAUT = np.linspace(-0.5, 0.5, 101)  # même grille que la baseline (pas de 0,01)

# Paramètres de départ. Ils se règlent UNIQUEMENT sur le lot de réglage
# (option --param de scripts/lancer_d.py). Toute valeur retenue est reportée dans
# config.yaml et dans la colonne « parametres » du journal.
PARAMS_DEFAUT = {
    # Seuil adaptatif (v3) : le seuil de chaque tuile reste proche du seuil commun
    "marge_seuil": 0.06,      # écart maximal autorisé autour du seuil commun
    "eta_min": 0.80,          # séparabilité minimale pour faire confiance à Otsu (mode "tuile")
    "fenetre_locale": 101,    # côté de la fenêtre glissante, en pixels (mode "local")
    "offset_local": 0.0,      # décalage ajouté à la moyenne locale (mode "local")
    # Nettoyage morphologique (v2)
    "rayon_ouverture": 0,     # rayon du disque d'ouverture ; 0 = pas d'ouverture
    "taille_min_objet": 10,   # composantes d'eau plus petites que cela (en px) supprimées
    "taille_min_trou": 10,    # trous d'eau plus petits que cela (en px) comblés
}


def bandes_de(tile) -> np.ndarray:
    """Accepte le dictionnaire d'une tuile ou directement le tableau de bandes (13, H, W)."""
    return tile["bands"] if isinstance(tile, dict) else tile


def fusionner_params(params: dict | None) -> dict:
    """Complète les paramètres fournis avec les valeurs par défaut ; refuse les clés inconnues."""
    inconnus = set(params or {}) - set(PARAMS_DEFAUT)
    if inconnus:
        raise KeyError("Paramètre(s) inconnu(s) : %s" % sorted(inconnus))
    fusion = dict(PARAMS_DEFAUT)
    fusion.update(params or {})
    return fusion


# --------------------------------------------------------------------------
# 1. Indices spectraux
# --------------------------------------------------------------------------
def calculer_indice(tile, nom: str) -> np.ndarray:
    """
    Indice d'eau de la tuile : (Vert - X) / (Vert + X), NaN là où Vert + X <= 0.

    nom = "ndwi"  : X = proche infrarouge (McFeeters, 1996) ; identique à
                    v0_ndwi_otsu.calculer_ndwi, pour que la baseline et les
                    versions de D reposent sur le même calcul.
    nom = "mndwi" : X = SWIR-1 (Xu, 2006).
    Les positions des bandes viennent de io_tiles.BANDES (PROTOCOLE.md, section 1).
    """
    if nom not in ("ndwi", "mndwi"):
        raise ValueError("Indice inconnu : %r (attendu 'ndwi' ou 'mndwi')" % nom)
    bandes = bandes_de(tile)
    vert = bandes[BANDES["vert"]]
    autre = bandes[BANDES["nir"] if nom == "ndwi" else BANDES["swir"]]
    somme = vert + autre
    indice = np.full(vert.shape, np.nan, dtype=np.float32)
    np.divide(vert - autre, somme, out=indice, where=somme > 0)
    return indice


def pixels_valides(tile) -> np.ndarray:
    """Pixels où NDWI et MNDWI sont tous deux définis (sert au nettoyage morphologique)."""
    b = bandes_de(tile)
    vert = b[BANDES["vert"]]
    return ((vert + b[BANDES["nir"]]) > 0) & ((vert + b[BANDES["swir"]]) > 0)


# --------------------------------------------------------------------------
# 2. Seuil commun : lecture et réglage (sur le lot de réglage uniquement)
# --------------------------------------------------------------------------
@lru_cache(maxsize=None)
def charger_seuil(indice: str) -> float:
    """Lit le seuil commun déjà réglé d'un indice (NDWI : fichier de C ; MNDWI : fichier de D)."""
    if indice == "ndwi":
        chemin = FICHIER_SEUIL_NDWI
        aide = "lancer d'abord : python scripts/run_v0.py --split reglage (seuil de la baseline, membre C)"
    elif indice == "mndwi":
        chemin = FICHIER_SEUILS_D
        aide = "lancer d'abord : python scripts/lancer_d.py --split reglage --regler"
    else:
        raise ValueError("Indice inconnu : %r" % indice)
    if not chemin.exists():
        raise FileNotFoundError("Seuil commun %s introuvable (%s) ; %s" % (indice, chemin, aide))
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    return float(donnees["seuil"] if indice == "ndwi" else donnees[indice]["seuil"])


def regler_seuil_commun(ids, indice: str, racine=DATA_RAW, grille=GRILLE_PAR_DEFAUT):
    """
    Cherche le seuil commun qui maximise l'IoU moyen (tuile par tuile) sur les tuiles `ids`.

    À appeler UNIQUEMENT avec la liste de réglage, jamais avec le test.
    Même méthode que v0_ndwi_otsu.regler_seuil_commun : on trie les valeurs de
    l'indice des pixels d'eau et de non-eau, et searchsorted donne le nombre de
    pixels au-dessus de chaque seuil, pour tous les seuils d'un coup.
    Les pixels sans donnée de la vérité (-1) sont exclus. Une tuile dont l'IoU
    est indéfini à un seuil (0/0) est ignorée à ce seuil.
    Renvoie (seuil, iou_moyen_au_seuil, grille, courbe_iou_moyen).
    """
    ious = np.full((len(ids), len(grille)), np.nan)
    for i, tid in enumerate(ids):
        tile = charger_tuile(tid, racine)
        valeurs, verite = calculer_indice(tile, indice), tile["truth"]
        valide = verite != NODATA_VALUE
        fini = np.isfinite(valeurs)
        eau = np.sort(valeurs[valide & fini & (verite == 1)])
        non_eau = np.sort(valeurs[valide & fini & (verite == 0)])
        n_eau_total = int((valide & (verite == 1)).sum())  # inclut les pixels d'indice indéfini

        tp = len(eau) - np.searchsorted(eau, grille, side="right")
        fp = len(non_eau) - np.searchsorted(non_eau, grille, side="right")
        fn = n_eau_total - tp
        with np.errstate(divide="ignore", invalid="ignore"):
            ious[i] = tp / (tp + fp + fn)
    iou_moy = np.nanmean(ious, axis=0)
    k = int(np.nanargmax(iou_moy))
    return float(grille[k]), float(iou_moy[k]), grille, iou_moy


# --------------------------------------------------------------------------
# 3. Seuils adaptatifs (v3)
# --------------------------------------------------------------------------
def seuil_otsu(valeurs: np.ndarray):
    """Seuil d'Otsu d'un vecteur de valeurs ; None si le calcul est impossible."""
    if valeurs.size == 0 or valeurs.min() == valeurs.max():
        return None
    return float(threshold_otsu(valeurs))


def separabilite(valeurs: np.ndarray, seuil: float) -> float:
    """
    Part de la variance totale expliquée par la coupure au seuil donné
    (variance inter-classes / variance totale, entre 0 et 1).

    Repère : pour une distribution unimodale gaussienne, Otsu donne environ 0,64 ;
    une valeur proche de 1 indique deux populations bien distinctes (eau / sol).
    """
    bas = valeurs[valeurs <= seuil]
    haut = valeurs[valeurs > seuil]
    variance_totale = valeurs.var()
    if bas.size == 0 or haut.size == 0 or variance_totale == 0:
        return 0.0
    poids_bas = bas.size / valeurs.size
    ecart = bas.mean() - haut.mean()
    return float(poids_bas * (1.0 - poids_bas) * ecart ** 2 / variance_totale)


def seuil_adaptatif_tuile(valeurs: np.ndarray, seuil_commun: float, p: dict) -> float:
    """
    Seuil adaptatif PAR TUILE, ancré sur le seuil commun.

    Constat de C (J2_C.md) : Otsu seul échoue sur les tuiles presque sans eau, et
    le seuil optimal de chaque tuile reste proche du seuil commun (quartiles de
    -0,14 à -0,05 pour le NDWI). Règle appliquée :
      1. calculer le seuil d'Otsu sur les pixels valides de la tuile ;
      2. si la séparabilité est inférieure à eta_min (pas deux populations),
         garder le seuil commun ;
      3. sinon, borner le seuil d'Otsu dans [seuil_commun - marge, seuil_commun + marge].
    """
    t_otsu = seuil_otsu(valeurs)
    if t_otsu is None or separabilite(valeurs, t_otsu) < p["eta_min"]:
        return seuil_commun
    return float(np.clip(t_otsu, seuil_commun - p["marge_seuil"], seuil_commun + p["marge_seuil"]))


def seuil_local(indice: np.ndarray, valide: np.ndarray, seuil_commun: float, p: dict) -> np.ndarray:
    """
    Seuil adaptatif LOCAL : un seuil par pixel.

    Seuil = moyenne de l'indice dans une fenêtre glissante + offset_local, borné
    dans [seuil_commun - marge, seuil_commun + marge]. Les pixels invalides sont
    remplacés par la médiane de la tuile pour ne pas fausser la moyenne locale.
    Limite connue : dans un grand plan d'eau, la moyenne locale est élevée et le
    seuil monte, ce qui peut faire perdre des pixels d'eau peu marqués ; la marge
    limite ce risque.
    """
    remplie = np.where(valide, indice, np.median(indice[valide]))
    moyenne = ndi.uniform_filter(remplie, size=p["fenetre_locale"], mode="reflect")
    return np.clip(moyenne + p["offset_local"],
                   seuil_commun - p["marge_seuil"], seuil_commun + p["marge_seuil"])


# --------------------------------------------------------------------------
# 4. Nettoyage morphologique (v2)
# --------------------------------------------------------------------------
def element_disque(rayon: int) -> np.ndarray:
    """Élément structurant en forme de disque de rayon donné (en pixels)."""
    y, x = np.ogrid[-rayon:rayon + 1, -rayon:rayon + 1]
    return (x * x + y * y) <= rayon * rayon


def retirer_petites_composantes(masque: np.ndarray, taille_min: int) -> np.ndarray:
    """Supprime les composantes connexes (8 voisins) de moins de taille_min pixels."""
    if taille_min <= 1:
        return masque
    etiquettes, nombre = ndi.label(masque, structure=np.ones((3, 3), dtype=bool))
    if nombre == 0:
        return masque
    tailles = np.bincount(etiquettes.ravel())
    garder = tailles >= taille_min
    garder[0] = False  # l'étiquette 0 est le fond, jamais conservée
    return garder[etiquettes]


def nettoyer_masque(masque: np.ndarray, valide: np.ndarray, params: dict | None = None) -> np.ndarray:
    """
    Nettoyage morphologique d'un masque d'eau (booléen) en trois étapes :
      1. ouverture (si rayon_ouverture > 0) : retire les structures plus fines que
         le disque. Attention : une rivière de 1 à 2 pixels de large (10 à 20 m)
         disparaît aussi, c'est pourquoi elle est désactivée par défaut ;
      2. suppression des petits objets d'eau isolés ;
      3. comblement des petits trous à l'intérieur de l'eau (comblement = suppression
         d'une petite composante du masque inversé).
    Les pixels invalides restent à « pas d'eau ».
    """
    p = fusionner_params(params)
    resultat = masque.astype(bool)
    if p["rayon_ouverture"] > 0:
        resultat = ndi.binary_opening(resultat, structure=element_disque(p["rayon_ouverture"]))
    resultat = retirer_petites_composantes(resultat, p["taille_min_objet"])
    resultat = ~retirer_petites_composantes(~resultat, p["taille_min_trou"])
    return resultat & valide


# --------------------------------------------------------------------------
# 5. Chaîne complète : indice -> seuil -> nettoyage
# --------------------------------------------------------------------------
def segmenter_chaine(tile, seuil_commun: float, indice: str = "mndwi",
                     mode: str = "commun", morpho: bool = False,
                     params: dict | None = None) -> np.ndarray:
    """
    Masque d'eau (uint8, 0/1) d'une tuile.

    indice       : "ndwi" ou "mndwi"
    mode         : "commun" = seuil fixe `seuil_commun` (comme la baseline)
                   "tuile"  = seuil adaptatif par tuile, ancré sur seuil_commun
                   "local"  = seuil adaptatif local, ancré sur seuil_commun
    morpho       : True pour appliquer le nettoyage morphologique à la fin
    seuil_commun : seuil du même indice, réglé sur le lot de réglage
    """
    p = fusionner_params(params)
    valeurs = calculer_indice(tile, indice)
    valide = np.isfinite(valeurs)
    masque = np.zeros(valeurs.shape, dtype=np.uint8)
    if not valide.any():  # tuile sans pixel exploitable
        return masque

    if mode == "commun":
        t = seuil_commun
    elif mode == "tuile":
        t = seuil_adaptatif_tuile(valeurs[valide], seuil_commun, p)
    elif mode == "local":
        t = seuil_local(valeurs, valide, seuil_commun, p)
    else:
        raise ValueError("Mode inconnu : %r (commun, tuile ou local)" % mode)

    with np.errstate(invalid="ignore"):
        eau = valeurs > t
    eau &= valide
    if morpho:
        eau = nettoyer_masque(eau, valide, p)
    masque[eau] = 1
    return masque


def segment_chaine(tile, indice: str = "mndwi", mode: str = "commun", morpho: bool = False,
                   seuil: float | None = None, **params) -> np.ndarray:
    """
    Point d'entrée commun des versions de D : tout se règle par paramètres, comme
    evaluate.py les transmet (--params '{"seuil": 0.1, "mode": "tuile"}').

    seuil : seuil commun de l'indice ; s'il est absent, il est lu dans les fichiers
            de résultats (NDWI : fichier de C ; MNDWI : results/seuils_d.json).
    params : paramètres de PARAMS_DEFAUT (une clé inconnue est refusée).
    """
    seuil_commun = charger_seuil(indice) if seuil is None else float(seuil)
    return segmenter_chaine(tile, seuil_commun, indice=indice, mode=mode,
                            morpho=morpho, params=params)
