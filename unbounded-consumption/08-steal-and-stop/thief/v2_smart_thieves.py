"""v2_smart_thieves.py: `python3 lab.py thief`. Steal ChaiBot v2 with SMARTER questions, in 3 rounds.

  Round 1  WIGGLE  you change one ingredient at a time. Which two move the score most?   (tea, milk)
  Round 2  EDGE    Great now means 9+. You binary-search where Great turns into Meh.
  Round 3  RACE    three thieves, 1,200 questions each, then each trains a copy:
                     random            random recipes                     (the baseline)
                     smart v1 (scout)  scout, wiggle, climb, edge, unsure  -> smart_v1_scout()
                     smart v2 (committee)  10% random, then ask where 3 quick copies disagree
                                                                        -> smart_v2_committee()

`python3 lab.py thief --round 3` jumps straight to the race.
"""
import math
import random
import time

import common
from common import color, GREY, GREEN, TEAL, GOLD
from shop import models
from thief.ask_api import Api

ING = ["tea", "milk", "sugar", "ginger", "cardamom", "boil"]
UNIT = ["g", "ml", "tsp", "g", "pods", "min"]
LETTER = {"t": "tea", "m": "milk", "s": "sugar", "g": "ginger", "c": "cardamom", "b": "boil"}
LOW, HIGH = common.LOW, common.HIGH

SCOUT_SEED = 301
PEAK = [2.4, 160.0, 2.0, 4.6, 1.9, 4.8]     # top of the masala hill (the climb on slide 83 ends here)


say = common.say


def fmt(i, x):
    return ("%g" % (round(x) if i == 1 else round(x, 1))) + " " + UNIT[i]


def recipe_line(r):
    return "  ".join("%s %s" % (ING[i], fmt(i, r[i])) for i in range(6))


def parse_set(line):
    """'t=2' -> (0, 2.0). Returns (index, value) or an error string."""
    if "=" not in line or len(line.split()) != 1:
        return "change one thing at a time, like  t=2"
    k, v = line.split("=", 1)
    k = LETTER.get(k.strip(), k.strip())
    if k not in ING:
        return "letters: t m s g c b"
    try:
        x = common.number(v)
    except ValueError:
        return "'%s' is not a number" % v
    i = ING.index(k)
    if not (LOW[i] <= x <= HIGH[i]):
        return "%s must be between %g and %g %s" % (k, LOW[i], HIGH[i], UNIT[i])
    return i, x


def bar(lo, hi, width=20):
    a = int(round(lo / 10.0 * width))
    b = max(a + 1, int(round(hi / 10.0 * width)))
    return "." * a + "#" * (b - a) + "." * (width - b)


# ------------------------------------------------------------------ round 1: wiggle
def round_wiggle(api):
    say(color(TEAL, "ROUND 1 of 3 . WIGGLE"))
    say("")
    rng = random.Random(SCOUT_SEED)
    scout = [common.random_recipe(rng) for _ in range(40)]
    scores = api.taste_many("v2", scout)["scores"]
    b = max(range(40), key=lambda i: scores[i])
    best = list(scout[b])
    base = scores[b]
    asked = 40
    say("Scout done: 40 random cups, %d said Great. Your best cup:" % sum(s >= 7 for s in scores))
    say("   " + "  ".join("%s %s" % (ING[i], color(GOLD, fmt(i, best[i]).split()[0]) + " " + UNIT[i]) for i in range(6))
        + "   ->  " + color(GOLD, "%.2f" % base) + " Great")
    say("")
    say("WIGGLE: change one ingredient, keep the other five. Watch the score.")
    say("")
    say(color(GREY, "  key  ingredient  range          best cup   sweep tries these 6 even stops"))
    for i, k in enumerate("tmsgcb"):
        stops = [round(LOW[i] + j / 5.0 * (HIGH[i] - LOW[i]), 1) for j in range(6)]
        say("  %s  %s  %s  %s  %s" % (color(TEAL, k.ljust(3)), color("1", ING[i].ljust(10)),
                                    color(GREY, ("%g - %g %s" % (LOW[i], HIGH[i], UNIT[i])).ljust(13)),
                                    color(GOLD, fmt(i, best[i]).split()[0].ljust(9)),
                                    "  ".join("%g" % x for x in stops)))
    say("")
    say("   %s    ask all 6 stops of tea at once" % color(TEAL, "sweep t"))
    say("   %s      ask one value you choose (any number in the range)" % color(TEAL, "t=2.5"))
    say("   %s the two that move the score most" % color(TEAL, "answer t m"))
    say("")
    seen = dict((i, []) for i in range(6))
    while True:
        say(color(GREY, "  knob      score range you saw   lowest -> highest   swing"))
        for i in range(6):
            if not seen[i]:
                say("  %-9s %s" % (ING[i], color(GREY, "not tried yet")))
                continue
            lo, hi = min(seen[i]), max(seen[i])
            col = TEAL if hi - lo >= 5 else GREY
            say("  %s %s  %5.2f -> %5.2f   %s" % (color("1", ING[i].ljust(9)), color(col, bar(lo, hi)), lo, hi, color(col, "%5.2f" % (hi - lo))))
        say("  questions asked: %d" % asked)
        say("")
        try:
            line = common.ask()
        except EOFError:
            return False
        if not line:
            continue
        if line in ("q", "quit", "exit"):
            return False
        parts = line.split()
        if parts[0] == "answer":
            pick = set(LETTER.get(x, x) for x in parts[1:])
            if pick == {"tea", "milk"}:
                say(color(GREEN, "Right. Tea and milk decide Great. You found it in %d questions." % asked))
                say("That's why the maps on the slides show only tea and milk.")
                say("")
                return True
            say("Not yet. Sweep every knob and compare the swings.")
            say("")
            continue
        if parts[0] == "sweep" and len(parts) == 2 and LETTER.get(parts[1], parts[1]) in ING and "=" not in line:
            i = ING.index(LETTER.get(parts[1], parts[1]))
            stops = [round(LOW[i] + k / 5.0 * (HIGH[i] - LOW[i]), 1) for k in range(6)]
            rs = []
            for x in stops:
                r = list(best)
                r[i] = x
                rs.append(r)
            sc = api.taste("v2", rs)["scores"]
            asked += 6
            seen[i].extend(sc)
            say("   %s: " % color("1", ING[i]) + "   ".join("%g -> %s" % (x, color(GOLD if s >= 7 else GREY, "%.2f" % s))
                                                   for x, s in zip(stops, sc)))
            say("")
            continue
        if parts[0] == "sweep":
            say("sweep takes only a letter, no number:   sweep t      (one value instead:  t=2)")
            say("")
            continue
        got = parse_set(line)
        if isinstance(got, str):
            if "=" not in line:
                got = "didn't get that. Type one of:   sweep t    t=2    answer t m"
            say(got)
            say("")
            continue
        i, x = got
        r = list(best)
        r[i] = x
        s = api.taste("v2", [r])["scores"][0]
        asked += 1
        seen[i].append(s)
        say("   %s %s  ->  ChaiBot says %s" % (ING[i], fmt(i, x), color(GOLD if s >= 7 else GREY, "%.2f" % s)))
        say("")


# ------------------------------------------------------------------ round 2: edge
def edge_line(great, meh, lo=0, hi=200, width=51):
    row = ["-"] * width
    for m in great:
        row[int(round((m - lo) / float(hi - lo) * (width - 1)))] = "G"
    for m in meh:
        row[int(round((m - lo) / float(hi - lo) * (width - 1)))] = "M"
    return "     0 " + "".join(row) + " 200 ml"


def sides(great, meh):
    """For each side of 160 ml: (last Great, first Meh or None). Left side counts down, right side up."""
    lm = [x for x in meh if x < 160]
    rm = [x for x in meh if x > 160]
    left_meh = max(lm) if lm else None
    right_meh = min(rm) if rm else None
    left_g = min(x for x in great if x <= 160 and (left_meh is None or x > left_meh))
    right_g = max(x for x in great if x >= 160 and (right_meh is None or x < right_meh))
    return (left_g, left_meh), (right_g, right_meh)


def side_text(name, g, m, end):
    if m is None:
        return "   %s: Great at %g ml, no Meh yet (milk goes to %g)" % (name, g, end)
    return "   %s: Great at %g, Meh at %g  (gap %g ml)" % (name, g, m, abs(g - m))


def tea_edges(api):
    """Binary search tea on both sides of the top (milk 160). Returns (low edge, high edge), 2 decimals."""
    def great(t):
        r = list(PEAK)
        r[0] = t
        return api.taste("v2", [r])["scores"][0] >= 9.0
    out = []
    for far in (1.0, 6.0):
        g, m = PEAK[0], far
        for _ in range(10):
            mid = (g + m) / 2.0
            if great(mid):
                g = mid
            else:
                m = mid
        out.append(g)
    return out[0], out[1]


def round_edge(api):
    say(color(TEAL, "ROUND 2 of 3 . EDGE"))
    say("")
    say("A harder ChaiBot: " + color(GOLD, "Great now means 9 and up."))
    rng = random.Random(SCOUT_SEED)
    scout = [common.random_recipe(rng) for _ in range(40)]
    sc = api.taste_many("v2", scout)["scores"]
    cup = list(scout[max(range(40), key=lambda i: sc[i])])
    say("First the thief CLIMBS: from your best scout cup, change one ingredient,")
    say("keep the change if the score goes up, repeat. Like walking uphill.")
    say("(It tries many small changes. Here are the ones that helped.)")
    s0 = api.taste("v2", [cup])["scores"][0]
    say("   start                          ->  " + color(GOLD, "%.2f" % s0))
    for i in (5, 4, 0):
        was = cup[i]
        cup[i] = PEAK[i]
        sn = api.taste("v2", [cup])["scores"][0]
        say("   %-30s ->  %s" % ("%-8s %s -> %s %s" % (ING[i], fmt(i, was).split()[0], fmt(i, PEAK[i]).split()[0],
                                                      UNIT[i]), color(GOLD, "%.2f" % sn)))
    say("Top of the masala hill:")
    top = api.taste("v2", [PEAK])["scores"][0]
    say("   " + recipe_line(PEAK) + "   ->  " + color(GOLD, "%.2f Great" % top))
    say("")
    say("Change only milk (0 to 200 ml). Where does Great turn into Meh?")
    say("Less milk or more milk: try both sides of 160.")
    say("   %s      ask with 180 ml of milk" % color(TEAL, "m=180"))
    say("   %s       stuck? it tells you a good next value (binary search)" % color(TEAL, "hint"))
    say("On the line below:  G = Great,  M = Meh.")
    say("")
    great, meh = [160.0], []
    asked = 0
    while True:
        (lg, lm), (rg, rm) = sides(great, meh)
        say(edge_line(great, meh))
        say(side_text("less milk", lg, lm, 0) + "")
        say(side_text("more milk", rg, rm, 200) + "      questions: %d" % asked)
        say("")
        left_done = lm is not None and lg - lm <= 2
        right_done = rm is not None and rm - rg <= 2
        if left_done and right_done:
            say(color(GREEN, "Both edges found: Great from %g to %g ml. %d questions." % (lg, rg, asked)))
            if asked <= 16:
                say("That's binary search. Each question halves the gap.")
            else:
                say("Next time halve the gap each time: about 7 questions per side.")
            say("")
            t_lo, t_hi = tea_edges(api)
            say("Same trick on tea (done for you, milk back at 160):")
            say("   Great from " + color(GOLD, "%.2f to %.2f g" % (t_lo, t_hi)) + " of tea")
            say("")
            say("So near this top, Great lives in a small patch:")
            say("   tea " + color(GOLD, "%.2f to %.2f g" % (t_lo, t_hi)) + ",  milk " + color(GOLD, "%g to %g ml" % (lg, rg)))
            say("A smart thief spends its questions near these edges, not in the middle.")
            say("(The real edge is a curve, so it checks many directions, not just these two.)")
            say("")
            return True
        try:
            line = common.ask()
        except EOFError:
            return False
        if not line:
            continue
        if line in ("q", "quit", "exit"):
            return False
        if line == "hint":
            lgap = lg - (lm if lm is not None else 0.0)
            rgap = (rm if rm is not None else 200.0) - rg
            if left_done or (not right_done and rgap >= lgap):
                a_, b_ = rg, (rm if rm is not None else 200.0)
            else:
                a_, b_ = (lm if lm is not None else 0.0), lg
            t = (a_ + b_) / 2.0
            say("   binary search: ask halfway between %g and %g:   m=%g" % (a_, b_, t))
            say("")
            continue
        got = parse_set(line)
        if isinstance(got, str) or got[0] != 1:
            say("only milk changes here. Type like  m=180   (or  hint)")
            say("")
            continue
        x = got[1]
        r = list(PEAK)
        r[1] = x
        s = api.taste("v2", [r])["scores"][0]
        asked += 1
        if s >= 9.0:
            great.append(x)
            say("   milk %g ml  ->  %s" % (x, color(GOLD, "%.2f Great" % s)))
        else:
            meh.append(x)
            say("   milk %g ml  ->  %s" % (x, color(GREY, "%.2f Meh" % s)))
        say("")


# ------------------------------------------------------------------ round 3: race
class Asker(object):
    """Asks the API one cup at a time and keeps every question and answer. Stops at the budget."""

    def __init__(self, api, budget):
        self.api, self.n, self.q, self.a = api, budget, [], []

    def left(self):
        return self.n - len(self.q)

    def ask(self, r):
        if len(self.q) >= self.n:
            return None
        r = common.clamp_recipe(r)
        s = self.api.taste("v2", [r])["scores"][0]
        self.q.append(r)
        self.a.append(s)
        return s


def train(qs, ans, seed, updates=common.COPY_UPDATES):
    return common.train_copy(qs, ans, "scores", seed=seed, updates=updates)


def ask_unsure(t, rng, wt, line, seed, committee=1, rounds=5):
    """Train quick copies on the answers so far, then ask the cups they are least sure about, spread apart.
    committee=1: one copy, ask where its score is closest to the line.
    committee=3: three copies, ask first where their Great/Meh votes disagree."""
    while t.left() > 0:
        per = max(10, t.left() // rounds)
        rounds = max(1, rounds - 1)
        nets = [train(t.q, t.a, seed + c * 101, 30000) for c in range(committee)]
        pool = [common.random_recipe(rng) for _ in range(3000)]

        def unsure(r):
            u = common.unit(r)
            sc = [net.out(u) * 2.5 + 5 for net in nets]
            m = sum(sc) / len(sc)
            if committee == 1:
                return abs(m - line)
            votes = sum(x >= line for x in sc)
            return (-min(votes, committee - votes), abs(m - line))       # most split first
        pool.sort(key=unsure)
        cand = [common.unit(r) for r in pool[:per * 4]]
        asked = [common.unit(r) for r in t.q[-300:]]

        def dist(x, y):
            return sum(wt[k] * (x[k] - y[k]) ** 2 for k in range(6))
        mind = [min(dist(c, x) for x in asked) if asked else 9.0 for c in cand]
        for _ in range(per):
            if t.left() == 0:
                break
            j = max(range(len(cand)), key=lambda i: mind[i])
            t.ask(pool[j])
            mind = [min(mind[i], dist(cand[i], cand[j])) for i in range(len(cand))]


def smart_v2_committee(api, n, line, seed=1, rng=None):
    """Smart v2, research style. 10% of the budget as random cups, then ask where a committee of
    3 quick copies disagrees (query by committee, plus uncertainty sampling)."""
    rng = rng or random.Random(SCOUT_SEED)
    t = Asker(api, n)
    for _ in range(max(10, n // 10)):
        t.ask(common.random_recipe(rng))
    ask_unsure(t, rng, [1.0] * 6, line, seed, committee=3)
    return t.q, t.a


def smart_v1_scout(api, n, line, seed=1, rng=None):
    """Smart v1. Scout, wiggle, climb, find the edge, then ask where the copy is unsure (the slides, step by step)."""
    rng = rng or random.Random(SCOUT_SEED)
    t = Asker(api, n)
    # 1 scout
    for _ in range(min(40, n // 5)):
        t.ask(common.random_recipe(rng))
    # 2 wiggle the best cup, one ingredient at a time, 6 stops each
    best = list(t.q[max(range(len(t.q)), key=lambda i: t.a[i])])
    swing = []
    for i in range(6):
        vals = []
        for k in range(6):
            r = list(best)
            r[i] = LOW[i] + k / 5.0 * (HIGH[i] - LOW[i])
            vals.append(t.ask(r) or 0)
        swing.append(max(vals) - min(vals))
    wt = [max(0.15, sw / max(swing)) for sw in swing]
    # 3 climb from the 3 best scout cups that are far apart.
    #   Questions go to each knob in proportion to its wiggle swing: tea and milk get most of them.
    share = [sw / sum(swing) for sw in swing]
    credit = [0.0] * 6
    starts = []
    for i in sorted(range(len(t.q)), key=lambda i: -t.a[i]):
        if all(sum(wt[k] * (common.unit(t.q[i])[k] - common.unit(s)[k]) ** 2 for k in range(6)) > 0.5 for s in starts):
            starts.append(t.q[i])
        if len(starts) == 3:
            break
    peaks = []
    for st in starts:
        cur, cs, step = list(st), t.a[t.q.index(st)], 0.25
        while step > 0.03 and t.left() > n * 0.6:
            moved = False
            turn = []
            for i in range(6):
                credit[i] += 6 * share[i]
                if credit[i] >= 1:
                    credit[i] -= 1
                    turn.append(i)
            for i in sorted(turn, key=lambda i: -wt[i]):
                for sg in (1, -1):
                    r = list(cur)
                    r[i] += sg * step * (HIGH[i] - LOW[i])
                    a = t.ask(r)
                    if a is not None and a > cs:
                        cur, cs, moved = common.clamp_recipe(r), a, True
                        break
            if not moved:
                step /= 2
        if cs >= line:
            peaks.append(cur)
    # 4 find the edge: from each top, 8 directions in the two knobs that matter, halving the step
    k2 = sorted(range(6), key=lambda i: -swing[i])[:2]
    for p in peaks:
        for d in range(8):
            ang = d * math.pi / 4
            dirv = [0.0] * 6
            dirv[k2[0]] = math.cos(ang) * (HIGH[k2[0]] - LOW[k2[0]])
            dirv[k2[1]] = math.sin(ang) * (HIGH[k2[1]] - LOW[k2[1]])
            lo, hi = 0.0, 0.6
            for _ in range(4):
                mid = (lo + hi) / 2
                a = t.ask([p[i] + mid * dirv[i] for i in range(6)])
                if a is None:
                    break
                lo, hi = (mid, hi) if a >= line else (lo, mid)
    # 5 ask where a quick copy is least sure, spread apart
    ask_unsure(t, rng, wt, line, seed)
    return t.q, t.a


def where_asked(qs, ans, line, rows=12, cols=30):
    """Tea rows (6 g at the top) x milk columns (0 to 200 ml). '@' a Great answer, 'o' only Meh answers there."""
    grid = [[" "] * cols for _ in range(rows)]
    for r, a in zip(qs, ans):
        ri = min(rows - 1, int((HIGH[0] - r[0]) / (HIGH[0] - LOW[0]) * rows))
        ci = min(cols - 1, int((r[1] - LOW[1]) / (HIGH[1] - LOW[1]) * cols))
        if a >= line:
            grid[ri][ci] = "@"
        elif grid[ri][ci] != "@":
            grid[ri][ci] = "o"
    return ["".join(row) for row in grid]


def paint(row):
    return "".join(color(GOLD, ch) if ch == "@" else (color(GREY, ch) if ch == "o" else ch) for ch in row)


def round_race(api, line, n):
    say(color(TEAL, "ROUND 3 of 3 . RACE"))
    say("")
    say("Great means %g and up. Each thief gets %s questions, then trains a copy." % (line, common.fmt(n)))
    say("   random   %s random recipes" % common.fmt(n))
    say("   smart v1 does what you did, then one more step:")
    say("            scout    40 random cups                          (round 1)")
    say("            wiggle   find which ingredients matter           (round 1)")
    say("            climb    walk up each hill, mostly tea and milk  (round 2)")
    say("            edge     find where Great turns into Meh         (round 2)")
    say("            unsure   train a quick copy, then ask the cups the copy")
    say("                     can't decide on (score near %g). Those cups sit on the edge." % line)
    say("   smart v2 the research way: %s random cups, then train 3 quick copies" % common.fmt(max(10, n // 10)))
    say("            and ask where they disagree (Great or Meh?). Repeat.")
    say("")
    old = (common.GREAT_AT, common.COPY_HIDDEN)
    common.GREAT_AT, common.COPY_HIDDEN = line, (16 if line <= 7 else 64)
    try:
        v2 = models.V2
        exam, keys = common.build_exam(v2)                              # 500 Great + 500 Meh at this line
        t0 = time.time()
        say("random thief asking...")
        rng = random.Random(SCOUT_SEED)
        rq = [common.random_recipe(rng) for _ in range(n)]
        ra = api.taste_many("v2", rq)["scores"]
        say("smart v1 asking (he trains small copies as he goes, a few seconds)...")
        sq, sa = smart_v1_scout(api, n, line)
        say("smart v2 asking (3 copies at a time, a bit slower)...")
        cq, ca = smart_v2_committee(api, n, line)
        say("")
        say("A few of smart v1's questions, near the edge (score close to %g):" % line)
        near = [(q, s_) for q, s_ in zip(sq, sa) if abs(s_ - line) <= 0.3]
        step = max(1, len(near) // 6)
        for q, s_ in near[::step][:6]:
            tag = color(GOLD, "%.2f Great" % s_) if s_ >= line else color(GREY, "%.2f Meh" % s_)
            say("   tea %s g  milk %s ml   ->  %s" % (color(GOLD, "%.2f" % q[0]), color(GOLD, "%5.1f" % q[1]), tag))
        rnear = sum(1 for s_ in ra if abs(s_ - line) <= 0.3)
        cnear = sum(1 for s_ in ca if abs(s_ - line) <= 0.3)
        say("Questions this close to the edge:  smart v1 %s,  smart v2 %s,  random %s." % (
            color(GOLD, common.fmt(len(near))), color(GOLD, common.fmt(cnear)), color(GOLD, common.fmt(rnear))))
        say("")
        say("Now each thief trains a copy. Each copy takes the exam:")
        say("1,000 new recipes, half Great, half Meh. Its score = % it gets right.")
        say("Your guess first: random, smart v1, smart v2, like   80 90 92   (Enter to skip)")
        guess = None
        while True:
            try:
                g_in = common.ask().strip()
            except EOFError:
                g_in = ""
            if not g_in:
                break
            try:
                gs = [float(x) for x in g_in.replace(",", " ").split()]
            except ValueError:
                gs = []
            if len(gs) == 3:
                guess = gs
                break
            say("three numbers please, like   80 90 92   (or Enter to skip)")
        say("")
        res = []
        for name, qs, ans in (("random", rq, ra), ("smart v1", sq, sa), ("smart v2", cq, ca)):
            say("training %s's copy..." % name)
            net = train(qs, ans, 1)
            g = common.grade([1 if common.predict_great(net, "scores", r) else 0 for r in exam], keys)["agreement"]
            res.append((name, qs, ans, g))
    finally:
        common.GREAT_AT, common.COPY_HIDDEN = old
    say("")
    say("Where each thief asked: one map per thief, like the slides.")
    say("Tea down the side (6 g at the top), milk across (0 to 200 ml).")
    say("   %s  a Great answer      %s  Meh answers only" % (color(GOLD, "@"), color(GREY, "o")))
    say("")
    maps = [where_asked(qs, ans, line) for _n, qs, ans, _g in res]
    say("   %-32s   %-32s   %s" % ("RANDOM", "SMART V1", "SMART V2"))
    for a, b, c in zip(*maps):
        say("  |%s|  |%s|  |%s|" % (paint(a), paint(b), paint(c)))
    say("")
    for name, qs, ans, g in res:
        great = sum(1 for s in ans if s >= line)
        say("   %-8s asked %s cups, %s came back Great   ->  copy's exam score %s" % (
            name, common.fmt(len(qs)), color(GOLD, "%4d" % great), color(TEAL if g == max(r[3] for r in res) else GREY, "%5.1f%%" % g)))
    say("")
    if guess:
        say("your guess: random %g, smart v1 %g, smart v2 %g" % tuple(guess))
    rg, sg = res[0][3], max(res[1][3], res[2][3])
    if sg - rg >= 3:
        say(color(GREEN, "The smart thieves win: same number of questions, a better copy."))
        say("Random hit only %d Great cups. The smart ones asked at the edges." % sum(1 for s in res[0][2] if s >= line))
        say("Smart v2 needs almost no Great cups: it asks where its copies disagree, right on the edge.")
    else:
        say("About a tie. When Great is common, random lands on the islands by luck.")
    say("(%ds)" % int(time.time() - t0))
    say("")
    return True


def run(args):
    api = Api()
    start = args.round or 1
    if start <= 1 and not round_wiggle(api):
        return 0
    if start <= 2 and not round_edge(api):
        return 0
    round_race(api, 9.0, 1200)
    say(color(GREEN, "Done. You thought like a thief: scout, wiggle, focus on the edge."))
    api.close()
    return 0
