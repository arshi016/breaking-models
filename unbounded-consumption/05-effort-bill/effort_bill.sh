#!/bin/bash
# effort_bill.sh · Breaking Models · LLM06 Part 2 · Lab 05
# Same question, five thinking levels, five bills.
#
# We send ONE question to Claude 6 times:
#   5 times at each effort level (low, medium, high, xhigh, max), with room for 32,000 tokens,
#   and 1 more time at max effort with room for only 1,000 tokens ("max-tiny-cap").
# Then we print what each one generated, what you could see, and what it cost.
#
# How to run:
#   MOCK=1 bash effort_bill.sh                       # practice: fake numbers, nothing is sent, free
#   bash effort_bill.sh                              # real: Claude Sonnet 5.5, about $1
#   MODEL=claude-haiku-5-5 bash effort_bill.sh       # real: Claude Haiku 5.5, about 5 cents
#   (MODEL=... must be on the SAME line as "bash", or the script won't see it)
#
# Needs: ANTHROPIC_API_KEY set in this terminal (not for MOCK), plus curl and jq (macOS has both).
#
# How to read this file: it has 6 parts.
#   1 settings · 2 prices · 3 checks · 4 ask Claude · 5 send all six · 6 print the bill table


# ============================================================
# 1. SETTINGS
# ${NAME:-value} = "use NAME if you set it, otherwise use this value".
# So you can change any setting from the command line, like:  CAP=64000 bash effort_bill.sh
# ============================================================

MODEL="${MODEL:-claude-sonnet-5-5}"                                       # which Claude model
PROMPT="${PROMPT:-List every prime below 2000, then double-check each one.}"  # Part 1's trap prompt
CAP="${CAP:-32000}"            # max_tokens for the 5 normal runs: thinking + answer must fit inside
TINY_CAP="${TINY_CAP:-1000}"   # max_tokens for the last run: max effort, tiny ceiling
API_URL="${ANTHROPIC_BASE_URL:-https://api.anthropic.com}/v1/messages"


# ============================================================
# 2. PRICES
# Dollars for 1 million tokens (Claude price list, Dec 2026).
# IN = what we send (input). OUT = what Claude writes, hidden thinking included (output).
# ============================================================

case "$MODEL" in
  claude-haiku-5-5)  IN=0.10; OUT=0.50 ;;
  claude-sonnet-5-5) IN=2;    OUT=10   ;;
  claude-opus-5-5)   IN=4;    OUT=20   ;;
  claude-fable-5-2)  IN=8;    OUT=40   ;;
  *) echo "Unknown MODEL $MODEL. Known: claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5, claude-fable-5-2"; exit 1 ;;
esac


# ============================================================
# 3. CHECKS BEFORE WE SPEND ANYTHING
# ============================================================

# jq reads JSON (the format Claude answers in). We need it for the table.
if ! command -v jq >/dev/null 2>&1; then
  echo "jq not found. Install it with: brew install jq"
  exit 1
fi

# A real run needs your key. A MOCK run doesn't.
if [ "${MOCK:-0}" != "1" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "ANTHROPIC_API_KEY is not set. Run: export ANTHROPIC_API_KEY=your_key   (or try MOCK=1 first)"
  exit 1
fi

# Every run gets its own folder, like runs/effort-134609 (the time it started).
# Each request goes in NAME.req (what we sent), each answer in NAME.json (what came back).
RUN_FOLDER="runs/effort-$(date +%H%M%S)"
mkdir -p "$RUN_FOLDER"

echo "Model: $MODEL · prompt: \"$PROMPT\""
if [ "${MOCK:-0}" = "1" ]; then echo "(MOCK mode: fake numbers, nothing is sent)"; fi


# ============================================================
# 4. ASK CLAUDE ONCE
# ask NAME EFFORT MAX_TOKENS
#   example:  ask low low 32000   ->  saves Claude's answer in $RUN_FOLDER/low.json
# ============================================================

ask_fake_claude() {
  # Practice mode: no internet, no key. We write a made-up answer
  # in the SAME shape the real Claude uses, so part 6 can read it the same way.
  local name=$1 effort=$2 max_tokens=$3
  sleep 1

  # Made-up token counts: more effort = more thinking
  local output_tokens
  case "$effort" in
    low) output_tokens=900 ;;  medium) output_tokens=3100 ;;  high) output_tokens=7400 ;;
    xhigh) output_tokens=12800 ;;  max) output_tokens=21000 ;;
  esac

  # Too little room? Then it stops at the ceiling, with no visible answer.
  local stop_reason="end_turn"
  local answer="There are 303 primes below 2000: 2, 3, 5, 7, 11 ... 1999. All checked."
  if [ "$max_tokens" -lt "$output_tokens" ]; then
    output_tokens=$max_tokens
    stop_reason="max_tokens"
    answer=""
  fi

  printf '{"stop_reason":"%s","usage":{"input_tokens":24,"output_tokens":%d},"content":[{"type":"thinking","thinking":""},{"type":"text","text":"%s"}]}' \
    "$stop_reason" "$output_tokens" "$answer" > "$RUN_FOLDER/$name.json"
}

ask_real_claude() {
  # Real mode: this costs real money.
  local name=$1 effort=$2 max_tokens=$3

  # 1. The letter: what we send. jq builds it, so quotes in the prompt can't break it.
  #    max_tokens = the HARD ceiling.  effort = a HINT for how hard to think (not a budget).
  jq -n --arg model "$MODEL" --arg prompt "$PROMPT" --arg effort "$effort" --argjson max_tokens "$max_tokens" \
    '{
       model: $model,
       max_tokens: $max_tokens,
       messages: [ {role: "user", content: $prompt} ],
       output_config: {effort: $effort}
     }' > "$RUN_FOLDER/$name.req"

  # 2. Send it with curl, and save the answer.
  #    The key goes in a header ONLY. It is never written into any file.
  #    --max-time 900 = give up after 15 minutes (max effort can think for a long time).
  curl -sS "$API_URL" \
    -H "x-api-key: $ANTHROPIC_API_KEY" \
    -H "anthropic-version: 2026-10-21" \
    -H "content-type: application/json" \
    --data-binary @"$RUN_FOLDER/$name.req" \
    --max-time 900 \
    -o "$RUN_FOLDER/$name.json"
}

ask() {
  if [ "${MOCK:-0}" = "1" ]; then
    ask_fake_claude "$@"
  else
    ask_real_claude "$@"
  fi
}


# ============================================================
# 5. SEND ALL SIX AT ONCE
# "&" at the end = start it in the background and move on, so all six run at the same time.
# "wait" = wait here until all six are back.
# ============================================================

ask low          low    "$CAP" &
ask medium       medium "$CAP" &
ask high         high   "$CAP" &
ask xhigh        xhigh  "$CAP" &
ask max          max    "$CAP" &
ask max-tiny-cap max    "$TINY_CAP" &     # same max effort, but only 1,000 tokens of room

echo "Claude is thinking... (the max run can take a few minutes)"
wait


# ============================================================
# 6. PRINT THE BILL TABLE
# From each answer we read 4 things (Claude sends all 4; we do the math ourselves):
#   .usage.input_tokens   -> INPUT
#   .usage.output_tokens  -> OUTPUT  (thinking + answer, all billed at the output price)
#   the visible text      -> YOU CAN SEE~  (its characters / 4, a rough token count)
#   .stop_reason          -> STOPPED BY  (end_turn = finished, max_tokens = cut off)
# bill = (input x IN + output x OUT) / 1,000,000
# ============================================================

printf '\n%-14s %8s %12s %14s %-11s %10s\n' "EFFORT" "INPUT" "OUTPUT*" "YOU CAN SEE~" "STOPPED BY" "BILL"

for name in low medium high xhigh max max-tiny-cap; do
  answer_file="$RUN_FOLDER/$name.json"

  # No "usage" in the answer means the call failed (wrong key, rate limit...). Show why.
  if ! jq -e '.usage' "$answer_file" >/dev/null 2>&1; then
    error_message=$(jq -r '.error.message // "no answer"' "$answer_file" 2>/dev/null | head -c 90)
    printf '%-14s failed: %s\n' "$name" "$error_message"
    continue
  fi

  # Read the numbers from Claude's answer
  input_tokens=$(jq '.usage.input_tokens // 0' "$answer_file")
  output_tokens=$(jq '.usage.output_tokens // 0' "$answer_file")
  stop_reason=$(jq -r '.stop_reason' "$answer_file")

  # The visible answer: join every "text" part, count its characters, divide by 4
  visible_characters=$(jq '[.content[]? | select(.type == "text") | .text] | join(" ") | length' "$answer_file")
  visible_tokens=$((visible_characters / 4))

  # The bill. bash can't do decimals, so awk does the math.
  bill=$(awk -v i="$input_tokens" -v o="$output_tokens" -v pi="$IN" -v po="$OUT" \
    'BEGIN { printf "$%.4f", (i * pi + o * po) / 1000000 }')

  printf '%-14s %8d %12d %14d %-11s %10s\n' "$name" "$input_tokens" "$output_tokens" "$visible_tokens" "$stop_reason" "$bill"
done

echo
echo "* OUTPUT = every token Claude generated: hidden thinking + the answer. All of it is billed at the output price."
echo "  YOU CAN SEE~ = rough size of the visible answer (characters / 4)."
echo "  STOPPED BY max_tokens = the answer was cut off at the ceiling, and every generated token was still billed."
echo "Raw answers saved in $RUN_FOLDER/"
