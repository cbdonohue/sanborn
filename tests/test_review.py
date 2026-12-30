"""Corrections: every action, and that a rerun of the earlier stages keeps them."""
import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest

from sanborn.review import Refused, Review, apply, flags, serve


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def machine(*rings, start=1, **values):
    out = []
    for i, r in enumerate(rings, start):
        xs, ys = zip(*r)
        p = {"id": f"s-{i:04d}", "sheet": "s.tif", "bbox_px": [min(xs), min(ys), max(xs), max(ys)],
             "material": "frame", "material_confidence": 0.95, "material_model": "color-v1",
             "read_model": "m", "use": "store", "use_confidence": 0.9, "stories": 2.0,
             "stories_confidence": 0.9, "name": None, "name_confidence": None,
             "address": None, "address_confidence": None} | values
        out.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [r]},
                    "properties": p})
    return out


A, B, C = box(0, 0, 100, 100), box(106, 0, 200, 100), box(400, 0, 500, 100)
VALUES = {"material": "frame", "use": "store", "stories": "2", "name": "", "address": ""}


@pytest.fixture
def opened(tmp_path):
    def f(feats):
        return Review("s.tif", feats, tmp_path / "c.json", tmp_path / "out.json",
                      ["frame", "brick"])
    return f


def props(r):
    return [f["properties"] for f in r.feats]


def test_edit_survives_rerun_with_new_ids(opened):
    r = opened(machine(A, B))
    r.do("save", {"id": "s-0001", "values": VALUES | {"stories": "2 1/2", "use": ""}})
    # the rerun numbers buildings differently, moves the outline a little, rereads the use
    r = opened(machine(C, box(2, 1, 101, 99), B, start=7, use="bakery"))
    p = next(q for q in props(r) if q["correction"])
    assert (p["id"], p["stories"], p["use"], p["stories_machine"]) == ("s-0008", 2.5, None, 2.0)
    assert (p["stories_model"], p["stories_confidence"], p["review"]) == ("human", 1.0, "checked")


def test_checked_building_comes_back_if_the_machine_changes_its_mind(opened):
    r = opened(machine(A))
    r.do("save", {"id": "s-0001", "values": VALUES})
    assert props(r)[0]["review"] == "checked" and props(r)[0]["use_model"] == "m"
    r = opened(machine(A, use="bakery"))
    assert props(r)[0]["use"] == "bakery" and "s-0001" in flags(r.feats)


def test_merge_split_delete_chain_and_rerun(opened):
    r = opened(machine(A, B, C))
    [m], _ = r.do("merge", {"ids": ["s-0001", "s-0002"]}), None
    assert len(r.feats) == 2 and r.by_id[m]["properties"]["use"] == "store"
    pieces = r.do("split", {"id": m, "line": [[50, 0], [50, 100]]})
    assert len(pieces) == 2 and r.by_id[pieces[0]]["properties"]["use"] is None
    r.do("delete", {"ids": [pieces[0]]})
    assert set(r.by_id) == {pieces[1], "s-0003"}
    # a new outline elsewhere must not bring the deleted piece back
    r.do("outline", {"id": "s-0003", "ring": box(210, 0, 300, 100)})
    r = opened(machine(A, B, C))
    assert len(r.feats) == 2
    # a rerun that finds A and B as one building is covered by the correction too
    assert len(opened(machine(box(0, 0, 200, 100), C)).feats) == 2


def test_delete_does_not_take_a_larger_building_with_it(opened):
    opened(machine(box(0, 0, 20, 20))).do("delete", {"ids": ["s-0001"]})
    assert opened(machine(box(0, 0, 20, 20))).feats == []
    assert len(opened(machine(box(0, 0, 100, 100))).feats) == 1


def test_unmatched_edit_is_kept_and_reported(opened):
    opened(machine(A)).do("save", {"id": "s-0001", "values": VALUES | {"stories": "3"}})
    r = opened(machine(C))
    assert len(r.lost) == 1 and len(r.items) == 1
    r.do("save", {"id": "s-0001", "values": VALUES})
    assert len(opened(machine(A)).lost) == 1 and len(r.items) == 2


def test_undo_and_reset(opened):
    r = opened(machine(A, B))
    r.do("delete", {"ids": ["s-0001", "s-0002"]})
    r.do("undo", {})
    assert len(r.feats) == 2 and r.items == []
    [i] = r.do("add", {"ring": C, "material": "brick"})
    assert r.by_id[i]["properties"]["material_model"] == "human"
    r.do("reset", {"correction": r.by_id[i]["properties"]["correction"]})
    assert len(r.feats) == 2


@pytest.mark.parametrize("action,body", [
    ("merge", {"ids": ["s-0001", "s-0003"]}), ("merge", {"ids": ["s-0001"]}),
    ("split", {"id": "s-0001", "line": [[50, -10], [50, 40]]}),
    ("save", {"id": "s-0001", "values": VALUES | {"stories": "two"}}),
    ("save", {"id": "s-0001", "values": VALUES | {"material": "straw"}}),
    ("outline", {"id": "s-0001", "ring": box(0, 0, 200, 100)}),
    ("add", {"ring": [[0, 0], [9, 9], [9, 0], [0, 9]], "material": "frame"}),
    ("delete", {"ids": ["nope"]})])
def test_refused_actions_change_nothing(opened, action, body):
    r = opened(machine(A, B, C))
    with pytest.raises(Refused):
        r.do(action, body)
    assert len(r.feats) == 3 and r.items == [] and r.past == [] and not r.path.exists()


def test_flags():
    f = [machine(box(x, 0, x + 40, 40), start=n, address=a)[0]
         for n, (x, a) in enumerate([(0, "610"), (50, "674"), (100, "616; 618 1/2")], 1)]
    from sanborn.review import apply
    why = flags(apply(f, [])[0])
    assert list(why) == ["s-0002"] and "674" in why["s-0002"][0][1]


def test_page_answers_only_this_computer(opened):
    r = opened(machine(A))
    server = serve(r, np.full((200, 300, 3), 255, np.uint8),
                   {"margin_px": 10, "scale": 1, "max_edge_px": 500}, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def call(path, body=None, **headers):
        req = urllib.request.Request(base + path, body and json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(req) as x:
                return x.status, x.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
    kind = {"Content-Type": "application/json"}
    assert all(call(p)[0] == 200 for p in ("/", "/sheet.jpg", "/state", "/crop?id=s-0001"))
    assert call("/state", Host="evil.example")[0] == 403
    assert call("/delete", {"ids": ["s-0001"]}, Origin="http://evil.example", **kind)[0] == 403
    assert call("/delete", {"ids": ["s-0001"]}, **{"Content-Type": "text/plain"})[0] == 404
    assert call("/save", {}, **kind)[0] == 400 and len(r.feats) == 1
    assert call("/delete", {"ids": ["s-0001"]}, **kind)[0] == 200 and r.feats == []
    server.shutdown()


def test_adding_then_deleting_leaves_no_correction(opened, tmp_path):
    r = opened(machine(A))
    i = r.do("add", {"ring": box(300, 0, 400, 100), "material": "brick"})
    r.do("delete", {"ids": i})
    assert r.items == [] and len(r.feats) == 1
    # a file from before this was fixed
    (tmp_path / "c.json").write_text(
        '{"sheet": "s.tif", "corrections": [{"id": "c0002", "replaces": [], "results": []}]}')
    r = opened(machine(A))
    assert r.items == []
    r.do("delete", {"ids": ["s-0001"]})
    assert len(r.items) == 1 and opened(machine(A)).feats == []


def test_two_pages_do_not_overwrite_each_other(opened):
    one, two = opened(machine(A, C)), opened(machine(A, C))
    one.do("save", {"id": "s-0001", "values": VALUES | {"address": "11"}})
    with pytest.raises(Refused, match="another review page"):
        two.do("save", {"id": "s-0002", "values": VALUES | {"address": "22"}})
    two.do("save", {"id": "s-0002", "values": VALUES | {"address": "22"}})
    assert [f["properties"]["address"] for f in opened(machine(A, C)).feats] == ["11", "22"]


def test_a_number_on_the_wrong_side_of_the_street_is_flagged():
    def number(ring, n, i):
        return review_view(machine(ring, start=i, address=n, address_confidence=0.9)[0])
    from sanborn.review import machine_view as review_view
    row = [box(0, y, 100, y + 60) for y in (0, 150, 300)]
    ok = [number(r, n, i) for i, (r, n) in enumerate(zip(row, ("517", "515", "513")), 1)]
    assert flags(ok) == {}
    bad = ok[:2] + [number(row[2], "518", 3)]
    assert [t for _, t in flags(bad)["s-0003"]] == ["Street number 518 is even, its neighbors are not"]


def test_a_house_without_a_number_is_flagged_but_a_stable_is_not():
    house, stable, blank = (machine(A, use=u)[0] for u in ("dwelling", "stable", None))
    said = lambda f: [t for _, t in flags(apply([f], [])[0]).get("s-0001", [])]
    assert said(house) == ["No street number read"]
    assert said(stable) == said(blank) == []
    house["properties"] |= {"address": "615", "address_confidence": 0.9}
    assert said(house) == []
