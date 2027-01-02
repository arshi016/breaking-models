# Breaking Models

Hands-on labs from my **"Breaking Models"** talks on AI security. One folder per topic.

| Topic | What it covers |
|---|---|
| [`ai-supply-chain-attacks`](ai-supply-chain-attacks/) | Poisoned model files, CI pipeline injection, exposed Ray, malicious MCP servers |
| [`unbounded-consumption`](unbounded-consumption/) | OWASP LLM06: ReDoS, LLMjacking, thinking-token bills, characters vs tokens |
| [`banned-by-claude`](banned-by-claude/) | Can a text file stop an AI? LICENSE vs CLAUDE.md vs a hook, and a README that switches your model |
| [`steal-the-system-prompt`](steal-the-system-prompt/) | ChaiBot Heist, a 4-level game: get a chat bot's secret system prompt out, past a "never reveal" rule and an output filter. Runs on your laptop with Ollama |

All labs run on localhost with harmless payloads (`echo PWNED`, `whoami`, a fake key).
Read the code before you run it. Each lab is only a few lines.
