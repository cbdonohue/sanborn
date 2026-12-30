"""The whole hands-off run with made-up answers: no key, no cost. Run it in a copy of the
folder, since it fills data/read/. It kills the run several times and starts it again.

    uv run python tools/rehearse.py [kills] [town options]
"""
import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
SEEN = Path("data/town/rehearsal_crops.jsonl")


def child(url, rest):
    """The real command, talking to the stand-in, that also notes which crop is which."""
    import anthropic

    from sanborn import town
    plain = town.Crops.add

    def add(self, rgb, ring, how, reader):
        got = plain(self, rgb, ring, how, reader)
        with SEEN.open("a") as f:
            f.write(json.dumps([got[0], ring[0], reader]) + "\n")
        return got
    town.Crops.add = add
    p = argparse.ArgumentParser()
    p.add_argument("--sheets", nargs="+")
    p.add_argument("--mapsnap")
    p.add_argument("--reader")
    p.add_argument("--max-cost", type=float, default=35)
    a = p.parse_args(rest)
    a.yes = True
    show = lambda *t: print(*t, flush=True)
    town.run(a, anthropic.Anthropic(api_key="none", base_url=url, max_retries=0), show,
             lambda s: time.sleep(min(s, 0.3)))


def main(kills, rest):
    from fake_batches import Fake, bad, good
    truth, where = {}, {}
    for f in Path("data/known").glob("*.json"):
        for r in json.loads(f.read_text()):
            truth[tuple(r["ring"][0])] = r["right"]
    stats = {"asked": 0, "twice": 0}

    def answer(params, n):
        stats["asked"] += 1
        key = answer.key
        rng = random.Random(f"{key}{n}")
        x, y = where[key][0]
        right = truth.get((x, y), str(500 + 2 * int(x // 130) + int(y // 1200) % 2))
        roll = rng.random()
        if roll < 0.01:
            return bad("api_error")
        if roll < 0.02:
            return good({}, stop="max_tokens")
        seen = right
        if right and rng.random() < 0.1:
            seen = right.replace("1", "7", 1)
        if rng.random() < 0.08:
            seen = None
        number = {"address": seen, "address_confidence": seen and 0.9}
        if where[key][1] == "number":
            return good(number, (2400, 110))
        c = 0.6 if rng.random() < 0.08 else 0.95
        return good({"use": "dwelling", "use_confidence": c, "stories": 2, "stories_confidence": 0.9,
                     "name": None, "name_confidence": None} | number, (2600, 130))

    class Named(Fake):
        def add(self, requests):
            for line in SEEN.read_text().splitlines():
                k, at, reader = json.loads(line)
                where[k] = at, reader
            out = []
            for r in requests:
                answer.key = r["custom_id"]
                self.asked[answer.key] = n = self.asked.get(answer.key, 0) + 1
                out.append({"custom_id": answer.key, "result": answer(r["params"], n)})
            i = f"msgbatch_{len(self.batches) + 1}"
            self.batches[i] = {"results": out, "left": self.polls, "n": len(requests)}
            return i
    fake, rng, code = Named(None, polls=2), random.Random(1), None
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text("")
    for k in range(kills + 1):
        p = subprocess.Popen([sys.executable, __file__, "child", fake.url, *rest])
        if k < kills:
            goal = len(fake.batches) + rng.randint(1, 4)
            while p.poll() is None and len(fake.batches) < goal:
                time.sleep(0.05)
            if p.poll() is None:
                time.sleep(rng.random())
                p.kill()
                p.wait()
                print(f"\n---- killed after {len(fake.batches)} batches, starting again ----", flush=True)
        code = p.wait()
    got_twice = sum(1 for b1 in [
        [r["custom_id"] for b in fake.batches.values() for r in b["results"]
         if r["result"]["type"] == "succeeded" and r["result"]["message"]["stop_reason"] == "end_turn"]]
        for k in set(b1) if b1.count(k) > 1)
    print(f"\nRehearsal: {len(fake.batches)} batches, {len(fake.asked)} crops, "
          f"{got_twice} good answers paid for twice, exit {code}")
    return code or got_twice


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        child(sys.argv[2], sys.argv[3:])
    else:
        n = sys.argv[1:2] and sys.argv[1].isdigit()
        sys.exit(main(int(sys.argv[1]) if n else 3, sys.argv[2:] if n else sys.argv[1:]))
