"""my_solve.py: the OPTIONAL coder exercise for step 1 (2 lines to fill in).  Nobody has to do this.

ChaiBot's price formula is   price = a * cups + b      (two secret numbers: a and b)
You can ask the live API two questions:   "1 cup costs p1"  and  "2 cups cost p2"   (any two different cups).

Fill in the two lines marked TODO, save the file, then run:

    python3 lab.py price --mine          (Windows: py lab.py price --mine)

Hint for TODO 1: going from c1 cups to c2 cups changed the price from p1 to p2.  How much is that per cup?
Hint for TODO 2: at c1 cups the price is p1 = a * c1 + b.  Solve that for b.
"""


def solve(c1, p1, c2, p2):
    """c1, c2: the two cup counts you asked.  p1, p2: the prices the API answered.  Return (a, b)."""
    a = None    # TODO 1: replace None with the price per cup:  (p2 - p1) / (c2 - c1)
    b = None    # TODO 2: replace None with the starting price: p1 - a * c1
    return a, b
