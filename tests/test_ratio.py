"""Tests for the ratio-estimator sample size and confidence interval (made-up data only)."""

import math

import numpy as np
import pandas as pd
import pytest

from kpisampling.evaluate import repeated_sampling
from kpisampling.sampling import ratio_estimate, ratio_sample_size


def make_population(N=20_000, seed=0):
    """Cell-periods with varying traffic and success rates around 98%."""
    rng = np.random.default_rng(seed)
    den = rng.poisson(rng.gamma(2.0, 50.0, N)) + 1          # attempts per unit
    p = np.clip(rng.normal(0.98, 0.03, N), 0, 1)            # unit success rate
    num = rng.binomial(den, p)
    return pd.DataFrame({"num": num, "den": den})


def test_formula_by_hand():
    num = [9, 18, 30]
    den = [10, 20, 30]
    # R = 57/60 = 0.95; residuals = num - 0.95*den = [-0.5, -1.0, 1.5]
    s2 = np.var([-0.5, -1.0, 1.5], ddof=1)                  # 1.75
    n0 = 1.96**2 * s2 / (0.05**2 * 20**2)
    expected = math.ceil(n0 / (1 + n0 / 1000))
    assert ratio_sample_size(num, den, 1000, 95, 0.05, min_n=2) == max(2, expected)


def test_identical_ratios_need_minimum_sample():
    # every unit has the same success rate -> no spread -> n falls to the floor
    assert ratio_sample_size([9, 18, 27], [10, 20, 30], 1000, 95, 0.01) == 30
    assert ratio_sample_size([9, 18, 27], [10, 20, 30], 1000, 95, 0.01, min_n=2) == 2
    assert ratio_sample_size([9, 18, 27], [10, 20, 30], 20, 95, 0.01) == 20  # never above N


def test_tighter_margin_needs_more_units():
    pop = make_population()
    loose = ratio_sample_size(pop.num, pop.den, len(pop), 95, 0.01)
    tight = ratio_sample_size(pop.num, pop.den, len(pop), 95, 0.002)
    assert tight > loose
    assert tight <= len(pop)


def test_needs_fewer_units_than_cochran_for_stable_kpi():
    from kpisampling.sampling import sample_size
    pop = make_population()
    assert ratio_sample_size(pop.num, pop.den, len(pop), 95, 0.03) < sample_size(len(pop), 95, 0.03)


def test_census_has_zero_standard_error():
    pop = make_population(N=50)
    est = ratio_estimate(pop.num, pop.den, population=50)
    assert est["se"] == 0
    assert est["estimate"] == pytest.approx(pop.num.sum() / pop.den.sum())


def test_confidence_interval_covers_truth_about_95_percent():
    pop = make_population()
    truth = 100 * pop.num.sum() / pop.den.sum()
    n = ratio_sample_size(pop.num, pop.den, len(pop), 95, 0.002)
    r = repeated_sampling(pop, n, truth, margin=0.2, repeats=1000, seed=1)
    assert 92 <= r["ci_coverage_pct"] <= 98
    assert r["within_margin_pct"] >= 92


def test_bad_inputs():
    with pytest.raises(ValueError):
        ratio_sample_size([1], [1], 10, 95, 0.01)
    with pytest.raises(ValueError):
        ratio_sample_size([1, 2], [0, 0], 10, 95, 0.01)
    with pytest.raises(ValueError):
        ratio_sample_size([1, 2], [2, 3], 10, 95, 0)
