"""Stage 2 against stand-in servers. Nothing here reaches a real model."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import anthropic
import numpy as np
import pytest

from sanborn import read

GOOD = {"use": "store", "use_confidence": 0.9, "stories": 2, "stories_confidence": 0.8,
        "name": " ", "name_confidence": 0.5, "address": None, "address_confidence": None}
CFG = {"model": "m", "effort": "low", "input_price": 4, "output_price": 20,
       "output_tokens": [100, 200]}


@pytest.fixture
def server():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            srv.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status, body = srv.reply
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.seen, srv.url = [], f"http://127.0.0.1:{srv.server_port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def message(stop="end_turn", text=json.dumps(GOOD)):
    return {"id": "x", "type": "message", "role": "assistant", "model": "m-served",
            "content": [{"type": "text", "text": text}] if text else [],
            "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 100}}


def claude(url):
    return read.ClaudeReader(CFG, "p", anthropic.Anthropic(
        api_key="test", base_url=url, max_retries=0))


def test_claude_reads_and_caches(server, tmp_path):
    server.reply = 200, message()
    recs, spent, stop = read.run(claude(server.url), {"a": b"1"}, tmp_path, 1)
    assert stop is None and spent == pytest.approx(0.006)
    assert (recs["a"]["use"], recs["a"]["stories"], recs["a"]["read_model"]) == ("store", 2, "m-served")
    assert recs["a"]["name"] is None and recs["a"]["name_confidence"] is None
    read.run(claude(server.url), {"a": b"1"}, tmp_path, 1)
    assert len(server.seen) == 1


@pytest.mark.parametrize("stop,text", [("refusal", None), ("schema_enforcement_failed", None)])
def test_no_answer_is_null_and_not_cached(server, tmp_path, stop, text):
    server.reply = 200, message(stop, text)
    recs, _, _ = read.run(claude(server.url), {"a": b"1"}, tmp_path, 1)
    assert recs["a"]["use"] is None and recs["a"]["read_error"]
    assert not list(tmp_path.iterdir())


def test_bad_key_stops_the_run(server, tmp_path):
    server.reply = 401, {"type": "error", "error": {"type": "authentication_error", "message": "no"}}
    recs, _, stop = read.run(claude(server.url), {i: b"%d" % i for i in range(9)}, tmp_path, 1, 1)
    assert recs == {} and "Authentication" in stop and len(server.seen) == 1


def test_cost_limit(server, tmp_path):
    server.reply = 200, message()
    recs, _, stop = read.run(claude(server.url), {i: b"%d" % i for i in range(9)}, tmp_path, 0.01, 1)
    assert len(recs) == 2 and "limit" in stop


def test_local(server, tmp_path):
    server.reply = 200, {"message": {"content": json.dumps(GOOD)}}
    r = read.OllamaReader({"model": "l", "url": server.url}, "p")
    recs, spent, stop = read.run(r, {"a": b"1"}, tmp_path, 0)
    assert recs["a"]["use"] == "store" and spent == 0 and stop is None
    assert server.seen[0]["messages"][0]["images"]


@pytest.mark.parametrize("deg", [-40, -26, 0, 10, 44])
def test_crop_is_squared_up(deg):
    a = np.radians(deg)
    r = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    box = np.array([[0, 0], [200, 0], [200, 80], [0, 80], [0, 0]]) @ r.T + 400
    assert read.tilt(box) == pytest.approx(deg, abs=0.1)
    cfg = {"margin_px": 50, "scale": 1, "max_edge_px": 1568}
    img, _, _ = read.crop_building(np.full((900, 900, 3), 255, np.uint8), box, cfg)
    assert img.shape[:2] == (180, 300)


def test_second_look_takes_only_the_address(server, tmp_path):
    server.reply = 200, message(text=json.dumps({"address": "615", "address_confidence": 0.9}))
    r = read.ClaudeReader(CFG, "p", anthropic.Anthropic(
        api_key="test", base_url=server.url, max_retries=0), read.AddressReading)
    assert read.cache_key(r, b"1") != read.cache_key(claude(server.url), b"1")
    rec = read.run(r, {"a": b"1"}, tmp_path, 1)[0]["a"]
    assert rec["address"] == "615" and "use" not in rec
    p = {"use": "dwelling", "address": None, "address_confidence": None, "read_model": "m"}
    assert read.wants_second_look(p, False)
    assert not read.wants_second_look(p | {"use": "stable"}, False)
    assert not read.wants_second_look(p | {"address": "613"}, False)
    read.take_second_look(p, rec, [0, 0, 9, 9])
    assert (p["address"], p["address_confidence"], p["use"]) == ("615", 0.9, "dwelling")
    # two answers that differ, or no answer the second time: back to the review list
    q = {"address": "675", "address_confidence": 0.95}
    read.take_second_look(q, rec, [0, 0, 9, 9])
    assert (q["address"], q["address_confidence"], q["address_first_look"]) == ("615", 0.5, "675")
    q = {"address": "675", "address_confidence": 0.95}
    read.take_second_look(q, {"address": None, "address_confidence": None}, [0, 0, 9, 9])
    assert (q["address"], q["address_confidence"]) == ("675", 0.5)


def test_a_run_from_saved_answers_keeps_the_cost(tmp_path):
    from sanborn.cli import cost_so_far
    path = tmp_path / "s.json"
    assert cost_so_far(path, 1.5) == {"run_cost_usd": 1.5, "total_cost_usd": 1.5}
    path.write_text('{"run_cost_usd": 3.9}')            # written before there was a total
    assert cost_so_far(path, 0) == {"run_cost_usd": 3.9, "total_cost_usd": 3.9}
    assert cost_so_far(path, 2) == {"run_cost_usd": 2, "total_cost_usd": 5.9}
