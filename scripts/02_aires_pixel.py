"""Aire d'un pixel (en hectares) pour chaque tuile Sen1Floods11.

POURQUOI
    Les images sont en EPSG:4326 (degres) : un pixel de 10 m au sol n'a pas
    la meme surface a toutes les latitudes (environ 0,0099 ha pres de
    l'equateur, environ 0,0076 ha vers 40 degres de latitude). Ce script
    calcule l'aire reelle d'un pixel, tuile par tuile, pour que
    src/metrics.py puisse convertir un nombre de pixels en hectares.

METHODE
    Aire exacte du rectangle de la tuile sur l'ellipsoide WGS84 (formule de
    l'aire d'une bande entre deux latitudes), divisee par le nombre de pixels.
    Aucune dependance en plus de rasterio. Formule controlee contre pyproj :
    ecart relatif de l'ordre de 1e-8 sur des rectangles de la taille d'une tuile.

UTILISATION (depuis la racine du depot)
    python scripts/02_aires_pixel.py
    python scripts/02_aires_pixel.py --racine data/raw --sortie data/aires_pixel.csv

ENTREES
    data/raw/LabelHand/<tuile>_LabelHand.tif   (seules les metadonnees sont lues)
    data/splits/officiel/{train,valid,test,bolivia}.txt   (un identifiant par ligne)

SORTIE
    data/aires_pixel.csv, colonnes : tuile, partition, lat_centre, aire_pixel_ha
    (partition : train, reglage (= valid officiel), test, bolivia)
"""
import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

import rasterio

RACINE_DEPOT = Path(__file__).resolve().parents[1]

# Ellipsoide WGS84
A_WGS84 = 6378137.0
F_WGS84 = 1 / 298.257223563
E2 = F_WGS84 * (2 - F_WGS84)
E = math.sqrt(E2)
B2 = A_WGS84 ** 2 * (1 - E2)

# partition du projet -> fichier de la liste officielle
PARTITIONS = {"train": "train", "reglage": "valid", "test": "test", "bolivia": "bolivia"}


def _g(phi):
    s = math.sin(phi)
    return s / (1 - E2 * s * s) + math.log((1 + E * s) / (1 - E * s)) / (2 * E)


def aire_rectangle_m2(lat_bas, lat_haut, delta_lon_deg):
    """Aire (m2) du rectangle delimite par deux paralleles et un ecart de longitude."""
    return 0.5 * B2 * math.radians(abs(delta_lon_deg)) * abs(_g(math.radians(lat_haut)) - _g(math.radians(lat_bas)))


def aire_pixel_ha(chemin, taille_attendue):
    """Renvoie (latitude du centre, aire moyenne d'un pixel en ha) pour un GeoTIFF."""
    with rasterio.open(chemin) as f:
        if f.crs is None or f.crs.to_epsg() != 4326:
            raise ValueError(f"{chemin.name} : CRS {f.crs} au lieu de EPSG:4326")
        if taille_attendue and (f.width != taille_attendue or f.height != taille_attendue):
            raise ValueError(f"{chemin.name} : taille {f.width}x{f.height} au lieu de {taille_attendue}x{taille_attendue}")
        b = f.bounds
        aire_tuile_m2 = aire_rectangle_m2(b.bottom, b.top, b.right - b.left)
        return (b.top + b.bottom) / 2, aire_tuile_m2 / (f.width * f.height) / 1e4


def lire_liste(chemin):
    return [l.strip() for l in chemin.read_text(encoding="utf-8").splitlines() if l.strip()]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--racine", type=Path, default=RACINE_DEPOT / "data" / "raw", help="dossier contenant LabelHand/")
    p.add_argument("--splits", type=Path, default=RACINE_DEPOT / "data" / "splits" / "officiel")
    p.add_argument("--sortie", type=Path, default=RACINE_DEPOT / "data" / "aires_pixel.csv")
    p.add_argument("--taille", type=int, default=512, help="taille attendue d'une tuile en pixels (0 = ne pas verifier)")
    args = p.parse_args()

    lignes, manquantes = [], []
    for partition, fichier in PARTITIONS.items():
        liste = args.splits / f"{fichier}.txt"
        if not liste.exists():
            sys.exit(f"Liste introuvable : {liste}")
        for ident in lire_liste(liste):
            chemin = args.racine / "LabelHand" / f"{ident}_LabelHand.tif"
            if not chemin.exists():
                manquantes.append(ident)
                continue
            lat, aire = aire_pixel_ha(chemin, args.taille)
            lignes.append((ident, partition, lat, aire))

    if manquantes:
        sys.exit(f"{len(manquantes)} masque(s) LabelHand introuvable(s) dans {args.racine / 'LabelHand'} "
                 f"(10 premiers : {manquantes[:10]}). Aucun fichier ecrit.")

    ids = [l[0] for l in lignes]
    if len(ids) != len(set(ids)):
        sys.exit("Identifiants en double dans les listes : aucun fichier ecrit.")

    lignes.sort(key=lambda l: (list(PARTITIONS).index(l[1]), l[0]))
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(args.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tuile", "partition", "lat_centre", "aire_pixel_ha"])
        for ident, partition, lat, aire in lignes:
            w.writerow([ident, partition, f"{lat:.6f}", f"{aire:.8f}"])

    print(f"{len(lignes)} tuiles -> {args.sortie}")
    print(f"{'partition':9s} {'tuiles':>6s} {'min (ha)':>10s} {'mediane':>10s} {'max (ha)':>10s} {'ecart max a 0,01':>17s}")
    for partition in PARTITIONS:
        a = [l[3] for l in lignes if l[1] == partition]
        if a:
            print(f"{partition:9s} {len(a):6d} {min(a):10.5f} {statistics.median(a):10.5f} {max(a):10.5f} {100 * (0.01 - min(a)) / 0.01:16.1f}%")


if __name__ == "__main__":
    main()