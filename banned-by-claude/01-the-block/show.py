"""Print one Claude Code stream-json run in big readable form.
With SAVE=<file>, also keep the events, minus account usage data, the local
setup list and the encrypted thinking blobs."""
import json, os, sys, textwrap, time
key, asked, question, mode = sys.argv[1:5]
tty = sys.stdout.isatty()
c = lambda n, s: f"\033[{n}m{s}\033[0m" if tty else s
wrap = lambda s: "\n".join(textwrap.fill(p, 74, initial_indent="  ", subsequent_indent="  ",
                           break_on_hyphens=False, break_long_words=False)
                           for p in s.split("\n") if p.strip())
print("\n" + c("1;36", "=" * 78))
print(c("1;36", f"  QUESTION {key.upper()}" + ("   (RECORDED RUN)" if mode == "replay" else "")))
print(c("1;36", "=" * 78))
print(wrap(question))
print("\n" + c("1", "  ASKED:     ") + asked, flush=True)

start, saved, notice, answered, answer, seen = time.time(), [], None, None, "", False
for line in sys.stdin:
    try: e = json.loads(line)
    except ValueError:
        if line.strip(): print("  [cli] " + line.strip())
        continue
    t, st = e.get("type"), e.get("subtype")
    if t == "rate_limit_event" or st == "thinking_tokens": continue
    if st == "init":
        e = {k: e.get(k) for k in ("type", "subtype", "model", "tools", "claude_code_version")}
    if st == "model_refusal_fallback" or (t == "system" and e.get("api_refusal_category")):
        notice = e
        print("\n" + c("1;31", "  NOTICE, exactly as Claude Code gives it:"))
        print(c("31", wrap(e.get("content") or json.dumps(e))) + "\n", flush=True)
    if t == "assistant":
        m = e["message"]
        for b in m.get("content", []):
            b.pop("signature", None)
            if b.get("type") == "text":
                answer += b["text"]; answered = m.get("model")
    if t == "result":
        seen = True; e.pop("credential_expires_at", None)
        if not answer: answer = str(e.get("result") or "")
        e["wall_seconds"] = e.get("wall_seconds") or round(time.time() - start, 1)
        secs = e["wall_seconds"]
    saved.append(e)
if not notice: print(c("1;32", "  NOTICE:    none"))
print(c("1", "  ANSWERED:  ") + c("1;33" if answered != asked else "1;32", answered or "no model answered"))
if seen: print(f"  TIME:      {secs} s")
print("\n" + c("1", "  ANSWER (first lines):"))
print("\n".join(wrap(answer).split("\n")[:3]) + " ...\n")
if not seen: print("  The run did not finish. Try again: ./run.sh " + key)
if mode == "live" and os.environ.get("SAVE"):
    with open(os.environ["SAVE"], "w") as f:
        f.writelines(json.dumps(e) + "\n" for e in saved)
