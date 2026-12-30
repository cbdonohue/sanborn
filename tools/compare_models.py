"""Compare models on one sheet through the Batch API, under a hard spending cap.

    uv run --env-file .env python tools/compare_models.py SHEET.tif             # estimate, sends nothing
    uv run --env-file .env python tools/compare_models.py SHEET.tif --yes       # run, or go on after a stop

The cap holds even if every answer runs to max_tokens: a request is only sent when
its worst case fits in what is left. Everything is kept in data/compare/<sheet>/, and
a rerun picks up the batches already sent instead of paying again.
"""
import argparse
import base64
import json
import math
import time
from pathlib import Path

import anthropic
import yaml

from sanborn import cli, read, review

CAP = 5.00
MAX_TOKENS = 2000
MAX_BYTES = 75e6              # images per batch; the service takes 256 MB, base64 adds a third
# USD per million tokens through the Batch API, 2026-12-30
PRICES = {"claude-haiku-5-5": (0.05, 0.25), "claude-sonnet-5-6": (1.0, 5.0),
          "claude-opus-5-6": (2.0, 10.0)}
SHORT = {"claude-haiku-5-5": "haiku", "claude-sonnet-5-6": "sonnet", "claude-opus-5-6": "opus"}


def image_tokens(size):
    return math.ceil(size[0] / 28) * math.ceil(size[1] / 28)


def text_tokens(prompt):
    return len(prompt) / 2 + 1000          # high on purpose: prompt, answer format, overhead


def worst(model, size, prompt):
    a, b = PRICES[model]
    return ((image_tokens(size) + text_tokens(prompt)) * a + MAX_TOKENS * b) / 1e6


def likely(model, size, prompt):
    a, b = PRICES[model]
    return ((image_tokens(size) + len(prompt) / 3 + 500) * a + 250 * b) / 1e6


def cost(model, u):
    a, b = PRICES[model]
    return ((u.input_tokens + 1.25 * (u.cache_creation_input_tokens or 0)
             + 0.05 * (u.cache_read_input_tokens or 0)) * a + u.output_tokens * b) / 1e6


def params(model, png, prompt, schema):
    from anthropic import transform_schema
    return {"model": model, "max_tokens": MAX_TOKENS,
            "output_config": {"effort": "low", "format": {
                "type": "json_schema", "schema": transform_schema(schema)}},
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                             "data": base64.b64encode(png).decode()}},
                {"type": "text", "text": prompt}]}]}


class Run:
    def __init__(self, folder, client, cap, wait=20):
        self.dir, self.client, self.cap, self.wait = folder, client, cap, wait
        self.path = folder / "state.json"
        self.s = json.loads(self.path.read_text()) if self.path.exists() else \
            {"batches": [], "answers": {}, "spent": 0.0}

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.s, indent=1))
        tmp.replace(self.path)

    def collect(self):
        """Wait for every batch sent and store its answers."""
        for b in self.s["batches"]:
            if b["done"]:
                continue
            if b["id"] is None:
                raise SystemExit("A batch may have been sent without its id being saved. Look at the "
                                 "batches in the Claude Console before going on; nothing more was sent.")
            while (r := self.client.messages.batches.retrieve(b["id"])).processing_status != "ended":
                print(f"  {b['id']}: {r.request_counts.processing} still running", flush=True)
                time.sleep(self.wait)
            got, spent = {}, 0.0
            for res in self.client.messages.batches.results(b["id"]):
                arm, model, i, schema = b["ids"][res.custom_id]
                rec = {"read_model": model, "read_error": res.result.type, "cost": 0.0}
                if res.result.type == "succeeded":
                    m = res.result.message
                    rec |= {"cost": cost(model, m.usage), "read_model": m.model,
                            "tokens": [m.usage.input_tokens, m.usage.output_tokens]}
                    text = "".join(c.text for c in m.content if c.type == "text")
                    try:
                        if m.stop_reason != "end_turn":
                            raise ValueError(m.stop_reason)
                        rec |= read.clean(getattr(read, schema).model_validate_json(text))
                        rec["read_error"] = None
                    except ValueError as e:
                        rec["read_error"] = f"no usable answer: {e}"[:200]
                spent += rec["cost"]
                got[f"{arm}/{i}"] = rec
            self.s["answers"] |= got
            self.s["spent"] += spent
            b["done"] = True
            self.save()
            print(f"{len(got)} answers, ${spent:.3f}; ${self.s['spent']:.3f} of ${self.cap:.2f} spent", flush=True)

    def send(self, part):
        ids = {f"r{len(self.s['batches'])}-{n}": [j[0], j[1], j[2], j[6]] for n, j in enumerate(part)}
        batch = {"id": None, "done": False, "ids": ids}
        self.s["batches"].append(batch)
        self.save()                         # before sending, so a crash cannot pay twice
        # no automatic retry here: a lost reply to a batch that got through would pay twice
        once = self.client.with_options(max_retries=0, timeout=1800)
        try:
            batch["id"] = once.messages.batches.create(requests=[
                {"custom_id": c, "params": params(j[1], j[3], j[5], getattr(read, j[6]))}
                for c, j in zip(ids, part)]).id
        except anthropic.APIStatusError as e:
            if e.status_code < 500:         # turned down, so nothing was sent
                self.s["batches"].remove(batch)
                self.save()
            raise
        self.save()
        print(f"sent {len(part)} requests as {batch['id']}", flush=True)

    def ask(self, jobs):
        """jobs: [(arm, model, id, png, size, prompt, schema name)]. Sends what fits, in rounds."""
        self.collect()
        while True:
            left = [j for j in jobs if f"{j[0]}/{j[2]}" not in self.s["answers"]]
            room, send = self.cap - self.s["spent"], []
            for j in left:
                w = worst(j[1], j[4], j[5])
                if w > room:
                    break
                room -= w
                send.append(j)
            if not left:
                return True
            if len(send) < min(10, len(left)):         # not worth a round for a handful
                print(f"Cap reached: {len(left)} requests not sent.")
                return False
            while send:
                part, size = [], 0
                while send and size + len(send[0][3]) <= MAX_BYTES:
                    size += len(send[0][3])
                    part.append(send.pop(0))
                self.send(part)
            self.collect()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--cap", type=float, default=CAP)
    a = ap.parse_args()
    if a.cap > CAP:
        raise SystemExit(f"The approved cap is ${CAP:.2f}.")
    src = Path(a.sheet)
    feats = json.loads(Path(f"data/segment/{src.stem}.json").read_text())["features"]
    cfg = yaml.safe_load(cli.READER_CONFIG.read_text())
    rgb = cli.load_rgb(src)
    png, size, _ = cli.crop_all(rgb, feats, cfg["crop"])
    first = lambda model: [(SHORT[model], model, i, png[i], size[i], cfg["prompt"], "Reading") for i in png]
    everything = [j for m in PRICES for j in first(m)]
    est = {m: sum(likely(m, size[i], cfg["prompt"]) for i in png) for m in PRICES}
    print(f"{len(png)} buildings. Likely cost: " + ", ".join(f"{SHORT[m]} ${v:.2f}" for m, v in est.items())
          + f"; first look ${sum(est.values()):.2f}, plus second looks. Hard cap ${a.cap:.2f}.")
    if not a.yes:
        print("Nothing was sent. Add --yes to run it.")
        return
    run = Run(Path("data/compare") / src.stem, anthropic.Anthropic(max_retries=8), a.cap)
    done = run.ask([j for j in everything if j[0] != "opus"]) and run.ask([j for j in everything if j[0] == "opus"])

    def merged(arm):
        out = []
        for f in feats:
            if r := run.s["answers"].get(f"{arm}/{f['properties']['id']}"):
                g = json.loads(json.dumps(f))
                g["properties"] |= {k: None for x in read.FIELDS for k in (x, x + "_confidence")} | r
                out.append(g)
        return out
    if done:                                # the wider second look, for the two larger models
        for arm, model in (("opus", "claude-opus-5-6"), ("sonnet", "claude-sonnet-5-6")):
            seen = merged(arm)              # hand corrections are left out: they would hide mistakes
            odd = review.odd_numbers([review.machine_view(f) for f in seen])
            look = [f for f in seen if read.wants_second_look(f["properties"], f["properties"]["id"] in odd)]
            p2, s2, _ = cli.crop_all(rgb, look, cfg["address_crop"])
            done = run.ask([(arm + "2", model, i, p2[i], s2[i], cfg["address_prompt"], "AddressReading")
                            for i in p2]) and done
    out = run.dir / "answers.json"
    out.write_text(json.dumps({"spent": run.s["spent"], "complete": done, "prompt": cfg["prompt"],
                               "address_prompt": cfg["address_prompt"],
                               "answers": run.s["answers"]}, indent=1))
    print(f"{'Finished' if done else 'Stopped at the cap'}, spent ${run.s['spent']:.2f}\n{out}")


if __name__ == "__main__":
    main()
