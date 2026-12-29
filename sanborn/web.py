"""A small web page served to this computer only."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2


class Refused(Exception):
    """The action makes no sense; the message is shown on the page."""


def jpg(rgb):
    return cv2.imencode(".jpg", rgb[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()


def make_server(port, get, post):
    """get(path, query) -> (body, content type) or None. post(path, data) -> data or None.
    Other web pages can neither read this nor post to it."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body, kind="application/json", code=200):
            body = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            ok = {f"{n}:{self.server.server_port}" for n in ("localhost", "127.0.0.1")}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") in ok and (
                    origin is None or origin.removeprefix("http://") in ok):
                return True
            self.send({"error": "This page only answers on this computer."}, code=403)

        def do_GET(self):
            if not self.local():
                return
            u = urlparse(self.path)
            got = get(u.path, {k: v[0] for k, v in parse_qs(u.query).items()})
            self.send(*got) if got else self.send({"error": "Not found."}, code=404)

        def do_POST(self):
            if not self.local():
                return
            if self.headers.get_content_type() != "application/json":
                return self.send({"error": "Not found."}, code=404)
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                got = post(self.path.strip("/"), body)
            except Refused as e:
                return self.send({"error": str(e)}, code=400)
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                return self.send({"error": f"Bad request: {e!r}"}, code=400)
            except OSError as e:
                return self.send({"error": f"Could not save: {e}"}, code=500)
            self.send(got) if got else self.send({"error": "Not found."}, code=404)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
