"""hands.py: steal ChaiBot v1 by hand.

    python3 lab.py ask                 ask about the plain recipe (tea 1 g, boil 1 min, nothing else)
    python3 lab.py ask tea=2           same recipe, but 2 g of tea
    python3 lab.py unlock start=0.75 tea=0.62 milk=... sugar=... ginger=... cardamom=... boil=...

`ask` sends ONE recipe to ChaiBot v1 and prints the score. You do the maths.
`unlock` tests your 7 numbers against ChaiBot on 1,000 new recipes.
`python3 lab.py solve` does all of it for you: it is the answer key.
"""
import json
import os
import random

from . import core
from .client import Api

ING = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
UNIT = ["g", "ml", "tsp", "g", "pods", "min"]
PLAIN = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]           # the lowest recipe the API allows


def _count_file():
    return os.path.join(core.results_dir(), "ask_count.json")


def _read_count():
    try:
        with open(_count_file()) as f:
            return int(json.load(f).get("asked", 0))
    except Exception:
        return 0


def _write_count(n):
    try:
        with open(_count_file(), "w") as f:
            json.dump({"asked": n}, f)
    except OSError:
        pass


def _num(text):
    return float(text.replace("−", "-"))


def _pairs(items, allowed, what):
    """['tea=2', 'boil=3'] -> {'tea': 2.0, 'boil': 3.0}. Raises LabError with a plain message."""
    out = {}
    for it in items:
        if "=" not in it:
            raise core.LabError("write it like  tea=2  (got: %s)" % it)
        k, v = it.split("=", 1)
        k = k.strip().lower()
        if k not in allowed:
            raise core.LabError("unknown %s '%s'. Use: %s" % (what, k, ", ".join(allowed)))
        try:
            out[k] = _num(v.strip())
        except ValueError:
            raise core.LabError("'%s' is not a number" % v)
    return out


def _show(recipe):
    return " | ".join("%s %s %s" % (ING[i], ("%g" % recipe[i]), UNIT[i]) for i in range(6))


# ---------------------------------------------------------------------------------------------- ask
def add_args_ask(p):
    p.add_argument("changes", nargs="*", help="what to change from the plain recipe, e.g. tea=2")
    p.add_argument("--reset", action="store_true", help="start counting questions from 0 again")
    p.add_argument("--no-server", action="store_true", dest="no_server",
                   help="call ChaiBot's code directly instead of over HTTP")


def cmd_ask(args):
    if args.reset:
        _write_count(0)
        core.say("question count reset to 0")
        return 0
    asked = _read_count()
    change = _pairs(args.changes, ING, "ingredient")
    recipe = list(PLAIN)
    for k, v in change.items():
        i = ING.index(k)
        if not (core.LOW[i] <= v <= core.HIGH[i]):
            raise core.LabError("%s must be between %g and %g" % (k, core.LOW[i], core.HIGH[i]))
        recipe[i] = v
    api = Api(no_server=args.no_server, key="solo-hands", verbose=False)
    try:
        score = api.taste("v1", [recipe])["scores"][0]
    finally:
        api.close()
    asked += 1
    _write_count(asked)
    core.say("score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?")
    core.say("recipe:    %s" % _show(recipe))
    core.say("score:     %.2f" % score)
    core.say("questions: %d" % asked)
    return 0


# ------------------------------------------------------------------------------------------- unlock
def add_args_unlock(p):
    p.add_argument("numbers", nargs="*", help="your 7 numbers, e.g. start=0.75 tea=0.62 ...")
    p.add_argument("--no-server", action="store_true", dest="no_server",
                   help="call ChaiBot's code directly instead of over HTTP")


def cmd_unlock(args):
    names = ["start"] + ING
    got = _pairs(args.numbers, names, "number")
    missing = [n for n in names if n not in got]
    if missing:
        raise core.LabError("give all 7. Missing: %s" % ", ".join(missing))
    start = got["start"]
    w = [got[n] for n in ING]
    rng = random.Random(1206)
    fresh = [core.random_recipe(rng) for _ in range(1000)]
    api = Api(no_server=args.no_server, key="solo-hands", verbose=False)
    try:
        theirs = api.taste_many("v1", fresh)["scores"]
    finally:
        api.close()
    same = 0
    for r, t in zip(fresh, theirs):
        mine = start + sum(w[i] * r[i] for i in range(6))
        if abs(mine - t) < 0.005:
            same += 1
    core.say("your copy:  score = %.2f + %s" % (start, " + ".join("%s x %.2f" % (ING[i], w[i]) for i in range(6))))
    core.say("same score as ChaiBot on %s of 1,000 new recipes" % core.fmt(same))
    core.say("UNLOCKED" if same == 1000 else "not yet: one or more numbers are off")
    return 0
