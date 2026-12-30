import csv
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_checks import BY, run  # noqa: E402

FT = 1e-5


def house(n, x, **p):
    ring = [[x, 0], [x + 100, 0], [x + 100, 100], [x, 100], [x, 0]]
    i = f"asbury_1890_s99-{n:04d}"
    return {"type": "Feature", "id": i,
            "geometry": {"type": "Polygon", "coordinates": [[[a * FT, b * FT] for a, b in ring]]},
            "properties": {"id": i, "sheet": "asbury_1890_s99.tif", "px_left": x, "px_top": 0,
                           "px_right": x + 100, "px_bottom": 100, "use": "dwelling", "stories": 1.5,
                           "address": None, "to_check": "Low confidence in stories: 0.60"} | p}


def row(n, outcome, **k):
    return {"id": f"asbury_1890_s99-{n:04d}", "outcome": outcome, "set": "", "pieces": "", "open": "",
            "note": ""} | k


def test_each_outcome(tmp_path):
    d = tmp_path / "site" / "asbury_1890_s99"
    d.mkdir(parents=True)
    feats = [house(1, 0), house(2, 200), house(3, 400), house(4, 506), house(5, 700), house(6, 900),
             house(7, 1100, to_check=None)]
    (d / "buildings.json").write_text(json.dumps({"type": "FeatureCollection", "features": feats,
                                                  "about": {"px_to_lonlat": [[FT, 0, 0], [0, FT, 0]]}}))
    rows = [row(1, "confirmed"), row(2, "changed", set='{"stories": 2.0, "address": "12"}'),
            row(3, "merged", pieces="asbury_1890_s99-0004"), row(5, "deleted"),
            row(6, "open", open="yes", note="Cannot tell")]
    assert run(tmp_path / "site", tmp_path / "out", rows) == (5, 1)
    out = {f["id"][-1]: f for f in json.loads(
        (tmp_path / "out/asbury_1890_town.geojson").read_text())["features"]}
    assert set(out) == set("12367")
    p = out["2"]["properties"]
    assert (p["stories"], p["stories_machine"], p["stories_model"], p["address"]) == (2.0, 1.5, BY, "12")
    assert [out[i]["properties"]["review"] for i in "12367"] == ["checked"] * 3 + [None, None]
    assert out["6"]["properties"]["to_check"] == "Cannot tell"
    assert out["3"]["properties"]["px_right"] == 606
    assert np.isclose(max(x for x, _ in out["3"]["geometry"]["coordinates"][0]), 606 * FT)
    with pytest.raises(SystemExit):
        run(tmp_path / "site", tmp_path / "out", [row(8, "confirmed")])


def test_the_list_is_sound():
    with open(ROOT / "data/checks/marked.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert r["outcome"] in {"confirmed", "changed", "merged", "deleted", "open"}
        assert bool(r["note"]) >= (r["outcome"] in {"open", "deleted"})
        assert r["set"] or r["outcome"] != "changed"
