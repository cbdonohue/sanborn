"""Today's streets, buildings and water from OpenStreetMap, collected in today.json."""
import urllib.request
import xml.etree.ElementTree as ET

ROADS = {"trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "living_street",
         "pedestrian", "primary_link", "secondary_link"}


def join(parts):
    """Ways joined end to end into as few lines as possible."""
    parts, out = [list(p) for p in parts], []
    while parts:
        g = parts.pop(0)
        grew = True
        while grew and g[0] != g[-1]:
            grew = False
            for q in parts:
                if q[0] == g[-1]: g += q[1:]
                elif q[-1] == g[-1]: g += q[::-1][1:]
                elif q[-1] == g[0]: g = q + g[1:]
                elif q[0] == g[0]: g = q[::-1] + g[1:]
                else: continue
                parts.remove(q); grew = True
                break
        out.append(g)
    return out


def add_area(today, w, s, e, n):
    for k in ("streets", "buildings", "water", "beach"):
        today.setdefault(k, {})
    url = f"https://api.openstreetmap.org/api/0.6/map?bbox={w:.5f},{s:.5f},{e:.5f},{n:.5f}"
    req = urllib.request.Request(url, headers={"User-Agent": "sanborn-browser-map/1"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=120).read())
    tags = lambda x: {t.get("k"): t.get("v") for t in x.findall("tag")}
    node = {x.get("id"): (round(float(x.get("lon")), 6), round(float(x.get("lat")), 6)) for x in root.iter("node")}
    way = {}
    for y in root.iter("way"):
        t, i = tags(y), y.get("id")
        g = way[i] = [node[m.get("ref")] for m in y.findall("nd") if m.get("ref") in node]
        if len(g) < 2: continue
        if t.get("natural") == "beach" and g[0] == g[-1]: today["beach"][i] = g
        if t.get("highway") in ROADS: today["streets"][i] = {"n": t.get("name"), "g": g}
        elif t.get("building"): today["buildings"][i] = g
        elif t.get("natural") == "water": today["water"][i] = g
    for r in root.iter("relation"):
        if tags(r).get("natural") != "water": continue
        outer = [way[m.get("ref")] for m in r.findall("member") if m.get("role") != "inner" and len(way.get(m.get("ref"), [])) > 1]
        for k, g in enumerate(join(outer)):
            if g[0] == g[-1]: today["water"][f"r{r.get('id')}-{k}"] = g
    # the ocean: OpenStreetMap has no coastline here, so everything east of the largest beach's water side
    if today["beach"]:
        g = max(today["beach"].values(), key=lambda g: max(p[1] for p in g) - min(p[1] for p in g))[:-1]
        a = max(range(len(g)), key=lambda i: g[i][1])
        g = g[a:] + g[:a]
        b = min(range(len(g)), key=lambda i: g[i][1])
        sides = g[:b + 1], (g[b:] + g[:1])[::-1]
        shore = max(sides, key=lambda c: sum(p[0] for p in c) / len(c))
        far = max(p[0] for p in shore) + .05
        today["water"]["ocean"] = [*shore, (far, shore[-1][1]), (far, shore[0][1])]
