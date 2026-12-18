"""KPI engine. KPI definitions come from config/kpis.yaml (the KPI registry)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml


def load_registry(path: str | Path = "config/kpis.yaml") -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["kpis"]


def ratio_table(pm: pd.DataFrame, numerator: str, denominator: str, by: list[str]) -> pd.DataFrame:
    """Sum numerator and denominator counters per unit (e.g. per cell, or per cell and ROP)."""
    sub = pm[pm.counter.isin([numerator, denominator])]
    t = sub.pivot_table(index=by, columns="counter", values="value", aggfunc="sum", fill_value=0)
    t = t.rename(columns={numerator: "num", denominator: "den"})
    for col in ("num", "den"):
        if col not in t.columns:
            t[col] = 0
    return t[["num", "den"]].reset_index()


def ratio(table: pd.DataFrame, scale: float = 1.0) -> float:
    """Network-level ratio KPI: sum(num) / sum(den)."""
    den = table.den.sum()
    return scale * table.num.sum() / den if den else float("nan")


def ratio_kpi(pm: pd.DataFrame, numerator: str, denominator: str, scale: float = 1.0) -> float:
    """Network-level ratio KPI straight from PM rows."""
    num = pm.loc[pm.counter == numerator, "value"].sum()
    den = pm.loc[pm.counter == denominator, "value"].sum()
    return scale * num / den if den else float("nan")
