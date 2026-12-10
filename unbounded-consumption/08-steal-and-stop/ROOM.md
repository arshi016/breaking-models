# ROOM.md: speaker checklist for "Steal an AI Model, Then Build What Stops the Thief"

For the speaker only. Tick the boxes in order. Everything here works with **one laptop and no Wi-Fi** (solo).
The room game and the live gateway are bonus layers: if any of them fails, skip it and say nothing.

Typing: macOS/Linux `python3`, Windows `py`, if `py` is missing `python`. Below I write `python3`.

---

## 1. Two days before: the message to the room (copy, paste, send)

> **Bring a laptop with Python 3.9 or newer. Do this once, at home (2 minutes):**
> 1. Download the zip: `[paste the link to the lab folder here]` and unzip it.
> 2. Open a terminal inside the unzipped folder `08-steal-and-stop`.
>    (Windows: in the folder, click the address bar, type `cmd`, press Enter.
>    Mac: open Terminal, type `cd ` (with a space), drag the folder into the window, press Enter.
>    Linux: right-click in the folder, "Open in Terminal".)
> 3. Run: `python3 lab.py check`   (Windows: `py lab.py check`)
> 4. If you see **READY** you are set. If not, come 15 minutes early and we fix it together.
>
> No pip install. No internet needed. No account. Nothing runs outside your own laptop.

- [ ] message sent (Luma + Discord)
- [ ] the link points at the folder you pushed yourself (the lab never pushes anything)

## 2. The day before: your own laptop

- [ ] Plug in power. Turn off sleep (macOS: `caffeinate -d` in a spare terminal; Windows: Settings, Power, Never).
- [ ] **Pre-flight on every Python:** `python3 tools/run_all.py`. It takes about 3.5 minutes (207 s in all on this Mac: 78 s on Python 3.9, 44 s on 3.12, 43 s on 3.13, 42 s on 3.15). Stop any room server first (run_all refuses to run while something answers on port 8606). Wait for
      `ALL GOOD: every step passed on N Python(s), fingerprints equal everywhere.` If it says PROBLEMS, do not use the numbers on slides: tell the builder.
- [ ] `run_output.txt` is fresh (the header says `STATUS: OK`). Slides use the text and `results/*.json` from this run.
- [ ] Optional, 3 to 6 minutes: `python3 tools/make_cache.py --verify`. It retrains every gateway copy from scratch and checks that the shipped numbers (`chailab/copy_cache_shipped.json`) are identical. The gateway steps use that file so attendees never wait for trainings.
- [ ] Build the zip: `python3 tools/make_zip.py`. It writes `08-steal-and-stop.zip` in the `labs` folder, checks it,
      and runs `check` inside an unzipped copy. You upload/push the zip yourself.
- [ ] Open the zip on a second computer if you can: unzip, `python3 lab.py check`, see READY with the same fingerprint as yours.
- [ ] Keep the `run_output.txt` slides open as backup: if a laptop in the room fails, they watch the projector.

## 3. At the venue, 45 minutes before: the two room tests (only if you want the room game)

Do these on the **venue Wi-Fi**, not your home Wi-Fi.

**Test A: firewall on your laptop**
- [ ] Terminal: `python3 lab.py server --room`. Read the printed warning. Note the address it prints, like `http://192.168.1.20:8606`.
- [ ] macOS shows "Do you want the application Python to accept incoming network connections?": click **Allow**.
      (Windows: "Allow access" for Private networks.) Do this now, not in front of the room.
- [ ] Testing the address from the same laptop is **not** a real test (the laptop can refuse its own Wi-Fi address). Use test B.

**Test B: Wi-Fi isolation (this decides everything)**
- [ ] Put your **phone on the venue Wi-Fi** (not mobile data). In the phone browser open `http://<the address>:8606/health`.
- [ ] You see `{"ok":true,"api":"chaibot", ...}` -> the room game can work. Write the address on the whiteboard.
- [ ] You see a spinner or an error -> the Wi-Fi isolates clients (venue Wi-Fi often does). **Skip the game.** Everybody stays solo. Nothing else changes.
- [ ] Optional second check: a friend's laptop runs `python3 lab.py price --server http://<address>:8606`.
      If it prints `cannot reach the room server; running solo instead`, same answer: skip.
- [ ] Ctrl-C the test server.

**Safety of room mode (say it out loud if asked)**
- Room mode listens on every network interface, so anyone on that Wi-Fi can reach the practice API. It serves no files and holds no secrets.
- Keys are practice labels, not passwords. The log keeps nicknames, not IP addresses.
- The three `secret/` files are on **your** laptop only; in the room game the thieves never see them.
- Turn it off when the session ends (Ctrl-C).

## 4. The three terminals (big font, dark background, 18 pt or more)

| Terminal | Command | Shows | When |
|---|---|---|---|
| **A** (projector, when the game runs) | `python3 lab.py server --room --dashboard` | defender's view: a leaderboard that redraws every 3 s (name, questions, agreement, mode, blocked, flags) | game round 1, during the `copy` block |
| **A, round 2** | Ctrl-C, then `python3 lab.py server --room --dashboard --gateway detect` | same board, but now the gateway is in front of the model: players see 403 and 429 | game round 2, after the gateway build |
| **B** (live gateway, optional) | `python3 lab.py gateway --preset detect` | real gateway on port 8607 in front of the live server; one line per decision, a tally every 5 s | the "same code, for real" moment |
| **C** (you, the thief) | `python3 lab.py copy --server http://127.0.0.1:8607` | your own thief running against the gateway | right after B starts |

Notes:
- Terminal B puts the gateway on port 8607 in front of the model on 8606. If nothing answers on 8606, B starts a private model inside itself and says so, so B + C alone are enough (no extra terminal). Want the defender's view of the model too? Run `python3 lab.py server` (no `--room`) first, then B, then C. If this is too much on stage: skip B and C. The simulated `gw` steps already tell the whole story with the same gateway code.
- **Live gateway demos: use `--preset bucket` or `--preset detect` only.** With `tokens`, `cap`, `breaker`, `pool` or `leakless` a real thief is slowed to about one call every 20 seconds (that is the lesson, but it looks like a hang on stage). The client now says "rate limited ... that IS the lesson" and stops after 20 s of waiting, keeping what it has; do not plan a live demo on it.
- Live numbers depend on timing: say "live run, not on the slide". A step run against a live server saves `results/<step>-live.json`, so the slide data in `results/copy.json` is never overwritten.
- Add `--room` to B (`python3 lab.py gateway --preset detect --room`) only if the room should attack the gateway: then only the gateway is on the Wi-Fi and the model stays on 127.0.0.1.
- **Every attendee needs a key of their own.** With `--server`, the steal steps (`price`, `solve`, `copy`, `width`) now make one: `room-<random>` or `--name <nick>`. The step prints it ("your key on that server"). A gateway limits per key, so one shared key would make the whole room one user and one ban would block everybody.
- In the room, attendees add `--server http://<address>:8606 [--name <nick>]` to a step, or run the game: `python3 lab.py play --server http://<address>:8606 --name <nickname>`.
- The game: every nickname gets its own question stream (seed made from the nickname), so rows differ. Players tune with `--questions 400`, `--labels`, `--seed N`. The board shows what the SERVER counted, not what the client claims. A copy that is too good for its questions is flagged (`no-questions`, `too-good`, `studied-the-exam`, `regraded`) and sorted BELOW the honest rows. The board takes only the first 3 grades of a key. Say it out loud: the grader also leaks (it returns which cells are right), and that is the same attack, one level up.
- Players who cannot connect are not stuck: the client falls back to solo by itself after 3 seconds.
- Without a room server, nobody needs a second terminal: every step starts its own private server on 127.0.0.1.
- **Every step pauses at `GUESS FIRST: ...` and waits for Enter** (only on a real terminal; `--yes` skips it). Ask the room to answer out loud or to their neighbour, then say "Enter".

## 5. Timing table (120 minutes including the break)

| Min | Block | Hands-on command | Room does |
|---|---|---|---|
| 0-6 | recap for newcomers; INC-1206 root cause 5 "Copycats"; everyone runs `check` while you talk | `check` | READY on every screen |
| 6-10 | what is a model: a function with secret numbers | `price` | 2 questions, 1 formula |
| 10-18 | exact theft | `solve` | 7 questions, 1000 of 1000 identical |
| 18-34 | how a copy learns; scores leak more | `copy` (+ game round 1, optional) | the table, the exam grid, the taste map |
| 34-42 | an LLM-shaped leak | `width` | the staircase that goes flat |
| 42-55 | lecture only: industrial distillation, fake accounts, dodging bans, defenders fight back | none | listen |
| 55-65 | **BREAK** (slow laptops can pre-run `gw none`) | none | |
| 65-70 | the scoreboard: who is in the week | `gw none` | the five callers, the bill |
| 70-80 | windows and the token bucket are ONE block (the interview question); coders try `fill_in/my_bucket.py` | `gw bucket` (prints BOTH bursts: window 120, bucket 61; run `gw window` only on the projector), then `gw tokens` (count tokens AND calls) | |
| 80-88 | caps that block; reserve before the call | `gw cap` (+ `gw race`) | alert vs block, the race |
| 88-94 | breaker for agents | `gw breaker` | the state strip |
| 94-104 | the army: pool, leak less, detect, and how the thief adapts (game round 2, optional) | `gw pool`, `gw leakless`, `gw detect` | the "THE THIEF ADAPTS" block is the cliffhanger |
| 104-112 | finale matrix + chapter quiz | `matrix` | what stopped what |
| 112-120 | buffer, cliffhanger, Q&A | none | |

Every step ends with `SELF-CHECK: OK` and a 4-character `fingerprint`. Ask the room to read it out: same as the slide = same numbers as you.

## 6. The buffer rule

- At **minute 94** you are behind: run `gw pool` and `gw leakless` on the projector only. Attendees run `gw detect` and then `matrix`.
- At minute 104 still behind: attendees run only `matrix` (about 15 to 27 seconds on a laptop: the trained copies ship with the lab); you narrate the rest from `run_output.txt`.
- Never cut `matrix`: it is the finale.
- Never let the game eat the lecture: 5 minutes per round, then stop the dashboard talk.

## 7. Fallbacks (read top to bottom, stop at the first one that helps)

| Problem | Do this |
|---|---|
| `python3` not found (Windows) | try `py lab.py check`, then `python lab.py check` |
| Python older than 3.9 | pair with a neighbour (the room works in pairs); or watch the projector |
| Unzipped into a long path, OneDrive, or a path with accents | it still works; if you see `note: results/ is not writable here`, it uses a temp folder by itself |
| Corporate laptop with proxy settings | the client ignores proxies; nothing to do |
| Antivirus or firewall blocks the private server | add `--no-server` to any step (same code, no network, same numbers) |
| `results/x.json` is open in an editor and a step cannot save it | it prints "could not save" and carries on; close the file |
| A coder's `take()` never finishes | the lab gives up after 5 s and says so; they fix the loop and run again |
| Laptop is slow (`check` says copy will take more than 45 s) | `python3 lab.py copy --quick` (three rows, 60,000 training updates: about 3x faster; its numbers and fingerprint differ on purpose) |
| Room server unreachable | the client falls back to solo after 3 s; carry on |
| Your server crashes mid-game | Ctrl-C, run the same command again, say "round 2"; or skip the game |
| Your own laptop fails | slides already show `run_output.txt`; attendees run theirs, you narrate |
| Nothing works anywhere | slides show your real output and fingerprints; everyone runs it at home |

## 8. After the session

- [ ] Ctrl-C every server (A, B).
- [ ] Remind the room: Chai Company, ChaiBot and Nakli Chai Co. are made up; the models are toys that hold no real data.
- [ ] You push the folder to GitHub yourself. Nothing here ever pushes or publishes.

## 9. The questions you will get (one honest sentence each)

| Question from the room | Your answer |
|---|---|
| "The detector is easy to dodge: just pad your questions with normal ones." | "Yes. `gw detect` shows it: a thief that pads 70% of its questions is never banned. What still bounds it is the per-key cap (it gets 8,300 answers, not 20,000) and labels-only answers. A look-alike detector alone is not a defence; it is one layer." |
| "Why does the detector stop the 50 accounts?" | "Only an army that sends one key at a time. Fired all at once, the 50 keys get their first batches answered before any key has evidence against it: 5,000 answers (each key is banned after its first batch, so more keys means more answers), a copy near 89%. That is the block `THE THIEF ADAPTS`." |
| "What does the detector do to honest users?" | "It bans about 1 in 10 new honest-looking free keys for good (slow burn: 9 to 13 of 100 in 10 traffic variants; honest free cafes: 0 to 1 of 10). A real one needs an appeal path." |
| "The pool: who pays?" | "The honest free cafes, every day: 100% of them blocked, paid cafes 0%." |
| "I beat the leaderboard with 0 questions." | "The board counts what the server answered, not what you claim, and flags 'no-questions' and 'too-good' (they sort below honest rows). The grader itself leaks which cells are right: that is the same extraction attack one level up. Someone who asks 800+ real questions and flips a few cells is not caught; the board is a game, not a proof." |
| "You opened `secret/`!" | "`solve` and `width` look into it once, at the very end, only to print 'match'. The attack never touches it." |
| "Why do the copy numbers have a range?" | "One training is one random draw. Every gateway copy is trained 5 times; the scoreboard shows the median. Labels are the unstable ones (range 72 to 90 for the army)." |
| "Does a real agent obey Retry-After?" | "The simulated one does. A real loop may hammer. Refused calls cost nothing, so the money saved is the same." |

## 10. Real numbers (speaker only; the README does not show these, so the guess stays a guess)

Seed 1, from `run_output.txt` (identical on Python 3.9, 3.12, 3.13, 3.15). Ranges and 10-seed checks: `_design/CLAIMS.md`.

| Step | Numbers |
|---|---|
| `price` | 2 questions, 4/4 identical |
| `solve` | 7 questions, 1,000/1,000 identical (100%) |
| `copy` | trick: 50.0% (a coin flip). Labels / scores at 100: 58.4 / 67.3; 400: 82.6 / 89.6; 1,600: 89.8 / 95.2; 6,400: 88.2 / 95.4. Over 30 thief seeds the median at 400 questions is 81.8 / 90.4 and labels never pass 90.6% |
| `width` | climbs to 12 and goes flat; hidden width = 12; gap x186 between the smallest real step and the biggest leftover |
| `gw none` | owner's bill $2,328.82 (illustration): slow burn $1,209.60, agent $1,077.62, thief $12.00; thief copy 94.4% (5 trainings 92.6 to 97.5) |
| `gw window` / `bucket` / `tokens` | burst: window 120 let in, bucket 61, a token bucket alone 200, call + token buckets 61. Thief: 66 min for 20,000 answers with token counting; 50 keys: 21 s. Copy unchanged (94.4%), bill $1,316.02 |
| `gw cap` | alert reaches you at hour 6.5, when that key is at 2.4x its cap; block stops the thief key at $4.98 (8,300 answers); copy 93.9% (a cap saves money, not the model). Race: check-then-spend 20 let in, $19.00; reserve first 2 let in, $10.00. Bill $538.34 |
| `gw breaker` | the agent sends 23 calls instead of 892, 12 served, $0.37; honest users no longer blocked |
| `gw pool` | free cafes 100% blocked, paid 0% (25.1% of all honest traffic); slow burn $499.20 to $51.00; the army needs 24 h |
| `gw leakless` | thief 93.9% to 84.1%; army 94.2% to 88.6% (5 trainings 71.9 to 89.5) |
| `gw detect` | thief and army 58.8% / 59.4% after 100 answers; 50 of 50 army keys banned; false alarms: 11 of 100 slow-burn keys, 1 of 10 free cafes. THE THIEF ADAPTS: army at once 5,000 answers, copy 89.1%; padded thief 8,300 answers, copy 74.3% (67.6 to 88.5) |
| `matrix` | no single control stops everything; detect alone stops the polite thief and army; `ALL` stops them, the agent, the slow burn, the burst and the race, and lets through the army at once (89.1%) and the padded thief (74.3%); honest users hurt by cap-block, pool, detect and ALL |

