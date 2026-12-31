"""Lay values checked by eye over a volume's exports. Costs nothing.

    uv run python tools/apply_values.py data/checks/asbury_1905.csv data/export OUT

Each row of the CSV is one building and one field; an empty value means nothing of the kind is
printed. A street number takes the place of a lot number. The old value stays in <field>_machine.
OUT gets the GeoJSON and GeoPackage of every sheet and of the town.
"""
import csv
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sanborn.export import MORE, write  # noqa: E402

BY = "claude-opus-5-6, checked on the scan"


def fix(p, field, value):
    if field != "lot":                       # a lot has no columns for its history
        p[f"{field}_machine"], p[f"{field}_model"] = p.get(field), BY
    if field == "address" and p.get("lot"):
        p["address_machine"], p["lot"], p["lot_confidence"] = f"lot {p['lot']}", None, None
    p[field] = (float(value) if field == "stories" else value) if value else None
    p[f"{field}_confidence"] = None
    p["review"], p["to_check"] = "checked", None


def main(table, exports, out):
    rows = {}
    for r in csv.DictReader(open(table, encoding="utf-8")):
        rows.setdefault(r["id"], []).append((r["field"], r["value"]))
    Path(out).mkdir(parents=True, exist_ok=True)
    seen, volume = set(), Path(table).stem
    for path in sorted(Path(exports).glob(f"{volume}_*.geojson")):
        d, hit = json.loads(path.read_text(encoding="utf-8")), False
        for f in d["features"]:
            for field, value in rows.get(f["properties"]["id"], []):
                fix(f["properties"], field, value)
                seen.add(f["properties"]["id"])
                hit = True
        if hit:
            write(d["features"], d["about"], out, path.stem, MORE)
        else:
            for p in (path, path.with_suffix(".gpkg")):
                shutil.copy(p, Path(out) / p.name)
    if missing := set(rows) - seen:
        raise SystemExit(f"Not in the exports: {sorted(missing)}")
    print(f"{len(seen)} buildings corrected")


if __name__ == "__main__":
    main(*sys.argv[1:4])
