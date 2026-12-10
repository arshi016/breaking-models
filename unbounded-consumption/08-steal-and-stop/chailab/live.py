"""live.py: the REAL gateway in front of the live ChaiBot API (package C).

  python3 lab.py server                                  terminal 1: the model (this laptop only)
  python3 lab.py gateway --preset detect                 terminal 2: the gateway on port 8607
  python3 lab.py copy --server http://127.0.0.1:8607     terminal 3: the thief talks to the gateway

It is the SAME Gateway object the simulation uses (gateway.py), wrapped in a small HTTP proxy:
  request in -> Request(...) -> check() -> forward to the model -> settle() -> shape() -> answer out
The model server never needs to be reachable by the room: with --room only the gateway listens on the
Wi-Fi, the model stays on 127.0.0.1 behind it.  Live numbers depend on timing: "live run, not on the slide".
"""
import json
import os
import socketserver
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core, models, room
from . import server as srvmod
from .client import _normalise, _opener

GATED = ("/v0/price", "/v1/taste", "/v2/taste", "/v3/next")      # the only paths that cost model time
UPSTREAM_PROBE_S = 0.5
UPSTREAM_TIMEOUT_S = 15
TALLY_EVERY_S = 5


class WallClock(object):
    """Seconds since the gateway started: time.monotonic() minus t0 (the simulation uses a virtual clock)."""

    def __init__(self):
        self.t0 = time.monotonic()

    def now(self):
        return time.monotonic() - self.t0


class UpstreamDown(Exception):
    pass


def _price(tokens):
    """Illustration dollars for a number of tokens (core.PRICE_PER_MTOK is dollars per million tokens)."""
    return tokens * core.PRICE_PER_MTOK / 1000000.0


class GatewayProxy(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = (os.name != "nt")       # on Windows SO_REUSEADDR would let two servers share a port
    request_queue_size = 64

    def __init__(self, addr, handler, gateway, upstream, preset, quiet=False):
        ThreadingHTTPServer.__init__(self, addr, handler)
        self.gateway = gateway
        self.upstream = upstream
        self.preset = preset
        self.quiet = quiet
        self.clock = WallClock()
        self.lock = threading.Lock()              # ONE lock: check() reserves atomically (the cap lesson)
        self.opener = _opener()
        self.mod = sys.modules[type(gateway).__module__]
        self.req_cls = getattr(self.mod, "Request")
        self.tally = {"allowed": 0, "blocked": 0, "tokens": 0, "passed": 0, "errors": 0, "reasons": {}}
        self.keys = {}                            # key -> {"allowed","blocked","tokens"}
        self.shown_tally = None
        self.events_shown = 0

    def server_bind(self):
        """No reverse-DNS lookup (getfqdn can stall for seconds on corporate and Windows networks)."""
        socketserver.TCPServer.server_bind(self)
        self.server_name = self.server_address[0]
        self.server_port = self.server_address[1]

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, OSError):              # a dropped connection must not print a traceback
            return
        core.say("proxy error: %s" % exc)

    # -------------------------------------------------------------- talking to the model server
    def forward(self, method, path, raw, key, session, fingerprint):
        """Send one request to the model server. Returns (status, payload dict, headers dict)."""
        hdrs = {}
        if key:
            hdrs["X-API-Key"] = key
        if session:
            hdrs["X-Session"] = session
        if fingerprint:
            hdrs["X-Fingerprint"] = fingerprint
        if raw is not None:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(self.upstream + path, data=raw, headers=hdrs, method=method)
        try:
            with self.opener.open(req, timeout=UPSTREAM_TIMEOUT_S) as r:
                status, body, headers = r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            try:
                status, body, headers = e.code, e.read(), dict(e.headers)
            finally:
                e.close()
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise UpstreamDown(str(getattr(e, "reason", e)))
        try:
            payload = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError, OverflowError):
            payload = {"error": "upstream_http_%d" % status}
        keep = {}
        if "Retry-After" in headers:
            keep["Retry-After"] = headers["Retry-After"]
        return status, payload, keep

    # -------------------------------------------------------------- reading what the caller asked for
    @staticmethod
    def describe(path, key, body):
        """(items, tokens, recipes) of a model request, or None when the request is not well formed
        (then it goes to the model server ungated, which answers 400/401; no model work is done)."""
        if not (isinstance(key, str) and srvmod.KEY_RE.match(key)) or not isinstance(body, dict):
            return None
        if path == "/v0/price":
            cups = body.get("cups")
            if isinstance(cups, bool) or not isinstance(cups, int) or not 1 <= cups <= 1000:
                return None
            return 1, core.TOKENS_PER_RECIPE, None
        if path == "/v3/next":
            words = body.get("prompt")
            if not isinstance(words, list) or not 1 <= len(words) <= models.MAX_PROMPT:
                return None
            if not all(isinstance(w, str) for w in words):
                return None
            return 1, models.VOCAB_SIZE, None
        try:
            recipes = srvmod.ChaiServer._recipes(body)             # the same checks the model server makes
        except srvmod._Bad:
            return None
        return len(recipes), core.TOKENS_PER_RECIPE * len(recipes), recipes

    # -------------------------------------------------------------- the gateway path
    def gated_call(self, path, key, raw, body, session, fingerprint, what):
        """check -> forward -> settle -> shape.  Returns (status, payload, headers)."""
        items, tokens, recipes = what
        gw = self.gateway
        req = self.req_cls(key=key, tier=srvmod.tier_of(key), endpoint=path, items=items, tokens=tokens,
                           session=session, fingerprint=fingerprint, recipes=recipes)
        # --- STEP LIVE 1: decide.  check() RESERVES the money under the lock, so 20 parallel callers
        # cannot all see "$9 spent, cap $10" at the same moment.
        with self.lock:
            try:
                verdict = gw.check(req, self.clock.now())
            except Exception as e:                                  # fail closed: a gateway bug never lets traffic through
                self.note(key, path, items, 0, "ERROR", "gateway error: %s" % e)
                self.tally["errors"] += 1
                return 500, {"error": "gateway_error"}, {}
            if not verdict.allowed:
                status, payload, headers = srvmod.ChaiServer._refusal(verdict)
                self.count(key, False, 0, verdict.reason)
                self.note(key, path, items, 0, "BLOCK", "%d %s" % (status, verdict.reason))
                self.show_new_events()
                return status, payload, headers
        # --- STEP LIVE 2: call the model OUTSIDE the lock, so allowed callers still run in parallel.
        used = 0
        status, payload, headers = 500, {"error": "gateway_error"}, {}
        try:
            try:
                status, payload, headers = self.forward("POST", path, raw, key, session, fingerprint)
            except UpstreamDown as e:
                status, payload, headers = 502, {"error": "upstream_down", "detail": str(e)}, {}
            if status == 200:
                used = payload.get("cost_tokens", tokens) if isinstance(payload, dict) else tokens
        finally:
            # --- STEP LIVE 3: settle (spend what was really used, release the reservation), then shape.
            with self.lock:
                gw.settle(req, verdict, used, self.clock.now())
                if status == 200:
                    payload = gw.shape(req, payload)
                self.count(key, status == 200, used, "ok" if status == 200 else "upstream %d" % status)
                if status == 200:
                    self.note(key, path, items, used, "ALLOW", "")
                else:
                    self.note(key, path, items, 0, "ERROR", "upstream said %d" % status)
                self.show_new_events()
        return status, payload, headers

    def passthrough(self, method, path, raw, key, session, fingerprint):
        try:
            status, payload, headers = self.forward(method, path, raw, key, session, fingerprint)
        except UpstreamDown as e:
            return 502, {"error": "upstream_down", "detail": str(e)}, {}
        if path == "/health" and status == 200 and isinstance(payload, dict):
            payload["gateway"] = self.preset                          # the room sees which defence is on
        with self.lock:
            self.tally["passed"] += 1
        return status, payload, headers

    # -------------------------------------------------------------- bookkeeping and the terminal
    def count(self, key, allowed, tokens, reason):
        t = self.tally
        info = self.keys.setdefault(key, {"allowed": 0, "blocked": 0, "tokens": 0})
        if allowed:
            t["allowed"] += 1
            t["tokens"] += tokens
            info["allowed"] += 1
            info["tokens"] += tokens
        else:
            t["blocked"] += 1
            info["blocked"] += 1
            t["reasons"][reason] = t["reasons"].get(reason, 0) + 1

    def note(self, key, path, items, tokens, verdict, detail):
        if self.quiet:
            return
        what = "%d rec" % items if path.endswith("taste") else ("1 call" if items else "")
        extra = detail if detail else "$%.4f" % _price(tokens)
        core.say("%s  %-18s %-10s %-8s %-5s %s" % (time.strftime("%H:%M:%S"), key[:18], path, what, verdict, extra))

    def show_new_events(self):
        """Bans, alerts and breaker changes recorded by the gateway (it keeps a list called events)."""
        events = getattr(self.gateway, "events", None)
        if not events:
            return
        while self.events_shown < len(events):
            ev = events[self.events_shown]
            self.events_shown += 1
            if isinstance(ev, dict):
                core.say("  EVENT  %s  %s  %s" % (ev.get("kind", "?"), ev.get("key", ""), ev.get("detail", "")))

    def tally_line(self):
        t = self.tally
        why = " ".join("%s %d" % (k, v) for k, v in sorted(t["reasons"].items()))
        return ("tally  allowed %s  blocked %s%s  keys %d  tokens %s  (illustration $%.2f)" % (
            core.fmt(t["allowed"]), core.fmt(t["blocked"]), (" (%s)" % why) if why else "", len(self.keys),
            core.fmt(t["tokens"]), _price(t["tokens"])))

    def tally_loop(self, stop):
        while not stop.wait(TALLY_EVERY_S):
            with self.lock:
                snap = (self.tally["allowed"], self.tally["blocked"], self.tally["errors"])
                if snap == self.shown_tally:
                    continue                                            # nothing new: stay quiet
                self.shown_tally = snap
                line = self.tally_line()
            core.say(line)


class ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    timeout = 20
    server_version = "ChaiGateway"
    sys_version = ""

    def log_message(self, *args):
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
        srv = self.server
        path = self.path.split("?")[0]
        raw = None
        if method == "POST":
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > srvmod.MAX_BODY:
                left = max(0, min(n, 1 << 20))
                while left > 0:                                      # read and drop, so the client sees our answer
                    chunk = self.rfile.read(min(left, 65536))
                    if not chunk:
                        break
                    left -= len(chunk)
                self._send(400, {"error": "bad_request", "detail": "body too large (limit %d bytes)" % srvmod.MAX_BODY}, {})
                return
            raw = self.rfile.read(n) if n else b""
        key = self.headers.get("X-API-Key")
        session = self.headers.get("X-Session")
        fingerprint = self.headers.get("X-Fingerprint")
        what = None
        body = None
        if method == "POST" and path in GATED:
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError, RecursionError, OverflowError):
                body = None
            what = srv.describe(path, key, body)
        if what is not None:
            status, payload, headers = srv.gated_call(path, key, raw, body, session, fingerprint, what)
        else:
            status, payload, headers = srv.passthrough(method, path, raw, key, session, fingerprint)
        self._send(status, payload, headers)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


# ---------------------------------------------------------------- lab.py gateway
def add_args_gateway(p):
    p.add_argument("--preset", default="detect", metavar="P",
                   help="which defences to switch on: none window bucket tokens cap breaker pool leakless detect "
                        "(default detect = all of them)")
    p.add_argument("--port", type=int, default=core.GATEWAY_PORT, help="gateway port (default %d)" % core.GATEWAY_PORT)
    p.add_argument("--upstream", default="http://127.0.0.1:%d" % core.DEFAULT_PORT, metavar="URL",
                   help="the ChaiBot server behind it (default http://127.0.0.1:%d; "
                        "if nothing answers there a private one starts inside this process)" % core.DEFAULT_PORT)
    p.add_argument("--room", action="store_true",
                   help="let the whole room reach the GATEWAY (binds 0.0.0.0 after a warning); the model stays on 127.0.0.1")
    p.add_argument("--quiet", action="store_true", help="no line per decision, only the tally every 5 s")


def _probe(opener, url):
    try:
        with opener.open(url + "/health", timeout=UPSTREAM_PROBE_S) as r:
            d = json.loads(r.read().decode("utf-8"))
        return isinstance(d, dict) and d.get("api") == "chaibot"
    except Exception:
        return False


def cmd_gateway(args):
    gw = room.build_gateway(args.preset)                       # unknown preset: a clear error before anything starts
    url, _host = _normalise(args.upstream)
    private = None
    if _probe(_opener(), url):
        upstream_note = "model server  %s" % url
    else:
        private, url = srvmod.serve_in_thread(0)
        upstream_note = "no ChaiBot server answered at %s: started a private one on %s (inside this process)" % (
            args.upstream, url.replace("http://", ""))
    host = "0.0.0.0" if args.room else "127.0.0.1"
    try:
        proxy = GatewayProxy((host, args.port), ProxyHandler, gw, url, args.preset, quiet=args.quiet)
    except OSError as e:
        if private is not None:
            srvmod.stop_server(private)
        raise srvmod.PortBusy("cannot listen on %s:%d (%s). Is another gateway already running?  "
                              "Pick another port with --port %d." % (host, args.port, e.strerror or e, args.port + 10))
    core.RUN_INFO["server_mode"] = "room" if args.room else "local"
    if args.room:
        core.say("WARNING: room mode. Anyone on this Wi-Fi can reach this gateway at http://%s:%d . "
                 "No secrets are served. Ctrl+C to stop." % (srvmod.lan_ip(), args.port))
    else:
        core.say("gateway on http://127.0.0.1:%d  (this laptop only). Ctrl+C to stop." % args.port)
    core.say("preset   %s    clock: real (seconds since start)    prices: illustration, %.2f per million tokens" % (
        args.preset, core.PRICE_PER_MTOK))
    core.say(upstream_note)
    shown = srvmod.lan_ip() if args.room else "127.0.0.1"
    core.say("try      %s lab.py copy --server http://%s:%d     (only the speaker's own thief shares a key)"
             % (core.PY, shown, args.port))
    core.say("room     each attendee gets a key of their own (room-<random>, or --name <nick>)")
    core.say("")
    stop = threading.Event()
    t = threading.Thread(target=proxy.tally_loop, args=(stop,), daemon=True)
    t.start()
    try:
        proxy.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        core.say("")
        core.say("stopped")
    finally:
        stop.set()
        try:
            proxy.server_close()
        except Exception:
            pass
        if private is not None:
            srvmod.stop_server(private)
    core.say(proxy.tally_line())
    data = {"preset": args.preset, "tally": dict((k, v) for k, v in proxy.tally.items()),
            "keys": proxy.keys, "events": [e for e in (getattr(gw, "events", None) or [])[:50] if isinstance(e, dict)]}
    claims = [{"id": "live-run", "text": "live run: numbers depend on timing", "holds": True}]
    core.write_results("gateway-live", {"preset": args.preset, "port": args.port, "room": bool(args.room)},
                       data, claims, run={"live": True})
    core.say("saved results/gateway-live.json   (live run, not on the slide)")
    return 0
