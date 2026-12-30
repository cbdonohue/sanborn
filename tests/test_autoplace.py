"""Placement without a person, on the made-up sheet of test_georef."""
import numpy as np
import pytest
from shapely.geometry import box
from test_georef import AREA, CFG, HALF, SIZE, XS, YS, start_near, truth, world

from sanborn import autoplace as P
from sanborn import georef as G

FIT = CFG | {"px_per_ft": 8.0, "scale_within": 0.04, "tie_weight": 0.3, "min_streets": 3,
             "max_rms_ft": 3, "label_ft": 30, "max_overlap": 0.15, "shift_ft": 700}


def sheet(tmp_path, m, start):
    im, osm = world(m, tmp_path)
    names = {n for n, _ in osm.streets}
    rings = [[[x - HALF - 400, y - HALF - 300], [x - HALF - 100, y - HALF - 300],
              [x - HALF - 100, y - HALF - 100], [x - HALF - 400, y - HALF - 100],
              [x - HALF - 400, y - HALF - 300]] for x in XS[1:] for y in YS[1:]]
    return osm, {"edges": P.TownEdges(im, FIT), "size": (SIZE, SIZE), "start": start(m, osm),
                 "names": names, "rings": rings,
                 "labels": [("A STREET", XS[0], 1000), ("SECOND AVENUE", 1000, YS[1])]}


def rough(m, osm):
    return G.corners_matrix(start_near(m, osm), osm)


def off(m, got):
    grid = [[x, y] for x in (0, 4000) for y in (0, 4000)]
    return np.hypot(*(G.apply(got, grid) - G.apply(m, grid)).T).max()


def test_same_street_other_spelling():
    assert P.plain("FIRST AVENUE") == P.plain("1st Avenue") != P.plain("1st Street")


def test_from_a_rough_start(tmp_path):
    m = truth()
    osm, s = sheet(tmp_path, m, rough)
    got = P.best_fit(s["edges"], osm, FIT, s["start"], s["names"], s["size"], s["labels"])
    assert got["grade"]["problems"] == [] and off(m, got["matrix"]) < 1.5


def test_a_blank_sheet_fails_and_does_not_run_away(tmp_path):
    m = truth()
    osm, s = sheet(tmp_path, m, rough)
    empty = P.TownEdges(np.full((SIZE, SIZE, 3), 240, np.uint8), FIT)
    got = P.best_fit(empty, osm, FIT, s["start"], s["names"], s["size"], [])
    assert got["grade"]["problems"] and off(s["start"], got["matrix"]) < 300


def test_a_sheet_on_top_of_a_finished_one_does_not_pass(tmp_path):
    m = truth()
    osm, s = sheet(tmp_path, m, rough)
    there = P.ground(s["rings"], m)
    wrong = [box(p.bounds[0] + 8, p.bounds[1] + 8, p.bounds[2] + 30, p.bounds[3] + 30) for p in there]
    got = P.settle({"1": s}, osm, FIT, lambda *a: None, {"35": wrong})["1"]
    assert got.get("moved") or "lies on sheet 35" in " ".join(got["grade"]["problems"])


def test_a_building_on_both_sheets_is_not_a_clash():
    a, b = [box(0, 0, 50, 50)], [box(4, 3, 54, 53)]
    assert P.overlap(a, b) == 0 and P.twins(a, b) == pytest.approx([5]) and P.drawn_twice(a, b) == [0]
    assert P.overlap(a, [box(30, 0, 130, 100)]) == pytest.approx(0.4)
