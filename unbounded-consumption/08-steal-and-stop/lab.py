#!/usr/bin/env python3
"""lab.py: the one command of lab 08-steal-and-stop (Breaking Models, LLM06 part 3).

    python3 lab.py check          (Windows: py lab.py check)
    python3 lab.py price
    python3 lab.py <step> --help

Python 3.9+ and nothing else: no pip install, no internet.
"""
import difflib
import importlib
import os
import sys

if sys.version_info < (3, 9):
    print("This lab needs Python 3.9 or newer (you have %d.%d)." % sys.version_info[:2])
    print("Install a newer Python from python.org, or pair up with your neighbour.")
    sys.exit(1)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _s in (sys.stdout, sys.stderr):          # a Windows console must never crash on a character
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

# (command, module, function suffix, one-line help).  A command runs  <module>.cmd_<suffix>(args)  after
# <module>.add_args_<suffix>(parser).  Modules are imported lazily, so a step that is not built yet
# prints "not built yet" and never breaks the others.
COMMANDS = [
    ("check", "chailab.check", "check", "is my laptop ready? (3 s)"),
    ("server", "chailab.server", "server", "run the live ChaiBot API (speaker; --room for the whole room)"),
    ("price", "chailab.steal", "price", "step 1: steal the 2-number price formula with 2 questions"),
    ("v1", "chailab.hands", "v1", "step 2: steal ChaiBot v1 by hand (ask, do the maths, type the numbers)"),
    ("solve", "chailab.steal", "solve", "step 2 answer key: steals v1 for you with 7 questions"),
    ("copy", "chailab.steal", "copy", "step 3: train a copy of the neural taste model from its answers"),
    ("thief", "chailab.thief", "thief", "step 3b: be the smart thief (wiggle, find the edge, race random)"),
    ("width", "chailab.steal", "width", "step 4: read a hidden number off a tiny language model"),
    ("play", "chailab.room", "play", "room game: steal from the speaker's server, get ranked"),
    ("gw", "chailab.gwsteps", "gw", "build the gateway: gw none|window|bucket|tokens|cap|breaker|pool|leakless|detect"),
    ("matrix", "chailab.gwsteps", "matrix", "finale: attack x defence matrix"),
    ("gateway", "chailab.live", "gateway", "run the real gateway in front of the live server (speaker)"),
]
BY_NAME = dict((c[0], c) for c in COMMANDS)


def module_file_exists(modname):
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.exists(os.path.join(here, *modname.split(".")) + ".py")


def usage():
    py = "py" if os.name == "nt" else "python3"
    print("ChaiLab 08-steal-and-stop")
    print("")
    print("usage:  %s lab.py <command> [options]      (every command has --help)" % py)
    print("")
    for name, mod, _fn, text in COMMANDS:
        note = "" if module_file_exists(mod) else "   [not built yet]"
        print("  %-8s %s%s" % (name, text, note))
    print("")
    print("start here:  %s lab.py check" % py)


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        usage()
        return 0
    name = argv[0]
    if name not in BY_NAME:
        print("unknown command: %s" % name)
        close = difflib.get_close_matches(name, list(BY_NAME), n=1)
        if close:
            print("did you mean: %s ?" % close[0])
        print("run  lab.py --help  to see the commands")
        return 2
    _n, modname, fn, text = BY_NAME[name]
    try:
        mod = importlib.import_module(modname)
    except ImportError as e:
        if getattr(e, "name", None) == modname:
            print("this step is not built yet (%s)" % modname)
            return 3
        raise
    cmd = getattr(mod, "cmd_" + fn, None)
    if cmd is None:
        print("this step is not built yet (%s.cmd_%s)" % (modname, fn))
        return 3
    import argparse
    parser = argparse.ArgumentParser(prog="lab.py " + name, description=text)
    add = getattr(mod, "add_args_" + fn, None)
    if add is not None:
        add(parser)
    args = parser.parse_args(argv[1:])
    from chailab import core
    try:
        return cmd(args) or 0
    except KeyboardInterrupt:
        print("")
        print("stopped (Ctrl-C)")
        return 130
    except core.LabError as e:
        print("")
        print("problem: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
