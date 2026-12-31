"""Deciding a value from several readings without a person, and checking street numbers.

The rule: a doubtful value is kept only when two readings agree. Otherwise it is left blank,
and every reading stays on record. One exception: a street number that a single look saw, with
the others blank, is kept and marked to check.
"""
import re

from . import review
from .read import FIELDS, wants_second_look


# ---------------------------------------------------------------- the printed street index

class Index:
    """The number ranges sheet 34 prints for each sheet."""

    def __init__(self, cfg):
        self.ranges = {}
        for sheet, streets in cfg["ranges"].items():
            out = self.ranges[str(sheet)] = []
            for street, v in streets.items():
                for r in v if isinstance(v, list) else [v]:
                    lo, hi = (int(n) for n in r.rstrip("*").split("-"))
                    out.append((street, lo, hi, r.endswith("*")))

    def streets(self, sheet, n):
        """Streets on the sheet that can have this number. A starred range is one side only."""
        return [s for s, lo, hi, one in self.ranges.get(str(sheet).rstrip("b"), [])
                if lo <= n <= hi and not (one and (n - lo) % 2)]

    def arbitrary(self, sheet, numbers):
        """Numbers Sanborn made up: they run 1, 2, 3 and start again on each block. Numbers under
        100 are real only where the index prints such a range for the sheet, and streets without
        real numbers have no range at all."""
        sheet = str(sheet).rstrip("b")        # an inset map shares its sheet's index
        if sheet not in self.ranges or not numbers:
            return False
        return not self.ranges[sheet] or max(numbers) < 100 and not any(
            self.streets(sheet, n) for n in numbers)


def split_lots(p, sheet, index):
    """Move an arbitrary number out of the address, so nobody takes it for a street number."""
    p.setdefault("lot", None)
    p.setdefault("lot_confidence", None)
    if p.get("address") and index.arbitrary(sheet, review.numbers(p["address"])):
        p |= {"lot": p["address"], "lot_confidence": p["address_confidence"],
              "address": None, "address_confidence": None}


# ---------------------------------------------------------------- comparing readings

def same_key(field, v):
    """Two readings agree when these are equal."""
    if v is None:
        return None
    if field == "stories":
        return float(v)
    if field == "address":
        return tuple(sorted(re.findall(r"\d+(?: 1/2)?", v))) or v.strip()
    parts = [re.sub(r"[^a-z0-9& ]", "", t.casefold()).strip() for t in v.split(";")]
    return tuple(sorted({re.sub(r"\s+", " ", t) for t in parts if t}))


def decide(field, looks):
    """looks: [(value, confidence)], first look first. Returns (value, confidence, settled).
    One look stands on its own. With more, a value or a blank needs two that agree."""
    if len(looks) == 1:
        return *looks[0], True
    keys = [same_key(field, v) for v, _ in looks]
    if field == "address" and looks[0][0] and len(looks) > 2 and all(
            isinstance(k, tuple) and set(k) > set(keys[0]) for k in keys[1:]):
        return *looks[0], True                # the wider pictures only add the number next door
    for i, k in enumerate(keys):
        if k is not None and keys.count(k) > 1:
            return looks[i][0], max(c or 0 for (_, c), o in zip(looks, keys) if o == k), True
    if field == "address" and (i := read_once(looks)):
        return *looks[i], len(looks) > 2
    return None, None, all(k is None for k in keys) or len(looks) > 2


def read_once(looks):
    """Which later look alone saw a number, or None. Those are kept,
    marked to check: the closest picture often leaves the number out, which does not
    contradict the look that saw it."""
    got = [i for i, (v, _) in enumerate(looks) if v is not None]
    return got[0] if len(looks) > 1 and len(got) == 1 and got[0] else None


def add_look(p, field, value, confidence):
    """Record one more reading of a field, and set the field to what the readings settle."""
    looks = p.setdefault("looks", {})
    if field not in looks:
        lot = field == "address" and p.get("lot") is not None
        first = p["lot" if lot else field], p["lot_confidence" if lot else field + "_confidence"]
        looks[field] = [list(first)]
    looks[field].append([value, confidence])
    v, c, _ = decide(field, looks[field])
    p |= {field: v, field + "_confidence": c}
    if field == "address":
        p |= {"lot": None, "lot_confidence": None}


def unsettled(p):
    return [f for f, v in p.get("looks", {}).items() if not decide(f, v)[2]]


# ---------------------------------------------------------------- what needs another look

def misfits(feats, sheet, index):
    """{id: [reason]} for street and lot numbers that do not fit what is around them."""
    out = {}
    views = [review.machine_view(f) for f in feats]
    for i, why in review.flags(views).items():
        got = [t for _, t in why if t.startswith("Street number")]
        if got:
            out[i] = got
    lots = []
    for f in views:
        p = f["properties"]
        lots.append({"properties": p | {"address": p.get("lot"), "address_model": "m"}})
    for i, why in review.flags(lots).items():
        got = [t for _, t in why if "does not fit" in t]
        if got:
            out.setdefault(i, []).append(got[0].replace("Street number", "Lot number"))
    rows = []
    for f in feats:
        x0, y0, x1, y1 = f["properties"]["bbox_px"]
        rows.append((f["properties"]["id"], (x0 + x1) / 2, (y0 + y1) / 2,
                     review.numbers(f["properties"]["address"])))
    for i, (n, p, q) in out_of_order(rows).items():
        out.setdefault(i, []).append(f"Street number {n} stands between {p} and {q}")
    for (i, x, y, own), f in zip(rows, feats):
        looks = f["properties"].get("looks", {}).get("address")
        if own and looks and looks[0][0] is None and any(
                o == own and j != i and max(abs(u - x), abs(v - y)) < 500 for j, u, v, o in rows):
            out.setdefault(i, []).append("Street number found late, and a neighbor has the same")
    for f in feats:
        p = f["properties"]
        bad = [n for n in review.numbers(p["address"])
               if str(sheet).rstrip("b") in index.ranges and not index.streets(sheet, n)]
        if bad:
            out.setdefault(p["id"], []).append(
                f"Street number {', '.join(map(str, bad))} is outside the ranges the map's own "
                "index gives for this sheet")
    return out


def out_of_order(rows, reach=650, aside=130, step=24):
    """{id: (number, one side, other side)}: numbers that do not lie between those of the next
    houses on either side. rows: [(id, x, y, [number])], the middle of each building in pixels."""
    out = {}
    for i, x, y, own in rows:
        for a in (0, 1):                      # neighbors to the left and right, or above and below
            near = {}
            for j, u, v, other in rows:
                d = (u - x, v - y)
                if j == i or len(own) != 1 or len(other) != 1 or (own[0] - other[0]) % 2 \
                        or abs(d[1 - a]) > aside or not 0 < abs(d[a]) < reach:
                    continue
                side = d[a] > 0
                if side not in near or abs(d[a]) < near[side][0]:
                    near[side] = abs(d[a]), other[0]
            if len(near) == 2:
                p, q = near[False][1], near[True][1]
                if p != q and abs(p - q) <= step and not min(p, q) <= own[0] <= max(p, q):
                    out[i] = own[0], p, q
    return out


def second_looks(feats, sheet, index):
    """({ids to ask for the number}, {ids to ask for everything else})"""
    odd, number, rest = misfits(feats, sheet, index), set(), set()
    for f in feats:
        p = f["properties"]
        if p.get("read_model") is None or p.get("read_error"):
            continue
        n = "lot" if p.get("lot") else "address"
        if p["id"] in odd or (p[n] is not None and (p[n + "_confidence"] or 0) < review.LOW) or \
                (p.get("lot") is None and wants_second_look(p, False)):
            number.add(p["id"])
        if doubtful(p):
            rest.add(p["id"])
    return number, rest


def doubtful(p):
    """Fields other than the number that were read with low confidence, or no story count."""
    out = [k for k in FIELDS if k != "address" and p[k] is not None
           and (p[k + "_confidence"] or 0) < review.LOW]
    return out + (["stories"] if p["stories"] is None else [])


def to_check(feats, sheet, index):
    """{id: [reason]}: everything a person should look at after the run."""
    out = misfits(feats, sheet, index)
    for f in feats:
        p = f["properties"]
        why = out.setdefault(p["id"], [])
        if p.get("read_error"):
            why.append("The model gave no usable answer")
        for k, looks in p.get("looks", {}).items():
            if p[k] is None and not (k == "address" and p.get("lot")) and \
                    any(v is not None for v, _ in looks):
                seen = ", ".join("nothing" if v is None else f"{v:g}" if k == "stories" else v
                                 for v, _ in looks)
                why.append(f"Readings of the {k} disagree: {seen.replace('; ', ' and ')}")
        if p.get("lot") and re.search(r" 1/\d", p["lot"]):
            why.append("Lot number with a fraction: probably a street number read short")
        if (p["address"] or p.get("lot")) and read_once(p.get("looks", {}).get("address", [])):
            why.append("Number read only once")
        first = p.get("looks", {}).get("address", [[None]])[0][0]
        now = p["address"]
        later = [v for v, _ in p.get("looks", {}).get("address", [])[1:] if v is not None]
        if first is not None and now is not None and same_key("address", first) == \
                same_key("address", now) and len(later) > 1 and all(
                    same_key("address", v) != same_key("address", now) for v in later):
            why.append(f"Later looks also saw another number: {later[0].replace('; ', ' and ')}")
        if first is not None and now is not None and \
                same_key("address", first) != same_key("address", now):
            # a wider picture can also take in the number next door
            why.append(f"Number changed on a later look: first read as {first.replace('; ', ' and ')}")
        if p.get("lot") is None and not any("address" in w for w in why) and \
                p.get("read_model") and wants_second_look(p, False):
            why.append("A house or shop with no number")
        if p["stories"] is None and p.get("read_model") and not any("stories" in w for w in why):
            why.append("No story count read")
        for k in FIELDS:
            c = p[k + "_confidence"]
            if p[k] is not None and c is not None and c < review.LOW:
                why.append(f"Low confidence in {k}: {c:.2f}")
    return {i: w for i, w in out.items() if w}
