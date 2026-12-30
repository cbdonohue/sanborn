"""Stage 2: crop each building, turn it upright, and have a vision model read it.

A reader is any object with `model`, `estimate(sizes)` and `read(png) -> Reply`.
Add another one by writing that class and listing it in READERS.
"""
import base64
import hashlib
import json
import math
import re
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import cv2
import numpy as np
from pydantic import BaseModel, ConfigDict, ValidationError

FIELDS = ("use", "stories", "name", "address")


class Reading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use: str | None
    use_confidence: float | None
    stories: float | None
    stories_confidence: float | None
    name: str | None
    name_confidence: float | None
    address: str | None
    address_confidence: float | None


class AddressReading(BaseModel):
    """The second look: only the street number, in a wider crop."""
    model_config = ConfigDict(extra="forbid")
    address: str | None
    address_confidence: float | None


@dataclass
class Reply:
    reading: BaseModel | None      # None: no usable answer, never a guess
    model: str                   # the model that actually answered
    cost: float = 0.0
    error: str | None = None


class StopRun(Exception):
    """Something every further call would hit too: bad key, no server, no credit."""


# ---------------------------------------------------------------- crops

def tilt(poly):
    """Smallest turn, in degrees, that squares the outline with the image axes."""
    p = np.asarray(poly, float)
    d = np.diff(p, axis=0)
    # edges at 0, 90, 180 and 270 degrees all vote for the same turn
    v = (np.hypot(d[:, 0], d[:, 1]) * np.exp(4j * np.arctan2(d[:, 1], d[:, 0]))).sum()
    return math.degrees(np.angle(v)) / 4


def crop_building(rgb, poly, cfg):
    """Upright crop with the building outlined. Returns the image and source bbox."""
    p, m = np.asarray(poly, float), cfg["margin_px"]
    deg = tilt(p)
    rot = cv2.getRotationMatrix2D(tuple(p.mean(0)), deg, 1.0)
    q = p @ rot[:, :2].T + rot[:, 2]
    lo, hi = q.min(0) - m, q.max(0) + m
    size = hi - lo
    s = min(cfg["scale"], cfg["max_edge_px"] / size.max())
    rot[:, 2] -= lo
    rot *= s
    w, h = (int(round(v)) for v in size * s)
    out = cv2.warpAffine(rgb, rot, (w, h), flags=cv2.INTER_CUBIC,
                         borderValue=(255, 255, 255))
    # draw the outline just outside the walls so it hides no lettering
    mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(mask, [np.round((q - lo) * s).astype(np.int32)], 1)
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)
    out[(cv2.dilate(mask, k(9)) > 0) & (cv2.dilate(mask, k(5)) == 0)] = (230, 0, 200)
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], float)
    back = (corners - rot[:, 2]) @ np.linalg.inv(rot[:, :2]).T
    H, W = rgb.shape[:2]
    x0, y0 = np.maximum(np.floor(back.min(0)), 0)
    x1, y1 = np.minimum(np.ceil(back.max(0)), [W, H])
    return out, [int(x0), int(y0), int(x1), int(y1)], round(deg, 1)


def to_png(img):
    return cv2.imencode(".png", img[..., ::-1])[1].tobytes()


# ---------------------------------------------------------------- readers

class ClaudeReader:
    def __init__(self, cfg, prompt, client=None, schema=Reading):
        self.model, self.prompt, self.cfg, self.schema = cfg["model"], prompt, cfg, schema
        self._client = client

    @property
    def client(self):
        if self._client is None:          # so an estimate needs no key
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def price(self, tokens_in, tokens_out):
        return (tokens_in * self.cfg["input_price"]
                + tokens_out * self.cfg["output_price"]) / 1e6

    def estimate(self, sizes):
        """(low, high) in USD. An image costs one token per 28 x 28 px patch."""
        # 3 characters a token is on the safe side; the rest covers the answer schema.
        # Measured on sheet 35: about 1,550 tokens besides the picture
        text = len(self.prompt) / 3 + 750
        tokens_in = sum(math.ceil(w / 28) * math.ceil(h / 28) + text for w, h in sizes)
        return tuple(self.price(tokens_in, n * len(sizes))
                     for n in self.cfg["output_tokens"])

    def read(self, png):
        import anthropic
        try:
            r = self.client.messages.parse(
                model=self.model, max_tokens=4000,
                output_config={"effort": self.cfg["effort"]}, output_format=self.schema,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {
                        "type": "base64", "media_type": "image/png",
                        "data": base64.b64encode(png).decode()}},
                    {"type": "text", "text": self.prompt}]}])
        except ValidationError as e:      # cut-off answer: billed, amount unknown
            return Reply(None, self.model, self.price(3000, 4000), f"bad answer: {e}"[:200])
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
            raise StopRun(f"{type(e).__name__}: {e}") from e
        cost = self.price(r.usage.input_tokens, r.usage.output_tokens)
        if r.stop_reason != "end_turn" or r.parsed_output is None:
            return Reply(None, r.model, cost, f"no answer: {r.stop_reason}")
        return Reply(r.parsed_output, r.model, cost)


class OllamaReader:
    def __init__(self, cfg, prompt, schema=Reading):
        self.model, self.url, self.prompt, self.schema = cfg["model"], cfg["url"], prompt, schema

    def estimate(self, sizes):
        return 0.0, 0.0

    def read(self, png):
        body = {"model": self.model, "stream": False, "options": {"temperature": 0},
                "format": self.schema.model_json_schema(),
                "messages": [{"role": "user", "content": self.prompt,
                              "images": [base64.b64encode(png).decode()]}]}
        req = urllib.request.Request(self.url + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as f:
                text = json.load(f)["message"]["content"]
        except OSError as e:
            raise StopRun(f"Ollama at {self.url}: {e}") from e
        try:
            return Reply(self.schema.model_validate_json(text), self.model)
        except ValidationError as e:
            return Reply(None, self.model, error=f"bad answer: {e}"[:200])


READERS = {"claude": ClaudeReader, "ollama": OllamaReader}


def make_reader(cfg, name, address_only=False):
    r = cfg["readers"][name]
    if address_only:
        return READERS[r["kind"]](r, cfg["address_prompt"], schema=AddressReading)
    return READERS[r["kind"]](r, cfg["prompt"])


# ---------------------------------------------------------------- running

def wants_second_look(p, odd):
    """A house or shop with no number read, or a number that does not fit the neighbors.
    Stables and sheds have theirs printed close by, so the first crop shows it."""
    if p.get("read_error") or p.get("read_model") is None:
        return False
    if p["address"] is not None:
        return odd
    return p["use"] is not None and not re.search(r"stable|shed|livery|carriage|kitchen", p["use"])


def take_second_look(p, rec, bbox):
    """Fold the wider reading into a building. Two answers that disagree go to review."""
    old, new = p["address"], rec["address"]
    p |= {"address_crop_bbox_px": bbox, "address_first_look": old}
    if new is None:
        if old is not None:
            p["address_confidence"] = min(p["address_confidence"] or 0, 0.5)
        return
    p |= {"address": new, "address_confidence": rec["address_confidence"]}
    if old is not None and old != new:
        p["address_confidence"] = min(p["address_confidence"] or 0, 0.5)


def cache_key(reader, png):
    """Same crop, prompt, answer format and model settings: same answer."""
    settings = json.dumps([getattr(reader, "cfg", {}).get("effort"), reader.model,
                           reader.prompt,
                           getattr(reader, "schema", Reading).model_json_schema()])
    return hashlib.sha256(settings.encode() + png).hexdigest()[:20]


def clean(reading):
    """Blank text and values without support become null."""
    out = {}
    for f in (f for f in FIELDS if hasattr(reading, f)):
        v, c = getattr(reading, f), getattr(reading, f + "_confidence")
        if isinstance(v, str):
            v = v.strip() or None
        if f == "stories" and v is not None and not 0 < v <= 12:
            v = None
        out[f] = v
        out[f + "_confidence"] = None if v is None or c is None else min(max(c, 0), 1)
    return out


def run(reader, jobs, cache_dir, max_cost, workers=4):
    """jobs: {id: png}. Returns ({id: record}, spent, reason it stopped or None).
    Each answer is saved as it arrives, so a stopped run resumes where it was."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    lock, done = threading.Lock(), {}
    state = {"spent": 0.0, "stop": None}

    def one(item):
        i, png = item
        path = cache_dir / f"{cache_key(reader, png)}.json"
        if path.exists():
            done[i] = json.loads(path.read_text())
            return
        with lock:
            if state["stop"] is None and state["spent"] >= max_cost > 0:
                state["stop"] = f"reached the ${max_cost:.2f} limit"
            if state["stop"]:
                return
        try:
            reply = reader.read(png)
        except StopRun as e:
            with lock:
                state["stop"] = state["stop"] or str(e)
            return
        with lock:
            state["spent"] += reply.cost
        rec = {"read_model": reply.model, "read_error": reply.error}
        if reply.reading is not None:
            rec |= clean(reply.reading)
            path.write_text(json.dumps(rec))
        else:                             # not cached, so the next run tries again
            rec |= {k: None for f in FIELDS for k in (f, f + "_confidence")}
        done[i] = rec

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs.items()))
    return done, state["spent"], state["stop"]
