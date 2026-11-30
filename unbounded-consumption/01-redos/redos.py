"""Lab 01 · A safety filter that freezes its own server (ReDoS).

Runs on your laptop only. Python's `re` backtracks, like the JavaScript engines in Chrome and Firefox.

    python3 redos.py              # the demo: each extra letter doubles the time
    python3 redos.py "your text"  # time any text against both regexes
"""
import re
import sys
import time

BAD = re.compile(r"^(\w+\s?)*$")   # the intern's filter: words, optional spaces
GOOD = re.compile(r"^(\w\s?)*$")   # the fix: same matches, reads each character once
LIMIT = 5.0                        # stop once one check takes longer than this (seconds)


def timed(rx, text):
    start = time.perf_counter()
    ok = rx.match(text) is not None
    return ok, time.perf_counter() - start


def row(label, text):
    ok_bad, t_bad = timed(BAD, text)
    ok_good, t_good = timed(GOOD, text)
    same = "yes" if ok_bad == ok_good else "NO"
    print(f"  {label:<18} {t_bad:>10.3f} s {t_good * 1000:>10.3f} ms   {same}")
    return t_bad


def main():
    print(f"  {'Text':<18} {'Old regex':>12} {'Fixed regex':>13}   Same answer?")
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
        print("  (Long runs of letters can take minutes. Ctrl+C stops it.)")
        row(text if len(text) <= 18 else text[:15] + "...", text)
        return
    for n in range(16, 31):
        if row(f"{n} × a + !", "a" * n + "!") > LIMIT:
            print(f"\n  Stopped: one check took over {LIMIT:.0f} s. Each extra letter doubles it.")
            break
    print("\n  A normal sentence is instant for both:")
    row("hello chai lover", "hello chai lover")


if __name__ == "__main__":
    main()
