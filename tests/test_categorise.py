import pandas as pd

from kpisampling.categorise import categorise_cells, categorise_nodes

# two nodes with three cells each (made-up data)
CELLS = pd.DataFrame({
    "cell_key": ["n1/1", "n1/2", "n1/3", "n2/1", "n2/2", "n2/3"],
    "node_id": ["n1"] * 3 + ["n2"] * 3,
    "technology": ["NR"] * 3 + ["LTE"] * 3,
})
ATTRS = pd.DataFrame({
    "region": ["urban"] * 3 + ["rural"] * 3,
    "indoor_outdoor": ["indoor", "indoor", "outdoor", "outdoor", "outdoor", "indoor"],
    "overlay": ["none", "none", "none", "overlay", "none", "none"],
    "standard_mode": ["single", "single", "single", "single", "multi", "single"],
}, index=pd.Index(CELLS.cell_key, name="cell_key"))
RELS = pd.DataFrame({"source_key": ["n1/1"] * 5 + ["n1/2"] * 4 + ["n2/1"]})


def test_cell_categories():
    c = categorise_cells(CELLS, RELS, ATTRS)
    assert c.loc["n1/1", "n_relations"] == 5 and c.loc["n2/3", "n_relations"] == 0
    assert c.loc["n1/1", "handover"] == "many" and c.loc["n2/2", "handover"] == "few"
    assert c.loc["n2/1", "region"] == "rural"
    assert {"technology", "region", "indoor_outdoor", "overlay", "standard_mode", "handover"} <= set(c.columns)


def test_cells_without_attributes_or_relations():
    c = categorise_cells(CELLS)
    assert (c.n_relations == 0).all()
    assert "region" not in c


def test_node_rules():
    n = categorise_nodes(categorise_cells(CELLS, RELS, ATTRS))
    assert n.loc["n1", "indoor_outdoor"] == "indoor"      # 2 of 3 cells indoor
    assert n.loc["n2", "indoor_outdoor"] == "outdoor"     # 1 of 3
    assert n.loc["n2", "overlay"] == "overlay"            # any cell
    assert n.loc["n2", "standard_mode"] == "multi"        # any cell
    assert n.loc["n1", "standard_mode"] == "single"
    assert n.loc["n1", "n_relations"] == 9 and n.loc["n1", "handover"] == "many"
    assert (n.cells_per_node == "3").all()
    assert n.loc["n1", "technology"] == "NR"
