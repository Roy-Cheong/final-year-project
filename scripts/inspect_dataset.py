"""Print the structure of the dataset (quick: reads CM, labels and the first PM rows).

Usage:
    python scripts/inspect_dataset.py [--data data/baseline]
"""

import argparse
import gzip
import json
from pathlib import Path

import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/baseline")
    args = ap.parse_args()
    data = Path(args.data)

    cm = pd.read_json(data / "cm.json", dtype=False)
    print("CM columns:", list(cm.columns))
    print("CM rows:", len(cm))
    print("\nCM classes (count, example DN):")
    for cls, group in cm.groupby("mo_class"):
        print(f"  {cls:28s} {group.mo_instance.nunique():6d}  {group.mo_instance.iloc[0]}")
    rel = cm[cm.mo_class.str.contains("Relation")]
    if not rel.empty:
        print("\nRelation parameters:", sorted(rel.parameter.unique()))

    labels = pd.read_json(data / "entity_labels.json", dtype=False)
    print("\nLabel columns:", list(labels.columns))
    print("Example cell_dn:", labels.cell_dn.iloc[0])

    with gzip.open(data / "pm.ndjson.gz", "rt", encoding="utf-8") as fh:
        first = json.loads(next(fh))
    print("\nPM keys:", list(first.keys()))
    print("PM example:", first)


if __name__ == "__main__":
    main()
