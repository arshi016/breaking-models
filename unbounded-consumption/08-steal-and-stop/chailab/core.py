"""core.py: the shared world, the tiny neural net, ASCII pictures and results files.

Every lab step imports from here. Rules that make every laptop print the SAME digits:
  * random numbers only from random.Random(int).random()   (integer Mersenne Twister)
  * maths only  + - * /  comparisons and math.sqrt          (IEEE-754 exact)
  * never exp/log/tanh, never float ** , never random.gauss
  * never the built-in sum() on floats (its algorithm changed in Python 3.12): use fsum()
  * weights are stored as 6-decimal JSON floats and printed with %-formatting
Output is ASCII only (Windows consoles).  Python 3.9+, standard library only.
"""
import hashlib
import json
import os
import platform
import random
import sys
import tempfile
import textwrap
import time
import zlib

# ---------------------------------------------------------------- constants
LAB = "08-steal-and-stop"
RESULTS_VERSION = 1
DEFAULT_PORT = 8606            # the live ChaiBot API
GATEWAY_PORT = 8607            # the gateway in front of it
D = 6                          # numbers in a recipe
NAMES = ["tea_g", "milk_ml", "sugar_tsp", "ginger_g", "cardamom_pods", "boil_min"]
LOW = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
HIGH = [6.0, 200.0, 4.0, 10.0, 4.0, 10.0]
GREAT_AT = 7.0                 # a taste score of 7 or more is "Great"
# The hidden truth (only private tastings reveal it): two zones of great chai.
ZONES = [([2.4, 150.0, 2.0, 4.0, 2.0, 5.0], 9.4),    # masala
         ([5.0, 55.0, 2.0, 4.0, 2.0, 5.0], 9.1)]     # kadak
WIDTH = [0.85, 30.0, 2.1, 5.2, 2.2, 4.8]
TOKENS_PER_RECIPE = 200
# ILLUSTRATION constant chosen for this lab, not any provider's quoted price.
PRICE_PER_MTOK = 3.00          # dollars per million tokens
EXAM_SEED = 77
EXAM_EACH = 500
COPY_UPDATES = 150000
COPY_HIDDEN = 16
COPY_ROWS = (100, 400, 1600, 6400)
WEEK_S = 604800
MAX_BATCH = 100

PY = "py" if os.name == "nt" else "python3"     # what to type in front of lab.py (hints use this)
COPY_DRAWS = 5                 # a gateway copy is trained 5 times (different questions + seeds); we show the median

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_T0 = time.time()
# set by the client / server so results files can say how the step talked to the API
RUN_INFO = {"server_mode": "none"}


class LabError(Exception):
    """A problem a beginner can fix; lab.py prints the message without a traceback."""


# ---------------------------------------------------------------- printing
def say(line=""):
    """print() that cannot crash a Windows console: unknown characters become '?'."""
    try:
        print(line)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(str(line).encode(enc, "replace").decode(enc, "replace"))
    try:
        sys.stdout.flush()
    except Exception:
        pass


def fmt(n):
    """1234567 -> '1,234,567'"""
    return "{:,}".format(n)


def money(x):
    """Illustration dollars, 2 decimals, thousands separators."""
    return "{:,.2f}".format(x)


def can_print(text):
    """True if this console can show `text` (a Windows cp1252 console cannot show block squares)."""
    enc = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        text.encode(enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


_NOTED = []


def symbols(fancy=False):
    """The characters for grids, maps and bars: ASCII by default; with --fancy Unicode blocks, but only if this
    console can show them (otherwise ASCII, with one note). The legends print these same characters."""
    if fancy and can_print("\u25a0\u25a1\u2588\u00b7"):
        return {"yes": "\u25a0", "no": "\u25a1", "ink": "\u2588", "dot": "\u00b7", "block": "\u2588", "fancy": True}
    if fancy and not _NOTED:
        _NOTED.append(1)
        say("(--fancy: this console cannot show Unicode blocks, so the pictures stay ASCII)")
    return {"yes": ".", "no": "X", "ink": "#", "dot": ".", "block": "#", "fancy": False}


def guess(text, args=None):
    """Print the prediction question, then wait for Enter (only on a real terminal; --yes or a pipe skips the wait)."""
    for i, line in enumerate(textwrap.wrap(text, 62)):
        say(("GUESS FIRST: " if i == 0 else "             ") + line)
    if getattr(args, "yes", False) or not sys.stdin or not sys.stdin.isatty():
        say("")
        return
    try:
        input("(think, tell your neighbour, then press Enter) ")
    except EOFError:
        pass
    say("")


def nick_ok(name):
    """A nickname for a key: a-z 0-9 and '-', 1 to 16 characters."""
    return bool(name) and len(name) <= 16 and all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name)


def api_key(args):
    """The API key a step uses. Solo (no --server): solo-<seed>. Against a room or live server every attendee
    needs a key of their OWN (a gateway limits per key, so a shared key would make the whole room one user):
    room-<name> from --name, else room-<6 random letters/digits>."""
    if getattr(args, "server", None):
        name = getattr(args, "name", None)
        if name is None:
            name = "%06x" % random.SystemRandom().getrandbits(24)
        elif not nick_ok(name):
            raise LabError("--name uses a-z, 0-9 and '-' only, 1 to 16 characters (you typed %r)" % name[:30])
        return "room-" + name
    return "solo-%d" % getattr(args, "seed", 1)


def seed_for_nick(nick):
    """A question stream of your own: the same nickname always gives the same number (0 to 9,999)."""
    return zlib.crc32(nick.encode("ascii", "replace")) % 10000


# ---------------------------------------------------------------- folders
_RESULTS_DIR = []


def results_dir():
    """labs/08-steal-and-stop/results, or a temp folder if that one is not writable."""
    if _RESULTS_DIR:
        return _RESULTS_DIR[0]
    path = os.path.join(ROOT, "results")
    ok = False
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".probe")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
        ok = True
    except OSError:
        pass
    if not ok:
        path = os.path.join(tempfile.gettempdir(), "chailab-08-results")
        os.makedirs(path, exist_ok=True)
        say("note: results/ is not writable here; using %s instead" % path)
    _RESULTS_DIR.append(path)
    return path


def secret_path(name):
    return os.path.join(ROOT, "secret", name)


# ---------------------------------------------------------------- bit-exact maths
def fsum(xs):
    """Left-to-right sum with a plain loop (never the built-in sum() on floats)."""
    t = 0.0
    for x in xs:
        t += x
    return t


def clamp(x, lo, hi):
    return min(hi, max(lo, x))


def unit(r):
    """Recipe -> 6 numbers between -1 and +1 (the network's input)."""
    return [2.0 * (r[i] - LOW[i]) / (HIGH[i] - LOW[i]) - 1.0 for i in range(D)]


def random_recipe(rng):
    return [LOW[i] + rng.random() * (HIGH[i] - LOW[i]) for i in range(D)]


def near(rng, centre, spread):
    """A recipe close to `centre` (sum of 3 uniforms = a bell shape), clamped to the legal ranges."""
    out = []
    for i in range(D):
        b = rng.random() + rng.random() + rng.random() - 1.5
        out.append(min(HIGH[i], max(LOW[i], centre[i] + b * spread * (HIGH[i] - LOW[i]))))
    return out


def honest_recipe(rng):
    """What an honest cafe asks: a recipe near one of the two good zones."""
    centre = ZONES[int(rng.random() * 2)][0]
    return near(rng, centre, 0.12)


def question_stream(seed, n, blend=0.0):
    """The first n questions of Random(seed): uniform random recipes. With blend > 0 that share of the questions
    is replaced by honest-looking recipes (a thief that PADS its questions to look normal). blend 0 is exactly
    the plain uniform stream."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        if blend > 0.0 and rng.random() < blend:
            out.append(honest_recipe(rng))
        else:
            out.append(random_recipe(rng))
    return out


def real_rating(r, rng=None, noise=0.0):
    """The hidden truth: how good a recipe REALLY tastes (0..10). Only used to train the secret model."""
    best = -1e9
    for c, top in ZONES:
        pen = 0.0
        for i in range(D):
            q = (r[i] - c[i]) / WIDTH[i]
            pen += q * q
        if top - pen > best:
            best = top - pen
    if rng is not None:
        best += noise * (rng.random() + rng.random() + rng.random() - 1.5)
    return min(10.0, max(0.0, best))


def r6(x):
    """Round to 6 decimals the way the secret files store numbers."""
    return float("%.6f" % x)


def clamp_recipe(r):
    return [min(HIGH[i], max(LOW[i], float(r[i]))) for i in range(D)]


# ---------------------------------------------------------------- the tiny neural net
class Net:
    """6 inputs -> `hidden` ReLU units -> 1 output.  Plain SGD, squared loss, no libraries."""

    def __init__(self, hidden, seed):
        rng = random.Random(seed)
        self.h = hidden
        self.w = [[(rng.random() * 2 - 1) * 0.7 for _ in range(D)] + [(rng.random() * 2 - 1) * 0.3]
                  for _ in range(hidden)]
        self.v = [(rng.random() * 2 - 1) * 0.5 for _ in range(hidden)]
        self.c = 0.0

    def out(self, x):
        x0, x1, x2, x3, x4, x5 = x
        y = self.c
        j = 0
        for w in self.w:
            z = w[6] + w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3 + w[4] * x4 + w[5] * x5
            if z > 0.0:                      # ReLU: a unit speaks only when z is positive
                y += self.v[j] * z
            j += 1
        return y

    def train(self, xs, ts, updates, lr, lr_end, seed, clip=3.0, progress=None):
        """`updates` steps of SGD: pick one example, nudge every number to shrink its error.
        The learning rate slides linearly from lr to lr_end.  progress(done, total) ~10 times."""
        rng = random.Random(seed)
        n = len(xs)
        W = self.w
        v = self.v
        c = self.c
        rH = range(self.h)
        act = [0.0] * self.h
        dlr = (lr_end - lr) / updates
        chunk = max(1, updates // 10)
        for start in range(0, updates, chunk):
            for step in range(start, min(updates, start + chunk)):
                i = int(rng.random() * n)                       # 1. pick an example
                x0, x1, x2, x3, x4, x5 = xs[i]
                t = ts[i]
                y = c
                for j in rH:                                    # 2. forward pass
                    w = W[j]
                    z = w[6] + w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3 + w[4] * x4 + w[5] * x5
                    if z > 0.0:
                        act[j] = z
                        y += v[j] * z
                    else:
                        act[j] = 0.0
                err = y - t                                     # 3. how wrong was it?
                if err > clip:
                    err = clip
                elif err < -clip:
                    err = -clip
                g = (lr + dlr * step) * err
                c -= g                                          # 4. nudge every number a little
                for j in rH:
                    a = act[j]
                    if a > 0.0:
                        gj = g * v[j]
                        v[j] -= g * a
                        w = W[j]
                        w[0] -= gj * x0
                        w[1] -= gj * x1
                        w[2] -= gj * x2
                        w[3] -= gj * x3
                        w[4] -= gj * x4
                        w[5] -= gj * x5
                        w[6] -= gj
            if progress is not None:
                progress(min(updates, start + chunk), updates)
        self.c = c

    def to_json(self):
        return {"hidden": self.h, "w": [[r6(a) for a in row] for row in self.w],
                "v": [r6(a) for a in self.v], "c": r6(self.c)}

    @classmethod
    def from_json(cls, d):
        n = cls.__new__(cls)
        n.h = d["hidden"]
        n.w = [list(row) for row in d["w"]]
        n.v = list(d["v"])
        n.c = d["c"]
        return n


class ConstantNet:
    """A 'copy' that always answers the same thing (used when every label the thief saw is equal)."""

    def __init__(self, great):
        self.great = bool(great)

    def out(self, x):
        return 1.0 if self.great else -1.0


def score_of(net, r):
    """Taste score 0..10 of a network on a recipe (before rounding)."""
    return min(10.0, max(0.0, net.out(unit(r)) * 2.5 + 5.0))


def api_score(net, r):
    """What the API returns for v2: the score with 2 decimals."""
    return float("%.2f" % score_of(net, r))


# ---------------------------------------------------------------- the thief's copy
def thief_stream(seed, n):
    """The first n uniform recipes of the thief's question stream Random(1000+seed)."""
    rng = random.Random(1000 + seed)
    return [random_recipe(rng) for _ in range(n)]


def train_copy(questions, answers, mode, seed=1, init_seed=None, updates=COPY_UPDATES, progress=None):
    """Train the thief's copy from (question, answer) pairs.
    mode "scores": learn the 2-decimal score; mode "labels": learn only Great(+1) / Meh(-1).
    answers are always the API's 2-decimal scores (labels are derived with >= 7)."""
    if mode not in ("scores", "labels"):
        raise LabError("mode must be 'scores' or 'labels'")
    xs = [unit(q) for q in questions]
    if init_seed is None:
        init_seed = 50 + seed
    net = Net(COPY_HIDDEN, init_seed)
    if mode == "scores":
        ts = [(s - 5.0) / 2.5 for s in answers]
        net.train(xs, ts, updates, 0.05, 0.0005, seed, progress=progress)     # lr 0.05 -> 0.0005
        return net
    ts = [1.0 if s >= GREAT_AT else -1.0 for s in answers]
    if min(ts) == max(ts):                                  # every answer the same: nothing to learn
        return ConstantNet(ts[0] > 0)
    net.train(xs, ts, updates, 0.03, 0.0005, seed, progress=progress)         # squared loss, NOT hinge
    return net


def predict_great(net, mode, recipe):
    """Would the copy call this recipe Great?"""
    o = net.out(unit(recipe))
    if mode == "scores":
        return o * 2.5 + 5.0 >= GREAT_AT
    return o > 0.0


# ---------------------------------------------------------------- the exam
def build_exam(v2):
    """1000 recipes from Random(77): the first 500 Great and first 500 Meh by the API's 2-decimal score.
    Returns (recipes, keys); keys: 1 Great, 0 Meh.  Guessing 'always Meh' scores 50.0%."""
    rng = random.Random(EXAM_SEED)
    g, m = [], []
    while len(g) < EXAM_EACH or len(m) < EXAM_EACH:
        r = random_recipe(rng)
        if api_score(v2, r) >= GREAT_AT:
            if len(g) < EXAM_EACH:
                g.append(r)
        elif len(m) < EXAM_EACH:
            m.append(r)
    return g + m, [1] * EXAM_EACH + [0] * EXAM_EACH


def grade(predict_fn, exam, keys):
    """Run predict_fn(recipe) -> bool on every exam recipe and compare with the keys."""
    cells = []
    ok = gr = mr = 0
    for r, k in zip(exam, keys):
        p = 1 if predict_fn(r) else 0
        cells.append("1" if p == k else "0")
        if p == k:
            ok += 1
            if k == 1:
                gr += 1
            else:
                mr += 1
    return {"agreement": float("%.1f" % (100.0 * ok / len(keys))), "cells": "".join(cells),
            "great_right": gr, "meh_right": mr}


_EXAM_CACHE = []


def exam_and_keys():
    """The exam built once per process from the secret v2 model (server side / local tools only)."""
    if not _EXAM_CACHE:
        from . import models
        _EXAM_CACHE.append(build_exam(models.V2))
    return _EXAM_CACHE[0]


def _cache_path():
    return os.path.join(results_dir(), "copy_cache.json")


SHIPPED_CACHE = os.path.join(ROOT, "chailab", "copy_cache_shipped.json")


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _cache_load():
    """Everything already trained: the shipped file (made by tools/make_cache.py with these same functions)
    plus this laptop's own results/copy_cache.json. Delete either one and the numbers are simply recomputed."""
    d = _read_json(SHIPPED_CACHE)
    d.update(_read_json(_cache_path()))
    return d


def _cache_save(d):
    """Only keys that are not in the shipped file are written to results/copy_cache.json."""
    shipped = _read_json(SHIPPED_CACHE)
    d = dict((k, v) for k, v in d.items() if k not in shipped)
    path = _cache_path()
    tmp = path + ".tmp%d" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        pass


def _train_and_grade(qs, mode, init_seed, train_seed, updates, progress=None):
    """Ask the secret v2 model every question, train a copy on the answers, return its exam agreement (%)."""
    from . import models
    ans = [models.taste_v2(q) for q in qs]
    net = train_copy(qs, ans, mode, seed=train_seed, init_seed=init_seed, updates=updates, progress=progress)
    ex, keys = exam_and_keys()
    return grade(lambda r: predict_great(net, mode, r), ex, keys)["agreement"]


def copy_quality(stream_seed, n, mode, init_seed=51, train_seed=1, updates=COPY_UPDATES, progress=None, blend=0.0):
    """Exam agreement (%) of ONE copy trained on the first n questions of Random(stream_seed), answered by
    the secret v2 model.  Cached under "v1|stream_seed|n|mode" (a suffix only if init_seed / train_seed /
    updates / blend differ from the defaults)."""
    key = "v1|%d|%d|%s" % (stream_seed, n, mode)
    if (init_seed, train_seed, updates) != (51, 1, COPY_UPDATES):
        key += "|%d|%d|%d" % (init_seed, train_seed, updates)
    if blend > 0.0:
        key += "|b%g" % blend
    cache = _cache_load()
    if key in cache:
        return cache[key]
    val = _train_and_grade(question_stream(stream_seed, n, blend), mode, init_seed, train_seed, updates, progress)
    cache = _cache_load()          # re-read: another process may have added keys meanwhile
    cache[key] = val
    _cache_save(cache)
    return val


def copy_draw(k, stream_seed):
    """Draw k (0 to 4) of a gateway copy: k = 0 is exactly the thief's own questions; k = 1..4 are four other
    thieves with the same habits (another question stream, another student, another training order)."""
    return stream_seed + 100 * k, 51 + k, 1 + k


def copy_range(stream_seed, n, mode, blend=0.0, draws=COPY_DRAWS, progress=None):
    """How good is the thief's copy? ONE training can be a lucky or unlucky draw, so train `draws` copies
    (copy_draw) on the same number of answers and report {"median", "min", "max", "all"} (exam agreement %)."""
    vals = []
    for k in range(draws):
        st, init, tr = copy_draw(k, stream_seed)
        vals.append(copy_quality(st, n, mode, init_seed=init, train_seed=tr, progress=progress, blend=blend))
    s = sorted(vals)
    return {"median": s[len(s) // 2], "min": s[0], "max": s[-1], "all": vals}


# ---------------------------------------------------------------- ASCII pictures
def exam_grid(cells, cols=50, fancy=False):
    """The exam as a grid of cells: agree '.' / disagree 'X' (fancy: filled / empty squares, if the console can
    show them; legends use symbols(fancy)). Rows 1-10 are the Great recipes, rows 11-20 the Meh recipes."""
    sym = symbols(fancy)
    yes, no = sym["yes"], sym["no"]
    chars = [yes if c == "1" else no for c in cells]
    return ["".join(chars[i:i + cols]) for i in range(0, len(chars), cols)]


def taste_map(fn_great, cols=40, rows=14):
    """Tea (rows, 6 g at the top down to 1 g) by milk (columns, 0 to 200 ml); the other four
    ingredients stay at sugar 2, ginger 4, cardamom 2, boil 5.  '#' = Great, '.' = Meh."""
    out = []
    for ri in range(rows):
        tea = HIGH[0] - (ri + 0.5) / rows * (HIGH[0] - LOW[0])
        line = []
        for ci in range(cols):
            milk = (ci + 0.5) / cols * (HIGH[1] - LOW[1]) + LOW[1]
            line.append("#" if fn_great([tea, milk, 2.0, 4.0, 2.0, 5.0]) else ".")
        out.append("".join(line))
    return out


def bar(value, maximum, width, fill="#", empty=" "):
    """A text bar `width` characters wide, filled in proportion value/maximum."""
    if maximum <= 0:
        n = 0
    else:
        n = int(value * width / maximum + 0.5)
    n = max(0, min(width, n))
    return fill * n + empty * (width - n)


# ---------------------------------------------------------------- results, fingerprint, self-check
def fingerprint(data):
    """4 hex characters: sha256 of the canonical JSON of `data`. Same data = same fingerprint."""
    blob = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("ascii")).hexdigest()[:4]


def write_results(step, args, data, claims, run=None):
    """Write results/<step>.json ({lab, results_version, step, args, data, claims, fingerprint, run}).
    `data` must hold deterministic numbers only (timings belong in `run`)."""
    info = {"python": platform.python_version(), "platform": platform.system(),
            "elapsed_s": float("%.1f" % (time.time() - _T0)), "server_mode": RUN_INFO.get("server_mode", "none")}
    if run:
        info.update(run)
    doc = {"lab": LAB, "results_version": RESULTS_VERSION, "step": step, "args": args, "data": data,
           "claims": claims, "fingerprint": fingerprint(data), "run": info}
    path = os.path.join(results_dir(), step + ".json")
    tmp = path + ".tmp%d" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
            f.write("\n")
        try:
            os.replace(tmp, path)
        except OSError:                       # Windows: the old file is open in an editor or being scanned
            with open(path, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=1)
                f.write("\n")
            try:
                os.remove(tmp)
            except OSError:
                pass
    except OSError:
        say("could not save results/%s.json (is it open in another program? close it and run again)" % step)
    return path


def self_check(claims):
    """Print SELF-CHECK: OK, or FAILED (<claim id>); returns True when every claim holds."""
    bad = [c["id"] for c in claims if not c.get("holds")]
    if bad:
        say("SELF-CHECK: FAILED (%s) -> raise your hand" % ", ".join(bad))
        return False
    say("SELF-CHECK: OK")
    return True


def finish_step(step, args, data, claims, run=None, tuned=False):
    """The standard last 3 lines of every step: self-check, fingerprint, saved file. Returns exit code.
    tuned=True: you changed a flag, so the fingerprint cannot match the slide (and says so).
    A step run against a live or room server saves results/<step>-live.json, so the slide data is never overwritten."""
    ok = self_check(claims)
    fp = fingerprint(data)
    if tuned:
        say("fingerprint: %s  (tuned run: it will not match the slide)" % fp)
        run = dict(run or {}, tuned=True)
    else:
        say("fingerprint: %s  (same as the slide? you match the speaker exactly)" % fp)
    name = step
    if RUN_INFO.get("server_mode") in ("local", "room") and not step.startswith("gw-") and step != "matrix":
        name = step + "-live"
        run = dict(run or {}, live=True)
    path = write_results(name, args, data, claims, run=run)
    say("saved %s" % os.path.join("results", os.path.basename(path)))
    return 0 if ok else 1


def add_common_args(parser):
    """The flags every step accepts: --seed --server --no-server --fancy."""
    parser.add_argument("--seed", type=int, default=1, help="thief seed (default 1)")
    parser.add_argument("--server", default=None, metavar="URL",
                        help="use this ChaiBot server, e.g. http://192.168.1.20:8606 (default: solo)")
    parser.add_argument("--no-server", action="store_true", dest="no_server",
                        help="skip HTTP, call the same server code directly (if a firewall blocks sockets)")
    parser.add_argument("--fancy", action="store_true", help="Unicode blocks instead of ASCII (if your console can)")
    parser.add_argument("--name", default=None, metavar="NICK",
                        help="with --server: your own key room-<NICK> (a-z 0-9 -, up to 16 characters); "
                             "default a random one")
    parser.add_argument("--yes", action="store_true", help="do not pause at the GUESS FIRST question")
