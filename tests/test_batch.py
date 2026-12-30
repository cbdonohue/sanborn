"""Batch reading against a stand-in server: the cap, retries, and never paying twice."""
import anthropic
import pytest
from fake_batches import Fake, bad, good

from sanborn import batch, read

CFG = {"model": "m", "effort": "low", "input_price": 4, "output_price": 20, "output_tokens": [1, 2]}
SET = {"max_tokens": 1000, "tries": 3, "least": 2, "poll_s": 0, "retry_waits_s": [0, 0],
       "bytes_per_crop": lambda k: 1000}
READING = {"use": "store", "use_confidence": 0.9, "stories": 2, "stories_confidence": 0.8,
           "name": None, "name_confidence": None, "address": "12", "address_confidence": 0.9}
ONE = (1000 * 4 + 100 * 20) / 1e6 / 2                      # what a good answer costs
SIZE = (280, 280)


@pytest.fixture
def make(tmp_path):
    def f(fake, cap=1.0, **more):
        client = anthropic.Anthropic(api_key="test", base_url=fake.url, max_retries=0)
        return batch.Runner(client, batch.Ledger(tmp_path / "b.json"), tmp_path / "cache", cap,
                            SET | more, lambda *a: None, lambda s: None)
    return f


READERS = {"full": read.ClaudeReader(CFG, "p"),
           "number": read.ClaudeReader(CFG, "q", schema=read.AddressReading)}


def ask(runner, keys):
    return runner.run(READERS, {k: ("full", SIZE) for k in keys}, lambda k: b"png")


def test_reads_once_and_counts_half_price(make):
    fake = Fake(lambda p, n: good(READING))
    out = ask(make(fake), "abc")
    assert out["a"]["address"] == "12" and out["a"]["read_model"] == "m-served"
    again = make(fake)
    ask(again, "abc")
    assert fake.asked == {"a": 1, "b": 1, "c": 1} and again.ledger.spent == pytest.approx(3 * ONE)


def test_the_two_readers_keep_their_own_answers(make):
    fake = Fake(lambda p, n: good({"address": "7", "address_confidence": 1} if len(
        p["output_config"]["format"]["schema"]["properties"]) == 2 else READING))
    out = make(fake).run(READERS, {"a": ("full", SIZE), "b": ("number", SIZE)}, lambda k: b"x")
    assert out["a"]["use"] == "store" and out["b"]["address"] == "7" and "use" not in out["b"]


def test_never_more_out_than_the_cap_allows(make):
    fake = Fake(lambda p, n: good(READING, (1500, 1000)))       # every answer as dear as can be
    most = batch.most(READERS["full"], SIZE, 1000)
    runner = make(fake, cap=5.5 * most)
    with pytest.raises(read.StopRun, match="cap"):
        ask(runner, [str(i) for i in range(20)])
    assert runner.ledger.spent <= 5.5 * most * 1.01 and max(b["n"] for b in fake.batches.values()) == 5
    n = len(fake.asked)
    with pytest.raises(batch.CapReached) as e:
        ask(make(fake, cap=5.5 * most), [str(i) for i in range(20)])
    assert len(e.value.got) == 20 and sum(r["read_error"] is None for r in e.value.got.values()) == n
    out = ask(make(fake, cap=1), [str(i) for i in range(20)])     # a higher cap goes on from there
    assert len(out) == 20 and set(fake.asked.values()) == {1} and n < 20


def test_one_failure_does_not_stop_the_rest(make):
    def answer(p, n):
        i = len(fake.asked)
        return [bad("api_error"), good({}, stop="max_tokens"), {"type": "expired"},
                bad("invalid_request_error")][i - 1] if n == 1 and i < 5 else good(READING)
    fake = Fake(answer)
    out = ask(make(fake), "abcdefgh")
    assert [k for k in out if out[k]["read_error"]] == ["d"] and out["d"]["use"] is None
    assert fake.asked["a"] == 2 and fake.asked["d"] == 1


def test_gives_up_on_a_crop_that_always_fails(make):
    fake = Fake(lambda p, n: bad("api_error") if fake.asked.get("b") and len(fake.asked) == 2 else good(READING))
    out = ask(make(fake), "ab")
    assert out["b"]["read_error"] == "errored" and fake.asked["b"] == 3 and not out["a"]["read_error"]


def test_a_run_that_dies_picks_its_batch_up(make):
    fake = Fake(lambda p, n: good(READING), polls=3)
    first = make(fake)
    first.sleep = lambda s: (_ for _ in ()).throw(KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        ask(first, "abc")
    assert first.ledger.open()
    out = ask(make(fake), "abcd")
    assert not any(r["read_error"] for r in out.values())
    assert fake.asked == {"a": 1, "b": 1, "c": 1, "d": 1}


def test_a_lost_reply_is_looked_up_not_sent_again(make):
    fake = Fake(lambda p, n: good(READING))
    fake.lose_reply = True
    ask(make(fake), "abc")
    assert fake.creates == 1 and fake.asked == {"a": 1, "b": 1, "c": 1}


def test_a_bad_key_stops_at_once_and_holds_nothing(make):
    fake = Fake(None)
    fake.fail_create = 401, "authentication_error"
    runner = make(fake)
    with pytest.raises(read.StopRun, match="Authentication"):
        ask(runner, "abc")
    assert fake.creates == 1 and runner.ledger.batches == []


def test_a_batch_where_all_fails_stops_the_run(make):
    fake = Fake(lambda p, n: bad("invalid_request_error"))
    with pytest.raises(read.StopRun, match="whole batch"):
        ask(make(fake), "abcdefgh")
