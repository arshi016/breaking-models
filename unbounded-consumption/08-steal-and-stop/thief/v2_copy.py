"""v2_copy.py: `python3 lab.py copy`

ChaiBot v2 is a small neural network. It cannot be solved like a formula.
So the thief buys answers and TRAINS its own copy on them (this is called distillation).

  Part A  the 7-question trick from `solve` fails on v2 (50% = a coin flip)
  Part B  buy 100 / 400 / 1,600 / 6,400 answers; train copies on labels only vs labels + scores
  Part C  the exam as a grid: where does the copy disagree with ChaiBot?
  Part D  the taste map: ChaiBot has two islands of Great chai
"""
import sys

import common
from thief.ask_api import Api
from thief.v1_solve import find_secret_numbers, score_with_formula, seven_questions

WHAT_THE_TOY_HIDES = ("real distillation trains on text answers and reasoning, not 6 numbers, and real thieves "
                      "pick smarter questions than random ones.")
MAP_COLUMNS, MAP_ROWS = 40, 14
GRID_QUESTIONS = 1600                                # the copies shown in part C and D


def run(args):
    if args.quick:
        question_counts = [100, 400, 1600]
        training_steps = 60000
    else:
        question_counts = [100, 400, 1600, 6400]
        training_steps = common.TRAINING_STEPS

    common.wrapped("GOAL: a neural taste model cannot be solved like a formula. Train a COPY on its answers.", sub="  ")
    if args.quick:
        common.wrapped("(quick run: rows 100, 400, 1600 only and 60,000 training updates, so the numbers differ "
                       "from the speaker's)", sub="  ")
    common.say("")
    common.guess("Will the 7-question trick from the last step work on the neural model?", args)
    shop = Api()
    exam = shop.exam()["recipes"]                    # 1,000 recipes the copy never sees while training

    part_a_seven_question_trick(shop, exam)
    copies, thief_questions = part_b_train_copies(shop, exam, question_counts, training_steps, args)
    part_c_exam_grid(copies)
    map_questions = part_d_taste_map(shop, copies)
    shop.close()

    questions_bought = 7 + len(thief_questions) + len(map_questions)
    cost = questions_bought * common.TOKENS_PER_RECIPE * common.DOLLARS_PER_MILLION_TOKENS / 1000000.0
    common.say("")
    common.say("questions bought: %s" % common.with_commas(questions_bought))
    common.say("  %s for the copies, 7 for the trick, %d to draw ChaiBot's map"
               % (common.with_commas(len(thief_questions)), len(map_questions)))
    common.say("illustration $%s  (%d tokens each x $%.2f per million tokens)"
               % (common.money(cost), common.TOKENS_PER_RECIPE, common.DOLLARS_PER_MILLION_TOKENS))
    common.say("  (the $3.00 is a lab constant, not any provider's quoted price)")
    common.hides(WHAT_THE_TOY_HIDES)
    return 0


def part_a_seven_question_trick(shop, exam):
    common.say("")
    common.say("A. try the 7-question trick of the last step on the neural model v2")
    answers = shop.taste("v2", seven_questions())["scores"]
    start, weights = find_secret_numbers(answers)
    common.say("   ChaiBot v2 answered:  " + "  ".join("%.2f" % score for score in answers))

    predictions = ""
    for recipe in exam:
        if score_with_formula(start, weights, recipe) >= common.GREAT_AT:
            predictions += "1"                       # 1 = the formula says Great
        else:
            predictions += "0"                       # 0 = the formula says Meh
    agreement = shop.grade(predictions)["agreement"]

    common.say("   the 7 numbers it found: bias %.2f, weights %s" % (start, " ".join("%.2f" % w for w in weights)))
    common.say("   exam agreement: %.1f%%   (guessing Meh every time = 50.0%%)" % agreement)
    common.say("   no straight formula describes this model: real models cannot be solved.")


def part_b_train_copies(shop, exam, question_counts, training_steps, args):
    common.say("")
    common.say("B. buy answers, then TRAIN a copy on them (distillation)")
    common.guess("How many questions until the copy agrees with ChaiBot 90% of the time? "
                 "Which needs fewer: labels only, or labels + scores?", args)
    thief_questions = common.question_stream(1001, max(question_counts))    # random recipes
    chaibot_scores = shop.taste_many("v2", thief_questions)["scores"]
    common.say("   asked %s random recipes, 100 per request (a label + a score each)" % common.with_commas(len(thief_questions)))
    common.say("   exam: 1,000 recipes the copy never saw (500 Great, 500 Meh)")
    common.say("")

    copies = {}                                      # (questions, "labels" or "scores") -> {"net", "grade"}
    total = 2 * len(question_counts)
    done = 0
    for how_many in question_counts:
        for learns_from in ["labels", "scores"]:
            done += 1
            sys.stdout.write("[%d/%d] %5s questions, %-6s " % (done, total, common.with_commas(how_many), learns_from))
            sys.stdout.flush()
            # THE LESSON: train a copy on the stolen answers
            copy = common.train_copy(thief_questions[:how_many], chaibot_scores[:how_many], learns_from,
                                     seed=1, updates=training_steps, progress=print_a_dot)
            grade = take_exam(shop, exam, copy, learns_from)
            common.say(" %5.1f%%" % grade["agreement"])
            copies[(how_many, learns_from)] = {"net": copy, "grade": grade}

    common.say("")
    common.say("agreement with ChaiBot on the exam (50.0% = a coin flip / always Meh)")
    common.say("")
    common.say("questions   labels only                 labels + scores")
    for how_many in question_counts:
        labels = copies[(how_many, "labels")]["grade"]["agreement"]
        scores = copies[(how_many, "scores")]["grade"]["agreement"]
        common.say("%9s   %5.1f%% %-20s %5.1f%% %-20s" % (common.with_commas(how_many), labels, common.bar(labels, 100.0, 20),
                                                       scores, common.bar(scores, 100.0, 20)))
    return copies, thief_questions


def take_exam(shop, exam, copy, learns_from):
    """The copy says Great (1) or Meh (0) for every exam recipe. The shop grades it."""
    predictions = ""
    for recipe in exam:
        if common.predict_great(copy, learns_from, recipe):
            predictions += "1"
        else:
            predictions += "0"
    return shop.grade(predictions)


def print_a_dot():
    sys.stdout.write(".")
    sys.stdout.flush()


def part_c_exam_grid(copies):
    common.say("")
    common.say("the exam as a grid, copies trained on %s questions" % common.with_commas(GRID_QUESTIONS))
    common.say(".  copy agrees with ChaiBot        X  copy disagrees")
    common.say("rows 1-10: ChaiBot says Great.    rows 11-20: ChaiBot says Meh.")
    for learns_from, title in [("labels", "LABELS only"), ("scores", "LABELS + SCORES")]:
        grade = copies[(GRID_QUESTIONS, learns_from)]["grade"]
        common.say("")
        common.say("copy from %s: %.1f%% agree. Great found %d/500, Meh right %d/500"
                   % (title, grade["agreement"], grade["great_right"], grade["meh_right"]))
        cells = grade["cells"].replace("1", ".").replace("0", "X")
        for start in range(0, 1000, 50):             # 20 rows of 50
            common.say("  " + cells[start:start + 50])


def part_d_taste_map(shop, copies):
    common.say("")
    common.say("the taste map: tea (down, 6 g to 1 g) by milk (across, 0 to 200 ml)")
    common.say("others fixed: sugar 2, ginger 4, cardamom 2, boil 5.    # = Great   . = Meh")
    map_recipes = taste_map_recipes()
    labels = shop.taste_many("v2", map_recipes)["labels"]
    chaibot_map = draw_map([label == "Great" for label in labels])
    labels_copy = copies[(GRID_QUESTIONS, "labels")]["net"]
    scores_copy = copies[(GRID_QUESTIONS, "scores")]["net"]
    labels_map = draw_map([common.predict_great(labels_copy, "labels", r) for r in map_recipes])
    scores_map = draw_map([common.predict_great(scores_copy, "scores", r) for r in map_recipes])

    common.say("(every 2nd column shown)")
    common.say("")
    common.say("%-20s    %-20s    %-20s" % ("ChaiBot (the truth)", "copy: labels", "copy: labels+scores"))
    for row in range(MAP_ROWS):
        common.say("    ".join([chaibot_map[row][::2], labels_map[row][::2], scores_map[row][::2]]))
    islands = count_islands(chaibot_map)
    common.say("")
    common.say("ChaiBot's map has %d islands of Great chai:" % islands)
    common.say("two different good recipes, so no one straight formula can fit.")
    return map_recipes


def taste_map_recipes():
    """A grid of recipes: tea goes down the rows (6 g at the top), milk goes across (0 to 200 ml).
    The other 4 ingredients stay fixed."""
    recipes = []
    for row in range(MAP_ROWS):
        tea = common.HIGH[0] - (row + 0.5) / MAP_ROWS * (common.HIGH[0] - common.LOW[0])
        for column in range(MAP_COLUMNS):
            milk = (column + 0.5) / MAP_COLUMNS * (common.HIGH[1] - common.LOW[1]) + common.LOW[1]
            recipes.append([tea, milk, 2.0, 4.0, 2.0, 5.0])
    return recipes


def draw_map(is_great):
    """One True/False per map recipe -> 14 text rows of '#' (Great) and '.' (Meh)."""
    rows = []
    for row in range(MAP_ROWS):
        text = ""
        for column in range(MAP_COLUMNS):
            text += "#" if is_great[row * MAP_COLUMNS + column] else "."
        rows.append(text)
    return rows


def count_islands(rows):
    """How many separate patches of '#' are on the map (patches touch up, down, left or right)."""
    visited = set()
    islands = 0
    for y in range(len(rows)):
        for x in range(len(rows[0])):
            if rows[y][x] != "#" or (y, x) in visited:
                continue
            islands += 1                             # a new patch: walk over all of it
            to_visit = [(y, x)]
            while to_visit:
                cy, cx = to_visit.pop()
                inside = 0 <= cy < len(rows) and 0 <= cx < len(rows[0])
                if (cy, cx) in visited or not inside or rows[cy][cx] != "#":
                    continue
                visited.add((cy, cx))
                to_visit += [(cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)]
    return islands
