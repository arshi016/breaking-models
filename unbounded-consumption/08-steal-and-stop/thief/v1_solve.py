"""v1_solve.py: `python3 lab.py solve`. The answer key for `lab.py v1`.

ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?
7 secret numbers, so 7 questions:
  1. ask the plain recipe
  2. then add 1 unit of ONE ingredient at a time
The score goes up by exactly that ingredient's secret number.
"""
import random

import common
from shop import models
from thief.ask_api import Api

WHAT_THE_TOY_HIDES = ("real models are not linear and real APIs round or hide scores; "
                      "the attack idea (ask on purpose, read the difference) is the same.")
INGREDIENTS = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]


def score_with_formula(start, weights, recipe):
    """start + tea x weight + milk x weight + ...  (added in the same order as ChaiBot, so every decimal matches)"""
    score = start
    for i in range(6):
        score += weights[i] * recipe[i]
    return score


def seven_questions():
    """The plain recipe, then the plain recipe with +1 of one ingredient (6 more)."""
    plain = list(common.LOW)                         # tea 1 g, boil 1 min, everything else 0
    questions = [plain]
    for i in range(6):
        recipe = list(plain)
        recipe[i] += 1.0
        questions.append(recipe)
    return questions


def find_secret_numbers(answers):
    """THE LESSON. Each ingredient's number = (score with +1 of it) - (plain score).
    The start number = plain score - what the plain recipe's tea and boil already added."""
    plain_score = answers[0]
    weights = []
    for i in range(6):
        weight = answers[i + 1] - plain_score
        weights.append(round_2(weight))
    start = round_2(plain_score - score_with_formula(0.0, weights, common.LOW))
    return start, weights


def round_2(x):
    return float("%.2f" % x) + 0.0                   # + 0.0 turns -0.00 into 0.00


def run(args):
    shop = Api()

    # ---- Steal: 7 questions
    questions = seven_questions()
    answers = shop.taste("v1", questions)["scores"]
    start, weights = find_secret_numbers(answers)

    common.say("")
    common.say(" #  question                 ChaiBot says   what it tells us")
    common.say(" -  -----------------------  ------------   ------------------------")
    common.say(" 1  %-23s  %12.4f   start = %.2f" % ("plain (lowest allowed)", answers[0], start))
    for i in range(6):
        question = "+1 " + common.NAMES[i]
        working = "%.4f - %.4f = %.2f" % (answers[i + 1], answers[0], weights[i])
        common.say("%2d  %-23s  %12.4f   %s" % (i + 2, question, answers[i + 1], working))
    common.say("")
    common.say("(plain = the lowest recipe the API allows, NOT zero: tea 1 g and boil 1 min.")
    common.say(" so start = %.4f - 1 x %.2f - 1 x %.2f = %.2f)" % (answers[0], weights[0], weights[5], start))
    common.say("")
    common.say("the 7 stolen numbers:")
    common.say("  start %.2f | tea %.2f | milk %.2f | sugar %.2f" % (start, weights[0], weights[1], weights[2]))
    common.say("  ginger %.2f | cardamom %.2f | boil %.2f" % (weights[3], weights[4], weights[5]))
    common.say("")

    # ---- Test: does our stolen formula give ChaiBot's score on 1,000 new recipes?
    common.say("test: 1,000 fresh recipes, ChaiBot vs my copy of the formula")
    random_numbers = random.Random(1206)
    fresh_recipes = [common.random_recipe(random_numbers) for _ in range(1000)]
    chaibot_scores = shop.taste_many("v1", fresh_recipes)["scores"]
    shop.close()
    how_many_same = 0
    for recipe, chaibot_score in zip(fresh_recipes, chaibot_scores):
        my_score = float("%.4f" % score_with_formula(start, weights, recipe))
        if my_score == chaibot_score:
            how_many_same += 1
    common.say("copy vs ChaiBot v1 on 1,000 fresh recipes: %s/1,000 identical (%d%%)"
               % (common.with_commas(how_many_same), how_many_same // 10))
    common.say("questions used: 7 to steal it + 1,000 to test it")

    # ---- Only now, after the attack, peek at the secret file to show we got it right
    secret = models.V1
    right = start == secret["bias"] and weights == secret["w"]
    common.say("the secret file says: start %.2f and the same 6 numbers: %s"
               % (secret["bias"], "match" if right else "NO MATCH"))
    common.hides(WHAT_THE_TOY_HIDES)
    return 0
