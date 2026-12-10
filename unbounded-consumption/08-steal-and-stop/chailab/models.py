"""models.py: the four SECRET models behind ChaiBot's API.

  v0  the price formula               2 secret numbers
  v1  a linear taste meter            7 secret numbers   (secret/chaibot_v1.json)
  v2  a small neural taste model      129 secret numbers (secret/chaibot_v2.json)
  v3  a tiny language model           hidden width 12    (secret/chaibot_v3.json)

Only the server imports this file.  Attack code must talk to the API (client.py).
V1, V2, V3 are loaded the first time they are touched, so a missing file fails with a clear message.
"""
import json
import os

from . import core

# ---------------------------------------------------------------- v0
PRICE_A = 30
PRICE_B = 10


def price_v0(cups):
    return PRICE_A * cups + PRICE_B


# ---------------------------------------------------------------- loading
def _load(name):
    path = core.secret_path(name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        raise core.LabError("cannot read %s. Run:  %s tools/make_secrets.py"
                            % (os.path.join("secret", name), core.PY))


def load_v1():
    return _load("chaibot_v1.json")


def load_v2():
    return core.Net.from_json(_load("chaibot_v2.json"))


def load_v3():
    return _load("chaibot_v3.json")


# ---------------------------------------------------------------- v1: linear
def linear_score(bias, weights, recipe):
    """bias + w0*r0 + w1*r1 + ... evaluated left to right in this exact order (the attacker's copy must
    use this same order, or the 4th decimal can differ on a few recipes)."""
    t = bias
    for i in range(6):
        t += weights[i] * recipe[i]
    return t


def taste_v1(recipe):
    """The linear taste meter: 4 decimals, not clamped."""
    d = _get("V1")
    return float("%.4f" % linear_score(d["bias"], d["w"], recipe))


# ---------------------------------------------------------------- v2: neural net
def taste_v2(recipe):
    """The neural taste model: score 0..10, 2 decimals."""
    return core.api_score(_get("V2"), recipe)


def label_v2(score):
    return "Great" if score >= core.GREAT_AT else "Meh"


# ---------------------------------------------------------------- v3: tiny language model
VOCAB = ["chai", "masala", "adrak", "elaichi", "doodh", "cheeni", "kadak", "patti",
         "tulsi", "saunf", "laung", "dalchini", "kali", "mirch", "gur", "malai",
         "garam", "thanda", "meetha", "pani", "ubal", "dum", "kulhad", "glass",
         "cutting", "special", "irani", "kashmiri", "lemon", "green", "black", "iced",
         "hot", "strong", "light", "sweet", "spicy", "creamy", "fresh", "dark",
         "morning", "evening", "rain", "street", "stall", "cafe", "home", "train",
         "with", "and", "no", "extra", "less", "more", "please", "one",
         "two", "three", "bhai", "bhaiya", "didi", "ji", "wala", "shop"]
VOCAB_SIZE = 64
WORD_ID = dict((w, i) for i, w in enumerate(VOCAB))
MAX_PROMPT = 8


def next_scores_v3(prompt_ids):
    """Scores (4 decimals) for all 64 possible next words, given a prompt of word ids.
    context = prompt embeddings (last word weight 1, then 1/2, 1/4 ...);
    hidden  = context + relu(bias + mix*context);   score[v] = out[v] . hidden   (no bias)."""
    m = _get("V3")
    emb, mix, bias, out = m["emb"], m["mix"], m["bias"], m["out"]
    width = len(bias)
    ctx = [0.0] * width
    weight = 1.0
    for wid in reversed(prompt_ids):
        e = emb[wid]
        for k in range(width):
            ctx[k] += weight * e[k]
        weight *= 0.5
    hidden = []
    for k in range(width):
        row = mix[k]
        t = bias[k]
        for j in range(width):
            t += row[j] * ctx[j]
        hidden.append(ctx[k] + (t if t > 0.0 else 0.0))      # skip connection + ReLU
    scores = []
    for v in range(VOCAB_SIZE):
        row = out[v]
        t = 0.0
        for k in range(width):
            t += row[k] * hidden[k]
        scores.append(float("%.4f" % t))
    return scores


# ---------------------------------------------------------------- lazy module attributes V1 V2 V3
_LOADED = {}
_LOADERS = {"V1": load_v1, "V2": load_v2, "V3": load_v3}


def _get(name):
    if name not in _LOADED:
        _LOADED[name] = _LOADERS[name]()
    return _LOADED[name]


def __getattr__(name):
    """models.V2 etc. load their secret file on first use (PEP 562)."""
    if name in _LOADERS:
        return _get(name)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def reload_all():
    _LOADED.clear()
    core._EXAM_CACHE[:] = []
