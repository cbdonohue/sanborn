"""Results once more from the answers already paid for, after a change to the rules.
Sends nothing: there is no API client, and the cap is what was spent before.

    uv run python tools/rebuild.py
"""
import sys
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sanborn import batch, town  # noqa: E402

spent = batch.Ledger(town.OUT / "batches.json").spent
town.run(Namespace(sheets=None, mapsnap=None, reader=None, yes=True, max_cost=spent), client=object())
