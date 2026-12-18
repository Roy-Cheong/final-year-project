"""Common data model.

Every data adapter converts its source into these tables. Nothing downstream
(categoriser, sampler, KPI engine, evaluator) reads raw files, so a new
dataset of the same type only needs a new adapter.
"""

from __future__ import annotations

import pandas as pd

# Required columns per table.
CELLS = ["cell_id", "node_id", "technology"]
RELATIONS = ["source_cell", "target_cell"]
CM = ["mo_class", "mo_instance", "parameter", "value"]
PM = ["cell_id", "counter", "rop_start", "value"]

# Optional descriptive attributes per cell (ADR 0005). Outcome labels such as
# health state or fault category are deliberately not part of the model.
ATTRIBUTES = ["region", "indoor_outdoor", "overlay", "standard_mode"]


def validate(df: pd.DataFrame, required: list[str], table: str) -> pd.DataFrame:
    """Raise a clear error if a table is missing required columns."""
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{table} table is missing columns: {missing}")
    return df
