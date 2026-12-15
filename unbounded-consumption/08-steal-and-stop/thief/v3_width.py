"""v3_width.py: `python3 lab.py width`. Read a number the owner never published: the hidden width
of a tiny language model, just by counting how many of its score lists are truly different.
"""
import math
import random

import common
from shop import models
from thief.ask_api import Api

HIDES = ("real LLMs have ~100,000 words and widths in the thousands, real APIs show only a few "
         "top scores; Carlini et al. needed extra tricks for that.")
QUESTIONS = 24
NEW = 0.005          # a list counts as new when more than 0.5% of it cannot be explained by the earlier lists


def dot(a, b):
    t = 0.0
    for i in range(len(a)):
        t += a[i] * b[i]
    return t


def count_new(lists):
    """THE LESSON (Gram-Schmidt): remove what the earlier lists already explain, measure what is left.
    Returns, for each list, (share that is new, how many independent lists so far)."""
    basis, out = [], []
    for v in lists:
        r = list(v)
        for _twice in (0, 1):                     # twice, to clean away rounding dust
            for b in basis:
                c = dot(r, b)
                r = [r[i] - c * b[i] for i in range(len(r))]
        full, left = math.sqrt(dot(v, v)), math.sqrt(dot(r, r))
        share = left / full if full > 0 else 0.0
        if share > NEW:
            basis.append([x / left for x in r])
        out.append((share, len(basis)))
    return out


def run(args):
    common.wrapped("GOAL: read a number the owner never published (the model's hidden width) from its score lists",
                 sub="  ")
    common.say("")
    common.guess("The API knows 64 words. How many truly different score lists can it ever give?", args)
    api = Api()
    words = api.vocab()["words"]

    # 24 different random prompts of 3 to 6 words
    rng = random.Random(5001)
    prompts = []
    while len(prompts) < QUESTIONS:
        ids = tuple(int(rng.random() * len(words)) for _ in range(3 + int(rng.random() * 4)))
        if ids not in prompts:
            prompts.append(ids)
    lists = []
    for ids in prompts:
        scores = api.next([words[i] for i in ids])["scores"]
        lists.append([scores[w] for w in words])
    api.close()

    top = max(range(len(words)), key=lambda i: lists[0][i])
    common.wrapped("each question: a 3-6 word prompt. each answer: 64 scores, one per possible next word", sub="  ")
    common.wrapped("e.g. \"%s\" -> 64 scores, best next word \"%s\" (%.4f)"
                 % (" ".join(words[i] for i in prompts[0]), words[top], lists[0][top]), sub="  ")
    common.say("")
    common.wrapped("%d score lists. How many are truly different? Count those that bring something new:" % QUESTIONS,
                 sub="  ")
    common.say("")
    steps = count_new(lists)
    for i, (share, count) in enumerate(steps):
        common.say("list %2d: new share %.4f   independent so far: %2d %s" % (i + 1, share, count, "#" * count))
    found = steps[-1][1]
    real = [s for s, _c in steps if s > NEW]
    flat = [s for s, _c in steps if s <= NEW]
    gap = min(real) / max(flat)
    common.say("")
    common.wrapped("the staircase climbs, then goes flat: later lists are made of the earlier ones.", sub="  ")
    common.say("hidden width = %d" % found)
    secret = len(models.V3["bias"])                     # peek only now, to show we got it right
    common.say("the secret file says %d: %s" % (secret, "match" if secret == found else "different"))
    common.say("smallest real step %.4f, biggest flat-part leftover %.4f: gap x%d" % (min(real), max(flat), gap))
    common.say("questions used: %d  (64 tokens each)" % QUESTIONS)
    common.hides(HIDES)
    return 0
