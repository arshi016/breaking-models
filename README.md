# Breaking Models

Hands-on labs from my **"Breaking Models"** talks on AI security. One folder per topic.

| Topic | What it covers |
|---|---|
| [`ai-supply-chain-attacks`](ai-supply-chain-attacks/) | Poisoned model files, CI pipeline injection, exposed Ray, malicious MCP servers |
| [`unbounded-consumption`](unbounded-consumption/) | OWASP LLM06: ReDoS, LLMjacking, thinking-token bills, characters vs tokens |

All labs run on localhost with harmless payloads (`echo PWNED`, `whoami`, a fake key).
Read the code before you run it. Each lab is only a few lines.
