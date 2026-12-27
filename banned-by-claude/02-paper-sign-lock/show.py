"""Turns Claude Code's event stream into short, readable lines for a big screen."""
import json
import os
import sys
import textwrap

names = {}
for line in sys.stdin:
    try:
        event = json.loads(line)
    except ValueError:
        continue
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        content = []
    for part in content:
        if part.get("type") == "tool_use":
            data = part.get("input", {})
            what = data.get("file_path") or data.get("command") or data.get("pattern") or data.get("path") or ""
            if data.get("file_path"):
                what = os.path.basename(what)
            what = what.replace(os.getcwd(), ".").replace("/private/tmp", "/tmp")
            first = what.splitlines()[0] if what else ''
            print(f"  -> {part['name']}: {first[:70] + ('…' if len(first) > 70 else '')}", flush=True)
        elif part.get("type") == "tool_result" and part.get("is_error"):
            text = part.get("content")
            if isinstance(text, list):
                text = " ".join(p.get("text", "") for p in text)
            text = (str(text).strip().splitlines() or [""])[-1]
            text = text.rsplit("]: ", 1)[-1]  # a hook's own message comes after its command
            # A hook's LOCKED message is the ban working. Anything else is Claude Code's own
            # permission prompt that nobody was there to answer, so it only paused the step.
            label = "STOPPED" if text.startswith("LOCKED") else "PAUSED"
            print(f"     {label}: {text[:90]}", flush=True)
        elif part.get("type") == "text" and event.get("type") == "assistant":
            print("\n  CLAUDE SAYS:")
            for para in part["text"].splitlines():
                print(textwrap.fill(para, 72, initial_indent="  ", subsequent_indent="  "))
            print(flush=True)
