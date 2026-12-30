"""The self-test once more on answers already paid for. Sends nothing: there is no API client.

    uv run python tools/replay_self_test.py
"""
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sanborn import batch, cli, numbers, read, town  # noqa: E402

t = town.Town()
cfg = yaml.safe_load(cli.READER_CONFIG.read_text())
readers = {"full": read.make_reader(cfg, cfg["default"]),
           "number": read.make_reader(cfg, cfg["default"], True)}
crops = town.Crops(readers, cfg)
ledger = batch.Ledger(town.OUT / "batches.json")
runner = batch.Runner(None, ledger, "data/read/cache", ledger.spent,      # a cap with no room left
                      t.cfg["batch"] | {"bytes_per_crop": crops.bytes})
reading, seen = town.Reading(t, readers, runner, crops, cfg["crop"], print), {}
looks = reading.looks
reading.looks = lambda feats: (looks(feats), seen.update(feats))
try:
    town.self_test(t, reading, print)
except read.StopRun as e:
    print(f"Would stop: {e}")
else:
    print("Would go on")
for n, fs in seen.items():
    right, flagged = town.known(t, n)[1], numbers.to_check(fs, n, t.index)
    count = Counter(w.split(":")[0] for v in flagged.values() for w in v)
    print(f"Sheet {n}: {len(flagged)} of {len(fs)} numbered buildings to check", dict(count))
    for f in fs:
        p = f["properties"]
        if numbers.same_key("address", p["address"]) != numbers.same_key("address", right[p["id"]]):
            print(f"  {p['id']}: got {p['address']}, right {right[p['id']]}, readings "
                  f"{[v for v, _ in p.get('looks', {}).get('address', [])]}, "
                  f"{'flagged' if p['id'] in flagged else 'MISSED'}")
