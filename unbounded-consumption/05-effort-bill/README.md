# Lab 05: Same question, five thinking levels, five bills

Part 1's trap prompt, sent to Claude at every **effort** level. You see how many tokens each level
generates, how much of that you can actually see, and what each one costs.

Time: about 5 minutes. Cost: about $1 on Claude Sonnet 5.5, about 5 cents on Haiku 5.5.

> **Safety.** Your API key is a password. Keep it in your terminal only: never in a file you share,
> never in git, never on a screen you record.

## Three words

| Word | Meaning |
|---|---|
| Effort | How hard Claude works on a request: `low`, `medium`, `high`, `xhigh`, `max`. It is a hint, not a hard budget |
| Thinking | Claude's hidden rough work before it answers. Billed as **output** tokens, even when you don't see it |
| max_tokens | The only hard ceiling. Thinking + answer must fit inside it. If Claude hits it, the answer is cut off and every token is still billed |

## Practice run (no key, fake numbers)

```bash
MOCK=1 bash effort_bill.sh
```

## The real thing

```bash
export ANTHROPIC_API_KEY=paste_your_key_here     # this terminal only
bash effort_bill.sh                              # Claude Sonnet 5.5
MODEL=claude-haiku-5-5 bash effort_bill.sh       # cheaper
```

Put `MODEL=...` on the **same line** as `bash`. On a line of its own, the script never sees it and uses Sonnet.
Models: `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-fable-5-2`.

## How to read the code

`effort_bill.sh` has 6 parts, each with a plain-English comment on top:

| Part | What it does |
|---|---|
| 1 Settings | Model, prompt, `CAP` (32,000) and `TINY_CAP` (1,000). Change any of them from the command line |
| 2 Prices | Dollars per 1M tokens for each model |
| 3 Checks | jq and your key are there, before anything is spent |
| 4 Ask Claude | `ask_real_claude` builds the request with jq and sends it with curl. `ask_fake_claude` writes a made-up answer in the same shape |
| 5 Send all six | `&` starts all six at once, `wait` waits for them |
| 6 The table | Reads `usage`, `stop_reason` and the visible text from each answer. Claude never sends a price: the script does the math |

Each request is saved as `runs/.../NAME.req` and each answer as `NAME.json`. Your key is never written to a file.

## What you should see

One row per effort level, plus `max-tiny-cap`:

| Column | Meaning |
|---|---|
| OUTPUT | Every token Claude generated (thinking + answer). All billed at the output price |
| YOU CAN SEE~ | Rough size of the visible answer. The gap between this and OUTPUT is thinking you paid for and never saw |
| STOPPED BY | `end_turn` = finished. `max_tokens` = cut off at the ceiling |
| BILL | input × input price + output × output price |

- Higher effort, more thinking, bigger bill. Same prompt, same input tokens.
- `max-tiny-cap`: max effort with `max_tokens` = 1,000. It stops at 1,000 tokens, shows you little or nothing, and you pay for all 1,000.

Your numbers will differ from run to run: effort is a hint, and the model decides how long to think.

## If something goes wrong

- **401**: the key is wrong or not exported in this terminal.
- **400 about `effort`**: the model doesn't accept that level. All four current models accept all five levels (Dec 2026).
- **429**: rate limit. Wait a minute and run again.

## Where this comes from

- Claude pricing and effort docs (platform.claude.com): thinking tokens are billed as output tokens even when hidden;
  effort is "a behavioral signal, not a strict token budget"; `max_tokens` is the hard limit.
- Part 1 lab `03-bankrupt-chaibot`: the same trap prompt on Gemini.

Built for the Breaking Models session "Agents That Don't Stop, Models That Get Stolen" (Dec 5, 2026).
