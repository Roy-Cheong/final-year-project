"""Categoriser: assigns cells and nodes to categories (requirements R1, R2).

Cell-level categories come from CM (technology, handover relations) and the
descriptive attributes an operator knows (region, indoor/outdoor, overlay,
standard mode; ADR 0005). Node-level categories summarise a node's cells.
Health and fault labels are never inputs.
"""

from __future__ import annotations

import pandas as pd

CELL_CATEGORIES = ["technology", "region", "indoor_outdoor", "overlay", "standard_mode", "handover"]
NODE_CATEGORIES = ["technology", "region", "standard_mode", "indoor_outdoor", "overlay", "handover", "cells_per_node"]


def _many_few(counts: pd.Series) -> pd.Series:
    """'many' above the median count, 'few' otherwise."""
    return (counts > counts.median()).map({True: "many", False: "few"})


def categorise_cells(cells: pd.DataFrame, relations: pd.DataFrame | None = None,
                     attributes: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per cell (index cell_key) with node_id, n_relations and every available category."""
    out = cells.set_index("cell_key")[["node_id", "technology"]].copy()
    if attributes is not None and not attributes.empty:
        out = out.join(attributes, how="left")
    counts = pd.Series(0, index=out.index)
    if relations is not None and not relations.empty:
        counts = relations.groupby("source_key").size().reindex(out.index).fillna(0).astype(int)
    out["n_relations"] = counts
    out["handover"] = _many_few(counts)
    return out


def categorise_nodes(cell_cats: pd.DataFrame) -> pd.DataFrame:
    """One row per node, summarising its cells.

    multi-standard if any cell is; indoor if most cells are; overlay if any
    cell has one; handover many/few by the node's total relations.
    """
    g = cell_cats.groupby("node_id")
    out = pd.DataFrame(index=g.size().index)
    out["technology"] = g.technology.agg(lambda s: s.iloc[0] if s.nunique() == 1 else "mixed")
    out["cells_per_node"] = g.size().astype(str)
    if "region" in cell_cats:
        out["region"] = g.region.agg(lambda s: s.mode().iloc[0])
    if "standard_mode" in cell_cats:
        out["standard_mode"] = g.standard_mode.agg(lambda s: "multi" if (s == "multi").any() else "single")
    if "indoor_outdoor" in cell_cats:
        out["indoor_outdoor"] = g.indoor_outdoor.agg(lambda s: "indoor" if (s == "indoor").mean() > 0.5 else "outdoor")
    if "overlay" in cell_cats:
        out["overlay"] = g.overlay.agg(lambda s: "overlay" if (s == "overlay").any() else "none")
    out["n_relations"] = g.n_relations.sum()
    out["handover"] = _many_few(out.n_relations)
    return out[[c for c in NODE_CATEGORIES if c in out] + ["n_relations"]]


def categorise(cells: pd.DataFrame, relations: pd.DataFrame | None = None) -> pd.DataFrame:
    """Original combined category (technology, plus many/few handover relations), used by the demo."""
    out = cells.copy()
    out["category"] = out.technology
    if relations is not None and not relations.empty:
        counts = relations.groupby("source_key").size()
        out["n_relations"] = out.cell_key.map(counts).fillna(0).astype(int)
        cut = out.n_relations.median()
        out["relations"] = (out.n_relations > cut).map({True: "many_HO", False: "few_HO"})
        out["category"] = out.technology + "_" + out.relations
    return out
