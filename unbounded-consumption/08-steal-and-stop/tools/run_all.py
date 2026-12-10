#!/usr/bin/env python3
"""run_all.py: the speaker's pre-flight. Runs EVERY solo step with EVERY Python it can find.

    python3 tools/run_all.py              (Windows: py tools/run_all.py)

What it does
  1. Finds interpreters: /usr/bin/python3, python3.12, python3.13, python3
     (on Windows: py -3.9, py -3.12, py -3.13, py -3.14, py -3.15, python).
  2. For each interpreter it makes a CLEAN copy of this folder in a temp directory (empty results/,
     only the shipped copy cache, which tools/make_cache.py --verify proves equal to a fresh run) and
     runs, one after another:
       check, price, solve, copy, width, gw <every preset>, gw burst, gw race, gw strip, play, matrix
     all in solo mode (each step starts its own private server on 127.0.0.1).
  3. Prints a fingerprint table (one row per step, one column per interpreter) and a runtime table.
  4. Writes run_output.txt from the NEWEST Python (the exact text each command printed) and copies
     that run's results/*.json into this folder's results/ so slides can draw from real data.
  5. Exits 0 only if every step passed, every SELF-CHECK is OK, and every interpreter printed the
     same fingerprint for every step. Otherwise it exits 1 (do not use the numbers on slides).

It never pushes or publishes anything and touches nothing outside this folder (and a temp dir).
Standard library only. Runs on Python 3.9+.
"""
import argparse
import difflib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.dirname(HERE)
IS_WINDOWS = os.name == "nt"

GW_PRESETS = ["none", "window", "bucket", "tokens", "cap", "breaker", "pool", "leakless", "detect"]

# (label, arguments after lab.py, results file written by that step)
STEPS = (
    [("check", ["check"], "check.json"),
     ("price", ["price"], "price.json"),
     ("solve", ["solve"], "solve.json"),
     ("copy", ["copy"], "copy.json"),
     ("width", ["width"], "width.json")]
    + [("gw " + p, ["gw", p], "gw-%s.json" % p) for p in GW_PRESETS]
    + [("gw burst", ["gw", "burst"], "gw-burst.json"),
       ("gw race", ["gw", "race"], "gw-race.json"),
       ("gw strip", ["gw", "strip"], "gw-strip.json"),
       ("play", ["play"], "play.json"),
       ("matrix", ["matrix"], "matrix.json")]
)

FP_RE = re.compile(r"\bfingerprint:\s+([0-9a-f]{4})\b")
SELF_RE = re.compile(r"^SELF-CHECK:\s*(\S+)", re.M)


# ------------------------------------------------------------------ interpreters
def candidate_commands():
    if IS_WINDOWS:
        return [["py", "-3.9"], ["py", "-3.12"], ["py", "-3.13"], ["py", "-3.14"],
                ["py", "-3.15"], ["python"]]
    out = []
    for name in ("/usr/bin/python3", "python3.12", "python3.13", "python3"):
        path = name if os.path.isabs(name) else shutil.which(name)
        if path and os.path.exists(path):
            out.append([path])
    return out


def probe(cmd):
    """Return (version_tuple, real_executable) for an interpreter command, or None."""
    code = "import sys;print(sys.executable);print('%d.%d.%d' % sys.version_info[:3])"
    try:
        r = subprocess.run(cmd + ["-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=30, universal_newlines=True)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or len(lines) < 2:
        return None
    try:
        ver = tuple(int(x) for x in lines[1].split("."))
    except ValueError:
        return None
    return ver, os.path.realpath(lines[0])


def find_interpreters(extra):
    found = []
    seen = set()
    cmds = [[e] for e in extra] if extra else candidate_commands()
    for cmd in cmds:
        info = probe(cmd)
        if info is None:
            print("  skip %-22s (not found)" % " ".join(cmd))
            continue
        ver, real = info
        if ver < (3, 9):
            print("  skip %-22s (Python %d.%d.%d is older than 3.9)" % ((" ".join(cmd),) + ver))
            continue
        key = (real, ver)
        if key in seen:
            continue
        seen.add(key)
        found.append({"cmd": cmd, "version": ver, "real": real,
                      "name": "%d.%d.%d" % ver})
    found.sort(key=lambda d: d["version"])
    return found


# ------------------------------------------------------------------ running
def local_server_running():
    """True if something already answers on the lab's default port (then 'solo' would not be solo)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        opener.open("http://127.0.0.1:8606/health", timeout=0.5).read()
        return True
    except Exception:
        return False


def clean_copy(src, dest):
    """Copy the folder without results/, caches, earlier output. src is a frozen snapshot, so every
    interpreter runs byte-identical code even if someone edits the lab while this script runs."""
    ignore = shutil.ignore_patterns("results", "__pycache__", "*.pyc", "run_output.txt",
                                    "*.zip", ".DS_Store")
    shutil.copytree(src, dest, ignore=ignore)
    os.makedirs(os.path.join(dest, "results"))


def run_step(interp, lab_copy, args, timeout):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = interp["cmd"] + ["lab.py"] + args
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=lab_copy, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, env=env)
        raw, code = r.stdout, r.returncode
    except subprocess.TimeoutExpired as e:
        raw, code = (e.stdout or b"") + b"\n[run_all: TIMEOUT]\n", 124
    elapsed = time.time() - t0
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n")
    return {"code": code, "text": text, "elapsed": elapsed,
            "ascii": all(ord(ch) < 128 for ch in text)}


def run_interpreter(interp, timeout, steps, snapshot):
    tmp = tempfile.mkdtemp(prefix="chailab-run-")
    lab_copy = os.path.join(tmp, "08-steal-and-stop")
    clean_copy(snapshot, lab_copy)
    results = {}
    t0 = time.time()
    print("\n=== Python %s  (%s) ===" % (interp["name"], interp["real"]))
    for label, args, _jf in steps:
        r = run_step(interp, lab_copy, args, timeout)
        fp = FP_RE.findall(r["text"])
        sc = SELF_RE.findall(r["text"])
        r["fp"] = fp[-1] if fp else None
        r["selfcheck"] = sc[-1] if sc else None
        results[label] = r
        flag = "ok" if (r["code"] == 0 and r["fp"] and r["selfcheck"] in (None, "OK")) else "PROBLEM"
        print("  %-12s %6.1f s   exit %-3d fp %-5s self-check %-6s %s"
              % (label, r["elapsed"], r["code"], r["fp"] or "-", r["selfcheck"] or "-", flag))
        sys.stdout.flush()
    total = time.time() - t0
    print("  total %.1f s" % total)
    return {"results": results, "total": total, "tmp": tmp, "lab": lab_copy}


# ------------------------------------------------------------------ reporting
def mask(line):
    """Hide the parts of a line that legitimately differ between runs (timing, ports)."""
    line = re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:PORT", line)
    line = re.sub(r"\d+(\.\d+)?\s*(s|sec|seconds|ms)\b", "N s", line)
    line = re.sub(r"\d[\d,]*\s+updates/s", "N updates/s", line)
    line = re.sub(r"\b3\.\d+\.\d+\b", "3.x.y", line)
    line = re.sub(r"about \d+ s\b", "about N s", line)
    line = re.sub(r"answered [\d.]+", "answered X", line)
    line = re.sub(r"\s+", " ", line).strip()
    return line


def table(rows, header):
    widths = [len(h) for h in header]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    fmt = "  ".join("%%-%ds" % w for w in widths)
    out = [fmt % tuple(header), fmt % tuple("-" * w for w in widths)]
    for row in rows:
        out.append(fmt % tuple(row))
    return out


def analyse(runs, interps, steps):
    """Return (problems, fingerprint_table_lines, runtime_table_lines, notes)."""
    problems, notes = [], []
    names = [i["name"] for i in interps]
    fp_rows, same_all = [], True
    for label, _a, _j in steps:
        row = [label]
        fps = []
        for n in names:
            r = runs[n]["results"][label]
            if r["code"] != 0:
                cell = "EXIT%d" % r["code"]
                problems.append("%s on Python %s: exit code %d" % (label, n, r["code"]))
            elif r["fp"] is None:
                cell = "none"
                problems.append("%s on Python %s: no fingerprint line printed" % (label, n))
            else:
                cell = r["fp"]
            if r["selfcheck"] not in (None, "OK"):
                problems.append("%s on Python %s: SELF-CHECK %s" % (label, n, r["selfcheck"]))
                cell += "!"
            if not r["ascii"]:
                notes.append("%s on Python %s printed non-ASCII characters" % (label, n))
            fps.append(cell)
            row.append(cell)
        same = len(set(fps)) == 1 and fps[0] not in ("none",) and not fps[0].startswith("EXIT")
        if len(set(fps)) > 1:
            problems.append("%s: fingerprints differ across Pythons: %s" % (label, " ".join(fps)))
        row.append("same" if same else "DIFFERENT")
        same_all = same_all and same
        fp_rows.append(row)
    fp_lines = table(fp_rows, ["step"] + ["py " + n for n in names] + ["all equal?"])
    rt_rows = []
    for label, _a, _j in steps:
        rt_rows.append([label] + ["%.1f s" % runs[n]["results"][label]["elapsed"] for n in names])
    rt_rows.append(["TOTAL"] + ["%.1f s" % runs[n]["total"] for n in names])
    rt_lines = table(rt_rows, ["step"] + ["py " + n for n in names])
    # informational: is the printed TEXT the same everywhere (after masking timings)?
    base = names[-1]
    diff_lines = []
    for label, _a, _j in steps:
        a = [mask(x) for x in runs[base]["results"][label]["text"].splitlines()]
        for n in names[:-1]:
            b = [mask(x) for x in runs[n]["results"][label]["text"].splitlines()]
            d = [x for x in difflib.unified_diff(b, a, lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
            if d:
                diff_lines.append("  %-12s Python %s vs %s: %d line(s) differ, e.g. %s"
                                  % (label, n, base, len(d), d[0].strip()[:60]))
    if diff_lines:
        notes.append("printed text differs after masking timings and ports (fingerprints cover the data):")
        notes.extend(diff_lines)
    return problems, fp_lines, rt_lines, notes


def display_cmd(args):
    return "python3 lab.py " + " ".join(args)


def write_run_output(path, newest, run, steps, interps, problems, fp_lines, rt_lines, notes):
    out = []
    out.append("# run_output.txt  (real output; written by tools/run_all.py; nothing here is edited by hand)")
    out.append("# Text below: Python %s on %s %s. Windows: type  py lab.py ...  instead of  python3 lab.py ..."
               % (newest["name"], platform.system(), platform.release()))
    out.append("# Interpreters compared: %s" % ", ".join(i["name"] for i in interps))
    out.append("# STATUS: %s" % ("OK (all steps passed, self-checks OK, fingerprints equal on every Python)"
                                 if not problems else "PROBLEMS, do not put these numbers on slides (list at the end)"))
    out.append("# Every run started from a clean copy of the folder: empty results/, the shipped copy cache only.")
    out.append("# 'private server on 127.0.0.1:PORT' ports and the times in seconds differ from run to run;")
    out.append("# the fingerprints and the numbers do not.")
    for label, args, _jf in steps:
        r = run["results"][label]
        out.append("")
        out.append("=" * 78)
        out.append("$ " + display_cmd(args))
        out.append("=" * 78)
        out.append(r["text"].rstrip("\n"))
    out.append("")
    out.append("=" * 78)
    out.append("FINGERPRINTS per step and Python (same everywhere = same numbers on every laptop)")
    out.append("=" * 78)
    out.extend(fp_lines)
    out.append("")
    out.append("=" * 78)
    out.append("RUNTIMES on this machine (empty results/, one step after another)")
    out.append("=" * 78)
    out.extend(rt_lines)
    if notes:
        out.append("")
        out.append("NOTES")
        out.extend("  " + n if not n.startswith("  ") else n for n in notes)
    if problems:
        out.append("")
        out.append("PROBLEMS")
        out.extend("  " + p for p in problems)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def copy_results_back(run, steps):
    dest = os.path.join(LAB_DIR, "results")
    os.makedirs(dest, exist_ok=True)
    src = os.path.join(run["lab"], "results")
    n = 0
    for name in sorted(os.listdir(src)):
        if name.endswith(".json"):
            shutil.copyfile(os.path.join(src, name), os.path.join(dest, name))
            n += 1
    return n


# ------------------------------------------------------------------ main
def main(argv):
    ap = argparse.ArgumentParser(description="Run every solo step with every Python found; "
                                 "write run_output.txt and a fingerprint table.")
    ap.add_argument("--python", action="append", default=[], metavar="CMD",
                    help="use this interpreter instead of auto-detecting (repeatable)")
    ap.add_argument("--only", default=None, metavar="STEP[,STEP]",
                    help="run only these steps, e.g. 'check,price' (run_output.txt then is partial)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds allowed per step (default 900)")
    ap.add_argument("--no-write", action="store_true",
                    help="do not write run_output.txt or copy results/*.json (dry run)")
    ap.add_argument("--allow-local-server", action="store_true",
                    help="run even if something already listens on 127.0.0.1:8606")
    ap.add_argument("--keep", action="store_true", help="keep the temp copies (debugging)")
    args = ap.parse_args(argv)

    steps = STEPS
    partial = False
    if args.only:
        want = [w.strip() for w in args.only.split(",") if w.strip()]
        steps = [s for s in STEPS if s[0] in want]
        missing = [w for w in want if w not in [s[0] for s in STEPS]]
        if missing:
            print("unknown step(s): %s   known: %s" % (", ".join(missing), ", ".join(s[0] for s in STEPS)))
            return 2
        partial = True

    print("run_all: lab folder %s" % LAB_DIR)
    if local_server_running() and not args.allow_local_server:
        print("A server already answers on 127.0.0.1:8606, so the steps would not run solo.")
        print("Stop it (Ctrl-C in its terminal) or pass --allow-local-server.")
        return 2
    print("looking for Pythons:")
    interps = find_interpreters(args.python)
    if not interps:
        print("no usable Python 3.9+ found")
        return 2
    print("using: %s" % ", ".join("%s" % i["name"] for i in interps))

    runs = {}
    t_all = time.time()
    snap_root = tempfile.mkdtemp(prefix="chailab-snap-")
    snapshot = os.path.join(snap_root, "08-steal-and-stop")
    clean_copy(LAB_DIR, snapshot)
    try:
        for it in interps:
            runs[it["name"]] = run_interpreter(it, args.timeout, steps, snapshot)
    except KeyboardInterrupt:
        print("\nstopped (Ctrl-C)")
        return 130

    problems, fp_lines, rt_lines, notes = analyse(runs, interps, steps)
    print("\nFINGERPRINTS")
    print("\n".join(fp_lines))
    print("\nRUNTIMES")
    print("\n".join(rt_lines))
    for n in notes:
        print(("NOTE: " + n) if not n.startswith("  ") else n)

    newest = interps[-1]
    if not args.no_write:
        if partial:
            print("\n(--only given: run_output.txt and results/ are NOT written)")
        else:
            out_path = os.path.join(LAB_DIR, "run_output.txt")
            write_run_output(out_path, newest, runs[newest["name"]], steps, interps,
                             problems, fp_lines, rt_lines, notes)
            count = copy_results_back(runs[newest["name"]], steps)
            print("\nwrote %s (from Python %s) and %d results/*.json" % (out_path, newest["name"], count))

    shutil.rmtree(snap_root, ignore_errors=True)
    if not args.keep:
        for r in runs.values():
            shutil.rmtree(r["tmp"], ignore_errors=True)
    else:
        for r in runs.values():
            print("kept %s" % r["tmp"])

    print("\ntotal %.0f s" % (time.time() - t_all))
    if problems:
        print("\nPROBLEMS (%d):" % len(problems))
        for p in problems:
            print("  - " + p)
        return 1
    print("\nALL GOOD: every step passed on %d Python(s), fingerprints equal everywhere." % len(interps))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
