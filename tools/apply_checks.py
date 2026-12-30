"""Lay the by-eye checks of the marked buildings over the map's data. Costs nothing.

    uv run python tools/apply_checks.py SITE OUT

SITE holds asbury_1890_sNN/buildings.json as they were before the check. OUT gets one GeoJSON and
GeoPackage per sheet, the whole town in one file, and to_check.csv with what is still open.

data/checks/marked.csv lists every marked building and the outcome:
  confirmed  the scan agrees with the reading, or shows that nothing is printed
  changed    the values in `set` replace the reading (an empty value means nothing is printed)
  merged     pieces of one building, joined into `id`
  deleted    not a building
  open       looked at, and the scan does not settle it; `note` says why
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sanborn.export import BOX, MORE, write  # noqa: E402

BY = "claude-opus-5-6, checked on the scan"
KEYS = {"use", "stories", "name", "address", "lot"}


def placement(about, key):
    if "px_to_lonlat" in about:
        return np.array(about["px_to_lonlat"], float)
    for p in (ROOT / "results/town-1890/georef", ROOT / "data/georef"):
        if (p / f"{key}.json").exists():
            return np.array(json.loads((p / f"{key}.json").read_text())["px_to_lonlat"], float)
    raise SystemExit(f"No placement for {key}")


def join(shapes, m):
    """One outline from touching pieces, closing the ink lines between them."""
    inv = np.linalg.inv(m[:, :2])
    px = [shapely.transform(s, lambda c: (c - m[:, 2]) @ inv.T) for s in shapes]
    for gap in (4, 8, 14, 20):
        u = unary_union([p.buffer(gap, join_style="mitre") for p in px]).buffer(-gap, join_style="mitre")
        if u.geom_type == "Polygon":
            break
    else:
        raise SystemExit("The pieces do not touch")
    u = shapely.Polygon(u.exterior).simplify(1)
    return (shapely.transform(u, lambda c: np.round(c @ m[:, :2].T + m[:, 2], 8)),
            [round(v) for v in u.bounds])


def run(site, out, rows):
    todo = {r["id"]: r for r in rows}
    town, still = [], []
    for g in sorted(Path(site).glob("*/buildings.json")):
        d = json.loads(g.read_text(encoding="utf-8"))
        key, m = g.parent.name, None
        by_id = {f["id"]: f for f in d["features"]}
        gone = set()
        for f in d["features"]:
            p = f["properties"]
            for k in MORE:
                p.setdefault(k, None)
            r = todo.pop(f["id"], None)
            if r is None:
                continue
            if r["outcome"] == "deleted":
                gone.add(f["id"])
                continue
            if r["outcome"] == "merged" and r["pieces"]:
                m = placement(d["about"], key) if m is None else m
                ids = r["pieces"].split()
                geo, box = join([shape(by_id[i]["geometry"]) for i in [f["id"], *ids]], m)
                f["geometry"] = mapping(shapely.orient_polygons(geo))
                p |= dict(zip(BOX, box))
                gone |= set(ids)
            for k, v in json.loads(r["set"] or "{}").items():
                assert k in KEYS, k
                if v == p[k]:
                    continue
                if k != "lot":
                    if p.get(k + "_machine") is None:
                        p[k + "_machine"] = p[k]
                    p[k + "_model"] = BY
                p |= {k: v, k + "_confidence": None}
            p["to_check"] = r["note"] if r["outcome"] == "open" or r["open"] else None
            p["review"] = None if p["to_check"] else "checked"
        d["features"] = [f for f in d["features"] if f["id"] not in gone]
        write([{**f, "properties": {k: f["properties"][k] for k in MORE}} for f in d["features"]],
              d["about"], Path(out), key, MORE)
        town += d["features"]
        still += [f["properties"] for f in d["features"] if f["properties"]["to_check"]]
    if todo:
        raise SystemExit(f"Not found: {list(todo)[:5]}")
    write([{**f, "properties": {k: f["properties"][k] for k in MORE}} for f in town],
          {"volume": "asbury_1890", "checked": BY + ", 2026-12-30"}, Path(out), "asbury_1890_town", MORE)
    with open(Path(out) / "to_check.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sheet", "id", *BOX, "why"])
        w.writerows([p["sheet"][-6:-4], p["id"], *(p[b] for b in BOX), p["to_check"]] for p in still)
    return len(town), len(still)


if __name__ == "__main__":
    with open(ROOT / "data/checks/marked.csv", newline="", encoding="utf-8") as fh:
        n, k = run(sys.argv[1], sys.argv[2], list(csv.DictReader(fh)))
    print(f"{n} buildings, {k} still to check")
