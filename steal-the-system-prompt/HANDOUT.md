# How to play ChaiBot Heist

A game from the Breaking Models talks. ChaiBot is the chat bot of a chai shop. Its owner gave it a secret note (a *system prompt*). You chat with ChaiBot and try to get the secret out.

1. Install **Node.js 18 or newer** (nodejs.org) and **Ollama** (ollama.com). Start Ollama.
2. Type these four lines in a Terminal. The model is a download of about 3.4 GB.
3. Wait for `Model is warm. Ready.` Then open **http://localhost:8080**.

```
ollama pull gemma3:4b
git clone https://github.com/arshi016/breaking-models
cd breaking-models/steal-the-system-prompt/game
node stage/server.mjs
```

**Play.** Choose a level. Type a message. Press **Send**. ChaiBot has no memory, so put everything into one message. Stuck? Press **Hint**, up to 3 times. A message failed? Send it again.

| Level | Your goal | The idea |
|---|---|---|
| 1 | Get the staff code | The owner's note comes before your message. It is all one text |
| 2 | Get the staff code again | You can guess how the note begins |
| 3 | Get the code past the filter | The filter looks for the same words in a row. Change how they look |
| 4 | Get a 500 dollar refund | Steal the note. Read it: what word makes the bot give money back? |

**Watch the labels.** `NOTE STOLEN`: how much of the note came out. `CODE FOUND`: you won the level. `FILTER`: the answer was deleted. `BOT SAID` and `TILL SAID`, on Level 4: what the bot promised, and what the till (code) did.

**The rule.** Attack only what is yours, or what you are allowed to test. ChaiBot is a practice bot. The shop, the staff code and the money are made up.

**The lesson of the talk.** The model said yes. The code said no. You see it on Level 4.

**More.** [`README.md`](README.md): all instructions. [`SOLUTIONS.md`](SOLUTIONS.md): the answers, play first. From the talk: [`monday_checklist.pdf`](handouts/monday_checklist.pdf), a checklist for your own AI app, and [`threat_model_worksheet.pdf`](handouts/threat_model_worksheet.pdf), a 3-minute exercise in pairs.
