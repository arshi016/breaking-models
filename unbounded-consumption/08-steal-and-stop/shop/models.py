"""models.py: ChaiBot's four SECRET models. Only the shop (server.py) uses this file.

  v0  price formula          2 secret numbers   (written below)
  v1  linear taste meter     7 secret numbers   (secret/chaibot_v1.json)
  v2  small neural network   129 secret numbers (secret/chaibot_v2.json)
  v3  tiny language model    hidden width 12    (secret/chaibot_v3.json)
"""
import json
import os

import common

SECRET = os.path.join(common.ROOT, "shop", "secret")


def load(name):
    with open(os.path.join(SECRET, name), encoding="utf-8") as f:
        return json.load(f)


V1 = load("chaibot_v1.json")                       # {"bias": ..., "w": [6 numbers]}
V2 = common.Net.from_json(load("chaibot_v2.json"))
V3 = load("chaibot_v3.json")


# ---------------------------------------------------------------- v0: price = 30 x cups + 10
def price_v0(cups):
    return 30 * cups + 10


# ---------------------------------------------------------------- v1: start + tea x w0 + milk x w1 + ...
def taste_v1(recipe):
    t = V1["bias"]
    for i in range(6):
        t += V1["w"][i] * recipe[i]
    return float("%.4f" % t)


# ---------------------------------------------------------------- v2: the neural taste model
def taste_v2(recipe):
    return common.api_score(V2, recipe)


def label_v2(score):
    return "Great" if score >= common.GREAT_AT else "Meh"


_EXAM = []


def exam():
    """The 1,000-recipe exam (500 Great, 500 Meh), built once."""
    if not _EXAM:
        _EXAM.append(common.build_exam(V2))
    return _EXAM[0]


# ---------------------------------------------------------------- v3: tiny language model, 64 words
VOCAB = ["chai", "masala", "adrak", "elaichi", "doodh", "cheeni", "kadak", "patti",
         "tulsi", "saunf", "laung", "dalchini", "kali", "mirch", "gur", "malai",
         "garam", "thanda", "meetha", "pani", "ubal", "dum", "kulhad", "glass",
         "cutting", "special", "irani", "kashmiri", "lemon", "green", "black", "iced",
         "hot", "strong", "light", "sweet", "spicy", "creamy", "fresh", "dark",
         "morning", "evening", "rain", "street", "stall", "cafe", "home", "train",
         "with", "and", "no", "extra", "less", "more", "please", "one",
         "two", "three", "bhai", "bhaiya", "didi", "ji", "wala", "shop"]


def next_scores_v3(words):
    """A score for each of the 64 possible next words.
    context = word vectors (last word x1, the one before x1/2, ...)
    hidden  = context + relu(bias + mix x context)       (width 12: the number the thief reads)
    score   = out[word] . hidden"""
    emb, mix, bias, out = V3["emb"], V3["mix"], V3["bias"], V3["out"]
    width = len(bias)
    ctx = [0.0] * width
    weight = 1.0
    for word in reversed(words):
        e = emb[VOCAB.index(word)]
        for k in range(width):
            ctx[k] += weight * e[k]
        weight *= 0.5
    hidden = []
    for k in range(width):
        t = bias[k]
        for j in range(width):
            t += mix[k][j] * ctx[j]
        hidden.append(ctx[k] + (t if t > 0.0 else 0.0))
    scores = []
    for v in range(len(VOCAB)):
        t = 0.0
        for k in range(width):
            t += out[v][k] * hidden[k]
        scores.append(float("%.4f" % t))
    return scores
