"""Population builder: turns categories into sampling populations (strata)."""

from __future__ import annotations

import pandas as pd


def build_populations(categorised: pd.DataFrame, by: str = "category", key: str = "cell_key") -> dict[str, list]:
    return {name: list(group[key]) for name, group in categorised.groupby(by)}


def population_sizes(populations: dict[str, list]) -> pd.Series:
    return pd.Series({name: len(ids) for name, ids in populations.items()}, name="size")
