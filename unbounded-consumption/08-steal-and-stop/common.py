"""common.py: things both labs use. Recipes, the tiny neural net, the exam, printing.

Same numbers on every laptop: random numbers only from random.Random(seed),
maths only with + - * / (no exp, no log, no built-in sum on floats).
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = "py" if os.name == "nt" else "python3"

# ---------------------------------------------------------------- a recipe = 6 numbers
HOW_MANY_INGREDIENTS = 6
LOW = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
HIGH = [6.0, 200.0, 4.0, 10.0, 4.0, 10.0]
GREAT_AT = 7.0                       # a score of 7 or more is "Great"
RECIPES_PER_CALL = 100               # recipes per API call

# ---------------------------------------------------------------- the thief's copy
COPY_HIDDEN_UNITS = 64               # 64 judges: enough to learn the small Great-9 islands
TRAINING_STEPS = 150000
EXAM_SEED = 77
EXAM_EACH = 500


# ---------------------------------------------------------------- printing
def say(line=""):
    print(line, flush=True)


def with_commas(n):
    return "{:,}".format(n)          # 1234567 -> 1,234,567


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

    def train(self, inputs, targets, steps, learning_rate, final_learning_rate, seed, clip=3.0):
        """Repeat `steps` times: pick one example, see how wrong the answer is, nudge every number a little
        so that next time it is less wrong. The nudges get smaller as training goes on."""
        random_numbers = random.Random(seed)
        unit_weights, output_weights, output_start = self.unit_weights, self.output_weights, self.output_start
        unit_said = [0.0] * self.hidden
        rate_change_per_step = (final_learning_rate - learning_rate) / steps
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
        self.output_start = output_start


def api_score(net, recipe):
    """What the API says for v2: a score from 0 to 10, with 2 decimals."""
    score = net.out(unit(recipe)) * 2.5 + 5.0
    score = min(10.0, max(0.0, score))
    return float("%.2f" % score)


def train_copy(questions, answers, seed=1, updates=TRAINING_STEPS):
    """Train the thief's copy on the scores it bought, until its scores match ChaiBot's."""
    inputs = [unit(question) for question in questions]
    copy = Net(COPY_HIDDEN_UNITS, 50 + seed)
    targets = [(score - 5.0) / 2.5 for score in answers]          # 0..10  ->  -2..+2
    copy.train(inputs, targets, updates, 0.05, 0.0005, seed)
    return copy


def predict_great(copy, recipe, great_line):
    """Does the copy say Great for this recipe?"""
    return copy.out(unit(recipe)) * 2.5 + 5.0 >= great_line


# ---------------------------------------------------------------- the exam: 500 Great + 500 Meh recipes
def build_exam(v2, great_line):
    """1,000 random recipes the copies never see while training: the first 500 Great and the first 500 Meh."""
    random_numbers = random.Random(EXAM_SEED)
    great, meh = [], []
    while len(great) < EXAM_EACH or len(meh) < EXAM_EACH:
        recipe = random_recipe(random_numbers)
        if api_score(v2, recipe) >= great_line:
            if len(great) < EXAM_EACH:
                great.append(recipe)
        elif len(meh) < EXAM_EACH:
            meh.append(recipe)
    answer_key = [1] * EXAM_EACH + [0] * EXAM_EACH                   # 1 = Great, 0 = Meh
    return great + meh, answer_key


def grade(predictions, answer_key):
    """predictions: 1 (Great) or 0 (Meh) for each exam recipe. The % that match ChaiBot."""
    right = 0
    for predicted, correct in zip(predictions, answer_key):
        if predicted == correct:
            right += 1
    return float("%.1f" % (100.0 * right / len(answer_key)))
