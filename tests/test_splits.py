import numpy as np
import pandas as pd
import pytest

from kpisampling.splits import Split, make_splits

# 30 days of 15-minute periods starting on Sunday 1 March 2026 (made-up times only)
TIMES = pd.date_range("2026-03-01", periods=30 * 96, freq="15min")


def test_every_split_is_disjoint_and_non_empty():
    splits = make_splits(TIMES, n_random=5)
    assert len(splits) == 14 + 5
    for s in splits:
        assert not (s.train & s.test).any()
        assert s.train.any() and s.test.any()


def test_named_splits_pick_the_right_periods():
    s = {x.name: x for x in make_splits(TIMES, n_random=0)}
    days = TIMES.day.to_numpy()
    assert set(days[s["forward_halves"].train]) == set(range(1, 16))
    assert set(days[s["forward_halves"].test]) == set(range(16, 31))
    assert set(TIMES[s["weekday_to_weekend"].test].day_name()) == {"Saturday", "Sunday"}
    assert set(TIMES[s["night_to_day"].train].hour) == {23, 0, 1, 2, 3, 4, 5, 6}
    # alternating weeks: week 1 = days 1-7, week 3 = days 15-21
    assert set(days[s["weeks13_to_24"].train]) == set(range(1, 8)) | set(range(15, 22))


def test_random_splits_use_whole_days_and_differ():
    rs = [x for x in make_splits(TIMES, n_random=3, seed=1) if x.kind == "random"]
    days = TIMES.day.to_numpy()
    for s in rs:
        train_days = set(days[s.train])
        assert len(train_days) == 15
        assert train_days.isdisjoint(days[s.test])
    assert not np.array_equal(rs[0].train, rs[1].train)


def test_overlapping_split_is_rejected():
    m = np.array([True, True, False])
    with pytest.raises(ValueError):
        Split("bad", "forward", m, m)
