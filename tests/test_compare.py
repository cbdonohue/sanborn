"""The comparison script against a stand-in client: the cap, resuming, and bad answers."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as N

import anthropic
import httpx2 as httpx
import pytest

spec = importlib.util.spec_from_file_location("cm", Path(__file__).parents[1] / "tools/compare_models.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)
GOOD = {"address": "615", "address_confidence": 0.9}


class Fake:
    def __init__(self, out=cm.MAX_TOKENS, text=json.dumps(GOOD), stop="end_turn"):
        self.sent, self.out, self.text, self.stop = {}, out, text, stop
        self.messages, self.fail = N(batches=self), None

    def with_options(self, **k):
        assert k["max_retries"] == 0
        return self

    def create(self, requests):
        if self.fail:
            raise self.fail
        self.sent[i := f"b{len(self.sent)}"] = requests
        return N(id=i)

    def retrieve(self, i):
        return N(processing_status="ended")

    def results(self, i):
        for r in reversed(self.sent[i]):
            u = N(input_tokens=2000, output_tokens=self.out, cache_creation_input_tokens=0, cache_read_input_tokens=0)
            yield N(custom_id=r["custom_id"], result=N(type="succeeded", message=N(
                model=r["params"]["model"], usage=u, stop_reason=self.stop, content=[N(type="text", text=self.text)])))


def jobs(n):
    return [("opus", "claude-opus-5-6", str(i), b"x", (900, 900), "p" * 2000, "AddressReading") for i in range(n)]


def test_cap_holds_when_every_answer_is_as_long_as_allowed(tmp_path):
    f = Fake()
    r = cm.Run(tmp_path, f, 1.0, 0)
    assert r.ask(jobs(100)) is False
    assert 0.9 < r.s["spent"] <= 1.0


def test_short_answers_free_up_room_and_a_rerun_sends_nothing(tmp_path):
    f = Fake(out=100)
    assert cm.Run(tmp_path, f, 1.0, 0).ask(jobs(100)) is True
    assert len(f.sent) > 1 and sum(map(len, f.sent.values())) == 100
    n = len(f.sent)
    r = cm.Run(tmp_path, f, 1.0, 0)
    assert r.ask(jobs(100)) is True and len(f.sent) == n
    assert r.s["answers"]["opus/7"]["address"] == "615"


def test_a_batch_already_sent_is_picked_up_not_sent_again(tmp_path):
    f = Fake(out=100)
    r = cm.Run(tmp_path, f, 1.0, 0)
    def stop():
        if r.s["batches"]:
            raise KeyboardInterrupt
    r.collect = stop
    with pytest.raises(KeyboardInterrupt):
        r.ask(jobs(5))
    assert cm.Run(tmp_path, f, 1.0, 0).ask(jobs(5)) is True and len(f.sent) == 1


def test_a_big_job_is_split_to_fit_the_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(cm, "MAX_BYTES", 3)
    f = Fake(out=100)
    assert cm.Run(tmp_path, f, 1.0, 0).ask(jobs(8)) is True
    assert [len(b) for b in f.sent.values()] == [3, 3, 2]


@pytest.mark.parametrize("status,kept", [(400, 0), (500, 1)])
def test_only_a_refused_batch_is_forgotten(tmp_path, status, kept):
    f = Fake()
    f.fail = anthropic.APIStatusError("no", response=httpx.Response(
        status, request=httpx.Request("POST", "http://x")), body=None)
    r = cm.Run(tmp_path, f, 1.0, 0)
    with pytest.raises(anthropic.APIStatusError):
        r.ask(jobs(2))
    assert len(cm.Run(tmp_path, f, 1.0, 0).s["batches"]) == kept


def test_a_cut_off_answer_is_null_and_still_counted(tmp_path):
    r = cm.Run(tmp_path, Fake(text='{"addr', stop="max_tokens"), 1.0, 0)
    r.ask(jobs(1))
    assert r.s["answers"]["opus/0"]["read_error"] and r.s["spent"] > 0


def test_a_lost_batch_id_stops_everything(tmp_path):
    (tmp_path / "state.json").write_text(json.dumps(
        {"batches": [{"id": None, "done": False, "ids": {}}], "answers": {}, "spent": 0}))
    f = Fake()
    with pytest.raises(SystemExit):
        cm.Run(tmp_path, f, 1.0, 0).ask(jobs(1))
    assert not f.sent
