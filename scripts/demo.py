"""Demo 1: dataset -> categories -> populations -> sample sizes -> sampled vs full KPI.

Run after scripts/extract_counters.py:
    python scripts/demo.py
"""

import argparse

import pandas as pd

from kpisampling.adapters.synthetic_3gpp import Synthetic3gppAdapter
from kpisampling.categorise import categorise
from kpisampling.evaluate import repeated_sampling
from kpisampling.kpi import ratio, ratio_table
from kpisampling.populations import build_populations, population_sizes
from kpisampling.sampling import ratio_sample_size, sample_size


def title(text: str) -> None:
    print(f"\n{'=' * 70}\n{text}\n{'=' * 70}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/baseline")
    ap.add_argument("--pm", default="data/pm_rrc.parquet")
    ap.add_argument("--num", default="RRC.ConnEstabSucc")
    ap.add_argument("--den", default="RRC.ConnEstabAtt")
    ap.add_argument("--confidence", type=float, default=95)
    ap.add_argument("--margin", type=float, default=0.03)
    ap.add_argument("--repeats", type=int, default=200)
    ap.add_argument("--pilot", type=int, default=500, help="pilot sample size for the ratio method")
    args = ap.parse_args()
    pd.set_option("display.width", 120)

    adapter = Synthetic3gppAdapter(args.data, args.pm)

    # 1. Load through the adapter -------------------------------------------
    title("1. Dataset loaded through the adapter")
    cm = adapter.load_cm()
    cells = adapter.load_cells()
    print(f"CM records: {len(cm):,}")
    print(f"Cells: {len(cells)}  ({cells.technology.value_counts().to_dict()})")
    print(f"Nodes: {cells.node_id.nunique()}")
    try:
        relations = adapter.load_relations()
        print(f"Cell relations: {len(relations)}")
    except Exception as exc:  # demo keeps going without relations
        relations = None
        print(f"Cell relations: skipped ({exc})")

    # 2. KPI per cell -------------------------------------------------------
    title("2. RRC setup success rate (30 days)")
    pm = adapter.load_pm([args.num, args.den])
    pm = pm[pm.cell_key.isin(cells.cell_key)]
    per_cell = ratio_table(pm, args.num, args.den, by=["cell_key"])
    per_cell["rrc_ssr_pct"] = 100 * per_cell.num / per_cell.den
    truth = ratio(per_cell, scale=100)
    print(f"Network RRC setup success rate: {truth:.2f}%")
    print("\nLowest 5 cells:")
    print(per_cell.sort_values("rrc_ssr_pct").head(5)[["cell_key", "rrc_ssr_pct"]].to_string(index=False))

    # 3. Categories and populations ------------------------------------------
    title("3. Categories -> populations")
    categorised = categorise(cells, relations)
    pops = build_populations(categorised)
    print(population_sizes(pops).to_string())

    # 4. Sample sizes -------------------------------------------------------
    title(f"4. Sample size needed at {args.confidence:g}% / ±{args.margin:.0%}")
    rows = [("whole network", len(cells))] + [(k, len(v)) for k, v in pops.items()]
    for name, size in rows:
        n = sample_size(size, args.confidence, args.margin)
        print(f"  {name:22s} N = {size:>7,}  ->  n = {n:>6,}  ({100 * n / size:.0f}% of N)")
    print("\n  -> With 60 cells, sampling cells saves almost nothing.")
    print("     (Cochran's formula here: KPI treated as a simple proportion, p = 0.5.)")

    # 5. Sampling cell x 15-minute periods instead ---------------------------
    title("5. Sampling cell x 15-minute periods instead of cells")
    units = ratio_table(pm, args.num, args.den, by=["cell_key", "rop_start"])
    units = units[units.den > 0].reset_index(drop=True)
    N = len(units)
    print(f"  Population of cell-periods: {N:,}")
    print(f"  Full-network KPI:           {truth:.2f}%")

    # Two ways to choose n:
    #   Cochran: treats the KPI as a simple proportion with p = 0.5 (ignores the data)
    #   Ratio:   uses the spread of a small pilot sample (Lohr 2021, section 4.1)
    n_cochran = sample_size(N, args.confidence, args.margin)
    pilot = units.sample(n=min(N, args.pilot), random_state=0)
    n_ratio = ratio_sample_size(pilot.num, pilot.den, N, args.confidence, args.margin)
    print(f"  Pilot sample:               {len(pilot):,} cell-periods\n")

    label = f"Within ±{100 * args.margin:g} pts"
    print(f"  {'method':10s}{'n':>8s}{'data used':>11s}{'mean err':>10s}{'max err':>9s}"
          f"{label:>17s}{'CI coverage':>13s}")
    for method, n in (("Cochran", n_cochran), ("Ratio", n_ratio)):
        r = repeated_sampling(units, n, truth, margin=100 * args.margin,
                              repeats=args.repeats, confidence=args.confidence)
        print(f"  {method:10s}{n:>8,}{r['data_used_pct']:>10.1f}%{r['mean_abs_error']:>10.3f}"
              f"{r['max_abs_error']:>9.3f}{r['within_margin_pct']:>16.1f}%{r['ci_coverage_pct']:>12.1f}%")
    print(f"\n  CI coverage should be close to {args.confidence:g}% if the ratio method is right.")
    print("  Errors are in percentage points.")


if __name__ == "__main__":
    main()
