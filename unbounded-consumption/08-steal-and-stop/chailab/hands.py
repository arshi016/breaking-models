"""hands.py: steal ChaiBot v1 by hand, in one session.

    python3 lab.py v1

You ask ChaiBot about recipes, do the maths yourself, and type the numbers you find.
The question counter lives only in this session: it starts at 0 every time.
`python3 lab.py solve` is the answer key.
"""
import random

try:
    import readline  # noqa: F401  (up arrow brings back your last command; not on plain Windows)
except ImportError:
    pass

from . import core, models
from .client import Api

ING = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
UNIT = ["g", "ml", "tsp", "g", "pods", "min"]
PLAIN = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]           # the lowest recipe the API allows
NAMES = ["start"] + ING


def _num(text):
    return float(text.strip().replace("−", "-"))


def _board(found, asked=None):
    w = [max(len(n), 6) for n in NAMES]
    head = "         " + "  ".join(n.rjust(w[i]) for i, n in enumerate(NAMES))
    vals = "  found: " + "  ".join((("%.2f" % found[n]) if n in found else "?").rjust(w[i]) for i, n in enumerate(NAMES))
    lines = [head, vals]
    if asked is not None:
        lines.append("  questions asked: %d" % asked)
    return lines


def add_args_v1(p):
    p.add_argument("--no-server", action="store_true", dest="no_server",
                   help="call ChaiBot's code directly instead of over HTTP")


def cmd_v1(args):
    secret = models._get("V1")                     # the referee only: it marks your answers right or wrong
    truth = dict(zip(NAMES, [secret["bias"]] + list(secret["w"])))
    api = Api(no_server=args.no_server, key="solo-v1", verbose=False)
    asked = 0
    found = {}
    core.say("ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?")
    core.say("plain recipe: tea 1, boil 1, everything else 0")
    core.say("")
    core.say("ask                 ask about the plain recipe")
    core.say("ask tea=2           ask with one change")
    core.say("tea=0.62            type a number you found")
    core.say("quit                stop")
    core.say("up arrow            repeat your last command, then edit it")
    core.say("")
    try:
        while len(found) < 7:
            for ln in _board(found, asked):
                core.say(ln)
            core.say("")
            try:
                line = input("> ").strip().lower()
            except EOFError:
                break
            if not line:
                continue
            if line in ("quit", "exit", "q"):
                break
            if line == "ask" or line.startswith("ask "):
                recipe = list(PLAIN)
                bad = None
                for part in line[3:].split():
                    if "=" not in part:
                        bad = "write it like  ask tea=2"
                        break
                    k, v = part.split("=", 1)
                    if k not in ING:
                        bad = "ingredients: %s" % ", ".join(ING)
                        break
                    try:
                        x = _num(v)
                    except ValueError:
                        bad = "'%s' is not a number" % v
                        break
                    i = ING.index(k)
                    if not (core.LOW[i] <= x <= core.HIGH[i]):
                        bad = "%s must be between %g and %g" % (k, core.LOW[i], core.HIGH[i])
                        break
                    recipe[i] = x
                if bad:
                    core.say(bad)
                    core.say("")
                    continue
                score = api.taste("v1", [recipe])["scores"][0]
                asked += 1
                core.say("   recipe: " + ", ".join("%s %g" % (ING[i], recipe[i]) for i in range(6)))
                core.say("   ChaiBot says %.2f" % score)
                core.say("")
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                if k not in NAMES:
                    core.say("numbers: %s" % ", ".join(NAMES))
                    core.say("")
                    continue
                try:
                    x = _num(v)
                except ValueError:
                    core.say("'%s' is not a number" % v)
                    core.say("")
                    continue
                if abs(x - truth[k]) < 0.005:
                    found[k] = truth[k]
                    core.say("   %s = %.2f  correct" % (k, truth[k]))
                else:
                    core.say("   %s = %s  not right yet" % (k, v.strip()))
                core.say("")
                continue
            core.say("type  ask,  ask tea=2,  tea=0.62  or  quit")
            core.say("")
        if len(found) == 7:
            rng = random.Random(1206)
            fresh = [core.random_recipe(rng) for _ in range(1000)]
            theirs = api.taste_many("v1", fresh)["scores"]
            same = sum(1 for r, t in zip(fresh, theirs)
                       if abs(found["start"] + sum(found[ING[i]] * r[i] for i in range(6)) - t) < 0.005)
            core.say("")
            for ln in _board(found):
                core.say(ln)
            core.say("")
            core.say("UNLOCKED in %d questions." % asked)
            core.say("Your copy gives ChaiBot's score on %s of 1,000 new recipes." % core.fmt(same))
    finally:
        api.close()
    return 0
