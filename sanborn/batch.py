"""Reading many crops through the Batch API: half price, answers within a day.

The cap holds in the worst case. Before a batch goes out, every request in it is counted at
the most it could cost, and only as many go out as still fit. Every batch is written down
before it is sent, so a run that dies picks its answers up instead of paying twice.
"""
import base64
import datetime
import json
import math
import os
import time
from pathlib import Path

from pydantic import ValidationError

from .read import FIELDS, StopRun, clean

DISCOUNT = 0.5
MAX_BYTES, MAX_REQUESTS = 180_000_000, 5000


class CapReached(StopRun):
    """No room for the rest. `got` holds a record for every crop, empty for those not read."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class Ledger:
    """Every batch of the run and what it cost, in one file."""

    def __init__(self, path):
        self.path = Path(path)
        self.batches = json.loads(self.path.read_text()) if self.path.exists() else []

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with open(tmp, "w") as f:
            json.dump(self.batches, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    @property
    def spent(self):
        return sum(b["cost"] for b in self.batches if b["cost"] is not None)

    @property
    def held(self):
        """The most that batches still out could cost."""
        return sum(b["most"] for b in self.batches if b["cost"] is None)

    def open(self):
        return [b for b in self.batches if b["cost"] is None]


def most(reader, size, max_tokens):
    """The most one request can cost: a generous count of the input, and a full answer."""
    tokens = math.ceil(size[0] / 28) * math.ceil(size[1] / 28) + len(reader.prompt) / 2 + 1500
    return reader.price(tokens, max_tokens) * DISCOUNT


def request(reader, key, png, max_tokens):
    from anthropic import transform_schema
    return {"custom_id": key, "params": {
        "model": reader.model, "max_tokens": max_tokens,
        "output_config": {"effort": reader.cfg["effort"], "format": {
            "type": "json_schema", "schema": transform_schema(reader.schema)}},
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.b64encode(png).decode()}},
            {"type": "text", "text": reader.prompt}]}]}}


class Runner:
    def __init__(self, client, ledger, cache, cap, cfg, log=print, sleep=time.sleep):
        self.client, self.ledger, self.cache, self.cap = client, ledger, Path(cache), cap
        self.cfg, self.log, self.sleep = cfg, log, sleep
        self.failed = {}                      # key: why there is no answer
        self.cache.mkdir(parents=True, exist_ok=True)

    def answer(self, key):
        path = self.cache / f"{key}.json"
        return json.loads(path.read_text()) if path.exists() else None

    # -------------------------------------------------- talking to the API

    def call(self, f, *a, **k):
        """Waits out a lost connection or a busy server. A bad key or no credit stops the run."""
        import anthropic
        for wait in self.cfg["retry_waits_s"] + [None]:
            try:
                return f(*a, **k)
            except anthropic.APIStatusError as e:
                if wait is None or (e.status_code < 500 and e.status_code not in (408, 409, 429)):
                    raise StopRun(f"{type(e).__name__}: {e}") from e
                self.log(f"  the API answered {e.status_code}, trying again in {wait} s")
            except anthropic.APIConnectionError as e:
                if wait is None:
                    raise StopRun(f"no connection: {e}") from e
                self.log(f"  no connection, trying again in {wait} s")
            self.sleep(wait)

    def find_lost(self):
        """A batch written down but without an id: the run died while sending it. It may or
        may not have reached the API, so look before anything is sent again."""
        for b in [b for b in self.ledger.open() if b["id"] is None]:
            known = {v["id"] for v in self.ledger.batches}
            since = datetime.datetime.fromisoformat(b["at"]) - datetime.timedelta(minutes=5)

            def look():
                for r in self.client.messages.batches.list(limit=100):
                    if r.created_at < since:
                        return None
                    n = r.request_counts
                    if r.id not in known and len(b["keys"]) == (
                            n.processing + n.succeeded + n.errored + n.canceled + n.expired):
                        return r.id
            b["id"] = self.call(look)
            if b["id"] is None:
                self.ledger.batches.remove(b)
            self.ledger.save()

    def send(self, name, reader, group, make):
        """group: [(key, most)]"""
        entry = {"id": None, "at": now(), "model": reader.model, "reader": name,
                 "keys": [k for k, _ in group],
                 "most": round(sum(m for _, m in group), 4), "cost": None}
        body = [request(reader, k, make(k), self.cfg["max_tokens"]) for k, _ in group]
        self.ledger.batches.append(entry)
        self.ledger.save()
        # sent once and never blindly again: a lost reply is looked up, not repeated
        import anthropic
        try:
            sent = self.client.with_options(max_retries=0).messages.batches.create(requests=body)
            entry["id"] = sent.id
        except anthropic.APIStatusError as e:
            if e.status_code < 500:           # refused, so nothing is running
                self.ledger.batches.remove(entry)
                self.ledger.save()
                if e.status_code == 429:
                    self.log("  too many requests for now, waiting")
                    self.sleep(self.cfg["poll_s"])
                    return False
                raise StopRun(f"{type(e).__name__}: {e}") from e
            self.sleep(self.cfg["poll_s"])
            self.find_lost()
        except anthropic.APIConnectionError:
            self.sleep(self.cfg["poll_s"])
            self.find_lost()
        self.ledger.save()
        self.log(f"  sent {len(group)} crops, at most ${entry['most']:.2f}")
        return True

    def collect(self, entry, reader):
        """Save the answers of a finished batch. Returns the keys worth asking again."""
        again, cost, usable = [], 0.0, 0

        def results():
            return list(self.client.messages.batches.results(entry["id"]))
        got_back = self.call(results)
        if not {r.custom_id for r in got_back} & set(entry["keys"]):
            self.ledger.batches.remove(entry)     # somebody else's batch, taken up by find_lost
            self.ledger.save()
            return []
        for r in got_back:
            key, kind = r.custom_id, r.result.type
            if kind == "succeeded":
                msg, u = r.result.message, r.result.message.usage
                tokens = (u.input_tokens + 1.25 * (u.cache_creation_input_tokens or 0)
                          + (u.cache_read_input_tokens or 0))
                cost += reader.price(tokens, u.output_tokens) * DISCOUNT
                text = next((c.text for c in msg.content if c.type == "text"), "")
                try:
                    if msg.stop_reason != "end_turn":
                        raise ValueError(msg.stop_reason)
                    got = reader.schema.model_validate_json(text)
                except (ValidationError, ValueError) as e:
                    self.failed[key] = f"no answer: {str(e)[:150]}"
                    again.append(key)
                    continue
                rec = {"read_model": msg.model, "read_error": None} | clean(got)
                path = self.cache / f"{key}.json"
                path.with_suffix(".tmp").write_text(json.dumps(rec))
                os.replace(path.with_suffix(".tmp"), path)
                self.failed.pop(key, None)
                usable += 1
            elif kind == "errored" and r.result.error.error.type == "invalid_request_error":
                self.failed[key] = f"refused: {r.result.error.error.message}"[:200]
            else:                             # expired, canceled or a server error: not billed
                self.failed[key] = kind
                again.append(key)
        entry["cost"] = round(cost, 6)
        self.ledger.save()
        self.log(f"  {usable} of {len(entry['keys'])} answers in, ${cost:.2f}. "
                 f"Spent so far ${self.ledger.spent:.2f} of ${self.cap:.2f}")
        if not usable and len(entry["keys"]) > 3:
            raise StopRun(f"a whole batch failed: {next(iter(self.failed.values()), '?')}")
        return again

    # -------------------------------------------------- one round

    def run(self, readers, jobs, make):
        """jobs: {key: (reader name, size)}; make(key) -> png. Returns {key: record}.
        Raises StopRun when the cap, or something no retry can fix, ends the run."""
        self.find_lost()
        tries, short = {}, None
        while True:
            out = {k for b in self.ledger.open() for k in b["keys"]}
            todo = [k for k in jobs if self.answer(k) is None and k not in out
                    and tries.get(k, 0) < self.cfg["tries"]
                    and not self.failed.get(k, "").startswith("refused")]
            for name in readers:
                mine, short = [k for k in todo if jobs[k][0] == name], None
                while mine:
                    group, total, size = [], 0.0, 0
                    left = self.cap - self.ledger.spent - self.ledger.held
                    for k in mine:
                        m = most(readers[name], jobs[k][1], self.cfg["max_tokens"])
                        size += self.cfg["bytes_per_crop"](k)
                        if total + m > left or size > MAX_BYTES or len(group) == MAX_REQUESTS:
                            break
                        group.append((k, m))
                        total += m
                    if len(group) < min(self.cfg["least"], len(mine)):    # no string of tiny batches
                        short = len(mine)
                        break
                    if self.send(name, readers[name], group, make):
                        for k, _ in group:
                            tries[k] = tries.get(k, 0) + 1
                        mine = mine[len(group):]
                if short:
                    break
            if not self.ledger.open():
                if short:
                    e = CapReached(f"the ${self.cap:.2f} cap leaves no room for more "
                                   f"(${self.ledger.spent:.2f} spent)")
                    e.got = self.records(readers, jobs, "not read: the cap was reached")
                    raise e
                if not todo:
                    break
            self.wait(readers)
        return self.records(readers, jobs, "no answer")

    def records(self, readers, jobs, why):
        return {k: self.answer(k) or no_answer(readers[jobs[k][0]], self.failed.get(k, why))
                for k in jobs}

    def wait(self, readers):
        """Until at least one open batch has ended, then collect all that have."""
        while entries := self.ledger.open():
            ended = [b for b in entries if self.call(
                self.client.messages.batches.retrieve, b["id"]).processing_status == "ended"]
            for b in ended:
                self.collect(b, readers[b["reader"]])
            if ended:
                return
            self.sleep(self.cfg["poll_s"])


def no_answer(reader, why):
    fields = [f for f in FIELDS if f in reader.schema.model_fields]
    return {"read_model": reader.model, "read_error": why,
            **{k: None for f in fields for k in (f, f + "_confidence")}}
