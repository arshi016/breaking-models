"""v0_price.py: `python3 lab.py price`

ChaiBot's secret price formula is:   price = price_per_cup x cups + base_price
Two secret numbers, so two questions are enough to steal it.
"""
import common
from thief.ask_api import Api

WHAT_THE_TOY_HIDES = "a real model has billions of numbers, not 2; the next steps show what changes."


def run(args):
    common.say("GOAL: steal ChaiBot's price formula  price = a x cups + b  with 2 questions")
    common.say("")
    common.guess("How many questions does it take to steal a formula with 2 secret numbers?", args)
    shop = Api()

    # ---- Ask 2 questions
    price_of_1_cup = shop.price(1)["price_rs"]
    common.say("Q1  cups=1   -> Rs %d" % price_of_1_cup)
    price_of_2_cups = shop.price(2)["price_rs"]
    common.say("Q2  cups=2   -> Rs %d" % price_of_2_cups)

    # ---- Solve for the 2 secret numbers
    price_per_cup = price_of_2_cups - price_of_1_cup      # one more cup adds this much   (a)
    base_price = price_of_1_cup - price_per_cup           # the price of 0 cups           (b)
    common.say("")
    common.say("solved:  a = (%d - %d) / (2 - 1) = %d     b = %d - %d x 1 = %d"
               % (price_of_2_cups, price_of_1_cup, price_per_cup, price_of_1_cup, price_per_cup, base_price))
    common.say("         price = %d x cups + %d" % (price_per_cup, base_price))

    # ---- Check the stolen formula on cups we never asked about
    common.say("")
    common.say("now check it on cups we never asked about:")
    checks = []
    for cups in [3, 7, 12, 50]:
        real_price = shop.price(cups)["price_rs"]
        my_price = price_per_cup * cups + base_price
        if my_price == real_price:
            verdict = "same"
        else:
            verdict = "DIFFERENT"
        common.say("  %2d cups: ChaiBot says Rs %4d, my formula says Rs %4d   %s" % (cups, real_price, my_price, verdict))
        checks.append((cups, real_price, my_price))
    shop.close()

    how_many_same = 0
    for cups, real_price, my_price in checks:
        if my_price == real_price:
            how_many_same += 1
    common.say("%d/4 identical" % how_many_same)

    # ---- Draw it
    common.say("")
    common.say("picture: Q = the 2 questions, o = the 4 checks, the line = the stolen formula")
    questions = [(1, price_of_1_cup), (2, price_of_2_cups)]
    check_points = [(cups, real_price) for cups, real_price, my_price in checks]
    for line in draw_chart(price_per_cup, base_price, questions, check_points):
        common.say(line)
    common.say("")
    common.say("questions used: 2   (4 more to check)")
    common.hides(WHAT_THE_TOY_HIDES)
    return 0


def draw_chart(price_per_cup, base_price, questions, check_points):
    """A text chart, 51 columns x 9 rows: cups across (0 to 50), price up.
    '.' = the stolen line,  'Q' = a question we asked,  'o' = a check."""
    max_cups = 50
    max_price = price_per_cup * max_cups + base_price
    columns, rows = 51, 9
    grid = [[" "] * columns for _ in range(rows)]

    def put(cups, price, mark, overwrite):
        column = min(columns - 1, int(cups * (columns - 1) / max_cups + 0.5))
        height = min(rows - 1, max(0, int(price * (rows - 1) / max_price + 0.5)))
        row = rows - 1 - height                      # row 0 is the top of the chart
        if overwrite or grid[row][column] == " ":
            grid[row][column] = mark

    for column in range(columns):                    # the line first ...
        cups = column * max_cups / (columns - 1)
        put(cups, price_per_cup * cups + base_price, ".", overwrite=False)
    for cups, price in check_points:                 # ... then the checks and questions on top
        put(cups, price, "o", overwrite=True)
    for cups, price in questions:
        put(cups, price, "Q", overwrite=True)

    lines = ["  Rs %5d |" % max_price + "".join(grid[0])]
    for row in grid[1:]:
        lines.append("         |" + "".join(row))
    lines.append("         +" + "-" * columns)
    lines.append("          0 cups" + " " * (columns - 14) + "%d cups" % max_cups)
    return lines
