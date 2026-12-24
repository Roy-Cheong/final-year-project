"""Build the data behind the status dashboard (Spec 005).

Usage (from the repository root, after experiments/exp003/run.py):
    python dashboard/build.py               # writes dashboard/data.js
    python dashboard/build.py --json DIR    # also writes one JSON file per dataset

Only summaries are written, never counters or cell names. The "early checks"
are exploratory: they are computed here and are not yet an experiment.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments/exp002")]

from kpisampling.sampling import ratio_sample_size, sample_size  # noqa: E402
import loading as L  # noqa: E402  (cell x period KPI components, shared with Experiment 002)

Z = 1.96   # 95% confidence
KPI_NAMES = {"rrc": "RRC setup success", "bearer": "Bearer setup success", "ho": "Handover success",
             "prb": "PRB utilisation", "thp": "Throughput"}

# Copied from the write-ups: RRC setup success, 12 cells or the same share of data.
EXP001 = [("Periods from every cell", 1000), ("History groups and history correction", 21),
          ("History correction only", 12), ("Groups by power tier", 7.8), ("Whole nodes", 1.4),
          ("Random cells (the baseline)", 1), ("Busier cells picked more often", 0.8)]
EXP002 = [("Past to future", 16, 580), ("Future to past", 9.6, 934), ("Alternating days or weeks", 951, 1011),
          ("Weekday to weekend, day to night", 2589, 1145), ("Random days", 257, 1114)]


# ---- experiment results --------------------------------------------------------------
def sizes(grid: pd.DataFrame) -> list[dict]:
    """Cochran sample size for the whole network, for cells and for cell-periods."""
    net = grid[(grid.category == "network") & (grid.kpi == "rrc") & (grid.method == "cochran")
               & grid.unit.isin(["cell", "period"])]
    return [dict(key=f"{r.unit}-{r.level}-{r.interval}", population=int(r.N), sampled=int(r.n),
                 share_pct=round(100 * r.n / r.N, 1)) for r in net.itertuples()]


def verdicts(grid: pd.DataFrame) -> list[dict]:
    counts = grid.groupby(["method", "unit"]).verdict.value_counts().unstack(fill_value=0)
    rows = []
    for method in ("cochran", "ratio"):
        for unit in ("period", "cell", "node"):
            c = counts.loc[(method, unit)]
            rows.append(dict(key=f"{method}-{unit}", tests=int(c.sum()), **{
                v: round(100 * int(c.get(v, 0)) / int(c.sum()), 1)
                for v in ("proved", "borderline", "disproved", "census")}))
    return rows


# ---- early checks --------------------------------------------------------------------
def coverage(cells: pd.DataFrame, repeats: int = 20_000) -> list[dict]:
    """How often a 95% interval from n random cells contains the true KPI."""
    rng = np.random.default_rng(1)
    N, rows = len(cells), []
    for kpi, name in KPI_NAMES.items():
        ratio = kpi in L.RATIO
        num = cells[f"{kpi}_n" if ratio else kpi].to_numpy(float)
        den = cells[f"{kpi}_d"].to_numpy(float) if ratio else np.ones(N)
        truth, row = num.sum() / den.sum(), dict(kpi=name)
        for n in (12, 30):
            i = rng.random((repeats, N)).argsort(axis=1)[:, :n]
            est = num[i].sum(axis=1) / den[i].sum(axis=1)
            spread = (num[i] - est[:, None] * den[i]).std(axis=1, ddof=1) / den[i].mean(axis=1)
            half = Z * spread * math.sqrt((1 - n / N) / n)
            row[f"cells_{n}"] = round(float(100 * (np.abs(est - truth) <= half).mean()), 1)
        rows.append(row)
    return rows


class TwoStage:
    """Predicted 95% margin for RRC setup success from m cells and b periods in each (Spec 004)."""

    def __init__(self, w: pd.DataFrame, N: int):
        num, den = w.rrc_n.to_numpy(float), w.rrc_d.to_numpy(float)
        z = (100 * (num - num.sum() / den.sum() * den) / den.mean()).reshape(N, -1)
        self.N, self.M = z.shape
        self.between, self.within = z.mean(axis=1).var(ddof=1), z.var(axis=1, ddof=1).mean()

    def margin(self, m: int, b: int) -> float:
        var = (1 - m / self.N) * self.between / m + (1 - b / self.M) * self.within / (m * b)
        return Z * math.sqrt(max(0.0, var))


def throughput_pilot(w: pd.DataFrame, repeats: int = 3000) -> dict:
    """Throughput at 95% / 1%: sample size planned on days 1-15, or on 300 periods from the full month."""
    rng = np.random.default_rng(5)
    y = w.thp.to_numpy()
    old = w[w.time.dt.day <= 15].thp.to_numpy()
    margin = 0.01 * y.mean()

    def planned(x):
        return ratio_sample_size(x, np.ones(len(x)), len(y), 95, margin, min_n=2)

    n_old, old_hits, new_hits, new_n = planned(old), 0, 0, 0
    for _ in range(repeats):
        old_hits += abs(y[rng.integers(0, len(y), n_old)].mean() - y.mean()) <= margin
        pilot = rng.integers(0, len(y), 300)
        n = max(300, planned(y[pilot]))
        sample = np.concatenate([pilot, rng.integers(0, len(y), n - 300)])
        new_hits += abs(y[sample].mean() - y.mean()) <= margin
        new_n += n
    return dict(old_pilot_hit_pct=round(100 * old_hits / repeats), old_pilot_n=n_old,
                new_pilot_hit_pct=round(100 * new_hits / repeats), new_pilot_n=round(new_n / repeats))


def facts(grid: pd.DataFrame, w: pd.DataFrame, cells: pd.DataFrame, two: TwoStage) -> list[dict]:
    """Single numbers quoted in the text."""
    N, M = two.N, two.M
    faulty = int(L.labels(ROOT, cells.index).health_state.eq("faulty").sum())
    success = pd.DataFrame({k: cells[f"{k}_n"] / cells[f"{k}_d"] for k in L.RATIO}).corr()
    cochran = grid[grid.method == "cochran"]
    thp = grid[(grid.method == "ratio") & (grid.kpi == "thp") & ~grid.census]
    prb = w.prb.to_numpy().reshape(N, M)
    within_hour = (w.prb - w.groupby(w.time.dt.hour).prb.transform("mean")).var()
    out = dict(
        cells=N, nodes=len({c.split("/")[0] for c in cells.index}), days=w.time.dt.day.nunique(), periods=len(w),
        tests=len(grid), cochran_tests=len(cochran), cochran_failed=int((cochran.verdict == "disproved").sum()),
        throughput_failed_pct=round(100 * float((thp.verdict == "disproved").mean())),
        faulty=faulty, miss_faulty_pct=round(100 * math.comb(N - faulty, 12) / math.comb(N, 12)),
        margin_in_std_errors=round(3 / (two.margin(57, M) / Z)),
        success_correlation=round(float(success.to_numpy().min()), 2),
        prb_within_pct=round(100 * float(prb.var(axis=1).mean() / prb.var())),
        hour_gain=round(float(w.prb.var() / within_hour), 1),
        cochran_10000=sample_size(10_000, 95, 0.03),
        ten_cells_margin=round(two.margin(10, M), 2), ten_cells_data=10 * M,
        all_cells_margin=round(two.margin(N, 4), 2), all_cells_data=N * 4,
        **throughput_pilot(w))
    return [dict(key=k, value=v) for k, v in out.items()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", default=str(ROOT / "outputs/exp003/grid.parquet"))
    ap.add_argument("--json", help="folder for one JSON file per dataset, with this script attached")
    a = ap.parse_args()

    grid, w = pd.read_parquet(a.grid), L.load_periods(ROOT)
    names = w.cell.unique()
    cells = L.cell_values(w, names)
    two = TwoStage(w, len(names))
    data = {
        "sizes": sizes(grid),
        "verdicts": verdicts(grid),
        "designs": [dict(design=d, gain=g) for d, g in EXP001],
        "splits": [dict(split=s, history=h, periods=p) for s, h, p in EXP002],
        "coverage": coverage(cells),
        "twostage": [dict(cells=m, periods=b, margin=round(two.margin(m, b), 3)) for m in (10, 20, 30, 60)
                     for b in (1, 2, 4, 8, 16, 32, 96, 288, 960, two.M)],
        "facts": facts(grid, w, cells, two),
    }
    body = json.dumps(data, allow_nan=False).replace("], ", "]," + chr(10)).replace("}, ", "}," + chr(10))
    (Path(__file__).parent / "data.js").write_text(
        "// Generated by dashboard/build.py. Do not edit by hand." + chr(10) + f"window.DASH_DATA = {body};" + chr(10),
        encoding="utf-8", newline=chr(10))
    if a.json:
        code = Path(__file__).read_text(encoding="utf-8")
        for name, rows in data.items():
            meta = [{"label": "build.py", "value": code, "type": "code", "lang": "python"}]
            Path(a.json, f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}), encoding="utf-8")
    print(f"wrote {len(data)} datasets to dashboard/data.js")


if __name__ == "__main__":
    main()
