"""Data for Experiment 002: per cell x 15-minute KPI components and per-cell CM features.

Needs data/pm_kpis.parquet, created with:
    python scripts/extract_counters.py --out data/pm_kpis.parquet --counters <see COUNTERS>
"""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from kpisampling.adapters.synthetic_3gpp import Synthetic3gppAdapter, cell_key

RATIO = ["rrc", "bearer", "ho"]      # sum(num) / sum(den) over cells
MEAN = ["avail", "prb", "thp"]       # average of per-cell values
KPIS = RATIO + MEAN
BAD_IS_HIGH = {"prb"}                # for every other KPI, a low value is the bad one

COUNTERS = [
    "RRC.ConnEstabAtt", "RRC.ConnEstabSucc",
    "ERAB.EstabInitAttNbr", "ERAB.EstabInitSuccNbr", "QF.EstabAttNbr", "QF.EstabSuccNbr",
    "HO.IntraEnbOutAtt", "HO.IntraEnbOutSucc", "HO.InterEnbOutAtt", "HO.InterEnbOutSucc",
    "MM.HoExeIntraReq", "MM.HoExeIntraSucc", "MM.HoExeInterReq", "MM.HoExeInterSucc",
    "RRU.CellUnavailableTime", "OEU.CellUnavailableTime",
    "RRU.PrbTotDl", "RRU.PrbUsedDl", "RRU.PrbAvailDl", "DRB.IPThpDl", "DRB.UEThpDl",
]


def load_periods(root: Path) -> pd.DataFrame:
    """One row per cell and ROP, with the components of every KPI."""
    p = pd.read_parquet(root / "data/pm_kpis.parquet")
    p["cell"] = p.mo_instance.map(cell_key)
    w = p.pivot_table(index=["cell", "rop_start"], columns="counter", values="value", aggfunc="sum").reset_index()

    def add(*cols):
        return sum(w[c].fillna(0) for c in cols if c in w)

    out = pd.DataFrame({"cell": w.cell, "time": pd.to_datetime(w.rop_start)})
    out["rrc_n"], out["rrc_d"] = add("RRC.ConnEstabSucc"), add("RRC.ConnEstabAtt")
    out["bearer_n"] = add("ERAB.EstabInitSuccNbr", "QF.EstabSuccNbr")
    out["bearer_d"] = add("ERAB.EstabInitAttNbr", "QF.EstabAttNbr")
    out["ho_n"] = add("HO.IntraEnbOutSucc", "HO.InterEnbOutSucc", "MM.HoExeIntraSucc", "MM.HoExeInterSucc")
    out["ho_d"] = add("HO.IntraEnbOutAtt", "HO.InterEnbOutAtt", "MM.HoExeIntraReq", "MM.HoExeInterReq")
    out["avail"] = 100 * (1 - add("RRU.CellUnavailableTime", "OEU.CellUnavailableTime") / 900)
    lte_prb = w["RRU.PrbTotDl"]
    out["prb"] = np.where(lte_prb.notna(), lte_prb, 100 * w["RRU.PrbUsedDl"] / w["RRU.PrbAvailDl"])
    out["thp"] = add("DRB.IPThpDl", "DRB.UEThpDl") / 1000   # Mbit/s
    return out.sort_values(["cell", "time"]).reset_index(drop=True)


def cell_values(periods: pd.DataFrame, cells) -> pd.DataFrame:
    """Per-cell sums of ratio components and means of mean KPIs over the given periods."""
    agg = {f"{k}_{s}": "sum" for k in RATIO for s in "nd"} | {k: "mean" for k in MEAN}
    out = periods.groupby("cell").agg(agg)
    return out if cells is None else out.reindex(cells)


def kpi_per_cell(values: pd.DataFrame, kpi: str) -> np.ndarray:
    if kpi in RATIO:
        return (100 * values[f"{kpi}_n"] / values[f"{kpi}_d"]).to_numpy()
    return values[kpi].to_numpy()


def network_kpi(values: pd.DataFrame, kpi: str) -> float:
    if kpi in RATIO:
        return 100 * values[f"{kpi}_n"].sum() / values[f"{kpi}_d"].sum()
    return float(values[kpi].mean())


# ---- CM features -------------------------------------------------------------------
def _param(cm, cls, param, numeric=True) -> pd.Series:
    d = cm[(cm.mo_class == cls) & (cm.parameter == param)]
    v = d.value.astype(str).str.strip("[]")
    v = pd.to_numeric(v, errors="coerce") if numeric else v
    return pd.Series(v.values, index=d.mo_instance.map(cell_key)).groupby(level=0).first()


def cm_features(root: Path, cells) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(categorical CM factors, numeric CM parameters) per cell."""
    ad = Synthetic3gppAdapter(root / "data/baseline", root / "data/pm_kpis.parquet")
    cm = ad.load_cm()
    cells = list(cells)
    cat = pd.DataFrame(index=cells)
    cat["technology"] = ["NR" if "gNB" in c else "LTE" for c in cells]
    cat["node"] = [c.split("/")[0] for c in cells]
    cat["sector"] = [c.split("/")[1] for c in cells]
    power = pd.concat([_param(cm, "EUtranCellFDD", "maximumTransmissionPower"),
                       _param(cm, "NRSectorCarrier", "configuredMaxTxPower")]).reindex(cells)
    cat["power_tier"] = power.groupby(cat.technology).rank(method="dense").map({1: "low", 2: "mid", 3: "high"})
    ssb = _param(cm, "NRCellDU", "ssbFrequency").reindex(cells)
    cat["band"] = np.select([ssb < 600000, ssb < 2016667, ssb >= 2016667], ["NR_low", "NR_mid", "NR_mmW"], "LTE")
    cat["cell_size"] = _param(cm, "EUtranCellFDD", "cellSize", numeric=False).reindex(cells).fillna("NR")
    rel = ad.load_relations()
    cat["degree"] = rel.groupby("source_key").size().reindex(cells).fillna(0).astype(int).astype(str)

    noise = pd.DataFrame(index=cells)
    for cls, params in {
        "EUtranCellFDD": ["partOfSectorPower", "referenceSignalPower", "pb"],
        "NRCellDU": ["arfcnSUL", "bSChannelBwSUL", "rimRSMonitoringOccasionInterval", "ssbOffset"],
        "AntennaFunction": ["horizBeamwidth", "vertBeamwidth", "maxAzimuthValue"],
        "SectorEquipmentFunction": ["confOutputPower"],
    }.items():
        for prm in params:
            noise[f"{cls}.{prm}"] = _param(cm, cls, prm).reindex(cells)
    return cat.astype(str), noise


def labels(root: Path, cells) -> pd.DataFrame:
    """Generator ground truth, for the oracle family only (never a real input, ADR 0003)."""
    lab = pd.read_json(root / "data/baseline/entity_labels.json", dtype=False)
    dn = np.where((lab.technology == "NR") & lab.cu_cell_dn.notna(), lab.cu_cell_dn, lab.cell_dn)
    lab.index = [cell_key(x) for x in dn]
    cols = ["health_state", "fault_category", "region", "cluster", "synthetic_cellType", "synthetic_overlay"]
    return lab.reindex(list(cells))[cols].astype(str)


def cm_combinations(cat: pd.DataFrame, max_factors: int = 4) -> dict[str, np.ndarray]:
    factors = [c for c in cat.columns if c != "node"]
    out = {"node": cat.node.to_numpy()}
    for r in range(1, max_factors + 1):
        for combo in itertools.combinations(factors, r):
            out["+".join(combo)] = cat[list(combo)].agg("|".join, axis=1).to_numpy()
    return out
