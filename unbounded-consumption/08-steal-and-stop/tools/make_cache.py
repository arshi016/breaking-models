#!/usr/bin/env python3
"""make_cache.py: train every copy the gateway scoreboards show, and save the results.

  python3 tools/make_cache.py            write chailab/copy_cache_shipped.json   (about 3 to 6 minutes)
  python3 tools/make_cache.py --verify   recompute everything, compare with the shipped file, change nothing

Why this file exists. Every gateway step shows "how good is the thief's copy". That number comes from REAL
trainings (core.copy_range: 5 networks per number, we print the median). One scoreboard needs up to 10
trainings, the matrix about 60, so a cold laptop would wait 1 to 2 minutes. The trainings are deterministic
(the same bytes on every laptop and every Python), so we run them once, here, with the SAME code the steps
use, and ship the answers. Delete chailab/copy_cache_shipped.json and every number is simply recomputed
(slower, identical). `--verify` proves the shipped file still equals a fresh run.

(Windows: py tools/make_cache.py)  Standard library only. Never pushes or publishes anything.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.dirname(HERE)
SHIPPED = os.path.join(LAB_DIR, "chailab", "copy_cache_shipped.json")
PRESETS = ["none", "window", "bucket", "tokens", "cap", "breaker", "pool", "leakless", "detect"]


def fresh_copy(dest):
    ignore = shutil.ignore_patterns("results", "__pycache__", "*.pyc", "run_output.txt", "*.zip",
                                    "copy_cache_shipped.json", ".DS_Store")
    shutil.copytree(LAB_DIR, dest, ignore=ignore)
    os.makedirs(os.path.join(dest, "results"))


def main(argv):
    ap = argparse.ArgumentParser(description="Train the copies the gateway scoreboards show; ship the results.")
    ap.add_argument("--verify", action="store_true", help="recompute and compare; write nothing")
    args = ap.parse_args(argv)
    tmp = tempfile.mkdtemp(prefix="chailab-cache-")
    lab = os.path.join(tmp, "08-steal-and-stop")
    try:
        fresh_copy(lab)
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        t0 = time.time()
        for step in PRESETS + ["matrix"]:
            cmd = [sys.executable, "lab.py"] + (["gw", step] if step != "matrix" else ["matrix"]) + ["--yes"]
            r = subprocess.run(cmd, cwd=lab, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
            ok = r.returncode == 0
            print("  %-9s %5.0f s   %s" % (step, time.time() - t0, "ok" if ok else "FAILED"))
            sys.stdout.flush()
            if not ok:
                print(r.stdout.decode("utf-8", "replace")[-1500:])
                return 1
        with open(os.path.join(lab, "results", "copy_cache.json"), "r", encoding="utf-8") as f:
            fresh = json.load(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("trained %d copies" % len(fresh))
    if args.verify:
        try:
            with open(SHIPPED, "r", encoding="utf-8") as f:
                shipped = json.load(f)
        except (OSError, ValueError):
            print("no shipped file to compare with")
            return 1
        bad = [k for k in sorted(set(fresh) | set(shipped)) if fresh.get(k) != shipped.get(k)]
        if bad:
            print("DIFFERENT in %d keys, for example %s: shipped %s, fresh %s"
                  % (len(bad), bad[0], shipped.get(bad[0]), fresh.get(bad[0])))
            return 1
        print("VERIFIED: the shipped file equals a fresh run (%d copies) on Python %s"
              % (len(fresh), sys.version.split()[0]))
        return 0
    with open(SHIPPED, "w", encoding="utf-8", newline="\n") as f:
        json.dump(fresh, f, sort_keys=True, indent=0)
        f.write("\n")
    print("wrote %s" % SHIPPED)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
