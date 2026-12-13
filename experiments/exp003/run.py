"""Experiment 003: prove or disprove sampled KPIs against the whole network (Spec 003, R6).

For every population (cell level, node level and cell x 15-minute periods), KPI,
confidence level and confidence interval, the sample size comes from Cochran's
table formula or the ratio method. Repeated random samples then check how often
the sampled KPI lands within the interval of the population's true KPI.

Usage (from the repository root):
    python experiments/exp003/run.py            # full run
    python experiments/exp003/run.py --quick    # fewer repeats, for checking
"""

from __future__ import annotations

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments/exp002")]

from kpisampling import designs as D  # noqa: E402
from kpisampling.adapters.synthetic_3gpp import Synthetic3gppAdapter  # noqa: E402
from kpisampling.categorise import CELL_CATEGORIES, NODE_CATEGORIES, categorise_cells, categorise_nodes  # noqa: E402
from kpisampling.evaluate import wilson_interval  # noqa: E402
from kpisampling.sampling import ratio_sample_size, sample_size  # noqa: E402
import loading as L  # noqa: E402  (cell x period KPI components, shared with Experiment 002)

LEVELS = [90, 95, 99]
INTERVALS = [1, 2, 3, 5]
KPIS = ["rrc", "bearer", "ho", "avail", "prb", "thp"]
RELATIVE = {"thp"}          # interval is % of the value; all others are percentage points
PLAN_DAYS = 15              # the ratio method plans n from the first 15 days
_G: dict = {}


# ---- unit tables -------------------------------------------------------------------
def build_units() -> dict[str, tuple[pd.DataFrame, pd.DataFrame]]:
    """For each unit type: (values over all 30 days, values over the planning days), one row per unit."""
    ad = Synthetic3gppAdapter(ROOT / "data/baseline", ROOT / "data/pm_kpis.parquet")
    cells = categorise_cells(ad.load_cells(), ad.load_relations(), ad.load_attributes())
    nodes = categorise_nodes(cells)
    w = L.load_periods(ROOT)
    plan = w[w.time.dt.day <= PLAN_DAYS]
    keys = cells.index

    def cell_table(rows):
        return L.cell_values(rows, keys).join(cells[CELL_CATEGORIES + ["node_id"]])

    def node_table(rows):
        v = L.cell_values(rows, keys).join(cells[["node_id"]])
        agg = {f"{k}_{s}": "sum" for k in L.RATIO for s in "nd"} | {k: "mean" for k in L.MEAN}
        return v.groupby("node_id").agg(agg).join(nodes[NODE_CATEGORIES])

    def period_table(rows):
        t = rows.drop(columns="time").set_index("cell").join(cells[CELL_CATEGORIES])
        return t.reset_index(drop=True)

    return {"cell": (cell_table(w), cell_table(plan)),
            "node": (node_table(w), node_table(plan)),
            "period": (period_table(w), period_table(plan))}


def populations(unit: str, table: pd.DataFrame) -> list[tuple[str, str, np.ndarray]]:
    """(category, value, member positions); 'network' is the whole table."""
    cats = NODE_CATEGORIES if unit == "node" else CELL_CATEGORIES
    out = [("network", "all", np.arange(len(table)))]
    for c in cats:
        for v in sorted(table[c].unique()):
            members = np.flatnonzero(table[c].to_numpy() == v)
            if len(members) < len(table):
                out.append((c, v, members))
    return out


# ---- estimation --------------------------------------------------------------------
def kpi_from(table: pd.DataFrame, kpi: str, idx: np.ndarray) -> np.ndarray:
    """KPI of each row of sampled positions (idx: repeats x n)."""
    if kpi in L.RATIO:
        n, d = table[f"{kpi}_n"].to_numpy(), table[f"{kpi}_d"].to_numpy()
        return 100 * n[idx].sum(axis=1) / d[idx].sum(axis=1)
    return table[kpi].to_numpy()[idx].mean(axis=1)


def draw(N: int, n: int, repeats: int, rng) -> np.ndarray:
    if N <= 5000:
        return D.srs(N, n, repeats, rng)[0]
    return np.stack([rng.choice(N, n, replace=False) for _ in range(repeats)])


def planned_n(method: str, plan: pd.DataFrame, kpi: str, N: int, level: int, interval: int) -> int:
    if method == "cochran":
        return sample_size(N, level, interval / 100)
    if kpi in L.RATIO:
        num, den, margin = plan[f"{kpi}_n"], plan[f"{kpi}_d"], interval / 100
    else:
        num, den = plan[kpi], np.ones(len(plan))
        margin = interval / 100 * num.mean() if kpi in RELATIVE else interval
    return ratio_sample_size(num, den, N, level, margin, min_n=2)


def run_population(args) -> list[dict]:
    unit, category, value, members = args
    full, plan = _G["units"][unit]
    P = full.iloc[members].reset_index(drop=True)
    # planning rows are selected by category, since the period unit's plan table is shorter
    Pp = plan if category == "network" else plan[plan[category] == value]
    N = len(P)
    repeats = _G["repeats_period"] if unit == "period" else _G["repeats"]
    rng = np.random.default_rng(abs(hash((unit, category, value))) % 2**32)
    cache: dict[int, np.ndarray] = {}   # n -> sampled positions, shared by every KPI
    rows = []
    for kpi in KPIS:
        truth = kpi_from(P, kpi, np.arange(N)[None, :])[0]
        for method in ("cochran", "ratio"):
            for level in LEVELS:
                for interval in INTERVALS:
                    n = planned_n(method, Pp, kpi, N, level, interval)
                    if n not in cache and n < N:
                        cache[n] = draw(N, n, repeats, rng)
                    est = np.full(repeats, truth) if n >= N else kpi_from(P, kpi, cache[n])
                    margin = interval / 100 * truth if kpi in RELATIVE else interval
                    err = np.abs(est - truth)
                    hits = int((err <= margin + 1e-12).sum())
                    lo, hi = wilson_interval(hits, repeats)
                    rate = 100 * hits / repeats
                    census = n >= N
                    verdict = ("census" if census else "proved" if rate >= level
                               else "disproved" if hi < level else "borderline")
                    rows.append(dict(unit=unit, category=category, population=value, N=N, kpi=kpi,
                                     method=method, level=level, interval=interval, n=min(n, N),
                                     data_used_pct=100 * min(n, N) / N, census=census,
                                     within_pct=rate, wilson_lo=lo, wilson_hi=hi, verdict=verdict,
                                     mean_abs_err=float(err.mean()), max_abs_err=float(err.max()),
                                     truth=float(truth)))
    return rows


def run_stratified(args) -> list[dict]:
    """Network KPI: stratified over one categorisation's populations vs simple random, same n."""
    unit, category = args
    full, _ = _G["units"][unit]
    N = len(full)
    repeats = _G["repeats_period"] if unit == "period" else _G["repeats"]
    rng = np.random.default_rng(abs(hash((unit, category, "strat"))) % 2**32)
    labs = full[category].to_numpy()
    groups = [np.flatnonzero(labs == g) for g in np.unique(labs)]
    rows = []
    for level in LEVELS:
        for interval in INTERVALS:
            n = sample_size(N, level, interval / 100)
            alloc = D.proportional([len(g) for g in groups], n)
            if n >= N or alloc is None:
                continue
            if unit == "period":
                parts = [np.stack([g[rng.choice(len(g), k, replace=False)] for _ in range(repeats)])
                         for g, k in zip(groups, alloc)]
                idx = np.hstack(parts)
                wts = np.hstack([np.full((repeats, k), len(g) / k) for g, k in zip(groups, alloc)])
            else:
                idx, wts = D.stratified(groups, alloc, repeats, rng)
            srs_idx = draw(N, n, repeats, rng)
            for kpi in KPIS:
                truth = kpi_from(full, kpi, np.arange(N)[None, :])[0]
                margin = interval / 100 * truth if kpi in RELATIVE else interval
                if kpi in L.RATIO:
                    strat = 100 * D.weighted_ratio(full[f"{kpi}_n"], full[f"{kpi}_d"], idx, wts)
                else:
                    strat = D.weighted_mean(full[kpi], idx, wts)
                for design, est in (("stratified", strat), ("simple_random", kpi_from(full, kpi, srs_idx))):
                    err = np.abs(est - truth)
                    rows.append(dict(unit=unit, category=category, kpi=kpi, level=level, interval=interval,
                                     n=n, design=design, within_pct=100 * float((err <= margin + 1e-12).mean()),
                                     rmse=float(np.sqrt((err ** 2).mean()))))
    return rows


def _init(repeats: int, repeats_period: int) -> None:
    _G.update(units=build_units(), repeats=repeats, repeats_period=repeats_period)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=2000)
    ap.add_argument("--repeats-period", type=int, default=300)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "outputs/exp003"))
    a = ap.parse_args()
    if a.quick:
        a.repeats, a.repeats_period = 200, 30
    t0 = time.time()
    units = build_units()
    jobs = [(u, c, v, m) for u in units for c, v, m in populations(u, units[u][0])]
    strat_jobs = [(u, c) for u in ("cell", "period") for c in CELL_CATEGORIES] + [("node", c) for c in NODE_CATEGORIES
                                                                                 if units["node"][0][c].nunique() > 1]
    print(f"{len(jobs)} populations, {len(strat_jobs)} stratified comparisons ({time.time() - t0:.0f}s)", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with Pool(initializer=_init, initargs=(a.repeats, a.repeats_period)) as pool:
        grid = [r for rows in pool.imap_unordered(run_population, jobs) for r in rows]
        print(f"grid done ({time.time() - t0:.0f}s)", flush=True)
        strat = [r for rows in pool.imap_unordered(run_stratified, strat_jobs) for r in rows]
    pd.DataFrame(grid).to_parquet(out / "grid.parquet", index=False)
    pd.DataFrame(strat).to_parquet(out / "stratified.parquet", index=False)
    print(f"saved {len(grid):,} grid rows and {len(strat):,} stratified rows to {out} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
