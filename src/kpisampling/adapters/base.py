"""The data adapter interface.

One adapter per data source. Each returns the common data model tables
defined in kpisampling.model, so the rest of the pipeline never depends on
where the data came from or what format it was in.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class DataAdapter(ABC):
    """Base class for all data sources."""

    name: str = "base"

    @abstractmethod
    def load_cm(self) -> pd.DataFrame:
        """All configuration records: mo_class, mo_instance, parameter, value."""

    @abstractmethod
    def load_cells(self) -> pd.DataFrame:
        """One row per cell: cell_id, node_id, technology."""

    @abstractmethod
    def load_relations(self) -> pd.DataFrame:
        """One row per cell relation: source_cell, target_cell."""

    @abstractmethod
    def load_pm(self, counters: list[str]) -> pd.DataFrame:
        """PM rows for the given counters: cell_id, counter, rop_start, value."""

    def load_attributes(self) -> pd.DataFrame:
        """Descriptive cell attributes an operator knows (region, indoor/outdoor, ...).

        One row per cell, indexed by cell_key, with any of the columns in
        model.ATTRIBUTES. Never health or fault labels (ADR 0005). Sources
        without such data return an empty table.
        """
        return pd.DataFrame(columns=["cell_key"]).set_index("cell_key")
