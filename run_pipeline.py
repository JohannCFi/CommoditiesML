import argparse
from gci.pipeline import run

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Global Commodity Intelligence - pipeline")
    ap.add_argument("--source", choices=["auto", "real", "synthetic"], default="auto")
    ap.add_argument("--commodities", nargs="*", default=None)
    a = ap.parse_args()
    run(a.source, a.commodities)
