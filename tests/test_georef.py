"""Placement on a made-up sheet whose true position is known."""
import json
import math

import cv2
import numpy as np
import pytest

from sanborn import georef
from sanborn.web import Refused

AREA = [-74.02, 40.20, -74.00, 40.22]
CFG = {"shrink": 4, "ink_contrast": 18, "sample_ft": 15, "half_width_ft": [12, 75], "letter_ft": 9,
       "same_width_ft": 5, "max_spread_ft": 4.5, "min_samples": 8, "point_weight": 2,
       "max_stretch": 0.05}
XS, YS, HALF, SIZE = (500, 2000, 3500), (400, 2000, 3600), 240, 4000   # street middles, px


def truth(stretch=1.0, turn=30):
    t, k = math.radians(turn), 1 / 8
    return np.array([[k * math.cos(t), k * stretch * math.sin(t), -200],
                     [k * math.sin(t), -k * stretch * math.cos(t), 150]])


def world(m, tmp_path):
    """The sheet, and OpenStreetMap data with its streets and wall-to-wall buildings."""
    im = np.full((SIZE, SIZE, 3), (255, 239, 222), np.uint8)
    ways, nodes, flat = [], [], georef.Osm("<osm/>", AREA)

    def way(px, tag, value, name=None):
        ids = []
        for lon, lat in flat.to_lonlat(georef.apply(m, px)):
            key = f"{lon:.9f},{lat:.9f}"
            if key not in nodes:
                nodes.append(key)
            ids.append(nodes.index(key))
        ways.append("<way>" + "".join(f'<nd ref="{i}"/>' for i in ids) + f'<tag k="{tag}" v="{value}"/>'
                    + (f'<tag k="name" v="{name}"/>' if name else "") + "</way>")
    edges = lambda mid: [(a + HALF, b - HALF) for a, b in zip((-900, *mid), (*mid, SIZE + 900))]
    for x0, x1 in edges(XS):
        for y0, y1 in edges(YS):
            cv2.rectangle(im, (x0, y0), (x1, y1), (40, 40, 40), 8)
            way([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], "building", "yes")
    for i, x in enumerate(XS):
        way([[x, y] for y in (0, *YS, SIZE)], "highway", "residential", f"{'ABC'[i]} Street")
        cv2.putText(im, "AVENUE", (x - 200, 1100), cv2.FONT_HERSHEY_SIMPLEX, 3, (30, 30, 30), 16)
    for i, y in enumerate(YS):
        way([[x, y] for x in (0, *XS, SIZE)], "highway", "residential", f"{i + 1} Avenue")
    xml = "<osm>" + "".join('<node id="%d" lon="%s" lat="%s"/>' % (i, *n.split(","))
                            for i, n in enumerate(nodes)) + "".join(ways) + "</osm>"
    return im, georef.Osm(xml, AREA)


def start_near(m, osm):
    """What a rough placement looks like: 1 degree, 2% and 15 ft off."""
    t = math.radians(1)
    rough = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]]) * 1.02 @ m
    rough[:, 2] = m[:, 2] + [15, -10]
    c = [[0, 0], [SIZE, 0], [SIZE, SIZE], [0, SIZE]]
    return {"corners_px": c, "corners_lonlat": osm.to_lonlat(georef.apply(rough, c)).tolist(),
            "streets": sorted({n for n, _ in osm.streets})}


def error(g, m):
    grid = [[x, y] for x in (0, 2000, 4000) for y in (0, 2000, 4000)]
    return np.hypot(*(georef.apply(g.now["matrix"], grid) - georef.apply(m, grid)).T).max()


@pytest.mark.parametrize("stretch", [1.0, 1.03])
def test_finds_the_true_place_from_a_rough_start(tmp_path, stretch):
    m = truth(stretch)
    im, osm = world(m, tmp_path)
    g = georef.Georef("s.tif", im, osm, CFG, start_near(m, osm), tmp_path / "p.json",
                      tmp_path / "o.json")
    assert error(g, m) < 1.0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["model"] == "affine" and r["check_against_todays_buildings"]["median_ft"] < 1.5
    lonlat = np.array(r["px_to_lonlat"]) @ [2000, 2000, 1]
    assert np.abs(osm.to_ft(lonlat) - georef.apply(m, [2000, 2000])).max() < 1
    assert len(r["control_points"]) == 9


def test_hand_points_alone_and_saved(tmp_path):
    m = truth()
    im, osm = world(m, tmp_path)
    make = lambda: georef.Georef("s.tif", im, osm, CFG, None, tmp_path / "p.json", tmp_path / "o.json")
    g = make()
    assert g.now is None and "two or more points" in g.problem and not g.out.exists()
    for x, y, s in ((XS[0], YS[0], ["1 Avenue", "A Street"]), (XS[2], YS[2], ["3 Avenue", "C Street"]),
                    (XS[1], YS[0], ["1 Avenue", "B Street"])):
        c = next(c for c in osm.crossings if c["streets"] == s)
        g.do("add", {"px": [x + 40, y - 30], "lonlat": c["lonlat"], "streets": s})   # a sloppy click
    assert error(make(), m) < 2.5                       # the street edges make up for the clicks
    g.do("edges", {"on": False})
    assert g.now["model"] == "points only" and 3 < error(g, m) < 8
    g.do("remove", {"n": 0})
    g.do("remove", {"n": 0})
    assert g.now is None and not g.out.exists() and len(make().points) == 1
    with pytest.raises(Refused):
        g.do("add", {"px": [5, 5], "lonlat": [40.2, -74.0]})
    assert len(make().points) == 1
