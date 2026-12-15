"""chai.py: things every lab uses. Recipes, the tiny neural net, the exam, printing.

Same numbers on every laptop: random numbers only from random.Random(seed),
maths only with + - * / (no exp, no log, no built-in sum on floats).
"""
import hashlib
import json
import os
import random
import sys
import textwrap

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = "py" if os.name == "nt" else "python3"

# ---------------------------------------------------------------- a recipe = 6 numbers
D = 6
NAMES = ["tea_g", "milk_ml", "sugar_tsp", "ginger_g", "cardamom_pods", "boil_min"]
LOW = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
HIGH = [6.0, 200.0, 4.0, 10.0, 4.0, 10.0]
GREAT_AT = 7.0                       # a score of 7 or more is "Great"
ZONES = [[2.4, 150.0, 2.0, 4.0, 2.0, 5.0],     # masala
         [5.0, 55.0, 2.0, 4.0, 2.0, 5.0]]      # kadak

# ---------------------------------------------------------------- money (an illustration, not a real price)
TOKENS_PER_RECIPE = 200
PRICE_PER_MTOK = 3.00                # dollars per million tokens
MAX_BATCH = 100                      # recipes per API call

# ---------------------------------------------------------------- the thief's copy
COPY_HIDDEN = 16
COPY_UPDATES = 150000
COPY_ROWS = (100, 400, 1600, 6400)
COPY_DRAWS = 5                       # a gateway copy is trained 5 times; we show the median
EXAM_SEED = 77
EXAM_EACH = 500


# ---------------------------------------------------------------- printing
def say(line=""):
    print(line, flush=True)


def fmt(n):
    return "{:,}".format(n)          # 1234567 -> 1,234,567


def money(x):
    return "{:,.2f}".format(x)


def guess(text, args=None):
    """Print the GUESS FIRST question, then wait for Enter (--yes skips the wait)."""
    for i, line in enumerate(textwrap.wrap(text, 62)):
        say(("GUESS FIRST: " if i == 0 else "             ") + line)
    if getattr(args, "yes", False) or not sys.stdin.isatty():
        say("")
        return
    try:
        input("(think, tell your neighbour, then press Enter) ")
    except EOFError:
        pass
    say("")


def wrapped(text, width=78, indent="", sub=None):
    """Print a long sentence over several lines."""
    for line in textwrap.wrap(text, width, initial_indent=indent, subsequent_indent=indent if sub is None else sub,
                              break_long_words=False):
        say(line)


def hides(text):
    """The 'what this toy hides' note at the end of a steal step."""
    say("")
    wrapped("what this toy hides: " + text, 76, sub="    ")
    say("")


def bar(value, maximum, width):
    n = int(value * width / maximum + 0.5) if maximum > 0 else 0
    n = max(0, min(width, n))
    return "#" * n + " " * (width - n)


def finish(claims, data, quick=False):
    """The last two lines of every step: SELF-CHECK and fingerprint. Returns the exit code."""
    bad = [c[0] for c in claims if not c[1]]
    if bad:
        say("SELF-CHECK: FAILED (%s) -> raise your hand" % ", ".join(bad))
    else:
        say("SELF-CHECK: OK")
    note = "quick run: it will not match the slide" if quick else "same as the slide? you match the speaker exactly"
    say("fingerprint: %s  (%s)" % (fingerprint(data), note))
    return 1 if bad else 0


def fingerprint(data):
    """4 characters of sha256 of the step's numbers. Same numbers = same fingerprint."""
    blob = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("ascii")).hexdigest()[:4]


# ---------------------------------------------------------------- the interactive labs (v1, thief)
GREY, GREEN, TEAL, GOLD = "90", "1;32", "1;36", "1;33"
COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if COLOR and os.name == "nt":
    os.system("")                        # turns on colours in the Windows console
try:
    import readline  # noqa: F401        the up arrow brings back your last line (macOS / Linux)
except ImportError:                      # plain Windows Python has no readline
    pass


def color(code, text):
    return "\033[%sm%s\033[0m" % (code, text) if COLOR else text


def ask():
    """Read one line the user types after '> '."""
    return input("> ").strip().lower()


def number(text):
    return float(text.strip().replace("\u2212", "-"))      # also accept the unicode minus sign


# ---------------------------------------------------------------- recipes
def unit(r):
    """Recipe -> 6 numbers between -1 and +1 (what the network reads)."""
    return [2.0 * (r[i] - LOW[i]) / (HIGH[i] - LOW[i]) - 1.0 for i in range(D)]


def random_recipe(rng):
    return [LOW[i] + rng.random() * (HIGH[i] - LOW[i]) for i in range(D)]


def clamp_recipe(r):
    return [min(HIGH[i], max(LOW[i], float(r[i]))) for i in range(D)]


def honest_recipe(rng):
    """What an honest cafe asks: a recipe near one of the two good zones."""
    centre = ZONES[int(rng.random() * 2)]
    out = []
    for i in range(D):
        b = rng.random() + rng.random() + rng.random() - 1.5          # a bell shape around 0
        out.append(min(HIGH[i], max(LOW[i], centre[i] + b * 0.12 * (HIGH[i] - LOW[i]))))
    return out


def question_stream(seed, n, blend=0.0):
    """n random recipes from Random(seed). blend = share replaced by honest-looking padding."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        if blend > 0.0 and rng.random() < blend:
            out.append(honest_recipe(rng))
        else:
            out.append(random_recipe(rng))
    return out


# ---------------------------------------------------------------- the tiny neural net
class Net:
    """6 inputs -> `hidden` ReLU units -> 1 output. Trained with plain SGD."""

    def __init__(self, hidden, seed):
        rng = random.Random(seed)
        self.h = hidden
        self.w = [[(rng.random() * 2 - 1) * 0.7 for _ in range(D)] + [(rng.random() * 2 - 1) * 0.3]
                  for _ in range(hidden)]
        self.v = [(rng.random() * 2 - 1) * 0.5 for _ in range(hidden)]
        self.c = 0.0

    @classmethod
    def from_json(cls, d):
        n = cls.__new__(cls)
        n.h, n.w, n.v, n.c = d["hidden"], d["w"], d["v"], d["c"]
        return n

    def out(self, x):
        y = self.c
        for j, w in enumerate(self.w):
            z = w[6] + w[0] * x[0] + w[1] * x[1] + w[2] * x[2] + w[3] * x[3] + w[4] * x[4] + w[5] * x[5]
            if z > 0.0:                                 # ReLU: a unit speaks only when z > 0
                y += self.v[j] * z
        return y

    def train(self, xs, ts, updates, lr, lr_end, seed, clip=3.0, progress=None):
        """`updates` times: pick one example, nudge every number to shrink its error."""
        rng = random.Random(seed)
        W, v, c = self.w, self.v, self.c
        act = [0.0] * self.h
        dlr = (lr_end - lr) / updates
        chunk = max(1, updates // 10)
        for step in range(updates):
            i = int(rng.random() * len(xs))                         # 1. pick an example
            x0, x1, x2, x3, x4, x5 = xs[i]
            y = c
            for j in range(self.h):                                 # 2. forward pass
                w = W[j]
                z = w[6] + w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3 + w[4] * x4 + w[5] * x5
                if z > 0.0:
                    act[j] = z
                    y += v[j] * z
                else:
                    act[j] = 0.0
            err = max(-clip, min(clip, y - ts[i]))                  # 3. how wrong was it?
            g = (lr + dlr * step) * err
            c -= g                                                  # 4. nudge every number a little
            for j in range(self.h):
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
            if progress is not None and (step + 1) % chunk == 0:
                progress()
        self.c = c


class ConstantNet:
    """A 'copy' that always says the same thing (when every label the thief saw was equal)."""

    def __init__(self, great):
        self.great = great

    def out(self, x):
        return 1.0 if self.great else -1.0


def api_score(net, r):
    """What the API says for v2: a score 0..10 with 2 decimals."""
    return float("%.2f" % min(10.0, max(0.0, net.out(unit(r)) * 2.5 + 5.0)))


def train_copy(questions, answers, mode, seed=1, init_seed=None, updates=COPY_UPDATES, progress=None):
    """Train the thief's copy. mode 'scores' learns the score, 'labels' only Great(+1) / Meh(-1)."""
    xs = [unit(q) for q in questions]
    net = Net(COPY_HIDDEN, 50 + seed if init_seed is None else init_seed)
    if mode == "scores":
        net.train(xs, [(s - 5.0) / 2.5 for s in answers], updates, 0.05, 0.0005, seed, progress=progress)
        return net
    ts = [1.0 if s >= GREAT_AT else -1.0 for s in answers]
    if min(ts) == max(ts):                              # every answer the same: nothing to learn
        return ConstantNet(ts[0] > 0)
    net.train(xs, ts, updates, 0.03, 0.0005, seed, progress=progress)
    return net


def predict_great(net, mode, recipe):
    o = net.out(unit(recipe))
    return o * 2.5 + 5.0 >= GREAT_AT if mode == "scores" else o > 0.0


# ---------------------------------------------------------------- the exam: 500 Great + 500 Meh recipes
def build_exam(v2):
    rng = random.Random(EXAM_SEED)
    great, meh = [], []
    while len(great) < EXAM_EACH or len(meh) < EXAM_EACH:
        r = random_recipe(rng)
        if api_score(v2, r) >= GREAT_AT:
            if len(great) < EXAM_EACH:
                great.append(r)
        elif len(meh) < EXAM_EACH:
            meh.append(r)
    return great + meh, [1] * EXAM_EACH + [0] * EXAM_EACH


def grade(predictions, keys):
    """predictions: one 0/1 per exam recipe. Returns agreement %, the cells, and right counts."""
    cells = ["1" if p == k else "0" for p, k in zip(predictions, keys)]
    great_right = sum(1 for p, k in zip(predictions, keys) if p == k == 1)
    meh_right = sum(1 for p, k in zip(predictions, keys) if p == k == 0)
    return {"agreement": float("%.1f" % (100.0 * cells.count("1") / len(keys))), "cells": "".join(cells),
            "great_right": great_right, "meh_right": meh_right}


# ---------------------------------------------------------------- copy quality, for the gateway steps
_CACHE = []


def copy_quality(stream_seed, n, mode, init_seed, train_seed, blend=0.0):
    """Exam score of ONE copy trained on the first n questions of Random(stream_seed).
    The answers ship in guard/copy_cache.json; anything missing is trained here."""
    if not _CACHE:
        with open(os.path.join(ROOT, "guard", "copy_cache.json")) as f:
            _CACHE.append(json.load(f))
    key = "v1|%d|%d|%s" % (stream_seed, n, mode)
    if (init_seed, train_seed) != (51, 1):
        key += "|%d|%d|%d" % (init_seed, train_seed, COPY_UPDATES)
    if blend > 0.0:
        key += "|b%g" % blend
    if key not in _CACHE[0]:
        from shop import models
        qs = question_stream(stream_seed, n, blend)
        net = train_copy(qs, [models.taste_v2(q) for q in qs], mode, seed=train_seed, init_seed=init_seed)
        exam, keys = models.exam()
        _CACHE[0][key] = grade([1 if predict_great(net, mode, r) else 0 for r in exam], keys)["agreement"]
    return _CACHE[0][key]


def copy_range(stream_seed, n, mode, blend=0.0):
    """Train 5 copies (other questions, other starting points) and report the median, min and max."""
    vals = [copy_quality(stream_seed + 100 * k, n, mode, 51 + k, 1 + k, blend) for k in range(COPY_DRAWS)]
    s = sorted(vals)
    return {"median": s[len(s) // 2], "min": s[0], "max": s[-1], "all": vals}
