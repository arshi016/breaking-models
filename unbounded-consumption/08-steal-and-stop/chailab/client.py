"""client.py: how attack code talks to the ChaiBot API (the attack itself never reads secret/; a few steps
peek into it once at the very end, only to print whether the stolen answer was right).

    from chailab.client import Api
    api = Api(server=args.server, key="solo-1", no_server=args.no_server)
    r = api.price(3)                         # {"model": "v0", "price_rs": 100, ...}

Where does the server come from?
  * nothing given     a ChaiBot server already on 127.0.0.1:8606 is used (the speaker's two-terminal demo);
                      otherwise a private server starts on a free port in a thread (solo mode, one terminal)
  * server=URL        room mode: that server; no answer within 3 s -> "running solo instead"
  * no_server=True    no HTTP at all: the same server code is called directly (a firewall cannot block it)
Always 127.0.0.1 (never "localhost": Windows tries IPv6 first and can stall), never a proxy.
"""
import atexit
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from . import core, server as srvmod

TIMEOUT_S = 5
PROBE_S = 0.3
ROOM_PROBE_S = 3
MAX_WAIT_S = 3                 # never sleep longer than this for one 429/503
MAX_RETRIES = 40
GIVE_UP_S = 20                 # a live gateway that makes us wait this long in total has made its point


class ApiError(core.LabError):
    """The API said no for a reason that is not the gateway (bad request, server down)."""


class GatewayStop(Exception):
    """The gateway stopped you: 401 unknown key, 402 cap, 403 detect/lookalike (or too_big)."""

    def __init__(self, reason, status=0):
        Exception.__init__(self, "the gateway stopped you (%s)" % reason)
        self.reason = reason
        self.status = status


class TooBig(GatewayStop):
    """429 too_big: this one request is larger than the whole bucket. Send fewer recipes."""


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))      # ignore proxy env variables


def _normalise(url):
    if "://" not in url:
        url = "http://" + url
    p = urllib.parse.urlsplit(url)
    host = p.hostname or "127.0.0.1"
    if host == "localhost":
        host = "127.0.0.1"
    port = p.port or core.DEFAULT_PORT
    return "http://%s:%d" % (host, port), host


class Api(object):
    def __init__(self, server=None, key="solo-1", allow_room_fallback=True, no_server=False, verbose=True,
                 session=None, fingerprint=None):
        self.key = key
        self.session = session
        self.fingerprint = fingerprint
        self.verbose = verbose
        self.mode = None
        self.url = None
        self.last_status = None
        self.last_error = None
        self.blocked = 0               # how many 429/503 answers this client has waited out
        self.waited_s = 0
        self.requests = 0
        self._opener = _opener()
        self._private = None
        self._direct = None
        if no_server:
            self._direct = srvmod.make_server(bind=False, log_path="auto")
            self.mode = "direct"
            self._say("no-server mode: calling the ChaiBot code directly (no HTTP)")
        elif server:
            url, host = _normalise(server)
            if self._probe(url, ROOM_PROBE_S):
                self.url, self.mode = url, ("local" if host == "127.0.0.1" else "room")
            elif host != "127.0.0.1" and allow_room_fallback:
                self._say("cannot reach the room server; running solo instead")
                self._start_private()
            else:
                port = url.rsplit(":", 1)[-1]
                raise ApiError("nothing answers at %s. Start it with:  %s lab.py server%s   "
                               "(or leave out --server to run solo)"
                               % (url, core.PY, "" if port == str(core.DEFAULT_PORT) else " --port " + port))
        else:
            url = "http://127.0.0.1:%d" % core.DEFAULT_PORT
            if self._probe(url, PROBE_S):
                self.url, self.mode = url, "local"
                self._say("using the ChaiBot server already running on %s" % url)
            else:
                self._start_private()
        core.RUN_INFO["server_mode"] = self.mode
        atexit.register(self.close)

    # -------------------------------------------------------------- setup helpers
    def _say(self, line):
        if self.verbose:
            core.say(line)

    def _probe(self, url, timeout):
        try:
            with self._opener.open(url + "/health", timeout=timeout) as r:
                d = json.loads(r.read().decode("utf-8"))
            return isinstance(d, dict) and d.get("api") == "chaibot"
        except Exception:
            return False

    def _start_private(self):
        self._private, self.url = srvmod.serve_in_thread(0)
        self.mode = "private"
        self._say("started a private ChaiBot API on %s (solo mode)" % self.url.replace("http://", ""))

    def close(self):
        if self._private is not None:
            srvmod.stop_server(self._private)
            self._private = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @property
    def server(self):
        """The in-process server object (private and direct modes), else None. For tests and dashboards."""
        return self._direct or self._private

    # -------------------------------------------------------------- one request
    def _once(self, method, path, body, session, fingerprint):
        if self._direct is not None:
            status, payload, headers = self._direct.dispatch(method, path, self.key, body, session, fingerprint)
            return status, json.loads(json.dumps(payload)), headers
        data = None
        hdrs = {"X-API-Key": self.key}
        if session:
            hdrs["X-Session"] = session
        if fingerprint:
            hdrs["X-Fingerprint"] = fingerprint
        if body is not None:
            data = json.dumps(body).encode("ascii")
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(self.url + path, data=data, headers=hdrs, method=method)
        try:
            with self._opener.open(req, timeout=TIMEOUT_S) as r:
                return r.status, json.loads(r.read().decode("utf-8")), dict(r.headers)
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads(e.read().decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                payload = {"error": "http_%d" % e.code}
            finally:
                e.close()                      # avoids a ResourceWarning on newer Pythons
            return e.code, payload, dict(e.headers)
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ApiError("cannot talk to the ChaiBot API at %s (%s)" % (self.url, getattr(e, "reason", e)))

    def _call(self, method, path, body=None, session=None, fingerprint=None):
        session = session or self.session
        fingerprint = fingerprint or self.fingerprint
        retries = 0
        while True:
            self.requests += 1
            status, payload, headers = self._once(method, path, body, session, fingerprint)
            self.last_status = status
            if status == 200:
                return payload
            err = payload.get("error", "error")
            self.last_error = err
            if status == 429 and err == "too_big":
                raise TooBig(err, status)
            if status in (429, 503):
                retries += 1
                if retries > MAX_RETRIES:
                    raise GatewayStop(err, status)
                ra = payload.get("retry_after")
                if ra is None:
                    try:
                        ra = int(headers.get("Retry-After", 1))
                    except (TypeError, ValueError):
                        ra = 1
                wait = max(1, min(int(ra), MAX_WAIT_S))
                if self.waited_s + wait > GIVE_UP_S:
                    self._say("rate limited for %d s already: that IS the lesson (the gateway lets you ask "
                              "almost nothing). Stopping here; you keep what you got so far." % self.waited_s)
                    raise GatewayStop(err, status)
                self.blocked += 1
                self.waited_s += wait
                self._say("blocked (%s): waiting %d s" % (err, wait))
                time.sleep(wait)
                continue
            if status in (401, 402, 403):
                raise GatewayStop(err, status)
            raise ApiError("%s %s -> %d %s %s" % (method, path, status, err, payload.get("detail", "")))

    # -------------------------------------------------------------- the API
    def health(self):
        return self._call("GET", "/health")

    def docs(self):
        return self._call("GET", "/docs")

    def price(self, cups, **kw):
        return self._call("POST", "/v0/price", {"cups": cups}, **kw)

    def taste(self, version, recipes, **kw):
        """version "v1" or "v2"; up to 100 recipes per call. v2 returns scores AND labels
        (labels only if the server or gateway hides scores)."""
        if version not in ("v1", "v2"):
            raise ApiError("version must be 'v1' or 'v2'")
        return self._call("POST", "/%s/taste" % version, {"recipes": recipes}, **kw)

    def taste_many(self, version, recipes, batch=core.MAX_BATCH, progress=None, **kw):
        """Ask in batches of up to 100. Returns {"scores": [...] (if the API gave them), "labels": [...],
        "cost_tokens": total, "calls": n}."""
        scores, labels, cost, calls = [], [], 0, 0
        for i in range(0, len(recipes), batch):
            d = self.taste(version, recipes[i:i + batch], **kw)
            scores.extend(d.get("scores", []))
            labels.extend(d.get("labels", []))
            cost += d.get("cost_tokens", 0)
            calls += 1
            if progress:
                progress(min(len(recipes), i + batch), len(recipes))
        out = {"cost_tokens": cost, "calls": calls}
        if scores:
            out["scores"] = scores
        if labels:
            out["labels"] = labels
        return out

    def exam(self):
        return self._call("GET", "/v2/exam")

    def grade(self, predictions, questions, mode, name):
        return self._call("POST", "/v2/grade", {"exam_id": srvmod.EXAM_ID, "predictions": predictions,
                                                "questions": questions, "mode": mode, "name": name})

    def vocab(self):
        return self._call("GET", "/v3/vocab")

    def next(self, prompt_words, **kw):
        return self._call("POST", "/v3/next", {"prompt": prompt_words}, **kw)

    def leaderboard(self):
        return self._call("GET", "/leaderboard")
