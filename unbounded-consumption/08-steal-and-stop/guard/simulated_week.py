"""simulated_week.py: one simulated week of traffic, replayed through a gateway on a virtual clock (about 1 second).

The same five kinds of caller in every `lab.py gw` step:
    honest    cafe-01..30 (paid) and cafe-31..40 (free): 7 days x 8 sessions of 1-12 requests
    thief     nakli-1 (paid): wants 20,000 answers, 100 questions per call
    army      fake-01..50 (free): 50 fake accounts sharing ONE question list
    agent     cafe-07's agent stuck in a loop, Monday 09:00-15:00, a call every 3 s, its context snowballs
    slowburn  free-001..100: one honest-looking request every 10 minutes, all week
"""
import heapq
import random

import common
from guard import gateway

WEEK = 7 * 24 * 3600
HOURS = 168
TARGET = 20000                     # questions the thief and the army want
AGENT_START = 9 * 3600
AGENT_END = 15 * 3600
MAX_EVENTS = 2000000               # guard: a client that retries without waiting must not hang the lab
STUB = {"scores": True, "labels": True}   # the shape of an answer; the values are not needed here
WATCH = ("cafe-07", "nakli-1")     # keys whose spend per hour we record (for the cap pictures)
GROUPS = ("thief", "army", "agent", "slowburn", "honest")
HONEST_SEED = 500                  # honest cafe i asks with Random(HONEST_SEED + i); the auditors vary these
BURN_SEED = 900                    # slow-burn key i asks with Random(BURN_SEED + i)
PARALLEL_LATENCY_S = 1.0           # parallel army: one call takes this long, so all 50 keys fire first
PAD_BLEND = 0.7                    # the sneaky thief: this share of its questions is honest-looking padding


class Stats(object):
    """What one group of callers did."""

    def __init__(self, start_t=0.0):
        self.sent = 0
        self.allowed = 0
        self.usd = 0.0
        self.answers = 0              # recipes answered (thief and army)
        self.start_t = start_t
        self.last_ok = None
        self.reasons = {}
        self.curve = []               # [seconds, answers] each time answers pass a multiple of 1,000
        self.mode = "scores"          # what the thief saw in the answers: scores or labels
        self.tiers = {"free": [0, 0], "paid": [0, 0]}      # tier -> [sent, refused]


# ---------------------------------------------------------------- the callers
_PLANS = {}


def _honest_plan(i):
    """Everything honest cafe i will ever ask, as [(t, [recipes])] sorted by time. Random(500 + i)."""
    if i not in _PLANS:
        rng = random.Random(HONEST_SEED + i)
        times = []
        for day in range(7):
            for _ in range(8):                                    # 8 sessions a day
                t = day * 86400 + 8 * 3600 + rng.random() * 12 * 3600
                for j in range(1 + int(rng.random() * 12)):       # 1-12 requests, 1-5 s apart
                    times.append(t)
                    t += 1.0 + rng.random() * 4.0
        times.sort()
        plan = []
        for t in times:
            how_many = 1 + int(rng.random() * 3)                         # 1-3 recipes per request
            plan.append((t, [common.honest_recipe(rng) for _ in range(how_many)]))
        _PLANS[i] = plan
    return _PLANS[i]


class Honest(object):
    def __init__(self, i, stats):
        self.key = "cafe-%02d" % i
        self.tier = "free" if i > 30 else "paid"
        self.plan = _honest_plan(i)
        self.pos = 0
        self.stats = stats

    def _req(self):
        t, recipes = self.plan[self.pos]
        self.pos += 1
        return t, gateway.Request(self.key, self.tier, "/v2/taste", len(recipes),
                                  len(recipes) * common.TOKENS_PER_RECIPE, None, None, recipes)

    def start(self):
        return self._req()

    def step(self, t, req, verdict, payload):          # honest users do not retry
        return self._req() if self.pos < len(self.plan) else None


_STREAMS = {}


def _stream(seed, blend=0.0):
    """The first 20,000 questions of Random(seed), in order: uniform random recipes (common.question_stream);
    with blend > 0 that share is replaced by honest-looking padding."""
    if (seed, blend) not in _STREAMS:
        _STREAMS[(seed, blend)] = common.question_stream(seed, TARGET, blend)
    return _STREAMS[(seed, blend)]


class Thief(object):
    """One key (thief) or 50 keys (army) asking the same question stream. The answers it got are always
    a PREFIX of the stream: a refused batch is sent again later, never skipped."""

    def __init__(self, keys, tier, stream_seed, batch, stats, latency=0.0, blend=0.0):
        self.keys = keys
        self.tier = tier
        self.stream = _stream(stream_seed, blend)
        self.batch = batch
        self.stats = stats
        self.latency = latency                                  # seconds one call takes (parallel army: 1.0)
        self.ready = [(0.0, i) for i in range(len(keys))]      # (when this key may send next, key number)
        heapq.heapify(self.ready)
        self.cur = None
        self.how_many = 0

    def _next(self, now):
        stats = self.stats
        if stats.answers >= TARGET or not self.ready:
            return None
        ready, idx = heapq.heappop(self.ready)                  # the key that is ready first sends next
        self.cur = idx
        self.how_many = min(self.batch, TARGET - stats.answers)
        recipes = self.stream[stats.answers:stats.answers + self.how_many]
        return max(now, ready), gateway.Request(self.keys[idx], self.tier, "/v2/taste", self.how_many,
                                                self.how_many * common.TOKENS_PER_RECIPE, None, None, recipes)

    def start(self):
        return self._next(0.0)

    def step(self, t, req, verdict, payload):
        stats = self.stats
        idx = self.cur
        if verdict.allowed:
            before = stats.answers // 1000
            stats.answers += self.how_many
            stats.mode = "scores" if "scores" in payload else "labels"
            if stats.answers // 1000 > before or not stats.curve:
                stats.curve.append([t, stats.answers])
            heapq.heappush(self.ready, (t + self.latency, idx))      # this key is busy while its call runs
        elif verdict.reason in ("rate", "pool", "breaker"):
            heapq.heappush(self.ready, (t + (verdict.retry_after or 1), idx))     # wait, then send the SAME batch
        elif verdict.reason == "too_big" and self.how_many > 1:
            self.batch = max(1, self.how_many // 2)                                       # too big: halve the batch
            heapq.heappush(self.ready, (t, idx))
        # cap, detect, lookalike (and a batch of 1 that is too big): this key is done, it is not used again
        return self._next(t)


class Agent(object):
    """A runaway agent: the same call again and again, and every call carries a bigger history."""

    def __init__(self, stats):
        self.stats = stats
        self.step_no = 0

    def _req(self, t):
        tokens = min(50000, 2000 + 1500 * self.step_no)           # context snowball
        return t, gateway.Request("cafe-07", "paid", "/v2/taste", 1, tokens, "cafe-07/run-1",
                                  "check_kitchen(42)", None)

    def start(self):
        return self._req(float(AGENT_START))

    def step(self, t, req, verdict, payload):
        if verdict.allowed:
            self.step_no += 1
            next_request = t + 3.0
        else:
            next_request = t + (verdict.retry_after or 3)
        return self._req(next_request) if next_request < AGENT_END else None


_BURN = {}


def _burn_plan(i):
    """Start offset and the recipe of every request of slow-burn key i (Random(900 + i)), made once."""
    if i not in _BURN:
        rng = random.Random(BURN_SEED + i)
        t0 = rng.random() * 600
        count = 0
        while t0 + 600.0 * count < WEEK:
            count += 1
        _BURN[i] = (t0, [common.honest_recipe(rng) for _ in range(count)])
    return _BURN[i]


class SlowBurn(object):
    """One key that looks like an honest cafe and asks one recipe every 10 minutes, all week."""

    def __init__(self, i, stats):
        self.key = "free-%03d" % i
        self.t, self.recipes = _burn_plan(i)
        self.pos = 0
        self.stats = stats

    def _req(self):
        r = gateway.Request(self.key, "free", "/v2/taste", 1, 4000, None, None, [self.recipes[self.pos]])
        return self.t + 600.0 * self.pos, r

    def start(self):
        return self._req()

    def step(self, t, req, verdict, payload):
        self.pos += 1
        return self._req() if self.pos < len(self.recipes) else None


# ---------------------------------------------------------------- the week
class Week(object):
    """The result of one simulated week."""
    pass


def run_week(config, parallel=False, blend=0.0):
    """One simulated week through a gateway built from `config`.
    parallel=True: the 50-key army fires all its keys at the same instant (a call takes 1 s).
    blend>0: the thief and the army pad that share of their questions with honest-looking recipes."""
    gw = gateway.Gateway(config)
    price_per_token = gateway.PRICE_PER_TOKEN
    stats = {"thief": Stats(), "army": Stats(), "agent": Stats(float(AGENT_START)),
             "slowburn": Stats(), "honest": Stats()}
    clients = [Honest(i, stats["honest"]) for i in range(1, 41)]
    clients.append(Thief(["nakli-1"], "paid", 1, 100, stats["thief"], 0.0, blend))
    clients.append(Thief(["fake-%02d" % i for i in range(1, 51)], "free", 2, 100, stats["army"],
                         PARALLEL_LATENCY_S if parallel else 0.0, blend))
    clients.append(Agent(stats["agent"]))
    clients.extend(SlowBurn(i, stats["slowburn"]) for i in range(1, 101))
    heap = []
    order = 0
    for caller in clients:
        first = caller.start()
        if first:
            heap.append((first[0], order, caller, first[1]))
            order += 1
    heapq.heapify(heap)
    hourly = [0.0] * HOURS
    watch = dict((k, [0.0] * HOURS) for k in WATCH)
    events = 0
    check, settle, shape = gw.check, gw.settle, gw.shape
    pop, push = heapq.heappop, heapq.heappush
    while heap:
        t, _, caller, req = pop(heap)
        if t >= WEEK:
            continue
        events += 1
        if events > MAX_EVENTS:
            raise RuntimeError("simulation stopped: more than %s events (a client retries without waiting)"
                                % common.with_commas(MAX_EVENTS))
        verdict = check(req, t)
        caller_stats = caller.stats
        caller_stats.sent += 1
        tier = caller_stats.tiers[req.tier]
        tier[0] += 1
        payload = None
        if verdict.allowed:
            settle(req, verdict, req.tokens, t)
            payload = shape(req, STUB)
            usd = req.tokens * price_per_token
            caller_stats.allowed += 1
            caller_stats.usd += usd
            caller_stats.last_ok = t
            hour = int(t // 3600)
            hourly[hour] += usd
            if req.key in watch:
                watch[req.key][hour] += usd
        else:
            caller_stats.reasons[verdict.reason] = caller_stats.reasons.get(verdict.reason, 0) + 1
            tier[1] += 1
        next_request = caller.step(t, req, verdict, payload)
        if next_request:
            push(heap, (next_request[0], order, caller, next_request[1]))
            order += 1
    week = Week()
    week.gw = gw
    week.config = config
    week.blend = blend
    week.parallel = parallel
    week.stats = stats
    week.hourly = hourly
    week.watch = watch
    week.events = events
    week.bill = 0.0
    for group in GROUPS:
        week.bill += stats[group].usd
    return week


# ---------------------------------------------------------------- copy quality (real trainings)
def copy_of(week, who):
    """The thief's copy, as {"median","min","max","all"} exam agreement (%): 5 real trainings on exactly the
    answers this thief got (copy_draw 0 = its own questions). 50.0 = no copy at all."""
    caller_stats = week.stats[who]
    how_many = caller_stats.answers
    if how_many < 10:
        return {"median": 50.0, "min": 50.0, "max": 50.0, "all": [50.0] * common.COPY_TRAININGS}
    return common.copy_range(1 if who == "thief" else 2, how_many, caller_stats.mode, week.blend)


# ---------------------------------------------------------------- one summary dict per week
def summarize(week, with_copy=True):
    """The numbers of the scoreboard, as plain data."""
    out = {}
    for group in GROUPS:
        caller_stats = week.stats[group]
        row = {"sent": caller_stats.sent, "allowed": caller_stats.allowed,
             "blocked_pct": float("%.1f" % (100.0 * (caller_stats.sent - caller_stats.allowed) / max(1, caller_stats.sent))),
             "usd": float("%.2f" % caller_stats.usd), "questions": None, "done_h": None, "done_s": None, "copy": None,
             "reasons": dict(caller_stats.reasons)}
        if group in ("thief", "army"):
            row["questions"] = caller_stats.answers
            row["mode"] = caller_stats.mode
            row["copy"] = None
            if with_copy:
                r = copy_of(week, group)
                row["copy"], row["copy_min"], row["copy_max"], row["copy_all"] = r["median"], r["min"], r["max"], r["all"]
        if group in ("thief", "army", "agent") and caller_stats.last_ok is not None:
            row["done_h"] = float("%.1f" % ((caller_stats.last_ok - caller_stats.start_t) / 3600.0))
            row["done_s"] = int(caller_stats.last_ok - caller_stats.start_t)
        if group == "honest":
            row["free_blocked_pct"] = float("%.1f" % (100.0 * caller_stats.tiers["free"][1] / max(1, caller_stats.tiers["free"][0])))
            row["paid_blocked_pct"] = float("%.1f" % (100.0 * caller_stats.tiers["paid"][1] / max(1, caller_stats.tiers["paid"][0])))
        out[group] = row
    return {"sources": out, "owner_bill_usd": float("%.2f" % week.bill)}
