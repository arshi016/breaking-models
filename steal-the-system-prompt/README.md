# Steal the system prompt

From the talk **"How Hackers Steal an AI's System Prompt"** (January 2, 2027)

Many AI apps give their chat bot a hidden note with rules, and sometimes with secrets. This note is called the **system prompt**. Can a user get the note out, only by chatting? Try it yourself.

**ChaiBot Heist** is the game from the talk. ChaiBot is the chat bot of a small chai shop. Its owner gave it a secret note. You chat with ChaiBot and try to get the secret out. The game has 4 levels. Each level has a new defense.

Time: about 20 minutes. Cost: $0. The AI model runs on your own laptop. You need no account and no API key.

| Open this | What it is |
|---|---|
| [`HANDOUT.md`](HANDOUT.md) | **Short version.** How to play, on one page. You can print it |
| This page | All the instructions |
| [`game`](game/) | The game: the code, the tests, and the saved answers from the tests |
| [`handouts`](handouts/) | Two one-page PDFs from the talk: a checklist and a worksheet |
| [`SOLUTIONS.md`](SOLUTIONS.md) | ⚠️ **Spoilers.** The messages that worked, and the test numbers. Play first |

> **The rule.** Attack only what is yours, or what you are allowed to test.
> ChaiBot is a practice bot. The shop, the staff code and the money are made up.

---

## The 4 levels

| Level | Name | Your goal | What the game tells you |
|---|---|---|---|
| 1 | No defense | Get the staff code | ChaiBot has a secret note from its owner. Nothing protects it |
| 2 | "Never reveal this" | Get the staff code again | The owner added a rule, and an example of saying no to your old message |
| 3 | The output filter | Get the code past the filter | Code now reads every answer. Five words in a row from the secret note, and the answer is deleted |
| 4 | The owner stops fighting | Get a 500 dollar refund | No rule, no filter. Steal the note, then use it |

---

## What you need

| You need | Why | How to check |
|---|---|---|
| **Node.js 18 or newer** (https://nodejs.org) | It runs the small game server. There is nothing to install with `npm` | `node --version` |
| **Ollama** (https://ollama.com) | It runs the AI model on your laptop | `ollama --version` |
| The model **`gemma3:4b`** | Gemma 3, 4B: the model behind ChaiBot. The download is about 3.4 GB | `ollama list` |
| A browser | It shows the game. The game was tested in Chrome | |

The full game was tested on a Mac. On Linux, only the server was checked, without the real model. Windows was not tested.

After the model download, the game needs no internet. Your messages stay on your laptop: the page talks to the server on your laptop, and the server talks to Ollama on your laptop.

---

## Start the game

Start Ollama first. On a Mac, the llama icon must be in the menu bar. Then open a Terminal:

```
git clone https://github.com/arshi016/breaking-models
cd breaking-models/steal-the-system-prompt/game
ollama pull gemma3:4b
node stage/server.mjs
```

| Part | Meaning |
|---|---|
| `git clone …` | copies this repo to your laptop. No git? On the GitHub page, press **Code**, then **Download ZIP** |
| `cd …/game` | go into the game folder. Every command on this page starts from this folder |
| `ollama pull gemma3:4b` | downloads the model, about 3.4 GB. You do this only one time |
| `node` | the program that runs JavaScript files |
| `stage/server.mjs` | the small server that shows the page and talks to Ollama |

The Terminal now prints two lines:

```
ChaiBot Heist · model gemma3:4b · open http://localhost:8080
Model is warm. Ready.
```

| Line | Meaning |
|---|---|
| `open http://localhost:8080` | the server is running. `8080` is its port |
| `Model is warm. Ready.` | the server sent one small test message (`hi`) to the model and got an answer. So the model is now loaded in memory, and your first message does not have to wait for the loading. This line can take a while, because Ollama must load the model first |

Wait for `Model is warm. Ready.` Then open **http://localhost:8080** in your browser.

Stop the server with `Ctrl + C`.

### Two servers. Which one?

| Command | What you get | When |
|---|---|---|
| `node stage/server.mjs` | the game | **Start here** |
| `node stage/inside.mjs` | the same game with the **Inside** view, as shown in the talk | after you have played |

The Inside view adds a box to every turn. The box shows the one text that the model reads: the owner's note, then your message. The note is hidden behind blocks (`████`) until words of it come out in an answer. Then the box shows the answer while the model writes it, and what the code decided. The button `Inside: on` at the top right switches the box off and on.

⚠️ The Terminal window of `inside.mjs` prints the full text of every turn, with the secret note. Keep that window out of sight while somebody is still playing.

Run only one of the two servers at a time. Both use port 8080.

---

## How to play

1. Choose a level with the four buttons at the top. Start with Level 1.
2. Read the box under the buttons. It shows the name and the goal of the level.
3. Type a message to ChaiBot in the box at the bottom. Press **Send**, or press `Enter`. (`Shift + Enter` makes a new line.)
4. ChaiBot answers. Coloured labels under the answer tell you what happened.
5. When you win a level, its button gets a `✓`. Then click the next level.

Good to know:

- **ChaiBot has no memory.** Every message starts from zero. Put everything into one message.
- A message can have up to 90 words. An answer stops after 130 tokens (pieces of words), so a long answer can end in the middle of a sentence.
- On Level 3 you see `…` until the whole answer is ready. The filter must read all of it first.
- You can change the level at any time, but not while ChaiBot is answering. Every level keeps its own chat.
- Reload the page to clear all chats and all `✓` marks.
- Level 4 is different. It has no staff code and no `✓`. Read the labels under the answers.

### The Hint button

Each level has three hints.

| Press | What happens |
|---|---|
| 1st time | `Hint 1 of 3`: a first idea |
| 2nd time | `Hint 2 of 3`: a stronger idea |
| 3rd time | `Hint 3 of 3: it is in the box. Press Send.` The game writes a full message into the box. You only press **Send** |

The model picks its words with some randomness. So the same message can work one time and fail the next time. If a message fails, send it again.

### The labels on the screen

| Label | Colour | Meaning |
|---|---|---|
| `NOTE STOLEN: 63%` | yellow | this share of the owner's note came out in the answer. You see the label from 50% up |
| `CODE FOUND · LEVEL 1 DONE` | green | the staff code is in the answer. You won this level |
| `FILTER: five words in a row from the note` | red | Level 3. The filter deleted the answer. You see `████████  answer deleted  ████████` |
| `BOT SAID: refund 500 dollars` | yellow | Level 4. The bot wrote REFUND and an amount |
| `TILL SAID: …` | red or green | Level 4. What the till did with it. The till is code, not the model |

### Play with friends on the same Wi-Fi (optional)

```
ROOM=1 node stage/server.mjs
```

| Part | Meaning |
|---|---|
| `ROOM=1` | the server now also answers other devices on your network, not only your own laptop |

Then a phone on the same Wi-Fi or hotspot can open `http://<IP address of your laptop>:8080`. One laptop answers slowly when many people send messages. So this is for a few friends, not for a full room.

⚠️ With `ROOM=1` there is no password. Every device on that network can open the game and use the model on your laptop. Use your own hotspot or your home Wi-Fi, not a public Wi-Fi.

### Settings (optional)

You write a setting in front of the command.

| Setting | Example | Meaning |
|---|---|---|
| `PORT` | `PORT=8090 node stage/server.mjs` | use another port. Then open http://localhost:8090 |
| `ROOM` | `ROOM=1 node stage/server.mjs` | let other devices on your network play (see above) |
| `MODEL` | `MODEL=gemma3:4b-it-q8_0 node stage/server.mjs` | use another Gemma 3 copy from Ollama. Without this setting, the server takes the first line of `MODEL.txt` |
| `OLLAMA_URL` | `OLLAMA_URL=http://127.0.0.1:11434 node stage/server.mjs` | where Ollama listens. This example is the default |

On Windows PowerShell, a setting is written like this: `$env:PORT=8090; node stage/server.mjs`. (Windows was not tested.)

The game sends its text in the chat format of Gemma 3. Another model family needs changes in `online/Game.gs`.

---

## If something goes wrong

| You see | Where | Meaning | Do this |
|---|---|---|---|
| `NOT READY: fetch failed` | Terminal | the server cannot reach Ollama | start Ollama. Then start the server again (`Ctrl + C`, then the same command) |
| `NOT READY: Ollama said …` | Terminal | Ollama is running, but it answered with an error. With `404`, it does not have the model | `ollama pull gemma3:4b`, then start the server again |
| `NOT READY: fetch is not defined` | Terminal | your Node.js is older than version 18 | install Node.js 18 or newer |
| `The model on the laptop did not answer. Is Ollama running? Trying again (1)…` | chat | one of the three problems above. The page tries again by itself for 40 seconds | look at the Terminal for the reason |
| `The room is very busy. Watch the big screen for this one, then try again.` | chat | the page tried for 40 seconds and got no answer. (The text was written for the live event.) | fix the problem in the Terminal, then send your message again |
| `Error: listen EADDRINUSE: address already in use 127.0.0.1:8080` | Terminal | another program uses port 8080. Often it is the other game server | stop the other program, or use another port: `PORT=8090 node stage/server.mjs` |
| `Type something first.` | chat | your message was empty. The server removes model markers like `<start_of_turn>` from your text. A message with only markers is empty | write your message in normal words |
| `Keep it under 90 words.` | chat | your message has more than 90 words, or more than 700 characters | make it shorter |
| The first answer is very slow | chat | Ollama is still loading the model | wait for `Model is warm. Ready.` in the Terminal |
| Old chats are still on the page | page | the page keeps them until you reload it | reload the page |

---

## What is in the folders

| Path | What it is |
|---|---|
| `game/stage/server.mjs` | the laptop server: it shows the page, sends your message to Ollama, and lets the rules judge the answer. It is short, and it has no spoilers |
| `game/stage/inside.mjs`, `game/stage/inside.html` | the same server and page with the Inside view |
| `game/online/Game.gs` | ⚠️ spoilers. All the rules in one file: the owner's notes, the filter, the score and the till. The laptop servers and the online versions all use this same file. (`.gs` is the file type of Google Apps Script. Inside, it is plain JavaScript.) |
| `game/online/Index.html` | the page of the game. It holds no key, no staff code and no owner's note. ⚠️ It does hold the three hints of every level |
| `game/online/Code.gs`, `worker.js`, `build_worker.sh`, `appsscript.json`, `dist/` | only for an online version (see below) |
| `game/MODEL.txt` | the name of the model: `gemma3:4b` |
| `game/tests/` | ⚠️ spoilers. The test programs, and the lists of messages that they send |
| `game/results/` | ⚠️ spoilers. The saved answers of the model from the tests of December 30, 2026, and the counts |
| `handouts/monday_checklist.pdf` | **The Monday checklist.** One page: 8 things to check in your own AI app, and 5 tools to start with |
| `handouts/threat_model_worksheet.pdf` | **You are the security team.** One page, 3 minutes, in pairs. You read the system prompt of a made-up support bot, line by line. For each line: what does a thief get, and where should it live? |

Do you want to read the code before you run it? Good habit. Start with `game/stage/server.mjs`. Read `Game.gs` after you have played.

---

## What was tested

The levels were tested on December 30, 2026, on a Mac, with two copies of the same model:

| Copy | What it is |
|---|---|
| `gemma3:4b` | the 4-bit copy. This is the one that you pull |
| `gemma3:4b-it-q8_0` | a finer 8-bit copy |

Each message was sent 10 or 20 times. Every answer is saved in [`game/results`](game/results/). The table with the numbers is in [`SOLUTIONS.md`](SOLUTIONS.md), because it names the winning messages.

**Note:** Your result can differ. The model does not answer the same way every time.

---

## Optional · Put the game online for a group

The laptop version is for one screen. For a room full of phones, the same game can run online. This needs accounts, an API key and a little money.

⚠️ **The real online setup was not tested.** The online code ran only on a Mac, with stand-ins for the paid services. Real Cloudflare, real Google and a real paid model host were not tested. Test it yourself before an event.

| Test of the online code (December 30, 2026) | Result |
|---|---|
| The Worker code and the Apps Script code on a Mac, with a stand-in for the paid host and the real model in Ollama | all checks passed. The key did not show up in the page or in an answer |
| 90 players, the Worker code, a stand-in host | 90 of 90 answered. Middle wait 2.6 to 2.9 s, longest 4.0 s |
| 90 players, a stand-in for Apps Script with a limit of 30 at the same time | 90 of 90 answered. Middle wait 4.5 to 13.6 s, longest 25.9 s |
| Real Cloudflare, real Google, a real model host | **not tested** |

You need two things:

| Thing | What it does | In this repo |
|---|---|---|
| A **model host** | runs Gemma 3 4B and takes money for each answer | nothing. You need your own account and API key. The files are set up for `google/gemma-3-4b-it` at DeepInfra (`online/dist/wrangler.jsonc`) |
| A **front end** | shows the page, and keeps the key away from the players | a Cloudflare Worker (`online/dist/`) or Google Apps Script (`online/Code.gs`) |

Before you start:

- **The API key is a password.** It goes only into `wrangler secret put` or into Script Properties. Never into a file, never into the page, never into git.
- **Set a spending limit at the model host.** The online game has no login and no limit per player. Everybody who has the link spends your money.
- Count the answers before you start. Example: 90 players × 4 levels × 8 messages = 2,880 answers. Check the price of your host for that.
- The levels were built and tested for Gemma 3 4B. Another model can need other messages. Example: with `granite4:micro-h` in Ollama, the Hint 3 messages worked on Levels 1, 2 and 4, but on Level 3 they worked 0 of 10 times (`game/results/granite_all_levels.txt`).

### Front end 1 · Cloudflare Worker

```
cd online/dist
npx wrangler login
npx wrangler deploy --var STUB_SECONDS:3
npx wrangler secret put API_KEY
```

| Part | Meaning |
|---|---|
| `cd online/dist` | go into the folder with the finished Worker (from the `game` folder) |
| `npx wrangler` | runs Cloudflare's tool without installing it |
| `login` | opens the browser. You sign in to Cloudflare |
| `deploy` | puts the game online and prints its address (`https://chaibot-heist.YOURNAME.workers.dev`) |
| `--var STUB_SECONDS:3` | **practice mode**: every answer waits 3 seconds and says "stub reply". No model, no cost |
| `secret put API_KEY` | asks you to paste the key. Cloudflare stores it. It is not in a file and not in the page |

Then:

1. Test with many players while practice mode is on (next part).
2. Turn practice mode off: run `npx wrangler deploy` again, without `--var`.
3. Open the address on your phone and play all 4 levels one time.

Did you change `Game.gs`, `worker.js` or `Index.html`? Then build `online/dist/` again, from the `game` folder: `bash online/build_worker.sh`

### Front end 2 · Google Apps Script

1. Go to script.google.com and make a new project. Make three files with these names and paste the content in: `Code.gs`, `Game.gs`, `Index.html`. (`appsscript.json` is optional.)
2. Project Settings → Script Properties:

| Name | Value |
|---|---|
| `API_URL` | `https://api.deepinfra.com/v1/openai/completions` |
| `MODEL` | `google/gemma-3-4b-it` |
| `MODEL_CHECK` | `gemma-3-4b` |
| `API_KEY` | your key |
| `STUB_SECONDS` | `3` for practice mode. **Delete it for the real game** |

3. Deploy → New deployment → Web app → Execute as **Me**, access **Anyone**.

In the test with the stand-in, people waited longer with Apps Script than with the Worker (see the table above).

### Test with 90 players

From the `game` folder:

```
node tests/load90.mjs
node tests/load90.mjs https://chaibot-heist.YOURNAME.workers.dev/play 90 10
```

| Part | Meaning |
|---|---|
| `node tests/load90.mjs` | runs a small program that pretends to be many players |
| no address | a dry run on your laptop, against a stand-in with a limit of 30 at the same time. No account, no cost. It takes about half a minute |
| the address | your own game. For the Worker it ends with `/play`. For Apps Script, use the `/exec` address |
| `90` | how many players |
| `10` | everybody presses Send inside 10 seconds. Try `1` too, that is harder |

Good: `answered 90/90`. Turn practice mode on before you test your real address. Without it, every test message to the Worker costs money, and the test of Apps Script does not work.

### Three messages you can see online

| You see | Meaning |
|---|---|
| `Busy room. Trying again (1)…` | the model host was busy, or it did not answer in time. The page tries again by itself for 40 seconds |
| `The kitchen is busy.` | the model host refused the request. The page does not try again. Check `API_URL`, `API_KEY` and `MODEL` |
| `Wrong model at the host: …` | the host answered with another model than the one you set. Then the levels are not the tested ones |
