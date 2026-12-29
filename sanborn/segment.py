"""Stage 1: sheet image -> building polygons + material, in pixel coordinates.

Idea: ink is a barrier. Connected areas of one fill color, bounded by ink, are
the pieces. Solid walls separate pieces; dashed lines have gaps, so they do not.
Then pieces that are not buildings of their own are merged into a neighbour:
letter holes and stairs, the triangles of a stable's X, and dashed porches.
"""
import cv2
import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon
from skimage.morphology import skeletonize


def to_lab(rgb):
    return cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)


def classify(rgb, cfg):
    """Return (material index per pixel, 0 = none; ink mask; names)."""
    p = cfg["segment"]
    names = list(cfg["materials"]) + list(cfg["ignored"])
    colors = [cfg["materials"][m]["rgb"] for m in cfg["materials"]]
    colors += list(cfg["ignored"].values())
    ref = to_lab(np.array([colors], np.uint8))[0]
    light = to_lab(cv2.GaussianBlur(rgb, (3, 3), 0))[..., 0]
    around = cv2.morphologyEx(light, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    ink = (light < p["ink_l_max"]) | (around - light > p["ink_contrast"])
    lab = to_lab(cv2.medianBlur(rgb, p["median_px"]))
    best = np.full(ink.shape, np.inf, np.float32)
    cls = np.zeros(ink.shape, np.uint8)
    for i, c in enumerate(ref, 1):
        d = np.hypot(lab[..., 1] - c[1], lab[..., 2] - c[2])
        closer = d < best
        best[closer], cls[closer] = d[closer], i
    cls[(best > p["max_color_dist"]) | ink] = 0
    return cls, ink, names


def find_pieces(cls, ink, n_mat, seal):
    k = np.ones((2 * seal + 1,) * 2, np.uint8)
    wall = cv2.dilate(ink.astype(np.uint8), k) > 0
    labels = np.zeros(cls.shape, np.int32)
    material = [0]
    for m in range(1, n_mat + 1):
        mask = ((cls == m) & ~wall).astype(np.uint8)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        keep = np.flatnonzero(stats[:, 4] >= 25)
        keep = keep[keep > 0]
        lut = np.zeros(n, np.int32)
        lut[keep] = np.arange(len(material), len(material) + len(keep))
        labels += lut[lab]
        material += [m] * len(keep)
    return labels, np.array(material)


def grow(labels, cls, paper_idx, reach=15):
    """Hand ink (text, walls) to the nearest piece. Ink closer to paper than to a
    fill is left out, apart from the 4 px that puts an edge mid-line."""
    fill = labels > 0
    n, comp, stats, _ = cv2.connectedComponentsWithStats(
        (cls == paper_idx).astype(np.uint8), connectivity=4)
    big = stats[:, 4] >= 400          # specks of paper color are dithering
    big[0] = False
    paper = big[comp]
    d_fill, idx = ndi.distance_transform_edt(~fill, return_indices=True)
    d_paper = cv2.distanceTransform((~paper).astype(np.uint8), cv2.DIST_L2, 5)
    sel = ~fill & ~paper & ((d_fill <= 4) | ((d_fill < d_paper) & (d_fill <= reach)))
    out = labels.copy()
    out[sel] = labels[idx[0][sel], idx[1][sel]]
    return out


def contacts(lab, n):
    """Pairs of touching labels -> number of shared boundary pixels."""
    pairs = {}
    for a, b in ((lab[:, :-1], lab[:, 1:]), (lab[:-1], lab[1:])):
        m = (a != b) & (a > 0) & (b > 0)
        lo, hi = np.minimum(a[m], b[m]).astype(np.int64), np.maximum(a[m], b[m])
        key, cnt = np.unique(lo * (n + 1) + hi, return_counts=True)
        for q, c in zip(key, cnt):
            t = (int(q // (n + 1)), int(q % (n + 1)))
            pairs[t] = pairs.get(t, 0) + int(c)
    return pairs


class Groups:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = a = self.p[self.p[a]]
        return a

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        if a and a != b:                # 0 is the background and stays a root
            self.p[a] = b


def neighbours(pairs):
    nb = {}
    for (a, b), c in pairs.items():
        nb.setdefault(a, {})[b] = c
        nb.setdefault(b, {})[a] = c
    return nb


def merge_x(lab, area, nb, groups, material, near=30):
    """An X splits a stable into triangles. Four triangle corners meet at its centre
    and their angles add up to a full turn, which no other line pattern does."""
    corners = []                      # x, y, angle, piece
    for i, s in enumerate(ndi.find_objects(lab), 1):
        if s is None or not 400 < area[i] < 80000:
            continue
        pts = cv2.findNonZero((lab[s] == i).astype(np.uint8))
        size, tri = cv2.minEnclosingTriangle(cv2.convexHull(pts))
        if tri is None or area[i] / max(size, 1) < 0.66:
            continue
        t = tri.reshape(3, 2)
        for k in range(3):
            u, v = t[(k + 1) % 3] - t[k], t[(k + 2) % 3] - t[k]
            cos = u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-6)
            corners.append((t[k][0] + s[1].start, t[k][1] + s[0].start,
                            np.degrees(np.arccos(np.clip(cos, -1, 1))), i))
    if not corners:
        return
    c = np.array(corners)
    for x, y, _, i in corners:
        i = int(i)
        hit = c[np.hypot(c[:, 0] - x, c[:, 1] - y) < near]
        hit = hit[[material[int(j)] == material[i] for j in hit[:, 3]]]
        who = {int(j) for j in hit[:, 3]}
        if 3 <= len(who) <= 5 and len(hit) == len(who) and hit[:, 2].sum() > 230:
            for j in who:
                groups.join(j, i)
            # a digit can spoil one triangle's shape: take the piece that touches
            # the centre and two of the others
            if hit[:, 2].sum() < 310:
                for j in set().union(*(nb.get(w, {}) for w in who)) - who:
                    r = 18
                    win = lab[max(int(y) - r, 0):int(y) + r, max(int(x) - r, 0):int(x) + r]
                    if material[j] == material[i] and (win == j).sum() > 40:
                        groups.join(j, i)


def on_line(mask, a, b):
    """Share of the straight line from a to b that lies on the mask."""
    n = max(int(np.hypot(*(b - a))), 2)
    xy = np.round(a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int)
    xy = np.clip(xy, 0, [mask.shape[1] - 1, mask.shape[0] - 1])
    return mask[xy[:, 1], xy[:, 0]].mean()


def strokes(ink, wide):
    """Straight pen strokes, each as its two ends. Crossings and small gaps do not end one."""
    found = cv2.HoughLinesP(skeletonize(ink).astype(np.uint8), 1, np.pi / 360, 20,
                            minLineLength=22, maxLineGap=6)
    if found is None:
        return np.zeros((0, 2, 2))
    out = found.reshape(-1, 2, 2).astype(float)
    for _ in range(4):                  # the longer pieces of round one point more truly
        left, out = sorted(out, key=lambda e: -np.hypot(*(e[1] - e[0]))), []
        while left:
            pts, more = left.pop(0), True
            while more:
                o = pts.mean(0)
                d = np.linalg.svd(pts - o)[2][0]
                t = (pts - o) @ d
                lo, hi, more, rest = t.min(), t.max(), False, []
                for e in left:
                    u, off = (e - o) @ d, np.abs((e - o) @ [-d[1], d[0]])
                    if off.max() < 7 and u.min() < hi + 30 and u.max() > lo - 30:
                        pts, more = np.vstack([pts, e]), True
                    else:
                        rest.append(e)
                left = rest
            ends = []
            for tip, way in ((o + d * lo, -d), (o + d * hi, d)):     # on to where the ink stops
                for _ in range(16):
                    x, y = np.round(tip + way).astype(int)
                    if not (0 <= x < ink.shape[1] and 0 <= y < ink.shape[0] and wide[y, x]):
                        break
                    tip = tip + way
                ends.append(tip)
            out.append(np.array(ends))
    return np.array(out)


def crosses(ink, least):
    """Corners (4 x 2) of the walled rectangles that have both diagonals drawn."""
    wide = cv2.dilate(ink.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    walls = cv2.dilate(ink.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    lines, out = [], []
    for a, b in strokes(ink, wide):
        size = np.hypot(*(b - a))
        if size >= least:
            lines.append((a, (b - a) / size, size))
    for i, (a, d, la) in enumerate(lines):
        for b, e, lb in lines[:i]:
            turn = d[0] * e[1] - d[1] * e[0]
            if abs(turn) < 0.26:                    # under 15 degrees apart
                continue
            g = b - a
            u, v = (g[0] * e[1] - g[1] * e[0]) / turn, (g[0] * d[1] - g[1] * d[0]) / turn
            arms = np.array([u, la - u, v, lb - v])
            if arms.min() < 0.15 * arms.max():      # they do not cross
                continue
            best = (0, None)
            # the halves are equal, but a stroke can run into a wall or fade out early
            for h in np.arange(0.94 * np.sort(arms)[1], 1.03 * arms.max(), 4):
                quad = a + d * u + h * np.array([d, e, -d, -e])
                side = np.hypot(*(quad - np.roll(quad, 1, 0)).T).min()
                if 2 * h < least or side < 35 or min(
                        on_line(wide, quad[k], quad[k + 2]) for k in (0, 1)) < 0.88:
                    continue
                got = sorted(on_line(walls, quad[k], quad[(k + 1) % 4]) for k in range(4))
                # one side may be dashed; two may be faint where both strokes end at the corners
                ends = 0.75 if arms.min() > 0.9 * arms.max() and 2 * h > 3 * least else 0.88
                if got[1] > ends and got[0] > 0.5 and sum(got) > best[0]:
                    best = (sum(got), quad)
            if best[1] is not None:
                out.append(best[1])
    return out


def merge_crossed(lab, ink, groups, material, p):
    """One X marks one stable, also when walls or a second X run through it."""
    k = np.ones((3, 3), np.uint8)
    blobs = cv2.connectedComponents(cv2.dilate((lab > 0).astype(np.uint8), k))[1]
    for b, s in enumerate(ndi.find_objects(blobs), 1):
        here = blobs[s] == b
        if here.sum() < 2000 or len(np.unique(lab[s][here])) < 4:
            continue
        for quad in crosses(ink[s] & here, p["x_min_px"]):
            m = np.zeros(here.shape, np.uint8)
            cv2.fillConvexPoly(m, np.round(cv2.convexHull(quad.astype(np.float32))).astype(np.int32), 1)
            inside = np.bincount(lab[s][m > 0], minlength=len(material))
            whole = np.bincount(lab[s].ravel(), minlength=len(material))
            inside[0] = 0
            if inside.sum() < 0.8 * m.sum():
                continue
            main = material[inside.argmax()]
            who = [i for i in np.flatnonzero(inside) if material[i] == main and
                   (inside[i] > 0.6 * whole[i] or inside[i] > 0.12 * m.sum())]
            for i in who[1:]:
                groups.join(int(i), int(who[0]))


def straight_walls(ink, length):
    """Ink that is part of a straight solid stroke at least this long. Lettering is not."""
    ink, out = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3))), 0
    r = length // 2
    for t in np.arange(0, 180, 7.5):
        k = np.zeros((2 * r + 1,) * 2, np.uint8)
        d = r * np.array([np.cos(np.radians(t)), np.sin(np.radians(t))])
        a, b = np.round(r - d).astype(int), np.round(r + d).astype(int)
        cv2.line(k, tuple(map(int, a)), tuple(map(int, b)), 1)
        out = out | cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)
    return out > 0


def merge_lettering(lab, ink, n, groups, material, p):
    """Lettering that runs from wall to wall is no wall: join what it cuts apart."""
    boxes = ndi.find_objects(lab, n)
    for (a, b), c in contacts(lab, n).items():
        if material[a] != material[b] or c < p["letter_min_px"]:
            continue
        s = tuple(slice(max(min(u.start, v.start) - 5, 0), max(u.stop, v.stop) + 5)
                  for u, v in zip(boxes[a - 1], boxes[b - 1]))
        k = np.ones((3, 3), np.uint8)
        A, B = ((lab[s] == i).astype(np.uint8) for i in (a, b))
        edge = (cv2.dilate(A, k) & B) > 0
        ys, xs = np.nonzero(edge)
        t = p["wall_min_px"]
        t = tuple(slice(max(v.min() - t, 0), v.max() + t) for v in (ys, xs))
        # a wall runs on: ask for longer strokes where the pieces meet along more
        least = min(max(np.ptp(xs), np.ptp(ys)) / 2, 62)
        wall = cv2.dilate(straight_walls(ink[s][t], int(max(least, p["wall_min_px"]))).astype(np.uint8),
                          np.ones((5, 5), np.uint8)) > 0
        if wall[edge[t]].mean() < p["wall_min_share"]:
            groups.join(a, b)


def outer_ink(mask, ink, others):
    """Share of a piece's outward-facing edge that has ink on it."""
    k = np.ones((3, 3), np.uint8)
    edge = (cv2.dilate(mask.astype(np.uint8), k) > 0) & ~mask
    edge &= cv2.dilate(others.astype(np.uint8), k, iterations=6) == 0
    if edge.sum() < 20:
        return 1.0
    near = cv2.dilate(ink.astype(np.uint8), k, iterations=3) > 0
    return float(near[edge].mean())


def enclosed(mask, outside):
    k = np.ones((3, 3), np.uint8)
    return not (cv2.dilate(mask.astype(np.uint8), k, iterations=3) & outside).any()


def width_of(mask):
    return 2 * cv2.distanceTransform(np.pad(mask, 1).astype(np.uint8),
                                     cv2.DIST_L2, 5).max()


def relabel(lab, groups, n):
    lut = np.array([groups.find(i) for i in range(n + 1)], np.int32)
    return lut[lab]


def segment(rgb, cfg):
    p = cfg["segment"]
    cls, ink, names = classify(rgb, cfg)
    n_mat = len(cfg["materials"])
    raw, material = find_pieces(cls, ink, n_mat, p["seal_px"])
    n = len(material) - 1
    lab = grow(raw, cls, names.index("paper") + 1)

    # 1. stable X
    area = np.bincount(lab.ravel(), minlength=n + 1)
    groups = Groups(n + 1)
    merge_x(lab, area, neighbours(contacts(lab, n)), groups, material)
    merge_crossed(lab, ink, groups, material, p)
    lab = relabel(lab, groups, n)

    # 2. letter holes, stair treads: smallest first, into the neighbour touched most
    for _ in range(4):
        area = np.bincount(lab.ravel(), minlength=n + 1)
        nb = neighbours(contacts(lab, n))
        groups = Groups(n + 1)
        for i, s in enumerate(ndi.find_objects(lab, n), 1):
            if s is None or not nb.get(i):
                continue
            tiny = area[i] < p["min_region_px"]
            width = width_of(lab[s] == i) if area[i] < 40000 else np.inf
            sliver = width < p["sliver_px"]
            t = tuple(slice(max(q.start - 4, 0), q.stop + 4) for q in s)
            if width < p["fringe_px"] and not enclosed(lab[t] == i, lab[t] == 0):
                groups.join(i, 0)               # paint that ran over the outline
                continue
            if not (tiny or sliver):
                continue
            # larger neighbours only, so material always comes from the bigger part
            big = {j: c for j, c in nb[i].items() if area[j] > area[i]}
            same = {j: c for j, c in big.items() if material[j] == material[i]}
            if tiny or same or not divided(lab[s], i, ink[s]):
                pick = same or big
                if pick:
                    groups.join(i, max(pick, key=pick.get))
        new = relabel(lab, groups, n)
        for g in {groups.find(i) for i in range(1, n + 1)}:
            mem = [i for i in range(1, n + 1) if groups.find(i) == g] if area[g] else []
            if len(mem) > 1:
                material[g] = material[max(mem, key=lambda j: area[j])]
        if (new == lab).all():
            break
        lab = new

    groups = Groups(n + 1)
    merge_lettering(lab, ink, n, groups, material, p)
    lab = relabel(lab, groups, n)

    # 3. dashed porches join a neighbour; color without an outline is a stain
    area = np.bincount(lab.ravel(), minlength=n + 1)
    nb = neighbours(contacts(lab, n))
    groups = Groups(n + 1)
    for i, s in enumerate(ndi.find_objects(lab, n), 1):
        if s is None:
            continue
        s = tuple(slice(max(q.start - 12, 0), q.stop + 12) for q in s)
        m = lab[s] == i
        cover = outer_ink(m, ink[s], (lab[s] > 0) & ~m)
        around = nb.get(i, {})
        if ink[s][cv2.dilate(m.astype(np.uint8), np.ones((15, 15))) > 0].mean() \
                < p["stain_max_ink"]:
            groups.join(i, 0)
        elif len(around) == 1 and area[i] < 6000 and enclosed(m, lab[s] == 0):
            groups.join(i, next(iter(around)))      # inside of a large letter
        elif cover < p["porch_max_ink"] and width_of(m) <= p["porch_max_width_px"]:
            same = {j: c for j, c in nb.get(i, {}).items()
                    if material[j] == material[i] and area[j] > area[i]}
            if same:
                groups.join(i, max(same, key=same.get))
    lab = relabel(lab, groups, n)

    return polygons(lab, material, names, cls, p)


def divided(lab, i, ink):
    """Is there an ink line between piece i and its neighbours?"""
    k = np.ones((3, 3), np.uint8)
    edge = (cv2.dilate((lab == i).astype(np.uint8), k) > 0) & (lab > 0) & (lab != i)
    return edge.sum() == 0 or ink[edge].mean() > 0.5


def polygons(lab, material, names, cls, p):
    out = []
    for i, s in enumerate(ndi.find_objects(lab), 1):
        if s is None:
            continue
        m = ndi.binary_fill_holes(np.pad(lab[s] == i, 5)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        parts = []
        for c in cs:
            c = cv2.approxPolyDP(c, p["simplify_px"], True).reshape(-1, 2) - 5
            if len(c) >= 3:
                g = Polygon(c + [s[1].start, s[0].start]).buffer(0)
                parts += [q for q in getattr(g, "geoms", [g])
                          if q.area >= p["min_region_px"]]
        votes = cls[s][lab[s] == i]
        colored = votes[votes > 0]
        k = material[i]
        for poly in parts:
            out.append({"polygon": poly, "material": names[k - 1],
                        "confidence": round(float((colored == k).mean()), 3)})
    out.sort(key=lambda b: (b["polygon"].bounds[1], b["polygon"].bounds[0]))
    return out
