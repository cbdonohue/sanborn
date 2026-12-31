"""The rules that stand in for a person."""
from pathlib import Path

import pytest
import yaml

from sanborn import numbers as N

INDEX = N.Index(yaml.safe_load(Path("config/street_index.yaml").read_text()))


def building(i=1, x=0, **values):
    p = {"id": f"s-{i:04d}", "sheet": "s.tif", "bbox_px": [x, 0, x + 100, 100], "material": "frame",
         "material_confidence": 1, "material_model": "c", "read_model": "m", "read_error": None}
    for k, v in ({"use": "dwelling", "stories": 2.0, "name": None, "address": "615"} | values).items():
        p |= {k: v} if k.endswith("_confidence") else {k: v, k + "_confidence": None if v is None else 0.9}
    p |= {k: v for k, v in values.items() if k.endswith("_confidence")}
    ring = [[x, 0], [x + 100, 0], [x + 100, 100], [x, 100], [x, 0]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}, "properties": p}


@pytest.mark.parametrize("looks,value,settled", [
    ([("615", .9)], "615", True), ([("675", .9), ("615", .8)], None, False),
    ([("675", .9), ("615", .8), ("615", .7)], "615", True),
    ([("675", .9), ("615", .8), ("613", .7)], None, True),
    ([(None, None), (None, None)], None, True), ([(None, None), ("615", .9)], "615", False),
    ([(None, None), ("615", .9), (None, None)], "615", True),
    ([("615", .9), (None, None), (None, None)], None, True),
    ([(None, None), ("615", .9), ("615", .9)], "615", True),
    ([("202; 204", .9), ("204, 202", .9)], "202; 204", True), ([("7", .9), ("7 1/2", .9)], None, False)])
def test_two_readings_have_to_agree(looks, value, settled):
    v, _, done = N.decide("address", looks)
    assert (v, done) == (value, settled)


def test_text_and_stories_compare_by_meaning():
    assert N.decide("use", [("Store; dwelling.", .5), ("dwelling; store", .6)])[0]
    assert N.decide("stories", [(2, .5), (2.0, .9)])[:2] == (2, .9)
    assert N.decide("stories", [(2, .5), (2.5, .9)])[0] is None


def test_made_up_numbers_become_lots():
    for sheet, number, lot in ((52, "106", True), (55, "12", True), (55, "1013", False),
                               (37, "615", False), (49, "8", True)):
        p = building(address=number)["properties"]
        N.split_lots(p, sheet, INDEX)
        assert (p["lot"] == number, p["address"] is None) == (lot, lot)


def test_a_changed_lot_reading_keeps_its_history():
    p = building(address="12")["properties"]
    N.split_lots(p, 55, INDEX)
    N.add_look(p, "address", "17", .9)
    N.split_lots(p, 55, INDEX)
    assert p["lot"] is None and N.unsettled(p) == ["address"]
    N.add_look(p, "address", "17", .9)
    N.split_lots(p, 55, INDEX)
    assert p["lot"] == "17" and p["address"] is None and len(p["looks"]["address"]) == 3


def test_index_ranges():
    assert INDEX.streets(37, 612) and not INDEX.streets(37, 675 + 300)
    assert INDEX.streets(38, 801) == ["Bergh", "Grand", "Heck"][:1] + ["Heck"]   # Grand shows its even side


def test_who_gets_another_look():
    fs = [building(1, 0, address="613"), building(2, 120, address="675"), building(3, 240, address="617"),
          building(4, 360, address=None), building(5, 480, address=None, use="stable"),
          building(6, 600, address="619", stories=None), building(7, 720, address="621", use_confidence=.5)]
    number, rest = N.second_looks(fs, 37, INDEX)
    assert number == {"s-0002", "s-0004"} and rest == {"s-0006", "s-0007"}
    why = N.to_check(fs, 37, INDEX)
    assert "s-0001" not in why and "s-0005" not in why
    assert why["s-0004"] == ["A house or shop with no number"]


def test_disagreement_is_said():
    f = building(address="615")
    for v in ("675", "613"):
        N.add_look(f["properties"], "address", v, .9)
    assert "615, 675, 613" in " ".join(N.to_check([f], 37, INDEX)["s-0001"])


def test_a_number_out_of_order_gets_another_look():
    fs = [building(i, 120 * i, address=a) for i, a in enumerate(("613", "617", "609", "607", "605"))]
    assert "stands between 613 and 609" in " ".join(N.misfits(fs, 37, INDEX)["s-0001"])
    fs[1]["properties"]["address"] = "611"
    assert N.misfits(fs, 37, INDEX) == {}


def test_a_neighbors_number_found_late_is_flagged():
    fs = [building(1, 0, address=None), building(2, 120, address="615")]
    for _ in range(2):
        N.add_look(fs[0]["properties"], "address", "615", .9)
    assert "neighbor has the same" in N.to_check(fs, 37, INDEX)["s-0001"][0]


def test_a_number_that_later_looks_changed_is_flagged():
    for first, later, flagged in (("302; 304", "304", True),
                                  ("705 1/2", "105 1/2", True), ("202; 204", "204, 202", False)):
        f = building(address=first)
        for _ in range(2):
            N.add_look(f["properties"], "address", later, .9)
        got = " ".join(N.to_check([f], 37, INDEX).get("s-0001", []))
        assert ("first read as " + first.replace("; ", " and ") in got) is flagged


def test_later_looks_that_only_add_a_number_do_not_change_it():
    f = building(address="713")
    for v in ("500; 713", "713; 500"):
        N.add_look(f["properties"], "address", v, .9)
    assert f["properties"]["address"] == "713"
    assert "also saw another number" in " ".join(N.to_check([f], 37, INDEX)["s-0001"])


def test_a_number_read_once_is_kept_and_marked():
    f = building(address=None)
    for v in ("615", None):
        N.add_look(f["properties"], "address", v, .9)
    assert f["properties"]["address"] == "615"
    assert N.to_check([f], 37, INDEX)["s-0001"] == ["Number read only once"]


def test_a_lot_with_a_fraction_is_flagged():
    f = building(address="937")
    f["properties"].update(address=None, lot="62 1/2")
    assert "read short" in " ".join(N.to_check([f], 37, INDEX)["s-0001"])
