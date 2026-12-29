"""Score predicted footprints against hand labels (one-to-one match at IoU 0.5)."""
import numpy as np
from scipy.optimize import linear_sum_assignment
from shapely.geometry import box, shape
from shapely.ops import unary_union


def same(field, a, b):
    """Uses match as a set: order, capitals and spacing do not matter."""
    if field == "use" and a and b:
        a, b = ({"".join(w.lower().split()) for w in v.split(";")} for v in (a, b))
    return a == b


def score(pred, truth, iou_min=0.5):
    """pred/truth: GeoJSON features in pixels, all in one block."""
    tp = [shape(f["geometry"]).buffer(0) for f in truth]
    pp = [shape(f["geometry"]).buffer(0) for f in pred]
    iou = np.zeros((len(pp), len(tp)))
    for i, a in enumerate(pp):
        for j, b in enumerate(tp):
            if box(*a.bounds).intersects(box(*b.bounds)):
                inter = a.intersection(b).area
                iou[i, j] = inter / (a.area + b.area - inter)
    rows, cols = linear_sum_assignment(-iou)
    hits = [(i, j) for i, j in zip(rows, cols) if iou[i, j] >= iou_min]

    def exact(field):
        """Only where the label has a value; a null prediction counts as wrong."""
        if not any(field in f["properties"] for f in pred):
            return None               # stage 2 has not run
        pairs = [(pred[i]["properties"].get(field), truth[j]["properties"][field])
                 for i, j in hits if truth[j]["properties"].get(field) is not None]
        return sum(same(field, a, b) for a, b in pairs) / len(pairs) if pairs else None

    def invented(field):
        """Values given where the label says there is nothing to read."""
        return sum(pred[i]["properties"].get(field) is not None
                   and truth[j]["properties"].get(field) is None for i, j in hits)

    return {
        "stories_invented": invented("stories"), "use_invented": invented("use"),
        "predicted": len(pp), "labelled": len(tp), "matched": len(hits),
        "precision": len(hits) / max(len(pp), 1),
        "recall": len(hits) / max(len(tp), 1),
        "mean_iou": float(np.mean([iou[h] for h in hits])) if hits else 0.0,
        "material": exact("material"),
        "stories": exact("stories"), "use": exact("use"),
        "missed": [truth[j]["properties"]["id"] for j in range(len(tp))
                   if j not in {h[1] for h in hits}],
        "extra": [pred[i]["properties"]["id"] for i in range(len(pp))
                  if i not in {h[0] for h in hits}],
        "labels_verified": sum(bool(f["properties"].get("verified")) for f in truth),
    }


def in_block(pred, truth):
    """Predictions that belong to the labelled block: centre inside its hull."""
    hull = unary_union([shape(f["geometry"]).buffer(0) for f in truth]).convex_hull
    return [f for f in pred
            if hull.contains(shape(f["geometry"]).representative_point())]
