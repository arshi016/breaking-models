"""hands.py: steal ChaiBot v1 by hand, in one session.

    python3 lab.py v1

You ask ChaiBot about recipes, do the maths yourself, and type the numbers you find.
The question counter lives only in this session: it starts at 0 every time.
`python3 lab.py solve` is the answer key.
"""
import random

try:
    import readline              # up arrow brings back your last command (macOS / Linux)
except ImportError:              # plain Windows Python has no readline
    readline = None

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
    head = "  VAULT  " + "  ".join(n.center(w[i] + 2) for i, n in enumerate(NAMES))
    locks = "         " + "  ".join(("[%s]" % (("%.2f" % found[n]) if n in found else "LOCK")).center(w[i] + 2)
                                    for i, n in enumerate(NAMES))
    lines = [head, locks]
    if asked is not None:
        lines.append("  opened %d of 7   |   questions asked %d" % (len(found), asked))
    return lines


def _ask_line():
    line = input("> ")
    if readline is not None and line.strip():
        try:                      # some macOS builds do not record history on their own
            n = readline.get_current_history_length()
            if n == 0 or readline.get_history_item(n) != line:
                readline.add_history(line)
        except Exception:
            pass
    return line


def add_args_v1(p):
    p.add_argument("--no-server", action="store_true", dest="no_server",
                   help="call ChaiBot's code directly instead of over HTTP")


def cmd_v1(args):
    secret = models._get("V1")                     # the referee only: it marks your answers right or wrong
    truth = dict(zip(NAMES, [secret["bias"]] + list(secret["w"])))
    api = Api(no_server=args.no_server, key="solo-v1", verbose=False)
    asked = 0
    found = {}
    plain_score = None
    core.say("ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?")
    core.say("")
    core.say("To ask ChaiBot, type one number:")
    core.say("   0 = plain recipe (tea 1, boil 1, everything else 0)")
    core.say("   1 = plain + 1 tea      2 = plain + 1 milk        3 = plain + 1 sugar")
    core.say("   4 = plain + 1 ginger   5 = plain + 1 cardamom    6 = plain + 1 boil")
    core.say("To answer, type a name and a number:   tea 0.62")
    core.say("")
    try:
        while len(found) < 7:
            for ln in _board(found, asked):
                core.say(ln)
            core.say("")
            try:
                line = _ask_line().strip().lower().replace("=", " ")
            except EOFError:
                break
            if not line:
                continue
            if line in ("quit", "exit", "q"):
                break
            if line in ("0", "1", "2", "3", "4", "5", "6"):
                n = int(line)
                recipe = list(PLAIN)
                if n:
                    recipe[n - 1] += 1
                score = api.taste("v1", [recipe])["scores"][0]
                asked += 1
                what = "plain" if n == 0 else "plain + 1 %s" % ING[n - 1]
                if n == 0:
                    plain_score = score
                tail = ("      (plain was %.2f)" % plain_score) if (n and plain_score is not None) else ""
                core.say("   %-22s ChaiBot says %.2f%s" % (what, score, tail))
                core.say("")
                continue
            parts = line.split()
            if len(parts) == 2 and parts[0] in NAMES:
                k = parts[0]
                try:
                    x = _num(parts[1])
                except ValueError:
                    core.say("'%s' is not a number" % parts[1])
                    core.say("")
                    continue
                if abs(x - truth[k]) < 0.005:
                    found[k] = truth[k]
                    core.say("   %s %.2f  correct, lock opened" % (k, truth[k]))
                else:
                    core.say("   %s %s  not right yet" % (k, parts[1]))
                core.say("")
                continue
            core.say("type a number 0-6 to ask, or a name and a number like  tea 0.62")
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
            core.say("VAULT OPEN in %d questions. You stole ChaiBot v1." % asked)
            core.say("Your copy gives ChaiBot's score on %s of 1,000 new recipes." % core.fmt(same))
    finally:
        api.close()
    return 0
