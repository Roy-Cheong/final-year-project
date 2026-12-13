"""Generate about 1,000 categorisations of the cells from train data and CM, plus random controls.

Every categorisation is an array of group labels, one per cell. Identical
partitions (same groups under different names) are counted once.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from loading import KPIS, BAD_IS_HIGH, cell_values, kpi_per_cell, cm_combinations

BUSY_HOURS = range(17, 23)
NIGHT_HOURS = [23, 0, 1, 2, 3, 4, 5, 6]


def qbins(x, k: int) -> np.ndarray:
    """k quantile groups by rank; missing values form their own group."""
    x = pd.Series(np.asarray(x, dtype=float))
    out = pd.Series("NA", index=x.index)
    ok = x.notna()
    if ok.sum() >= k:
        out[ok] = pd.qcut(x[ok].rank(method="first"), k, labels=False).astype(int).astype(str)
    return out.to_numpy()


def kmeans(X: np.ndarray, k: int, seed: int, iters: int = 100) -> np.ndarray:
    X = (X - X.mean(0)) / np.where(X.std(0) > 0, X.std(0), 1)
    rng = np.random.default_rng(seed)
    centres = X[rng.choice(len(X), k, replace=False)]
    for _ in range(iters):
        assign = ((X[:, None, :] - centres[None]) ** 2).sum(-1).argmin(1)
        centres = np.array([X[assign == j].mean(0) if (assign == j).any() else centres[j] for j in range(k)])
    return assign.astype(str)


def tree_groups(X: np.ndarray, y: np.ndarray, depth: int, min_leaf: int) -> np.ndarray:
    """Greedy regression tree: leaves are groups of cells with similar y."""
    leaf = np.zeros(len(y), dtype=int)

    def grow(rows, d, label):
        leaf[rows] = label
        if d == 0 or len(rows) < 2 * min_leaf:
            return label + 1
        best = None
        sse = ((y[rows] - y[rows].mean()) ** 2).sum()
        for j in range(X.shape[1]):
            order = rows[np.argsort(X[rows, j], kind="stable")]
            for cut in range(min_leaf, len(order) - min_leaf + 1):
                if X[order[cut - 1], j] == X[order[cut], j] if cut < len(order) else True:
                    continue
                a, b = order[:cut], order[cut:]
                gain = sse - ((y[a] - y[a].mean()) ** 2).sum() - ((y[b] - y[b].mean()) ** 2).sum()
                if best is None or gain > best[0]:
                    best = (gain, a, b)
        if best is None or best[0] <= 0:
            return label + 1
        nxt = grow(best[1], d - 1, label)
        return grow(best[2], d - 1, nxt)

    grow(np.arange(len(y)), depth, 0)
    return leaf.astype(str)


def _canonical(labels: np.ndarray) -> tuple:
    _, first = np.unique(labels, return_index=True)
    order = {lab: i for i, lab in enumerate(labels[np.sort(first)])}
    return tuple(order[x] for x in labels)


def build(train: pd.DataFrame, cells, cat: pd.DataFrame, noise: pd.DataFrame, lab: pd.DataFrame,
          seed: int = 0, n_random: int = 1000) -> tuple[dict, dict]:
    """Return ({name: (family, labels)}, stats)."""
    cells = list(cells)
    N = len(cells)
    rng = np.random.default_rng(seed)
    raw: list[tuple[str, str, np.ndarray]] = []
    add = lambda fam, name, labs: raw.append((fam, f"{fam}:{name}", np.asarray(labs).astype(str)))

    # --- CM and CM noise
    for name, labs in cm_combinations(cat).items():
        add("CM", name, labs)
    for col in noise:
        for k in range(2, 7):
            add("CM_noise", f"{col}_q{k}", qbins(noise[col], k))

    # --- history: bins of each KPI (and traffic) over several train windows
    days = np.sort(train.time.dt.normalize().unique())
    hours = train.time.dt.hour
    windows = {
        "all": np.ones(len(train), bool),
        "last1": train.time.dt.normalize().isin(days[-1:]).to_numpy(),
        "last3": train.time.dt.normalize().isin(days[-3:]).to_numpy(),
        "last7": train.time.dt.normalize().isin(days[-7:]).to_numpy(),
        "first3": train.time.dt.normalize().isin(days[:3]).to_numpy(),
        "busy": hours.isin(BUSY_HOURS).to_numpy(),
        "night": hours.isin(NIGHT_HOURS).to_numpy(),
    }
    bases = KPIS + ["traffic"]

    def base_values(rows) -> dict[str, np.ndarray]:
        v = cell_values(rows, cells)
        out = {k: kpi_per_cell(v, k) for k in KPIS}
        out["traffic"] = v.rrc_d.to_numpy()
        return out

    hist = {}
    for wname, mask in windows.items():
        if mask.sum() == 0:
            continue
        hist[wname] = base_values(train[mask])
        for b in bases:
            for k in range(2, 13):
                add("history", f"{b}_{wname}_q{k}", qbins(hist[wname][b], k))
    full = hist["all"]

    # volatility (day-to-day spread) and trend (late minus early half of train)
    daily = cell_values(train.assign(cell=list(zip(train.cell, train.time.dt.normalize()))), None)
    daily.index = pd.MultiIndex.from_tuples(daily.index, names=["cell", "day"])
    half = len(days) // 2
    early = base_values(train[train.time.dt.normalize().isin(days[:max(half, 1)])])
    late = base_values(train[train.time.dt.normalize().isin(days[max(half, 1):])]) if len(days) > 1 else early
    for b in KPIS:
        dv = pd.Series(kpi_per_cell(daily, b), index=daily.index)
        vol = dv.groupby(level="cell").std().reindex(cells).to_numpy()
        for k in range(2, 7):
            add("history_volatility", f"{b}_q{k}", qbins(vol, k))
            add("history_trend", f"{b}_q{k}", qbins(late[b] - early[b], k))
        # worst x% of cells as their own stratum
        score = full[b] if b in BAD_IS_HIGH else -full[b]
        for pct in (5, 10, 15, 20, 30):
            flag = np.zeros(N, int)
            flag[np.argsort(-score)[:max(2, round(N * pct / 100))]] = 1
            add("history_outliers", f"{b}_worst{pct}", flag)

    # --- clustering on profiles
    hourly = train.groupby(["cell", hours]).rrc_d.mean().unstack().reindex(cells)
    hourly = hourly.div(hourly.mean(1), axis=0).fillna(0).to_numpy()
    weekly = train.groupby(["cell", train.time.dt.day_of_week]).rrc_d.mean().unstack().reindex(cells)
    weekly = weekly.div(weekly.mean(1), axis=0).fillna(0).to_numpy()
    kpimat = np.column_stack([full[k] for k in KPIS])
    profiles = {
        "all_kpis": kpimat,
        "success": np.column_stack([full[k] for k in ("rrc", "bearer", "ho")]),
        "load": np.column_stack([full[k] for k in ("prb", "thp", "traffic")]),
        "hourly_shape": hourly,
        "weekly_shape": weekly,
        "kpis_and_hourly": np.hstack([kpimat, hourly]),
    }
    for pname, X in profiles.items():
        if X.shape[1] == 0 or np.allclose(X.std(0), 0):
            continue
        for k in range(2, 9):
            for s in range(4):
                add("clustering", f"{pname}_k{k}_s{s}", kmeans(X, k, seed=s))

    # --- learned: trees where early train predicts late train
    feats = np.column_stack([early[k] for k in bases] + [
        (cat.technology == "NR").to_numpy(), cat.sector.astype(float).to_numpy(),
        cat.degree.astype(float).to_numpy(), pd.factorize(cat.power_tier)[0]])
    for b in KPIS:
        for depth in (1, 2, 3, 4):
            for min_leaf in (3, 5, 8):
                add("learned_tree", f"{b}_d{depth}_m{min_leaf}", tree_groups(feats.astype(float), late[b], depth, min_leaf))

    # --- hybrid: a CM factor crossed with history bins
    for factor in [c for c in cat.columns if c != "node"]:
        for b in bases:
            for k in (2, 3, 4):
                add("hybrid", f"{factor}x{b}_q{k}", cat[factor].to_numpy() + "|" + qbins(full[b], k))

    # --- oracle (upper bound only) and random controls
    for col in lab:
        add("oracle", col, lab[col].to_numpy())
    for i in range(n_random):
        k = 2 + i % 7
        add("random", f"{i:04d}_k{k}", rng.permutation(np.arange(N) % k))

    # --- deduplicate identical partitions (random ones are kept as they are)
    seen, cats, dupes = {}, {}, 0
    for fam, name, labs in raw:
        if len(np.unique(labs)) < 2:
            continue
        key = _canonical(labs)
        if fam != "random" and key in seen:
            dupes += 1
            continue
        seen.setdefault(key, name)
        cats[name] = (fam, labs)
    fams = pd.Series([f for f, _ in cats.values()]).value_counts().to_dict()
    return cats, {"generated": len(raw), "duplicates": dupes, "kept": len(cats), "by_family": fams}
