# Ancien prototype (voir gci/) : collecte, variables, walk-forward et évaluation,
# puis écriture de outputs/results.pkl, lu par le tableau de bord Streamlit.
# L'application actuelle se reconstruit avec reconstruire_etude.py.
import argparse
from gci.pipeline import run

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Global Commodity Intelligence - pipeline")
    ap.add_argument("--source", choices=["auto", "real", "synthetic"], default="real")
    ap.add_argument("--commodities", nargs="*", default=None)
    a = ap.parse_args()
    run(a.source, a.commodities)
