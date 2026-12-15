"""v1_by_hand.py: `python3 lab.py v1`. Steal ChaiBot v1 by hand.

You ask about recipes, do the maths yourself, and type the 7 numbers you find.
Every right number opens one lock of the vault. `python3 lab.py solve` is the answer key.
"""
import random

import common
from shop import models
from thief.ask_api import Api

ING = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
LETTER = {"t": "tea", "m": "milk", "s": "sugar", "g": "ginger", "c": "cardamom", "b": "boil"}
NAMES = ["start"] + ING
PLAIN = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]           # the lowest recipe the API allows


def vault(found, asked=None):
    widths = [max(len(n), 6) + 2 for n in NAMES]
    head = "  VAULT  " + "  ".join(n.center(widths[i]) for i, n in enumerate(NAMES))
    cells = []
    for i, n in enumerate(NAMES):
        text = "[%.2f]" % found[n] if n in found else "[LOCK]"
        cells.append(common.color(common.GREEN if n in found else common.GREY, text.center(widths[i])))
    lines = [head, "         " + "  ".join(cells)]
    if asked is not None:
        lines.append("  opened %d of 7   |   questions asked %d" % (len(found), asked))
    return lines


def parse_recipe(line):
    """'t=2 m=50' -> a recipe (everything else plain), or an error message."""
    recipe = list(PLAIN)
    if line == "p":
        return recipe
    for part in line.replace(",", " ").split():
        if "=" not in part:
            return "write it like  t=2"
        k, v = part.split("=", 1)
        k = LETTER.get(k.strip(), k.strip())
        if k not in ING:
            return "letters: t m s g c b"
        try:
            x = common.number(v)
        except ValueError:
            return "'%s' is not a number" % v
        i = ING.index(k)
        if not common.LOW[i] <= x <= common.HIGH[i]:
            return "%s must be between %g and %g" % (k, common.LOW[i], common.HIGH[i])
        recipe[i] = x
    return recipe


def run(args):
    truth = dict(zip(NAMES, [models.V1["bias"]] + models.V1["w"]))     # only to mark your answers right or wrong
    api = Api()
    asked = 0
    found = {}
    plain_score = None
    common.say("ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?")
    common.say("")
    common.say("ASK:    type a recipe with letters. What you leave out stays plain (tea 1, boil 1, rest 0).")
    common.say("        t = tea   m = milk   s = sugar   g = ginger   c = cardamom   b = boil")
    common.say("        p          the plain recipe")
    common.say("        t=2        tea 2, everything else plain")
    common.say("ANSWER: a letter, a space, the number you found:   t 0.62      start 0.75")
    common.say("")
    while len(found) < 7:
        for line in vault(found, asked):
            common.say(line)
        common.say("")
        try:
            line = common.ask()
        except EOFError:
            break
        if not line:
            continue
        if line in ("quit", "exit", "q"):
            break

        # ---- a question:  p   or   t=2
        if line == "p" or "=" in line:
            recipe = parse_recipe(line)
            if isinstance(recipe, str):
                common.say(recipe)
                common.say("")
                continue
            score = api.taste("v1", [recipe])["scores"][0]
            asked += 1
            if recipe == PLAIN:
                plain_score = score
            shown = ", ".join("%s %g" % (ING[i], recipe[i]) for i in range(6))
            tail = "      (plain was %.2f)" % plain_score if recipe != PLAIN and plain_score is not None else ""
            common.say("   %s   ->   ChaiBot says %s%s" % (shown, common.color(common.TEAL, "%.2f" % score), tail))
            common.say("")
            continue

        # ---- an answer:  t 0.62
        parts = line.split()
        if len(parts) == 2 and LETTER.get(parts[0], parts[0]) in NAMES:
            k = LETTER.get(parts[0], parts[0])
            try:
                x = common.number(parts[1])
            except ValueError:
                common.say("'%s' is not a number" % parts[1])
                common.say("")
                continue
            if abs(x - truth[k]) < 0.005:
                found[k] = truth[k]
                common.say("   %s %.2f  %s" % (k, truth[k], common.color(common.GREEN, "correct, lock opened")))
            else:
                common.say("   %s %s  not right yet" % (k, parts[1]))
            common.say("")
            continue
        common.say("ask like  t=2   or answer like  t 0.62")
        common.say("")

    if len(found) == 7:
        rng = random.Random(1206)
        fresh = [common.random_recipe(rng) for _ in range(1000)]
        theirs = api.taste_many("v1", fresh)["scores"]
        same = sum(1 for r, t in zip(fresh, theirs)
                   if abs(found["start"] + sum(found[ING[i]] * r[i] for i in range(6)) - t) < 0.005)
        common.say("")
        for line in vault(found):
            common.say(line)
        common.say("")
        common.say(common.color(common.GREEN, "VAULT OPEN in %d questions. You stole ChaiBot v1." % asked))
        common.say("Your copy gives ChaiBot's score on %s of 1,000 new recipes." % common.fmt(same))
    api.close()
    return 0
