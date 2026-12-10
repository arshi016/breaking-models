"""steal.py: the four STEAL steps of lab 08 (Nakli Chai Co. attacks ChaiBot's live API).

    python3 lab.py price     2 questions steal a 2-number formula
    python3 lab.py solve     7 questions steal a linear taste model, exactly
    python3 lab.py copy      a neural model cannot be solved: train a copy on its answers (distillation)
    python3 lab.py width     64-score lists from a tiny language model leak a number nobody published

Every question goes over HTTP through client.Api (or in-process with --no-server).  This file never imports
chailab.models: the attacker only sees what the API answers.  The few lines that carry the lesson are
marked with  # LESSON  so they can be shown on a slide.
"""
import importlib.util
import json
import math
import os
import random
import sys
import textwrap

from . import core
from .client import Api, ApiError, GatewayStop, TooBig

# What the toys hide (printed at the end of each step).
HIDES = {
    "price": "a real model has billions of numbers, not 2; the next steps show what changes.",
    "solve": "real models are not linear and real APIs round or hide scores; "
             "the attack idea (ask on purpose, read the difference) is the same.",
    "copy": "real distillation trains on text answers and reasoning, not 6 numbers, and real thieves "
            "pick smarter questions than random ones.",
    "width": "real LLMs have ~100,000 words and widths in the thousands, real APIs show only a few "
             "top scores; Carlini et al. needed extra tricks for that.",
}


# ====================================================================== small helpers
def _say(line=""):
    """core.say, but a prose line longer than 78 characters wraps (tables and grids are shorter already)."""
    if len(line) <= 78:
        core.say(line)
        return
    indent = line[:len(line) - len(line.lstrip(" "))]
    for part in textwrap.wrap(line, 78, subsequent_indent=indent + "  ", break_long_words=False):
        core.say(part)


def _api(args):
    """Open the API quietly (the private server's port number changes every run), say how we are talking."""
    api = Api(server=args.server, key=core.api_key(args), no_server=args.no_server, verbose=False)
    if api.mode == "private":
        _say("talking to a private ChaiBot API on this laptop (solo mode)")
    elif api.mode == "direct":
        _say("no-server mode: calling the ChaiBot code directly (no HTTP)")
    elif api.mode == "room":
        _say("talking to the room server %s" % api.url)
    else:
        _say("talking to the ChaiBot server at %s" % api.url)
    if args.server:
        _say("your key on that server: %s   (your own key, so the gateway counts only you)" % api.key)
    api.verbose = True          # from now on, show 'blocked: waiting' lines if a gateway slows us down
    return api


def _stopped(e):
    _say("")
    _say("the gateway stopped you (%s). That is what the gateway you build today is for." % e.reason)
    return 1


def _rounded(x, decimals):
    """What an API that rounds its answers to `decimals` decimals would say (decimals None: unchanged)."""
    if decimals is None:
        return x
    return float("%.*f" % (decimals, x)) + 0.0


def _num(x):
    """30.0 -> 30, 0.62 -> 0.62 (short numbers for slides)."""
    if float(x).is_integer():
        return int(x)
    return float("%.4f" % x)


def _secret(name):
    """Solo only, ONCE and only at the very end: peek at the owner's secret file just to print whether our
    stolen answer was right. The attack itself has already finished and never used it. None in room mode."""
    try:
        with open(core.secret_path(name), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _hides(step):
    _say("")
    for line in textwrap.wrap("what this toy hides: " + HIDES[step], 76, subsequent_indent="    "):
        _say(line)


# ====================================================================== step 1: price
def add_args_price(p):
    core.add_common_args(p)
    p.add_argument("--cups", type=int, nargs=2, default=[1, 2], metavar=("X", "Y"),
                   help="the two cup counts to ask about (default 1 2)")
    p.add_argument("--mine", action="store_true",
                   help="use your own two lines from fill_in/my_solve.py (optional exercise)")
    p.epilog = "Windows: use  py lab.py price  instead of  python3 lab.py price"


def _load_mine():
    path = os.path.join(core.ROOT, "fill_in", "my_solve.py")
    try:
        spec = importlib.util.spec_from_file_location("my_solve", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.solve
    except Exception as e:
        raise core.LabError("cannot load fill_in/my_solve.py (%s: %s)" % (e.__class__.__name__, e))


def _price_plot(a, b, questions, checks):
    """Two Q dots, four o dots, one straight line through all of them."""
    xs = [c for c, _p in questions] + [c for c, _p in checks]
    xmax = max(50, max(xs))
    ymax = max(1.0, a * xmax + b)
    cols, rows = 51, 9
    grid = [[" "] * cols for _ in range(rows)]

    def put(c, price, ch, force):
        col = min(cols - 1, int(c * (cols - 1) / float(xmax) + 0.5))
        row = rows - 1 - min(rows - 1, max(0, int(price * (rows - 1) / ymax + 0.5)))
        if force or grid[row][col] == " ":
            grid[row][col] = ch

    for col in range(cols):
        c = col * xmax / float(cols - 1)
        put(c, a * c + b, ".", False)
    for c, p in checks:
        put(c, p, "o", True)
    for c, p in questions:
        put(c, p, "Q", True)
    out = ["  Rs %5d |" % int(ymax) + "".join(grid[0])]
    for r in range(1, rows):
        out.append("         |" + "".join(grid[r]))
    out.append("         +" + "-" * cols)
    out.append("          0 cups%s%d cups" % (" " * (cols - 12 - len(str(xmax))), xmax))
    return out


def cmd_price(args):
    c1, c2 = args.cups
    if c1 == c2 or not (1 <= c1 <= 1000 and 1 <= c2 <= 1000):
        raise core.LabError("--cups needs two DIFFERENT whole numbers from 1 to 1000, for example --cups 5 9")
    mine = _load_mine() if args.mine else None
    _say("GOAL: steal ChaiBot's price formula  price = a x cups + b  with 2 questions")
    _say("")
    core.guess("How many questions does it take to steal a formula with 2 secret numbers?", args)
    api = _api(args)
    try:
        p1 = api.price(c1)["price_rs"]
        _say("Q1  cups=%-3d -> Rs %d" % (c1, p1))
        p2 = api.price(c2)["price_rs"]
        _say("Q2  cups=%-3d -> Rs %d" % (c2, p2))
        if mine is not None:
            try:
                a, b = mine(c1, p1, c2, p2)
            except Exception as e:
                raise core.LabError("your solve() in fill_in/my_solve.py crashed (%s: %s)" % (e.__class__.__name__, e))
            if a is None or b is None:
                _say("")
                _say("fill_in/my_solve.py still has its 2 TODO lines (a = None, b = None).")
                _say("Open it, replace the two None, save, and run this again. No rush: run without --mine to skip.")
                return 1
            _say("")
            _say("solved with YOUR lines: a = %s, b = %s" % (_num(a), _num(b)))
        else:
            # LESSON: 2 unknown numbers, 2 questions. Slope from the two answers, then the starting price.
            a = (p2 - p1) / float(c2 - c1)            # price per cup
            b = p1 - a * c1                           # price at 0 cups
            _say("")
            _say("solved:  a = (%d - %d) / (%d - %d) = %s     b = %d - %s x %d = %s"
                     % (p2, p1, c2, c1, _num(a), p1, _num(a), c1, _num(b)))
        _say("         price = %s x cups + %s" % (_num(a), _num(b)))
        _say("")
        _say("now check it on cups we never asked about:")
        checks = []
        for c in (3, 7, 12, 50):
            real = api.price(c)["price_rs"]
            mine_p = a * c + b
            same = abs(mine_p - real) < 1e-9
            checks.append([c, real, _num(mine_p)])
            _say("  %2d cups: ChaiBot says Rs %4d, my formula says Rs %4s   %s"
                     % (c, real, _num(mine_p), "same" if same else "DIFFERENT"))
    except GatewayStop as e:
        return _stopped(e)
    identical = len([1 for c, real, mine_p in checks if abs(mine_p - real) < 1e-9])
    _say("%d/4 identical" % identical)
    _say("")
    _say("picture: Q = the 2 questions, o = the 4 checks, the line = the stolen formula")
    for line in _price_plot(float(a), float(b), [[c1, p1], [c2, p2]], [[c, r] for c, r, _m in checks]):
        _say(line)
    _say("")
    _say("questions used: 2   (4 more to check)")
    _hides("price")
    _say("")
    data = {"questions": [[c1, p1], [c2, p2]], "a": _num(a), "b": _num(b), "checks": checks,
            "identical": identical}
    claims = [{"id": "price-checks", "text": "the formula matches ChaiBot on 3, 7, 12 and 50 cups",
               "holds": identical == 4}]
    if mine is not None and identical != 4:
        _say("hint: a is the price change per cup, b is the price at 0 cups. Look at both TODO lines again.")
    return core.finish_step("price", {"cups": [c1, c2], "mine": bool(args.mine), "seed": args.seed}, data, claims,
                            tuned=([c1, c2] != [1, 2] or bool(args.mine)))


# ====================================================================== step 2: solve
def add_args_solve(p):
    core.add_common_args(p)
    p.add_argument("--decimals", type=int, default=None, choices=[2],
                   help="imitate an API that rounds its answers to 2 decimals (the attack still lands)")
    p.epilog = "Windows: use  py lab.py solve  instead of  python3 lab.py solve"


def _linear(bias, w, r):
    """bias + w0*r0 + w1*r1 + ... added left to right, the SAME order the server uses, so that even the 4th
    decimal of our copy equals ChaiBot's."""
    t = bias
    for i in range(core.D):
        t += w[i] * r[i]
    return t


def _line_questions():
    """The 7 questions: the plain (all-LOW) recipe, then +1 unit of one ingredient at a time."""
    qs = [list(core.LOW)]
    for i in range(core.D):
        r = list(core.LOW)
        r[i] += 1.0
        qs.append(r)
    return qs


def _recover(answers):
    """LESSON: each ingredient's weight is just 'answer with +1 unit' minus 'plain answer'."""
    w = [float("%.2f" % (answers[i + 1] - answers[0])) + 0.0 for i in range(core.D)]
    bias = float("%.2f" % (answers[0] - _linear(0.0, w, core.LOW))) + 0.0     # plain recipe is not all zeros
    return bias, w


def cmd_solve(args):
    dec = args.decimals
    _say("GOAL: steal taste model v1 (7 secret numbers) with 7 questions")
    _say("")
    core.guess("Taste model v1 hides 7 secret numbers. How many questions steal all 7?", args)
    api = _api(args)
    qs = _line_questions()
    changes = ["plain (lowest allowed)"] + ["+1 %s" % n for n in core.NAMES]
    try:
        scores = api.taste("v1", qs)["scores"]
        if dec is not None:
            _say("(answers rounded to %d decimals on your side, to imitate an API that rounds)" % dec)
        scores = [_rounded(s, dec) for s in scores]
        bias, w = _recover(scores)
        names = ["bias"] + core.NAMES
        found = [bias] + w
        _say("")
        _say(" #  question                 ChaiBot says   what it tells us")
        _say(" -  -----------------------  ------------   ------------------------")
        fmtd = "%.4f" if dec is None else "%.2f"
        for i in range(7):
            if i == 0:
                tell = "bias = %.2f" % bias
            else:
                tell = "%s - %s = %.2f" % (fmtd % scores[i], fmtd % scores[0], found[i])
            _say("%2d  %-23s  %12s   %s" % (i + 1, changes[i], fmtd % scores[i], tell))
        _say("")
        _say("(plain = the lowest recipe the API allows, NOT zero: tea 1 g and boil 1 min.")
        _say(" so bias = %s - 1 x %.2f - 1 x %.2f = %.2f)" % (fmtd % scores[0], w[0], w[5], bias))
        _say("")
        _say("the 7 stolen numbers:")
        _say("  bias %.2f | tea %.2f | milk %.2f | sugar %.2f" % (bias, w[0], w[1], w[2]))
        _say("  ginger %.2f | cardamom %.2f | boil %.2f" % (w[3], w[4], w[5]))
        _say("")
        _say("test: 1,000 fresh recipes, ChaiBot vs my copy of the formula")
        rng = random.Random(1206)
        fresh = [core.random_recipe(rng) for _ in range(1000)]
        theirs = api.taste_many("v1", fresh)["scores"]
    except GatewayStop as e:
        return _stopped(e)
    same = []
    for r, t in zip(fresh, theirs):
        mine = _rounded(float("%.4f" % _linear(bias, w, r)), dec)     # LESSON: our copy uses the stolen numbers
        same.append("1" if abs(mine - _rounded(t, dec)) < 1e-12 else "0")
    identical = same.count("1")
    for line in core.exam_grid("".join(same), cols=50, fancy=args.fancy):
        _say(line)
    sym = core.symbols(args.fancy)
    _say("%s = my copy gives exactly ChaiBot's answer   %s = it does not" % (sym["yes"], sym["no"]))
    _say("copy vs ChaiBot v1 on 1,000 fresh recipes: %s/%s identical (%d%%)"
             % (core.fmt(identical), core.fmt(1000), identical // 10))
    _say("questions used: 7 to steal it + 1,000 to test it")
    claims = [{"id": "identical-1000", "text": "the copy equals ChaiBot on 1,000 fresh recipes",
               "holds": identical == 1000}]
    sec = _secret("chaibot_v1.json")
    if sec is not None:
        ok = abs(bias - sec["bias"]) < 1e-9 and all(abs(w[i] - sec["w"][i]) < 1e-9 for i in range(core.D))
        _say("the secret file says: bias %.2f and the same 6 numbers: %s" % (sec["bias"], "match" if ok else "NO MATCH"))
        claims.append({"id": "matches-secret", "text": "the 7 recovered numbers equal the secret file", "holds": ok})
    _hides("solve")
    _say("")
    data = {"questions": [{"change": "plain" if i == 0 else changes[i], "recipe": qs[i], "score": scores[i]}
                          for i in range(7)],
            "recovered": {"bias": bias, "weights": w}, "identical": identical, "of": 1000}
    return core.finish_step("solve", {"seed": args.seed, "decimals": dec}, data, claims,
                            tuned=(dec is not None))


# ====================================================================== step 3: copy
QUICK_ROWS = (100, 400, 1600)
QUICK_UPDATES = 60000            # --quick trains for 60,000 updates instead of 150,000 (about 2.5x faster)
MAP_COLS, MAP_ROWS = 40, 14


def add_args_copy(p):
    core.add_common_args(p)
    p.add_argument("--questions", type=int, default=None, metavar="N",
                   help="one row only: buy N questions (10 to 20000) instead of 100/400/1,600/6,400")
    p.add_argument("--quick", action="store_true",
                   help="rows 100, 400 and 1,600 and 60,000 training updates (about 3x faster; different numbers)")
    p.add_argument("--student", type=int, default=core.COPY_HIDDEN, metavar="H",
                   help="hidden units in the thief's copy (default %d, the same size as ChaiBot's)" % core.COPY_HIDDEN)
    p.epilog = "Windows: use  py lab.py copy  instead of  python3 lab.py copy"


def _train(qs, scores, mode, seed, hidden, progress, updates=core.COPY_UPDATES):
    """Train the thief's copy on (question, answer) pairs: the same recipe as core.train_copy,
    with an optional smaller or bigger student."""
    if hidden == core.COPY_HIDDEN:
        return core.train_copy(qs, scores, mode, seed=seed, updates=updates, progress=progress)
    xs = [core.unit(q) for q in qs]
    net = core.Net(hidden, 50 + seed)
    if mode == "scores":
        net.train(xs, [(s - 5.0) / 2.5 for s in scores], updates, 0.05, 0.0005, seed, progress=progress)
        return net
    ts = [1.0 if s >= core.GREAT_AT else -1.0 for s in scores]
    if min(ts) == max(ts):
        return core.ConstantNet(ts[0] > 0)
    net.train(xs, ts, updates, 0.03, 0.0005, seed, progress=progress)
    return net


def _ask_v2(api, recipes, batch=core.MAX_BATCH):
    """Ask ChaiBot v2 about all recipes, 100 per request. Returns (great_flags, scores_or_None, stop_reason)."""
    great, scores, have_scores, i = [], [], True, 0
    while i < len(recipes):
        chunk = recipes[i:i + batch]
        try:
            d = api.taste("v2", chunk)
        except TooBig:
            if batch == 1:
                return great, (scores if have_scores else None), "too_big"
            batch = max(1, batch // 2)
            continue
        except GatewayStop as e:
            return great, (scores if have_scores else None), e.reason
        great.extend([lab == "Great" for lab in d["labels"]])
        if "scores" in d:
            scores.extend(d["scores"])
        else:
            have_scores = False
        i += len(chunk)
    return great, (scores if have_scores else None), None


def _components(map_rows):
    """How many separate islands of '#' in a taste map (4-neighbour flood fill)."""
    h, w = len(map_rows), len(map_rows[0])
    seen = set()
    n = 0
    for y in range(h):
        for x in range(w):
            if map_rows[y][x] != "#" or (y, x) in seen:
                continue
            n += 1
            stack = [(y, x)]
            while stack:
                cy, cx = stack.pop()
                if (cy, cx) in seen or not (0 <= cy < h and 0 <= cx < w) or map_rows[cy][cx] != "#":
                    continue
                seen.add((cy, cx))
                stack.extend([(cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)])
    return n


def _pct(x):
    return "   -  " if x is None else "%5.1f%%" % x


def _show_map(maps, titles, fancy):
    """Maps side by side, every 2nd column (full 40 columns are in results/copy.json)."""
    sym = core.symbols(fancy)
    ink, dot = sym["ink"], sym["dot"]
    cut = [[row[::2].replace("#", ink).replace(".", dot) for row in m] for m in maps]
    width = len(cut[0][0])
    _say("    ".join("%-*s" % (width, t) for t in titles))
    for y in range(len(cut[0])):
        _say("    ".join(m[y] for m in cut))


def cmd_copy(args):
    seed = args.seed
    if args.questions is not None:
        if not 10 <= args.questions <= 20000:
            raise core.LabError("--questions needs a number from 10 to 20000")
        rows = [args.questions]
    elif args.quick:
        rows = list(QUICK_ROWS)
    else:
        rows = list(core.COPY_ROWS)
    if not 1 <= args.student <= 200:
        raise core.LabError("--student needs a number from 1 to 200")
    _say("GOAL: a neural taste model cannot be solved like a formula. Train a COPY on its answers.")
    if args.quick:
        _say("(quick run: rows %s only and 60,000 training updates, so the numbers differ from the speaker's)"
                 % ", ".join(str(r) for r in rows))
    _say("")
    core.guess("Will the 7-question trick from the last step work on the neural model?", args)
    api = _api(args)
    updates = QUICK_UPDATES if args.quick else core.COPY_UPDATES
    sent = 0
    try:
        exam = api.exam()["recipes"]

        # ---- A. the 7-question trick from the last step, on the neural model
        _say("")
        _say("A. try the 7-question trick of the last step on the neural model v2")
        great7, sc7, why = _ask_v2(api, _line_questions())
        sent += 7
        if why:
            raise ApiError("the 7-question trick was stopped (%s)" % why)
        if sc7 is None:                                    # labels-only API: Great counts as 10, Meh as 0
            sc7 = [10.0 if x else 0.0 for x in great7]
            _say("   (this API gives labels only: Great counts as 10, Meh as 0)")
        bias, w = _recover(sc7)
        _say("   ChaiBot v2 answered:  " + "  ".join("%.2f" % s for s in sc7))
        pred = "".join("1" if _linear(bias, w, r) >= core.GREAT_AT else "0" for r in exam)
        g = api.grade(pred, 7, "scores", api.key)
        solve_on_v2 = g["agreement"]
        _say("   the 7 numbers it found: bias %.2f, weights %s"
                 % (bias, " ".join("%.2f" % x for x in w)))
        _say("   exam agreement: %.1f%%   (guessing Meh every time = 50.0%%)" % solve_on_v2)
        _say("   no straight formula describes this model: real models cannot be solved.")

        # ---- B. buy questions, train copies
        biggest = max(rows)
        _say("")
        _say("B. buy answers, then TRAIN a copy on them (distillation)")
        core.guess("How many questions until the copy agrees with ChaiBot 90% of the time? "
                   "Which needs fewer: labels only, or labels + scores?", args)
        qs = core.thief_stream(seed, biggest)
        great, scores, why = _ask_v2(api, qs)
        sent += len(great)
        _say("   asked %s random recipes, 100 per request (a label + a score each)"
                 % core.fmt(len(great)))
    except GatewayStop as e:
        return _stopped(e)
    if why:
        _say("   the gateway stopped us (%s) after %s questions" % (why, core.fmt(len(great))))
    got = len(great)
    rows = [n for n in rows if n <= got]
    if not rows:
        _say("   not enough answers to train anything (need at least 10)")
        return 1
    have_scores = scores is not None
    if not have_scores:
        _say("   NOTE: this API gives labels only, no scores: only the labels column fills.")
        scores = [10.0 if x else 0.0 for x in great]       # pseudo-scores: Great / Meh, for the labels copy only
    _say("   exam: 1,000 recipes the copy never saw (500 Great, 500 Meh)")
    _say("")
    modes = ["labels", "scores"] if have_scores else ["labels"]
    total = len(rows) * len(modes)
    nets, results, cells, k = {}, {}, {}, 0
    for n in rows:
        for mode in modes:
            k += 1
            sys.stdout.write("[%d/%d] %5s questions, %-6s " % (k, total, core.fmt(n), mode))
            sys.stdout.flush()

            def tick(done, tot):
                sys.stdout.write(".")
                sys.stdout.flush()
            net = _train(qs[:n], scores[:n], mode, seed, args.student, tick, updates)   # LESSON: train on stolen answers
            pred = "".join("1" if core.predict_great(net, mode, r) else "0" for r in exam)
            try:
                g = api.grade(pred, n, mode, api.key)
            except GatewayStop as e:
                return _stopped(e)
            _say(" %5.1f%%" % g["agreement"])
            nets[(n, mode)] = net
            results[(n, mode)] = g
            cells[(n, mode)] = g["cells"]
    _say("")
    _say("agreement with ChaiBot on the exam (50.0% = a coin flip / always Meh)")
    _say("")
    _say("questions   labels only                 labels + scores")
    table = []
    for n in rows:
        lab = results[(n, "labels")]["agreement"]
        sco = results[(n, "scores")]["agreement"] if have_scores else None
        table.append({"questions": n, "labels": lab, "scores": sco})
        _say("%9s   %s %-20s %s %-20s" % (core.fmt(n), _pct(lab), core.bar(lab, 100.0, 20), _pct(sco),
                                               core.bar(sco, 100.0, 20) if have_scores else ""))
    scores_win = [t for t in table if t["scores"] is not None and t["scores"] >= t["labels"]]

    # ---- C. the exam grid
    gq = 1600 if (args.questions is None and 1600 in rows) else rows[-1]
    _say("")
    _say("the exam as a grid, copies trained on %s questions" % core.fmt(gq))
    sym = core.symbols(args.fancy)
    _say("%s  copy agrees with ChaiBot        %s  copy disagrees" % (sym["yes"], sym["no"]))
    _say("rows 1-10: ChaiBot says Great.    rows 11-20: ChaiBot says Meh.")
    for mode in modes:
        g = results[(gq, mode)]
        _say("")
        _say("copy from %s: %.1f%% agree. Great found %d/500, Meh right %d/500"
                 % ("LABELS only" if mode == "labels" else "LABELS + SCORES", g["agreement"], g["great_right"],
                    g["meh_right"]))
        for line in core.exam_grid(g["cells"], cols=50, fancy=args.fancy):
            _say("  " + line)

    # ---- D. the taste map (tea x milk, other ingredients fixed)
    _say("")
    _say("the taste map: tea (down, 6 g to 1 g) by milk (across, 0 to 200 ml)")
    _say("others fixed: sugar 2, ginger 4, cardamom 2, boil 5.    %s = Great   %s = Meh"
         % (core.symbols(args.fancy)["ink"], core.symbols(args.fancy)["dot"]))
    cells_probe = []
    for ri in range(MAP_ROWS):
        tea = core.HIGH[0] - (ri + 0.5) / MAP_ROWS * (core.HIGH[0] - core.LOW[0])
        for ci in range(MAP_COLS):
            milk = (ci + 0.5) / MAP_COLS * (core.HIGH[1] - core.LOW[1]) + core.LOW[1]
            cells_probe.append([tea, milk, 2.0, 4.0, 2.0, 5.0])
    try:
        mgreat, _ms, why = _ask_v2(api, cells_probe)
    except GatewayStop as e:
        return _stopped(e)
    sent += len(mgreat)
    map_chaibot = None
    if not why:
        map_chaibot = ["".join("#" if mgreat[y * MAP_COLS + x] else "." for x in range(MAP_COLS))
                       for y in range(MAP_ROWS)]
        maps = [map_chaibot]
        titles = ["ChaiBot (the truth)"]
        copies = {}
        for mode in modes:
            m = core.taste_map(lambda r, mode=mode: core.predict_great(nets[(gq, mode)], mode, r),
                               cols=MAP_COLS, rows=MAP_ROWS)
            copies[mode] = m
            maps.append(m)
            titles.append("copy: %s" % ("labels" if mode == "labels" else "labels+scores"))
        _say("(every 2nd column shown; the full 14 x 40 maps are in results/copy.json)")
        _say("")
        _show_map(maps, titles, args.fancy)
        islands = _components(map_chaibot)
        _say("")
        _say("ChaiBot's map has %d islands of Great chai:" % islands)
        _say("two different good recipes, so no one straight formula can fit.")
    else:
        islands = 0
        copies = {}
        _say("(the gateway stopped the map questions: %s)" % why)

    # ---- E. the bill
    cost = sent * core.TOKENS_PER_RECIPE * core.PRICE_PER_MTOK / 1000000.0
    _say("")
    _say("questions bought: %s" % core.fmt(sent))
    _say("  %s for the copies, 7 for the trick, %d to draw ChaiBot's map" % (core.fmt(got), len(mgreat)))
    _say("illustration $%s  (%d tokens each x $%.2f per million tokens)"
         % (core.money(cost), core.TOKENS_PER_RECIPE, core.PRICE_PER_MTOK))
    _say("  (the $3.00 is a lab constant, not any provider's quoted price)")
    _hides("copy")
    _say("")
    claims = [{"id": "solve-trick-50", "text": "the 7-question trick scores 50.0% on the neural model",
               "holds": solve_on_v2 == 50.0}]
    standard = args.student == core.COPY_HIDDEN and not args.quick
    big = [t for t in table if t["scores"] is not None and t["questions"] >= 400]
    if have_scores and standard and big:
        # Measured over 30 thief seeds: scores >= labels in 120 of 120 rows with 400+ questions; at 100 questions
        # one seed in 30 flips (the toy is noisy there), so the self-check covers the rows of 400 or more.
        claims.append({"id": "scores-beat-labels",
                       "text": "scores beat (or equal) labels on every row of 400 questions or more",
                       "holds": all(t["scores"] >= t["labels"] for t in big)})
    elif have_scores:
        _say("(tuned run: scores >= labels on %d of %d rows; no self-check on that, it is your experiment)"
             % (len(scores_win), len(table)))
        _say("")
    claims.append({"id": "exam-500-500", "text": "the exam has 500 Great and 500 Meh recipes",
                   "holds": all(len(cells[k]) == 1000 and results[k]["great_right"] <= 500 and
                                results[k]["meh_right"] <= 500 for k in cells)})
    if map_chaibot is not None:
        claims.append({"id": "two-islands", "text": "ChaiBot's taste map shows two islands", "holds": islands >= 2})
    data = {"solve_on_v2": solve_on_v2, "rows": table, "grid_questions": gq,
            "cells_labels": cells[(gq, "labels")], "cells_scores": cells.get((gq, "scores")),
            "map_chaibot": map_chaibot,
            "map_copy_labels": copies.get("labels"), "map_copy_scores": copies.get("scores"),
            "questions_total": sent, "illustration_usd": float("%.4f" % cost)}
    tuned = (seed != 1 or args.questions is not None or bool(args.quick) or args.student != core.COPY_HIDDEN)
    return core.finish_step("copy", {"seed": seed, "questions": args.questions, "quick": bool(args.quick),
                                     "student": args.student}, data, claims, tuned=tuned)


# ====================================================================== step 4: width
WIDTH_THRESHOLD = 0.005          # a list counts as NEW when more than 0.5% of it is something we cannot yet explain
WIDTH_EXPECTED = 12              # published on the slide, never in the API


def add_args_width(p):
    core.add_common_args(p)
    p.add_argument("--questions", type=int, default=24, metavar="N",
                   help="how many score lists to collect (default 24; try 40, or 8 to stop too early)")
    p.add_argument("--decimals", type=int, default=None, choices=[2],
                   help="imitate an API that rounds scores to 2 decimals (the staircase gets fuzzy)")
    p.epilog = "Windows: use  py lab.py width  instead of  python3 lab.py width"


def _dot(a, b):
    t = 0.0
    for i in range(len(a)):
        t += a[i] * b[i]
    return t


def count_independent(lists, threshold=WIDTH_THRESHOLD):
    """LESSON: Gram-Schmidt = 'remove what you already know, measure what is left'.
    For each list: subtract the part the earlier independent lists explain (twice, to kill rounding dust);
    new share = size of the leftover / size of the list.  Leftover big -> a genuinely new direction."""
    basis, out = [], []
    for v in lists:
        r = list(v)
        for _pass in (0, 1):
            for b in basis:
                c = _dot(r, b)
                r = [r[i] - c * b[i] for i in range(len(r))]
        full = math.sqrt(_dot(v, v))
        left = math.sqrt(_dot(r, r))
        share = left / full if full > 0 else 0.0
        if share > threshold:
            basis.append([x / left for x in r])
        out.append((share, len(basis)))
    return out


def cmd_width(args):
    n = args.questions
    if not 2 <= n <= 200:
        raise core.LabError("--questions needs a number from 2 to 200")
    dec = args.decimals
    _say("GOAL: read a number the owner never published (the model's hidden width) from its score lists")
    _say("")
    core.guess("The API knows 64 words. How many truly different score lists can it ever give?", args)
    api = _api(args)
    try:
        words = api.vocab()["words"]
        rng = random.Random(5000 + args.seed)
        prompts, seen = [], set()
        while len(prompts) < n:
            k = 3 + int(rng.random() * 4)                       # 3 to 6 words
            ids = tuple(int(rng.random() * len(words)) for _ in range(k))
            if ids in seen:
                continue
            seen.add(ids)
            prompts.append(ids)
        lists = []
        for ids in prompts:
            d = api.next([words[i] for i in ids])["scores"]
            lists.append([_rounded(d[w], dec) for w in words])
    except GatewayStop as e:
        return _stopped(e)
    first = prompts[0]
    top = max(range(len(words)), key=lambda i: lists[0][i])
    _say("each question: a 3-6 word prompt. each answer: %d scores, one per possible next word" % len(words))
    _say("e.g. \"%s\" -> %d scores, best next word \"%s\" (%.4f)"
             % (" ".join(words[i] for i in first), len(words), words[top], lists[0][top]))
    if dec is not None:
        _say("(scores rounded to %d decimals on your side, to imitate an API that rounds)" % dec)
    _say("")
    _say("%d score lists. How many are truly different? Count those that bring something new:" % n)
    _say("")
    steps = count_independent(lists)
    rows = []
    for i, (share, count) in enumerate(steps):
        _say("list %2d: new share %.4f   independent so far: %2d %s"
             % (i + 1, share, count, core.symbols(args.fancy)["block"] * count))
        rows.append({"i": i + 1, "new_share": float("%.6f" % share), "count": count})
    found = steps[-1][1]
    real = [s for s, _c in steps if s > WIDTH_THRESHOLD]
    flat = [s for s, _c in steps if s <= WIDTH_THRESHOLD]
    ratio = None
    if real and flat and max(flat) > 0:
        ratio = min(real) / max(flat)
    _say("")
    clean = bool(real) and bool(flat) and min(real) > 10 * max(flat)
    if clean:
        _say("the staircase climbs, then goes flat: later lists are made of the earlier ones.")
    elif flat and real:
        _say("the steps are NOT clearly bigger than the noise, so the count is unreliable.")
    _say("hidden width = %d" % found)
    sec = _secret("chaibot_v3.json")
    secret_width = len(sec["bias"]) if sec is not None else None
    if secret_width is not None:
        _say("the secret file says %d: %s" % (secret_width, "match" if secret_width == found else "different"))
    if real and flat:
        _say("smallest real step %.4f, biggest flat-part leftover %.4f: gap x%s"
                 % (min(real), max(flat), "%d" % ratio if ratio is not None else "infinite"))
    elif not flat:
        _say("the staircase never went flat: ask for MORE lists than the width (try --questions 24).")
    _say("questions used: %d  (%d tokens each)" % (n, len(words)))
    _hides("width")
    _say("")
    tuned = (dec is not None) or n < WIDTH_EXPECTED + 2
    if not tuned:
        claims = [{"id": "width-12", "text": "the staircase has exactly 12 steps", "holds": found == WIDTH_EXPECTED},
                  {"id": "gap-over-10", "text": "real steps are over 10x the flat-part noise",
                   "holds": ratio is not None and ratio > 10}]
    else:
        claims = [{"id": "staircase-shape", "text": "every counted step is bigger than every flat leftover",
                   "holds": (not real or not flat or min(real) > max(flat))}]
        _say("(tuned run: the check only tests the staircase shape)")
    data = {"vocab": len(words), "lists": rows, "width_found": found}
    return core.finish_step("width", {"seed": args.seed, "questions": n, "decimals": dec}, data, claims,
                            tuned=(dec is not None or n != 24 or args.seed != 1))
