"""traffic.py: one simulated week of traffic, replayed through a Gateway on a virtual clock.

Five kinds of caller, the same every time, so every step of `lab.py gw` is comparable:
    honest    cafe-01..30 (paid) and cafe-31..40 (free): 7 days x 8 sessions of 1-12 requests
    thief     nakli-1 (paid): wants 20,000 answers, 100 questions per call
    army      fake-01..50 (free): 50 fake accounts share ONE question stream and ONE queue
    agent     cafe-07, one run on Monday 09:00-15:00, a call every 3 s, the context snowballs
    slowburn  free-001..100: one honest-looking request every 10 minutes, all week

A virtual clock (the event heap) lets a whole week run in about a second. Model latency is 0 here.
The same Gateway class runs for real, in front of the live server (chailab/live.py).

Honest labels (also in the README, "What this toy hides"):
  * by default the thief asks uniform random recipes and never changes its style; the army sends ONE key at
    a time (the earliest-ready key sends next). run_week(parallel=True) makes the army fire all 50 keys at the
    same instant (each call takes 1 s), so 50 first batches are answered before any detector has evidence;
    run_week(blend=0.7) makes the thief PAD its questions with honest-looking recipes.
  * the runaway agent politely waits when it is told to (Retry-After); a real loop may hammer. Refused calls
    cost nothing, so the money saved is the same.
"""
import heapq
import random
import sys

from . import core, gateway

WEEK = core.WEEK_S
HOURS = 168
TARGET = 20000                     # questions the thief and the army want
AGENT_START = 9 * 3600
AGENT_END = 15 * 3600
MAX_EVENTS = 2000000               # guard: a client that retries without waiting must not hang the lab
STUB = {"model": "v2", "scores": True, "labels": True}   # the shape of an answer; values are not needed here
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


def reset_plans():
    """Forget the cached honest and slow-burn plans (after changing HONEST_SEED / BURN_SEED)."""
    _PLANS.clear()
    _BURN.clear()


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
            n = 1 + int(rng.random() * 3)                         # 1-3 recipes per request
            plan.append((t, [gateway.honest_recipe(rng) for _ in range(n)]))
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
                                  len(recipes) * core.TOKENS_PER_RECIPE, None, None, recipes)

    def start(self):
        return self._req()

    def step(self, t, req, verdict, payload):          # honest users do not retry
        return self._req() if self.pos < len(self.plan) else None


_STREAMS = {}


def _stream(seed, blend=0.0):
    """The first 20,000 questions of Random(seed), in order: uniform random recipes (core.question_stream);
    with blend > 0 that share is replaced by honest-looking padding."""
    if (seed, blend) not in _STREAMS:
        _STREAMS[(seed, blend)] = core.question_stream(seed, TARGET, blend)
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
        self.n = 0

    def _next(self, now):
        stats = self.stats
        if stats.answers >= TARGET or not self.ready:
            return None
        ready, idx = heapq.heappop(self.ready)                  # the key that is ready first sends next
        self.cur = idx
        self.n = min(self.batch, TARGET - stats.answers)
        recipes = self.stream[stats.answers:stats.answers + self.n]
        return max(now, ready), gateway.Request(self.keys[idx], self.tier, "/v2/taste", self.n,
                                                self.n * core.TOKENS_PER_RECIPE, None, None, recipes)

    def start(self):
        return self._next(0.0)

    def step(self, t, req, verdict, payload):
        stats = self.stats
        idx = self.cur
        if verdict.allowed:
            before = stats.answers // 1000
            stats.answers += self.n
            stats.mode = "scores" if "scores" in payload else "labels"
            if stats.answers // 1000 > before or not stats.curve:
                stats.curve.append([t, stats.answers])
            heapq.heappush(self.ready, (t + self.latency, idx))      # this key is busy while its call runs
        elif verdict.reason in ("rate", "pool", "breaker"):
            heapq.heappush(self.ready, (t + (verdict.retry_after or 1), idx))     # wait, then send the SAME batch
        elif verdict.reason == "too_big" and self.n > 1:
            self.batch = max(1, self.n // 2)                                       # too big: halve the batch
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
            nxt = t + 3.0
        else:
            nxt = t + (verdict.retry_after or 3)
        return self._req(nxt) if nxt < AGENT_END else None


_BURN = {}


def _burn_plan(i):
    """Start offset and the recipe of every request of slow-burn key i (Random(900 + i)), made once."""
    if i not in _BURN:
        rng = random.Random(BURN_SEED + i)
        t0 = rng.random() * 600
        count = 0
        while t0 + 600.0 * count < WEEK:
            count += 1
        _BURN[i] = (t0, [gateway.honest_recipe(rng) for _ in range(count)])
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


def run_week(config, batch=100, price_per_token=gateway.PRICE_PER_TOKEN, parallel=False, blend=0.0):
    """One simulated week through a gateway built from `config`.
    parallel=True: the 50-key army fires all its keys at the same instant (a call takes 1 s).
    blend>0: the thief and the army pad that share of their questions with honest-looking recipes."""
    gw = gateway.Gateway(config, price_per_token)
    stats = {"thief": Stats(), "army": Stats(), "agent": Stats(float(AGENT_START)),
             "slowburn": Stats(), "honest": Stats()}
    clients = [Honest(i, stats["honest"]) for i in range(1, 41)]
    clients.append(Thief(["nakli-1"], "paid", 1, batch, stats["thief"], 0.0, blend))
    clients.append(Thief(["fake-%02d" % i for i in range(1, 51)], "free", 2, batch, stats["army"],
                         PARALLEL_LATENCY_S if parallel else 0.0, blend))
    clients.append(Agent(stats["agent"]))
    clients.extend(SlowBurn(i, stats["slowburn"]) for i in range(1, 101))
    heap = []
    seq = 0
    for cl in clients:
        first = cl.start()
        if first:
            heap.append((first[0], seq, cl, first[1]))
            seq += 1
    heapq.heapify(heap)
    hourly = [0.0] * HOURS
    watch = dict((k, [0.0] * HOURS) for k in WATCH)
    events = 0
    check, settle, shape = gw.check, gw.settle, gw.shape
    pop, push = heapq.heappop, heapq.heappush
    while heap:
        t, _, cl, req = pop(heap)
        if t >= WEEK:
            continue
        events += 1
        if events > MAX_EVENTS:
            raise core.LabError("simulation stopped: more than %s events (a client retries without waiting)"
                                % core.fmt(MAX_EVENTS))
        verdict = check(req, t)
        st = cl.stats
        st.sent += 1
        tier = st.tiers[req.tier]
        tier[0] += 1
        payload = None
        if verdict.allowed:
            settle(req, verdict, req.tokens, t)
            payload = shape(req, STUB)
            usd = req.tokens * price_per_token
            st.allowed += 1
            st.usd += usd
            st.last_ok = t
            h = int(t // 3600)
            hourly[h] += usd
            if req.key in watch:
                watch[req.key][h] += usd
        else:
            st.reasons[verdict.reason] = st.reasons.get(verdict.reason, 0) + 1
            tier[1] += 1
        nxt = cl.step(t, req, verdict, payload)
        if nxt:
            push(heap, (nxt[0], seq, cl, nxt[1]))
            seq += 1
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
    for g in GROUPS:
        week.bill += stats[g].usd
    return week


# ---------------------------------------------------------------- copy quality (real trainings)
def _cache_has(stream_seed, n, mode, blend=0.0):
    """True if all 5 draws of this copy are already trained (shipped file or results/copy_cache.json)."""
    cache = core._cache_load()
    for k in range(core.COPY_DRAWS):
        st, init, tr = core.copy_draw(k, stream_seed)
        key = "v1|%d|%d|%s" % (st, n, mode)
        if (init, tr) != (51, 1):
            key += "|%d|%d|%d" % (init, tr, core.COPY_UPDATES)
        if blend > 0.0:
            key += "|b%g" % blend
        if key not in cache:
            return False
    return True


def copy_of(week, who):
    """The thief's copy, as {"median","min","max","all"} exam agreement (%): 5 real trainings on exactly the
    answers this thief got (copy_draw 0 = its own questions). 50.0 = no copy at all."""
    st = week.stats[who]
    n = st.answers
    if n < 10:
        return {"median": 50.0, "min": 50.0, "max": 50.0, "all": [50.0] * core.COPY_DRAWS}
    seed = 1 if who == "thief" else 2
    blend = getattr(week, "blend", 0.0)
    if not _cache_has(seed, n, st.mode, blend):
        sys.stderr.write("  training the %s's copy 5 times on %s answers (%s) ... first run only, then cached\n"
                         % (who, core.fmt(n), st.mode))
        sys.stderr.flush()
    return core.copy_range(seed, n, st.mode, blend)


# ---------------------------------------------------------------- one summary dict per week
def summarize(week, with_copy=True):
    """The numbers of the scoreboard, as plain data (this is what goes into results/gw-<preset>.json)."""
    out = {}
    for g in GROUPS:
        st = week.stats[g]
        d = {"sent": st.sent, "allowed": st.allowed,
             "blocked_pct": float("%.1f" % (100.0 * (st.sent - st.allowed) / max(1, st.sent))),
             "usd": float("%.2f" % st.usd), "questions": None, "done_h": None, "done_s": None, "copy": None,
             "reasons": dict(st.reasons)}
        if g in ("thief", "army"):
            d["questions"] = st.answers
            d["mode"] = st.mode
            d["copy"] = None
            if with_copy:
                r = copy_of(week, g)
                d["copy"], d["copy_min"], d["copy_max"], d["copy_all"] = r["median"], r["min"], r["max"], r["all"]
        if g in ("thief", "army", "agent") and st.last_ok is not None:
            d["done_h"] = float("%.1f" % ((st.last_ok - st.start_t) / 3600.0))
            d["done_s"] = int(st.last_ok - st.start_t)
        if g == "honest":
            d["free_blocked_pct"] = float("%.1f" % (100.0 * st.tiers["free"][1] / max(1, st.tiers["free"][0])))
            d["paid_blocked_pct"] = float("%.1f" % (100.0 * st.tiers["paid"][1] / max(1, st.tiers["paid"][0])))
        out[g] = d
    return {"sources": out, "owner_bill_usd": float("%.2f" % week.bill)}


def time_to(week, who, n):
    """Seconds until the thief had n answers (None if never)."""
    for t, answers in week.stats[who].curve:
        if answers >= n:
            return t
    return None
