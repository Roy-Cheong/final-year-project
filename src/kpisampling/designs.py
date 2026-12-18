"""Sampling designs drawn many times at once, for repeated-sampling experiments.

Every design returns (idx, w): two (repeats x n) arrays holding the indices
of the sampled units and their design weights. A unit's weight is the number
of population units it stands for (N_h / n_h in a stratified design), so the
same weighted estimators work for every design.
"""

from __future__ import annotations

import numpy as np


# ---- Allocation ------------------------------------------------------------------
def allocate(sizes, target, n: int, min_per_stratum: int = 1) -> np.ndarray | None:
    """Split n between strata in proportion to target, with min <= n_h <= N_h.

    sizes:  stratum sizes N_h
    target: allocation weights, e.g. N_h (proportional) or N_h * S_h (Neyman)
    Returns None if n cannot be allocated (fewer than min_per_stratum per
    stratum, or more than the population).
    """
    sizes = np.asarray(sizes, dtype=int)
    target = np.asarray(target, dtype=float)
    floor = np.minimum(sizes, min_per_stratum)
    if n < floor.sum() or n > sizes.sum():
        return None
    target = np.where(target > 0, target, 1e-12)
    alloc = floor.copy()
    # hand out the remaining units one at a time to the stratum furthest below its share
    for _ in range(n - alloc.sum()):
        room = alloc < sizes
        share = target / target[room].sum() * n
        gap = np.where(room, share - alloc, -np.inf)
        alloc[int(np.argmax(gap))] += 1
    return alloc


def proportional(sizes, n: int) -> np.ndarray | None:
    return allocate(sizes, sizes, n)


def neyman(sizes, spreads, n: int) -> np.ndarray | None:
    """Neyman allocation: n_h proportional to N_h * S_h (S_h from past data)."""
    return allocate(sizes, np.asarray(sizes) * np.asarray(spreads), n)


# ---- Drawing ---------------------------------------------------------------------
def _choose(rng, size: int, k: int, repeats: int) -> np.ndarray:
    """repeats rows of k distinct indices out of range(size)."""
    return rng.random((repeats, size)).argsort(axis=1)[:, :k]


def srs(N: int, n: int, repeats: int, rng) -> tuple[np.ndarray, np.ndarray]:
    return _choose(rng, N, n, repeats), np.full((repeats, n), N / n)


def stratified(groups: list[np.ndarray], alloc, repeats: int, rng) -> tuple[np.ndarray, np.ndarray]:
    """groups: member indices of each stratum; alloc: units to draw from each."""
    idx, w = [], []
    for members, k in zip(groups, alloc):
        members = np.asarray(members)
        idx.append(members[_choose(rng, len(members), k, repeats)])
        w.append(np.full((repeats, k), len(members) / k))
    return np.hstack(idx), np.hstack(w)


def cluster(groups: list[np.ndarray], m: int, repeats: int, rng) -> tuple[np.ndarray, np.ndarray]:
    """Draw m whole groups (e.g. nodes). Groups must be the same size."""
    sizes = {len(g) for g in groups}
    if len(sizes) != 1:
        raise ValueError("cluster sampling here needs equal-sized groups")
    members = np.stack([np.asarray(g) for g in groups])
    pick = _choose(rng, len(groups), m, repeats)
    idx = members[pick].reshape(repeats, -1)
    return idx, np.full(idx.shape, len(groups) / m)


def pps(sizes, n: int, repeats: int, rng) -> tuple[np.ndarray, np.ndarray]:
    """Probability proportional to size, with replacement (Hansen-Hurwitz weights)."""
    p = np.asarray(sizes, dtype=float)
    p = p / p.sum()
    idx = rng.choice(len(p), size=(repeats, n), p=p)
    return idx, 1.0 / (n * p[idx])


# ---- Estimators ------------------------------------------------------------------
def weighted_ratio(num, den, idx, w) -> np.ndarray:
    """sum(w * num) / sum(w * den) for every repeat."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    return (w * num[idx]).sum(axis=1) / (w * den[idx]).sum(axis=1)


def weighted_mean(y, idx, w) -> np.ndarray:
    y = np.asarray(y, float)
    return (w * y[idx]).sum(axis=1) / w.sum(axis=1)


def history_adjusted_ratio(est, hist_est, hist_truth) -> np.ndarray:
    """Ratio estimator: scale the sample estimate by how far the same sample was off in the past."""
    return est * (hist_truth / hist_est)


def history_adjusted_mean(est, hist_est, hist_truth) -> np.ndarray:
    """Difference estimator: subtract how far the same sample was off in the past."""
    return est - hist_est + hist_truth
