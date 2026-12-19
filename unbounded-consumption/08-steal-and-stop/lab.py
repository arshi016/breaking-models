#!/usr/bin/env python3
"""lab.py: the one command of the lab.   python3 lab.py <command>      (Windows: py lab.py <command>)

    shop/    ChaiBot: the secret models, and the API that answers questions
    thief/   the attacks: steal v1 by hand, then be the smart thief on v2
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common                                                         # noqa: E402

# command -> (file, what it does)
COMMANDS = {
    "v1":    ("thief.v1_by_hand",       "steal ChaiBot v1 by hand (ask, do the maths, type the numbers)"),
    "thief": ("thief.v2_smart_thieves", "be the smart thief: wiggle, find the edge, race random"),
}


def usage():
    print("usage:  %s lab.py <command>\n" % common.PY)
    for name, (_module, text) in COMMANDS.items():
        print("  %-7s %s" % (name, text))
    print("\nstart here:  %s lab.py v1" % common.PY)


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        usage()
        return 0 if not argv or argv[0] in ("-h", "--help", "help") else 2
    name = argv[0]
    module, text = COMMANDS[name]
    parser = argparse.ArgumentParser(prog="lab.py " + name, description=text)
    if name == "thief":
        parser.add_argument("--round", type=int, choices=(1, 2, 3), help="start at this round")
    args = parser.parse_args(argv[1:])
    run = __import__(module, fromlist=["run"]).run
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\nstopped (Ctrl-C)")
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
