"""Stage 4: where the sheet lies on the map.

A rough placement comes from mapsnap or from points set by hand. It is then refined on
the streets: the middle between the two block edges on the sheet should lie on
OpenStreetMap's center line. Distances are in feet on a flat map around the sheet.
"""
import json
import math
import threading
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from shapely import STRtree
from shapely.geometry import LineString

from .web import Refused, jpg, make_server

FT = 3.280839895


# ---------------------------------------------------------------- OpenStreetMap

class Osm:
    """Named streets and today's buildings, in feet east and north of the area's middle."""

    def __init__(self, xml, area):
        self.lon0, self.lat0 = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
        r = math.radians(self.lat0)
        self.per_deg = np.array([
            (111412.84 * math.cos(r) - 93.5 * math.cos(3 * r)) * FT,
            (111132.92 - 559.82 * math.cos(2 * r) + 1.175 * math.cos(4 * r)) * FT])
        root = ET.fromstring(xml)
        node = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.iter("node")}
        self.streets, self.buildings, names = [], [], {}
        for w in root.iter("way"):
            tag = {t.get("k"): t.get("v") for t in w.iter("tag")}
            ids = [n.get("ref") for n in w.iter("nd") if n.get("ref") in node]
            if len(ids) < 2:
                continue
            line = self.to_ft(np.array([node[i] for i in ids]))
            if "building" in tag:
                self.buildings.append(line)
            elif "highway" in tag and "name" in tag:
                self.streets.append((tag["name"], line))
                for i in ids:
                    names.setdefault(i, set()).add(tag["name"])
        self.crossings = [{"streets": sorted(n), "lonlat": list(node[i])}
                          for i, n in names.items() if len(n) > 1]

    def to_ft(self, lonlat):
        return (np.asarray(lonlat, float) - [self.lon0, self.lat0]) * self.per_deg

    def to_lonlat(self, ft):
        return np.asarray(ft, float) / self.per_deg + [self.lon0, self.lat0]


def load_osm(path, area, url):
    """One small download, kept on disk."""
    path = Path(path)
    if not path.exists():
        req = urllib.request.Request(url + ",".join(map(str, area)),
                                     headers={"User-Agent": "sanborn-georef/0.1"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        ET.fromstring(data)                    # do not keep an error page
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return Osm(path.read_bytes(), area)


# ---------------------------------------------------------------- fitting

def apply(m, px):
    px = np.asarray(px, float)
    return px @ m[:, :2].T + m[:, 2]


def invert(m):
    a = np.linalg.inv(m[:, :2])
    return np.c_[a, -a @ m[:, 2]]


def shape_of(m):
    """px per foot along the sheet's two main directions, and the bearing of 'right'."""
    sv = np.linalg.svd(m[:, :2])[1]
    return 1 / sv[0], 1 / sv[1], math.degrees(math.atan2(m[0, 0], m[1, 0])) % 360


def solve(rows, affine):
    """rows: (px, ft, unit direction measured along, weight). Outliers count for less."""
    px, g, n, w = (np.array(v, float) for v in zip(*rows))
    mid = px.mean(0)
    x, y = ((px - mid) / 1000).T
    o, i = np.zeros_like(x), np.ones_like(x)
    # similarity: the sheet's y runs down and the map's runs up
    e, f = ((np.c_[x, y, i, o, o, o], np.c_[o, o, o, x, y, i]) if affine
            else (np.c_[x, y, i, o], np.c_[-y, x, o, i]))
    a, b, soft = e * n[:, :1] + f * n[:, 1:], (g * n).sum(1), np.ones(len(x))
    for _ in range(20):
        s = np.linalg.lstsq(a * (w * soft)[:, None], b * w * soft, rcond=None)[0]
        soft = np.sqrt(1 / np.maximum(1, abs(a @ s - b) / 3))
    m = (np.array([[s[0], s[1], s[2]], [s[3], s[4], s[5]]]) if affine
         else np.array([[s[0], s[1], s[2]], [s[1], -s[0], s[3]]]))
    m[:, :2] /= 1000
    m[:, 2] -= m[:, :2] @ mid
    return m


def point_rows(points, osm, weight):
    return [(p["px"], osm.to_ft(p["lonlat"]), d, weight) for p in points for d in ((1, 0), (0, 1))]


def from_points(points, osm):
    if len(points) < 2:
        raise Refused("Set at least two points.")
    px = np.array([p["px"] for p in points], float)
    spread = np.linalg.svd(px - px.mean(0))[1]
    if spread[0] < 200:
        raise Refused("The points are too close together.")
    return solve(point_rows(points, osm, 1), len(points) > 3 and spread[1] > 400)


class Edges:
    """Finds the middle of each street between the blocks drawn on the sheet."""

    def __init__(self, rgb, cfg):
        self.cfg, s = cfg, cfg["shrink"]
        small = cv2.resize(rgb, None, fx=1 / s, fy=1 / s, interpolation=cv2.INTER_AREA)
        light = cv2.cvtColor(small, cv2.COLOR_RGB2LAB)[..., 0]
        ink = (cv2.GaussianBlur(light, (0, 0), 15).astype(int) - light) > cfg["ink_contrast"]
        ink = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3)))
        self.parts, self.masks = cv2.connectedComponents(1 - ink, connectivity=4)[1], {}

    def street_mask(self, xy):
        """The open area most street samples fall in, with thin lines through it closed."""
        ids = Counter(int(self.parts[y, x]) for x, y in xy)
        ids.pop(0, None)
        if not ids:
            return None
        k = ids.most_common(1)[0][0]
        if k not in self.masks:
            disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
            self.masks[k] = cv2.morphologyEx((self.parts == k).astype(np.uint8),
                                             cv2.MORPH_CLOSE, disk)
        return self.masks[k]

    def masks_for(self, spots):
        """{street: open area to measure it in}: here one area for the whole sheet."""
        mask = self.street_mask([v[1].astype(int) for v in spots]) if spots else None
        return {} if mask is None else {v[0]: mask for v in spots}

    def steady(self, rows):
        """A street has one width; a gap in a block does not."""
        wide = np.array([r[4] for r in rows])
        mode = max(wide, key=lambda v: (abs(wide - v) < self.cfg["same_width_ft"]).sum())
        return [r for r in rows if abs(r[4] - mode) < self.cfg["same_width_ft"]]

    def measure(self, m, osm, names):
        """[(street, sheet px of the middle, map point, map direction, width in ft)]"""
        c, s, back = self.cfg, self.cfg["shrink"], invert(m)
        h, w = self.parts.shape
        spots = []
        for name, line in osm.streets:
            if name not in names:
                continue
            for a, b in zip(line, line[1:]):
                size = np.hypot(*(b - a))
                if size < 1:
                    continue
                n = max(int(size // c["sample_ft"]), 1)
                for t in (np.arange(n) + 0.5) / n:
                    g, d = a + (b - a) * t, (b - a) / size
                    p = apply(back, g) / s
                    if 5 < p[0] < w - 5 and 5 < p[1] < h - 5:
                        q = apply(back, g + d) / s - p
                        spots.append((name, p, q / np.hypot(*q), g, d))
        masks = self.masks_for(spots)
        if not masks:
            return []
        per_ft = np.mean(shape_of(m)[:2]) / s
        near, far = (int(v * per_ft) for v in c["half_width_ft"])
        solid, found = max(int(c["letter_ft"] * per_ft), 2), {}
        for name, p, q, g, d in spots:
            if (mask := masks.get(name)) is None:
                continue
            side, hit = np.array([-q[1], q[0]]), []
            for sign in (-1, 1):
                xy = np.round(p + np.outer(np.arange(far + solid) * sign, side)).astype(int)
                xy = xy[((xy >= 0) & (xy < [w, h])).all(1)]
                shut = np.convolve(mask[xy[:, 1], xy[:, 0]] == 0, np.ones(solid), "valid") == solid
                hit.append(int(shut.argmax()) if shut.any() else None)
            if None not in hit and sum(hit) >= 2 * near:
                found.setdefault(name, []).append(
                    (name, (p + side * (hit[1] - hit[0]) / 2) * s, g, d, sum(hit) / per_ft))
        keep = []
        for rows in found.values():
            rows = self.steady(rows)
            off = offsets(m, rows)
            if len(rows) >= c["min_samples"] and off.std() <= c["max_spread_ft"]:
                keep += rows
        return keep


def offsets(m, rows):
    """Feet from the street middle on the sheet to the map's center line."""
    d = np.array([r[3] for r in rows])
    gap = apply(m, [r[1] for r in rows]) - np.array([r[2] for r in rows])
    return (gap * np.c_[-d[:, 1], d[:, 0]]).sum(1)


def place(osm, cfg, names, start=None, points=(), edges=None):
    """Returns a dict with the matrix and what it rests on."""
    if points and (edges is None or start is None):
        start = from_points(points, osm)
    if start is None:
        raise Refused("Nothing to start from: set two or more points, or run mapsnap.")
    if edges is None:
        return {"matrix": start, "model": "points only", "rows": []}
    m, hand, model = start, point_rows(points, osm, cfg["point_weight"]), "similarity"
    for affine in (False, True):
        best = m
        for _ in range(12):
            rows = edges.measure(m, osm, names)
            turn = {round(math.degrees(math.atan2(r[3][1], r[3][0])) / 30) % 6 for r in rows}
            if len(rows) + 4 * len(points) < 20 or len(turn) < 2:
                break                          # not enough to go on: keep what we have
            new = solve([(r[1], r[2], (-r[3][1], r[3][0]), 1) for r in rows] + hand, affine)
            a, b, _ = shape_of(new)
            if affine and max(a, b) / min(a, b) - 1 > cfg["max_stretch"]:
                break
            moved, m = np.abs(apply(new, SQUARE) - apply(m, SQUARE)).max(), new
            if moved < 0.3:
                break
        if m is best:
            break
        model = "affine" if affine else "similarity"
        if len({r[0] for r in rows}) < 3:
            break
    rows = edges.measure(m, osm, names)
    return {"matrix": m, "model": model if rows else "start only", "rows": rows}


SQUARE = np.array([[0, 0], [8000, 0], [8000, 10000], [0, 10000]])


def building_check(m, rows, osm):
    """An independent test: from each measured street middle, step to the block edge on
    the sheet and see how far today's nearest building front is. Feet."""
    tree, gaps = STRtree([LineString(b) for b in osm.buildings]), []
    if not rows or not osm.buildings:
        return None
    for name, px, g, d, width in rows:
        mid, n = apply(m, px), np.array([-d[1], d[0]])
        for side in (-n, n):
            edge = mid + side * width / 2
            ray, at = LineString([edge - side * 25, edge + side * 25]), []
            for i in tree.query(ray):
                x = ray.intersection(tree.geometries[i])
                at += [(np.array(p.coords[0]) - edge) @ side for p in getattr(x, "geoms", [x])
                       if not p.is_empty]
            if at:
                gaps.append(abs(min(at)))
    if len(gaps) < 20:
        return None
    return {"places": len(gaps), "median_ft": round(float(np.median(gaps)), 1),
            "p80_ft": round(float(np.percentile(gaps, 80)), 1)}


# ---------------------------------------------------------------- mapsnap

def mapsnap_result(geo, scale, osm):
    """Its corners and the streets it matched, from its .georef.json file."""
    w, h = geo["width"] * scale, geo["height"] * scale
    labels = {i[k].casefold() for i in geo["intersections"] if i["inlier"]
              for k in ("label_a", "label_b")}
    return {"source": "mapsnap", "corners_px": [[0, 0], [w, 0], [w, h], [0, h]],
            "corners_lonlat": geo["corners"],
            "streets": sorted({n for n, _ in osm.streets if n.casefold() in labels})}


def corners_matrix(found, osm):
    px, ft = np.array(found["corners_px"], float), osm.to_ft(found["corners_lonlat"])
    return np.linalg.lstsq(np.c_[px, np.ones(4)], ft, rcond=None)[0].T


# ---------------------------------------------------------------- the sheet's placement

class Georef:
    def __init__(self, sheet, rgb, osm, cfg, found, path, out):
        self.sheet, self.osm, self.cfg, self.found = sheet, osm, cfg, found
        self.size, self.path, self.out = (rgb.shape[1], rgb.shape[0]), Path(path), Path(out)
        self.edges, self.lock = Edges(rgb, cfg), threading.Lock()
        saved = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.points, self.use_edges = saved.get("points", []), saved.get("use_street_edges", True)
        self.fit()

    def fit(self):
        try:
            names = {n for p in self.points for n in p.get("streets") or []}
            names |= set(self.found["streets"]) if self.found else set()
            start = corners_matrix(self.found, self.osm) if self.found else None
            if self.points and self.use_edges and start is None:
                start = from_points(self.points, self.osm)
            self.now = place(self.osm, self.cfg, names, start, self.points,
                             self.edges if self.use_edges else None)
            self.problem = None
        except Refused as e:
            self.now, self.problem = None, str(e)
        self.write_result()

    def result(self):
        m, rows = self.now["matrix"], self.now["rows"]
        # to degrees; treating one sheet as flat costs a few inches at most
        to_deg = np.c_[m[:, :2] / self.osm.per_deg[:, None],
                       self.osm.to_lonlat(m[:, 2])]
        a, b, bearing = shape_of(m)
        off = offsets(m, rows) if rows else np.array([])
        streets = {n: {"samples": int(sum(r[0] == n for r in rows)),
                       "mean_off_ft": round(float(np.mean([o for o, r in zip(off, rows)
                                                           if r[0] == n])), 1)}
                   for n in dict.fromkeys(r[0] for r in rows)}
        return {"sheet": self.sheet, "crs": "EPSG:4326",
                "streets_from": "OpenStreetMap contributors, ODbL", "model": self.now["model"],
                "px_to_lonlat": to_deg.tolist(),
                "start": "mapsnap" if self.found else "points set by hand",
                "px_per_ft": [round(a, 3), round(b, 3)], "bearing_of_right_deg": round(bearing, 2),
                "streets": streets,
                "rms_ft": round(float(np.sqrt((off ** 2).mean())), 1) if rows else None,
                "check_against_todays_buildings": building_check(m, rows, self.osm),
                "control_points": self.controls()}

    def controls(self):
        """Hand points, then the street crossings on the sheet as the fit places them."""
        m, used = self.now["matrix"], {r[0] for r in self.now["rows"]}
        out = [p | {"off_ft": round(float(np.hypot(*(
            apply(m, p["px"]) - self.osm.to_ft(p["lonlat"])))), 1)} for p in self.points]
        for c in self.osm.crossings:
            px = apply(invert(m), self.osm.to_ft(c["lonlat"]))
            if len(used & set(c["streets"])) > 1 and (0 < px).all() and (px < self.size).all():
                out.append({"px": px.round(1).tolist(), **c, "source": "fitted street edges"})
        return out

    def write_result(self):
        self.out.parent.mkdir(parents=True, exist_ok=True)
        if self.now:
            self.out.write_text(json.dumps(self.result(), indent=1))
        else:
            self.out.unlink(missing_ok=True)   # an old placement would be wrong now

    def do(self, name, a):
        with self.lock:
            before = list(self.points), self.use_edges
            if name == "add":
                x, y = (float(v) for v in a["px"])
                lon, lat = (float(v) for v in a["lonlat"])
                far = np.abs(self.osm.to_ft([lon, lat])).max()
                if not (0 <= x <= self.size[0] and 0 <= y <= self.size[1]):
                    raise Refused("Click inside the sheet.")
                if not far < 20000:
                    raise Refused("That place is miles away from this sheet. Type latitude, "
                                  "then longitude.")
                self.points = self.points + [{"px": [round(x, 1), round(y, 1)], "lonlat": [lon, lat],
                                              "streets": a.get("streets"), "source": "hand"}]
            elif name == "remove":
                self.points = [p for i, p in enumerate(self.points) if i != a["n"]]
            elif name == "edges":
                self.use_edges = bool(a["on"])
            else:
                return None
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + ".tmp")
                tmp.write_text(json.dumps({"sheet": self.sheet, "use_street_edges": self.use_edges,
                                           "points": self.points}, indent=1))
                tmp.replace(self.path)
            except OSError:
                self.points, self.use_edges = before
                raise
            self.fit()
            return self.state()

    def state(self):
        s = {"points": self.points, "edges": self.use_edges, "problem": self.problem,
             "crossings": self.osm.crossings, "streets": [], "buildings": [], "middles": []}
        if self.now:
            back, r = invert(self.now["matrix"]), self.result()
            box = lambda q: (q.max(0) > 0).all() and (q.min(0) < self.size).all()
            line = lambda v: [q.round(1).tolist() for q in (apply(back, g) for g in v) if box(q)]
            s |= {"streets": line(g for _, g in self.osm.streets),
                  "buildings": line(self.osm.buildings),
                  "middles": [r[1].round(1).tolist() for r in self.now["rows"]],
                  "points": r["control_points"][:len(self.points)],
                  "crossings": [c | {"px": apply(back, self.osm.to_ft(c["lonlat"])).round(1).tolist()}
                                for c in self.osm.crossings],
                  "model": r["model"], "rms": r["rms_ft"], "scale": r["px_per_ft"],
                  "used": r["streets"], "check": r["check_against_todays_buildings"]}
        return s


def overlay(rgb, geo, path):
    """The sheet with today's streets (magenta) and buildings (red) drawn on it."""
    f = 0.4
    im = cv2.resize(rgb, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    back = invert(geo.now["matrix"])
    for lines, color, wide in ((geo.osm.buildings, (200, 0, 0), 3),
                               ([g for _, g in geo.osm.streets], (200, 0, 150), 5)):
        for g in lines:
            cv2.polylines(im, [(apply(back, g) * f).astype(np.int32)], False, color, wide, cv2.LINE_AA)
    for r in geo.now["rows"]:
        cv2.circle(im, tuple(int(v * f) for v in r[1]), 6, (0, 90, 220), -1, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), im[..., ::-1])


def serve(geo, rgb, port):
    sheet = jpg(cv2.resize(rgb, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    page = Path(__file__).with_name("georef.html").read_text().replace(
        "__SIZE__", json.dumps(geo.size)).encode()

    def get(path, query):
        if path == "/":
            return page, "text/html; charset=utf-8"
        if path == "/sheet.jpg":
            return sheet, "image/jpeg"
        if path == "/state":
            with geo.lock:
                return (geo.state(),)

    return make_server(port, get, geo.do)
