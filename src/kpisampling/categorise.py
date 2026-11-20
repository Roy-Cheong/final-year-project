"""Categoriser: assigns each cell to categories from CM data.

Current rules:
    - technology (LTE / NR), from the cell's CM class
    - handover relations (many / few), split at the median count

Note: indoor/outdoor, overlay, standard mode and region in entity_labels.json
are generator labels, not CM attributes. They are used to check the
categorisation, not as its input.
"""

from __future__ import annotations

import pandas as pd


def categorise(cells: pd.DataFrame, relations: pd.DataFrame | None = None) -> pd.DataFrame:
    out = cells.copy()
    out["category"] = out.technology
    if relations is not None and not relations.empty:
        counts = relations.groupby("source_key").size()
        out["n_relations"] = out.cell_key.map(counts).fillna(0).astype(int)
        cut = out.n_relations.median()
        out["relations"] = (out.n_relations > cut).map({True: "many_HO", False: "few_HO"})
        out["category"] = out.technology + "_" + out.relations
    return out
