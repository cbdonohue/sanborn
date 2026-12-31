"""Placing many sheets without anybody setting points.

Each sheet starts from mapsnap's rough placement. The street-edge fit from georef.py then
runs with two brakes: the scale may not leave the range known from finished sheets, and
every step is tied weakly to the one before, so a sheet with few streets cannot run away.
A sheet that fails, or that lands on top of its neighbors, is also tried one or two blocks over.
"""
import copy
import math

import numpy as np
from shapely import STRtree, affinity
from shapely.geometry import LineString, Point, Polygon

from . import georef as G

ORDINALS = dict(zip("first second third fourth fifth sixth seventh eighth ninth tenth".split(),
                    "1st 2nd 3rd 4th 5th 6th 7th 8th 9th 10th".split()))

ONE_WAY = "the streets measured all run the same way"


def plain(name):
    """'FIRST AVENUE' and '1st Avenue' are the same street."""
    words = name.casefold().replace(".", "").split()
    return " ".join([ORDINALS.get(words[0], words[0]), *words[1:]]) if words else ""


def matched_streets(labels, osm):
    want = {plain(v) for v in labels}
    return sorted({n for n, _ in osm.streets if plain(n) in want})


def rescale(m, at, scale):
    """The same placement around the sheet point `at`, with `scale` px per foot."""
    k = np.mean(G.shape_of(m)[:2]) / scale
    out = m.copy()
    out[:, :2] *= k
    out[:, 2] = G.apply(m, at) - out[:, :2] @ at
    return out


class TownEdges(G.Edges):
    """Street edges for a sheet nobody has looked at. Railroads and pipes cut its open area
    into pieces, so each street is measured in its own piece, and the avenues that widen
    toward the ocean may change width evenly."""

    def masks_for(self, spots):
        by = {}
        for v in spots:
            by.setdefault(v[0], []).append(v[1].astype(int))
        out = {n: self.street_mask(xy) for n, xy in by.items()}
        return {n: k for n, k in out.items() if k is not None}

    def steady(self, rows):
        tight, best = self.cfg["same_width_ft"], super().steady(rows)
        if len(rows) < 12:
            return best
        at, wide = np.array([r[2] for r in rows]), np.array([r[4] for r in rows])
        along = (at - at.mean(0)) @ np.mean([r[3] * np.sign(r[3] @ rows[0][3]) for r in rows], axis=0)
        rng = np.random.default_rng(0)
        for _ in range(60):
            i, j = rng.choice(len(rows), 2, replace=False)
            if abs(along[i] - along[j]) < 100:
                continue
            k = (wide[i] - wide[j]) / (along[i] - along[j])
            if abs(k) > 0.35:
                continue
            ok = abs(wide - wide[i] - k * (along - along[i])) < tight
            if ok.sum() > 1.3 * len(best):        # only when one width clearly does not do
                best = [r for r, v in zip(rows, ok) if v]
        return best


def midlines(osm, reach=170):
    """The avenues near the ocean are mapped today as two one-way roads. The 1890 street
    is the space around both, so each is replaced by the line halfway between them."""
    by = {}
    for name, line in osm.streets:
        by.setdefault(name, []).append(line)
    out = []
    for name, lines in by.items():
        for n, line in enumerate(lines):
            for a, b in zip(line, line[1:]):
                size = np.hypot(*(b - a))
                if size < 1:
                    continue
                d, k = (b - a) / size, max(int(size // 40), 1)
                pts, side = [a + (b - a) * t for t in np.linspace(0, 1, k + 1)], np.array([-d[1], d[0]])
                moved = []
                for p in pts:
                    gap = None
                    ray = LineString([p - side * reach, p + side * reach])
                    for other in lines[:n] + lines[n + 1:]:
                        for u, v in zip(other, other[1:]):
                            w = np.hypot(*(v - u))
                            if w < 1 or abs((v - u) @ d) / w < 0.9:
                                continue
                            x = ray.intersection(LineString([u, v]))
                            if x.geom_type == "Point":
                                g = (np.array(x.coords[0]) - p) @ side
                                if abs(g) > 15 and (gap is None or abs(g) < abs(gap)):
                                    gap = g
                    moved.append((p + side * (gap or 0) / 2, gap is not None))
                for (p, one), (q, two) in zip(moved, moved[1:]):
                    if one == two:                 # skip the bend where one road becomes two
                        out.append((name, np.array([p, q])))
    new = copy.copy(osm)
    new.streets = out
    return new


def fit(edges, osm, cfg, start, names, size):
    """Street-edge fit from a rough start. Returns (matrix, rows, model)."""
    lim, want = cfg["scale_within"], cfg["px_per_ft"]
    corners = np.array([[0, 0], [size[0], 0], list(size), [0, size[1]]], float)
    m, model = start, "start only"
    for affine in (False, True):
        best = m
        for _ in range(25):
            rows = edges.measure(m, osm, names)
            if len(rows) < 20 or (affine and len({r[0] for r in rows}) < 4):
                break
            tie = [(c, G.apply(m, c), d, cfg["tie_weight"]) for c in corners for d in ((1, 0), (0, 1))]
            new = G.solve([(r[1], r[2], (-r[3][1], r[3][0]), 1) for r in rows] + tie, affine)
            a, b, _ = G.shape_of(new)
            if affine and (max(a, b) / min(a, b) - 1 > cfg["max_stretch"]
                           or max(abs(v / want - 1) for v in (a, b)) > lim):
                m = best
                break
            if not affine and abs(a / want - 1) > lim:
                new = rescale(new, np.mean([r[1] for r in rows], axis=0),
                              want * (1 + math.copysign(lim, a - want)))
            moved, m = np.abs(G.apply(new, corners) - G.apply(m, corners)).max(), new
            if moved < 0.3:
                break
        if m is best:
            break
        model = "affine" if affine else "similarity"
    return m, edges.measure(m, osm, names), model


def drawn_twice(a, b):
    """Positions in `a` of buildings that another sheet shows in the same spot."""
    if not a or not b:
        return []
    tree = STRtree(b)
    return [n for n, p in enumerate(a) if any(
        p.intersection(b[i]).area > 0.4 * p.union(b[i]).area for i in tree.query(p))]


def names_in_place(m, osm, labels, near):
    """Streets whose printed name, as mapsnap read it, lies on today's street of that name."""
    out = set()
    for text, x, y in labels:
        at = Point(G.apply(m, [x, y]))
        for n, line in osm.streets:
            if text and plain(n).split()[0] == plain(text).split()[0] and \
                    LineString(line).distance(at) < near:
                out.add(n)
    return out


def grade(m, rows, cfg, osm=None, labels=()):
    """What the placement rests on, and why it fails, if it does. A street counts when its
    edges were measured or its printed name lies on it; two that cross must be measured."""
    a, b, bearing = (float(v) for v in G.shape_of(m))
    off = G.offsets(m, rows) if rows else np.array([])
    streets = sorted({r[0] for r in rows})
    d = np.array([r[3] for r in rows]) if rows else np.zeros((0, 2))
    crossing = len(rows) > 0 and abs(d[:, 0] * d[:, None, 1] - d[:, 1] * d[:, None, 0]).max() > 0.4
    rms = float(np.sqrt((off ** 2).mean())) if rows else None
    why = []
    named = sorted(names_in_place(m, osm, labels, cfg["label_ft"]) - set(streets)) if osm else []
    if len(streets) + len(named) < cfg["min_streets"]:
        why.append(f"only {len(streets) + len(named)} streets match")
    if not crossing:
        why.append(ONE_WAY)
    if rms is not None and rms > cfg["max_rms_ft"]:
        why.append(f"streets are {rms:.1f} ft off on average")
    if max(abs(v / cfg["px_per_ft"] - 1) for v in (a, b)) > cfg["scale_within"] + 1e-6:
        why.append(f"the scale is off ({a:.2f} and {b:.2f} px per ft)")
    return {"streets": {n: sum(r[0] == n for r in rows) for n in streets}, "names_in_place": named, "samples": len(rows),
            "rms_ft": None if rms is None else round(rms, 2), "px_per_ft": [round(a, 3), round(b, 3)],
            "bearing": round(bearing, 2), "problems": why}


def seen_streets(m, osm, size, edge=200, feet=100):
    """Every named street that runs at least `feet` across the sheet at this placement."""
    back, seen = G.invert(m), {}
    for name, line in osm.streets:
        for a, b in zip(line, line[1:]):
            long = np.hypot(*(b - a))
            p = G.apply(back, a + (b - a) * ((np.arange(8) + 0.5) / 8)[:, None])
            inside = ((p > edge) & (p < np.array(size) - edge)).all(1).mean()
            seen[name] = seen.get(name, 0) + inside * long
    return {n for n, v in seen.items() if v >= feet}


def ground(rings, m):
    """The buildings of a sheet as shapes in feet."""
    out = [Polygon(G.apply(m, r)).buffer(0) for r in rings if len(r) > 3]
    return [p for p in out if p.area > 0]


def overlap(shapes, others):
    """Share of a sheet's building area that lies on other sheets' buildings. A building
    drawn on both sheets does not count: there the two outlines nearly match."""
    if not shapes or not others:
        return 0.0
    tree, hit = STRtree(others), 0
    for p in shapes:
        for i in tree.query(p):
            both = p.intersection(others[i]).area
            if both < 0.5 * (p.area + others[i].area - both):
                hit += both
    return hit / sum(p.area for p in shapes)


def twins(a, b, near=40):
    """Buildings drawn on both of two sheets: how far apart they land, in feet. Independent
    of the streets, so it shows how well neighboring sheets agree."""
    if not a or not b:
        return []
    tree, out = STRtree(b), []
    for p in a:
        for i in tree.query(p.buffer(near)):
            q = b[i]
            d = np.subtract(q.centroid.coords[0], p.centroid.coords[0])
            moved = affinity.translate(p, *d)
            if np.hypot(*d) < near and p.area > 300 and \
                    moved.intersection(q).area > 0.8 * moved.union(q).area:
                out.append(float(np.hypot(*d)))
    return out


def turned(m, at, deg):
    """The placement turned about the sheet point `at`."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    out = np.array([[c, -s], [s, c]]) @ m
    out[:, 2] += G.apply(m, at) - G.apply(out, at)
    return out


def support(g):
    return len(g["streets"]) + len(g["names_in_place"])


def score(g):
    return len(g["problems"]), -len(g["streets"]), -support(g), g["rms_ft"] or 99


def best_fit(edges, osm, cfg, start, names, size, labels=()):
    """fit_once, and with the start turned a little if that fails."""
    best = None
    for deg in (0, -2, 2, -3.5, 3.5):
        got = fit_once(edges, osm, cfg, turned(start, np.array(size) / 2, deg), names, size, labels)
        if got and (best is None or score(got["grade"]) < score(best["grade"])):
            best = got
        if best and not best["grade"]["problems"]:
            break
    return best


def fit_once(edges, osm, cfg, start, names, size, labels):
    """Fits with the streets mapsnap recognized and with every street on the sheet, leaving out
    a street that pulls the wrong way, and keeps the better result."""
    best = None
    for use in (set(names), seen_streets(start, osm, size) | set(names)):
        while use:
            m, rows, model = fit(edges, osm, cfg, start, use, size)
            g = grade(m, rows, cfg, osm, labels)
            if best is None or score(g) < score(best["grade"]):
                best = {"matrix": m, "rows": rows, "model": model, "grade": g}
            if not g["problems"] or len(g["streets"]) < 3:
                break
            off = G.offsets(m, rows)
            use.discard(max(g["streets"], key=lambda n: np.mean(
                [abs(o) for o, r in zip(off, rows) if r[0] == n])))
    return best


def shifts(osm, m, size, reach):
    """Moves that put one street crossing on another, nearest first."""
    mid = G.apply(m, np.array(size) / 2)
    at = np.array([osm.to_ft(c["lonlat"]) for c in osm.crossings])
    d = at - at[np.hypot(*(at - mid).T).argmin()]
    far = np.hypot(*d.T)
    out = []
    for v in d[(far > 150) & (far < reach)][np.argsort(far[(far > 150) & (far < reach)])]:
        if all(np.hypot(*(v - w)) > 60 for w in out):
            out.append(v)
    return out


def crowded(name, placed, shapes, cfg):
    """How much of this sheet lies on other sheets' buildings, and which sheet most."""
    worst = max(((overlap(shapes[name], shapes[o]), o) for o in placed if o != name), default=(0, None))
    return worst if worst[0] > cfg["max_overlap"] else (0.0, None)


def settle(sheets, osm, cfg, log=print, fixed=None):
    """sheets: {name: {edges, start, names, labels, rings, size}}. Fits each one, then moves a sheet
    that lies on a neighbor by a block or two if that clears it. `fixed` holds the buildings,
    in feet, of finished sheets, which never move. Returns {name: best}."""
    done, shapes = {}, dict(fixed or {})
    for n, s in sheets.items():
        done[n] = best_fit(s["edges"], osm, cfg, s["start"], s["names"], s["size"], s["labels"])
        shapes[n] = ground(s["rings"], done[n]["matrix"])
        log(n, done[n]["model"], done[n]["grade"])

    def good():
        return [n for n in done if not done[n]["grade"]["problems"]] + list(fixed or {})

    for _ in range(3):
        clash = {v for n in good() for v in (n, crowded(n, good(), shapes, cfg)[1])
                 if crowded(n, good(), shapes, cfg)[0]}
        options = []
        for n in clash & set(done):
            s, others = sheets[n], [o for o in good() if o != n]
            for v in shifts(osm, done[n]["matrix"], s["size"], cfg["shift_ft"]):
                start = done[n]["matrix"] + np.c_[np.zeros((2, 2)), v]
                got = fit_once(s["edges"], osm, cfg, start, set(), s["size"], s["labels"])
                if got is None or got["grade"]["problems"]:
                    continue
                there = ground(s["rings"], got["matrix"])
                if support(got["grade"]) > support(done[n]["grade"]) and \
                        max(overlap(there, shapes[o]) for o in others) <= cfg["max_overlap"]:
                    # move the sheet whose streets and names fit better, or lose least, elsewhere
                    options.append((support(done[n]["grade"]) - support(got["grade"]), round(np.hypot(*v) / 100), n, got, there))
        if not options:
            break
        _, _, n, got, there = min(options, key=lambda o: o[:3])
        log(n, "moved", got["grade"])
        done[n], shapes[n] = got | {"moved": True}, there
    for n in list(done):
        share, other = crowded(n, good(), shapes, cfg)
        if share:
            done[n]["grade"]["problems"].append(f"{share:.0%} of it lies on sheet {other}")
    return done
