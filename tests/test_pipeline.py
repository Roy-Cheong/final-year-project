import pandas as pd

from kpisampling.adapters.synthetic_3gpp import cell_key, node_of, parent_of
from kpisampling.categorise import categorise
from kpisampling.evaluate import repeated_sampling
from kpisampling.kpi import ratio, ratio_table
from kpisampling.populations import build_populations
from kpisampling.sampling import stratified_sample

DU = "SubNetwork=1,ManagedElement=gNB-1,GNBDUFunction=1,NRCellDU=2"
CU = "SubNetwork=1,ManagedElement=gNB-1,GNBCUCPFunction=1,NRCellCU=2"


def test_dn_helpers():
    assert node_of(DU) == "gNB-1"
    assert cell_key(DU) == cell_key(CU) == "gNB-1/2"
    assert parent_of(CU + ",NRCellRelation=5") == CU


def test_ratio_table_and_ratio():
    pm = pd.DataFrame({
        "cell_key": ["a", "a", "b", "b"],
        "counter": ["S", "A", "S", "A"],
        "value": [9, 10, 18, 20],
    })
    t = ratio_table(pm, "S", "A", by=["cell_key"])
    assert list(t.num) == [9, 18]
    assert ratio(t, scale=100) == 90.0


def test_categorise_and_populations():
    cells = pd.DataFrame({"cell_key": ["a", "b", "c", "d"], "technology": ["NR", "NR", "LTE", "LTE"]})
    rel = pd.DataFrame({"source_key": ["a", "a", "a", "c"]})
    cat = categorise(cells, rel)
    pops = build_populations(cat)
    assert sum(len(v) for v in pops.values()) == 4
    assert cat.set_index("cell_key").loc["a", "relations"] == "many_HO"


def test_stratified_sample_proportional():
    pops = {"x": list(range(80)), "y": list(range(100, 120))}
    s = stratified_sample(pops, 10, seed=1)
    assert len(s) == 10
    assert sum(v >= 100 for v in s) == 2


def test_repeated_sampling_full_sample_is_exact():
    units = pd.DataFrame({"num": [9, 18, 27], "den": [10, 20, 30]})
    r = repeated_sampling(units, n=3, truth=90.0, margin=1.0, repeats=5)
    assert r["mean_abs_error"] < 1e-9
    assert r["within_margin_pct"] == 100.0
