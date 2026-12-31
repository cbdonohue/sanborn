"""The hands-off run: every sheet of a volume, from scan to map data.

Free part: fetch, trace, place, count and price. Paid part, only with --yes and --max-cost:
a self-test on the finished sheets, the first reading, further looks at doubtful values.
Every step keeps its result on disk, so the same command goes on where the last one stopped.
"""
import copy
import csv
import hashlib
import io
import json
import os
import subprocess
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import shapely
import yaml
from PIL import Image, ImageDraw, ImageOps

from . import autoplace, batch, cli, export, georef, numbers, read, review

TOWN = Path("config/town.yaml")
OUT = Path("data/town")       # run() points these two at the volume it was given


class Town:
    def __init__(self, only=None):
        self.cfg = yaml.safe_load(TOWN.read_text())
        self.index = numbers.Index(yaml.safe_load(Path(self.cfg["index"]).read_text()))
        done = {str(n) for n in self.cfg["finished"]}
        self.scans = {str(k): v for k, v in self.cfg["scans"].items()}
        self.insets = {str(k): v for k, v in self.cfg.get("insets", {}).items()}
        for n in self.insets:                 # a second map in a corner is a sheet of its own: 20b
            self.scans[n + "b"] = self.scans[n]
        self.finished = sorted(done)
        self.sheets = [n for n in self.scans if n not in done and (not only or n in only)]
        OUT.mkdir(parents=True, exist_ok=True)

    def stem(self, n):
        return f"{self.cfg['volume']}_s{n}"

    def scan(self, n):
        return Path("data/raw") / f"{self.stem(n)}.tif"

    def osm(self):
        geo = yaml.safe_load(Path("config/georef.yaml").read_text())
        return georef.load_osm("data/osm/town.osm", self.cfg["area"], geo["osm_url"])


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- fetch

def fetch(town, n):
    """The full scan, in tiles, from the public image service."""
    path = town.scan(n)
    base, w, h = town.scans[n]
    if path.exists():
        with Image.open(path) as im:
            if im.size != (w, h):
                raise SystemExit(f"{path} is {im.size}, but the image service says {(w, h)}.")
        return False
    c = town.cfg["fetch"]
    t, full = c["tile_px"], Image.new("RGB", (w, h))

    def tile(at):
        x, y = at
        size = min(t, w - x), min(t, h - y)
        url = f"{base}/{x},{y},{size[0]},{size[1]}/full/0/default.png"
        for k in range(c["tries"]):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "sanborn-tool/0.1"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    im = Image.open(io.BytesIO(r.read())).convert("RGB")
                if im.size == size:
                    return at, im
            except OSError:
                pass
            time.sleep(5 * 4 ** k)
        raise SystemExit(f"Could not fetch part of sheet {n}. Run the same command again later.")
    with ThreadPoolExecutor(c["at_once"]) as pool:
        for at, im in pool.map(tile, [(x, y) for x in range(0, w, t) for y in range(0, h, t)]):
            full.paste(im, at)
    full = split_inset(town, n, full)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    full.save(tmp, "TIFF", compression="tiff_deflate")
    os.replace(tmp, path)
    return True


def split_inset(town, n, im):
    """A sheet with a second map in one corner, with one of the two painted over. Pixels keep
    their place, so both halves still point into the same scan."""
    poly = town.insets.get(n.rstrip("b"))
    if not poly:
        return im
    corner = Image.new("L", im.size)
    ImageDraw.Draw(corner).polygon([tuple(p) for p in poly], fill=255)
    if n.endswith("b"):
        corner = ImageOps.invert(corner)
    im.paste((253, 245, 226), mask=corner)
    return im


# ---------------------------------------------------------------- place

def rough(town, n, repo):
    """mapsnap's placement of one sheet, kept on disk. A sheet it cannot place keeps an empty one."""
    dst = Path(f"data/mapsnap/{town.stem(n)}.json")
    if dst.exists() and "labels" in (got := json.loads(dst.read_text())):
        return got
    if not repo:
        raise SystemExit("The sheets have no rough placement yet. Add --mapsnap FOLDER.")
    osm, work = town.osm(), (Path("data/mapsnap/work") / town.stem(n)).resolve()
    work.mkdir(parents=True, exist_ok=True)
    small = cv2.resize(cli.load_rgb(town.scan(n)), None, fx=0.25, fy=0.25,
                       interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(work / "p1.jpg"), small[..., ::-1])
    (work / "area.osm").write_bytes(Path("data/osm/town.osm").read_bytes())
    for f in ("p1.boxes.json", "p1.streets.json", "p1.georef.json"):
        (work / f).unlink(missing_ok=True)
    why = None
    for args in (["osm-to-geojson", "area.osm", "--output", "centerlines.geojson"],
                 ["craft", "p1.jpg"], ["ocr", "--no-gpu", "p1.jpg"], ["georef", "p1.jpg"]):
        r = subprocess.run(["uv", "run", "-q", "--no-dev", "--project", str(Path(repo).resolve()),
                            "mapsnap", *args], cwd=work, capture_output=True, text=True)
        if r.returncode:
            why = f"mapsnap {args[0]} failed: {r.stderr.strip()[-300:]}"
            break
    out, words = work / "p1.georef.json", work / "p1.streets.json"
    if why and args[0] != "georef":           # broken setup, not a hard sheet: do not keep it
        raise SystemExit(why)
    geo = json.loads(out.read_text()) if out.exists() else {}
    got = georef.mapsnap_result(geo, 4, osm) if geo.get("corners") else {"source": "mapsnap"}
    got["labels"] = [[s["text"], *(np.mean(s["polygon"], 0) * 4).round(1).tolist()]
                     for s in json.loads(words.read_text())["streets"]
                     if s["confidence"] > 0.5 and len(s["text"]) > 2] if words.exists() else []
    got["matched"] = sorted({i[k] for i in geo.get("intersections", []) if i["inlier"]
                             for k in ("label_a", "label_b")})
    write(dst, json.dumps(got, indent=1))
    return got


def finished_shapes(town):
    """Buildings of the finished sheets, in feet."""
    osm, out = town.osm(), {}
    for n in town.finished:
        feats = json.loads(Path(f"data/finished/{town.stem(n)}.geojson").read_text())["features"]
        out[n] = [shapely.transform(g, osm.to_ft).buffer(0) for f in feats
                  for g in shapely.get_parts(shapely.geometry.shape(f["geometry"]))]
    return out


def place(town, repo, log=print):
    """Placements that pass go to data/georef/. The rest are listed with the reason."""
    fit = yaml.safe_load(Path("config/georef.yaml").read_text())["fit"] | town.cfg["place"]
    snaps = {n: rough(town, n, repo) for n in town.sheets if n not in map(str, town.cfg["unplaced"])}
    code = b"".join(Path(m.__file__).read_bytes() for m in (autoplace, georef))
    key = hashlib.sha256(code + json.dumps([fit, snaps, town.cfg.get("by_hand", []), [
        json.loads(Path(f"data/segment/{town.stem(n)}.json").read_text())["cache_key"]
        for n in snaps]]).encode()).hexdigest()[:16]
    kept = OUT / "placement.json"
    if kept.exists() and (old := json.loads(kept.read_text()))["key"] == key:
        return old["sheets"]
    osm = town.osm()
    lines, sheets, out = autoplace.midlines(osm), {}, {}
    for n in town.sheets:
        found = snaps.get(n, {})
        if "corners_px" not in found:
            out[n] = {"problems": ["six small maps on one sheet" if n not in snaps
                                   else "mapsnap could not place it"]}
            continue
        rgb = cli.load_rgb(town.scan(n))
        sheets[n] = {"edges": autoplace.TownEdges(rgb, fit), "size": rgb.shape[1::-1],
                     "start": georef.corners_matrix(found, osm), "labels": found["labels"],
                     "names": autoplace.matched_streets(found["matched"], osm),
                     "rings": [f["geometry"]["coordinates"][0] for f in traced(town, n)]}
    done = autoplace.settle(sheets, lines, fit, lambda *a: None, finished_shapes(town))
    for n, d in done.items():
        m, rows = d["matrix"], d["rows"]
        if n in map(str, town.cfg.get("by_hand", [])):   # keep the crossings picked by hand
            m, s = sheets[n]["start"], sheets[n]
            rows = autoplace.fit(s["edges"], lines, fit, m, set(s["names"]), s["size"])[1]
            g = autoplace.grade(m, rows, fit, lines, s["labels"])
            d = {"matrix": m, "rows": rows, "model": "similarity", "grade": g | {
                "problems": [p for p in g["problems"] if p != autoplace.ONE_WAY and "streets match" not in p]}}
        out[n] = d["grade"] | {"model": d["model"], "moved": d.get("moved", False)}
        path = Path(f"data/georef/{town.stem(n)}.json")
        if d["grade"]["problems"]:
            path.unlink(missing_ok=True)
        else:
            to_deg = np.c_[m[:, :2] / osm.per_deg[:, None], osm.to_lonlat(m[:, 2])]
            write(path, json.dumps({
                "sheet": town.scan(n).name, "crs": "EPSG:4326", "model": d["model"],
                "streets_from": "OpenStreetMap contributors, ODbL",
                "px_to_lonlat": to_deg.tolist(), "start": snaps[n].get("source", "mapsnap"),
                "px_per_ft": d["grade"]["px_per_ft"],
                "bearing_of_right_deg": d["grade"]["bearing"], "streets": d["grade"]["streets"],
                "rms_ft": d["grade"]["rms_ft"],
                "check_against_todays_buildings": georef.building_check(m, rows, osm)}, indent=1))
        g = type("Placed", (), {})()
        g.now, g.osm = d, osm
        georef.overlay(cli.load_rgb(town.scan(n)), g, Path(f"data/overlay/{town.stem(n)}_georef.png"))
        log(f"  sheet {n}: " + ("; ".join(out[n]["problems"]) or f"placed, {out[n]['rms_ft']} ft"))
    write(kept, json.dumps({"key": key, "sheets": out}, indent=1))
    return out


# ---------------------------------------------------------------- crops

def traced(town, n):
    return json.loads(Path(f"data/segment/{town.stem(n)}.json").read_text())["features"]


class Crops:
    """Crops on disk, named by what the answer is saved under."""

    def __init__(self, readers, cfg):
        self.readers, self.cfg, self.dir = readers, cfg, Path("data/crops/town")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sizes = {}

    def path(self, key):
        return self.dir / f"{key}.png"

    def png(self, key):
        return self.path(key).read_bytes()

    def bytes(self, key):
        return self.path(key).stat().st_size * 4 // 3 + 3000

    def add(self, rgb, ring, how, reader):
        """Returns (key, size, where on the sheet, turn)."""
        img, bbox, deg = read.crop_building(rgb, ring, how)
        png = read.to_png(img)
        key = read.cache_key(self.readers[reader], png)
        if not self.path(key).exists():
            self.path(key).write_bytes(png)
        self.sizes[key] = (img.shape[1], img.shape[0])
        return key, bbox, deg


def crops_for(town, crops, want):
    """want: {sheet: [(id, ring, how, reader)]}. Returns {(sheet, id, reader, how name): ...}"""
    out = {}
    for n, rows in want.items():
        if rows:
            rgb = cli.load_rgb(town.scan(n))
            with ThreadPoolExecutor(4) as pool:
                got = pool.map(lambda r: crops.add(rgb, r[1], r[2], r[3]), rows)
                out |= {(n, r[0], r[3]): g for r, g in zip(rows, got)}
    return out


# ---------------------------------------------------------------- the paid part

class Reading:
    def __init__(self, town, readers, runner, crops, crop_cfg, log):
        self.town, self.readers, self.runner, self.crops = town, readers, runner, crops
        self.crop_cfg, self.log, self.short = crop_cfg, log, None

    def ask(self, want):
        got = crops_for(self.town, self.crops, want)
        jobs = {g[0]: (at[2], self.crops.sizes[g[0]]) for at, g in got.items()}
        try:
            answers = self.runner.run(self.readers, jobs, self.crops.png)
        except batch.CapReached as e:         # go on to the results with what there is
            self.short, answers = str(e), e.got
            self.log(f"Stopped reading: {e}")
        return {at: (answers[g[0]], g[1], g[2]) for at, g in got.items()}

    def looks(self, feats):
        """The second look at doubtful values, and a third where two readings differ.
        feats: {sheet: [feature]}, changed in place."""
        how, ring = self.town.cfg["looks"], lambda f: f["geometry"]["coordinates"][0]
        for turn in (2, 3):
            if self.short:
                return
            want, fields = {}, {}
            for n, fs in feats.items():
                if turn == 2:
                    number, rest = numbers.second_looks(fs, n, self.town.index)
                want[n] = []
                for f in fs:
                    p = f["properties"]
                    i = p["id"]
                    if turn == 2:
                        f_number, f_rest = i in number, numbers.doubtful(p) if i in rest else []
                    else:
                        open_ = numbers.unsettled(p)
                        f_number, f_rest = "address" in open_, [k for k in open_ if k != "address"]
                    end = "" if turn == 2 else "_again"
                    if f_number:
                        want[n].append((i, ring(f), how["number" + end], "number"))
                    if f_rest:
                        want[n].append((i, ring(f), how["rest" + end], "full"))
                        fields[n, i] = f_rest
            count = Counter(r[3] for rows in want.values() for r in rows)
            self.log(f"Look {turn}: {count['number']} numbers, {count['full']} other values")
            got = self.ask(want)
            for n, fs in feats.items():
                for f in fs:
                    p = f["properties"]
                    if g := got.get((n, p["id"], "number")):
                        p[f"number_look_{turn}_bbox_px"] = g[1]
                        if not g[0]["read_error"]:
                            numbers.add_look(p, "address", g[0]["address"], g[0]["address_confidence"])
                    if g := got.get((n, p["id"], "full")):
                        p[f"rest_look_{turn}_bbox_px"] = g[1]
                        if not g[0]["read_error"]:
                            for k in fields[n, p["id"]]:
                                numbers.add_look(p, k, g[0][k], g[0][k + "_confidence"])
                    numbers.split_lots(p, n, self.town.index)

    def first(self, sheets):
        want = {n: [(f["properties"]["id"], f["geometry"]["coordinates"][0], self.crop_cfg, "full")
                    for f in traced(self.town, n)] for n in sheets}
        got = self.ask(want)
        out = {}
        for n in sheets:
            out[n] = copy.deepcopy(traced(self.town, n))
            for f in out[n]:
                p = f["properties"]
                rec, bbox, deg = got[n, p["id"], "full"]
                p |= {"crop_bbox_px": bbox, "crop_turn_deg": deg} | rec
                numbers.split_lots(p, n, self.town.index)
        return out


def known(town, n):
    """A finished sheet as the machine first read it, and the right numbers."""
    rows = json.loads(Path(f"data/known/{town.stem(n)}.json").read_text())
    feats = [review.feature(r["ring"], {
        "id": r["id"], "material": "frame", "material_confidence": 1, "read_model": "m",
        "read_error": None, "use": r["use"], "use_confidence": 1, "stories": 1.0,
        "stories_confidence": 1, "name": None, "name_confidence": None, "address": r["machine"],
        "address_confidence": None if r["machine"] is None else r["machine_confidence"] or 0.9})
        for r in rows]
    return feats, {r["id"]: r["right"] for r in rows}


def self_test(town, reading, log):
    """The number check on sheets where the right numbers are known. Blanks are left out unless
    a person filled them in. Raises StopRun if the check does worse than it has to."""
    feats, right, before = {}, {}, {}
    for n in town.finished:
        fs, r = known(town, n)
        fs = [f for f in fs if f["properties"]["address"] or r[f["properties"]["id"]]]
        feats[n], before[n] = fs, {f["properties"]["id"]: f["properties"]["address"] for f in fs}
        right[n] = r
    reading.looks(feats)
    if reading.short:
        raise read.StopRun(reading.short)
    same = lambda a, b: numbers.same_key("address", a) == numbers.same_key("address", b)
    c = Counter()
    for n, fs in feats.items():
        flagged = numbers.to_check(fs, n, town.index)
        for f in fs:
            p = f["properties"]
            i, now = p["id"], p["address"]
            was, ok = same(before[n][i], right[n][i]), same(now, right[n][i])
            c["looked at"] += "looks" in p
            c["fixed"] += ok and not was
            c["broken"] += was and not ok and now is not None
            c["right one left blank"] += was and now is None
            c["wrong but flagged"] += not ok and now is not None and i in flagged
            c["missed"] += not ok and now is not None and i not in flagged
    write(OUT / "self_test.json", json.dumps(c, indent=1))
    log("Self-test on the finished sheets: " + ", ".join(f"{k} {v}" for k, v in c.items()))
    if c["missed"] > town.cfg["self_test"]["max_missed"] or c["broken"] > c["fixed"]:
        raise read.StopRun("the self-test on the finished sheets did worse than it has to, "
                           "so nothing else was read")


# ---------------------------------------------------------------- results

def finish(town, feats, placed, spent, short, log):
    """Saves the readings, exports every sheet, joins the placed ones and writes the report."""
    osm, shapes, all_, rows, checks = town.osm(), finished_shapes(town), [], [], []
    for n, fs in feats.items():
        why = numbers.to_check(fs, n, town.index)
        for f in fs:
            p = f["properties"]
            x0, y0, x1, y1 = p["bbox_px"]
            area = review.poly_of(f["geometry"]["coordinates"][0]).area / town.cfg["place"]["px_per_ft"] ** 2
            if area > town.cfg["big_ft2"]:
                why.setdefault(p["id"], []).append("Very large: may not be one building")
            if n in map(str, town.cfg["unplaced"]):
                why.setdefault(p["id"], []).append("Boardwalk sheet: may not be a building")
        if n in placed and not placed[n]["problems"]:
            m = np.array(json.loads(Path(f"data/georef/{town.stem(n)}.json").read_text())["px_to_lonlat"])
            to_ft = lambda ring: shapely.Polygon(osm.to_ft(georef.apply(m, ring))).buffer(0)
            shapes[n] = [to_ft(f["geometry"]["coordinates"][0]) for f in fs]
            for other in [o for o in shapes if o != n]:
                for i in autoplace.drawn_twice(shapes[n], shapes[other]):
                    why.setdefault(fs[i]["properties"]["id"], []).append(f"Also drawn on sheet {other}")
        seg = json.loads(Path(f"data/segment/{town.stem(n)}.json").read_text())
        for f in fs:
            f["properties"]["to_check"] = "; ".join(why.get(f["properties"]["id"], [])) or None
            f["properties"]["readings"] = json.dumps(f["properties"]["looks"]) \
                if "looks" in f["properties"] else None
        write(f"data/read/{town.stem(n)}.json", json.dumps({
            "type": "FeatureCollection", "segment_key": seg["cache_key"],
            "units": "sheet pixels, y down", "features": fs}))
        cli.read_overlay(cli.load_rgb(town.scan(n)), fs, Path(f"data/overlay/{town.stem(n)}_read.png"))
        out, about, files = cli.export_sheet(town.scan(n).name, town.stem(n), not placed[n]["problems"])
        if not placed[n]["problems"]:
            all_ += out
        c = {k: sum(f["properties"].get(k) is not None for f in fs)
             for k in ("use", "stories", "name", "address", "lot", "to_check")}
        rows.append((n, placed[n], len(fs), c, sum(not f["properties"]["read_error"] for f in fs)))
        checks += [(n, f["properties"]["id"], *f["properties"]["bbox_px"], f["properties"]["to_check"])
                   for f in fs if f["properties"]["to_check"]]
        log(f"  sheet {n}: {files[0]}")
    done = []
    for n in town.finished:
        got = json.loads(Path(f"data/finished/{town.stem(n)}.geojson").read_text())["features"]
        done += got
    about = {"volume": town.cfg["volume"], "sheets": [r[0] for r in rows if not r[1]["problems"]]
             + town.finished, "placed_with": "© OpenStreetMap contributors, ODbL",
             "scans": "Princeton University Library"}
    for f in done:
        f["properties"] = {k: f["properties"].get(k) for k in export.MORE}
    files = export.write(done + all_, about, "data/export", f"{town.cfg['volume']}_town", export.MORE)
    export.overlay(files[0], osm, Path(f"data/overlay/{town.cfg['volume']}_town.png"))
    with open(OUT / "to_check.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("sheet", "id", "px_left", "px_top", "px_right", "px_bottom", "why"),
                                 *checks])
    write(OUT / "report.md", report(town, rows, checks, seams(shapes), spent, short, files, len(done)))
    return OUT / "report.md"


def seams(shapes):
    """How far apart the same building lands on two sheets."""
    names, out = sorted(shapes), []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if t := autoplace.twins(shapes[a], shapes[b]):
                out.append((a, b, len(t), round(float(np.median(t)), 1)))
    return out


def report(town, rows, checks, seam, spent, short, files, before):
    total, got = sum(r[2] for r in rows), sum(r[4] for r in rows)
    on = sum(r[2] for r in rows if not r[1]["problems"])
    kinds = Counter()
    for c in checks:
        for w in c[6].split("; "):
            kinds[w.split(":")[0] if "disagree" in w or "changed" in w or "also saw" in w or "confidence" in w or "Very" in w
                  or "Board" in w else "Street or lot number does not fit" if "umber" in w
                  and "no number" not in w and "only once" not in w else w] += 1
    lines = [f"# {town.cfg['volume']}: hands-off run", "",
             f"{got} of {total} outlines on {len(rows)} sheets were read. {on} are on the map, "
             f"next to the {before} finished before. {len(checks)} have something to check. "
             f"The readings cost ${spent:.2f}.", ""] + ([
                 f"**Not complete:** {short}. Run it again with a higher limit to go on.", ""]
                 if short else []) + [
             f"All placed sheets together: `{files[0]}` and `{files[1]}`.", "",
             "| Sheet | Outlines | On the map | Street fit | Use | Stories | Name | Number | Lot | To check |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for n, g, count, c, _ in rows:
        ok = not g["problems"]
        lines.append(f"| {n} | {count} | {'yes' if ok else 'no'} | "
                     f"{str(g['rms_ft']) + ' ft' if ok else ''} | " + " | ".join(
                         str(c[k]) for k in ("use", "stories", "name", "address", "lot", "to_check")) + " |")
    off = [r for r in rows if r[1]["problems"]]
    if off:
        lines += ["", "## Not on the map", ""] + [
            f"- Sheet {n}: {'; '.join(g['problems'])}. Its data is in sheet pixels." for n, g, *_ in off]
    if seam:
        lines += ["", "## Where neighbors meet", "",
                  "Buildings drawn on two sheets, and how far apart they land:", ""] + [
            f"- Sheets {a} and {b}: {d} ft ({k} building{'s' * (k > 1)})"
            + (". One of them is only roughly placed." if d > 15 else "") for a, b, k, d in seam]
    lines += ["", "## What to check", "", f"The full list is in `{OUT / 'to_check.csv'}`.", ""] + [
        f"- {k}: {v}" for k, v in kinds.most_common()]
    test = OUT / "self_test.json"
    if test.exists():
        lines += ["", "## Self-test on the finished sheets", ""] + [
            f"- {k}: {v}" for k, v in json.loads(test.read_text()).items()]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- the command

def price(readers, crops, first, spread=(0.2, 0.4)):
    """(low, high) for the first reading, and for the further looks and the self-test."""
    one = [v * batch.DISCOUNT for v in readers["full"].estimate(first)]
    each = [v * batch.DISCOUNT for v in readers["number"].estimate([(1000, 1000)])]
    more = [len(first) * s * e * 1.5 + 60 * e for s, e in zip(spread, each)]
    return one, more


def run(a, client=None, log=print, sleep=time.sleep):
    global TOWN, OUT
    if getattr(a, "config", None):
        TOWN = Path(a.config)
        OUT = Path(yaml.safe_load(TOWN.read_text()).get("out", "data/town"))
    town = Town(a.sheets)
    for n in town.sheets + town.finished:
        if fetch(town, n):
            log(f"Fetched sheet {n}")
    for n in town.sheets:
        a.sheet, a.force, a.codes = str(town.scan(n)), False, town.cfg.get("codes")
        cli.cmd_segment(a)
    placed = place(town, a.mapsnap, log)
    ok = [n for n in town.sheets if not placed[n]["problems"]]
    log(f"On the map: {len(ok)} of {len(town.sheets)} sheets")
    for n in town.sheets:
        if n not in ok:
            log(f"  not sheet {n}: {'; '.join(placed[n]['problems'])}")

    cfg = yaml.safe_load(cli.READER_CONFIG.read_text())
    for old, new in town.cfg.get("prompts", []):
        if not any(old in cfg[k] for k in ("prompt", "address_prompt")):
            raise SystemExit(f"{TOWN} changes words that are not in the prompt: {old}")
        for k in ("prompt", "address_prompt"):
            cfg[k] = cfg[k].replace(old, new)
    name = a.reader or cfg["default"]
    if cfg["readers"][name]["kind"] != "claude":
        raise SystemExit("The hands-off run needs a Claude reader, because it uses the Batch API.")
    readers = {"full": read.make_reader(cfg, name), "number": read.make_reader(cfg, name, True)}
    crops, ledger = Crops(readers, cfg), batch.Ledger(OUT / "batches.json")
    cache = Path("data/read/cache")
    want = {n: [(f["properties"]["id"], f["geometry"]["coordinates"][0], cfg["crop"], "full")
                for f in traced(town, n)] for n in town.sheets}
    log("Cutting out every building, a few minutes")
    got = crops_for(town, crops, want)
    fresh = [crops.sizes[g[0]] for g in got.values() if not (cache / f"{g[0]}.json").exists()]
    one, more = price(readers, crops, fresh)
    log(f"\n{len(got)} outlines, {len(fresh)} not read yet, with {readers['full'].model}, batch price")
    log(f"First reading:       ${one[0]:.2f} to ${one[1]:.2f}")
    log(f"Further looks, test: ${more[0]:.2f} to ${more[1]:.2f}  (a guess: 20% to 40% need one)")
    log(f"Together:            ${one[0] + more[0]:.2f} to ${one[1] + more[1]:.2f}, "
        f"on top of ${ledger.spent:.2f} spent before")
    if not (a.yes and a.max_cost):
        log("Nothing was sent. To run it, add --yes --max-cost with a limit in USD for the whole run.")
        return None
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    runner = batch.Runner(client, ledger, cache, a.max_cost,
                          town.cfg["batch"] | {"bytes_per_crop": crops.bytes}, log, sleep)
    reading = Reading(town, readers, runner, crops, cfg["crop"], log)
    try:
        log("\nSelf-test")
        self_test(town, reading, log)
        log("\nFirst reading")
        feats = reading.first(town.sheets)
        reading.looks(feats)
    except read.StopRun as e:
        raise SystemExit(f"Stopped: {e}. Everything so far is saved. The same command goes on from here.")
    log("\nResults")
    path = finish(town, feats, placed, ledger.spent, reading.short, log)
    if reading.short:
        log("\nNot complete: run the same command with a higher --max-cost to go on.")
    log(f"\nDone. ${ledger.spent:.2f} spent. Read {path}")
    return path
