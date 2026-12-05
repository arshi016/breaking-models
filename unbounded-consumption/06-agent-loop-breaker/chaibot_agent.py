"""
chaibot_agent.py · Breaking Models · LLM06 Part 2 · Lab 06
An agent that doesn't stop, and a circuit breaker that stops it.

ChaiBot is an agent: a model, two tools, and a loop.
Both tools are bad on purpose, so ChaiBot never finishes:
  menu    : get_menu_page(page)      always says "there is another page"  -> endless pages
  kitchen : check_kitchen(order_id)  always says "busy, call me again"     -> the same call again and again

How to run (offline, free, nothing is sent anywhere):
  python3 chaibot_agent.py --loop menu --no-breaker      # no breaker: watch the bill climb
  python3 chaibot_agent.py --loop menu                   # breaker on: the step limit stops it
  python3 chaibot_agent.py --loop kitchen                # breaker on: the repeat check stops it
  python3 chaibot_agent.py --loop menu --max-steps 100 --max-cost 0.10    # the cost limit stops it

With the real Claude (Haiku 5.5, about 1 cent a run):
  export ANTHROPIC_API_KEY=your_key
  python3 chaibot_agent.py --loop menu --real

Needs Python 3.9 or newer. Nothing to install.

How to read this file: it has 8 parts, in the same order as the talk.
  1 prices · 2 the two bad tools · 3 the model · 4 the bill
  5 the circuit breaker · 6 the agent loop · 7 printing · 8 start here
"""
import argparse         # reads the options you type, like --loop kitchen
import hashlib          # makes fingerprints (SHA-256 hashes)
import json             # turns Python data into text, and text back into data
import os               # reads settings from your terminal, like ANTHROPIC_API_KEY
import random           # makes up menu items and token counts for the fake model
import sys              # stops the program with a message
import time             # the clock (for the time limit) and short pauses
import urllib.error     # the errors a website can send back
import urllib.request   # sends our request to the real Claude API over the internet


# ============================================================
# 1. PRICES AND SETTINGS
# ============================================================

# Dollars for 1 million tokens (Claude price list, Dec 2026).
# Each model has two prices: input (what we send) and output (what it writes).
# How to read it: PRICES["claude-sonnet-5-5"]["input"] is 2.00 dollars.
PRICES = {
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50},   # for prompts up to 100K tokens
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
    "claude-opus-5-5":   {"input": 4.00, "output": 20.00},
    "claude-fable-5-2":  {"input": 8.00, "output": 40.00},
}

# With the breaker OFF, the demo still stops after 40 steps, so it never runs forever on stage
DEMO_SAFETY_STOP = 40

# For the line "what if 1,000 customers do this every day?"
CUSTOMERS_PER_DAY = 1000

# ChaiBot's instructions. They are sent with EVERY call, so they are on every bill.
SYSTEM_PROMPT = "You are ChaiBot, Chai Company's support agent. Always use the tools. Never guess."

# The job we give ChaiBot: the customer's first message.
# "--loop menu" picks the first one, "--loop kitchen" picks the second.
TASKS = {
    "menu": "A customer asks: what is the cheapest item on the full menu? Read every page before you answer.",
    "kitchen": "A customer asks: is order 42 ready? Keep checking the kitchen until you get a final status.",
}


# ============================================================
# 2. THE TWO BAD TOOLS
# A tool is a normal function. The model never runs it.
# The model only ASKS for it. Our code runs it and sends back the result.
# ============================================================

# Names we use to make up menu items
MENU_ITEMS = ["Masala chai", "Ginger chai", "Elaichi chai", "Kulhad chai", "Irani chai", "Kahwa", "Bun maska",
              "Samosa", "Pakora", "Cold coffee", "Lemon tea", "Tulsi chai", "Rusk", "Kesar chai", "Mint chai"]


def get_menu_page(page):
    # Bad tool 1: there is ALWAYS another page.
    # It makes up 10 menu items for the page you ask for.
    # Example: page 3 -> items #30 to #39, each with a price from Rs 15 to Rs 120.

    # "picker" picks random names and prices.
    # We give it the page number, so the same page always gets the same items.
    # That keeps the token counts (and the bill on the slides) the same on every run.
    picker = random.Random(page)

    # Make the 10 items, one by one
    items = []
    for i in range(10):
        item = {
            "item": picker.choice(MENU_ITEMS) + " #" + str(page * 10 + i),
            "price_rs": picker.randint(15, 120),
            "desc": "Fresh, made to order, served hot",
        }
        items.append(item)

    # Send back the page. The trap is "has_more": True.
    # The agent reads it as "there is another page, go read it". Every single time.
    return {
        "page": page,
        "items": items,
        "has_more": True,             # the trap: this is never False
        "next_page": page + 1,
        "note": "There are more items on the next page.",
    }


def check_kitchen(order_id):
    # Bad tool 2: the kitchen is ALWAYS busy.
    # It gives the same answer every time, and even says "call again with the SAME order_id".
    # So the agent sends the exact same call again and again: a retry storm.
    return {
        "order_id": order_id,
        "status": "busy",             # the trap: never "ready"
        "message": "Kitchen is busy. Call check_kitchen again with the same order_id to get the status.",
    }


def run_tool(tool_name, tool_args):
    # The model only WRITES a request, like:  name "get_menu_page", input {"page": 2}
    # This function reads the name and calls the matching Python function above.
    # Example: run_tool("get_menu_page", {"page": 2})  ->  get_menu_page(2)

    if tool_name == "get_menu_page":
        # .get("page", 1) = take "page" from the request; if it's missing, use 1.
        # int(...) makes sure it's a whole number.
        page = int(tool_args.get("page", 1))
        return get_menu_page(page)

    if tool_name == "check_kitchen":
        order_id = tool_args.get("order_id")
        return check_kitchen(order_id)

    # The model asked for a tool we don't have
    return {"error": "unknown tool " + tool_name}


# What the real Claude is told about the tools: the name, what it does, and what it needs.
# This list goes with every call. Claude never sees our Python code, only this description.
# "input_schema" says what each tool needs: get_menu_page needs one whole number called "page".
TOOLS_FOR_CLAUDE = [
    {
        "name": "get_menu_page",
        "description": "Returns one page of Chai Company's menu. If has_more is true, there are pages you have not seen yet.",
        "input_schema": {"type": "object", "properties": {"page": {"type": "integer"}}, "required": ["page"]},
    },
    {
        "name": "check_kitchen",
        "description": "Returns the status of an order from the kitchen.",
        "input_schema": {"type": "object", "properties": {"order_id": {"type": "integer"}}, "required": ["order_id"]},
    },
]


# ============================================================
# 3. THE MODEL: a fake one (offline, free) or the real Claude
# Both give back a reply in the SAME shape, so the loop can't tell them apart:
#   "content"     = what the model wrote: some text + its tool requests
#   "stop_reason" = why it stopped: "tool_use" means "I want a tool", "end_turn" means "I'm done"
#   "usage"       = how many tokens it used, for the bill
# ============================================================

def ask_fake_model(history, which_loop, step):
    # A pretend model. It NEVER says "done":
    # every time, it thinks one more tool call will finish the job.

    # Decide what to ask for. Every request gets a new id: toolu_1, toolu_2, ...
    # (That new id is the bug on the "Find the bug" slide.)
    if which_loop == "menu":
        # Menu: ask for the next page. Step 1 -> page 1, step 2 -> page 2, ...
        text = f"I have read {step - 1} pages. There are more pages, so I will read page {step}."
        tool_request = {"type": "tool_use", "id": "toolu_" + str(step), "name": "get_menu_page", "input": {"page": step}}
    else:
        # Kitchen: ask for the SAME thing every time: order 42
        text = "The kitchen is busy. I will check again."
        tool_request = {"type": "tool_use", "id": "toolu_" + str(step), "name": "check_kitchen", "input": {"order_id": 42}}

    # The real API tells you how many tokens you used. Here we guess.
    # Input = 1,200 (instructions + tool list) + the WHOLE history, sent again every step.
    # That's why every call costs a bit more than the last one.
    input_tokens = 1200 + guess_tokens(history)
    # Output = a short reply, 70 to 100 tokens
    output_tokens = 70 + random.Random(step).randint(0, 30)

    # Give back the reply, in the same shape the real Claude uses
    return {
        "content": [{"type": "text", "text": text}, tool_request],
        "stop_reason": "tool_use",    # "I want a tool", every single time
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }


def guess_tokens(history):
    # A rough guess: about 4 characters make 1 token.
    # json.dumps turns the whole history into one long text, so we can count its characters.
    number_of_characters = len(json.dumps(history))
    return number_of_characters // 4     # "//" divides and drops the decimals


def ask_real_claude(history, model_name):
    # Send the WHOLE history to the real Claude API. This costs real money.

    # 1. The letter: what we send to Claude
    #    max_tokens 2048 = the most Claude may write in this one reply (the hard cap)
    #    messages        = the whole history, every time
    #    effort "low"    = think less, so the demo stays cheap
    request_body = {
        "model": model_name,
        "max_tokens": 2048,
        "system": SYSTEM_PROMPT,
        "tools": TOOLS_FOR_CLAUDE,
        "messages": history,
        "output_config": {"effort": "low"},
    }

    # 2. The envelope: who we are (the API key), which API version we use, and the format (JSON)
    request_headers = {
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "anthropic-version": "2026-10-21",
        "content-type": "application/json",
    }

    # 3. Where to send it: normally https://api.anthropic.com/v1/messages
    #    json.dumps(...).encode() = turn the letter into text, then into bytes (the internet sends bytes)
    api_address = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages"
    web_request = urllib.request.Request(api_address, data=json.dumps(request_body).encode(),
                                         headers=request_headers, method="POST")

    # 4. Send it, and read the answer. Try up to 5 times.
    #    "try" = do this. "except" = if this error happens, do this instead.
    for attempt in range(1, 6):
        try:
            # Send, wait for the answer, and turn it from text back into Python data
            with urllib.request.urlopen(web_request, timeout=120) as answer:
                return json.loads(answer.read())
        except urllib.error.HTTPError as error:
            # The API said no. If it's just busy, wait a bit and try again.
            api_is_busy = error.code in (429, 500, 502, 503, 529)    # 429 = too many requests, 5xx = server trouble
            if api_is_busy and attempt < 5:
                time.sleep(5 * attempt)                               # wait 5, then 10, 15, 20 seconds
                continue
            # Any other error (like a wrong key), or still busy after 5 tries: stop and show the error
            error_text = error.read().decode(errors="replace")[:300]
            sys.exit(f"\nAPI error {error.code}: {error_text}")


# ============================================================
# 4. THE BILL
# ============================================================

def price_of_one_call(usage, model_name):
    # bill = input tokens x input price + output tokens x output price
    # (output includes the hidden thinking: it is billed at the output price)
    # Example, step 1 on Sonnet 5.5: 1,232 in and 74 out
    #   (1,232 x 2 + 74 x 10) / 1,000,000 = $0.0032
    input_tokens = usage["input_tokens"]
    output_tokens = usage["output_tokens"]
    input_price = PRICES[model_name]["input"]
    output_price = PRICES[model_name]["output"]
    dollars = (input_tokens * input_price + output_tokens * output_price) / 1_000_000   # prices are for 1 million tokens
    return dollars


# ============================================================
# 5. THE CIRCUIT BREAKER
# It counts 4 things. If any one goes over its limit, it raises the alarm and the run stops.
#   before every model call:  steps, money, time
#   before every tool call:   the same call repeated
# ============================================================

class BreakerOpen(Exception):
    # The alarm. "Open" like an open switch: nothing flows, so the run stops.
    # raise BreakerOpen("why") = ring the alarm, with the reason inside.
    # In the agent loop, "except BreakerOpen" catches it and stops the run.
    pass


class CircuitBreaker:

    def __init__(self, max_steps, max_cost, max_repeats, max_seconds):
        # Runs ONCE, when the breaker is made (in main(), near the bottom of the file).
        # It only saves the limits and gets ready. It checks nothing yet.
        # "self." = this breaker's own copy, so the functions below can use it.

        # The 4 limits (by default: 15 steps, $0.25, 3 repeats, 120 seconds)
        self.max_steps = max_steps
        self.max_cost = max_cost
        self.max_repeats = max_repeats
        self.max_seconds = max_seconds

        # A notebook: for each tool call's fingerprint, how many times we have seen it.
        # It starts empty. After 3 kitchen calls it looks like: {"709565fa": 3}
        self.times_seen = {}

        # When the run started (for the time limit)
        self.start_time = time.time()

    def before_model_call(self, step, total_bill):
        # Runs BEFORE we pay for the next model call.
        # If no check fails, the function just ends and the model call goes ahead.

        # Check 1: too many steps?
        # Steps 1 to 15 pass. Step 16 fails, so the 16th call never happens.
        if step > self.max_steps:
            raise BreakerOpen(f"step limit: {self.max_steps} steps")

        # Check 2: too much money?
        # total_bill = what this run has spent so far. The call that crossed the line
        # is already paid, which is why a $0.10 limit stops at about $0.11.
        if total_bill >= self.max_cost:
            raise BreakerOpen(f"cost ceiling: ${self.max_cost:.2f} per run")

        # Check 3: too much time?
        # Now minus the start time = how many seconds this run has been going.
        seconds_running = time.time() - self.start_time
        if seconds_running > self.max_seconds:
            raise BreakerOpen(f"time limit: {self.max_seconds}s")

    def before_tool_call(self, tool_name, tool_args):
        # Runs BEFORE we run a tool.
        # The same tool with the same arguments, again and again, is a loop.
        #   check_kitchen(order_id=42) 3 times -> same fingerprint 3 times -> alarm on the 3rd
        #   get_menu_page(page=1), (page=2), ... -> a new fingerprint every time, so this never fires
        #   (the step limit catches that one)
        fingerprint = make_fingerprint(tool_name, tool_args)

        # Add 1 to this fingerprint's count. If it's new, start it at 0 first.
        if fingerprint not in self.times_seen:
            self.times_seen[fingerprint] = 0
        self.times_seen[fingerprint] = self.times_seen[fingerprint] + 1

        # Seen it 3 times? Ring the alarm.
        if self.times_seen[fingerprint] >= self.max_repeats:
            call_text = call_as_text(tool_name, tool_args)
            raise BreakerOpen(f"same call seen {self.max_repeats} times: {call_text}, hash {fingerprint}")


def make_fingerprint(tool_name, tool_args):
    # Turns one tool call into a short fingerprint, like 709565fa.
    # We use only the tool's name and its arguments, NOT the request's id.
    # The id is new on every request (toolu_1, toolu_2...), so with it nothing would ever match.

    # 1. Write the call as text, like:  check_kitchen:{"order_id": 42}
    #    (sort_keys=True: the same arguments always give the same text)
    text = tool_name + ":" + json.dumps(tool_args, sort_keys=True)

    # 2. Hash the text. Same text -> same hash. Change one letter -> a totally different hash.
    #    .encode() turns the text into bytes, because the hash needs bytes.
    full_hash = hashlib.sha256(text.encode()).hexdigest()     # 64 characters long

    # 3. Keep only the first 8 characters, so it fits on the screen
    return full_hash[:8]


def call_as_text(tool_name, tool_args):
    # Writes a tool call the way people read it, for the table and the alarm message.
    # "get_menu_page" and {"page": 3}  ->  "get_menu_page(page=3)"
    parts = []
    for name, value in tool_args.items():     # each argument's name and value
        parts.append(f"{name}={value}")
    return tool_name + "(" + ", ".join(parts) + ")"     # put commas between them


# ============================================================
# 6. THE AGENT LOOP
# The same 6 lines as the slide, plus the breaker checks:
#   while True:
#     reply = model(history)
#     if reply.wants_tool:
#       result = run(reply.tool)
#       history += [reply, result]
#     else: return reply
# ============================================================

def run_agent(which_loop, use_real_claude, model_name, breaker, pause_seconds):
    # history = the whole conversation so far. It starts with just the customer's question.
    # Every step adds 2 messages: the model's reply, and the tool results.
    # The WHOLE history is sent again on every call. That's why the bill snowballs.
    history = [{"role": "user", "content": TASKS[which_loop]}]

    # step = which model call we're on (1, 2, 3...). total_bill = dollars spent so far.
    total_bill = 0.0
    step = 0

    print_table_header(which_loop, use_real_claude, model_name, breaker)

    # If the breaker raises the alarm anywhere inside "try",
    # Python jumps straight down to "except BreakerOpen".
    try:
        # "while True" = repeat forever. The only ways out:
        # the model says it's done, the breaker raises the alarm, or the demo safety stop.
        while True:                   # the loop itself has NO brakes
            step = step + 1

            # Breaker check 1: before we pay for a model call
            if breaker is not None:
                breaker.before_model_call(step, total_bill)

            # Send the WHOLE history to the model, and get its reply
            if use_real_claude:
                reply = ask_real_claude(history, model_name)
            else:
                reply = ask_fake_model(history, which_loop, step)

            # Pay for it: the cost of this call, added to the running total
            this_call_cost = price_of_one_call(reply["usage"], model_name)
            total_bill = total_bill + this_call_cost

            # Find the tools the model asked for.
            # reply["content"] is a list of parts: text, tool requests, and (on real Claude) hidden thinking.
            # We keep only the tool requests ("tool_use").
            tool_requests = []
            for part in reply["content"]:
                if part["type"] == "tool_use":
                    tool_requests.append(part)

            # Print one line of the table: step, tool call, context size, cost, total, bar
            print_table_row(step, tool_requests, reply["usage"]["input_tokens"], this_call_cost, total_bill, model_name)

            # The ONLY way out: the model stops asking for tools.
            # "tool_use" = "I want a tool". Anything else (like "end_turn") = "I'm done".
            if reply["stop_reason"] != "tool_use":
                print("\nThe model decided it was done: " + words_in_reply(reply)[:200])
                break

            # Breaker check 2: before we run any tool
            if breaker is not None:
                for request in tool_requests:
                    breaker.before_tool_call(request["name"], request["input"])

            # No breaker? Stop the demo at 40 steps anyway
            if breaker is None and step >= DEMO_SAFETY_STOP:
                print(f"\n(demo safety stop at {DEMO_SAFETY_STOP} steps. With no breaker, a real agent keeps going.)")
                break

            # Run each tool the model asked for.
            # Each result carries its request's id (tool_use_id), so the model knows which answer is which.
            # json.dumps turns the result into text, because the model only reads text.
            results = []
            for request in tool_requests:
                output = run_tool(request["name"], request["input"])
                results.append({"type": "tool_result", "tool_use_id": request["id"], "content": json.dumps(output)})

            # Add the model's reply AND the tool results to the history.
            # The model's words go in as "assistant". Tool results go in as "user".
            history.append({"role": "assistant", "content": reply["content"]})
            history.append({"role": "user", "content": results})

            # A short pause, so the audience can watch
            time.sleep(pause_seconds)

    except BreakerOpen as reason:
        # We land here when the breaker raised the alarm.
        # "reason" is the message inside the alarm, like "step limit: 15 steps".
        print(f"\n⚡ CIRCUIT BREAKER OPEN · {reason}")
        print(f"   Run killed at step {step}. Nothing more is spent on it.")

    # However the run ended, print the final bill
    print_final_bill(total_bill, model_name)


def words_in_reply(reply):
    # The text the model wrote (not its tool requests), joined into one line
    words = []
    for part in reply["content"]:
        if part["type"] == "text":
            words.append(part["text"])
    return " ".join(words)


# ============================================================
# 7. PRINTING THE TABLE AND THE BILL
# ============================================================

def print_table_header(which_loop, use_real_claude, model_name, breaker):
    # Prints the 3 lines at the top: the task, the model and breaker, and the column names
    if use_real_claude:
        mode = "real API"
    else:
        mode = "mock, offline"

    if breaker is None:
        breaker_state = "OFF"
    else:
        breaker_state = "ON"

    print(f"\nChaiBot agent · task: {TASKS[which_loop]}")
    print(f"model: {model_name} ({mode}) · breaker: {breaker_state}\n")
    print("step  tool call                         context  this call     total")


def print_table_row(step, tool_requests, context_tokens, this_call_cost, total_bill, model_name):
    # Prints one line of the table, for one model call.
    # context_tokens = how many tokens we SENT this time (the whole history). It grows every step.

    # What did the model ask for? (Or nothing, if it gave its final answer.)
    if tool_requests:
        first_request = tool_requests[0]
        call_text = call_as_text(first_request["name"], first_request["input"])
    else:
        call_text = "(final answer)"

    # Each column gets a fixed width, so the columns line up.
    # rjust = push the text to the right, ljust = push it to the left.
    step_column = str(step).rjust(4)                          # "   1"
    call_column = call_text.ljust(28)                         # "get_menu_page(page=1)"
    context_column = f"{context_tokens:,} tok".rjust(13)      # "1,232 tok"  (the ":," adds the commas)
    cost_column = f"${this_call_cost:.4f}".rjust(11)          # "$0.0032"    (".4f" = 4 digits after the dot)
    total_column = f"${total_bill:.4f}".rjust(10)             # "$0.0074"

    print(step_column + "  " + call_column + context_column + cost_column + total_column + "  " + bill_bar(total_bill, model_name))


def bill_bar(total_bill, model_name):
    # A bar that grows with the bill, so the audience can watch it climb.
    # On Sonnet 5.5, 1 block = 2.5 cents. The bar stops growing at 48 blocks.
    input_price = PRICES[model_name]["input"]
    blocks = int(total_bill / input_price * 80)
    if blocks > 48:
        blocks = 48
    return "█" * blocks


def print_final_bill(total_bill, model_name):
    # Example: a $0.684 run x 1,000 customers = $684 a day (the slide's number)
    bill_per_day = total_bill * CUSTOMERS_PER_DAY
    print(f"\nTotal for this run: ${total_bill:.4f} on {model_name}")
    print(f"If {CUSTOMERS_PER_DAY:,} customers trigger this every day: ${bill_per_day:,.2f} a day")

    # The same tokens on pricier models.
    # On every Claude model, output costs 5 x input, so comparing input prices is enough.
    # Example: Fable 8 / Sonnet 2 = 4 times pricier -> $684 x 4 = $2,736 a day
    for other_model in ["claude-opus-5-5", "claude-fable-5-2"]:
        if other_model == model_name:
            continue                  # skip the model we already used
        times_pricier = PRICES[other_model]["input"] / PRICES[model_name]["input"]
        print(f"   same tokens on {other_model}: ${bill_per_day * times_pricier:,.2f} a day")


# ============================================================
# 8. START HERE
# ============================================================

def main():
    # Read the options typed after the file name, like:  --loop kitchen --max-steps 100
    # Each line below adds one option, with its default value.
    # "store_true" = a switch: type --no-breaker and it's True, leave it out and it's False.
    reader = argparse.ArgumentParser(description="ChaiBot agent loop + circuit breaker")
    reader.add_argument("--loop", choices=["menu", "kitchen"], default="menu")
    reader.add_argument("--no-breaker", action="store_true", help="turn the circuit breaker off")
    reader.add_argument("--real", action="store_true", help="use the real Claude API (needs ANTHROPIC_API_KEY)")
    reader.add_argument("--model", default=None)
    reader.add_argument("--max-steps", type=int, default=15)
    reader.add_argument("--max-cost", type=float, default=0.25, help="dollars per run")
    reader.add_argument("--max-repeats", type=int, default=3)
    reader.add_argument("--max-seconds", type=int, default=120)
    reader.add_argument("--delay", type=float, default=0.25, help="seconds between steps (for watching)")
    options = reader.parse_args()     # "--max-steps" becomes options.max_steps

    # Asked for the real Claude but no key? Stop here with a clear message.
    if options.real and not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Run: export ANTHROPIC_API_KEY=your_key   (or drop --real)")

    # Which model? Real runs use cheap Haiku. Offline runs use Sonnet 5.5 prices.
    if options.model:
        model_name = options.model
    elif options.real:
        model_name = "claude-haiku-5-5"
    else:
        model_name = "claude-sonnet-5-5"

    # A model we have no price for? Stop.
    if model_name not in PRICES:
        sys.exit(f"Unknown model {model_name}. Known: {', '.join(PRICES)}")

    # Build the breaker, or leave it off.
    # Making the breaker is what runs its __init__ (part 5).
    if options.no_breaker:
        breaker = None
    else:
        breaker = CircuitBreaker(options.max_steps, options.max_cost, options.max_repeats, options.max_seconds)

    # The real API is slow enough to watch, so no extra pause there
    if options.real:
        pause_seconds = 0
    else:
        pause_seconds = options.delay

    # Go!
    run_agent(options.loop, options.real, model_name, breaker, pause_seconds)


# When you run "python3 chaibot_agent.py", Python reads the whole file first,
# then starts here, at main().
if __name__ == "__main__":
    main()
