"""sanborn <command> SHEET. Each stage reads and writes files under data/."""
import argparse
import base64
import copy
import hashlib
import io
import json
import signal
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image
from shapely.geometry import mapping

from . import export, georef, read, review
from .evaluate import in_block, score
from .segment import segment

Image.MAX_IMAGE_PIXELS = None         # the sheets are ~83 megapixels
CONFIG = Path("config/codes.yaml")
READER_CONFIG = Path("config/reader.yaml")


def load_rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def overlay(rgb, feats, path):
    fill, out = rgb.copy(), rgb.copy()
    polys = [np.array(f["geometry"]["coordinates"][0], np.int32) for f in feats]
    colors = [tuple(int(v) for v in cv2.cvtColor(np.uint8(
        [[[int(i * 111.2) % 180, 230, 210]]]), cv2.COLOR_HSV2RGB)[0, 0])
        for i in range(len(polys))]
    for p, c in zip(polys, colors):
        cv2.fillPoly(fill, [p], c)
    out = cv2.addWeighted(out, 0.6, fill, 0.4, 0)
    for p, c in zip(polys, colors):
        cv2.polylines(out, [p], True, c, 5)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(path, compress_level=3)


def is_drawn(rgb, polygon, material, drop):
    """False for paint without an ink outline, such as the stripes of a boardwalk, and for the
    small red circles that mark fire alarm boxes. Only volumes that set `drop` use this."""
    x0, y0, x1, y1 = (int(v) for v in polygon.bounds)
    if material == "brick" and polygon.area < drop["circle_max_px"] and \
            4 * np.pi * polygon.area / polygon.length ** 2 > 0.93:
        return False
    x0, y0 = max(x0 - 8, 0), max(y0 - 8, 0)
    ink = (rgb[y0:y1 + 8, x0:x1 + 8].mean(2) < 130).astype(np.uint8)
    edge = np.zeros_like(ink)
    cv2.polylines(edge, [np.int32(np.array(polygon.exterior.coords) - [x0, y0])], True, 1)
    return cv2.dilate(ink, np.ones((9, 9), np.uint8))[edge > 0].mean() >= drop["min_outline_ink"]


def cmd_segment(a):
    src, dst = Path(a.sheet), Path("data/segment") / f"{Path(a.sheet).stem}.json"
    code = Path(__file__).with_name("segment.py").read_bytes()
    codes, more = yaml.safe_load(CONFIG.read_text()), getattr(a, "codes", None)
    drop = more.get("drop") if more else None
    if more:                          # colors of another volume, laid over codes.yaml
        codes = {k: v | more.get(k, {}) if isinstance(v, dict) else v for k, v in codes.items()}
    key = hashlib.sha256(src.read_bytes() + CONFIG.read_bytes() + code
                         + (json.dumps(more).encode() if more else b"")).hexdigest()[:16]
    if dst.exists() and not a.force and json.loads(dst.read_text())["cache_key"] == key:
        print(f"{dst}: up to date (--force to rerun)")
        return
    rgb = load_rgb(src)
    feats, found = [], segment(rgb, codes)
    if drop:
        found = [b for b in found if is_drawn(rgb, b["polygon"], b["material"], drop)]
    for i, b in enumerate(found, 1):
        x0, y0, x1, y1 = b["polygon"].bounds
        feats.append({"type": "Feature", "geometry": mapping(b["polygon"]), "properties": {
            "id": f"{src.stem}-{i:04d}", "sheet": src.name,
            "bbox_px": [int(x0), int(y0), int(x1), int(y1)],
            "material": b["material"], "material_confidence": b["confidence"],
            "material_model": "color-v1"}})
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps({"type": "FeatureCollection", "cache_key": key,
                               "units": "sheet pixels, y down", "features": feats}))
    png = Path("data/overlay") / f"{src.stem}_segment.png"
    overlay(rgb, feats, png)
    n = {}
    for f in feats:
        n[f["properties"]["material"]] = n.get(f["properties"]["material"], 0) + 1
    print(f"{len(feats)} buildings {n}\n{dst}\n{png}")


def read_overlay(rgb, feats, path):
    """Readings on the sheet. Orange: some value has confidence under 0.8. Grey: nothing read."""
    im, font = rgb.copy(), cv2.FONT_HERSHEY_SIMPLEX

    def color(p):
        c = [p[k + "_confidence"] or 0 for k in read.FIELDS if p[k] is not None]
        return (120, 120, 120) if not c else (214, 69, 20) if min(c) < 0.8 else (0, 110, 200)

    for f in feats:
        ring = np.array(f["geometry"]["coordinates"][0], np.int32)
        cv2.polylines(im, [ring], True, color(f["properties"]), 6)
    for f in feats:
        p = f["properties"]
        x0, y0, x1, y1 = p["bbox_px"]
        first = [f"{p['stories']:g}st"] if p["stories"] is not None else []
        first += ["#" + p["address"][:16]] if p["address"] else []
        lines = [t for t in (" ".join(first), (p["name"] or p["use"] or "")[:18]) if t]
        for n, t in enumerate(lines):
            w = cv2.getTextSize(t, font, 0.7, 2)[0][0]
            x, y = int((x0 + x1 - w) / 2), int((y0 + y1) / 2 + 26 * (n - len(lines) / 2))
            cv2.rectangle(im, (x - 3, y), (x + w + 3, y + 26), (255, 255, 255), -1)
            cv2.putText(im, t, (x, y + 20), font, 0.7, color(p), 2, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    small = cv2.resize(im, None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), cv2.cvtColor(small, cv2.COLOR_RGB2BGR))


def crop_all(rgb, feats, cfg):
    """({id: png}, {id: size}, {id: where on the sheet})"""
    jobs, sizes, where = {}, {}, {}
    for f in feats:
        i = f["properties"]["id"]
        img, bbox, deg = read.crop_building(rgb, f["geometry"]["coordinates"][0], cfg)
        jobs[i], sizes[i], where[i] = read.to_png(img), (img.shape[1], img.shape[0]), (bbox, deg)
    return jobs, sizes, where


def second_look(stem, feats):
    """Which buildings need a wider look for the street number. A number you set stays."""
    saved = review.load_corrections(f"data/corrections/{stem}.json")
    now = {f["properties"]["id"]: f["properties"] for f in review.apply(feats, saved)[0]}
    odd = review.odd_numbers([review.machine_view(f) for f in feats])
    return [f for f in feats if (p := f["properties"])["id"] in now
            and now[p["id"]]["address_model"] != "human"
            and read.wants_second_look(p, p["id"] in odd)]


def cost_so_far(path, spent):
    """A run that sends nothing keeps the cost of the one that paid for the answers."""
    old = json.loads(path.read_text()) if path.exists() else {}
    last = old.get("run_cost_usd", 0)
    return {"run_cost_usd": round(spent, 4) if spent else last,
            "total_cost_usd": round(old.get("total_cost_usd", last) + spent, 4)}


def cmd_read(a):
    src = Path(a.sheet)
    seg = json.loads(Path(f"data/segment/{src.stem}.json").read_text())
    cfg = yaml.safe_load(READER_CONFIG.read_text())
    reader = read.make_reader(cfg, a.reader or cfg["default"])
    feats = seg["features"]
    if a.blocks:
        truth = json.loads(Path(f"data/truth/{src.stem}.json").read_text())["features"]
        feats = [f for b in a.blocks for f in in_block(
            feats, [t for t in truth if t["properties"]["block"] == b])]
        if not feats:
            raise SystemExit("No buildings there. --blocks takes labelled blocks only.")
    rgb = load_rgb(src)
    crops = Path("data/crops") / src.stem
    crops.mkdir(parents=True, exist_ok=True)
    jobs, sizes, where = crop_all(rgb, feats, cfg["crop"])
    for i, png in jobs.items():
        (crops / f"{i}.png").write_bytes(png)
    cache = Path("data/read/cache")
    known = lambda r, png: (cache / f"{read.cache_key(r, png)}.json").exists()
    fresh = {i: png for i, png in jobs.items() if not known(reader, png)}

    def collect(recs):
        out = []
        for f in feats:
            i = f["properties"]["id"]
            if i in recs:
                f = copy.deepcopy(f)
                f["properties"] |= {"crop_bbox_px": where[i][0], "crop_turn_deg": where[i][1]} | recs[i]
                out.append(f)
        return out

    def wide(out):
        """The crops for the second look at street numbers."""
        look = second_look(src.stem, out)
        return look, *crop_all(rgb, look, cfg["address_crop"])

    low, high = reader.estimate([sizes[i] for i in fresh])
    print(f"{len(jobs)} buildings, {len(fresh)} not read yet, with {reader.model}")
    print(f"Estimated cost: ${low:.2f} to ${high:.2f}. Crops are in {crops}")
    second, new2 = read.make_reader(cfg, a.reader or cfg["default"], address_only=True), {}
    if a.addresses:
        old = read.run(reader, {i: p for i, p in jobs.items() if i not in fresh}, cache, 0, 1)[0]
        _, jobs2, sizes2, _ = wide(collect(old))
        new2 = {i: p for i, p in jobs2.items() if not known(second, p)}
        low2, high2 = second.estimate([sizes2[i] for i in new2])
        # a building not read yet may turn out to need a second look too
        each = second.estimate([(1000, 1000)])[1]
        high2 += each * len(fresh)
        low, high = low + low2, high + high2
        print(f"Second look at street numbers: {len(new2)} buildings"
              + (f", and up to {len(fresh)} of the unread ones" if fresh else "")
              + f", ${low2:.2f} to ${high2:.2f}\nTogether: ${low:.2f} to ${high:.2f}")
        for i, png in jobs2.items():
            (crops / f"{i}_address.png").write_bytes(png)
    if (fresh or new2) and not a.yes:
        print("Nothing was sent. Add --yes to run it.")
        return
    limit = a.max_cost if a.max_cost is not None else high
    recs, spent, stop = read.run(reader, jobs, cache, limit, cfg["workers"])
    out = collect(recs)
    look, jobs2, _, where2 = wide(out)
    if not (a.addresses and a.yes):       # answers paid for earlier still count
        jobs2 = {i: p for i, p in jobs2.items() if known(second, p)}
    if jobs2 and not stop:
        # a spent-up budget is 0 left, and 0 would mean no limit
        got, more, stop = read.run(second, jobs2, cache, max(limit - spent, 1e-6), cfg["workers"])
        spent += more
        for f in look:
            p = f["properties"]
            if (r := got.get(p["id"])) and not r["read_error"]:
                read.take_second_look(p, r, where2[p["id"]][0])
        n = [f["properties"] for f in look if "address_crop_bbox_px" in f["properties"]]
        print(f"Second look: {len(n)} buildings, {sum(p['address_first_look'] is None and p['address'] is not None for p in n)}"
              f" numbers found, {sum(p['address_first_look'] not in (None, p['address']) for p in n)} changed")
    dst = Path("data/read") / f"{src.stem}.json"
    dst.write_text(json.dumps({"type": "FeatureCollection", "segment_key": seg["cache_key"],
                               **cost_so_far(dst, spent),
                               "units": "sheet pixels, y down", "features": out}))
    failed = [f["properties"]["id"] for f in out if f["properties"]["read_error"]]
    print(f"Read {len(out) - len(failed)} of {len(jobs)}, spent about ${spent:.2f}\n{dst}")
    png = Path("data/overlay") / f"{src.stem}_read.png"
    read_overlay(rgb, out, png)
    print(png)
    if failed:
        print(f"No usable answer, left null: {failed}")
    if stop:
        raise SystemExit(f"Stopped early: {stop}. Answers so far are saved; rerun to go on.")


def machine_output(stem):
    """Stage 1 buildings with the stage 2 readings, where there are any."""
    seg = json.loads(Path(f"data/segment/{stem}.json").read_text())
    done = Path(f"data/read/{stem}.json")
    if not done.exists():
        return seg["features"]
    r = json.loads(done.read_text())
    if r["segment_key"] != seg["cache_key"]:
        print("Readings are from an older segmentation, so they are left out. Rerun read.")
        return seg["features"]
    got = {f["properties"]["id"]: f for f in r["features"]}
    return [got.get(f["properties"]["id"], f) for f in seg["features"]]


def run_page(start, port, saved):
    try:
        server = start()
    except OSError as e:
        raise SystemExit(f"Port {port} is not free ({e.strerror}). Try --port {port + 1}.")
    print(f"Open http://localhost:{port} in a browser. Every change is saved to {saved}\n"
          "Press Ctrl-C here when you are done.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:         # finish the overlay even if Ctrl-C arrives twice
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        print()


def cmd_review(a):
    src, stem = Path(a.sheet), Path(a.sheet).stem
    codes = yaml.safe_load(CONFIG.read_text())
    saved, out = Path(f"data/corrections/{stem}.json"), Path(f"data/review/{stem}.json")
    r = review.Review(src.name, machine_output(stem), saved, out,
                      list(codes["materials"]) + list(codes["not_detected"]))
    rgb = load_rgb(src)
    if not a.no_page:
        crop = yaml.safe_load(READER_CONFIG.read_text())["crop"]
        run_page(lambda: review.serve(r, rgb, crop, a.port), a.port, saved)
    png = Path("data/overlay") / f"{stem}_review.png"
    read_overlay(rgb, r.feats, png)
    n = sum(f["properties"]["review"] == "checked" for f in r.feats)
    print(f"{len(r.feats)} buildings, {n} checked, {len(r.items)} corrections\n{out}\n{png}")
    if r.lost:
        print(f"{len(r.lost)} corrections no longer match a building. The page lists them.")


def run_mapsnap(repo, rgb, osm_file, osm, dst):
    """Run a local copy of github.com/danvk/mapsnap on a quarter-size sheet."""
    work = Path("data/mapsnap/work").resolve()
    work.mkdir(parents=True, exist_ok=True)
    small = cv2.resize(rgb, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(work / "p1.jpg"), small[..., ::-1])
    (work / "area.osm").write_bytes(osm_file.read_bytes())
    for f in ("p1.boxes.json", "p1.streets.json", "p1.georef.json"):
        (work / f).unlink(missing_ok=True)
    for args in (["osm-to-geojson", "area.osm", "--output", "centerlines.geojson"],
                 ["craft", "p1.jpg"], ["ocr", "--no-gpu", "p1.jpg"], ["georef", "p1.jpg"]):
        subprocess.run(["uv", "run", "--no-dev", "--project", str(Path(repo).resolve()),
                        "mapsnap", *args], cwd=work, check=True)
    out = work / "p1.georef.json"
    geo = json.loads(out.read_text()) if out.exists() else {}
    if not geo.get("corners"):
        raise SystemExit("mapsnap could not place this sheet. Set points by hand instead.")
    dst.write_text(json.dumps(georef.mapsnap_result(geo, 4, osm), indent=1))


def cmd_georef(a):
    src, stem = Path(a.sheet), Path(a.sheet).stem
    cfg = yaml.safe_load(Path("config/georef.yaml").read_text())
    if stem not in cfg["area"]:
        raise SystemExit(f"Add a box around {stem} under area in config/georef.yaml first.")
    osm_file, found = Path(f"data/osm/{stem}.osm"), Path(f"data/mapsnap/{stem}.json")
    osm = georef.load_osm(osm_file, cfg["area"][stem], cfg["osm_url"])
    rgb = load_rgb(src)
    if a.mapsnap:
        run_mapsnap(a.mapsnap, rgb, osm_file, osm, found)
    saved, out = Path(f"data/points/{stem}.json"), Path(f"data/georef/{stem}.json")
    geo = georef.Georef(src.name, rgb, osm, cfg["fit"],
                        json.loads(found.read_text()) if found.exists() else None, saved, out)
    if a.page:
        run_page(lambda: georef.serve(geo, rgb, a.port), a.port, saved)
    if not geo.now:
        raise SystemExit(f"{geo.problem} Add --page to set points on the sheet.")
    r, png = geo.result(), Path("data/overlay") / f"{stem}_georef.png"
    georef.overlay(rgb, geo, png)
    print(f"Placed ({r['model']}, started from {r['start']}, {len(geo.points)} hand points), "
          f"{r['px_per_ft'][0]} and {r['px_per_ft'][1]} px per ft")
    if r["rms_ft"] is not None:
        print(f"Street middles to map center lines: {r['rms_ft']} ft RMS")
        for n, v in r["streets"].items():
            print(f"  {n}: {v['mean_off_ft']} ft over {v['samples']} samples")
    if c := r["check_against_todays_buildings"]:
        print(f"Check against today's building fronts: median {c['median_ft']} ft, "
              f"80% within {c['p80_ft']} ft ({c['places']} places)")
    print(f"{out}\n{png}")


def map_data(stem):
    """OpenStreetMap around a sheet: its own area, or the whole town's."""
    cfg = yaml.safe_load(Path("config/georef.yaml").read_text())
    if stem in cfg["area"]:
        return georef.load_osm(f"data/osm/{stem}.osm", cfg["area"][stem], cfg["osm_url"])
    town = yaml.safe_load(Path("config/town.yaml").read_text())
    return georef.load_osm("data/osm/town.osm", town["area"], cfg["osm_url"])


def export_sheet(name, stem, placed=True):
    """Corrections applied, then both files. A sheet without a place keeps its pixels."""
    items = review.load_corrections(Path(f"data/corrections/{stem}.json"))
    feats, lost = review.apply(machine_output(stem), items)
    types = export.MORE if any("to_check" in f["properties"] for f in feats) else export.TYPES
    about = {"sheet": name, "corrections": len(items) - len(lost)}
    if not placed:
        # y up, so the sheet does not come out mirrored in a GIS program
        out = export.buildings(feats, [[1, 0, 0], [0, -1, 0]], types)
        about["placement"] = "none: x is sheet pixels, y is sheet pixels times -1"
        return out, about | {"lost": len(lost)}, export.write(
            out, about, "data/export", f"{stem}_not_placed", types, None)
    geo = json.loads(Path(f"data/georef/{stem}.json").read_text())
    about |= {"placement": geo["model"], "placement_rms_ft": geo["rms_ft"],
              "todays_building_fronts": geo["check_against_todays_buildings"],
              "placed_with": "© OpenStreetMap contributors, ODbL"}
    out = export.buildings(feats, geo["px_to_lonlat"], types)
    return out, about | {"lost": len(lost)}, export.write(out, about, "data/export", stem, types)


def cmd_export(a):
    src, stem = Path(a.sheet), Path(a.sheet).stem
    if not Path(f"data/georef/{stem}.json").exists():
        raise SystemExit(f"The sheet has no place on the map yet. Run: sanborn georef {src}")
    feats, about, files = export_sheet(src.name, stem)
    png = Path("data/overlay") / f"{stem}_export.png"
    export.overlay(files[0], map_data(stem), png)
    n = {k: sum(f["properties"][k] is not None for f in feats) for k in read.FIELDS}
    print(f"{len(feats)} buildings, {about['corrections']} corrections applied")
    print("With a value: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    if about["lost"]:
        print(f"{about['lost']} corrections match no building and are NOT in the files. "
              "The review page lists them.")
    print(*files, png, sep="\n")


def cmd_town(a):
    from . import town
    sys.stdout.reconfigure(line_buffering=True)      # so a log file shows where the run is
    a.sheets = [str(n) for n in a.sheets or []]
    town.run(a)


def cmd_evaluate(a):
    stem = Path(a.sheet).stem
    pred = machine_output(stem)
    truth = json.loads(Path(a.truth or f"data/truth/{stem}.json").read_text())["features"]
    pct = lambda v: "not run" if v is None else f"{v:.1%}"
    for block in sorted({f["properties"]["block"] for f in truth}):
        t = [f for f in truth if f["properties"]["block"] == block]
        s = score(in_block(pred, t), t)
        print(f"Block {block}: precision {pct(s['precision'])}  recall {pct(s['recall'])}"
              f"  ({s['matched']} matched, {s['predicted']} predicted,"
              f" {s['labelled']} labelled)  mean IoU {s['mean_iou']:.2f}")
        print(f"  material {pct(s['material'])}  stories {pct(s['stories'])}"
              f"  use {pct(s['use'])}")
        if s["stories"] is not None:
            print(f"  read a value where the label is blank:"
                  f" stories {s['stories_invented']}, use {s['use_invented']}")
        print(f"  missed {s['missed']}\n  extra {s['extra']}")
        if s["labels_verified"] < len(t):
            print(f"  NOTE: {len(t) - s['labels_verified']} of {len(t)} labels are"
                  " unverified drafts")


def cmd_label(a):
    """One self-contained HTML page for correcting the ground-truth labels."""
    src = Path(a.sheet)
    raw = Path(f"data/truth/{src.stem}.json").read_bytes()
    feats = json.loads(raw)["features"]
    cfg = yaml.safe_load(CONFIG.read_text())
    img, blocks = Image.open(src).convert("RGB"), []
    for block in sorted({f["properties"]["block"] for f in feats}):
        xy = np.array([p for f in feats if f["properties"]["block"] == block
                       for p in f["geometry"]["coordinates"][0]])
        x0, y0 = np.maximum(xy.min(0) - 120, 0)
        x1, y1 = np.minimum(xy.max(0) + 120, img.size)
        buf = io.BytesIO()
        img.crop((int(x0), int(y0), int(x1), int(y1))).save(buf, "JPEG", quality=80)
        blocks.append({"block": block, "x": int(x0), "y": int(y0),
                       "w": int(x1 - x0), "h": int(y1 - y0), "img":
                       "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
    data = {"sheet": src.stem, "version": hashlib.sha256(raw).hexdigest()[:8],
            "blocks": blocks, "features": feats,
            "materials": list(cfg["materials"]) + list(cfg["not_detected"])}
    page = Path(__file__).with_name("label.html").read_text()
    out = Path("data/label") / f"{src.stem}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("/*DATA*/", json.dumps(data).replace("<", "\\u003c")))
    print(f"{out}\nOpen it, correct, download, and save over data/truth/{src.stem}.json")


def main():
    ap = argparse.ArgumentParser(prog="sanborn")
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("segment", help="find building polygons and material")
    p.add_argument("sheet")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_segment)
    p = sub.add_parser("read", help="read use, stories, name and address from crops")
    p.add_argument("sheet")
    p.add_argument("--blocks", type=int, nargs="+", help="only these labelled blocks")
    p.add_argument("--reader", help="a name from config/reader.yaml")
    p.add_argument("--addresses", action="store_true",
                   help="also look again, wider, for missing or odd street numbers")
    p.add_argument("--yes", action="store_true", help="run it; without this, only estimate")
    p.add_argument("--max-cost", type=float, help="stop at this many USD (default: the"
                   " high estimate)")
    p.set_defaults(fn=cmd_read)
    p = sub.add_parser("review", help="correct the result on a local web page")
    p.add_argument("sheet")
    p.add_argument("--port", type=int, default=8035)
    p.add_argument("--no-page", action="store_true",
                   help="just apply the saved corrections and draw the overlay")
    p.set_defaults(fn=cmd_review)
    p = sub.add_parser("georef", help="place the sheet on the map")
    p.add_argument("sheet")
    p.add_argument("--page", action="store_true", help="open a page to check it and set points")
    p.add_argument("--port", type=int, default=8036)
    p.add_argument("--mapsnap", metavar="FOLDER", help="first run this copy of mapsnap")
    p.set_defaults(fn=cmd_georef)
    p = sub.add_parser("export", help="write GeoJSON and GeoPackage")
    p.add_argument("sheet")
    p.set_defaults(fn=cmd_export)
    p = sub.add_parser("town", help="every sheet of the volume, without a person: config/town.yaml")
    p.add_argument("--config", default="config/town.yaml", help="the volume, such as config/town-1905.yaml")
    p.add_argument("--sheets", nargs="+", help="only these sheets, such as 21 20b")
    p.add_argument("--mapsnap", metavar="FOLDER", help="a copy of mapsnap, for the rough placement")
    p.add_argument("--reader", help="a name from config/reader.yaml")
    p.add_argument("--yes", action="store_true", help="run the paid part; without this, only count")
    p.add_argument("--max-cost", type=float, help="the most the whole run may cost, in USD")
    p.set_defaults(fn=cmd_town)
    p = sub.add_parser("evaluate", help="score against hand labels")
    p.add_argument("sheet")
    p.add_argument("--truth")
    p.set_defaults(fn=cmd_evaluate)
    p = sub.add_parser("label", help="write a page for correcting the hand labels")
    p.add_argument("sheet")
    p.set_defaults(fn=cmd_label)
    a = ap.parse_args()
    a.fn(a)
