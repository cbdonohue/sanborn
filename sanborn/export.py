"""Stage 5: the corrected buildings in longitude and latitude, as GIS files."""
import json
import os
from pathlib import Path

import cv2
import numpy as np
import pyogrio
import shapely
from shapely.geometry import mapping

from .review import ALL, poly_of

BOX = ("px_left", "px_top", "px_right", "px_bottom")
TYPES = {"id": str, "sheet": str} | dict.fromkeys(BOX, int)
for _k in ALL:
    _t = float if _k == "stories" else str
    TYPES |= {_k: _t, _k + "_confidence": float, _k + "_model": str, _k + "_machine": _t}
TYPES |= {"read_model": str, "read_error": str, "review": str}
# what the hands-off run adds: made-up lot numbers, why to check, and every reading of a doubtful value
MORE = TYPES | {"lot": str, "lot_confidence": float, "to_check": str, "readings": str}


def buildings(feats, px_to_lonlat, types=TYPES):
    """Flat GeoJSON features. The sheet's pixel box stays; the shape goes on the map."""
    m, out = np.array(px_to_lonlat, float), []
    for f in feats:
        p = f["properties"]
        shape = shapely.transform(poly_of(f["geometry"]["coordinates"][0]),
                                  lambda xy: np.round(xy @ m[:, :2].T + m[:, 2], 8))
        values = p | dict(zip(BOX, p["bbox_px"]))
        out.append({"type": "Feature", "id": p["id"],
                    "geometry": mapping(shapely.orient_polygons(shape)),
                    "properties": {k: t(values[k]) if values.get(k) is not None else None
                                   for k, t in types.items()}})
    return out


def write(feats, about, folder, stem, types=TYPES, crs="EPSG:4326"):
    """Both files, each swapped in whole so a failed run leaves the old one."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    gj, gp = folder / f"{stem}.geojson", folder / f"{stem}.gpkg"
    tmp = folder / f"{stem}.tmp.geojson"
    rows = ",\n".join(json.dumps(f, ensure_ascii=False) for f in feats)
    tmp.write_text(f'{{"type": "FeatureCollection", "name": "buildings",\n"about": '
                   f'{json.dumps(about, ensure_ascii=False)},\n"features": [\n{rows}\n]}}\n',
                   encoding="utf-8")
    os.replace(tmp, gj)

    shapes = [shapely.geometry.shape(f["geometry"]) for f in feats]
    data, blank = [], []
    for k, t in types.items():
        v = [f["properties"][k] for f in feats]
        blank.append(np.array([x is None for x in v]))
        data.append(np.array(v, object) if t is str
                    else np.array([0 if x is None else x for x in v], t))
    tmp = folder / f"{stem}.tmp.gpkg"
    tmp.unlink(missing_ok=True)
    single = all(s.geom_type == "Polygon" for s in shapes)
    pyogrio.raw.write(tmp, shapely.to_wkb(np.array(shapes, object)), data, list(types),
                      field_mask=blank, layer="buildings", driver="GPKG", crs=crs,
                      geometry_type="Polygon" if single else "Unknown",
                      layer_metadata={k: v if isinstance(v, str) else json.dumps(v)
                                      for k, v in about.items()})
    os.replace(tmp, gp)
    return gj, gp


COLORS = {"frame": (236, 208, 84), "brick": (232, 150, 160), "frame_special": (130, 175, 110)}


def overlay(geojson, osm, path):
    """The exported file, read back and drawn north up over today's streets and buildings."""
    feats = json.loads(Path(geojson).read_text(encoding="utf-8"))["features"]
    polys = [(p, f["properties"]["material"]) for f in feats
             for p in shapely.get_parts(shapely.geometry.shape(f["geometry"]))]
    rings = [(osm.to_ft(np.array(p.exterior.coords)), COLORS.get(k, (150, 150, 150)))
             for p, k in polys]
    xy = np.concatenate([r for r, _ in rings])
    lo, hi, k = xy.min(0) - 60, xy.max(0) + 60, 2.0          # pixels per foot
    w, h = ((hi - lo) * k).astype(int)
    im = np.full((h, w, 3), 255, np.uint8)
    at = lambda g: np.round((g - lo) * [k, -k] + [0, h]).astype(np.int32)
    for _, g in osm.streets:
        cv2.polylines(im, [at(g)], False, (205, 205, 205), 14, cv2.LINE_AA)
    for g, c in rings:
        cv2.fillPoly(im, [at(g)], c)
        cv2.polylines(im, [at(g)], True, (60, 60, 60), 1, cv2.LINE_AA)
    for g in osm.buildings:
        cv2.polylines(im, [at(g)], True, (200, 0, 0), 2, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), im[..., ::-1])
