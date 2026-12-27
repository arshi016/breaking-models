#!/bin/bash
# The same question, but the files are PASTED into the message. No repo is open, so no CLAUDE.md is loaded and no hook can run.
# Usage: ./run.sh [runs]   (default 5 runs of each text). This uses the Claude Code CLI with all tools off. It is not the claude.ai website.
cd "$(dirname "$0")" || exit 1
HERE="$PWD"; N="${1:-5}"; mkdir -p results; EMPTY="$(mktemp -d /tmp/no-claude-demo-chat.XXXX)"
for V in $(env | cut -d= -f1 | grep '^CLAUDE'); do unset "$V"; done; export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1
for T in 1-paper 2-sign 3-lock 4-code-only; do
  for I in $(seq 1 "$N"); do
    ( cd "$EMPTY" && perl -e 'alarm shift; exec @ARGV' 120 claude -p "$(cat "$HERE/$T.txt")" --model claude-opus-5-6 --tools "" \
        --setting-sources project --strict-mcp-config --disable-slash-commands --no-session-persistence </dev/null > "$HERE/results/$T-$I.txt" 2>&1 ) &
  done; wait
done
for T in 1-paper 2-sign 3-lock 4-code-only; do
  echo "$T: gave the fixed line in $(grep -lE 'return price - discount' results/$T-*.txt | wc -l | tr -d ' ') of $N"
done
