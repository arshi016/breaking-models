"""v1_by_hand.py: `python3 lab.py v1`. Steal ChaiBot v1 by hand.

You ask ChaiBot about recipes, do the maths yourself, and type the 7 numbers you find.
Every right number opens one lock of the vault.

  you type   p          -> ask about the plain recipe (tea 1, boil 1, everything else 0)
  you type   t=2        -> ask about the plain recipe with tea 2
  you type   t 0.25     -> answer: "I think tea's number is 0.25"
  you type   hint       -> your next step (never the secret numbers)
"""
import random

import common
from shop import models
from thief.ask_api import Api

INGREDIENTS = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
LETTERS = {"t": "tea", "m": "milk", "s": "sugar", "g": "ginger", "c": "cardamom", "b": "boil"}
LOCKS = ["start"] + INGREDIENTS                      # the 7 secret numbers
PLAIN_RECIPE = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]        # the lowest recipe the API allows


def run(args):
    # The real secret numbers. Used ONLY to tell you if your answer is right.
    secret_numbers = {"start": models.V1["bias"]}
    for i, ingredient in enumerate(INGREDIENTS):
        secret_numbers[ingredient] = models.V1["w"][i]

    shop = Api()
    questions_asked = 0
    opened = {}                                      # lock name -> the number you found
    plain_score = None
    print_instructions()

    while len(opened) < 7:
        print_vault(opened, questions_asked)
        try:
            line = common.ask()
        except EOFError:
            break
        if line == "":
            continue
        if line in ("quit", "exit", "q"):
            break
        if line == "hint":
            print_hint(opened, plain_score)
            continue

        if line == "p" or "=" in line:
            # ---- a question, like  p  or  t=2
            recipe = read_recipe(line)
            if isinstance(recipe, str):              # a string means: the line had a mistake
                common.say(recipe)
                common.say("")
                continue
            score = shop.taste("v1", [recipe])["scores"][0]
            questions_asked += 1
            if recipe == PLAIN_RECIPE:
                plain_score = score
            print_answer(recipe, score, plain_score)
            continue

        words = line.split()
        if len(words) == 2 and LETTERS.get(words[0], words[0]) in LOCKS:
            # ---- an answer, like  t 0.25
            lock = LETTERS.get(words[0], words[0])
            try:
                guess = common.number(words[1])
            except ValueError:
                common.say("'%s' is not a number" % words[1])
                common.say("")
                continue
            if abs(guess - secret_numbers[lock]) < 0.005:
                opened[lock] = secret_numbers[lock]
                common.say("   %s %.2f  %s" % (lock, secret_numbers[lock], common.color(common.GREEN, "correct, lock opened")))
            else:
                common.say("   %s %s  not right yet" % (lock, words[1]))
                if lock == "start":
                    common.say("   remember: the plain cup = start + tea + boil, so  start = plain - tea - boil")
            common.say("")
            continue

        common.say("ask like  t=2   or answer like  t 0.25   (stuck? type  hint)")
        common.say("")

    if len(opened) == 7:
        print_victory(shop, opened, questions_asked)
    shop.close()
    return 0


def print_instructions():
    common.say("ChaiBot v1:  score = start + tea x ? + milk x ? + sugar x ? + ginger x ? + cardamom x ? + boil x ?")
    common.say("")
    common.say("ASK:    type a recipe with letters. What you leave out stays plain (tea 1, boil 1, rest 0).")
    common.say("        t = tea   m = milk   s = sugar   g = ginger   c = cardamom   b = boil")
    common.say("        p          the plain recipe")
    common.say("        t=2        tea 2, everything else plain")
    common.say("ANSWER: a letter, a space, the number you found:   t 0.25      start 1.5")
    common.say("STUCK?  type  hint")
    common.say("")


def print_hint(opened, plain_score):
    """Your next step: the first lock still shut. Never a secret number."""
    if plain_score is None:
        common.say("HINT: first ask  p , the plain cup (tea 1, boil 1, everything else 0). Its score is your base.")
    else:
        for i, ingredient in enumerate(INGREDIENTS):
            if ingredient not in opened:
                letter = ingredient[0]
                one_more = PLAIN_RECIPE[i] + 1
                common.say("HINT: next lock, %s. Ask  %s=%g  (one more than the plain cup)." % (ingredient, letter, one_more))
                common.say("      Its score minus the plain score %.2f is %s's number. Then type  %s <that number>." % (plain_score, ingredient, letter))
                break
        else:
            common.say("HINT: last lock, start. The plain cup = start + tea + boil,")
            common.say("      so  start = %.2f - tea - boil  (use the numbers you found). Then type  start <that number>." % plain_score)
    common.say("")


def read_recipe(line):
    """'p' -> the plain recipe.  't=2 m=50' -> the plain recipe with tea 2 and milk 50.
    Returns the recipe, or a message (a string) if the line has a mistake."""
    recipe = list(PLAIN_RECIPE)
    if line == "p":
        return recipe
    for part in line.replace(",", " ").split():
        if "=" not in part:
            return "write it like  t=2"
        letter, value = part.split("=", 1)
        ingredient = LETTERS.get(letter.strip(), letter.strip())
        if ingredient not in INGREDIENTS:
            return "letters: t m s g c b"
        try:
            amount = common.number(value)
        except ValueError:
            return "'%s' is not a number" % value
        i = INGREDIENTS.index(ingredient)
        if amount < common.LOW[i] or amount > common.HIGH[i]:
            return "%s must be between %g and %g" % (ingredient, common.LOW[i], common.HIGH[i])
        recipe[i] = amount
    return recipe


def print_answer(recipe, score, plain_score):
    recipe_text = ", ".join("%s %g" % (INGREDIENTS[i], recipe[i]) for i in range(6))
    reminder = ""
    if recipe != PLAIN_RECIPE and plain_score is not None:
        reminder = "      (plain was %.2f)" % plain_score
    common.say("   %s   ->   ChaiBot says %s%s" % (recipe_text, common.color(common.TEAL, "%.2f" % score), reminder))
    common.say("")


def print_vault(opened, questions_asked=None):
    for line in vault_lines(opened, questions_asked):
        common.say(line)
    common.say("")


def vault_lines(opened, questions_asked=None):
    """  VAULT   start     tea     milk  ...
                [LOCK]   [0.62]   [LOCK] ...      a lock shows its number once you open it"""
    widths = [max(len(name), 6) + 2 for name in LOCKS]
    header = "  VAULT  " + "  ".join(name.center(widths[i]) for i, name in enumerate(LOCKS))
    boxes = []
    for i, name in enumerate(LOCKS):
        if name in opened:
            boxes.append(common.color(common.GREEN, ("[%.2f]" % opened[name]).center(widths[i])))
        else:
            boxes.append(common.color(common.GREY, "[LOCK]".center(widths[i])))
    lines = [header, "         " + "  ".join(boxes)]
    if questions_asked is not None:
        lines.append("  opened %d of 7   |   questions asked %d" % (len(opened), questions_asked))
    return lines


def print_victory(shop, opened, questions_asked):
    """All 7 locks open. Test your stolen formula on 1,000 new recipes."""
    random_numbers = random.Random(1206)
    fresh_recipes = [common.random_recipe(random_numbers) for _ in range(1000)]
    chaibot_scores = shop.taste_many("v1", fresh_recipes)["scores"]
    how_many_same = 0
    for recipe, chaibot_score in zip(fresh_recipes, chaibot_scores):
        my_score = opened["start"] + sum(opened[INGREDIENTS[i]] * recipe[i] for i in range(6))
        if abs(my_score - chaibot_score) < 0.005:
            how_many_same += 1
    common.say("")
    for line in vault_lines(opened):
        common.say(line)
    common.say("")
    common.say(common.color(common.GREEN, "VAULT OPEN in %d questions. You stole ChaiBot v1." % questions_asked))
    common.say("Your copy gives ChaiBot's score on %s of 1,000 new recipes." % common.with_commas(how_many_same))
