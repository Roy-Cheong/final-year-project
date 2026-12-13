"""Summarise Experiment 003 (run run.py first).

    python experiments/exp003/analyse.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/exp003"
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
VERDICTS = ["proved", "borderline", "disproved", "census"]


def title(t: str) -> None:
    print(f"\n{'=' * 100}\n{t}\n{'=' * 100}")


def main() -> None:
    g = pd.read_parquet(OUT / "grid.parquet")
    s = pd.read_parquet(OUT / "stratified.parquet")

    title("A. Verdicts by sampling unit and sample-size method (% of all grid rows)")
    v = g.groupby(["unit", "method"]).verdict.value_counts(normalize=True).unstack().reindex(columns=VERDICTS).fillna(0)
    v["rows"] = g.groupby(["unit", "method"]).size()
    print((v[VERDICTS] * 100).round(1).join(v.rows).to_string())

    title("B. When proved without a census: share of the population sampled (median, %)")
    p = g[g.verdict == "proved"]
    print(p.pivot_table(index=["unit", "method"], columns="interval", values="data_used_pct", aggfunc="median")
          .round(1).to_string())

    title("C. The whole network, RRC setup success: n and verdict for every level and interval")
    for unit in ("cell", "node", "period"):
        net = g[(g.unit == unit) & (g.category == "network") & (g.kpi == "rrc")]
        tbl = net.assign(cell=lambda d: d.n.map("{:,}".format) + " " + d.verdict.str[:5] + " (" +
                         d.within_pct.round(1).astype(str) + "%)")
        print(f"\nunit = {unit}  (N = {net.N.iloc[0]:,})")
        print(tbl.pivot_table(index=["method", "level"], columns="interval", values="cell", aggfunc="first").to_string())

    title("D. Every population, 95% confidence: verdict for RRC setup success and PRB utilisation (ratio method)")
    d = g[(g.level == 95) & (g.method == "ratio") & g.kpi.isin(["rrc", "prb"])]
    d = d.assign(res=d.verdict.str[:5] + " n=" + d.n.astype(str) + "/" + d.N.astype(str))
    for unit in ("cell", "node"):
        print(f"\nunit = {unit}")
        print(d[d.unit == unit].pivot_table(index=["category", "population"], columns=["kpi", "interval"],
                                            values="res", aggfunc="first").to_string())

    title("E. Cochran vs ratio method: sample size as % of the population (median over populations and KPIs)")
    print(g.pivot_table(index=["unit", "level"], columns=["method", "interval"], values="data_used_pct",
                        aggfunc="median").round(1).to_string())

    title("F. Why the ratio method fails: verdict by sample size (non-census rows)")
    r = g[(g.method == "ratio") & ~g.census]
    r = r.assign(n_band=pd.cut(r.n, [1, 4, 9, 29, 99, 999, np.inf], labels=["2-4", "5-9", "10-29", "30-99", "100-999", "1000+"]))
    print((r.groupby("n_band", observed=True).verdict.value_counts(normalize=True).unstack()
           .reindex(columns=VERDICTS[:3]).fillna(0) * 100).round(1)
          .join(r.groupby("n_band", observed=True).size().rename("rows")).to_string())

    title("G. Verdicts by KPI (non-census rows)")
    k = g[~g.census]
    print((k.groupby(["method", "kpi"]).verdict.value_counts(normalize=True).unstack()
           .reindex(columns=VERDICTS[:3]).fillna(0) * 100).round(1).to_string())

    title("H. Network KPI from populations: stratified vs simple random sampling at the same n")
    piv = s.pivot_table(index=["unit", "category", "kpi", "level", "interval"], columns="design",
                        values=["within_pct", "rmse"])
    piv[("rmse", "RE")] = (piv[("rmse", "simple_random")] / piv[("rmse", "stratified")]) ** 2
    summary = piv.groupby(level=["unit", "category"]).agg(
        within_strat=(("within_pct", "stratified"), "mean"), within_srs=(("within_pct", "simple_random"), "mean"),
        RE_median=(("rmse", "RE"), "median"))
    print(summary.round(2).to_string())
    print("\nRE by KPI (median over categories, levels and intervals):")
    print(piv[("rmse", "RE")].groupby(level=["unit", "kpi"]).median().unstack().round(2).to_string())


if __name__ == "__main__":
    main()
