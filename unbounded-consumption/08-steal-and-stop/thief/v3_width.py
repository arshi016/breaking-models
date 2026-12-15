"""v3_width.py: `python3 lab.py width`

ChaiBot v3 is a tiny language model. For any prompt, it gives a score to each of its 64 words.
Inside, all 64 scores are built from only 12 hidden numbers (its "width"). The owner never says 12.
The thief finds it anyway: ask 24 prompts, then count how many score lists are truly different.
After 12, every new list is just a mix of the earlier ones.
"""
import math
import random

import common
from shop import models
from thief.ask_api import Api

WHAT_THE_TOY_HIDES = ("real LLMs have ~100,000 words and widths in the thousands, real APIs show only a few "
                      "top scores; Carlini et al. needed extra tricks for that.")
HOW_MANY_PROMPTS = 24
COUNTS_AS_NEW = 0.005        # a list is new if more than 0.5% of it cannot be built from the earlier lists


def run(args):
    common.wrapped("GOAL: read a number the owner never published (the model's hidden width) from its score lists",
                   sub="  ")
    common.say("")
    common.guess("The API knows 64 words. How many truly different score lists can it ever give?", args)
    shop = Api()
    words = shop.vocab()["words"]

    # ---- Ask 24 different random prompts of 3 to 6 words
    prompts = random_prompts(words)
    score_lists = []
    for prompt in prompts:
        scores = shop.next(prompt)["scores"]                     # {word: score} for all 64 words
        score_lists.append([scores[word] for word in words])
    shop.close()

    first_scores = score_lists[0]
    best_word = words[first_scores.index(max(first_scores))]
    common.wrapped("each question: a 3-6 word prompt. each answer: 64 scores, one per possible next word", sub="  ")
    common.wrapped("e.g. \"%s\" -> 64 scores, best next word \"%s\" (%.4f)"
                   % (" ".join(prompts[0]), best_word, max(first_scores)), sub="  ")
    common.say("")
    common.wrapped("%d score lists. How many are truly different? Count those that bring something new:"
                   % HOW_MANY_PROMPTS, sub="  ")
    common.say("")

    # ---- Count the truly different lists: the staircase
    new_shares = []
    different_so_far = 0
    for i, (new_share, different_so_far) in enumerate(count_different_lists(score_lists)):
        common.say("list %2d: new share %.4f   independent so far: %2d %s"
                   % (i + 1, new_share, different_so_far, "#" * different_so_far))
        new_shares.append(new_share)
    width = different_so_far

    real_steps = [share for share in new_shares if share > COUNTS_AS_NEW]
    flat_part = [share for share in new_shares if share <= COUNTS_AS_NEW]
    gap = min(real_steps) / max(flat_part)
    common.say("")
    common.wrapped("the staircase climbs, then goes flat: later lists are made of the earlier ones.", sub="  ")
    common.say("hidden width = %d" % width)
    secret_width = len(models.V3["bias"])                        # peek only now, to show we got it right
    common.say("the secret file says %d: %s" % (secret_width, "match" if secret_width == width else "different"))
    common.say("smallest real step %.4f, biggest flat-part leftover %.4f: gap x%d" % (min(real_steps), max(flat_part), gap))
    common.say("questions used: %d  (64 tokens each)" % HOW_MANY_PROMPTS)
    common.hides(WHAT_THE_TOY_HIDES)
    return 0


def random_prompts(words):
    """24 different prompts, each 3 to 6 random words."""
    random_numbers = random.Random(5001)
    seen = []
    prompts = []
    while len(prompts) < HOW_MANY_PROMPTS:
        length = 3 + int(random_numbers.random() * 4)
        positions = tuple(int(random_numbers.random() * len(words)) for _ in range(length))
        if positions not in seen:
            seen.append(positions)
            prompts.append([words[p] for p in positions])
    return prompts


def count_different_lists(score_lists):
    """THE LESSON (Gram-Schmidt): for each list, remove the part the earlier lists already explain,
    then measure what is left over. A big leftover = a truly new list.
    Gives back, for each list: (the share of it that is new, how many truly different lists so far)."""
    known_directions = []
    results = []
    for scores in score_lists:
        leftover = list(scores)
        for _ in range(2):                           # twice, to clean away rounding dust
            for direction in known_directions:
                overlap = dot(leftover, direction)
                leftover = [leftover[i] - overlap * direction[i] for i in range(len(leftover))]
        size_of_list = math.sqrt(dot(scores, scores))
        size_of_leftover = math.sqrt(dot(leftover, leftover))
        new_share = size_of_leftover / size_of_list if size_of_list > 0 else 0.0
        if new_share > COUNTS_AS_NEW:
            known_directions.append([x / size_of_leftover for x in leftover])
        results.append((new_share, len(known_directions)))
    return results


def dot(a, b):
    """a[0] x b[0] + a[1] x b[1] + ...   (how much two lists point the same way)"""
    total = 0.0
    for i in range(len(a)):
        total += a[i] * b[i]
    return total
