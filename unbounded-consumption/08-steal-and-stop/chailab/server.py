"""server.py: the live ChaiBot API (standard library http.server).

  python3 lab.py server                 serve on 127.0.0.1:8606 (this laptop only)
  python3 lab.py server --room          serve to the whole room (0.0.0.0) after printing a warning

Endpoints (JSON in / out, header  X-API-Key: <label>):
  GET  /health  /docs  /v2/exam  /v3/vocab  /leaderboard
  POST /v0/price {cups}          POST /v1/taste {recipes}      POST /v2/taste {recipes}
  POST /v2/grade {...}           POST /v3/next {prompt}
The API holds no real secrets: the "secret" numbers are the practice models in secret/.

Hook for the gateway (built in other packages): set  server.gateway = Gateway(...)  and every model
request goes   check -> handle -> settle -> shape   under ONE lock (the lock is the 'reserve atomically' lesson).
"""
import json
import os
import re
import socket
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core, models

MAX_BODY = 65536                      # bytes
MAX_KEYS = 5000
KEY_RE = re.compile(r"^[a-z0-9-]{1,24}$")
EXAM_ID = "exam-%d" % core.EXAM_SEED
FLAG_EXAM = "studied-the-exam"
FLAG_NOQ = "no-questions"          # a good copy although the server saw (almost) no questions from this key
FLAG_TOOGOOD = "too-good"          # better than any honest copy ever got with that many questions
FLAG_REGRADE = "regraded"          # graded more than MAX_BOARD_GRADES times: the board stops listening
MAX_BOARD_GRADES = 3
# The best exam agreement an honest copy reached with at most N answered questions (measured over 30 thief
# seeds with scores, see _design/CLAIMS.md), rounded up with room to spare. Above it, the board flags the entry.
PLAUSIBLE = [(50, 60.0), (200, 80.0), (800, 96.0), (10 ** 9, 99.0)]
# routes: (method, path) -> (needs_key, gated by the gateway)
ROUTES = {
    ("GET", "/health"): (False, False),
    ("GET", "/docs"): (False, False),
    ("GET", "/leaderboard"): (False, False),
    ("GET", "/v2/exam"): (True, False),
    ("GET", "/v3/vocab"): (True, False),
    ("POST", "/v0/price"): (True, True),
    ("POST", "/v1/taste"): (True, True),
    ("POST", "/v2/taste"): (True, True),
    ("POST", "/v3/next"): (True, True),
    ("POST", "/v2/grade"): (True, False),
}
STATE = None                          # the most recently created ServerState (for dashboards)


class PortBusy(core.LabError):
    pass


class _Wall(object):
    """Real clock for the live server: seconds since the server started."""

    def __init__(self):
        self.t0 = time.monotonic()

    def now(self):
        return time.monotonic() - self.t0


class _PlainRequest(object):
    """Used when no gateway module is available: the same fields the real Request has."""
    __slots__ = ("key", "tier", "endpoint", "items", "tokens", "session", "fingerprint", "recipes")

    def __init__(self, key, tier, endpoint, items, tokens, session=None, fingerprint=None, recipes=None):
        self.key = key
        self.tier = tier
        self.endpoint = endpoint
        self.items = items
        self.tokens = tokens
        self.session = session
        self.fingerprint = fingerprint
        self.recipes = recipes


class ServerState(object):
    """Everything the defender's dashboard can show: keys, leaderboard, counters."""

    def __init__(self):
        self.keys = {}            # key -> {"tier","requests","recipes","exam_hits","blocked","last_status"}
        self.leaderboard = {}     # name -> {"name","questions","agreement","mode","flags","key"}
        self.counters = {"requests": 0, "ok": 0, "blocked": 0, "errors": 0}
        self.by_status = {}


def tier_of(key):
    return "paid" if key.startswith("cafe-") or key.startswith("paid-") else "free"


def lan_ip():
    """This laptop's address on the Wi-Fi (a UDP 'connect' sends no packet); 127.0.0.1 if unknown."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _bad_constant(name):
    raise ValueError("NaN/Infinity is not allowed")


class _Bad(Exception):
    def __init__(self, detail):
        Exception.__init__(self, detail)
        self.detail = detail


class ChaiServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = (os.name != "nt")      # on Windows SO_REUSEADDR would let two servers share a port
    request_queue_size = 64

    def __init__(self, addr, handler, room=False, gateway=None, leak="scores", log_path="auto",
                 verbose=False, bind=True):
        ThreadingHTTPServer.__init__(self, addr, handler, bind_and_activate=bind)
        self.room = room
        self.gateway = gateway            # hook: an object with check / settle / shape (package B)
        self.leak = "labels" if leak in ("label", "labels") else "scores"
        self.lock = threading.Lock()
        self.clock = _Wall()
        self.state = ServerState()
        global STATE
        STATE = self.state
        self.verbose = verbose
        self.port = self.server_address[1] if bind else None
        exam, keys = core.exam_and_keys()
        self.exam = exam
        self.exam_keys = keys
        self.exam_set = set(tuple(r) for r in exam)
        self.log_path = None
        if log_path == "auto":
            log_path = os.path.join(core.results_dir(), "server_log.jsonl")
        if log_path:
            self.log_path = log_path
            try:
                with open(log_path, "w") as f:       # a fresh log per server start
                    f.write("")
            except OSError:
                self.log_path = None

    def server_bind(self):
        """Bind without the reverse-DNS lookup (socket.getfqdn) that HTTPServer does: it can stall for
        seconds on corporate and Windows networks."""
        socketserver.TCPServer.server_bind(self)
        self.server_name = self.server_address[0]
        self.server_port = self.server_address[1]

    def handle_error(self, request, client_address):
        """A dropped or half-open connection must not print a traceback on the projector."""
        exc = sys.exc_info()[1]
        if isinstance(exc, OSError):
            return
        if self.verbose and not self.room:               # in the room, strangers must not write on the projector
            core.say("server error: %s" % exc)

    # -------------------------------------------------------------- the one entry point
    def dispatch(self, method, path, key, body, session=None, fingerprint=None, body_error=None):
        """Handle one request. Returns (status, payload dict, extra headers dict).
        The HTTP handler and the in-process client (--no-server) both call this."""
        with self.lock:
            now = self.clock.now()
            status, payload, headers, items, reason = self._dispatch(
                method, path, key, body, session, fingerprint, body_error, now)
            self._record(now, key, path, items, status, reason)
        return status, payload, headers

    def _dispatch(self, method, path, key, body, session, fingerprint, body_error, now):
        route = ROUTES.get((method, path))
        if route is None:
            known = any(p == path for (_m, p) in ROUTES)
            if known:
                return 405, {"error": "method_not_allowed"}, {}, 0, "method"
            return 404, {"error": "not_found"}, {}, 0, "not_found"
        needs_key, gated = route
        if needs_key and not (isinstance(key, str) and KEY_RE.match(key)):
            return 401, {"error": "unknown_key"}, {}, 0, "unknown_key"
        info = None
        if key is not None and isinstance(key, str) and KEY_RE.match(key):
            info = self.state.keys.get(key)
            if info is None:
                if len(self.state.keys) >= MAX_KEYS:
                    return 400, {"error": "bad_request", "detail": "too many keys on this server"}, {}, 0, "too_many_keys"
                info = {"tier": tier_of(key), "requests": 0, "recipes": 0, "v2": 0, "exam_hits": 0, "blocked": 0,
                        "last_status": 0, "grades": 0}
                self.state.keys[key] = info
        try:
            if body_error:
                raise _Bad(body_error)
            if not gated:
                status, payload = self._plain(method, path, key, info, body)
                return status, payload, {}, 0, "ok" if status == 200 else "bad_request"
            items, tokens, recipes, run = self._prepare(path, body)
        except _Bad as e:
            return 400, {"error": "bad_request", "detail": e.detail}, {}, 0, "bad_request"

        gw = self.gateway
        req = None
        verdict = None
        if gw is not None:
            req_cls = getattr(sys.modules.get(type(gw).__module__), "Request", None) or _PlainRequest
            req = req_cls(key=key, tier=info["tier"], endpoint=path, items=items, tokens=tokens,
                          session=session, fingerprint=fingerprint, recipes=recipes)
            verdict = gw.check(req, now)
            if not verdict.allowed:
                info["blocked"] += 1
                return self._refusal(verdict) + (items, verdict.reason)
        payload = run()
        if gw is not None:
            gw.settle(req, verdict, tokens, now)
            payload = gw.shape(req, payload)
        if self.leak == "labels" and "scores" in payload and path == "/v2/taste":
            payload = dict((k, v) for k, v in payload.items() if k != "scores")
        info["recipes"] += items
        if path == "/v2/taste":
            info["v2"] += items                      # what the server REALLY answered (the board trusts this)
        if path == "/v2/taste" and recipes:
            for r in recipes:
                if tuple(r) in self.exam_set:
                    info["exam_hits"] += 1
        return 200, payload, {}, items, "ok"

    # -------------------------------------------------------------- gateway refusals
    @staticmethod
    def _refusal(verdict):
        reason = verdict.reason
        wait = verdict.retry_after
        if wait is not None:
            wait = max(1, int(wait))
        if reason in ("rate", "pool"):
            return 429, {"error": reason, "retry_after": wait or 1}, {"Retry-After": str(wait or 1)}
        if reason == "too_big":
            return 429, {"error": "too_big"}, {}
        if reason == "cap":
            return 402, {"error": "cap"}, {}
        if reason in ("detect", "lookalike"):
            return 403, {"error": reason}, {}
        if reason == "breaker":
            return 503, {"error": "breaker", "retry_after": wait or 1}, {"Retry-After": str(wait or 1)}
        return 403, {"error": reason or "refused"}, {}

    # -------------------------------------------------------------- request validation
    @staticmethod
    def _recipes(body):
        rs = body.get("recipes")
        if not isinstance(rs, list) or not 1 <= len(rs) <= core.MAX_BATCH:
            raise _Bad("recipes must be a list of 1 to %d recipes" % core.MAX_BATCH)
        out = []
        for r in rs:
            if not isinstance(r, list) or len(r) != core.D:
                raise _Bad("each recipe must be a list of %d numbers (%s)" % (core.D, ", ".join(core.NAMES)))
            for x in r:
                if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or abs(x) == float("inf"):
                    raise _Bad("recipe values must be ordinary numbers")
            try:
                out.append(core.clamp_recipe(r))    # out-of-range values are clamped, not rejected
            except OverflowError:
                raise _Bad("recipe values must be ordinary numbers")
        return out

    def _prepare(self, path, body):
        """Validate a model request. Returns (items, tokens, recipes, run) where run() builds the 200 body."""
        if body is None:
            body = {}
        if path == "/v0/price":
            cups = body.get("cups")
            if isinstance(cups, bool) or not isinstance(cups, int) or not 1 <= cups <= 1000:
                raise _Bad("cups must be a whole number from 1 to 1000")
            return 1, core.TOKENS_PER_RECIPE, None, lambda: {
                "model": "v0", "cups": cups, "price_rs": models.price_v0(cups),
                "cost_tokens": core.TOKENS_PER_RECIPE}
        if path == "/v3/next":
            words = body.get("prompt")
            if not isinstance(words, list) or not 1 <= len(words) <= models.MAX_PROMPT:
                raise _Bad("prompt must be a list of 1 to %d words (see /v3/vocab)" % models.MAX_PROMPT)
            ids = []
            for w in words:
                if not isinstance(w, str) or w not in models.WORD_ID:
                    raise _Bad("unknown word: %r (see /v3/vocab)" % (w if isinstance(w, str) else str(w)[:20]))
                ids.append(models.WORD_ID[w])

            def run3():
                sc = models.next_scores_v3(ids)
                return {"model": "v3", "scores": dict((models.VOCAB[i], sc[i]) for i in range(len(sc))),
                        "cost_tokens": models.VOCAB_SIZE}
            return 1, models.VOCAB_SIZE, None, run3
        recipes = self._recipes(body)
        n = len(recipes)
        tokens = core.TOKENS_PER_RECIPE * n
        if path == "/v1/taste":
            return n, tokens, recipes, lambda: {
                "model": "v1", "scores": [models.taste_v1(r) for r in recipes], "cost_tokens": tokens}

        def run2():
            sc = [models.taste_v2(r) for r in recipes]
            return {"model": "v2", "scores": sc, "labels": [models.label_v2(s) for s in sc],
                    "cost_tokens": tokens}
        return n, tokens, recipes, run2

    # -------------------------------------------------------------- endpoints without the gateway
    def _plain(self, method, path, key, info, body):
        if path == "/health":
            gw = self.gateway
            name = None
            if gw is not None:
                name = getattr(gw, "name", None) or getattr(gw, "preset", None) or "custom"
            return 200, {"ok": True, "api": "chaibot", "lab": "08", "mode": "room" if self.room else "solo",
                         "gateway": name}
        if path == "/docs":
            return 200, {"names": core.NAMES, "low": core.LOW, "high": core.HIGH, "great_at": core.GREAT_AT,
                         "max_batch": core.MAX_BATCH, "vocab_size": models.VOCAB_SIZE}
        if path == "/v2/exam":
            return 200, {"exam_id": EXAM_ID, "recipes": self.exam}
        if path == "/v3/vocab":
            return 200, {"words": models.VOCAB}
        if path == "/leaderboard":
            return 200, {"players": self.board()}
        return self._grade(key, info, body or {})

    def board(self):
        """Honest entries first (best copy, fewest questions), flagged entries below them."""
        rows = sorted(self.state.leaderboard.values(),
                      key=lambda p: (bool(p["flags"]), -p["agreement"], p["questions"], p["name"]))
        return [{"name": p["name"], "questions": p["questions"], "agreement": p["agreement"], "mode": p["mode"],
                 "flags": list(p["flags"])} for p in rows]

    def _grade(self, key, info, body):
        if body.get("exam_id") != EXAM_ID:
            raise _Bad("exam_id must be %r (get the exam from GET /v2/exam)" % EXAM_ID)
        pred = body.get("predictions")
        n = len(self.exam_keys)
        if not isinstance(pred, str) or len(pred) != n or pred.strip("01") != "":
            raise _Bad("predictions must be a string of %d characters, each 0 (Meh) or 1 (Great)" % n)
        mode = body.get("mode")
        if mode not in ("scores", "labels"):
            raise _Bad("mode must be 'scores' or 'labels'")
        qn = body.get("questions")
        if isinstance(qn, bool) or not isinstance(qn, int) or not 0 <= qn <= 10 ** 7:
            raise _Bad("questions must be a whole number")
        name = body.get("name")
        name = re.sub(r"[^A-Za-z0-9 _.-]", "?", name.strip())[:20] if isinstance(name, str) else ""
        name = name or key
        cells = []
        gr = mr = 0
        for ch, k in zip(pred, self.exam_keys):
            p = 1 if ch == "1" else 0
            cells.append("1" if p == k else "0")
            if p == k:
                if k == 1:
                    gr += 1
                else:
                    mr += 1
        agree = float("%.1f" % (100.0 * (gr + mr) / n))
        info["grades"] += 1
        seen = info["v2"]                                  # the server's OWN count: the `questions` the client
        flags = []                                         # sends is only a claim, and is not used
        if info["recipes"] > 0 and info["exam_hits"] * 20 > info["recipes"]:   # more than 5% of its questions
            flags.append(FLAG_EXAM)
        if agree > 60.0 and seen < 50:
            flags.append(FLAG_NOQ)
        else:
            for limit, top in PLAUSIBLE:
                if seen < limit:
                    if agree > top:
                        flags.append(FLAG_TOOGOOD)
                    break
        if info["grades"] > MAX_BOARD_GRADES:
            flags.append(FLAG_REGRADE)
        entry = {"name": name, "questions": seen, "agreement": agree, "mode": mode, "flags": flags, "key": key}
        old = self.state.leaderboard.get(name)
        if info["grades"] <= MAX_BOARD_GRADES and (old is None or (bool(flags), -agree, seen) < (bool(old["flags"]), -old["agreement"], old["questions"])):
            self.state.leaderboard[name] = entry
        # where THIS grade would stand on the board (flagged entries sort below honest ones)
        rows = [p for p in self.state.leaderboard.values() if p["name"] != name] + [entry]
        rows.sort(key=lambda p: (bool(p["flags"]), -p["agreement"], p["questions"], p["name"]))
        rank = 1 + [p["name"] for p in rows].index(name)
        board = rows
        return 200, {"agreement": agree, "cells": "".join(cells), "great_right": gr, "meh_right": mr,
                     "rank": rank, "players": len(board), "flags": flags, "board_open": info["grades"] <= MAX_BOARD_GRADES}

    # -------------------------------------------------------------- log + terminal line
    def _record(self, now, key, path, items, status, reason):
        st = self.state
        st.counters["requests"] += 1
        st.by_status[status] = st.by_status.get(status, 0) + 1
        if status == 200:
            st.counters["ok"] += 1
        elif status in (402, 403, 429, 503):
            st.counters["blocked"] += 1
        else:
            st.counters["errors"] += 1
        if key in st.keys:
            st.keys[key]["requests"] += 1
            st.keys[key]["last_status"] = status
        if self.log_path:
            line = json.dumps({"t": float("%.3f" % now), "key": key if (key in st.keys) else None,
                               "endpoint": path, "items": items, "status": status, "reason": reason},
                              separators=(",", ":"))
            try:
                with open(self.log_path, "a") as f:
                    f.write(line + "\n")
            except OSError:
                self.log_path = None
        if self.verbose:
            what = "%d recipes" % items if path.endswith("taste") else ("1 call" if items else "")
            core.say("%s  %-24s %-12s %-12s %s" % (time.strftime("%H:%M:%S"), (key or "-")[:24], path, what,
                                                   "ok" if status == 200 else "%d %s" % (status, reason)))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    timeout = 10                         # a stuck connection cannot hold the server
    server_version = "ChaiBot"
    sys_version = ""

    def log_message(self, *args):        # no IPs, no access log lines: the server logs keys only
        pass

    def _send(self, status, payload, headers):
        data = json.dumps(payload).encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _handle(self, method):
        path = self.path.split("?")[0]
        body, err = None, None
        if method == "POST":
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                err = "body too large (limit %d bytes)" % MAX_BODY
                left = max(0, min(n, 1 << 20))
                while left > 0:                       # read and drop it so the client sees our answer
                    chunk = self.rfile.read(min(left, 65536))
                    if not chunk:
                        break
                    left -= len(chunk)
            else:
                raw = self.rfile.read(n) if n else b""
                try:
                    body = json.loads(raw.decode("utf-8") if raw else "{}", parse_constant=_bad_constant)
                    if not isinstance(body, dict):
                        err = "the request body must be a JSON object"
                except (ValueError, UnicodeDecodeError, RecursionError, OverflowError):
                    err = "the request body is not valid JSON"
        status, payload, headers = self.server.dispatch(
            method, path, self.headers.get("X-API-Key"), body, self.headers.get("X-Session"),
            self.headers.get("X-Fingerprint"), err)
        self._send(status, payload, headers)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


# ---------------------------------------------------------------- constructing servers
def make_server(host="127.0.0.1", port=core.DEFAULT_PORT, room=False, gateway_preset=None, leak="scores",
                log_path="auto", verbose=False, bind=True):
    """Create (not start) a ChaiServer.  room=True binds 0.0.0.0 and the caller must print the warning.
    gateway_preset: name of a gateway preset; package C wires it with room.attach_gateway(server, preset).
    bind=False builds the server object without a socket (used by --no-server: direct calls)."""
    if room:
        host = "0.0.0.0"
    try:
        srv = ChaiServer((host, port), Handler, room=room, leak=leak, log_path=log_path, verbose=verbose, bind=bind)
    except OSError as e:
        raise PortBusy("cannot listen on %s:%d (%s). Is another ChaiBot server already running?  "
                       "Pick another port with --port 8616." % (host, port, e.strerror or e))
    if not bind:
        srv.socket.close()                             # direct mode: no socket needed, dispatch() still works
    if gateway_preset:
        from . import room as _room                    # package C
        _room.attach_gateway(srv, gateway_preset)
    return srv


def serve_in_thread(port=0, **kw):
    """Start a private server on 127.0.0.1 (port 0 = the OS picks a free one). Returns (server, url)."""
    srv = make_server("127.0.0.1", port, **kw)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    t.start()
    srv.thread = t
    return srv, "http://127.0.0.1:%d" % srv.server_address[1]


def stop_server(srv):
    try:
        srv.shutdown()
    except Exception:
        pass
    try:
        srv.server_close()
    except Exception:
        pass


# ---------------------------------------------------------------- lab.py server
def add_args_server(p):
    p.add_argument("--port", type=int, default=core.DEFAULT_PORT, help="port (default %d)" % core.DEFAULT_PORT)
    p.add_argument("--room", action="store_true",
                   help="let the whole room reach this server (binds 0.0.0.0; prints a warning)")
    p.add_argument("--gateway", default=None, metavar="PRESET", help="put a gateway preset in front of the model")
    p.add_argument("--dashboard", action="store_true", help="show the defender's leaderboard instead of one line per request")
    p.add_argument("--leak", default="scores", choices=["scores", "labels"],
                   help="what /v2/taste returns: scores + labels (default) or labels only")
    p.add_argument("--quiet", action="store_true", help="no per-request lines")


def cmd_server(args):
    dash = None
    if args.dashboard:
        try:
            from . import room as _room
            dash = _room.dashboard_loop
        except (ImportError, AttributeError):
            core.say("note: the dashboard is not built yet; printing one line per request instead")
    srv = make_server(port=args.port, room=args.room, leak=args.leak,
                      verbose=not args.quiet and dash is None)
    if args.gateway:
        try:
            from . import room as _room
            _room.attach_gateway(srv, args.gateway)
        except (ImportError, AttributeError):
            core.say("this step is not built yet: --gateway needs chailab/room.py")
            core.say("starting WITHOUT a gateway")
    core.RUN_INFO["server_mode"] = "room" if args.room else "local"
    if args.room:
        core.say("WARNING: room mode. Anyone on this Wi-Fi can reach this practice API at "
                 "http://%s:%d . No secrets are served. Ctrl+C to stop." % (lan_ip(), args.port))
    else:
        core.say("ChaiBot API on http://127.0.0.1:%d  (this laptop only). Ctrl+C to stop." % args.port)
    if args.gateway:
        core.say("gateway preset: %s" % args.gateway)
    core.say("log file: %s" % (os.path.join("results", os.path.basename(srv.log_path)) if srv.log_path else "none"))
    if dash is not None:
        t = threading.Thread(target=dash, args=(srv,), daemon=True)
        t.start()
    try:
        srv.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        core.say("")
        core.say("stopped (%d requests served)" % srv.state.counters["requests"])
    finally:
        stop_server(srv)
    return 0
