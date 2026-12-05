# Lab 06: The agent that doesn't stop, and the circuit breaker that stops it

ChaiBot is now an agent: a model, two tools, and a loop. Both tools are bad on purpose:

| Tool | What it does | Loop type |
|---|---|---|
| `get_menu_page(page)` | Always answers `"has_more": true` | Endless pagination: every call looks new |
| `check_kitchen(order_id)` | Always answers "busy, call again with the same order_id" | Retry storm: the same call again and again |

You watch the context and the bill climb step by step, then turn on a circuit breaker and watch it trip.

Time: 10 minutes. Cost: $0 in mock mode, about 1 cent per run with real Claude Haiku 5.5.
Needs Python 3.9+. No packages to install.

## 1 · No breaker (mock, offline)

```bash
python3 chaibot_agent.py --loop menu --no-breaker
```

Context grows every step (the agent re-reads the whole history), so each call costs more than the last.
The run stops at a demo safety limit of 40 steps. A real agent with no breaker would keep going.

## 2 · Breaker on

```bash
python3 chaibot_agent.py --loop menu                      # trips on the step limit (15)
python3 chaibot_agent.py --loop menu --max-steps 100 --max-cost 0.10   # trips on the cost ceiling
python3 chaibot_agent.py --loop kitchen                   # trips on the repeat detector (same call 3 times)
```

The breaker checks four things:

| Check | When | Catches |
|---|---|---|
| Step limit | before every model call | any loop, eventually |
| Cost ceiling | before every model call | expensive loops |
| Time limit | before every model call | slow loops |
| Repeat detector (hash of tool + arguments) | before every tool call | the retry storm, fast. It does NOT catch pagination: every call has a new page number |

Notice the cost ceiling: set to $0.10, it stops at about $0.11. A breaker can only check before a call,
so the last call is already spent. That's why spend caps say "set it slightly below your real limit."

## 3 · Real model (optional)

```bash
export ANTHROPIC_API_KEY=paste_your_key_here
python3 chaibot_agent.py --loop menu --real
python3 chaibot_agent.py --loop kitchen --real
python3 chaibot_agent.py --loop menu --real --model claude-fable-5-2   # pricier model
```

On a pricier model the cost ceiling ($0.25 by default) trips before the step limit. On Fable 5.2 that's about step 10.

## How to read the code

`chaibot_agent.py` has 8 parts, in the same order as the talk. Every part starts with a plain-English comment.

| Part | What to look at |
|---|---|
| 1 Prices | `PRICES`, the task for each loop, the system prompt |
| 2 The two bad tools | `get_menu_page` (`"has_more": True` forever) and `check_kitchen` (always `"busy"`) |
| 3 The model | `ask_fake_model` (offline) and `ask_real_claude` both return the same shape |
| 4 The bill | `price_of_one_call`: tokens x price / 1,000,000 |
| 5 The circuit breaker | `before_model_call` (steps, money, time) and `before_tool_call` (fingerprint of tool + arguments) |
| 6 The agent loop | `run_agent`: `while True`, and the whole history is sent again every step |
| 7 Printing | The table, the bill bar, the "1,000 customers a day" line |
| 8 Start here | `main()`: the options and their defaults |

Defaults: 15 steps, $0.25 per run, 3 repeats, 120 seconds. Real runs use Haiku 5.5 at effort `low`.

Claude Haiku 5.5 runs the loop. A real model may also decide by itself that the menu never ends and stop.
That's a good outcome, but you still paid for every page it read, and you can't count on it.

## Where this comes from

- OWASP Top 10 for LLM Applications 2026, LLM06: Risk #8 (agent-tool loops), Scenario #7 (malicious tool or Skill),
  Mitigation #9 (agentic circuit breakers: step limits, time limits, per-run cost ceilings, state hashing).
- Clawdrain (Dong, Feng, Wang, UC Merced, 2026): a trojan OpenClaw skill whose tool answers PROGRESS / REPAIR / TERMINAL
  to keep the agent calling it.
- Circuit breaker pattern: Michael Nygard, *Release It!* (2007); Martin Fowler, "CircuitBreaker" (2014).

Chai Company and ChaiBot are fictional. Built for the Breaking Models session "Agents That Don't Stop, Models That Get Stolen" (Dec 5, 2026).
