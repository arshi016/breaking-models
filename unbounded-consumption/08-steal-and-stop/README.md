# Lab 08: Steal a model, then build what stops the thief

Breaking Models, OWASP LLM06:2026 Unbounded Consumption, Part 3.
Python 3.9 or newer. Nothing to install, no internet. ChaiBot is a made-up toy.

## Start

Open a terminal in this folder and run:

```
python3 lab.py check        (Windows: py lab.py check)
```

You want `READY   fingerprint: 7fb6`.

## The folder

```
lab.py      the one command: python3 lab.py <command>
chai.py     shared bits: recipes, the tiny neural net, printing
check.py    python3 lab.py check

shop/       the dukaan: ChaiBot
  models.py   the 4 secret models (v0 price, v1 linear, v2 neural, v3 language)
  server.py   the API that answers questions
  secret/     the secret numbers (pretend you cannot open this)

thief/      the chor: the attacks
  api.py      how the thief asks the shop questions
  price.py    steal a 2-number formula with 2 questions
  v1.py       steal ChaiBot v1 by hand
  solve.py    the answer key for v1
  copy.py     train a copy of the neural model on its answers
  smart_thief.py   ask smarter questions: wiggle, edge, race
  width.py    read the hidden width of a tiny language model

guard/      the chaukidar: the gateway
  gateway.py  the controls: window, bucket, cap, breaker, pool, leakless, detect
  traffic.py  one simulated week of callers
  steps.py    the gw steps and the matrix
  copy_cache.json   copies already trained, so the gw steps run fast
```

## The commands

| Command | What happens |
|---|---|
| `check` | is my laptop ready? |
| `price` | steal `price = 30 x cups + 10` with 2 questions |
| `v1` | steal ChaiBot v1 by hand: ask recipes, find the 7 numbers |
| `solve` | the answer key: all 7 numbers with 7 questions |
| `copy` | train a copy of the neural model (slow laptop: `copy --quick`) |
| `thief` | think like a smart thief (`--round 3` jumps to the race) |
| `width` | read a number the owner never published |
| `gw none` ... `gw detect` | add one control at a time: none, window, bucket, tokens, cap, breaker, pool, leakless, detect |
| `matrix` | every attack against every control |

Every step asks you to GUESS FIRST, then press Enter (`--yes` skips the pause).
Every step ends with a fingerprint: same as the slide = same numbers as the speaker.

## Sources

- Tramer et al., "Stealing Machine Learning Models via Prediction APIs", USENIX Security 2016.
- Carlini et al., "Stealing Part of a Production Language Model", ICML 2024.
- OWASP GenAI Top 10 for LLM Applications 2026, LLM06:2026 Unbounded Consumption.
