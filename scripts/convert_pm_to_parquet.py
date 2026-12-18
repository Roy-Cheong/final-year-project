"""Convert pm.ndjson.gz to Parquet, one chunk at a time (run once).

Usage:
    python scripts/convert_pm_to_parquet.py [--src data/baseline/pm.ndjson.gz] [--out data/pm_parquet]
"""

import argparse
import os

import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/baseline/pm.ndjson.gz")
    ap.add_argument("--out", default="data/pm_parquet")
    ap.add_argument("--chunksize", type=int, default=1_000_000)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    total = 0
    for i, chunk in enumerate(pd.read_json(args.src, lines=True, chunksize=args.chunksize)):
        chunk.to_parquet(os.path.join(args.out, f"part-{i:03d}.parquet"), index=False)
        total += len(chunk)
        print(f"part {i:03d}: {total:,} rows written")
    print("done")


if __name__ == "__main__":
    main()
