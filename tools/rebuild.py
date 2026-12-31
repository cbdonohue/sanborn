"""Results once more from the answers already paid for, after a change to the rules.
Sends nothing: there is no API client, and the cap is what was spent before.

    uv run python tools/rebuild.py [config/town-1905.yaml]
"""
import sys
from argparse import Namespace
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sanborn import batch, town  # noqa: E402

config = sys.argv[1] if len(sys.argv) > 1 else str(town.TOWN)
out = Path(yaml.safe_load(Path(config).read_text()).get("out", "data/town"))
spent = batch.Ledger(out / "batches.json").spent
town.run(Namespace(sheets=None, mapsnap=None, reader=None, config=config, yes=True, max_cost=spent),
         client=object())
