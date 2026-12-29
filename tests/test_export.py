"""The exported files: right place, right values, empty where nothing was read."""
import json

import numpy as np
import pyogrio
import shapely

from sanborn import export, review

M = [[1e-6, 2e-7, -74.0], [2e-7, -1e-6, 40.0]]          # px to lon, lat


def test_files_agree_and_keep_sources(tmp_path):
    ring = [[100, 200], [300, 200], [300, 500], [100, 500], [100, 200]]
    p = {"id": "s-0001", "sheet": "s.tif", "bbox_px": [100, 200, 300, 500], "material": "frame",
         "material_confidence": 0.9, "material_model": "color-v1", "read_model": "m",
         "use": "café; \"store\"", "use_confidence": 0.7, "stories": None,
         "stories_confidence": None, "name": None, "name_confidence": None, "address": "717",
         "address_confidence": 0.9}
    one = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}, "properties": p}
    far = [[x + 1000, y] for x, y in ring]
    two = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [far]},
           "properties": {k: p[k] for k in list(p)[:6]} | {"id": "s-0002"}}       # never read
    fix = {"id": "c1", "replaces": [ring], "results": [{"ring": None, "set": {"address": "111"}}]}
    feats, lost = review.apply([one, two], [fix])
    files = export.write(export.buildings(feats, M), {"sheet": "s.tif", "n": 1}, tmp_path, "s")
    assert not lost and sorted(f.name for f in tmp_path.iterdir()) == ["s.geojson", "s.gpkg"]
    assert json.loads(files[0].read_text())["about"]["n"] == 1
    for path in files:
        info, _, geom, cols = pyogrio.raw.read(path, layer="buildings")
        got = dict(zip(info["fields"], cols))
        assert info["crs"] == "EPSG:4326" and list(got) == list(export.TYPES)
        i, j = list(got["id"]).index("s-0001"), list(got["id"]).index("s-0002")
        assert (got["address"][i], got["address_model"][i], got["address_machine"][i],
                got["address_confidence"][i]) == ("111", "human", "717", 1)
        assert (got["use"][i], got["use_model"][i], got["use_confidence"][i]) == (
            'café; "store"', "m", 0.7)
        assert got["stories"][i] is None or np.isnan(got["stories"][i])
        assert got["name"][i] is None
        assert got["read_model"][i] == "m" and got["read_model"][j] is None
        assert [got[k][i] for k in export.BOX] == [100, 200, 300, 500]
        g = shapely.from_wkb(geom[i])
        want = [[-74 + 1e-6 * x + 2e-7 * y, 40 + 2e-7 * x - 1e-6 * y] for x, y in ring]
        assert shapely.hausdorff_distance(g, shapely.Polygon(want)) < 2e-8
        assert g.exterior.is_ccw
