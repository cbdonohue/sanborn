"""Stage 3: corrections made by a person, kept apart from the machine output.

A correction says "the buildings with these outlines become these buildings".
It points at outlines, not ids, so it still finds its place after a rerun.
"""
import copy
import html
import json
import os
import re
import threading
from pathlib import Path

import cv2
from shapely import STRtree
from shapely.geometry import LineString, Polygon
from shapely.ops import split as cut
from shapely.ops import unary_union

from .read import FIELDS, crop_building, wants_second_look
from .web import Refused, jpg, make_server

ALL = ("material",) + FIELDS
LOW = 0.8                 # below this a value goes in the queue
SIDE_PX = 350             # houses this close are on the same side of the street
NEAR_PX, NEAR_NO = 500, 12  # a street number should have a neighbor this close by


def ring_of(poly):
    return [[round(x, 1), round(y, 1)] for x, y in poly.exterior.coords]


def poly_of(ring):
    p = Polygon(ring)
    return p if p.is_valid else p.buffer(0)


def feature(ring, props):
    x0, y0, x1, y1 = Polygon(ring).bounds
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": props | {"bbox_px": [int(x0), int(y0), int(x1), int(y1)]}}


# ---------------------------------------------------------------- applying

def load_corrections(path):
    """The saved corrections, without empty ones: a building added by hand and then deleted."""
    path = Path(path)
    items = json.loads(path.read_text())["corrections"] if path.exists() else []
    return [c for c in items if c["replaces"] or c["results"]]


def machine_view(f):
    """A stage 2 building (or stage 1, if nothing was read) with a model per value."""
    f = copy.deepcopy(f)
    p = f["properties"]
    for k in FIELDS:
        p.setdefault(k, None)
        p.setdefault(k + "_confidence", None)
        p[k + "_model"] = p.get("read_model") if p[k] is not None else None
    p |= {"review": None, "correction": None}
    return f


def finish(props, res, cid, n):
    """Lay the person's values over the machine's. The machine value stays on record."""
    p = copy.deepcopy(props)
    for k, v in res.get("set", {}).items():
        p |= {k + "_machine": p.get(k), k: v, k + "_confidence": 1.0, k + "_model": "human"}
    seen = res.get("seen")
    p["review"] = "checked" if seen and all(p[k] == seen[k] for k in ALL) else "changed"
    p |= {"correction": cid, "result": n}
    return p


def apply(machine, corrections):
    """Returns (buildings, corrections that no longer match anything)."""
    feats = [machine_view(f) for f in machine]
    polys = [poly_of(f["geometry"]["coordinates"][0]) for f in feats]
    tree, taken, made, lost = STRtree(polys), {}, [], []
    for c in corrections:
        old = [poly_of(r) for r in c["replaces"]]
        if len(c["results"]) == 1 and c["results"][0]["ring"] is None:
            best, at = 0, None            # values only: needs the same building again
            for i in tree.query(old[0]):
                share = polys[i].intersection(old[0]).area / polys[i].union(old[0]).area
                if share > best and i not in taken:
                    best, at = share, i
            if best < 0.5:
                lost.append(c)
                continue
            taken[at] = c["id"]
            f = feats[at]
            f["properties"] = finish(f["properties"], c["results"][0], c["id"], 0)
            made.append(f)
            continue
        area = unary_union(old + [poly_of(r["ring"]) for r in c["results"]])
        for i in tree.query(area):        # whatever the machine now finds there gives way
            if i not in taken and polys[i].intersection(area).area >= polys[i].area / 2:
                taken[i] = c["id"]
        made += [feature(r["ring"], finish(r["base"] | {"id": r["id"]}, r, c["id"], n))
                 for n, r in enumerate(c["results"])]
    return [f for i, f in enumerate(feats) if i not in taken] + made, lost


# ---------------------------------------------------------------- what to check first

def numbers(address):
    return [int(m) for m in re.findall(r"(\d+)(?: 1/\d)?", address or "")]


def flags(feats):
    """{id: [(urgency, text)]}, lowest urgency number first."""
    out, spots = {}, []
    for f in feats:
        x0, y0, x1, y1 = f["properties"]["bbox_px"]
        spots.append(((x0 + x1) / 2, (y0 + y1) / 2, numbers(f["properties"]["address"])))
    for i, f in enumerate(feats):
        p, why = f["properties"], []
        if p["review"] == "checked":
            continue
        x, y, own = spots[i]
        if p["address_model"] != "human":
            by_far = sorted((max(abs(a - x), abs(b - y)), ns)
                            for j, (a, b, ns) in enumerate(spots) if ns and j != i)
            around = [n for d, ns in by_far if d < NEAR_PX for n in ns] or \
                [n for _, ns in by_far[:3] for n in ns]
            odd = [n for n in own if around and min(
                abs(n - m) for m in around + [o for o in own if o != n]) > NEAR_NO]
            if odd:
                why.append((0.0, f"Street number {', '.join(map(str, odd))} does not fit "
                                 "the numbers nearby"))
            # one side of a street is all odd or all even
            side = [{n % 2 for n in ns} for d, ns in by_far[:2] if d < SIDE_PX]
            if own and not odd and len(side) == 2 and side[0] == side[1] and \
                    len(side[0]) == 1 and not {n % 2 for n in own} & side[0]:
                why.append((0.05, f"Street number {p['address']} is "
                                  f"{'odd' if own[0] % 2 else 'even'}, its neighbors are not"))
        for k in ALL:
            c = p[k + "_confidence"]
            if p[k] is not None and c is not None and c < LOW:
                why.append((c, f"Low confidence in {k}: {c:.2f}"))
        if p["stories"] is None and p["stories_model"] != "human":
            why.append((LOW, "No story count read"))
        if p["address"] is None and p["address_model"] != "human" and wants_second_look(p, False):
            why.append((LOW, "No street number read"))
        if p["review"] == "changed":
            why.append((0.1, "Changed but not checked yet"))
        if why:
            out[p["id"]] = sorted(why)
    return out


def odd_numbers(feats):
    """Ids of the buildings whose street number does not fit its neighbors."""
    return {i for i, why in flags(feats).items() if any(t.startswith("Street number") for _, t in why)}


# ---------------------------------------------------------------- editing

def parse(field, v, materials):
    v = v.strip() if isinstance(v, str) else v
    if v in ("", None):
        if field == "material":
            raise Refused("A building needs a material.")
        return None
    if field == "material" and v not in materials:
        raise Refused(f"Unknown material: {v}")
    if field != "stories":
        return str(v)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)?\s*(1/2|½)?", str(v))
    n = float(m[1] or 0) + (0.5 if m[2] else 0) if m else 0
    if not 0 < n <= 12:
        raise Refused("Stories should be a number such as 2 or 2.5.")
    return n


class Review:
    """The corrections for one sheet, and the buildings they lead to."""

    def __init__(self, sheet, machine, path, out, materials):
        self.sheet, self.machine, self.path, self.out = sheet, machine, Path(path), Path(out)
        self.materials, self.past, self.lock = materials, [], threading.Lock()
        self.load()
        self.write_result()

    def load(self):
        self.on_disk, self.items = self.stamp(), load_corrections(self.path)
        self.refresh()

    def stamp(self):
        return self.path.read_bytes() if self.path.exists() else None

    def refresh(self):
        self.feats, self.lost = apply(self.machine, self.items)
        self.by_id = {f["properties"]["id"]: f for f in self.feats}

    def write_corrections(self):
        rows = ",\n".join(json.dumps(c) for c in self.items)       # one line each
        self.write(self.path, f'{{"sheet": {json.dumps(self.sheet)}, "corrections": [\n{rows}\n]}}\n')
        self.on_disk = self.stamp()

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")      # never leave a half-written file
        with open(tmp, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    def write_result(self):
        self.write(self.out, json.dumps({
            "type": "FeatureCollection", "units": "sheet pixels, y down",
            "features": self.feats}))

    def next_no(self, prefix):
        ids = [c["id"] for c in self.items] + [r.get("id") or "" for c in self.items
                                               for r in c["results"]]
        return max([int(i.rsplit(prefix, 1)[1]) for i in ids if prefix in i] or [0]) + 1

    def get(self, i):
        if i not in self.by_id:
            raise Refused("That building is no longer there. Reload the page.")
        return self.by_id[i]

    def swap(self, ids, results):
        """Replace the buildings `ids` by `results`, folding in their earlier corrections."""
        feats = [self.get(i) for i in ids]
        cids = {f["properties"]["correction"] for f in feats} - {None}
        gone = {(f["properties"]["correction"], f["properties"].get("result")) for f in feats}
        replaces = [f["geometry"]["coordinates"][0] for f in feats
                    if not f["properties"]["correction"]]
        kept = []
        for c in self.items:
            if c["id"] in cids:
                replaces += c["replaces"]
                kept += [r for n, r in enumerate(c["results"]) if (c["id"], n) not in gone]
        n = self.next_no("-h")
        for r in results:
            if r["ring"] is not None and not r.get("id"):
                r["id"], n = f"{Path(self.sheet).stem}-h{n:04d}", n + 1
        new = {"id": f"c{self.next_no('c'):04d}", "replaces": replaces, "results": kept + results}
        self.items = [c for c in self.items if c["id"] not in cids]
        if new["replaces"] or new["results"]:      # nothing is left of an added, deleted building
            self.items.append(new)
        return [r.get("id") or ids[0] for r in results]

    def snapshot(self, f):
        """Values to carry over to a new outline, without what belonged to the old one."""
        p = f["properties"]
        keep = ["sheet"] + [k + s for k in ALL for s in ("", "_confidence", "_model", "_machine")]
        return {k: copy.deepcopy(p[k]) for k in keep if k in p}

    def do(self, action, a):
        with self.lock:
            if self.stamp() != self.on_disk:       # do not overwrite another page's work
                self.load()
                self.past = []
                raise Refused("The corrections were changed by another review page. This change "
                              "was not saved. Reload this page, then make it again.")
            before, ids_before = copy.deepcopy(self.items), set(self.by_id)
            try:
                pick, may_go = getattr(self, "do_" + action)(a)
                self.refresh()
                if may_go is not None and (hit := ids_before - set(self.by_id) - set(may_go)):
                    raise Refused("That outline covers another building. Merge them instead.")
                if action != "undo":
                    self.past.append(before)
                self.write_corrections()
                self.write_result()
            except Exception:
                self.items = before
                self.refresh()
                raise
            return pick

    # Each returns (ids to select next, ids allowed to disappear or None for any).

    def do_save(self, a):
        """Store changed values and mark the building as checked."""
        f = self.get(a["id"])
        p = f["properties"]
        new = {k: parse(k, a["values"].get(k), self.materials) for k in ALL}
        diff = {k: v for k, v in new.items() if v != p[k]}
        if p["correction"]:
            r = next(c for c in self.items if c["id"] == p["correction"])["results"][p["result"]]
            r["set"], r["seen"] = r.get("set", {}) | diff, new
        else:
            self.swap([a["id"]], [{"ring": None, "set": diff, "seen": new}])
        return [a["id"]], []

    def do_delete(self, a):
        self.swap(a["ids"], [])
        return [], a["ids"]

    def do_merge(self, a):
        if len(set(a["ids"])) < 2:
            raise Refused("Pick two or more buildings to merge.")
        feats = [self.get(i) for i in a["ids"]]
        polys = [poly_of(f["geometry"]["coordinates"][0]) for f in feats]
        for gap in (4, 8, 14):            # the ink line between two outlines
            p = unary_union([q.buffer(gap, join_style="mitre") for q in polys])
            p = p.buffer(-gap, join_style="mitre")
            if p.geom_type == "Polygon":
                break
        else:
            raise Refused("Those buildings do not touch, so they cannot be merged.")
        big = self.snapshot(feats[max(range(len(polys)), key=lambda i: polys[i].area)])
        for k in FIELDS:
            got = [f["properties"] for f in feats if f["properties"][k] is not None]
            if k == "stories":
                got = sorted(got, key=lambda q: -q[k])[:1]
            vals = list(dict.fromkeys(v.strip() for q in got for v in str(q[k]).split(";")))
            big[k] = (got[0][k] if k == "stories" else "; ".join(vals)) if got else None
            big[k + "_confidence"] = min((q[k + "_confidence"] or 0 for q in got), default=None)
            big[k + "_model"] = "; ".join(dict.fromkeys(
                q[k + "_model"] for q in got if q[k + "_model"])) or None
            big.pop(k + "_machine", None)
        p = Polygon(p.exterior).simplify(1)
        return self.swap(a["ids"], [{"ring": ring_of(p), "base": big, "set": {}}]), a["ids"]

    def do_split(self, a):
        """Cut along a line. Pieces keep the material; the readings are cleared, because
        nothing says which piece they belong to."""
        f, line = self.get(a["id"]), a["line"]
        if len(line) < 2:
            raise Refused("Click at least two points for the cut.")

        def longer(p, q, by=25):          # let the ends run a little past the walls
            d = LineString([q, p]).length or 1
            return [p[0] + (p[0] - q[0]) * by / d, p[1] + (p[1] - q[1]) * by / d]
        line = [longer(line[0], line[1])] + line[1:-1] + [longer(line[-1], line[-2])]
        parts = [g for g in cut(poly_of(f["geometry"]["coordinates"][0]),
                                LineString(line)).geoms if g.area >= 50]
        if len(parts) < 2:
            raise Refused("The line has to cross the whole building.")
        base = self.snapshot(f)
        for k in FIELDS:
            base |= {k: None, k + "_confidence": None, k + "_model": None}
            base.pop(k + "_machine", None)
        return self.swap([a["id"]], [{"ring": ring_of(g), "base": dict(base), "set": {}}
                                     for g in parts]), [a["id"]]

    def drawn(self, ring):
        p = Polygon(ring) if len(ring) > 2 else None
        if p is None or not p.is_valid or p.area < 50:
            raise Refused("Draw an outline with three or more corners that does not cross itself.")
        return ring_of(p)

    def do_outline(self, a):
        ring = self.drawn(a["ring"])
        base = self.snapshot(self.get(a["id"]))
        return self.swap([a["id"]], [{"ring": ring, "base": base, "set": {}}]), [a["id"]]

    def do_add(self, a):
        ring = self.drawn(a["ring"])
        base = {"sheet": self.sheet, "material": parse("material", a["material"], self.materials),
                "material_confidence": 1.0, "material_model": "human"}
        for k in FIELDS:
            base |= {k: None, k + "_confidence": None, k + "_model": None}
        return self.swap([], [{"ring": ring, "base": base, "set": {}}]), []

    def do_reset(self, a):
        """Drop a correction and go back to what the machine found."""
        self.items = [c for c in self.items if c["id"] != a["correction"]]
        return [], None

    def do_undo(self, a):
        if not self.past:
            raise Refused("Nothing to undo since this page was started.")
        self.items = self.past.pop()
        return [], None

    def state(self):
        why = flags(self.feats)
        gone = [{"correction": c["id"], "ring": r} for c in self.items
                if not c["results"] for r in c["replaces"]]
        return {"buildings": [{"ring": f["geometry"]["coordinates"][0], **{
                    k: f["properties"].get(k) for k in ("id", "review", "correction", *(
                        k + s for k in ALL for s in ("", "_confidence", "_model", "_machine")))},
                    "flags": why.get(f["properties"]["id"], [])} for f in self.feats],
                "deleted": gone, "undo": len(self.past), "materials": self.materials,
                "unplaced": [{"correction": c["id"], "ring": c["replaces"][0],
                              "values": c["results"][0]["set"]} for c in self.lost]}


# ---------------------------------------------------------------- the local page

def serve(review, rgb, crop_cfg, port):
    h, w = rgb.shape[:2]
    sheet = jpg(cv2.resize(rgb, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    page = Path(__file__).with_name("review.html").read_text().replace(
        "__SIZE__", json.dumps([w, h])).replace("__NAME__", html.escape(review.sheet)).encode()

    def get(path, query):
        if path == "/":
            return page, "text/html; charset=utf-8"
        if path == "/sheet.jpg":
            return sheet, "image/jpeg"
        if path == "/state":
            with review.lock:
                return (review.state(),)
        if path == "/crop" and (f := review.by_id.get(query.get("id"))):
            return jpg(crop_building(rgb, f["geometry"]["coordinates"][0], crop_cfg)[0]), "image/jpeg"

    def post(name, body):
        if name in {"save", "delete", "merge", "split", "outline", "add", "reset", "undo"}:
            pick = review.do(name, body)
            with review.lock:
                return {"select": pick, "state": review.state()}

    return make_server(port, get, post)
