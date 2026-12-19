# Lab 08: Steal a model by asking it questions

Breaking Models, OWASP LLM06:2026 Unbounded Consumption, Part 3.
Python 3.9 or newer. Nothing to install, no internet. ChaiBot is a made-up toy.

## Two labs

Open a terminal in this folder. On Windows, type `py` instead of `python3`.

| Command | What you do |
|---|---|
| `python3 lab.py v1` | Steal ChaiBot v1 by hand. Ask about recipes, work out its 7 secret numbers, open the vault. |
| `python3 lab.py thief` | Be the smart thief on ChaiBot v2. Round 1: change one ingredient at a time. Round 2: find where Great turns into Meh. Then the race, a demo: a random thief against two smart thieves. |

`python3 lab.py thief --round 2` starts at the edge round. `python3 lab.py thief --round 3` runs the race; it takes about a minute.

## The folder

```
lab.py       the one command: python3 lab.py <command>
common.py    shared bits: recipes, the tiny neural net, the exam, printing

shop/        the dukaan: ChaiBot
  models.py          the 2 secret models: v1 linear, v2 neural net
  api_server.py      the API that answers questions
  secret/            the secret numbers (pretend you cannot open this)

thief/       the chor: the attacks
  ask_api.py           how the thief asks the shop questions
  v1_by_hand.py        lab.py v1      steal ChaiBot v1 by hand
  v2_smart_thieves.py  lab.py thief   wiggle, find the edge, then the race
```

## Sources

- Tramer et al., "Stealing Machine Learning Models via Prediction APIs", USENIX Security 2016.
- Seung, Opper and Sompolinsky, "Query by Committee", COLT 1992.
- OWASP GenAI Top 10 for LLM Applications 2026, LLM06:2026 Unbounded Consumption.
