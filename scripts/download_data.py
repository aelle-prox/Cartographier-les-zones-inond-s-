"""Télécharge des tuiles Sen1Floods11 (S2Hand + LabelHand) listées dans un fichier."""
import sys
import urllib.request
from pathlib import Path

BASE = "https://storage.googleapis.com/sen1floods11/v1.1/data/flood_events/HandLabeled"
RACINE = Path(__file__).resolve().parents[1] / "data" / "raw"

def telecharger(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        urllib.request.urlretrieve(url, dest)
        return True
    except Exception as e:
        print(f"ECHEC {url} : {e}")
        return False

def main(liste: str) -> None:
    ids = [l.strip() for l in Path(liste).read_text().splitlines() if l.strip()]
    echecs = 0
    for i, tuile in enumerate(ids, 1):
        ok1 = telecharger(f"{BASE}/S2Hand/{tuile}_S2Hand.tif", RACINE / "S2Hand" / f"{tuile}_S2Hand.tif")
        ok2 = telecharger(f"{BASE}/LabelHand/{tuile}_LabelHand.tif", RACINE / "LabelHand" / f"{tuile}_LabelHand.tif")
        echecs += (not ok1) + (not ok2)
        print(f"{i}/{len(ids)} {tuile}")
    print(f"Terminé, {echecs} échec(s).")

if __name__ == "__main__":
    main(sys.argv[1])
