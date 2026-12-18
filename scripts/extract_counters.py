"""Pull selected counters out of pm.ndjson.gz into one small Parquet file.

Much faster than converting all 44.5M rows: lines for other counters are
skipped before they are parsed.

Usage:
    python scripts/extract_counters.py                       # RRC setup counters
    python scripts/extract_counters.py --counters A B C
    python scripts/extract_counters.py --list                # show counter names
"""

import argparse
import gzip
import json
import time
from collections import Counter

import pandas as pd

DEFAULT = ["RRC.ConnEstabAtt", "RRC.ConnEstabSucc"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/baseline/pm.ndjson.gz")
    ap.add_argument("--out", default="data/pm_rrc.parquet")
    ap.add_argument("--counters", nargs="+", default=DEFAULT)
    ap.add_argument("--list", action="store_true", help="list counter names in the first 2M rows")
    args = ap.parse_args()

    if args.list:
        names = Counter()
        with gzip.open(args.src, "rt", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                names[json.loads(line)["counter"]] += 1
                if i >= 2_000_000:
                    break
        for name in sorted(names):
            print(name)
        return

    needles = [f'"{c}"' for c in args.counters]
    rows = []
    start = time.time()
    with gzip.open(args.src, "rt", encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            if any(n in line for n in needles):
                rec = json.loads(line)
                if rec.get("counter") in args.counters:
                    rows.append((rec["counter"], rec["mo_instance"], rec["rop_start"], rec["value"]))
            if i % 5_000_000 == 0:
                print(f"{i:,} lines read, {len(rows):,} kept ({time.time() - start:.0f}s)")

    if not rows:
        raise SystemExit(f"None of {args.counters} found. Run with --list to see counter names.")
    df = pd.DataFrame(rows, columns=["counter", "mo_instance", "rop_start", "value"])
    df.to_parquet(args.out, index=False)
    print(f"done: {len(df):,} rows -> {args.out}")


if __name__ == "__main__":
    main()
