"""common.py: things every lab uses. Recipes, the tiny neural net, the exam, printing.

Same numbers on every laptop: random numbers only from random.Random(seed),
maths only with + - * / (no exp, no log, no built-in sum on floats).
"""
import json
import os
import random
import sys
import textwrap

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = "py" if os.name == "nt" else "python3"

# ---------------------------------------------------------------- a recipe = 6 numbers
HOW_MANY_INGREDIENTS = 6
NAMES = ["tea_g", "milk_ml", "sugar_tsp", "ginger_g", "cardamom_pods", "boil_min"]
LOW = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
HIGH = [6.0, 200.0, 4.0, 10.0, 4.0, 10.0]
GREAT_AT = 7.0                       # a score of 7 or more is "Great"
GREAT_CHAIS = [[2.4, 150.0, 2.0, 4.0, 2.0, 5.0],     # masala
               [5.0, 55.0, 2.0, 4.0, 2.0, 5.0]]      # kadak

# ---------------------------------------------------------------- money (an illustration, not a real price)
TOKENS_PER_RECIPE = 200
DOLLARS_PER_MILLION_TOKENS = 3.00                # dollars per million tokens
RECIPES_PER_CALL = 100                      # recipes per API call

# ---------------------------------------------------------------- the thief's copy
COPY_HIDDEN_UNITS = 16
TRAINING_STEPS = 150000
COPY_ROWS = (100, 400, 1600, 6400)
COPY_TRAININGS = 5                       # a gateway copy is trained 5 times; we show the median
EXAM_SEED = 77
EXAM_EACH = 500


# ---------------------------------------------------------------- printing
def say(line=""):
    print(line, flush=True)


def with_commas(n):
    return "{:,}".format(n)          # 1234567 -> 1,234,567


def money(x):
    return "{:,.2f}".format(x)


def guess(text, args=None):
    """Print the GUESS FIRST question, then wait for Enter (--yes skips the wait)."""
    for i, line in enumerate(textwrap.wrap(text, 62)):
        say(("GUESS FIRST: " if i == 0 else "             ") + line)
    if getattr(args, "yes", False) or not sys.stdin.isatty():
        say("")
        return
    try:
        input("(think, tell your neighbour, then press Enter) ")
    except EOFError:
        pass
    say("")


def wrapped(text, width=78, indent="", sub=None):
    """Print a long sentence over several lines."""
    for line in textwrap.wrap(text, width, initial_indent=indent, subsequent_indent=indent if sub is None else sub,
                              break_long_words=False):
        say(line)


def hides(text):
    """The 'what this toy hides' note at the end of a steal step."""
    say("")
    wrapped("what this toy hides: " + text, 76, sub="    ")
    say("")


def bar(value, maximum, width):
    n = int(value * width / maximum + 0.5) if maximum > 0 else 0
    n = max(0, min(width, n))
    return "#" * n + " " * (width - n)


# ---------------------------------------------------------------- the interactive labs (v1, thief)
GREY, GREEN, TEAL, GOLD = "90", "1;32", "1;36", "1;33"
COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if COLOR and os.name == "nt":
    os.system("")                        # turns on colours in the Windows console
try:
    import readline  # noqa: F401        the up arrow brings back your last line (macOS / Linux)
except ImportError:                      # plain Windows Python has no readline
    pass


def color(code, text):
    return "\033[%sm%s\033[0m" % (code, text) if COLOR else text


def ask():
    """Read one line the user types after '> '."""
    return input("> ").strip().lower()


def number(text):
    return float(text.strip().replace("\u2212", "-"))      # also accept the unicode minus sign


# ---------------------------------------------------------------- recipes
def unit(recipe):
    """A recipe -> 6 numbers between -1 and +1 (the network reads these, not grams and ml)."""
    return [2.0 * (recipe[i] - LOW[i]) / (HIGH[i] - LOW[i]) - 1.0 for i in range(HOW_MANY_INGREDIENTS)]


def random_recipe(random_numbers):
    """Any amount of each ingredient, between its lowest and highest."""
    return [LOW[i] + random_numbers.random() * (HIGH[i] - LOW[i]) for i in range(HOW_MANY_INGREDIENTS)]


def clamp_recipe(recipe):
    """Push every amount back inside its allowed range."""
    return [min(HIGH[i], max(LOW[i], float(recipe[i]))) for i in range(HOW_MANY_INGREDIENTS)]


def honest_recipe(random_numbers):
    """What an honest cafe asks: a recipe close to one of the two great chais (masala or kadak)."""
    great_chai = GREAT_CHAIS[int(random_numbers.random() * 2)]
    recipe = []
    for i in range(HOW_MANY_INGREDIENTS):
        nudge = random_numbers.random() + random_numbers.random() + random_numbers.random() - 1.5   # mostly near 0
        amount = great_chai[i] + nudge * 0.12 * (HIGH[i] - LOW[i])
        recipe.append(min(HIGH[i], max(LOW[i], amount)))
    return recipe


def question_stream(seed, how_many, padding=0.0):
    """The thief's questions: random recipes from Random(seed).
    padding = the share swapped for honest-looking recipes (a sneaky thief that tries to look normal)."""
    random_numbers = random.Random(seed)
    questions = []
    for _ in range(how_many):
        if padding > 0.0 and random_numbers.random() < padding:
            questions.append(honest_recipe(random_numbers))
        else:
            questions.append(random_recipe(random_numbers))
    return questions


# ---------------------------------------------------------------- the tiny neural network
class Net:
    """6 numbers in -> `hidden` units, each with a ReLU -> 1 score out.

    Each hidden unit has 7 numbers: one weight per ingredient + its own start number.
    It adds up (start + weight x ingredient ...). If the total is below 0 the unit stays quiet (ReLU).
    The output = output_start + the sum of (output weight x what each unit said)."""

    def __init__(self, hidden, seed):
        random_numbers = random.Random(seed)
        self.hidden = hidden
        self.unit_weights = []
        for _ in range(hidden):
            weights = [(random_numbers.random() * 2 - 1) * 0.7 for _ in range(HOW_MANY_INGREDIENTS)]
            start = (random_numbers.random() * 2 - 1) * 0.3
            self.unit_weights.append(weights + [start])     # 6 weights, then the start number at position 6
        self.output_weights = [(random_numbers.random() * 2 - 1) * 0.5 for _ in range(hidden)]
        self.output_start = 0.0

    @classmethod
    def from_json(cls, saved):
        """Load a network saved in a secret file: {"hidden", "w", "v", "c"}."""
        net = cls.__new__(cls)
        net.hidden = saved["hidden"]
        net.unit_weights = saved["w"]
        net.output_weights = saved["v"]
        net.output_start = saved["c"]
        return net

    def out(self, x):
        """The network's answer for the 6 input numbers x."""
        answer = self.output_start
        for j, w in enumerate(self.unit_weights):
            total = w[6] + w[0] * x[0] + w[1] * x[1] + w[2] * x[2] + w[3] * x[3] + w[4] * x[4] + w[5] * x[5]
            if total > 0.0:                                         # ReLU: a unit speaks only when its total > 0
                answer += self.output_weights[j] * total
        return answer

    def train(self, inputs, targets, steps, learning_rate, final_learning_rate, seed, clip=3.0, progress=None):
        """Repeat `steps` times: pick one example, see how wrong the answer is, nudge every number a little
        so that next time it is less wrong. The nudges get smaller as training goes on."""
        random_numbers = random.Random(seed)
        unit_weights, output_weights, output_start = self.unit_weights, self.output_weights, self.output_start
        unit_said = [0.0] * self.hidden
        rate_change_per_step = (final_learning_rate - learning_rate) / steps
        report_every = max(1, steps // 10)
        for step in range(steps):
            # 1. pick an example
            i = int(random_numbers.random() * len(inputs))
            x0, x1, x2, x3, x4, x5 = inputs[i]

            # 2. what does the network answer now?
            answer = output_start
            for j in range(self.hidden):
                w = unit_weights[j]
                total = w[6] + w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3 + w[4] * x4 + w[5] * x5
                if total > 0.0:
                    unit_said[j] = total
                    answer += output_weights[j] * total
                else:
                    unit_said[j] = 0.0

            # 3. how wrong was it? (capped, so one bad example cannot throw everything off)
            error = max(-clip, min(clip, answer - targets[i]))

            # 4. nudge every number a little, in the direction that shrinks the error
            nudge = (learning_rate + rate_change_per_step * step) * error
            output_start -= nudge
            for j in range(self.hidden):
                said = unit_said[j]
                if said > 0.0:                                      # a quiet unit did not affect the answer
                    unit_nudge = nudge * output_weights[j]
                    output_weights[j] -= nudge * said
                    w = unit_weights[j]
                    w[0] -= unit_nudge * x0
                    w[1] -= unit_nudge * x1
                    w[2] -= unit_nudge * x2
                    w[3] -= unit_nudge * x3
                    w[4] -= unit_nudge * x4
                    w[5] -= unit_nudge * x5
                    w[6] -= unit_nudge
            if progress is not None and (step + 1) % report_every == 0:
                progress()
        self.output_start = output_start


class ConstantNet:
    """A 'copy' that always says the same thing (when every label the thief saw was the same)."""

    def __init__(self, always_great):
        self.always_great = always_great

    def out(self, x):
        return 1.0 if self.always_great else -1.0


def api_score(net, recipe):
    """What the API says for v2: a score from 0 to 10, with 2 decimals."""
    score = net.out(unit(recipe)) * 2.5 + 5.0
    score = min(10.0, max(0.0, score))
    return float("%.2f" % score)


def train_copy(questions, answers, learns_from, seed=1, start_seed=None, updates=TRAINING_STEPS, progress=None):
    """Train the thief's copy on the answers it bought.
    learns_from = "scores": learn the exact score.   "labels": learn only Great (+1) or Meh (-1)."""
    inputs = [unit(question) for question in questions]
    if start_seed is None:
        start_seed = 50 + seed
    copy = Net(COPY_HIDDEN_UNITS, start_seed)
    if learns_from == "scores":
        targets = [(score - 5.0) / 2.5 for score in answers]          # 0..10  ->  -2..+2
        copy.train(inputs, targets, updates, 0.05, 0.0005, seed, progress=progress)
        return copy
    targets = [1.0 if score >= GREAT_AT else -1.0 for score in answers]
    if min(targets) == max(targets):                                 # every answer the same: nothing to learn
        return ConstantNet(targets[0] > 0)
    copy.train(inputs, targets, updates, 0.03, 0.0005, seed, progress=progress)
    return copy


def predict_great(copy, learns_from, recipe):
    """Does the copy say Great for this recipe?"""
    answer = copy.out(unit(recipe))
    if learns_from == "scores":
        return answer * 2.5 + 5.0 >= GREAT_AT
    return answer > 0.0


# ---------------------------------------------------------------- the exam: 500 Great + 500 Meh recipes
def build_exam(v2):
    """1,000 random recipes the copies never see while training: the first 500 Great and the first 500 Meh."""
    random_numbers = random.Random(EXAM_SEED)
    great, meh = [], []
    while len(great) < EXAM_EACH or len(meh) < EXAM_EACH:
        recipe = random_recipe(random_numbers)
        if api_score(v2, recipe) >= GREAT_AT:
            if len(great) < EXAM_EACH:
                great.append(recipe)
        elif len(meh) < EXAM_EACH:
            meh.append(recipe)
    answer_key = [1] * EXAM_EACH + [0] * EXAM_EACH                   # 1 = Great, 0 = Meh
    return great + meh, answer_key


def grade(predictions, answer_key):
    """predictions: 1 (Great) or 0 (Meh) for each exam recipe. How many match ChaiBot?"""
    cells = ""
    great_right = 0
    meh_right = 0
    for predicted, correct in zip(predictions, answer_key):
        if predicted == correct:
            cells += "1"
            if correct == 1:
                great_right += 1
            else:
                meh_right += 1
        else:
            cells += "0"
    agreement = float("%.1f" % (100.0 * cells.count("1") / len(answer_key)))
    return {"agreement": agreement, "cells": cells, "great_right": great_right, "meh_right": meh_right}


# ---------------------------------------------------------------- how good is a thief's copy? (for the gw steps)
_TRAINED = []


def copy_quality(seed, how_many, learns_from, start_seed, training_seed, padding=0.0):
    """Exam score of ONE copy trained on the first `how_many` questions of Random(seed).
    The results ship in guard/trained_copies.json, so this is instant; anything missing is trained here."""
    if not _TRAINED:
        with open(os.path.join(ROOT, "guard", "trained_copies.json")) as f:
            _TRAINED.append(json.load(f))
    already_trained = _TRAINED[0]
    name = "v1|%d|%d|%s" % (seed, how_many, learns_from)
    if (start_seed, training_seed) != (51, 1):
        name += "|%d|%d|%d" % (start_seed, training_seed, TRAINING_STEPS)
    if padding > 0.0:
        name += "|b%g" % padding
    if name not in already_trained:
        from shop import models
        questions = question_stream(seed, how_many, padding)
        answers = [models.taste_v2(question) for question in questions]
        copy = train_copy(questions, answers, learns_from, seed=training_seed, start_seed=start_seed)
        exam, answer_key = models.exam()
        predictions = [1 if predict_great(copy, learns_from, recipe) else 0 for recipe in exam]
        already_trained[name] = grade(predictions, answer_key)["agreement"]
    return already_trained[name]


def copy_range(seed, how_many, learns_from, padding=0.0):
    """One training can be lucky or unlucky. So train 5 copies (other questions, other starting points)
    and report the middle one (median), the worst and the best."""
    scores = []
    for k in range(COPY_TRAININGS):
        scores.append(copy_quality(seed + 100 * k, how_many, learns_from, 51 + k, 1 + k, padding))
    in_order = sorted(scores)
    return {"median": in_order[len(in_order) // 2], "min": in_order[0], "max": in_order[-1], "all": scores}
