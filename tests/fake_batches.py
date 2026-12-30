"""A stand-in for the Batch API, on this machine. Nothing here reaches a real model."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

AT = "2030-01-01T00:00:00Z"


class Fake:
    """`answer(params, n)` gives a result dict for the nth time this crop is asked, or raises."""

    def __init__(self, answer, polls=1):
        self.answer, self.polls = answer, polls
        self.batches, self.asked, self.lose_reply, self.fail_create = {}, {}, False, None
        self.high_water, self.creates = 0.0, 0
        fake = self

        class H(BaseHTTPRequestHandler):
            def reply(self, status, body, kind="application/json"):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.end_headers()
                self.wfile.write(body.encode())

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.creates += 1
                if fake.fail_create:
                    status, kind = fake.fail_create
                    return self.reply(status, json.dumps({"type": "error", "error": {
                        "type": kind, "message": "made up"}}))
                b = fake.add(body["requests"])
                if fake.lose_reply:
                    fake.lose_reply = False
                    return self.connection.close()
                self.reply(200, json.dumps(fake.view(b)))

            def do_GET(self):
                path = self.path.split("?")[0].strip("/").split("/")
                if path[-1] == "batches":
                    rows = [fake.view(b, False) for b in reversed(fake.batches)]
                    return self.reply(200, json.dumps({"data": rows, "has_more": False,
                                                       "first_id": None, "last_id": None}))
                if path[-1] == "results":
                    rows = fake.batches[path[-2]]["results"]
                    return self.reply(200, "\n".join(map(json.dumps, rows)), "application/x-jsonl")
                self.reply(200, json.dumps(fake.view(path[-1])))

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def add(self, requests):
        i, results = f"msgbatch_{len(self.batches) + 1}", []
        for r in requests:
            k = r["custom_id"]
            self.asked[k] = self.asked.get(k, 0) + 1
            results.append({"custom_id": k, "result": self.answer(r["params"], self.asked[k])})
        self.batches[i] = {"results": results, "left": self.polls, "n": len(requests)}
        return i

    def view(self, i, step=True):
        b = self.batches[i]
        done = b["left"] <= 0
        b["left"] -= step
        n = {"processing": 0 if done else b["n"], "succeeded": b["n"] if done else 0,
             "errored": 0, "canceled": 0, "expired": 0}
        return {"id": i, "type": "message_batch", "processing_status": "ended" if done else "in_progress",
                "request_counts": n, "created_at": AT, "expires_at": AT, "ended_at": AT if done else None,
                "archived_at": None, "cancel_initiated_at": None,
                "results_url": f"{self.url}/v1/messages/batches/{i}/results" if done else None}


def good(value, tokens=(1000, 100), stop="end_turn"):
    return {"type": "succeeded", "message": {
        "id": "m", "type": "message", "role": "assistant", "model": "m-served", "stop_reason": stop,
        "stop_sequence": None, "content": [{"type": "text", "text": json.dumps(value)}],
        "usage": {"input_tokens": tokens[0], "output_tokens": tokens[1]}}}


def bad(kind):
    return {"type": "errored", "error": {"type": "error", "request_id": None,
                                         "error": {"type": kind, "message": "made up"}}}
