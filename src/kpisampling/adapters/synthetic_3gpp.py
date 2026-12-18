"""Adapter for the synthetic 4G + 5G dataset (3GPP Release 19 names).

Expected files (see data/README.md):
    cm.json             configuration snapshot
    PM as Parquet       from scripts/extract_counters.py (a file) or
                        scripts/convert_pm_to_parquet.py (a folder)
    entity_labels.json  ground truth (validation only, never an input
                        to categorisation)

Cells are matched across CM and PM by a cell key, "<node>/<local id>",
so an NR cell is the same cell whether a record names its NRCellDU or
its NRCellCU.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from kpisampling import model
from kpisampling.adapters.base import DataAdapter

_NODE_RE = re.compile(r"ManagedElement=([^,]+)")
_CELL_CLASS_RE = re.compile(r"(NRCell(DU|CU)|EUtranCell(FDD|TDD)?)$")


# ---- DN helpers ---------------------------------------------------------------
def _rdns(dn: str) -> list[tuple[str, str]]:
    return [tuple(part.split("=", 1)) for part in str(dn).split(",") if "=" in part]


def node_of(dn: str) -> str:
    m = _NODE_RE.search(str(dn))
    if m:
        return m.group(1)
    rdns = _rdns(dn)
    keep = rdns[:-2] if len(rdns) > 2 else rdns[:-1]
    return ",".join(f"{k}={v}" for k, v in keep)


def local_id(dn: str) -> str:
    rdns = _rdns(dn)
    return rdns[-1][1] if rdns else str(dn)


def parent_of(dn: str) -> str:
    return ",".join(str(dn).split(",")[:-1])


def cell_key(dn: str) -> str:
    return f"{node_of(dn)}/{local_id(dn)}"


def is_cell_dn(value) -> bool:
    """True if value is a DN whose last element is a cell (e.g. ...,EUtranCellFDD=3)."""
    rdns = _rdns(value) if isinstance(value, str) else []
    return bool(rdns) and bool(_CELL_CLASS_RE.search(rdns[-1][0]))


def technology_of(text: str) -> str:
    return "NR" if "NRCell" in str(text) or str(text).startswith("NR") else "LTE"


class Synthetic3gppAdapter(DataAdapter):
    name = "synthetic_3gpp"

    def __init__(
        self,
        path: str | Path,
        pm_path: str | Path,
        cell_classes: list[str] | None = None,
        relation_classes: list[str] | None = None,
    ) -> None:
        self.path = Path(path)
        self.pm_path = Path(pm_path)
        self.cell_classes = cell_classes or ["NRCellDU", "EUtranCellFDD"]
        self.relation_classes = relation_classes or ["NRCellRelation", "EUtranRelation"]
        self._cm: pd.DataFrame | None = None

    # ---- CM -----------------------------------------------------------------
    def load_cm(self) -> pd.DataFrame:
        if self._cm is None:
            cm = pd.read_json(self.path / "cm.json", dtype=False)
            self._cm = model.validate(cm, model.CM, "CM")
        return self._cm

    def _cell_classes_present(self) -> list[str]:
        classes = set(self.load_cm().mo_class.unique())
        wanted = [c for c in self.cell_classes if c in classes]
        if wanted:
            return wanted
        # fallback: anything that looks like a cell class
        return sorted(c for c in classes if _CELL_CLASS_RE.search(c))

    def load_cells(self) -> pd.DataFrame:
        cm = self.load_cm()
        classes = self._cell_classes_present()
        cells = cm.loc[cm.mo_class.isin(classes), ["mo_class", "mo_instance"]]
        cells = cells.drop_duplicates("mo_instance").rename(columns={"mo_instance": "cell_id"})
        cells["node_id"] = cells.cell_id.map(node_of)
        cells["technology"] = cells.mo_class.map(technology_of)
        cells["cell_key"] = cells.cell_id.map(cell_key)
        cells = cells.drop_duplicates("cell_key").reset_index(drop=True)
        return model.validate(cells[model.CELLS + ["cell_key"]], model.CELLS, "cells")

    def load_relations(self) -> pd.DataFrame:
        cm = self.load_cm()
        rel = cm[cm.mo_class.isin(self.relation_classes)]
        if rel.empty:
            raise ValueError(f"No relation records for classes {self.relation_classes}")
        out = rel[["mo_instance"]].drop_duplicates().copy()
        out["source_cell"] = out.mo_instance.map(parent_of)
        out["source_key"] = out.source_cell.map(cell_key)
        # The target is whichever value is a cell DN. The parameter name differs
        # by technology (adjacentCell for LTE, adjacentNRCellRef for NR), and other
        # references such as nRFreqRelationRef point at objects that are not cells.
        refs = rel[rel.value.map(is_cell_dn)]
        target = refs.groupby("mo_instance").value.first()
        out["target_cell"] = out.mo_instance.map(target)
        out["target_key"] = out.target_cell.map(lambda dn: cell_key(dn) if isinstance(dn, str) else None)
        return out.drop(columns="mo_instance").reset_index(drop=True)

    # ---- PM -----------------------------------------------------------------
    def load_pm(self, counters: list[str]) -> pd.DataFrame:
        pm = pd.read_parquet(
            self.pm_path,
            columns=["counter", "mo_instance", "rop_start", "value"],
            filters=[("counter", "in", counters)],
        )
        pm = pm.rename(columns={"mo_instance": "cell_id"})
        pm["value"] = pd.to_numeric(pm["value"], errors="coerce").fillna(0)
        pm["cell_key"] = pm.cell_id.map(cell_key)
        return model.validate(pm[model.PM + ["cell_key"]], model.PM, "PM")

    # ---- Descriptive attributes (allowed as categories, ADR 0005) ------------
    _ATTRIBUTE_SOURCE = {
        "region": "region",
        "indoor_outdoor": "synthetic_cellType",
        "overlay": "synthetic_overlay",
        "standard_mode": "synthetic_standardMode",
    }

    def load_attributes(self) -> pd.DataFrame:
        """Descriptive attributes from entity_labels.json, standing in for CM or site data."""
        lab = self.load_labels()
        dn = lab.cell_dn.where(~((lab.technology == "NR") & lab.cu_cell_dn.notna()), lab.cu_cell_dn)
        out = pd.DataFrame({name: lab[src].astype(str).values for name, src in self._ATTRIBUTE_SOURCE.items()
                            if src in lab}, index=pd.Index(dn.map(cell_key), name="cell_key"))
        return out[[c for c in model.ATTRIBUTES if c in out]]

    # ---- Ground truth (validation only) -------------------------------------
    def load_labels(self) -> pd.DataFrame:
        return pd.read_json(self.path / "entity_labels.json", dtype=False)
