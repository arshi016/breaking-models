"""solve.py: `python3 lab.py solve`. The answer key for `lab.py v1`: steal ChaiBot v1 with 7 questions.

ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?
Ask the plain recipe, then +1 of one ingredient at a time. Each difference is one secret number.
"""
import random

import chai
from shop import models
from thief.api import Api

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
    qs = [list(chai.LOW)]
    for i in range(6):
        r = list(chai.LOW)
        r[i] += 1.0
        qs.append(r)
    return qs


def recover(answers):
    """THE LESSON: weight = (answer with +1 unit) - (plain answer)."""
    w = [float("%.2f" % (answers[i + 1] - answers[0])) + 0.0 for i in range(6)]
    bias = float("%.2f" % (answers[0] - linear(0.0, w, chai.LOW))) + 0.0    # plain recipe is tea 1, boil 1
    return bias, w


def run(args):
    api = Api()
    chai.say("talking to a private ChaiBot API on this laptop (solo mode)")
    qs = seven_questions()
    changes = ["plain (lowest allowed)"] + ["+1 %s" % n for n in chai.NAMES]
    scores = api.taste("v1", qs)["scores"]
    bias, w = recover(scores)
    found = [bias] + w
    chai.say("")
    chai.say(" #  question                 ChaiBot says   what it tells us")
    chai.say(" -  -----------------------  ------------   ------------------------")
    for i in range(7):
        tell = "bias = %.2f" % bias if i == 0 else "%.4f - %.4f = %.2f" % (scores[i], scores[0], found[i])
        chai.say("%2d  %-23s  %12s   %s" % (i + 1, changes[i], "%.4f" % scores[i], tell))
    chai.say("")
    chai.say("(plain = the lowest recipe the API allows, NOT zero: tea 1 g and boil 1 min.")
    chai.say(" so bias = %.4f - 1 x %.2f - 1 x %.2f = %.2f)" % (scores[0], w[0], w[5], bias))
    chai.say("")
    chai.say("the 7 stolen numbers:")
    chai.say("  bias %.2f | tea %.2f | milk %.2f | sugar %.2f" % (bias, w[0], w[1], w[2]))
    chai.say("  ginger %.2f | cardamom %.2f | boil %.2f" % (w[3], w[4], w[5]))
    chai.say("")

    chai.say("test: 1,000 fresh recipes, ChaiBot vs my copy of the formula")
    rng = random.Random(1206)
    fresh = [chai.random_recipe(rng) for _ in range(1000)]
    theirs = api.taste_many("v1", fresh)["scores"]
    api.close()
    same = sum(1 for r, t in zip(fresh, theirs) if float("%.4f" % linear(bias, w, r)) == t)
    chai.say("copy vs ChaiBot v1 on 1,000 fresh recipes: %s/1,000 identical (%d%%)" % (chai.fmt(same), same // 10))
    chai.say("questions used: 7 to steal it + 1,000 to test it")

    # Only now, after the attack, peek at the secret file to show we got it right.
    ok = abs(bias - models.V1["bias"]) < 1e-9 and all(abs(w[i] - models.V1["w"][i]) < 1e-9 for i in range(6))
    chai.say("the secret file says: bias %.2f and the same 6 numbers: %s" % (models.V1["bias"], "match" if ok else "NO MATCH"))
    chai.hides(HIDES)
    data = {"questions": [{"change": "plain" if i == 0 else changes[i], "recipe": qs[i], "score": scores[i]}
                          for i in range(7)],
            "recovered": {"bias": bias, "weights": w}, "identical": same, "of": 1000}
    return chai.finish([("identical-1000", same == 1000), ("matches-secret", ok)], data)
