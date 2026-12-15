"""v2_copy.py: `python3 lab.py copy`. A neural network cannot be solved like a formula.
So the thief buys answers and TRAINS a copy on them (distillation).

  A. the 7-question trick from `solve` fails on the neural model (50% = a coin flip)
  B. buy 100 / 400 / 1,600 / 6,400 answers, train copies on labels only vs labels + scores
  C. the exam as a grid: where does the copy disagree with ChaiBot?
  D. the taste map: ChaiBot has two islands of Great chai
"""
import sys

import common
from thief.ask_api import Api
from thief.v1_solve import linear, recover, seven_questions

HIDES = ("real distillation trains on text answers and reasoning, not 6 numbers, and real thieves "
         "pick smarter questions than random ones.")
MAP_COLS, MAP_ROWS = 40, 14


def taste_map_recipes():
    """Tea (rows, 6 g at the top) x milk (columns, 0 to 200 ml). The other 4 ingredients stay fixed."""
    out = []
    for ri in range(MAP_ROWS):
        tea = common.HIGH[0] - (ri + 0.5) / MAP_ROWS * (common.HIGH[0] - common.LOW[0])
        for ci in range(MAP_COLS):
            milk = (ci + 0.5) / MAP_COLS * (common.HIGH[1] - common.LOW[1]) + common.LOW[1]
            out.append([tea, milk, 2.0, 4.0, 2.0, 5.0])
    return out


def as_map(great_flags):
    """A list of True/False (one per map cell) -> 14 text rows of '#' (Great) and '.' (Meh)."""
    return ["".join("#" if great_flags[y * MAP_COLS + x] else "." for x in range(MAP_COLS)) for y in range(MAP_ROWS)]


def islands(rows):
    """How many separate islands of '#' are on the map."""
    seen = set()
    n = 0
    for y in range(len(rows)):
        for x in range(len(rows[0])):
            if rows[y][x] != "#" or (y, x) in seen:
                continue
            n += 1
            stack = [(y, x)]
            while stack:
                cy, cx = stack.pop()
                if (cy, cx) in seen or not (0 <= cy < len(rows) and 0 <= cx < len(rows[0])) or rows[cy][cx] != "#":
                    continue
                seen.add((cy, cx))
                stack += [(cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)]
    return n


def run(args):
    rows = [100, 400, 1600] if args.quick else list(common.COPY_ROWS)
    updates = 60000 if args.quick else common.COPY_UPDATES
    common.wrapped("GOAL: a neural taste model cannot be solved like a formula. Train a COPY on its answers.", sub="  ")
    if args.quick:
        common.wrapped("(quick run: rows 100, 400, 1600 only and 60,000 training updates, so the numbers differ "
                     "from the speaker's)", sub="  ")
    common.say("")
    common.guess("Will the 7-question trick from the last step work on the neural model?", args)
    api = Api()
    exam = api.exam()["recipes"]

    # ---- A. the 7-question trick from `solve`, on the neural model
    common.say("")
    common.say("A. try the 7-question trick of the last step on the neural model v2")
    sc7 = api.taste("v2", seven_questions())["scores"]
    bias, w = recover(sc7)
    common.say("   ChaiBot v2 answered:  " + "  ".join("%.2f" % s for s in sc7))
    trick = api.grade("".join("1" if linear(bias, w, r) >= common.GREAT_AT else "0" for r in exam))["agreement"]
    common.say("   the 7 numbers it found: bias %.2f, weights %s" % (bias, " ".join("%.2f" % x for x in w)))
    common.say("   exam agreement: %.1f%%   (guessing Meh every time = 50.0%%)" % trick)
    common.say("   no straight formula describes this model: real models cannot be solved.")

    # ---- B. buy answers, train copies
    common.say("")
    common.say("B. buy answers, then TRAIN a copy on them (distillation)")
    common.guess("How many questions until the copy agrees with ChaiBot 90% of the time? "
               "Which needs fewer: labels only, or labels + scores?", args)
    qs = common.question_stream(1001, max(rows))                 # the thief's random questions
    scores = api.taste_many("v2", qs)["scores"]
    common.say("   asked %s random recipes, 100 per request (a label + a score each)" % common.fmt(len(qs)))
    common.say("   exam: 1,000 recipes the copy never saw (500 Great, 500 Meh)")
    common.say("")
    nets, results, k = {}, {}, 0
    for n in rows:
        for mode in ("labels", "scores"):
            k += 1
            sys.stdout.write("[%d/%d] %5s questions, %-6s " % (k, 2 * len(rows), common.fmt(n), mode))
            sys.stdout.flush()
            # THE LESSON: train a copy on the stolen answers
            net = common.train_copy(qs[:n], scores[:n], mode, seed=1, updates=updates,
                                  progress=lambda: (sys.stdout.write("."), sys.stdout.flush()))
            g = api.grade("".join("1" if common.predict_great(net, mode, r) else "0" for r in exam))
            common.say(" %5.1f%%" % g["agreement"])
            nets[(n, mode)], results[(n, mode)] = net, g
    common.say("")
    common.say("agreement with ChaiBot on the exam (50.0% = a coin flip / always Meh)")
    common.say("")
    common.say("questions   labels only                 labels + scores")
    for n in rows:
        lab, sco = results[(n, "labels")]["agreement"], results[(n, "scores")]["agreement"]
        common.say("%9s   %5.1f%% %-20s %5.1f%% %-20s" % (common.fmt(n), lab, common.bar(lab, 100.0, 20), sco,
                                                       common.bar(sco, 100.0, 20)))

    # ---- C. the exam as a grid
    gq = 1600
    common.say("")
    common.say("the exam as a grid, copies trained on %s questions" % common.fmt(gq))
    common.say(".  copy agrees with ChaiBot        X  copy disagrees")
    common.say("rows 1-10: ChaiBot says Great.    rows 11-20: ChaiBot says Meh.")
    for mode in ("labels", "scores"):
        g = results[(gq, mode)]
        common.say("")
        common.say("copy from %s: %.1f%% agree. Great found %d/500, Meh right %d/500"
                 % ("LABELS only" if mode == "labels" else "LABELS + SCORES", g["agreement"], g["great_right"],
                    g["meh_right"]))
        cells = g["cells"].replace("1", ".").replace("0", "X")
        for i in range(0, 1000, 50):
            common.say("  " + cells[i:i + 50])

    # ---- D. the taste map
    common.say("")
    common.say("the taste map: tea (down, 6 g to 1 g) by milk (across, 0 to 200 ml)")
    common.say("others fixed: sugar 2, ginger 4, cardamom 2, boil 5.    # = Great   . = Meh")
    probe = taste_map_recipes()
    truth = as_map([lab == "Great" for lab in api.taste_many("v2", probe)["labels"]])
    copies = {}
    for mode in ("labels", "scores"):
        copies[mode] = as_map([common.predict_great(nets[(gq, mode)], mode, r) for r in probe])
    common.say("(every 2nd column shown)")
    common.say("")
    maps = [truth, copies["labels"], copies["scores"]]
    titles = ["ChaiBot (the truth)", "copy: labels", "copy: labels+scores"]
    common.say("    ".join("%-20s" % t for t in titles))
    for y in range(MAP_ROWS):
        common.say("    ".join(m[y][::2] for m in maps))
    found = islands(truth)
    common.say("")
    common.say("ChaiBot's map has %d islands of Great chai:" % found)
    common.say("two different good recipes, so no one straight formula can fit.")
    api.close()

    # ---- the bill
    sent = 7 + len(qs) + len(probe)
    cost = sent * common.TOKENS_PER_RECIPE * common.PRICE_PER_MTOK / 1000000.0
    common.say("")
    common.say("questions bought: %s" % common.fmt(sent))
    common.say("  %s for the copies, 7 for the trick, %d to draw ChaiBot's map" % (common.fmt(len(qs)), len(probe)))
    common.say("illustration $%s  (%d tokens each x $%.2f per million tokens)"
             % (common.money(cost), common.TOKENS_PER_RECIPE, common.PRICE_PER_MTOK))
    common.say("  (the $3.00 is a lab constant, not any provider's quoted price)")
    common.hides(HIDES)
    return 0
