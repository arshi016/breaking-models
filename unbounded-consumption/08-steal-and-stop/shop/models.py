"""models.py: ChaiBot's three SECRET models. Only the shop (server.py) uses this file.

  v0  price formula          2 secret numbers   (written below)
  v1  linear taste meter     7 secret numbers   (secret/chaibot_v1.json)
  v2  small neural network   129 secret numbers (secret/chaibot_v2.json)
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
