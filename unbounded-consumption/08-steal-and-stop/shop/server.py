"""server.py: the shop. ChaiBot's API, running on this laptop (127.0.0.1) in a background thread.

  POST /v0/price  {"cups": 3}             -> {"price_rs": 100}
  POST /v1/taste  {"recipes": [...]}      -> {"scores": [...]}
  POST /v2/taste  {"recipes": [...]}      -> {"scores": [...], "labels": ["Great", "Meh", ...]}
  GET  /v2/exam                           -> {"recipes": 1,000 exam recipes}
  POST /v2/grade  {"predictions": "0110..."} -> how many the copy got right
  GET  /v3/vocab                          -> {"words": 64 words}
  POST /v3/next   {"prompt": ["masala", "chai"]} -> {"scores": {word: score}}

The thief only sees these answers. It never opens shop/secret/.
"""
import json
import socketserver
import threading
from http.server import BaseHTTPRequestHandler

import chai
from shop import models


def answer(path, body):
    """One request in, one answer out."""
    if path == "/health":
        return {"ok": True}
    if path == "/v0/price":
        return {"price_rs": models.price_v0(body["cups"])}
    if path == "/v1/taste":
        return {"scores": [models.taste_v1(chai.clamp_recipe(r)) for r in body["recipes"]]}
    if path == "/v2/taste":
        scores = [models.taste_v2(chai.clamp_recipe(r)) for r in body["recipes"]]
        return {"scores": scores, "labels": [models.label_v2(s) for s in scores]}
    if path == "/v2/exam":
        return {"recipes": models.exam()[0]}
    if path == "/v2/grade":
        predictions = [int(ch) for ch in body["predictions"]]
        return chai.grade(predictions, models.exam()[1])
    if path == "/v3/vocab":
        return {"words": models.VOCAB}
    if path == "/v3/next":
        scores = models.next_scores_v3(body["prompt"])
        return {"scores": dict(zip(models.VOCAB, scores))}
    raise KeyError(path)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.reply({})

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
