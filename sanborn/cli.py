"""sanborn <command> SHEET. Each stage reads and writes files under data/."""
import argparse
import base64
import hashlib
import io
import json
import signal
import subprocess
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


def cmd_segment(a):
    src, dst = Path(a.sheet), Path("data/segment") / f"{Path(a.sheet).stem}.json"
    code = Path(__file__).with_name("segment.py").read_bytes()
    key = hashlib.sha256(src.read_bytes() + CONFIG.read_bytes() + code).hexdigest()[:16]
    if dst.exists() and not a.force and json.loads(dst.read_text())["cache_key"] == key:
        print(f"{dst}: up to date (--force to rerun)")
        return
    rgb = load_rgb(src)
    feats = []
    for i, b in enumerate(segment(rgb, yaml.safe_load(CONFIG.read_text())), 1):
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
    jobs, sizes, where = {}, {}, {}
    for f in feats:
        i = f["properties"]["id"]
        img, bbox, deg = read.crop_building(rgb, f["geometry"]["coordinates"][0], cfg["crop"])
        jobs[i], sizes[i] = read.to_png(img), (img.shape[1], img.shape[0])
        where[i] = {"crop_bbox_px": bbox, "crop_turn_deg": deg}
        (crops / f"{i}.png").write_bytes(jobs[i])
    cache = Path("data/read/cache")
    new = [i for i in jobs if not (cache / f"{read.cache_key(reader, jobs[i])}.json").exists()]
    low, high = reader.estimate([sizes[i] for i in new])
    print(f"{len(jobs)} buildings, {len(new)} not read yet, with {reader.model}")
    print(f"Estimated cost: ${low:.2f} to ${high:.2f}. Crops are in {crops}")
    if new and not a.yes:
        print("Nothing was sent. Add --yes to run it.")
        return
    limit = a.max_cost if a.max_cost is not None else high
    recs, spent, stop = read.run(reader, jobs, cache, limit, cfg["workers"])
    out = []
    for f in feats:
        i = f["properties"]["id"]
        if i in recs:
            f["properties"] |= where[i] | recs[i]
            out.append(f)
    dst = Path("data/read") / f"{src.stem}.json"
    dst.write_text(json.dumps({"type": "FeatureCollection", "segment_key": seg["cache_key"],
                               "run_cost_usd": round(spent, 4),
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


def cmd_export(a):
    src, stem = Path(a.sheet), Path(a.sheet).stem
    placed, saved = Path(f"data/georef/{stem}.json"), Path(f"data/corrections/{stem}.json")
    if not placed.exists():
        raise SystemExit(f"The sheet has no place on the map yet. Run: sanborn georef {src}")
    geo = json.loads(placed.read_text())
    items = review.load_corrections(saved)
    feats, lost = review.apply(machine_output(stem), items)
    about = {"sheet": src.name, "placement": geo["model"],
             "placement_rms_ft": geo["rms_ft"],
             "todays_building_fronts": geo["check_against_todays_buildings"],
             "corrections": len(items) - len(lost),
             "placed_with": "© OpenStreetMap contributors, ODbL"}
    files = export.write(export.buildings(feats, geo["px_to_lonlat"]), about, "data/export", stem)
    cfg = yaml.safe_load(Path("config/georef.yaml").read_text())
    osm = georef.load_osm(f"data/osm/{stem}.osm", cfg["area"][stem], cfg["osm_url"])
    png = Path("data/overlay") / f"{stem}_export.png"
    export.overlay(files[0], osm, png)
    n = {k: sum(f["properties"][k] is not None for f in feats) for k in read.FIELDS}
    print(f"{len(feats)} buildings, {len(items) - len(lost)} corrections applied")
    print("With a value: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    if lost:
        print(f"{len(lost)} corrections match no building and are NOT in the files. "
              "The review page lists them.")
    print(*files, png, sep="\n")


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
    p = sub.add_parser("evaluate", help="score against hand labels")
    p.add_argument("sheet")
    p.add_argument("--truth")
    p.set_defaults(fn=cmd_evaluate)
    p = sub.add_parser("label", help="write a page for correcting the hand labels")
    p.add_argument("sheet")
    p.set_defaults(fn=cmd_label)
    a = ap.parse_args()
    a.fn(a)
