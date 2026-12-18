"""Experiment 002: score every categorisation and design on every time split.

Usage (from the repository root):
    python experiments/exp002/run.py                 # full run
    python experiments/exp002/run.py --quick         # 2 splits, 100 repeats, for checking

Writes outputs/exp002/results.parquet (one row per split x KPI x n x design x
categorisation) and outputs/exp002/categorisation_counts.json.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(Path(__file__).parent)]

from kpisampling import designs as D  # noqa: E402
from kpisampling.splits import make_splits  # noqa: E402
import categorisations  # noqa: E402
import loading as L  # noqa: E402

NS = [6, 12, 24]
_G: dict = {}  # per-worker data


def _init(repeats: int, n_random_cats: int) -> None:
    w = L.load_periods(ROOT)
    cells = w.cell.unique()
    cat, noise = L.cm_features(ROOT, cells)
    _G.update(w=w, cells=cells, cat=cat, noise=noise, lab=L.labels(ROOT, cells),
              repeats=repeats, n_random_cats=n_random_cats)


def _spread(H: pd.DataFrame, kpi: str) -> np.ndarray:
    """Per-cell value whose within-group spread drives Neyman allocation (train data only)."""
    if kpi in L.RATIO:
        n, d = H[f"{kpi}_n"].to_numpy(), H[f"{kpi}_d"].to_numpy()
        return n - (n.sum() / d.sum()) * d
    return H[kpi].to_numpy()


def run_split(args) -> tuple[list[dict], dict]:
    i, split = args
    w, cells, R = _G["w"], _G["cells"], _G["repeats"]
    rng = np.random.default_rng(1000 + i)
    train, test = w[split.train], w[split.test]
    H, T = L.cell_values(train, cells), L.cell_values(test, cells)
    cats, stats = categorisations.build(train, cells, _G["cat"], _G["noise"], _G["lab"],
                                        seed=i, n_random=_G["n_random_cats"])
    N = len(cells)
    nodes = [np.flatnonzero(_G["cat"].node.to_numpy() == g) for g in _G["cat"].node.unique()]
    traffic = H.rrc_d.to_numpy()
    groups_of = {name: [np.flatnonzero(labs == g) for g in np.unique(labs)] for name, (_, labs) in cats.items()}
    rows = []

    for kpi in L.KPIS:
        truth, hist_truth = L.network_kpi(T, kpi), L.network_kpi(H, kpi)
        ratio = kpi in L.RATIO
        if ratio:
            tn, td = T[f"{kpi}_n"].to_numpy(), T[f"{kpi}_d"].to_numpy()
            hn, hd = H[f"{kpi}_n"].to_numpy(), H[f"{kpi}_d"].to_numpy()
        else:
            ty, hy = T[kpi].to_numpy(), H[kpi].to_numpy()
        spread = _spread(H, kpi)

        def estimates(idx, wts):
            if ratio:
                e = 100 * D.weighted_ratio(tn, td, idx, wts)
                adj = D.history_adjusted_ratio(e, 100 * D.weighted_ratio(hn, hd, idx, wts), hist_truth)
            else:
                e = D.weighted_mean(ty, idx, wts)
                adj = D.history_adjusted_mean(e, D.weighted_mean(hy, idx, wts), hist_truth)
            return e, adj

        def record(n, design, cat, family, est):
            err = est - truth
            rows.append(dict(split=split.name, kind=split.kind, kpi=kpi, n=n, design=design, cat=cat,
                             family=family, rmse=float(np.sqrt((err ** 2).mean())), bias=float(err.mean())))

        for n in NS:
            e, adj = estimates(*D.srs(N, n, R, rng))
            record(n, "SRS", "-", "baseline", e)
            record(n, "SRS+hist_adj", "-", "baseline", adj)
            record(n, "cluster_nodes", "-", "baseline", estimates(*D.cluster(nodes, n // 3, R, rng))[0])
            record(n, "PPS_traffic", "-", "baseline", estimates(*D.pps(traffic, n, R, rng))[0])
            # the same share of data, spread over cell x periods instead of whole cells
            m = round(len(test) * n / N)
            cp = np.empty(100)
            for r in range(100):
                s = rng.choice(len(test), m, replace=False)
                cp[r] = (100 * test[f"{kpi}_n"].to_numpy()[s].sum() / test[f"{kpi}_d"].to_numpy()[s].sum()
                         if ratio else test[kpi].to_numpy()[s].mean())
            record(n, "SRS_cell_periods", "-", "baseline", cp)

            for name, (family, _) in cats.items():
                groups = groups_of[name]
                sizes = np.array([len(g) for g in groups])
                sd = np.array([spread[g].std(ddof=1) if len(g) > 1 else 0.0 for g in groups])
                for alloc_name, alloc in (("prop", D.proportional(sizes, n)), ("neyman", D.neyman(sizes, sd, n))):
                    if alloc is None:
                        continue
                    e, adj = estimates(*D.stratified(groups, alloc, R, rng))
                    record(n, f"strat_{alloc_name}", name, family, e)
                    if family != "random":
                        record(n, f"strat_{alloc_name}+hist_adj", name, family, adj)
    return rows, {split.name: stats}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=500)
    ap.add_argument("--random-splits", type=int, default=20)
    ap.add_argument("--random-cats", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=0, help="0 = one per CPU")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "outputs/exp002"))
    a = ap.parse_args()
    if a.quick:
        a.repeats, a.random_splits, a.random_cats = 100, 0, 100

    # masks must line up row for row with the cell x period table the workers load
    splits = make_splits(L.load_periods(ROOT).time, n_random=a.random_splits)
    if a.quick:
        splits = splits[:2]

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    rows, counts = [], {}
    workers = a.workers or None
    with Pool(workers, initializer=_init, initargs=(a.repeats, a.random_cats)) as pool:
        for k, (r, c) in enumerate(pool.imap_unordered(run_split, list(enumerate(splits))), 1):
            rows += r
            counts |= c
            print(f"{k}/{len(splits)} splits done ({time.time() - t0:.0f}s)", flush=True)

    res = pd.DataFrame(rows)
    srs = res[res.design == "SRS"].set_index(["split", "kpi", "n"]).rmse
    res["RE"] = res.set_index(["split", "kpi", "n"]).index.map(srs).to_numpy() ** 2 / res.rmse ** 2
    res.to_parquet(out / "results.parquet", index=False)
    json.dump(counts, open(out / "categorisation_counts.json", "w"), indent=1)
    print(f"saved {len(res):,} rows to {out} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
