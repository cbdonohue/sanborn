#!/usr/bin/env python3
"""Put a whole hands-off run on the map at once.

  python3 add_town.py RESULTS_DIR SCANS.json --site SITE

RESULTS_DIR holds asbury_1890_sNN.geojson per placed sheet. SCANS.json is {"37": [image service address, w, h]}.
Scans are fetched at half size, one request a sheet, two at a time, and kept in --cache.
"""
import argparse, json, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from streets import add_area

ap = argparse.ArgumentParser()
ap.add_argument("results", type=Path)
ap.add_argument("scans", type=Path)
ap.add_argument("--site", type=Path, required=True)
ap.add_argument("--cache", type=Path, default=Path("/tmp/sanborn-scans"))
ap.add_argument("--notes", type=Path, help='{"51": "extra sentence"}')
ap.add_argument("--missing", type=Path, help='{"52": "why it is not on the map"}')
ap.add_argument("--no-streets", action="store_true")
a = ap.parse_args()
a.cache.mkdir(parents=True, exist_ok=True)
scans = json.loads(a.scans.read_text())
notes = json.loads(a.notes.read_text()) if a.notes else {}
here = Path(__file__).resolve().parent

def scan(n):
    url, w, h = scans[n]
    out = a.cache / f"{n}.jpg"
    if not out.exists():
        part = out.with_suffix(".part")
        subprocess.run(["curl", "-sSf", "-m", "120", "--retry", "3", "-o", part, f"{url}/full/{w // 2},/0/default.jpg"], check=True)
        part.rename(out)
    return out

def one(g):
    n = re.search(r"_s(\d+)\.geojson$", g.name)[1]
    img, tmp = scan(n), Path(tempfile.mkdtemp())
    feats = json.loads(g.read_text())["features"]
    check = sum(bool(f["properties"].get("to_check")) for f in feats)
    note = f"Read by the model on 2026-12-30 and not corrected. {check} of its {len(feats)} outlines are marked to check. {notes.get(n, '')}".strip()
    r = subprocess.run([sys.executable, here / "add_sheet.py", g, "--tif", img, "--full-size", "x".join(map(str, scans[n][1:])),
                        "--label", n, "--note", note, "--site", tmp, "--no-streets"], capture_output=True, text=True)
    if r.returncode: return n, None, (r.stderr or r.stdout).strip()[-400:]
    return n, tmp, r.stdout.splitlines()[0]

files = sorted(p for p in a.results.glob("*_s*.geojson") if re.search(r"_s\d+\.geojson$", p.name))
with ThreadPoolExecutor(2) as ex:                # gentle on the library's server
    list(ex.map(lambda p: scan(re.search(r"_s(\d+)\.", p.name)[1]), files))
with ThreadPoolExecutor(4) as ex:
    done = list(ex.map(one, files))
sheets = {s["label"]: s for s in json.loads((a.site / "sheets.json").read_text()) if not s.get("missing")}
bad = 0
for n, tmp, line in done:
    print(line if tmp else f"FAILED {n}: {line}")
    if not tmp: bad += 1; continue
    s = json.loads((tmp / "sheets.json").read_text())[0]
    subprocess.run(["cp", "-r", tmp / s["key"], a.site], check=True)
    sheets[n] = {**{k: v for k, v in sheets.get(n, {}).items() if k == "link"}, **s}
if bad: sys.exit(f"{bad} sheets failed; sheets.json was not changed")
out = sorted(sheets.values(), key=lambda s: int(s["label"]))
if a.missing: out += [{"label": n, "missing": why} for n, why in json.loads(a.missing.read_text()).items()]
(a.site / "sheets.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
if not a.no_streets:
    b = [s["bounds"] for s in sheets.values()]
    w, e = min(x[0][1] for x in b) - .002, max(x[1][1] for x in b) + .003
    s_, n_ = min(x[0][0] for x in b) - .0015, max(x[1][0] for x in b) + .0015
    today = {}
    for i in range(3):
        for j in range(3):
            add_area(today, w + (e - w) * i / 3, s_ + (n_ - s_) * j / 3, w + (e - w) * (i + 1) / 3, s_ + (n_ - s_) * (j + 1) / 3)
    (a.site / "today.json").write_text(json.dumps(today, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(sheets), "sheets on the map")
