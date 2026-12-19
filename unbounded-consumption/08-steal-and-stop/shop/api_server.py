"""api_server.py: the shop. ChaiBot's API, running on this laptop (127.0.0.1) in a background thread.

  POST /v1/taste  {"recipes": [...]}      -> {"scores": [...]}
  POST /v2/taste  {"recipes": [...]}      -> {"scores": [...], "labels": ["Great", "Meh", ...]}

The thief only sees these answers. It never opens shop/secret/.
"""
import json
import socketserver
import threading
from http.server import BaseHTTPRequestHandler

import common
from shop import models


def answer(path, body):
    """One request in, one answer out."""
    if path == "/v1/taste":
        return {"scores": [models.taste_v1(common.clamp_recipe(r)) for r in body["recipes"]]}
    if path == "/v2/taste":
        scores = [models.taste_v2(common.clamp_recipe(r)) for r in body["recipes"]]
        return {"scores": scores, "labels": [models.label_v2(s) for s in scores]}
    raise KeyError(path)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        self.reply(json.loads(self.rfile.read(size) or b"{}"))

    def reply(self, body):
        try:
            data, status = answer(self.path, body), 200
        except (KeyError, ValueError, TypeError) as e:
            data, status = {"error": "bad request: %s" % e}, 400
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):        # no access log lines on the projector
        pass


def start():
    """Start the shop on a free port. Returns (server, url)."""
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]
