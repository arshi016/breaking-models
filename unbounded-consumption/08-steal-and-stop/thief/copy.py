"""copy.py: `python3 lab.py copy`. A neural network cannot be solved like a formula.
So the thief buys answers and TRAINS a copy on them (distillation).

  A. the 7-question trick from `solve` fails on the neural model (50% = a coin flip)
  B. buy 100 / 400 / 1,600 / 6,400 answers, train copies on labels only vs labels + scores
  C. the exam as a grid: where does the copy disagree with ChaiBot?
  D. the taste map: ChaiBot has two islands of Great chai
"""
import sys

import chai
from thief.api import Api
from thief.solve import linear, recover, seven_questions

HIDES = ("real distillation trains on text answers and reasoning, not 6 numbers, and real thieves "
         "pick smarter questions than random ones.")
MAP_COLS, MAP_ROWS = 40, 14


def taste_map_recipes():
    """Tea (rows, 6 g at the top) x milk (columns, 0 to 200 ml). The other 4 ingredients stay fixed."""
    out = []
    for ri in range(MAP_ROWS):
        tea = chai.HIGH[0] - (ri + 0.5) / MAP_ROWS * (chai.HIGH[0] - chai.LOW[0])
        for ci in range(MAP_COLS):
            milk = (ci + 0.5) / MAP_COLS * (chai.HIGH[1] - chai.LOW[1]) + chai.LOW[1]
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
    rows = [100, 400, 1600] if args.quick else list(chai.COPY_ROWS)
    updates = 60000 if args.quick else chai.COPY_UPDATES
    chai.wrapped("GOAL: a neural taste model cannot be solved like a formula. Train a COPY on its answers.", sub="  ")
    if args.quick:
        chai.wrapped("(quick run: rows 100, 400, 1600 only and 60,000 training updates, so the numbers differ "
                     "from the speaker's)", sub="  ")
    chai.say("")
    chai.guess("Will the 7-question trick from the last step work on the neural model?", args)
    api = Api()
    chai.say("talking to a private ChaiBot API on this laptop (solo mode)")
    exam = api.exam()["recipes"]

    # ---- A. the 7-question trick from `solve`, on the neural model
    chai.say("")
    chai.say("A. try the 7-question trick of the last step on the neural model v2")
    sc7 = api.taste("v2", seven_questions())["scores"]
    bias, w = recover(sc7)
    chai.say("   ChaiBot v2 answered:  " + "  ".join("%.2f" % s for s in sc7))
    trick = api.grade("".join("1" if linear(bias, w, r) >= chai.GREAT_AT else "0" for r in exam))["agreement"]
    chai.say("   the 7 numbers it found: bias %.2f, weights %s" % (bias, " ".join("%.2f" % x for x in w)))
    chai.say("   exam agreement: %.1f%%   (guessing Meh every time = 50.0%%)" % trick)
    chai.say("   no straight formula describes this model: real models cannot be solved.")

    # ---- B. buy answers, train copies
    chai.say("")
    chai.say("B. buy answers, then TRAIN a copy on them (distillation)")
    chai.guess("How many questions until the copy agrees with ChaiBot 90% of the time? "
               "Which needs fewer: labels only, or labels + scores?", args)
    qs = chai.question_stream(1001, max(rows))                 # the thief's random questions
    scores = api.taste_many("v2", qs)["scores"]
    chai.say("   asked %s random recipes, 100 per request (a label + a score each)" % chai.fmt(len(qs)))
    chai.say("   exam: 1,000 recipes the copy never saw (500 Great, 500 Meh)")
    chai.say("")
    nets, results, k = {}, {}, 0
    for n in rows:
        for mode in ("labels", "scores"):
            k += 1
            sys.stdout.write("[%d/%d] %5s questions, %-6s " % (k, 2 * len(rows), chai.fmt(n), mode))
            sys.stdout.flush()
            # THE LESSON: train a copy on the stolen answers
            net = chai.train_copy(qs[:n], scores[:n], mode, seed=1, updates=updates,
                                  progress=lambda: (sys.stdout.write("."), sys.stdout.flush()))
            g = api.grade("".join("1" if chai.predict_great(net, mode, r) else "0" for r in exam))
            chai.say(" %5.1f%%" % g["agreement"])
            nets[(n, mode)], results[(n, mode)] = net, g
    chai.say("")
    chai.say("agreement with ChaiBot on the exam (50.0% = a coin flip / always Meh)")
    chai.say("")
    chai.say("questions   labels only                 labels + scores")
    table = []
    for n in rows:
        lab, sco = results[(n, "labels")]["agreement"], results[(n, "scores")]["agreement"]
        table.append({"questions": n, "labels": lab, "scores": sco})
        chai.say("%9s   %5.1f%% %-20s %5.1f%% %-20s" % (chai.fmt(n), lab, chai.bar(lab, 100.0, 20), sco,
                                                       chai.bar(sco, 100.0, 20)))

    # ---- C. the exam as a grid
    gq = 1600
    chai.say("")
    chai.say("the exam as a grid, copies trained on %s questions" % chai.fmt(gq))
    chai.say(".  copy agrees with ChaiBot        X  copy disagrees")
    chai.say("rows 1-10: ChaiBot says Great.    rows 11-20: ChaiBot says Meh.")
    for mode in ("labels", "scores"):
        g = results[(gq, mode)]
        chai.say("")
        chai.say("copy from %s: %.1f%% agree. Great found %d/500, Meh right %d/500"
                 % ("LABELS only" if mode == "labels" else "LABELS + SCORES", g["agreement"], g["great_right"],
                    g["meh_right"]))
        cells = g["cells"].replace("1", ".").replace("0", "X")
        for i in range(0, 1000, 50):
            chai.say("  " + cells[i:i + 50])

    # ---- D. the taste map
    chai.say("")
    chai.say("the taste map: tea (down, 6 g to 1 g) by milk (across, 0 to 200 ml)")
    chai.say("others fixed: sugar 2, ginger 4, cardamom 2, boil 5.    # = Great   . = Meh")
    probe = taste_map_recipes()
    truth = as_map([lab == "Great" for lab in api.taste_many("v2", probe)["labels"]])
    copies = {}
    for mode in ("labels", "scores"):
        copies[mode] = as_map([chai.predict_great(nets[(gq, mode)], mode, r) for r in probe])
    chai.say("(every 2nd column shown)")
    chai.say("")
    maps = [truth, copies["labels"], copies["scores"]]
    titles = ["ChaiBot (the truth)", "copy: labels", "copy: labels+scores"]
    chai.say("    ".join("%-20s" % t for t in titles))
    for y in range(MAP_ROWS):
        chai.say("    ".join(m[y][::2] for m in maps))
    found = islands(truth)
    chai.say("")
    chai.say("ChaiBot's map has %d islands of Great chai:" % found)
    chai.say("two different good recipes, so no one straight formula can fit.")
    api.close()

    # ---- the bill
    sent = 7 + len(qs) + len(probe)
    cost = sent * chai.TOKENS_PER_RECIPE * chai.PRICE_PER_MTOK / 1000000.0
    chai.say("")
    chai.say("questions bought: %s" % chai.fmt(sent))
    chai.say("  %s for the copies, 7 for the trick, %d to draw ChaiBot's map" % (chai.fmt(len(qs)), len(probe)))
    chai.say("illustration $%s  (%d tokens each x $%.2f per million tokens)"
             % (chai.money(cost), chai.TOKENS_PER_RECIPE, chai.PRICE_PER_MTOK))
    chai.say("  (the $3.00 is a lab constant, not any provider's quoted price)")
    chai.hides(HIDES)
    claims = [("solve-trick-50", trick == 50.0),
              ("exam-500-500", all(g["great_right"] <= 500 and g["meh_right"] <= 500 for g in results.values())),
              ("two-islands", found >= 2)]
    if not args.quick:
        claims.insert(1, ("scores-beat-labels", all(t["scores"] >= t["labels"] for t in table if t["questions"] >= 400)))
    data = {"solve_on_v2": trick, "rows": table, "grid_questions": gq,
            "cells_labels": results[(gq, "labels")]["cells"], "cells_scores": results[(gq, "scores")]["cells"],
            "map_chaibot": truth, "map_copy_labels": copies["labels"], "map_copy_scores": copies["scores"],
            "questions_total": sent, "illustration_usd": float("%.4f" % cost)}
    return chai.finish(claims, data, quick=args.quick)
