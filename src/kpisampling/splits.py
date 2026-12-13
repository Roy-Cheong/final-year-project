"""Train/test splits over time.

A split divides the measurement periods (ROPs) into a train set, which
designs and categorisations may use, and a test set, whose full-network
KPI is the value to estimate. The split does not have to be "past then
future": interleaved and condition-based splits test whether a
categorisation holds up under different conditions.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DAY_HOURS = range(7, 23)  # 07:00-22:59 counts as "day", the rest as "night"


@dataclass(frozen=True)
class Split:
    name: str
    kind: str  # forward / reverse / interleaved / condition / random
    train: np.ndarray  # boolean mask over periods
    test: np.ndarray

    def __post_init__(self) -> None:
        if self.train.shape != self.test.shape:
            raise ValueError("train and test masks must have the same shape")
        if (self.train & self.test).any():
            raise ValueError(f"split {self.name}: train and test overlap")
        if not self.train.any() or not self.test.any():
            raise ValueError(f"split {self.name}: train or test is empty")


def make_splits(times, n_random: int = 20, seed: int = 0) -> list[Split]:
    """All standard splits for the given period start times."""
    t = pd.to_datetime(pd.Series(times)).reset_index(drop=True)
    day = t.dt.day.to_numpy()
    week = (day - 1) // 7 + 1          # days 1-7 -> week 1, ..., days 29-31 -> week 5
    weekend = t.dt.day_of_week.to_numpy() >= 5
    daytime = np.isin(t.dt.hour.to_numpy(), DAY_HOURS)
    last = day.max()
    mid = last // 2

    def days(a, b):
        return (day >= a) & (day <= b)

    def weeks(*ws):
        return np.isin(week, ws)

    s = [
        Split("forward_halves", "forward", days(1, mid), days(mid + 1, last)),
        Split("selection_w1_to_w2", "forward", days(1, 7), days(8, mid)),
        Split("rolling_w1_to_w2", "forward", weeks(1), weeks(2)),
        Split("rolling_w2_to_w3", "forward", weeks(2), weeks(3)),
        Split("rolling_w3_to_w4", "forward", weeks(3), weeks(4)),
        Split("reverse_halves", "reverse", days(mid + 1, last), days(1, mid)),
        Split("weeks13_to_24", "interleaved", weeks(1, 3), weeks(2, 4)),
        Split("weeks24_to_13", "interleaved", weeks(2, 4), weeks(1, 3)),
        Split("odd_to_even_days", "interleaved", day % 2 == 1, day % 2 == 0),
        Split("even_to_odd_days", "interleaved", day % 2 == 0, day % 2 == 1),
        Split("weekday_to_weekend", "condition", ~weekend, weekend),
        Split("weekend_to_weekday", "condition", weekend, ~weekend),
        Split("day_to_night", "condition", daytime, ~daytime),
        Split("night_to_day", "condition", ~daytime, daytime),
    ]
    rng = np.random.default_rng(seed)
    all_days = np.unique(day)
    for i in range(n_random):
        train_days = rng.choice(all_days, size=len(all_days) // 2, replace=False)
        train = np.isin(day, train_days)
        s.append(Split(f"random_days_{i:02d}", "random", train, ~train))
    return s
