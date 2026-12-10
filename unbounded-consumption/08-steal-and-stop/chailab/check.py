"""check.py: `python3 lab.py check` proves your laptop is ready (about 3 seconds).

It checks: Python version, operating system, console encoding, the three secret files (sha256),
a round trip to a private ChaiBot server, and a speed test (so you know how long `copy` will take).
Same fingerprint on every laptop = same secret models = same numbers as the slide.
"""
import hashlib
import platform
import sys
import time

from . import core
from .client import Api

SECRET_SHA16 = {"chaibot_v1.json": "df161884b74d417b",
                "chaibot_v2.json": "003a1ddacd8641b4",
                "chaibot_v3.json": "53c18a5a1664676a"}
BENCH_UPDATES = 20000
COPY_TRAININGS = 8                       # the copy step trains 4 question counts x (labels, scores)
SLOW_S = 45
# three fixed recipes; the fingerprint is the hash of the API's answers about them
FIXED = [[3.5, 100.0, 2.0, 4.0, 2.0, 5.0],        # a middle recipe
         [2.4, 150.0, 2.0, 4.0, 2.0, 5.0],        # the centre of the masala zone
         [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]]          # the plainest recipe


def add_args_check(p):
    p.add_argument("--no-server", action="store_true", dest="no_server",
                   help="test without HTTP (call the server code directly)")


def _row(name, value, ok):
    core.say("  %-13s %-38s %s" % (name, value, "OK" if ok else "PROBLEM"))


def _sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16]


def _benchmark():
    """Train a throwaway net for 20,000 updates and measure updates per second."""
    import random
    rng = random.Random(5)
    xs = [core.unit(core.random_recipe(rng)) for _ in range(100)]
    ts = [rng.random() * 2.0 - 1.0 for _ in range(100)]
    net = core.Net(core.COPY_HIDDEN, 1)
    t0 = time.perf_counter()
    net.train(xs, ts, BENCH_UPDATES, 0.05, 0.0005, 1)
    dt = max(1e-6, time.perf_counter() - t0)
    return int(BENCH_UPDATES / dt)


def cmd_check(args):
    t_start = time.time()
    core.say("ChaiLab check   (lab %s)" % core.LAB)
    core.say("")
    problems = []
    claims = []

    pv = platform.python_version()
    ok = sys.version_info >= (3, 9)
    _row("python", "%s (needs 3.9 or newer)" % pv, ok)
    if not ok:
        problems.append("Install Python 3.9+ from python.org, or pair with your neighbour.")
    claims.append({"id": "python-3-9-plus", "text": "Python is 3.9 or newer", "holds": ok})

    enc = getattr(sys.stdout, "encoding", None) or "unknown"
    _row("system", "%s %s, console %s" % (platform.system(), platform.release(), enc), True)

    sha = {}
    ok = True
    for name in sorted(SECRET_SHA16):
        try:
            sha[name] = _sha16(core.secret_path(name))
        except OSError:
            sha[name] = "missing"
        if sha[name] != SECRET_SHA16[name]:
            ok = False
    good = len([1 for n in SECRET_SHA16 if sha[n] == SECRET_SHA16[n]])
    _row("secret files", "%d of 3 match their sha256" % good, ok)
    if not ok:
        problems.append("A secret file is missing or changed. Re-download the zip, or run: "
                        "%s tools/make_secrets.py" % core.PY)
    claims.append({"id": "secrets-match", "text": "the three secret files match", "holds": ok})

    answers = None
    ok = False
    mode = "?"
    try:
        api = Api(no_server=args.no_server, key="solo-check", verbose=False)
        mode = api.mode
        health = api.health()
        v1 = api.taste("v1", FIXED)["scores"]
        v2 = api.taste("v2", FIXED)["scores"]
        v0 = api.price(3)["price_rs"]
        words = api.next(["masala", "chai"])["scores"]
        answers = [v0, v1, v2, words["chai"]]
        ok = bool(health.get("ok"))
        _row("private API", "answers (v2 said %.2f; %s)" % (v2[0], "port " + api.url.rsplit(":", 1)[-1]
                                                          if api.url else "in-process"), ok)
        api.close()
    except Exception as e:                                  # show the reason, never a traceback
        _row("private API", "failed: %s" % str(e)[:60], False)
        problems.append("The local test server could not start. Try:  %s lab.py check --no-server" % core.PY)
    claims.append({"id": "api-round-trip", "text": "a private server answered", "holds": ok})

    ups = _benchmark()
    projected = core.fmt(int(COPY_TRAININGS * core.COPY_UPDATES / float(ups) + 1.0))
    projected_s = COPY_TRAININGS * core.COPY_UPDATES / float(ups) + 1.0
    slow = projected_s > SLOW_S
    _row("speed", "%s updates/s" % core.fmt(ups), True)
    core.say("                your 'copy' step will take about %s s%s" % (
        projected, "  (slow: use  %s lab.py copy --quick, about 3x faster)" % core.PY if slow else ""))

    core.say("")
    if problems or answers is None:
        core.say("NOT READY")
        for p in problems:
            core.say("  - " + p)
        return 1
    data = {"secrets_sha": sha, "answers": answers}
    fp = core.fingerprint(data)
    core.say("READY   fingerprint: %s   (same on every laptop = same secret models)" % fp)
    run = {"bench_updates_per_s": ups, "projected_copy_s": float("%.0f" % projected_s), "server_mode": mode,
           "elapsed_s": float("%.1f" % (time.time() - t_start))}
    core.write_results("check", {"no_server": bool(args.no_server)}, data, claims, run=run)
    return 0
