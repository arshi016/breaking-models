"""gateway.py: the chaukidar (guard) that sits in front of ChaiBot. Pure logic, no network.

For every request:
    check()   BEFORE the model runs: may this request go through?   -> a Verdict
    settle()  AFTER the model ran:   book what it really cost
    shape()   what the caller is allowed to SEE in the answer

`now` is always "seconds since the start of the week".
"""
import random
from collections import defaultdict

import common

# ILLUSTRATION dollars per token (a lab constant, not a real price).
PRICE_PER_TOKEN = common.DOLLARS_PER_MILLION_TOKENS / 1e6
# ILLUSTRATION of billing-data lag: an alert built on billing data arrives hours late
# (Part 2 showed real lags from minutes to a day).
BILLING_LAG_S = 6 * 3600

ORDER = ["none", "window", "bucket", "tokens", "cap", "breaker", "pool", "leakless", "detect"]

_BREAKER = {"repeat": 3, "max_steps": 200, "session_usd": 2.00, "cooldown_s": 60, "max_cooldown_s": 3600}
_DETECT = {"evidence": 100, "weird_share": 0.5, "lookalike_after_bans": 2}

# Each preset adds ONE control to the one before it (so every step builds on the last).
PRESETS = {"none": {}}
PRESETS["window"] = dict(PRESETS["none"], window_per_min=60)              # count requests per clock minute
PRESETS["bucket"] = {"bucket": (60, 1.0)}                                 # replaces the window: 60 calls stored, +1 per second
PRESETS["tokens"] = {"bucket": (60, 1.0), "tbucket": (60000, 1000.0)}     # KEEP the call bucket, ADD a bucket that counts tokens
PRESETS["cap"] = dict(PRESETS["tokens"], cap_usd=5.00, cap_mode="block")  # gw cap also runs cap_mode "alert"
PRESETS["breaker"] = dict(PRESETS["cap"], breaker=_BREAKER)
PRESETS["pool"] = dict(PRESETS["breaker"], free_pool_tokens_per_day=3000000)
PRESETS["leakless"] = dict(PRESETS["pool"], leak="labels")
PRESETS["detect"] = dict(PRESETS["leakless"], detect=_DETECT)


class Request(object):
    """What the gateway knows about one call, before it runs."""
    __slots__ = ("key", "tier", "endpoint", "items", "tokens", "session", "fingerprint", "recipes")

    def __init__(self, key, tier="free", endpoint="/v2/taste", items=1, tokens=200,
                 session=None, fingerprint=None, recipes=None):
        self.key = key                  # whose API key
        self.tier = tier                # "paid" or "free"
        self.endpoint = endpoint
        self.items = items              # recipes in this batch
        self.tokens = tokens            # billed size of the call
        self.session = session          # one agent run, if the caller says so
        self.fingerprint = fingerprint  # what the call looks like (agent loops repeat it)
        self.recipes = recipes          # the questions themselves (the detector reads them)


class Verdict(object):
    """The answer of check(): allowed or not, why, and how long to wait (whole seconds, like Retry-After)."""
    __slots__ = ("allowed", "reason", "retry_after", "reserved")

    def __init__(self, allowed, reason="ok", retry_after=None, reserved=0.0):
        self.allowed = allowed          # reason: ok rate too_big cap breaker pool detect lookalike
        self.reason = reason
        self.retry_after = retry_after
        self.reserved = reserved        # dollars held back for this call until settle()


class TokenBucket(object):
    """The interview question. A bucket holds `capacity`; it refills `refill` per second; a call takes n out."""

    def __init__(self, capacity, refill):
        self.capacity = capacity
        self.rate = refill
        self.level = float(capacity)        # starts full
        self.t = 0.0

    def level_at(self, now):
        return min(self.capacity, self.level + (now - self.t) * self.rate)

    def take(self, now, n):
        """Returns 0 if the call may go (and takes n), else the whole seconds to wait."""
        self.level = self.level_at(now)     # 1. refill for the time that passed (never above capacity)
        self.t = now
        if n <= self.level:                 # 2. enough in the bucket? take it
            self.level -= n
            return 0
        return int((n - self.level) / self.rate) + 1    # 3. else: how long until there is enough (whole seconds)


# ---------------------------------------------------------------- the detector's idea of "normal"
_BAND = []


def normal_band():
    """Per ingredient: the 1st and 99th percentile of 5,000 honest recipes (Random(4242)). Computed once."""
    if not _BAND:
        rng = random.Random(4242)
        rows = [common.honest_recipe(rng) for _ in range(5000)]
        band = []
        for i in range(common.HOW_MANY_INGREDIENTS):
            col = sorted(r[i] for r in rows)
            band.append((col[50], col[4949]))        # index 50 = 1st percentile, 4949 = 99th
        _BAND.append(band)
    return _BAND[0]


def is_weird(recipe):
    """True if any ingredient sits outside what honest customers ever ask for."""
    band = normal_band()
    for i in range(common.HOW_MANY_INGREDIENTS):
        if recipe[i] < band[i][0] or recipe[i] > band[i][1]:
            return True
    return False


class Breaker(object):
    """Circuit breaker for ONE agent session. closed = flowing, open = refusing, half = one trial call."""

    def __init__(self, config):
        self.config = config
        self.state = "closed"
        self.last = None            # fingerprint of the previous call
        self.repeats = 0            # the same call, again and again
        self.steps = 0
        self.usd = 0.0              # what this session has cost so far (settle() adds to it)
        self.until = 0.0
        self.cooldown = config["cooldown_s"]
        self.notes = []             # state changes, collected for the gateway's event log

    def _open(self, now, why):
        self.notes.append("%s->open (%s)" % (self.state, why))
        self.state = "open"
        self.until = now + self.cooldown
        self.cooldown = min(self.cooldown * 2, self.config["max_cooldown_s"])   # each trip waits twice as long

    def check(self, req, now):
        """None = let it through, else the whole seconds to wait."""
        settings = self.config
        if self.state == "open":
            if now < self.until:
                return int(self.until - now) + 1            # still cooling down
            self.state = "half"                             # cooldown over: ONE trial call may pass
            self.notes.append("open->half")
        if self.state == "half":
            if req.fingerprint is not None and req.fingerprint == self.last:
                self._open(now, "the trial call repeated the loop")     # still looping: open again, wait longer
            else:
                self.notes.append("half->closed")           # a different call: the agent recovered
                self.state, self.repeats, self.steps, self.usd = "closed", 1, 1, 0.0
                self.cooldown = settings["cooldown_s"]
                self.last = req.fingerprint
            return None
        same = req.fingerprint is not None and req.fingerprint == self.last
        self.repeats = self.repeats + 1 if same else 1      # the 4 breakers: repeat, step, money (and time)
        self.last = req.fingerprint
        self.steps += 1
        why = None
        if self.repeats >= settings["repeat"]:
            why = "same call %d times" % self.repeats
        elif self.steps > settings["max_steps"]:
            why = "more than %d steps" % settings["max_steps"]
        elif self.usd > settings["session_usd"]:
            why = "session spent over %.2f" % settings["session_usd"]
        if why:
            self._open(now, why)
            return int(self.until - now) + 1
        return None


class Gateway(object):
    def __init__(self, config, price_per_token=PRICE_PER_TOKEN):
        self.config = config
        self.price = price_per_token
        self.window = {}                        # key -> (minute, count)
        self.buckets = {}                       # key -> TokenBucket (counts calls)
        self.tbuckets = {}                      # key -> TokenBucket (counts tokens)
        self.breakers = {}                      # session -> Breaker
        self.spent = defaultdict(float)         # key -> dollars really spent
        self.reserved = defaultdict(float)      # key -> dollars promised to calls in flight
        self.alerted = set()
        self.pool_day = -1
        self.pool_used = 0
        self.pool_empty_day = -1
        self.seen = {}                          # key -> [recipes seen, weird ones]
        self.banned = {}                        # key -> reason
        self.events = []

    def event(self, t, kind, key, detail):
        if len(self.events) < 20000:
            self.events.append({"t": t, "kind": kind, "key": key, "detail": detail})

    def _deny(self, req, reserved, pooled, reason, retry_after=None):
        """Refuse, and give back anything this call had already taken (cap reservation, pool tokens)."""
        if reserved:
            self.reserved[req.key] -= reserved
        self.pool_used -= pooled
        return Verdict(False, reason, retry_after)

    def check(self, req, now):
        """Runs BEFORE the model call, in this order:
        banned, breaker, window, bucket, cap (reserve), pool, detector."""
        config = self.config
        key = req.key
        if key in self.banned:                                      # 1. a banned key stays banned
            return Verdict(False, self.banned[key])

        if "breaker" in config and req.session:                        # 2. is this agent run stuck in a loop?
            b = self.breakers.get(req.session)
            if b is None:
                b = self.breakers[req.session] = Breaker(config["breaker"])
            wait = b.check(req, now)
            for note in b.notes:
                self.event(now, "breaker", req.session, note)
            b.notes = []
            if wait:
                return Verdict(False, "breaker", wait)

        if "window_per_min" in config:                                 # 3. fixed window: N per clock minute
            minute, count = self.window.get(key, (-1, 0))
            minute_now = int(now // 60)
            if minute != minute_now:
                count = 0                                           # a new minute starts at zero ...
            if count >= config["window_per_min"]:
                return Verdict(False, "rate", 60 - int(now % 60))
            self.window[key] = (minute_now, count + 1)              # ... so 60 at :59 and 60 at :00 both pass

        if "bucket" in config:                                         # 4. token bucket per key: counts CALLS
            capacity, refill = config["bucket"]
            b = self.buckets.get(key)
            if b is None:
                b = self.buckets[key] = TokenBucket(capacity, refill)
            wait = b.take(now, 1)
            if wait:
                return Verdict(False, "rate", wait)

        if "tbucket" in config:                                        # 4b. a second bucket counts TOKENS (what costs money)
            capacity, refill = config["tbucket"]
            if req.tokens > capacity:
                return Verdict(False, "too_big")                    # can never fit: waiting will not help
            tb = self.tbuckets.get(key)
            if tb is None:
                tb = self.tbuckets[key] = TokenBucket(capacity, refill)
            wait = tb.take(now, req.tokens)
            if wait:
                return Verdict(False, "rate", wait)

        est = req.tokens * self.price                               # what this call is expected to cost
        reserved = 0.0
        if "cap_usd" in config and config.get("cap_mode") == "block":     # 5. spending cap that BLOCKS
            reserve = config.get("cap_reserve", True)                  # False = the buggy check-then-spend
            held = self.spent[key] + (self.reserved[key] if reserve else 0.0)
            if held + est > config["cap_usd"]:
                return Verdict(False, "cap")                        # refuse BEFORE the money is gone
            if reserve:
                self.reserved[key] += est                           # reserve now, settle after the call
                reserved = est

        pooled = 0
        if "free_pool_tokens_per_day" in config and req.tier == "free":    # 6. ONE budget for all free accounts
            day = int(now // 86400)
            if day != self.pool_day:
                self.pool_day, self.pool_used = day, 0              # a new day, a full pool
            if self.pool_used + req.tokens > config["free_pool_tokens_per_day"]:
                if self.pool_empty_day != day:
                    self.pool_empty_day = day                       # note the first refusal of each day
                    self.event(now, "pool", "", "pool empty on day %d" % (day + 1))
                return self._deny(req, reserved, pooled, "pool", 86400 - int(now % 86400))
            self.pool_used += req.tokens
            pooled = req.tokens

        if "detect" in config and req.recipes:                         # 7. look at WHAT is asked, not how often
            detector = config["detect"]
            seen = self.seen.setdefault(key, [0, 0])                # [recipes seen, weird ones]
            weird = 0
            for r in req.recipes:
                if is_weird(r):
                    weird += 1
            reason = None
            if seen[0] >= detector["evidence"] and seen[1] > detector["weird_share"] * seen[0]:
                reason = "detect"                                   # enough evidence, mostly weird questions
            elif (req.tier == "free" and seen[0] == 0 and len(self.banned) >= detector["lookalike_after_bans"]
                  and weird > detector["weird_share"] * len(req.recipes)):
                reason = "lookalike"                                # a NEW free account that looks like the banned ones
            if reason:
                self.banned[key] = reason                           # bans are permanent
                self.event(now, "ban", key, "%s: %d of %d recipes outside the normal band"
                           % (reason, weird, len(req.recipes)))
                return self._deny(req, reserved, pooled, reason)
            seen[0] += len(req.recipes)
            seen[1] += weird

        return Verdict(True, "ok", None, reserved)

    def settle(self, req, verdict, actual_tokens, now):
        """AFTER the call: the reservation becomes real spend."""
        actual = actual_tokens * self.price
        if verdict.reserved:
            self.reserved[req.key] -= verdict.reserved      # the promise is over ...
        self.spent[req.key] += actual                       # ... the real spend is booked
        if req.session and req.session in self.breakers:
            self.breakers[req.session].usd += actual
        config = self.config
        if config.get("cap_mode") == "alert" and req.key not in self.alerted:
            if self.spent[req.key] > config["cap_usd"]:
                self.alerted.add(req.key)       # an alert never stops anything, and it arrives late:
                self.event(now + BILLING_LAG_S, "alert", req.key, "spend over the cap (billing data is hours late)")

    def shape(self, req, response):
        """What the caller gets to see. Leakless mode drops the scores and keeps only the labels."""
        if self.config.get("leak") == "labels" and req.endpoint == "/v2/taste" and "scores" in response:
            return dict((k, v) for k, v in response.items() if k != "scores")
        return response
