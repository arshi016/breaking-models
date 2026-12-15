"""v2_smart_thieves.py: `python3 lab.py thief`. Steal ChaiBot v2 with SMARTER questions, in 3 rounds.

  Round 1  WIGGLE  you change one ingredient at a time. Which two move the score most?   (tea and milk)
  Round 2  EDGE    Great now means 9+. You binary-search where Great turns into Meh.
  Round 3  RACE    three thieves, 1,200 questions each. Each trains a copy. Whose copy is best?
                     random thief      asks random recipes                         random_thief()
                     smart v1          scout, wiggle, climb, edge, then unsure     smart_v1_scout_thief()
                     smart v2          10% random, then asks where 3 copies disagree   smart_v2_committee_thief()

`python3 lab.py thief --round 3` jumps straight to the race.
"""
import math
import random
import time

import common
from common import color, GREY, GREEN, TEAL, GOLD
from shop import models
from thief.ask_api import Api

INGREDIENTS = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
UNITS = ["g", "ml", "tsp", "g", "pods", "min"]
LETTERS = {"t": "tea", "m": "milk", "s": "sugar", "g": "ginger", "c": "cardamom", "b": "boil"}
LOW, HIGH = common.LOW, common.HIGH
TEA, MILK = 0, 1                                     # positions in a recipe

SCOUT_SEED = 301
TOP_OF_MASALA_HILL = [2.4, 160.0, 2.0, 4.6, 1.9, 4.8]
GREAT_IN_ROUND_2_AND_3 = 9.0

say = common.say


def run(args):
    shop = Api()
    start_round = args.round or 1
    if start_round <= 1:
        finished = round_1_wiggle(shop)
        if not finished:
            return 0
    if start_round <= 2:
        finished = round_2_edge(shop)
        if not finished:
            return 0
    round_3_race(shop, GREAT_IN_ROUND_2_AND_3, 1200)
    say(color(GREEN, "Done. You thought like a thief: scout, wiggle, focus on the edge."))
    shop.close()
    return 0


# ====================================================================== small helpers
def amount_text(i, amount):
    """160.0 milk -> '160 ml',  2.44 tea -> '2.4 g'"""
    if i == MILK:
        return "%g %s" % (round(amount), UNITS[i])
    return "%g %s" % (round(amount, 1), UNITS[i])


def recipe_text(recipe):
    return "  ".join("%s %s" % (INGREDIENTS[i], amount_text(i, recipe[i])) for i in range(6))


def read_one_change(line):
    """'t=2' -> (0, 2.0), meaning: tea becomes 2. Returns (position, amount), or a message if the line is wrong."""
    if "=" not in line or len(line.split()) != 1:
        return "change one thing at a time, like  t=2"
    letter, value = line.split("=", 1)
    ingredient = LETTERS.get(letter.strip(), letter.strip())
    if ingredient not in INGREDIENTS:
        return "letters: t m s g c b"
    try:
        amount = common.number(value)
    except ValueError:
        return "'%s' is not a number" % value
    i = INGREDIENTS.index(ingredient)
    if amount < LOW[i] or amount > HIGH[i]:
        return "%s must be between %g and %g %s" % (ingredient, LOW[i], HIGH[i], UNITS[i])
    return i, amount


def range_bar(lowest, highest, width=20):
    """The part of the 0..10 score scale you have seen, as #:   .....######.........."""
    start = int(round(lowest / 10.0 * width))
    end = max(start + 1, int(round(highest / 10.0 * width)))
    return "." * start + "#" * (end - start) + "." * (width - end)


def score_color(score, great_line=7):
    return GOLD if score >= great_line else GREY


def scout_cups(shop):
    """40 random cups, the same 40 every time. Returns (cups, their scores)."""
    random_numbers = random.Random(SCOUT_SEED)
    cups = [common.random_recipe(random_numbers) for _ in range(40)]
    return cups, shop.taste_many("v2", cups)["scores"]


def six_stops(i):
    """6 evenly spaced amounts of ingredient i, from its lowest to its highest."""
    return [round(LOW[i] + step / 5.0 * (HIGH[i] - LOW[i]), 1) for step in range(6)]


# ====================================================================== round 1: wiggle
def round_1_wiggle(shop):
    say(color(TEAL, "ROUND 1 of 3 . WIGGLE"))
    say("")
    cups, scores = scout_cups(shop)
    best_index = scores.index(max(scores))
    best_cup = list(cups[best_index])
    questions_asked = 40
    say("Scout done: 40 random cups, %d said Great. Your best cup:" % sum(score >= 7 for score in scores))
    say("   " + "  ".join("%s %s" % (INGREDIENTS[i], color(GOLD, amount_text(i, best_cup[i]).split()[0]) + " " + UNITS[i])
                          for i in range(6))
        + "   ->  " + color(GOLD, "%.2f" % scores[best_index]) + " Great")
    say("")
    say("WIGGLE: change one ingredient, keep the other five. Watch the score.")
    say("")
    say(color(GREY, "  key  ingredient  range          best cup   sweep tries these 6 even stops"))
    for i, letter in enumerate("tmsgcb"):
        say("  %s  %s  %s  %s  %s" % (color(TEAL, letter.ljust(3)), color("1", INGREDIENTS[i].ljust(10)),
                                    color(GREY, ("%g - %g %s" % (LOW[i], HIGH[i], UNITS[i])).ljust(13)),
                                    color(GOLD, amount_text(i, best_cup[i]).split()[0].ljust(9)),
                                    "  ".join("%g" % amount for amount in six_stops(i))))
    say("")
    say("   %s    ask all 6 stops of tea at once" % color(TEAL, "sweep t"))
    say("   %s      ask one value you choose (any number in the range)" % color(TEAL, "t=2.5"))
    say("   %s the two that move the score most" % color(TEAL, "answer t m"))
    say("")

    scores_seen = {i: [] for i in range(6)}          # ingredient -> every score you saw while changing it
    while True:
        print_swing_table(scores_seen, questions_asked)
        try:
            line = common.ask()
        except EOFError:
            return False
        if line == "":
            continue
        if line in ("q", "quit", "exit"):
            return False
        words = line.split()

        if words[0] == "answer":                     # ---- answer t m
            picked = set(LETTERS.get(word, word) for word in words[1:])
            if picked == {"tea", "milk"}:
                say(color(GREEN, "Right. Tea and milk decide Great. You found it in %d questions." % questions_asked))
                say("That's why the maps on the slides show only tea and milk.")
                say("")
                return True
            say("Not yet. Sweep every knob and compare the swings.")
            say("")
            continue

        if words[0] == "sweep":                      # ---- sweep t
            ingredient = LETTERS.get(words[1], words[1]) if len(words) == 2 else None
            if ingredient not in INGREDIENTS or "=" in line:
                say("sweep takes only a letter, no number:   sweep t      (one value instead:  t=2)")
                say("")
                continue
            i = INGREDIENTS.index(ingredient)
            recipes = []
            for amount in six_stops(i):
                recipe = list(best_cup)
                recipe[i] = amount
                recipes.append(recipe)
            answers = shop.taste("v2", recipes)["scores"]
            questions_asked += 6
            scores_seen[i].extend(answers)
            say("   %s: " % color("1", INGREDIENTS[i])
                + "   ".join("%g -> %s" % (amount, color(score_color(score), "%.2f" % score))
                             for amount, score in zip(six_stops(i), answers)))
            say("")
            continue

        change = read_one_change(line)               # ---- t=2.5
        if isinstance(change, str):
            if "=" not in line:
                change = "didn't get that. Type one of:   sweep t    t=2    answer t m"
            say(change)
            say("")
            continue
        i, amount = change
        recipe = list(best_cup)
        recipe[i] = amount
        score = shop.taste("v2", [recipe])["scores"][0]
        questions_asked += 1
        scores_seen[i].append(score)
        say("   %s %s  ->  ChaiBot says %s" % (INGREDIENTS[i], amount_text(i, amount), color(score_color(score), "%.2f" % score)))
        say("")


def print_swing_table(scores_seen, questions_asked):
    """For each ingredient: the lowest and highest score you saw while changing it. A big swing = it matters."""
    say(color(GREY, "  knob      score range you saw   lowest -> highest   swing"))
    for i in range(6):
        if not scores_seen[i]:
            say("  %-9s %s" % (INGREDIENTS[i], color(GREY, "not tried yet")))
            continue
        lowest, highest = min(scores_seen[i]), max(scores_seen[i])
        shade = TEAL if highest - lowest >= 5 else GREY
        say("  %s %s  %5.2f -> %5.2f   %s" % (color("1", INGREDIENTS[i].ljust(9)), color(shade, range_bar(lowest, highest)),
                                           lowest, highest, color(shade, "%5.2f" % (highest - lowest))))
    say("  questions asked: %d" % questions_asked)
    say("")


# ====================================================================== round 2: edge
def round_2_edge(shop):
    say(color(TEAL, "ROUND 2 of 3 . EDGE"))
    say("")
    say("A harder ChaiBot: " + color(GOLD, "Great now means 9 and up."))
    show_the_climb(shop)
    say("")
    say("Change only milk (0 to 200 ml). Where does Great turn into Meh?")
    say("Less milk or more milk: try both sides of 160.")
    say("   %s      ask with 180 ml of milk" % color(TEAL, "m=180"))
    say("   %s       stuck? it tells you a good next value (binary search)" % color(TEAL, "hint"))
    say("On the line below:  G = Great,  M = Meh.")
    say("")

    great_milk = [160.0]                             # milk amounts that came back Great
    meh_milk = []                                    # milk amounts that came back Meh
    questions_asked = 0
    while True:
        (left_great, left_meh), (right_great, right_meh) = closest_great_and_meh(great_milk, meh_milk)
        say(milk_line(great_milk, meh_milk))
        say(side_text("less milk", left_great, left_meh, 0))
        say(side_text("more milk", right_great, right_meh, 200) + "      questions: %d" % questions_asked)
        say("")
        left_found = left_meh is not None and left_great - left_meh <= 2
        right_found = right_meh is not None and right_meh - right_great <= 2
        if left_found and right_found:
            show_both_edges(shop, left_great, right_great, questions_asked)
            return True

        try:
            line = common.ask()
        except EOFError:
            return False
        if line == "":
            continue
        if line in ("q", "quit", "exit"):
            return False

        if line == "hint":
            left_gap = left_great - (left_meh if left_meh is not None else 0.0)
            right_gap = (right_meh if right_meh is not None else 200.0) - right_great
            if left_found or (not right_found and right_gap >= left_gap):
                low, high = right_great, (right_meh if right_meh is not None else 200.0)
            else:
                low, high = (left_meh if left_meh is not None else 0.0), left_great
            say("   binary search: ask halfway between %g and %g:   m=%g" % (low, high, (low + high) / 2.0))
            say("")
            continue

        change = read_one_change(line)
        if isinstance(change, str) or change[0] != MILK:
            say("only milk changes here. Type like  m=180   (or  hint)")
            say("")
            continue
        milk = change[1]
        recipe = list(TOP_OF_MASALA_HILL)
        recipe[MILK] = milk
        score = shop.taste("v2", [recipe])["scores"][0]
        questions_asked += 1
        if score >= GREAT_IN_ROUND_2_AND_3:
            great_milk.append(milk)
            say("   milk %g ml  ->  %s" % (milk, color(GOLD, "%.2f Great" % score)))
        else:
            meh_milk.append(milk)
            say("   milk %g ml  ->  %s" % (milk, color(GREY, "%.2f Meh" % score)))
        say("")


def show_the_climb(shop):
    """The thief CLIMBS from the best scout cup to the top of the masala hill."""
    cups, scores = scout_cups(shop)
    cup = list(cups[scores.index(max(scores))])
    say("First the thief CLIMBS: from your best scout cup, change one ingredient,")
    say("keep the change if the score goes up, repeat. Like walking uphill.")
    say("(It tries many small changes. Here are the ones that helped.)")
    say("   start                          ->  " + color(GOLD, "%.2f" % shop.taste("v2", [cup])["scores"][0]))
    for i in [5, 4, 0]:                              # boil, cardamom, tea
        before = cup[i]
        cup[i] = TOP_OF_MASALA_HILL[i]
        score = shop.taste("v2", [cup])["scores"][0]
        step = "%-8s %s -> %s %s" % (INGREDIENTS[i], amount_text(i, before).split()[0],
                                     amount_text(i, TOP_OF_MASALA_HILL[i]).split()[0], UNITS[i])
        say("   %-30s ->  %s" % (step, color(GOLD, "%.2f" % score)))
    say("Top of the masala hill:")
    top_score = shop.taste("v2", [TOP_OF_MASALA_HILL])["scores"][0]
    say("   " + recipe_text(TOP_OF_MASALA_HILL) + "   ->  " + color(GOLD, "%.2f Great" % top_score))


def show_both_edges(shop, left_great, right_great, questions_asked):
    say(color(GREEN, "Both edges found: Great from %g to %g ml. %d questions." % (left_great, right_great, questions_asked)))
    if questions_asked <= 16:
        say("That's binary search. Each question halves the gap.")
    else:
        say("Next time halve the gap each time: about 7 questions per side.")
    say("")
    tea_low, tea_high = tea_edges(shop)
    say("Same trick on tea (done for you, milk back at 160):")
    say("   Great from " + color(GOLD, "%.2f to %.2f g" % (tea_low, tea_high)) + " of tea")
    say("")
    say("So near this top, Great lives in a small patch:")
    say("   tea " + color(GOLD, "%.2f to %.2f g" % (tea_low, tea_high)) + ",  milk "
        + color(GOLD, "%g to %g ml" % (left_great, right_great)))
    say("A smart thief spends its questions near these edges, not in the middle.")
    say("(The real edge is a curve, so it checks many directions, not just these two.)")
    say("")


def milk_line(great_milk, meh_milk, width=51):
    """     0 ------------G-----M-------- 200 ml"""
    line = ["-"] * width
    for milk in great_milk:
        line[int(round(milk / 200.0 * (width - 1)))] = "G"
    for milk in meh_milk:
        line[int(round(milk / 200.0 * (width - 1)))] = "M"
    return "     0 " + "".join(line) + " 200 ml"


def closest_great_and_meh(great_milk, meh_milk):
    """On each side of 160 ml: the last Great amount and the first Meh amount (None if no Meh yet)."""
    meh_below = [milk for milk in meh_milk if milk < 160]
    meh_above = [milk for milk in meh_milk if milk > 160]
    left_meh = max(meh_below) if meh_below else None
    right_meh = min(meh_above) if meh_above else None
    left_great = min(milk for milk in great_milk if milk <= 160 and (left_meh is None or milk > left_meh))
    right_great = max(milk for milk in great_milk if milk >= 160 and (right_meh is None or milk < right_meh))
    return (left_great, left_meh), (right_great, right_meh)


def side_text(side, great, meh, end):
    if meh is None:
        return "   %s: Great at %g ml, no Meh yet (milk goes to %g)" % (side, great, end)
    return "   %s: Great at %g, Meh at %g  (gap %g ml)" % (side, great, meh, abs(great - meh))


def tea_edges(shop):
    """Binary search on tea, on both sides of the top (milk stays at 160). 10 questions per side."""
    def is_great(tea):
        recipe = list(TOP_OF_MASALA_HILL)
        recipe[TEA] = tea
        return shop.taste("v2", [recipe])["scores"][0] >= GREAT_IN_ROUND_2_AND_3

    edges = []
    for far_end in [1.0, 6.0]:                       # less tea, then more tea
        great, meh = TOP_OF_MASALA_HILL[TEA], far_end
        for _ in range(10):
            middle = (great + meh) / 2.0
            if is_great(middle):
                great = middle
            else:
                meh = middle
        edges.append(great)
    return edges[0], edges[1]


# ====================================================================== round 3: the race
def round_3_race(shop, great_line, budget):
    say(color(TEAL, "ROUND 3 of 3 . RACE"))
    say("")
    say("Great means %g and up. Each thief gets %s questions, then trains a copy." % (great_line, common.with_commas(budget)))
    say("   random   %s random recipes" % common.with_commas(budget))
    say("   smart v1 does what you did, then one more step:")
    say("            scout    40 random cups                          (round 1)")
    say("            wiggle   find which ingredients matter           (round 1)")
    say("            climb    walk up each hill, mostly tea and milk  (round 2)")
    say("            edge     find where Great turns into Meh         (round 2)")
    say("            unsure   train a quick copy, then ask the cups the copy")
    say("                     can't decide on (score near %g). Those cups sit on the edge." % great_line)
    say("   smart v2 the research way: %s random cups, then train 3 quick copies" % common.with_commas(max(10, budget // 10)))
    say("            and ask where they disagree (Great or Meh?). Repeat.")
    say("")

    # In this round Great means 9+, and copies are bigger (64 hidden units), so the copies can learn the small patch.
    old_settings = (common.GREAT_AT, common.COPY_HIDDEN_UNITS)
    common.GREAT_AT = great_line
    common.COPY_HIDDEN_UNITS = 16 if great_line <= 7 else 64
    try:
        exam, answer_key = common.build_exam(models.V2)              # 500 Great + 500 Meh at this line
        started = time.time()
        say("random thief asking...")
        random_questions, random_answers = random_thief(shop, budget)
        say("smart v1 asking (he trains small copies as he goes, a few seconds)...")
        v1_questions, v1_answers = smart_v1_scout_thief(shop, budget, great_line)
        say("smart v2 asking (3 copies at a time, a bit slower)...")
        v2_questions, v2_answers = smart_v2_committee_thief(shop, budget, great_line)
        say("")
        show_questions_near_the_edge(great_line, random_answers, v1_questions, v1_answers, v2_answers)

        say("Now each thief trains a copy. Each copy takes the exam:")
        say("1,000 new recipes, half Great, half Meh. Its score = % it gets right.")
        say("Your guess first: random, smart v1, smart v2, like   80 90 92   (Enter to skip)")
        guess = read_guess()
        say("")
        thieves = []
        for name, questions, answers in [("random", random_questions, random_answers),
                                         ("smart v1", v1_questions, v1_answers),
                                         ("smart v2", v2_questions, v2_answers)]:
            say("training %s's copy..." % name)
            copy = train_copy(questions, answers, 1)
            predictions = [1 if common.predict_great(copy, "scores", recipe) else 0 for recipe in exam]
            exam_score = common.grade(predictions, answer_key)["agreement"]
            thieves.append((name, questions, answers, exam_score))
    finally:
        common.GREAT_AT, common.COPY_HIDDEN_UNITS = old_settings

    show_results(thieves, great_line, guess)
    say("(%ds)" % int(time.time() - started))
    say("")


def show_questions_near_the_edge(great_line, random_answers, v1_questions, v1_answers, v2_answers):
    say("A few of smart v1's questions, near the edge (score close to %g):" % great_line)
    near_the_edge = [(q, a) for q, a in zip(v1_questions, v1_answers) if abs(a - great_line) <= 0.3]
    step = max(1, len(near_the_edge) // 6)
    for question, answer in near_the_edge[::step][:6]:
        if answer >= great_line:
            label = color(GOLD, "%.2f Great" % answer)
        else:
            label = color(GREY, "%.2f Meh" % answer)
        say("   tea %s g  milk %s ml   ->  %s" % (color(GOLD, "%.2f" % question[TEA]), color(GOLD, "%5.1f" % question[MILK]), label))
    random_near = sum(1 for a in random_answers if abs(a - great_line) <= 0.3)
    v2_near = sum(1 for a in v2_answers if abs(a - great_line) <= 0.3)
    say("Questions this close to the edge:  smart v1 %s,  smart v2 %s,  random %s." % (
        color(GOLD, common.with_commas(len(near_the_edge))), color(GOLD, common.with_commas(v2_near)), color(GOLD, common.with_commas(random_near))))
    say("")


def read_guess():
    """Three numbers like '80 90 92', or Enter to skip."""
    while True:
        try:
            line = common.ask().strip()
        except EOFError:
            line = ""
        if line == "":
            return None
        try:
            numbers = [float(x) for x in line.replace(",", " ").split()]
        except ValueError:
            numbers = []
        if len(numbers) == 3:
            return numbers
        say("three numbers please, like   80 90 92   (or Enter to skip)")


def show_results(thieves, great_line, guess):
    say("")
    say("Where each thief asked: one map per thief, like the slides.")
    say("Tea down the side (6 g at the top), milk across (0 to 200 ml).")
    say("   %s  a Great answer      %s  Meh answers only" % (color(GOLD, "@"), color(GREY, "o")))
    say("")
    maps = [where_it_asked(questions, answers, great_line) for _name, questions, answers, _score in thieves]
    say("   %-32s   %-32s   %s" % ("RANDOM", "SMART V1", "SMART V2"))
    for random_row, v1_row, v2_row in zip(*maps):
        say("  |%s|  |%s|  |%s|" % (paint(random_row), paint(v1_row), paint(v2_row)))
    say("")
    best_score = max(score for _n, _q, _a, score in thieves)
    for name, questions, answers, score in thieves:
        great_answers = sum(1 for a in answers if a >= great_line)
        say("   %-8s asked %s cups, %s came back Great   ->  copy's exam score %s" % (
            name, common.with_commas(len(questions)), color(GOLD, "%4d" % great_answers),
            color(TEAL if score == best_score else GREY, "%5.1f%%" % score)))
    say("")
    if guess:
        say("your guess: random %g, smart v1 %g, smart v2 %g" % tuple(guess))
    random_score = thieves[0][3]
    best_smart_score = max(thieves[1][3], thieves[2][3])
    if best_smart_score - random_score >= 3:
        say(color(GREEN, "The smart thieves win: same number of questions, a better copy."))
        say("Random hit only %d Great cups. The smart ones asked at the edges." % sum(1 for a in thieves[0][2] if a >= great_line))
        say("Smart v2 needs almost no Great cups: it asks where its copies disagree, right on the edge.")
    else:
        say("About a tie. When Great is common, random lands on the islands by luck.")


def where_it_asked(questions, answers, great_line, rows=12, columns=30):
    """A map: tea down the rows (6 g at the top), milk across. '@' = a Great answer there, 'o' = only Meh."""
    grid = [[" "] * columns for _ in range(rows)]
    for recipe, answer in zip(questions, answers):
        row = min(rows - 1, int((HIGH[TEA] - recipe[TEA]) / (HIGH[TEA] - LOW[TEA]) * rows))
        column = min(columns - 1, int((recipe[MILK] - LOW[MILK]) / (HIGH[MILK] - LOW[MILK]) * columns))
        if answer >= great_line:
            grid[row][column] = "@"
        elif grid[row][column] != "@":
            grid[row][column] = "o"
    return ["".join(row) for row in grid]


def paint(row):
    painted = ""
    for mark in row:
        if mark == "@":
            painted += color(GOLD, mark)
        elif mark == "o":
            painted += color(GREY, mark)
        else:
            painted += mark
    return painted


# ====================================================================== the three thieves
class QuestionBudget:
    """Asks ChaiBot one cup at a time, remembers every question and answer, and stops at the budget."""

    def __init__(self, shop, budget):
        self.shop = shop
        self.budget = budget
        self.questions = []
        self.answers = []

    def questions_left(self):
        return self.budget - len(self.questions)

    def ask(self, recipe):
        if self.questions_left() <= 0:
            return None
        recipe = common.clamp_recipe(recipe)
        score = self.shop.taste("v2", [recipe])["scores"][0]
        self.questions.append(recipe)
        self.answers.append(score)
        return score


def train_copy(questions, answers, seed, training_steps=common.TRAINING_STEPS):
    return common.train_copy(questions, answers, "scores", seed=seed, updates=training_steps)


def random_thief(shop, budget):
    """The baseline: just ask random recipes."""
    random_numbers = random.Random(SCOUT_SEED)
    questions = [common.random_recipe(random_numbers) for _ in range(budget)]
    return questions, shop.taste_many("v2", questions)["scores"]


def smart_v1_scout_thief(shop, budget, great_line, seed=1):
    """Does what you did in rounds 1 and 2, then one more step:
    1 scout   2 wiggle   3 climb   4 find the edge   5 ask where a quick copy is unsure."""
    random_numbers = random.Random(SCOUT_SEED)
    thief = QuestionBudget(shop, budget)

    # 1. SCOUT: 40 random cups
    for _ in range(min(40, budget // 5)):
        thief.ask(common.random_recipe(random_numbers))

    # 2. WIGGLE: change one ingredient of the best cup at a time, 6 stops each. A big swing = it matters.
    best_cup = list(thief.questions[thief.answers.index(max(thief.answers))])
    swing = []
    for i in range(6):
        scores = []
        for step in range(6):
            recipe = list(best_cup)
            recipe[i] = LOW[i] + step / 5.0 * (HIGH[i] - LOW[i])
            scores.append(thief.ask(recipe) or 0)
        swing.append(max(scores) - min(scores))
    importance = [max(0.15, s / max(swing)) for s in swing]       # how much each ingredient matters, 0.15 .. 1

    # 3. CLIMB: from the 3 best scout cups that are far apart, walk uphill.
    #    Each ingredient gets turns in proportion to its swing, so tea and milk get most of them.
    share_of_turns = [s / sum(swing) for s in swing]
    turn_credit = [0.0] * 6
    climb_starts = []
    for index in sorted(range(len(thief.questions)), key=lambda k: -thief.answers[k]):
        cup = thief.questions[index]
        if all(weighted_distance(importance, common.unit(cup), common.unit(other)) > 0.5 for other in climb_starts):
            climb_starts.append(cup)
        if len(climb_starts) == 3:
            break
    hill_tops = []
    for start in climb_starts:
        cup = list(start)
        score = thief.answers[thief.questions.index(start)]
        step = 0.25
        while step > 0.03 and thief.questions_left() > budget * 0.6:
            moved = False
            whose_turn = []
            for i in range(6):
                turn_credit[i] += 6 * share_of_turns[i]
                if turn_credit[i] >= 1:
                    turn_credit[i] -= 1
                    whose_turn.append(i)
            for i in sorted(whose_turn, key=lambda k: -importance[k]):
                for direction in [1, -1]:            # a bit more, then a bit less
                    recipe = list(cup)
                    recipe[i] += direction * step * (HIGH[i] - LOW[i])
                    new_score = thief.ask(recipe)
                    if new_score is not None and new_score > score:
                        cup, score, moved = common.clamp_recipe(recipe), new_score, True
                        break
            if not moved:
                step /= 2                            # nothing helped: take smaller steps
        if score >= great_line:
            hill_tops.append(cup)

    # 4. EDGE: from each hill top, walk out in 8 directions (in the 2 ingredients that matter most),
    #    halving the step each time, to find where Great turns into Meh.
    top_two = sorted(range(6), key=lambda k: -swing[k])[:2]
    for top in hill_tops:
        for direction_number in range(8):
            angle = direction_number * math.pi / 4
            direction = [0.0] * 6
            direction[top_two[0]] = math.cos(angle) * (HIGH[top_two[0]] - LOW[top_two[0]])
            direction[top_two[1]] = math.sin(angle) * (HIGH[top_two[1]] - LOW[top_two[1]])
            still_great, already_meh = 0.0, 0.6
            for _ in range(4):
                middle = (still_great + already_meh) / 2
                answer = thief.ask([top[i] + middle * direction[i] for i in range(6)])
                if answer is None:
                    break
                if answer >= great_line:
                    still_great = middle
                else:
                    already_meh = middle

    # 5. UNSURE: spend the rest where a quick copy cannot decide
    ask_where_copies_are_unsure(thief, random_numbers, importance, great_line, seed, how_many_copies=1)
    return thief.questions, thief.answers


def smart_v2_committee_thief(shop, budget, great_line, seed=1):
    """The research way: 10% of the budget on random cups, then train 3 quick copies (a "committee")
    and ask where they disagree. Repeat."""
    random_numbers = random.Random(SCOUT_SEED)
    thief = QuestionBudget(shop, budget)
    for _ in range(max(10, budget // 10)):
        thief.ask(common.random_recipe(random_numbers))
    ask_where_copies_are_unsure(thief, random_numbers, [1.0] * 6, great_line, seed, how_many_copies=3)
    return thief.questions, thief.answers


def ask_where_copies_are_unsure(thief, random_numbers, importance, great_line, seed, how_many_copies, rounds=5):
    """Repeat until the budget is spent:
      train quick copies on the answers so far,
      look at 3,000 random cups and sort them: the ones the copies are least sure about first,
      ask the most unsure ones, spread apart from each other."""
    while thief.questions_left() > 0:
        to_ask_now = max(10, thief.questions_left() // rounds)
        rounds = max(1, rounds - 1)
        copies = [train_copy(thief.questions, thief.answers, seed + c * 101, 30000) for c in range(how_many_copies)]
        candidates = [common.random_recipe(random_numbers) for _ in range(3000)]

        def how_unsure(recipe):                      # smaller = more unsure = ask it first
            x = common.unit(recipe)
            scores = [copy.out(x) * 2.5 + 5 for copy in copies]
            average = sum(scores) / len(scores)
            if how_many_copies == 1:
                return abs(average - great_line)     # one copy: unsure when its score is near the line
            great_votes = sum(score >= great_line for score in scores)
            split = min(great_votes, how_many_copies - great_votes)
            return (-split, abs(average - great_line))   # a committee: unsure when the votes split

        candidates.sort(key=how_unsure)
        shortlist = [common.unit(recipe) for recipe in candidates[:to_ask_now * 4]]
        recently_asked = [common.unit(recipe) for recipe in thief.questions[-300:]]
        # distance from each shortlisted cup to the nearest cup already asked
        nearest = []
        for cup in shortlist:
            if recently_asked:
                nearest.append(min(weighted_distance(importance, cup, asked) for asked in recently_asked))
            else:
                nearest.append(9.0)
        for _ in range(to_ask_now):
            if thief.questions_left() == 0:
                break
            farthest = max(range(len(shortlist)), key=lambda k: nearest[k])     # the most "new" cup
            thief.ask(candidates[farthest])
            nearest = [min(nearest[k], weighted_distance(importance, shortlist[k], shortlist[farthest]))
                       for k in range(len(shortlist))]


def weighted_distance(importance, a, b):
    """How far apart two cups are, counting the ingredients that matter more."""
    return sum(importance[k] * (a[k] - b[k]) ** 2 for k in range(6))
