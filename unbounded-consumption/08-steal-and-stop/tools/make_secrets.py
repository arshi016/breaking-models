#!/usr/bin/env python3
"""Regenerate secret/chaibot_v1.json, chaibot_v2.json, chaibot_v3.json, bit for bit.

  python3 tools/make_secrets.py            write the three files (about 3 s)
  python3 tools/make_secrets.py --check    rebuild in memory and compare with the files on disk

Attendees never need this: the files ship with the lab.  It exists so anyone can see that the
secret numbers were produced by plain code, and that every laptop gets the same ones.
(Windows: py tools/make_secrets.py)
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chailab import core  # noqa: E402

V1_BIAS = 0.75
V1_W = [0.62, 0.02, 0.48, 0.21, 0.33, -0.17]      # tea, milk, sugar, ginger, cardamom, boil (2 decimals each)
V2_SHA16 = "003a1ddacd8641b4"                     # sha256 prefix of chaibot_v2.json when written by this script


def build_v1():
    return {"bias": V1_BIAS, "w": V1_W}


def build_v2(say=None):
    """6000 private tastings -> a 6-16-1 ReLU net, trained with plain SGD (200,000 updates)."""
    rng = random.Random(1206)
    recs = []
    for k in range(6000):
        m = k % 4
        # half the tastings are uniform recipes, half are close to one of the two good zones
        recs.append(core.random_recipe(rng) if m < 2 else core.near(rng, core.ZONES[m - 2][0], 0.3))
    ratings = [core.real_rating(r, rng, 0.8) for r in recs]          # noisy human tasters
    net = core.Net(16, 1207)
    prog = None
    if say:
        def prog(done, total):
            say("  training the secret taste model: %d%%" % (100 * done // total))
    net.train([core.unit(r) for r in recs], [(t - 5.0) / 2.5 for t in ratings], 200000, 0.03, 0.001, 1208,
              progress=prog)
    return net.to_json()


def build_v3():
    """A tiny language model: 64 words, hidden width 12 (the secret). Draw order from Random(3):
    emb (64x12), mix (12x12 * 0.6), bias (12 * 0.3), out (64x12)."""
    width, vocab = 12, 64
    rng = random.Random(3)

    def u(s):
        return core.r6((rng.random() * 2.0 - 1.0) * s)
    # note: r6() rounds AFTER drawing, so the draw order equals the unrounded prototype
    emb = [[u(1.0) for _ in range(width)] for _ in range(vocab)]
    mix = [[u(0.6) for _ in range(width)] for _ in range(width)]
    bias = [u(0.3) for _ in range(width)]
    out = [[u(1.0) for _ in range(width)] for _ in range(vocab)]
    return {"width": width, "vocab": vocab, "emb": emb, "mix": mix, "bias": bias, "out": out}


def dump_bytes(d):
    """Single line, default separators, no trailing newline (so git line-ending conversion cannot change them)."""
    return json.dumps(d).encode("ascii")


def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]


def v2_stats(d):
    net = core.Net.from_json(d)
    trng = random.Random(999)
    great = agree = 0
    n = 4000
    for _ in range(n):
        r = core.random_recipe(trng)
        s = core.api_score(net, r)
        great += 1 if s >= core.GREAT_AT else 0
        agree += 1 if (s >= core.GREAT_AT) == (core.real_rating(r) >= core.GREAT_AT) else 0
    return 100.0 * great / n, 100.0 * agree / n


def main(argv=None):
    ap = argparse.ArgumentParser(description="Regenerate (or --check) the secret model files.")
    ap.add_argument("--check", action="store_true", help="compare with the files on disk, write nothing")
    args = ap.parse_args(argv)
    t0 = time.time()
    outs = [("chaibot_v1.json", build_v1()), ("chaibot_v2.json", None), ("chaibot_v3.json", build_v3())]
    v2 = build_v2(None if args.check else core.say)
    outs[1] = ("chaibot_v2.json", v2)
    great, agree = v2_stats(v2)
    bad = 0
    for name, d in outs:
        b = dump_bytes(d)
        path = core.secret_path(name)
        if args.check:
            try:
                with open(path, "rb") as f:
                    same = f.read() == b
            except OSError:
                same = False
            core.say("%-18s sha256 %s  %s" % (name, sha16(b), "identical" if same else "DIFFERENT"))
            bad += 0 if same else 1
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(b)
            core.say("wrote %-18s sha256 %s" % (name, sha16(b)))
    core.say("v2: Great on uniform recipes %.1f%%, agrees with the hidden truth %.1f%%" % (great, agree))
    core.say("v2 sha256 prefix expected %s: %s" % (V2_SHA16, "match" if sha16(dump_bytes(v2)) == V2_SHA16 else "MISMATCH"))
    core.say("done in %.1f s" % (time.time() - t0))
    return 1 if bad or sha16(dump_bytes(v2)) != V2_SHA16 else 0


if __name__ == "__main__":
    sys.exit(main())
