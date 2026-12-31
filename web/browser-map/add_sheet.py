#!/usr/bin/env python3
"""Add a sheet to the browser map, or refresh one that is there.

  python3 add_sheet.py export.geojson --tif scan.tif --label 36 [--link URL] [--note TEXT]
  python3 add_sheet.py export.geojson          # new readings for a sheet already on the map

Writes into site/: sheets.json, today.json and one folder per sheet. Needs numpy and Pillow.
"""
import argparse, json, math, re, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from streets import add_area

Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument("geojson", type=Path)
ap.add_argument("--tif", type=Path)
ap.add_argument("--label", help="sheet number as printed, such as 36")
ap.add_argument("--link", help="page about the scan")
ap.add_argument("--note", help="what is known about this sheet's errors")
ap.add_argument("--site", type=Path, default=Path(__file__).resolve().parent / "site")
ap.add_argument("--full-size", help="WIDTHxHEIGHT of the original, when --tif is a smaller copy")
ap.add_argument("--list", default="sheets.json", help="which year's list the sheet goes in, such as sheets-1905.json")
ap.add_argument("--inset", help="JSON polygon in sheet pixels: a second map in one corner. A label ending in b keeps only it, others leave it out")
ap.add_argument("--no-streets", action="store_true", help="don't fetch OpenStreetMap (tests)")
a = ap.parse_args()
site = a.site
site.mkdir(parents=True, exist_ok=True)

def load(name, empty):
    p = site / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else empty

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

raw = a.geojson.read_bytes()
feats = json.loads(raw)["features"]
names = {f["properties"]["sheet"] for f in feats}
if len(names) != 1:
    sys.exit(f"Expected one sheet in the export, found {sorted(names)}")
name = names.pop()
key = re.sub(r"[^A-Za-z0-9_-]", "_", Path(name).stem)
sheets = load(a.list, [])
old = next((s for s in sheets if s.get("key") == key), None)
if not old and not (a.tif and a.label):
    sys.exit(f"{name} is not on the map yet: give --tif and --label")

# ---- where the sheet lies, worked out from each building's pixel box and its map outline
def rings(g):
    return [r for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]) for r in p]
P = [np.array([xy for r in rings(f["geometry"]) for xy in r], float) for f in feats]
box = np.array([[f["properties"][k] for k in ("px_left", "px_top", "px_right", "px_bottom")] for f in feats], float)
o = np.mean([p.mean(0) for p in P], 0)
cos = math.cos(math.radians(o[1]))
unit = np.array([1e5 * cos, 1e5])                    # near enough meters, so a rotation is a rotation
Q = [np.c_[(p - o) * unit, np.ones(len(p))] for p in P]
mid = np.array([q[:, :2].mean(0) for q in Q]); pmid = (box[:, :2] + box[:, 2:]) / 2
scale = math.sqrt(((pmid - pmid.mean(0)) ** 2).sum() / ((mid - mid.mean(0)) ** 2).sum())

def fit(A, n):
    for _ in range(n):
        new, err = [], []
        for k in (0, 1):
            X, y = [], []
            for q, b in zip(Q, box):
                r = q @ A[:, k]
                X += [q[r.argmin()], q[r.argmax()]]; y += [b[k], b[k + 2]]
            X, y = np.array(X), np.array(y)
            c = np.linalg.lstsq(X, y, rcond=None)[0]
            new.append(c); err.append(np.abs(X @ c - y))
        A = np.c_[tuple(new)]
    return A, float(np.concatenate(err).max())

def start(deg):
    c, s = math.cos(math.radians(deg)) * scale, math.sin(math.radians(deg)) * scale
    M = np.array([[c, s], [s, -c]])                  # pixels go down, latitude goes up
    return np.vstack([M, pmid.mean(0) - mid.mean(0) @ M])
if len(feats) < 2:
    sys.exit("Too few buildings to work out where the sheet lies")
A, err = min((fit(start(d), 8) for d in range(0, 360, 30)), key=lambda r: r[1])
A, err = fit(A, 12)
if err > 1.5:                                        # the export rounds boxes to whole pixels
    sys.exit(f"The outlines and pixel boxes disagree by {err:.1f} px; is this a stage 5 export?")
to_px = lambda ll: (np.asarray(ll, float) - o) * unit @ A[:2] + A[2]
to_ll = lambda px: (np.asarray(px, float) - A[2]) @ np.linalg.inv(A[:2]) / unit + o

out = site / key
out.mkdir(exist_ok=True)
if a.tif:
    im = Image.open(a.tif).convert("RGB")
    w0, h0 = map(int, a.full_size.split("x")) if a.full_size else im.size
    if abs(w0 / im.width - h0 / im.height) > .01:
        sys.exit("The scan and --full-size have different shapes")
    if box[:, 2].max() > w0 + 1 or box[:, 3].max() > h0 + 1:
        sys.exit("The buildings run past the edge of this scan: wrong TIFF?")
    c = to_ll([(0, 0), (w0, 0), (w0, h0), (0, h0)])
    lo, hi = c.min(0), c.max(0)
    w = 4300; h = round(w * (hi[1] - lo[1]) / ((hi[0] - lo[0]) * cos))
    step = (hi - lo) / [w, h]
    t = to_px([lo[0], hi[1]]); dx = to_px([lo[0] + step[0], hi[1]]) - t; dy = to_px([lo[0], hi[1] - step[1]]) - t
    if min(im.size) > 5000:
        im = im.reduce(2)
    kx, ky = w0 / im.width, h0 / im.height
    im = im.convert("RGBA")
    if a.inset:
        mask = Image.new("L", im.size)
        ImageDraw.Draw(mask).polygon([(x / kx, y / ky) for x, y in json.loads(a.inset)], fill=255)
        im.putalpha(mask if a.label.endswith("b") else ImageOps.invert(mask))
    north = im.transform((w, h), Image.AFFINE,
        [dx[0] / kx, dy[0] / kx, t[0] / kx, dx[1] / ky, dy[1] / ky, t[1] / ky], Image.BICUBIC, fillcolor=(0, 0, 0, 0))
    north.save(out / "scan.webp", quality=72, method=6)
    north.resize((1400, round(1400 * h / w)), Image.LANCZOS).save(out / "scan-small.webp", quality=72, method=6)
    north.resize((512, round(512 * h / w)), Image.LANCZOS).save(out / "scan-tiny.webp", quality=60, method=6)
    T = np.linalg.inv(np.array([[dx[0], dy[0]], [dx[1], dy[1]]])); s = -T @ t
    place = {"bounds": [[lo[1], lo[0]], [hi[1], hi[0]]], "toImage": [*T[0], s[0], *T[1], s[1]]}
else:                                                # the scan stays: it must still fit
    (s_, w_), (n_, e_) = old["bounds"]; T = np.array(old["toImage"]).reshape(2, 3)
    img = Image.open(out / "scan.webp").size
    want = (P[0] - [w_, n_]) / [e_ - w_, s_ - n_] * img
    got = np.c_[to_px(P[0]), np.ones(len(P[0]))] @ T.T
    if np.abs(want - got).max() > 2:
        sys.exit("This export places the sheet somewhere else than before: give --tif too")
    place = {}
(out / "buildings.json").write_bytes(raw)            # the export, unchanged

entry = {**(old or {"key": key, "sheet": name}), **place}
for k in ("label", "link", "note"):
    if getattr(a, k) is not None:
        entry[k] = getattr(a, k)
gone = [s for s in sheets if s.get("missing") and s["label"] != entry["label"]]   # sheets without a place stay listed, last
sheets = [s for s in sheets if s.get("key") not in (None, key)] + [entry]
sheets.sort(key=lambda s: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s["label"])][1:] or [0])
save(site / a.list, sheets + gone)

# ---- today's streets, buildings and water around the sheet, added to what is there
if a.tif and not a.no_streets:
    (s_, w_), (n_, e_) = entry["bounds"]
    today = load("today.json", {})
    add_area(today, w_ - .002, s_ - .0015, e_ + .002, n_ + .0015)
    save(site / "today.json", today)

print(f"{'Refreshed' if old else 'Added'} sheet {entry['label']} ({name}): {len(feats)} buildings, placed to within {err:.2f} px")
print("Sheets on the map:", ", ".join(s["label"] for s in sheets))
