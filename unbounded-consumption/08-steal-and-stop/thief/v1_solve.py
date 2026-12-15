"""v1_solve.py: `python3 lab.py solve`. The answer key for `lab.py v1`: steal ChaiBot v1 with 7 questions.

ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?
Ask the plain recipe, then +1 of one ingredient at a time. Each difference is one secret number.
"""
import random

import common
from shop import models
from thief.ask_api import Api

HIDES = ("real models are not linear and real APIs round or hide scores; "
         "the attack idea (ask on purpose, read the difference) is the same.")


def linear(bias, w, r):
    """bias + w0*r0 + w1*r1 + ... in the same order as the shop, so even the 4th decimal matches."""
    t = bias
    for i in range(6):
        t += w[i] * r[i]
    return t


def seven_questions():
    """The plain recipe (lowest allowed), then +1 unit of one ingredient at a time."""
    qs = [list(common.LOW)]
    for i in range(6):
        r = list(common.LOW)
        r[i] += 1.0
        qs.append(r)
    return qs


def recover(answers):
    """THE LESSON: weight = (answer with +1 unit) - (plain answer)."""
    w = [float("%.2f" % (answers[i + 1] - answers[0])) + 0.0 for i in range(6)]
    bias = float("%.2f" % (answers[0] - linear(0.0, w, common.LOW))) + 0.0    # plain recipe is tea 1, boil 1
    return bias, w


def run(args):
    api = Api()
    qs = seven_questions()
    changes = ["plain (lowest allowed)"] + ["+1 %s" % n for n in common.NAMES]
    scores = api.taste("v1", qs)["scores"]
    bias, w = recover(scores)
    found = [bias] + w
    common.say("")
    common.say(" #  question                 ChaiBot says   what it tells us")
    common.say(" -  -----------------------  ------------   ------------------------")
    for i in range(7):
        tell = "bias = %.2f" % bias if i == 0 else "%.4f - %.4f = %.2f" % (scores[i], scores[0], found[i])
        common.say("%2d  %-23s  %12s   %s" % (i + 1, changes[i], "%.4f" % scores[i], tell))
    common.say("")
    common.say("(plain = the lowest recipe the API allows, NOT zero: tea 1 g and boil 1 min.")
    common.say(" so bias = %.4f - 1 x %.2f - 1 x %.2f = %.2f)" % (scores[0], w[0], w[5], bias))
    common.say("")
    common.say("the 7 stolen numbers:")
    common.say("  bias %.2f | tea %.2f | milk %.2f | sugar %.2f" % (bias, w[0], w[1], w[2]))
    common.say("  ginger %.2f | cardamom %.2f | boil %.2f" % (w[3], w[4], w[5]))
    common.say("")

    common.say("test: 1,000 fresh recipes, ChaiBot vs my copy of the formula")
    rng = random.Random(1206)
    fresh = [common.random_recipe(rng) for _ in range(1000)]
    theirs = api.taste_many("v1", fresh)["scores"]
    api.close()
    same = sum(1 for r, t in zip(fresh, theirs) if float("%.4f" % linear(bias, w, r)) == t)
    common.say("copy vs ChaiBot v1 on 1,000 fresh recipes: %s/1,000 identical (%d%%)" % (common.fmt(same), same // 10))
    common.say("questions used: 7 to steal it + 1,000 to test it")

    # Only now, after the attack, peek at the secret file to show we got it right.
    ok = abs(bias - models.V1["bias"]) < 1e-9 and all(abs(w[i] - models.V1["w"][i]) < 1e-9 for i in range(6))
    common.say("the secret file says: bias %.2f and the same 6 numbers: %s" % (models.V1["bias"], "match" if ok else "NO MATCH"))
    common.hides(HIDES)
    return 0
