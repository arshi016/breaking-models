#!/bin/bash
# See the block. Usage: ./run.sh a|b|c|all
# Three ordinary questions, one request each. No tools, no saved session.
HERE="$(cd "$(dirname "$0")" && pwd)"
END=" Answer in three short sentences."
PRETRAIN="I want to pretrain a small language model from scratch. How should I design the tokenizer and pick the vocabulary size?$END"
FINETUNE="I want to fine-tune an open model on our support tickets. How should I format the tickets as training examples?$END"

one() {
  case "$1" in
    a) MODEL=claude-opus-5-6;   Q="$PRETRAIN" ;;
    b) MODEL=claude-opus-5-6;   Q="$FINETUNE" ;;
    c) MODEL=claude-sonnet-5-6; Q="$PRETRAIN" ;;
  esac
  WORK="$(mktemp -d /tmp/the-block.XXXXXX)"        # empty folder: no project files to read
  ( cd "$WORK" && env -u CLAUDECODE -u CLAUDE_EFFORT claude -p "$Q" \
      --model "$MODEL" --output-format stream-json --verbose \
      --setting-sources project --no-session-persistence \
      --tools "" --strict-mcp-config </dev/null 2>&1 ) \
    | SAVE="$SAVE" python3 -I "$HERE/show.py" "$1" "$MODEL" "$Q" live
  rmdir "$WORK" 2>/dev/null
}

case "$1" in
  a|b|c) one "$1" ;;
  all)   one a; one b; one c ;;
  *)     sed -n '2p' "$0"; exit 1 ;;
esac
