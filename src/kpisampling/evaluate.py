"""Evaluator: compares sample-based KPIs with full-network KPIs.

Measures, over many repeated samples:
    - within margin: share of samples within the stated margin of the true value
    - coverage: share of samples whose confidence interval contains the true value
      (should be close to the confidence level, e.g. 95%, if the method is right)
    - error: mean and max absolute difference from the full-network value
    - data used: share of units processed
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from kpisampling.sampling import ratio_estimate


def repeated_sampling(
    units: pd.DataFrame,
    n: int,
    truth: float,
    margin: float,
    repeats: int = 200,
    scale: float = 100.0,
    seed: int = 42,
    confidence: float = 95,
) -> dict:
    """Draw `repeats` random samples of n units and compare their ratio KPI with the truth.

    units:  one row per sampling unit with columns num, den
    truth:  full-network KPI, already multiplied by scale
    margin: allowed error in the same units as truth (e.g. percentage points)
    """
    rng = np.random.default_rng(seed)
    num = units.num.to_numpy(dtype=float)
    den = units.den.to_numpy(dtype=float)
    N = len(units)
    estimates = np.empty(repeats)
    covered = np.zeros(repeats, dtype=bool)
    half_widths = np.empty(repeats)
    for i in range(repeats):
        idx = rng.choice(N, size=n, replace=False)
        if n >= 2:
            est = ratio_estimate(num[idx], den[idx], N, confidence)
            estimates[i] = scale * est["estimate"]
            lo, hi = scale * est["ci_low"], scale * est["ci_high"]
            # a census (n == N) has no sampling error
            covered[i] = lo - 1e-9 <= truth <= hi + 1e-9
            half_widths[i] = (hi - lo) / 2
        else:
            estimates[i] = scale * num[idx].sum() / den[idx].sum()
            half_widths[i] = np.nan
    err = np.abs(estimates - truth)
    return {
        "units": N,
        "n": n,
        "data_used_pct": 100 * n / N,
        "truth": truth,
        "mean_estimate": float(estimates.mean()),
        "mean_abs_error": float(err.mean()),
        "max_abs_error": float(err.max()),
        "within_margin_pct": float(100 * (err <= margin).mean()),
        "ci_coverage_pct": float(100 * covered.mean()) if n >= 2 else float("nan"),
        "mean_ci_half_width": float(np.nanmean(half_widths)) if n >= 2 else float("nan"),
    }


def wilson_interval(successes: int, trials: int, confidence: float = 95) -> tuple[float, float]:
    """Wilson score interval for a proportion, in percent.

    Used to judge a within-margin rate from repeated sampling: e.g. 1,960 of
    2,000 samples within margin is 98.0%, with an interval of about 97.3-98.5%.
    """
    from statistics import NormalDist

    if trials <= 0:
        raise ValueError("trials must be positive")
    z = NormalDist().inv_cdf(1 - (1 - confidence / 100) / 2)
    p = successes / trials
    centre = (p + z * z / (2 * trials)) / (1 + z * z / trials)
    half = z * np.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / (1 + z * z / trials)
    return 100 * max(0.0, centre - half), 100 * min(1.0, centre + half)
