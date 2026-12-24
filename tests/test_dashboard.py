"""The status dashboard (Spec 005) quotes only numbers that build.py wrote."""

import json
import re
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"
PAGE = (DASHBOARD / "index.html").read_text(encoding="utf-8")


def load_data() -> dict:
    text = (DASHBOARD / "data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def test_every_quoted_number_exists():
    data = load_data()
    marks = re.findall(r'data-source="(.+?)" data-field="(.+?)" data-where="key=(.+?)"', PAGE)
    assert marks
    for source, field, key in marks:
        assert any(row["key"] == key and field in row for row in data[source]), (source, field, key)


def test_every_chart_has_data():
    data = load_data()
    for source in set(re.findall(r'data-source="(.+?)"', PAGE)):
        assert data[source], source


def test_only_summaries_are_published():
    # no cell or node names, and nothing the size of raw counters
    text = (DASHBOARD / "data.js").read_text(encoding="utf-8")
    assert "ManagedElement" not in text and "eNB" not in text and "gNB" not in text
    assert sum(len(rows) for rows in load_data().values()) < 200
