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

import os
import sys

from . import core, models

_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if _COLOR and os.name == "nt":
    os.system("")                # switches on colour codes in the Windows console


def _c(code, text):
    return "\033[%sm%s\033[0m" % (code, text) if _COLOR else text


GREY, GREEN, TEAL = "90", "1;32", "1;36"
from .client import Api

ING = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
UNIT = ["g", "ml", "tsp", "g", "pods", "min"]
PLAIN = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]           # the lowest recipe the API allows
NAMES = ["start"] + ING
LETTER = {"t": "tea", "m": "milk", "s": "sugar", "g": "ginger", "c": "cardamom", "b": "boil"}


def _num(text):
    return float(text.strip().replace("−", "-"))


def _board(found, asked=None):
    w = [max(len(n), 6) for n in NAMES]
    head = "  VAULT  " + "  ".join(n.center(w[i] + 2) for i, n in enumerate(NAMES))
    cells = []
    for i, n in enumerate(NAMES):
        txt = ("[%s]" % ("%.2f" % found[n])) if n in found else "[LOCK]"
        cells.append(_c(GREEN if n in found else GREY, txt.center(w[i] + 2)))
    locks = "         " + "  ".join(cells)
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
    core.say("ASK:    type a recipe with letters. What you leave out stays plain (tea 1, boil 1, rest 0).")
    core.say("        t = tea   m = milk   s = sugar   g = ginger   c = cardamom   b = boil")
    core.say("        p          the plain recipe")
    core.say("        t=2        tea 2, everything else plain")
    core.say("ANSWER: a letter, a space, the number you found:   t 0.62      start 0.75")
    core.say("")
    try:
        while len(found) < 7:
            for ln in _board(found, asked):
                core.say(ln)
            core.say("")
            try:
                line = _ask_line().strip().lower()
            except EOFError:
                break
            if not line:
                continue
            if line in ("quit", "exit", "q"):
                break
            if line == "p" or "=" in line:
                recipe = list(PLAIN)
                bad = None
                if line != "p":
                    for part in line.replace(",", " ").split():
                        if "=" not in part:
                            bad = "write it like  t=2"
                            break
                        k, v = part.split("=", 1)
                        k = LETTER.get(k.strip(), k.strip())
                        if k not in ING:
                            bad = "letters: t m s g c b"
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
                if recipe == PLAIN:
                    plain_score = score
                shown = ", ".join("%s %g" % (ING[i], recipe[i]) for i in range(6))
                tail = ("      (plain was %.2f)" % plain_score) if (recipe != PLAIN and plain_score is not None) else ""
                core.say("   %s   ->   ChaiBot says %s%s" % (shown, _c(TEAL, "%.2f" % score), tail))
                core.say("")
                continue
            parts = line.split()
            if len(parts) == 2:
                k = LETTER.get(parts[0], parts[0])
                if k in NAMES:
                    try:
                        x = _num(parts[1])
                    except ValueError:
                        core.say("'%s' is not a number" % parts[1])
                        core.say("")
                        continue
                    if abs(x - truth[k]) < 0.005:
                        found[k] = truth[k]
                        core.say("   %s %.2f  %s" % (k, truth[k], _c(GREEN, "correct, lock opened")))
                    else:
                        core.say("   %s %s  not right yet" % (k, parts[1]))
                    core.say("")
                    continue
            core.say("ask like  t=2   or answer like  t 0.62")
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
            core.say(_c(GREEN, "VAULT OPEN in %d questions. You stole ChaiBot v1." % asked))
            core.say("Your copy gives ChaiBot's score on %s of 1,000 new recipes." % core.fmt(same))
    finally:
        api.close()
    return 0
