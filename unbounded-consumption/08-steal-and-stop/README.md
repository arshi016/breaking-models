# Lab 08: Steal a model, then build what stops the thief

Breaking Models, OWASP LLM06:2026 Unbounded Consumption, Part 3.
Python 3.9 or newer. Nothing to install, no internet. ChaiBot is a made-up toy.

## Start

Open a terminal in this folder and run:

```
python3 lab.py price        (Windows: py lab.py price)
```

## The folder

```
lab.py       the one command: python3 lab.py <command>
common.py    shared bits: recipes, the tiny neural net, printing

shop/        the dukaan: ChaiBot
  models.py          the 4 secret models: v0 price, v1 linear, v2 neural net, v3 language model
  api_server.py      the API that answers questions
  secret/            the secret numbers (pretend you cannot open this)

thief/       the chor: the attacks, named by the model they steal
  ask_api.py         how the thief asks the shop questions
  v0_price.py        lab.py price   steal a 2-number formula with 2 questions
  v1_by_hand.py      lab.py v1      steal ChaiBot v1 by hand
  v1_solve.py        lab.py solve   the answer key for v1
  v2_copy.py         lab.py copy    train a copy of the neural net on its answers
  v2_smart_thieves.py lab.py thief  smarter questions: random vs scout thief vs committee thief
  v3_width.py        lab.py width   read the hidden width of a tiny language model

guard/       the chaukidar: the gateway
  gateway.py         the controls: window, bucket, cap, breaker, pool, leakless, detect
  simulated_week.py  one week of callers: honest cafes, a thief, an army, an agent, a slow burn
  gw_steps.py        lab.py gw <step> and lab.py matrix
  trained_copies.json  copies already trained, so the gw steps run fast
```

## The commands

| Command | What happens |
|---|---|
| `price` | steal `price = 30 x cups + 10` with 2 questions |
| `v1` | steal ChaiBot v1 by hand: ask recipes, find the 7 numbers |
| `solve` | the answer key: all 7 numbers with 7 questions |
| `copy` | train a copy of the neural model (slow laptop: `copy --quick`) |
| `thief` | think like a smart thief (`--round 3` jumps to the race) |
| `width` | read a number the owner never published |
| `gw none` ... `gw detect` | add one control at a time: none, window, bucket, tokens, cap, breaker, pool, leakless, detect |
| `matrix` | every attack against every control |

Every step asks you to GUESS FIRST, then press Enter (`--yes` skips the pause).

## Sources

- Tramer et al., "Stealing Machine Learning Models via Prediction APIs", USENIX Security 2016.
- Carlini et al., "Stealing Part of a Production Language Model", ICML 2024.
- OWASP GenAI Top 10 for LLM Applications 2026, LLM06:2026 Unbounded Consumption.
