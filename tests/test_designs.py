import numpy as np
import pytest

from kpisampling import designs as d


@pytest.mark.parametrize("n", [4, 7, 10, 20])
def test_allocation_sums_to_n_within_bounds(n):
    sizes = np.array([10, 5, 3, 2])
    for target in (sizes, sizes * np.array([1.0, 4.0, 0.0, 9.0])):
        a = d.allocate(sizes, target, n)
        assert a.sum() == n
        assert (a >= 1).all() and (a <= sizes).all()


def test_allocation_impossible_returns_none():
    assert d.allocate([5, 5, 5], [1, 1, 1], 2) is None   # fewer than one per stratum
    assert d.allocate([5, 5], [1, 1], 11) is None         # more than the population


def test_proportional_and_neyman():
    assert list(d.proportional([80, 20], 10)) == [8, 2]
    # equal sizes, the second stratum is 4x as variable -> gets about 4x the sample
    assert list(d.neyman([50, 50], [1.0, 4.0], 10)) == [2, 8]


def test_weights_add_up_to_population():
    rng = np.random.default_rng(0)
    groups = [np.arange(0, 6), np.arange(6, 9), np.arange(9, 12)]
    idx, w = d.stratified(groups, [2, 1, 3], repeats=50, rng=rng)
    assert idx.shape == (50, 6)
    assert np.allclose(w.sum(axis=1), 12)
    i2, w2 = d.srs(12, 4, repeats=5, rng=rng)
    assert np.allclose(w2.sum(axis=1), 12)
    assert all(len(set(row)) == 4 for row in i2)


def test_census_estimates_are_exact():
    rng = np.random.default_rng(1)
    num, den = np.array([9.0, 18, 27, 5]), np.array([10.0, 20, 30, 10])
    idx, w = d.stratified([np.array([0, 1]), np.array([2, 3])], [2, 2], repeats=3, rng=rng)
    assert np.allclose(d.weighted_ratio(num, den, idx, w), num.sum() / den.sum())
    assert np.allclose(d.weighted_mean(num, idx, w), num.mean())


def test_cluster_draws_whole_groups():
    rng = np.random.default_rng(2)
    groups = [np.array([0, 1, 2]), np.array([3, 4, 5]), np.array([6, 7, 8])]
    idx, w = d.cluster(groups, 2, repeats=20, rng=rng)
    assert idx.shape == (20, 6)
    for row in idx:
        assert {tuple(sorted(row[i:i + 3])) for i in (0, 3)} <= {tuple(g) for g in groups}


def test_pps_is_unbiased_for_a_total():
    rng = np.random.default_rng(3)
    y = np.array([1.0, 5, 10, 20]); size = y + 1
    idx, w = d.pps(size, 2, repeats=40_000, rng=rng)
    assert (w * y[idx]).sum(axis=1).mean() == pytest.approx(y.sum(), rel=0.02)


def test_history_adjustment_removes_a_persistent_bias():
    # a sample that ran 2 points high in the past and runs 2 points high now is corrected
    assert d.history_adjusted_mean(np.array([52.0]), np.array([42.0]), 40.0)[0] == 50.0
    assert d.history_adjusted_ratio(np.array([0.99]), np.array([0.99]), 0.98)[0] == pytest.approx(0.98)
