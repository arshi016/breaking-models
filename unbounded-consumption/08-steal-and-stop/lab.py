#!/usr/bin/env python3
"""lab.py: the one command of the lab.   python3 lab.py <command>      (Windows: py lab.py <command>)

    shop/    ChaiBot: the secret models and the API that answers questions
    thief/   the attacks: price, v1, solve, copy, thief, width
    guard/   the gateway that stops the thief: gw <step>, matrix
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chai                                                         # noqa: E402

GW_STEPS = ["none", "window", "bucket", "tokens", "cap", "breaker", "pool", "leakless", "detect"]

# command -> (file, function, what it does)
COMMANDS = {
    "check":  ("check",              "run",        "is my laptop ready? (1 s)"),
    "price":  ("thief.price",        "run",        "steal the 2-number price formula with 2 questions"),
    "v1":     ("thief.v1",           "run",        "steal ChaiBot v1 by hand (ask, do the maths, type the numbers)"),
    "solve":  ("thief.solve",        "run",        "answer key for v1: steals all 7 numbers with 7 questions"),
    "copy":   ("thief.copy",         "run",        "train a copy of the neural taste model from its answers"),
    "thief":  ("thief.smart_thief",  "run",        "be the smart thief: wiggle, find the edge, race random"),
    "width":  ("thief.width",        "run",        "read a hidden number off a tiny language model"),
    "gw":     ("guard.steps",        "run_gw",     "build the gateway, one step at a time: gw " + "|".join(GW_STEPS)),
    "matrix": ("guard.steps",        "run_matrix", "finale: every attack against every control"),
}


def usage():
    print("usage:  %s lab.py <command>\n" % chai.PY)
    for name, (_file, _fn, text) in COMMANDS.items():
        print("  %-7s %s" % (name, text))
    print("\nstart here:  %s lab.py check" % chai.PY)


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        usage()
        return 0 if not argv or argv[0] in ("-h", "--help", "help") else 2
    name = argv[0]
    module, function, text = COMMANDS[name]
    parser = argparse.ArgumentParser(prog="lab.py " + name, description=text)
    parser.add_argument("--yes", action="store_true", help="do not pause at the GUESS FIRST question")
    if name == "gw":
        parser.add_argument("step", choices=GW_STEPS)
    if name == "copy":
        parser.add_argument("--quick", action="store_true", help="fewer rows, shorter training (slow laptops)")
    if name == "thief":
        parser.add_argument("--round", type=int, choices=(1, 2, 3), help="start at this round")
    args = parser.parse_args(argv[1:])
    run = getattr(__import__(module, fromlist=[function]), function)
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\nstopped (Ctrl-C)")
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
