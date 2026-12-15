"""v0_price.py: `python3 lab.py price`. Steal the price formula  price = a x cups + b  with 2 questions."""
import common
from thief.ask_api import Api

HIDES = "a real model has billions of numbers, not 2; the next steps show what changes."


def short(x):
    """30.0 -> 30, 0.62 -> 0.62"""
    return int(x) if float(x).is_integer() else float("%.4f" % x)


def run(args):
    common.say("GOAL: steal ChaiBot's price formula  price = a x cups + b  with 2 questions")
    common.say("")
    common.guess("How many questions does it take to steal a formula with 2 secret numbers?", args)
    api = Api()

    p1 = api.price(1)["price_rs"]
    common.say("Q1  cups=1   -> Rs %d" % p1)
    p2 = api.price(2)["price_rs"]
    common.say("Q2  cups=2   -> Rs %d" % p2)

    # THE LESSON: 2 unknown numbers, 2 questions.
    a = (p2 - p1) / 1.0              # how much one more cup adds
    b = p1 - a * 1                   # the price at 0 cups
    common.say("")
    common.say("solved:  a = (%d - %d) / (2 - 1) = %s     b = %d - %s x 1 = %s" % (p2, p1, short(a), p1, short(a), short(b)))
    common.say("         price = %s x cups + %s" % (short(a), short(b)))
    common.say("")
    common.say("now check it on cups we never asked about:")
    checks = []
    for cups in (3, 7, 12, 50):
        real = api.price(cups)["price_rs"]
        mine = a * cups + b
        checks.append([cups, real, short(mine)])
        common.say("  %2d cups: ChaiBot says Rs %4d, my formula says Rs %4s   %s"
                 % (cups, real, short(mine), "same" if mine == real else "DIFFERENT"))
    api.close()
    same = sum(1 for _c, real, mine in checks if mine == real)
    common.say("%d/4 identical" % same)
    common.say("")
    common.say("picture: Q = the 2 questions, o = the 4 checks, the line = the stolen formula")
    for line in picture(a, b, [[1, p1], [2, p2]], [[c, r] for c, r, _m in checks]):
        common.say(line)
    common.say("")
    common.say("questions used: 2   (4 more to check)")
    common.hides(HIDES)
    return 0


def picture(a, b, questions, checks):
    """A 51 x 9 text chart: the stolen line, the 2 questions (Q) and the 4 checks (o)."""
    xmax = 50
    ymax = a * xmax + b
    cols, rows = 51, 9
    grid = [[" "] * cols for _ in range(rows)]

    def put(cups, price, ch, force):
        col = min(cols - 1, int(cups * (cols - 1) / float(xmax) + 0.5))
        row = rows - 1 - min(rows - 1, max(0, int(price * (rows - 1) / ymax + 0.5)))
        if force or grid[row][col] == " ":
            grid[row][col] = ch

    for col in range(cols):
        cups = col * xmax / float(cols - 1)
        put(cups, a * cups + b, ".", False)
    for cups, price in checks:
        put(cups, price, "o", True)
    for cups, price in questions:
        put(cups, price, "Q", True)
    out = ["  Rs %5d |" % int(ymax) + "".join(grid[0])]
    for r in range(1, rows):
        out.append("         |" + "".join(grid[r]))
    out.append("         +" + "-" * cols)
    out.append("          0 cups%s%d cups" % (" " * (cols - 12 - len(str(xmax))), xmax))
    return out
