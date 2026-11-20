"""Evaluator: compares sample-based KPIs with full-network KPIs.

Measures, over many repeated samples:
    - within margin: share of samples within the stated margin of the true value
    - error: mean and max absolute difference from the full-network value
    - data used: share of units processed
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def repeated_sampling(
    units: pd.DataFrame,
    n: int,
    truth: float,
    margin: float,
    repeats: int = 200,
    scale: float = 100.0,
    seed: int = 42,
) -> dict:
    """Draw `repeats` random samples of n units and compare their ratio KPI with the truth.

    units: one row per sampling unit with columns num, den
    margin: allowed error in KPI units (e.g. percentage points)
    """
    rng = np.random.default_rng(seed)
    num = units.num.to_numpy(dtype=float)
    den = units.den.to_numpy(dtype=float)
    estimates = np.empty(repeats)
    for i in range(repeats):
        idx = rng.choice(len(units), size=n, replace=False)
        estimates[i] = scale * num[idx].sum() / den[idx].sum()
    err = np.abs(estimates - truth)
    return {
        "units": len(units),
        "n": n,
        "data_used_pct": 100 * n / len(units),
        "truth": truth,
        "mean_estimate": float(estimates.mean()),
        "mean_abs_error": float(err.mean()),
        "max_abs_error": float(err.max()),
        "within_margin_pct": float(100 * (err <= margin).mean()),
    }
