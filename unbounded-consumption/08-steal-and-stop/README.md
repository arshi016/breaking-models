# Lab 08: Steal a model, then build what stops the thief

Breaking Models, OWASP LLM06:2026 Unbounded Consumption, Part 3 of 3 (hands-on).

**What it shows (one line):** you steal a live model by only asking it questions (a formula in 2 questions, a
linear model in 7, a neural network by training a copy, a language model's hidden size by counting), then you
build a small gateway (token bucket, spending cap that blocks, circuit breaker, shared budget, look-alike
detector) and replay the same attackers through it, with a scoreboard after every step.

**Why it matters:** with no limit on questions, asking is enough to copy a model and to run up its owner's bill.
OWASP calls this out as *7. Model Extraction and Distillation Theft* and, as a scenario, *Scenario #5: Functional
Model Replication*. The three numbers that pull against each other on every scoreboard are:
how good the thief's copy got, what it cost the thief, and how many honest users got blocked.

Chai Company, ChaiBot and Nakli Chai Co. are made up. The models are toys that hold no real data. No real lab,
company or country is attacked here.

- Python 3.9 or newer, **nothing else**: no `pip install`, no internet, no account, no key.
- Works the same on Windows, macOS and Linux. Same numbers on every laptop (fixed seeds).
- Every step ends with `SELF-CHECK: OK` and a 4-character `fingerprint`. Same fingerprint as the slide = you got
  exactly the speaker's numbers. (If you change a flag the fingerprint says "tuned run" and will not match.)
- Every step starts with one line `GUESS FIRST: ...`. Think of an answer (or tell your neighbour), then press
  Enter. Add `--yes` to skip the pause.

## Start here (one time, 3 seconds)

1. Open a terminal **inside this folder** (`08-steal-and-stop`):
   - **macOS:** open Terminal, type `cd ` (with a space), drag the folder into the window, press Enter.
   - **Windows:** open the folder in Explorer, click the address bar, type `cmd`, press Enter.
   - **Linux:** right-click in the folder, "Open in Terminal".
2. Run the check:

| Your system | Command |
|---|---|
| macOS / Linux | `python3 lab.py check` |
| Windows | `py lab.py check` (if `py` is missing: `python lab.py check`) |

You want to see `READY   fingerprint: 7fb6`.
Below I write `python3`. Windows: type `py` instead. If that fails, type `python`.

## The commands

Seconds are measured on a Mac (Python 3.9 / 3.15), from an empty `results/` folder. A slow Windows laptop: expect up
to 2x. Every step has `--help`.

| # | Command (macOS / Linux) | Windows (`py`) or `python` | What happens | Seconds 3.9 / 3.15 |
|---|---|---|---|---|
| 0 | `python3 lab.py check` | `py lab.py check` | laptop ready? files, private server, speed | 0.6 / 0.5 |
| 1 | `python3 lab.py price` | `py lab.py price` | steal `price = 30 x cups + 10` with 2 questions | 0.3 / 0.3 |
| 2 | `python3 lab.py v1` | `py lab.py v1` | steal ChaiBot v1 by hand: ask recipes, work out the 7 numbers, type them in | you decide |
| 2 | `python3 lab.py solve` | `py lab.py solve` | answer key: steals all 7 for you with 7 questions | 0.4 / 0.3 |
| 3 | `python3 lab.py copy` | `py lab.py copy` | solving fails on the neural model; train 8 copies: 4 question counts x labels / scores | 16 / 9.6 |
| 3b | `python3 lab.py thief` | `py lab.py thief` | be the smart thief: wiggle the sliders, find the edge by binary search, then race random vs smart v1 vs smart v2 at Great 9+ (`--round 2` or `3` to jump) | you decide, race ~7 |
| 4 | `python3 lab.py width` | `py lab.py width` | tiny language model: 24 score lists, a staircase that stops at the hidden width | 0.4 / 0.4 |
| 5 | `python3 lab.py gw none` | `py lab.py gw none` | one simulated week, no gateway: the scoreboard | 1.8 / 1.0 |
| 6 | `python3 lab.py gw window` | `py lab.py gw window` | fixed window: the boundary burst (`gw bucket` prints this picture too) | 2.5 / 1.3 |
| 7 | `python3 lab.py gw bucket` | `py lab.py gw bucket` | token bucket replaces the window | 2.7 / 1.4 |
| 8 | `python3 lab.py gw tokens` | `py lab.py gw tokens` | add a bucket that counts tokens, keep the one that counts calls | 2.9 / 1.5 |
| 9 | `python3 lab.py gw cap` | `py lab.py gw cap` | spending cap: alert run, block run, and the race | 3.9 / 1.9 |
| 10 | `python3 lab.py gw breaker` | `py lab.py gw breaker` | circuit breaker for the runaway agent | 2.9 / 1.5 |
| 11 | `python3 lab.py gw pool` | `py lab.py gw pool` | one shared budget for all free accounts, and who pays for it | 3.0 / 1.5 |
| 12 | `python3 lab.py gw leakless` | `py lab.py gw leakless` | answer with labels, not scores | 3.1 / 1.6 |
| 13 | `python3 lab.py gw detect` | `py lab.py gw detect` | look-alike detector, its false alarms, and how the thief adapts | 6.3 / 3.3 |
| 14 | `python3 lab.py matrix` | `py lab.py matrix` | finale: every attack against every control | 26 / 13 |

The gateway steps (5 to 14) use the trained copies that ship with the lab (`chailab/copy_cache_shipped.json`, see
"How the copy numbers are made"). If that file is deleted every number is recomputed: identical, but a cold `gw detect`
takes about 35 seconds and a cold `matrix` about 75 seconds (printed as "training ... first run only").

Extras (same shape, every one has `--help`):

| Command | What it is for |
|---|---|
| `python3 lab.py gw burst` / `gw race` / `gw strip` | the small demos on their own (also printed inside `gw bucket`, `gw cap`, `gw breaker`) |
| `python3 lab.py gw <step> --show-code` | print the real lines of `chailab/gateway.py` that this step adds |
| `python3 lab.py gw <step> --detail` | calls sent, let in, why refused, and the range of the 5 trainings |
| `python3 lab.py gw <step> --parallel` / `--sneaky 0.7` | your own experiment: the army fires all 50 keys at once / the thief pads 70% of its questions |
| `python3 lab.py price --mine`, `gw bucket --mine` | run YOUR two lines (`fill_in/my_solve.py`) or YOUR `take()` (`fill_in/my_bucket.py`). Optional, for coders |
| `python3 lab.py play --server http://<ip>:8606 --name <nick>` | the room game (only when the speaker runs a room server) |
| `python3 lab.py server`, `gateway --preset detect` | the speaker's live layer (see `ROOM.md`) |

Each step writes its numbers to `results/<step>.json` (for example `results/copy.json`, `results/gw-cap.json`,
`results/matrix.json`). Slides draw their pictures from those files. A step that talks to a live or room server
writes `results/<step>-live.json` instead, so nothing the slides use is overwritten.

Beginners: just run the steps in order and read the picture. Tuners: one or two flags per step (below).
Coders: the optional fill-ins. **Nobody has to type code to keep up.**

## What to look at in each step

Guess first (the step asks you), then run it.

| Step | Guess first | Look at |
|---|---|---|
| `price` | "How many questions to steal a 2-number formula?" | the line through 2 `Q` dots and 4 `o` check dots |
| `solve` | "7 secret numbers: how many questions?" | the 7-row table, then the grid of dots |
| `copy` | "Will the 7-question trick work on the neural model?" then "labels or scores, who needs fewer questions?" | the table of bars; the two exam grids (`X` = the copy is wrong); the taste map with 2 islands |
| `width` | "64 words, so how many truly different score lists?" | the bars: they climb, then stop |
| `gw none` | "Who runs up the bill: thief, agent or slow burn?" | who is in the week; the three lines under the scoreboard |
| `gw window` | "Limit 60 a minute: most calls in 2 seconds?" | the burst picture |
| `gw bucket` | "Same burst, bucket of 60 refilling 1 a second?" | the `level` strip; nothing on the scoreboard moved |
| `gw tokens` | "Does the copy get worse?" | the "time until the copy has N answers" lines; the second burst picture |
| `gw cap` | "$10 cap, $9 spent, 20 parallel $0.50 calls: final spend?" | alert vs block; the race; what the cap did to the copy |
| `gw breaker` | "After it trips, stay open forever?" | the `C O h` strip |
| `gw pool` | "Who pays when the shared budget runs dry?" | the paid / free line under the scoreboard |
| `gw leakless` | "Thief copy with labels only?" | the copy % and its range |
| `gw detect` | "Can a thief with 50 accounts still dodge it?" | FALSE ALARMS; THE THIEF ADAPTS |
| `matrix` | "Which single control stops the army?" | the `S` / `s` / `-` / `!` letters |

(The real numbers are for the speaker: `ROOM.md`, section 10.)

Tuning flags (optional): `--name <nick>` (with `--server`: your own key), `--yes` (no pause), `copy --seed 2` (a
different thief), `copy --questions 400` (one row), `copy --quick` (3 rows, 60,000 training updates: about 3x faster,
different numbers), `solve --decimals 2` (the API rounds its answers), `width --questions 8` (stop too early) or
`--decimals 2` (fuzzy staircase), `price --cups 5 9`, `--fancy` (Unicode blocks, only if your console can show them),
`gw <step> --batch 10` (the thief asks 10 questions per call), `gw <step> --parallel`, `gw <step> --sneaky 0.7`.

## How the copy numbers are made

A thief's copy is a small neural network trained on the answers it bought. One training is one random draw: a lucky
or unlucky starting point can move the result by several points. So in the gateway steps every copy is trained **5
times** (draw 0 is exactly the thief's own questions; draws 1 to 4 are other thieves with the same habits) and the
scoreboard prints the **median**, with the range under `--detail` and in the three-numbers block. Training is plain
Python and deterministic, so the results are the same on every laptop; `tools/make_cache.py` trains them once and ships
them (`tools/make_cache.py --verify` proves the shipped file equals a fresh run).

In `copy` the table is one thief (seed 1). Labels are trained with a gentler learning rate (0.03) than scores (0.05).
`copy --seed 2` to `--seed 30` shows how much a different thief varies; the self-check is "scores beat labels on every
row of 400 questions or more" (at 100 questions the toy is too noisy to promise it).

## Time

The whole lab (all 14 steps) runs in about 42 seconds of computing on Python 3.15 (78 seconds on Python 3.9). The session plan gives about 35 minutes to the "steal"
half (steps 1 to 4) and about 40 minutes to the "build the gateway" half (steps 5 to 14), because the time goes into
guessing and reading the pictures. If a laptop is slow, `copy --quick`; or watch the projector.

## Safety notes

- **Everything runs on your own laptop** and talks only to `127.0.0.1` (your own machine). Each step starts its own
  private practice server and stops it at the end. No internet, no real provider, no key, no cost.
- **Practice keys are not passwords.** Keys such as `solo-1` or `room-asha` are labels. Do not type a real key or
  password anywhere in this lab.
- **The `secret/` folder.** In solo mode the three "secret" model files sit in `secret/` on your own laptop, because
  the practice server has to read them. The attacks never open that folder: `solve` and `width` look into it ONCE, at
  the very end, only to print whether the answer they stole was right. Pretend you cannot open it: if you read it you
  are not stealing a model, you are opening a file. In room mode the files really are only on the speaker's laptop.
- **Room mode exposes a port.** Only the speaker uses `server --room`. It listens on the Wi-Fi, prints a warning,
  serves no files and holds no secrets. It logs nicknames, not IP addresses. Stop it with Ctrl-C when done.
  Attendees do not need to open any port. If a room server is unreachable, your step falls back to solo after
  3 seconds. In the room every attendee uses a key of their own (`--name <nick>`, or a random one).
- **Dollar figures are illustrations.** One lab constant, `PRICE_PER_MTOK = 3.00` (dollars per million tokens),
  chosen for this lab; it is not any provider's quoted price. Every scoreboard says so.
- Firewall or antivirus asks about the private server? Add `--no-server` to any step: same code, no network, same numbers.
- Nothing in this folder pushes or publishes anything.

## What this toy hides

| In the lab | In real life |
|---|---|
| a price formula with 2 numbers, a linear model with 7, a network with 129 | billions of numbers; you cannot solve them, only train a copy |
| copy trained on 6 numbers per recipe, a Great / Meh label and a score | real distillation trains on text answers (and reasoning), not 6 numbers |
| the thief asks uniform random recipes | real thieves choose smarter questions, so copying is cheaper than shown |
| a tiny language model: 64 words, hidden width 12, all 64 scores returned | ~100,000 words, widths in the thousands, APIs show only a few top scores; Carlini et al. needed extra tricks |
| a simulated week on a virtual clock, model latency 0, honest and attacking traffic made by simple rules | real traffic is messier |
| the ladder's thief never adapts and its army sends one key at a time (so the detector looks great); `gw detect` and `matrix` then show an army that fires all 50 keys at once and a thief that pads its questions with honest-looking recipes: the detector does NOT stop those (the army at once is limited only by its number of keys, the padded thief by its $5 cap) | real attackers adapt to bans; shared budgets, labels-only answers and watching who the accounts are still matter |
| the detector looks at "weird" recipes; its normal band is built from the honest generator and it bans about 1 in 10 new honest-looking free keys for good | a real look-alike detector also watches prompts, timing, accounts, payment, shared infrastructure, and has an appeal path |
| the simulated runaway agent politely waits when it is told to | a real loop may hammer; refused calls cost nothing, so the money saved is the same |
| scores that leak "more than labels" (labels cost the thief about 6 to 10 points here) | held on every row of 400+ questions for 30 thief seeds; in the real world it depends on what the API returns |
| the shared free pool locks every free honest cafe out all week | a real pool would be split fairly per key; the lock-out is the point of the step |
| the room board trusts only what the server counted, and flags copies that are too good for their questions | someone who asks 800+ real questions and then flips a few exam cells is not caught |

## Sources

- Tramer, Zhang, Juels, Reiter, Ristenpart. "Stealing Machine Learning Models via Prediction APIs", USENIX Security 2016
  (equation-solving and confidence-score attacks).
- Carlini et al. "Stealing Part of a Production Language Model", ICML 2024 (a model's hidden width can be read off
  its output scores).
- OWASP GenAI Top 10 for LLM Applications 2026, **LLM06:2026 Unbounded Consumption**. Titles used in this lab,
  as they appear in the official PDF: *Common Examples of Risk 7. Model Extraction and Distillation Theft*;
  *Prevention and Mitigation Strategies 1. Rate Limiting & Input Size Validation*, *2. Hard Spending Caps*,
  *9. Agentic Circuit Breakers*; *Example Attack Scenarios, Scenario #5: Functional Model Replication*.
  Risk and scenario numbers and wording are checked against the PDF by the deck's fact checker, not by this lab.
- Part 2 labs `05-effort-bill`, `06-agent-loop-breaker`, `07-steal-the-model` (the earlier, scikit-learn toy
  that this lab replaces with standard-library code).

## Folder

```
lab.py              the one command
chailab/            the code: steal.py (steps 1-4), gateway.py (the file to read), traffic.py, gwsteps.py,
                    server.py, client.py, live.py, room.py, core.py, models.py, check.py,
                    copy_cache_shipped.json (the trained copies the gateway scoreboards show)
fill_in/            optional coder exercises: my_solve.py, my_bucket.py
secret/             the practice models (pretend you cannot open it)
results/            one JSON per step, written when you run it
tools/              run_all.py (speaker pre-flight on every Python), make_zip.py, make_secrets.py, make_cache.py
ROOM.md             speaker checklist (room game, live gateway, fallbacks, timing, the questions you will get)
run_output.txt      the exact output of the speaker's run
```
