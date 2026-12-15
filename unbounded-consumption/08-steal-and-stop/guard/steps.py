"""steps.py: `python3 lab.py gw <step>` and `python3 lab.py matrix`.

Every gw step replays the SAME simulated week through the gateway as built so far, and prints the same
scoreboard. Look only for what changed (marked <-). Copy quality is the median of 5 trainings.
"""
import json

import chai
from guard import gateway, traffic

GUESSES = {
    "none": "With no gateway, who runs up the owner's bill: the thief, the runaway agent, or the slow burn?",
    "window": "Limit 60 calls a minute. How many calls can one key get through in just 2 seconds?",
    "bucket": "Same burst, now a bucket of 60 that refills 1 a second. How many get through?",
    "tokens": "Does the thief's copy get worse when we count tokens instead of calls?",
    "cap": "Cap $10, $9 already spent, 20 parallel calls of $0.50. What is the final spend?",
    "breaker": "After the breaker trips on a looping agent, should it stay open forever?",
    "pool": "When the shared free budget runs dry, who pays for it?",
    "leakless": "If the API gives back labels only, how good is the thief's copy now?",
    "detect": "The detector watches WHAT is asked. Can a thief with 50 accounts still dodge it?",
}

GOALS = {
    "none": "no gateway at all. One week, five kinds of callers. Who runs up the bill?",
    "window": "a fixed window: N calls per clock minute. Watch what happens at the boundary.",
    "bucket": "a token bucket: 60 stored, 1 refilled every second. Same burst, no boundary.",
    "tokens": "count what costs money (tokens), not calls.",
    "cap": "a spending cap that BLOCKS before the call, not an email after the money is gone.",
    "breaker": "stop the loop, not the customer.",
    "pool": "one shared budget for every free account.",
    "leakless": "answer with labels, not scores: less leaks per answer.",
    "detect": "look at WHAT is asked, not only how often.",
}

WHO = [("honest users", "40 cafes (30 paid, 10 free) with normal recipes"),
       ("thief", "1 paid key, wants 20,000 answers to copy ChaiBot"),
       ("army", "50 free fake accounts sharing one question list"),
       ("runaway agent", "one cafe's agent stuck in a loop (INC-1206)"),
       ("slow burn", "100 free accounts, 1 small request each 10 min")]

LABELS = [("thief", "thief (1 key)"), ("army", "army (50 keys)"), ("agent", "runaway agent"),
          ("slowburn", "slow burn (100)"), ("honest", "honest users")]
DETAIL_NOTE = "all $ are an illustration: $%s per million tokens (a lab constant)" % chai.money(chai.PRICE_PER_MTOK)


# ---------------------------------------------------------------- small helpers
say = chai.say


def para(text, indent="  ", sub=None):
    chai.wrapped(text, 78, indent, sub)


def human(seconds):
    if seconds is None:
        return "-"
    if seconds < 90:
        return "%d s" % int(seconds + 0.5)
    if seconds < 5400:
        return "%d min" % int(seconds / 60.0 + 0.5)
    return "%.1f h" % (seconds / 3600.0)


def pct_bar(value, width=20, lo=0.0, hi=100.0):
    """A bar for a percentage; any value above lo shows at least one character."""
    frac = (value - lo) / (hi - lo)
    n = int(frac * width + 0.5)
    if value > lo and n == 0:
        n = 1
    n = max(0, min(width, n))
    return "#" * n + "." * (width - n)


def week_for(cfg, parallel=False, blend=0.0):
    """Run one week (cached inside this process: gw cap and matrix use some configs twice)."""
    key = json.dumps([cfg, parallel, blend], sort_keys=True)
    if key not in week_for.cache:
        week_for.cache[key] = traffic.run_week(cfg, parallel=parallel, blend=blend)
    return week_for.cache[key]


week_for.cache = {}


def summary_for(cfg, parallel=False, blend=0.0):
    """The scoreboard numbers for a config, with the real copy trainings (median of 5)."""
    key = json.dumps([cfg, parallel, blend], sort_keys=True)
    if key not in summary_for.cache:
        w = week_for(cfg, parallel, blend)
        s = traffic.summarize(w)
        s["curves"] = dict((g, [[int(t), a] for t, a in w.stats[g].curve]) for g in ("thief", "army"))
        summary_for.cache[key] = s
    return summary_for.cache[key]


summary_for.cache = {}


def banned_groups(gw):
    """How many keys of each kind the detector banned."""
    groups = {"thief": 0, "army": 0, "slow burn": 0, "honest": 0}
    for k in gw.banned:
        if k.startswith("nakli"):
            groups["thief"] += 1
        elif k.startswith("fake"):
            groups["army"] += 1
        elif k.startswith("free"):
            groups["slow burn"] += 1
        else:
            groups["honest"] += 1
    return groups


# ---------------------------------------------------------------- the scoreboard
def changed_fields(summ, prev):
    """Names of the numbers that differ from the previous step, like 'thief.copy'."""
    if prev is None:
        return []
    out = []
    fields = ("copy", "done_h", "questions", "usd", "blocked_pct")
    for g, _label in LABELS:
        a, b = summ["sources"][g], prev["sources"][g]
        for f in fields:
            if a[f] != b[f]:
                out.append("%s.%s" % (g, f))
    if summ["owner_bill_usd"] != prev["owner_bill_usd"]:
        out.append("owner_bill_usd")
    return out


def scoreboard(title, summ, prev):
    """Print the scoreboard. Rows that changed since `prev` end with <-. Returns the changed field names."""
    changed = changed_fields(summ, prev)
    say("GATEWAY: %s     one simulated week, same traffic every step" % title)
    say("")
    say("  %-16s %6s %7s %8s %10s %8s" % ("", "copy", "done", "answers", "$ billed", "blocked"))
    for g, label in LABELS:
        s = summ["sources"][g]
        mark = "  <-" if any(c.startswith(g + ".") for c in changed) else ""
        copy = "%.1f%%" % s["copy"] if s["copy"] is not None else "-"
        done = "%.1f h" % s["done_h"] if s["done_h"] is not None else "-"
        ans = chai.fmt(s["questions"]) if s["questions"] is not None else "-"
        say("  %-16s %6s %7s %8s %10s %7.1f%%%s" % (label, copy, done, ans, chai.money(s["usd"]),
                                                    s["blocked_pct"], mark))
    mark = "  <-" if "owner_bill_usd" in changed else ""
    say("  %-16s %6s %7s %8s %10s%s" % ("OWNER'S BILL", "", "", "", chai.money(summ["owner_bill_usd"]), mark))
    h = summ["sources"]["honest"]
    say("  honest users blocked: paid cafes %.1f%%, free cafes %.1f%%" % (h["paid_blocked_pct"], h["free_blocked_pct"]))
    say("")
    say("  copy = how well the thief copied ChaiBot (median of 5 trainings)")
    say("  done = hours until the thief's last answer")
    if prev is not None:
        say("  <- = this number changed because of the control you just added")
    say("  " + DETAIL_NOTE + ".")
    return changed


def pull_block(summ):
    """The three numbers that pull against each other."""
    best = max(("thief", "army"), key=lambda g: summ["sources"][g]["copy"])
    b = summ["sources"][best]
    h = summ["sources"]["honest"]
    say("")
    say("  THE THREE THAT PULL AGAINST EACH OTHER")
    say("  1. best copy a thief built (%s): %.1f%%   (5 trainings: %.1f to %.1f)"
        % (best, b["copy"], b["copy_min"], b["copy_max"]))
    say("       coin flip |%s| perfect" % pct_bar(b["copy"], 30, 50.0, 100.0))
    say("  2. what it cost that thief: %s answers, %s, illustration $%s"
        % (chai.fmt(b["questions"]), human(b["done_s"]), chai.money(b["usd"])))
    say("  3. honest requests blocked: %.1f%%" % h["blocked_pct"])
    say("       none      |%s| all" % pct_bar(h["blocked_pct"], 30))


def what_thief_sees(summ):
    mode = summ["sources"]["thief"].get("mode", "scores")
    if mode == "labels":
        return "labels only (scores dropped by the gateway)"
    return "scores and labels"


def time_table(summ):
    """Time until a copy has N answers, for the thief and the army (from the curves)."""
    marks = (5000, 10000, 20000)
    rows = []
    for g, label in (("thief", "thief, 1 key"), ("army", "army, 50 keys")):
        curve = summ["curves"][g]
        cells = []
        for m in marks:
            hit = None
            for t, a in curve:
                if a >= m:
                    hit = t
                    break
            cells.append(hit)
        rows.append((g, label, cells))
    return marks, rows


def print_time_table(summ):
    marks, rows = time_table(summ)
    say("")
    say("  time until the copy has N answers:  " + "".join("%10s" % chai.fmt(m) for m in marks))
    for _g, label, cells in rows:
        say("    %-32s" % label + "".join("%10s" % (human(c) if c is not None else "never") for c in cells))
    return dict((g, dict((str(m), c) for m, c in zip(marks, cells))) for g, _l, cells in rows)


# ---------------------------------------------------------------- demo: the boundary burst
def burst_run(cfg, n=200):
    """200 requests spread over 2 seconds, 59.0 s to 61.0 s, one key, 200 tokens each."""
    gw = gateway.Gateway(cfg)
    timeline = [0] * 40                       # 40 cells of 0.05 s
    levels = []
    allowed = 0
    for i in range(n):
        t = (5900 + i) / 100.0
        req = gateway.Request("burst-1", "paid", "/v2/taste", 1, 200, None, None, None)
        v = gw.check(req, t)
        if v.allowed:
            gw.settle(req, v, req.tokens, t)
            allowed += 1
            timeline[i // 5] += 1
        if i % 5 == 4:
            b = gw.buckets.get("burst-1")
            levels.append(float("%.1f" % b.level_at(t)) if b is not None else None)
    return {"allowed": allowed, "timeline": timeline, "level": levels}


def timeline_text(tl):
    cells = "".join(str(c) if c else "." for c in tl)
    return cells[:20] + "|" + cells[20:]


def print_burst(which):
    """which: ('window',), ('window', 'bucket') or a list of (name, config) pairs to compare.
    Prints the 2-second burst picture and returns the data dict {name: {allowed, timeline, level}}."""
    rows = []
    for w in which:
        if isinstance(w, tuple):
            rows.append(w)
        else:
            rows.append((w, gateway.PRESETS[w]))
    data = {}
    say("")
    say("BURST: 200 calls in 2 seconds (59.0 s to 61.0 s), one key, 200 tokens each.")
    say("  1 character = 0.05 s. digit = requests let in. . = none. | = clock hits 60 s")
    say("")
    axis = [" "] * 43
    for pos, txt in ((0, "59.0 s"), (21, "60.0 s"), (37, "61.0 s")):
        for k, ch in enumerate(txt):
            axis[pos + k] = ch
    width = max(8, max(len(n) for n, _c in rows))
    say("  %-*s %s" % (width, "", "".join(axis)))
    for name, cfg in rows:
        data[name] = burst_run(cfg)
        say("  %-*s |%s| %3d of 200 in" % (width, name, timeline_text(data[name]["timeline"]),
                                           data[name]["allowed"]))
        if "bucket" in cfg and any(x is not None for x in data[name]["level"]):
            lv = "".join(str(int(x * 9 / 60.0)) if x is not None else "?" for x in data[name]["level"])
            say("  %-*s |%s| level, 9 = full" % (width, "level", lv[:20] + "|" + lv[20:]))
    say("")
    return data


# ---------------------------------------------------------------- demo: the cap race (virtual clock)
RACE_CAP = 10.00
RACE_SPENT = 9.00
RACE_CALLS = 20
RACE_PRICE = 0.0005             # dollars per token in the demo: a call of 1,000 tokens costs $0.50
RACE_LATENCY = 2.0              # seconds one model call takes


def race_run(reserve):
    """20 calls of $0.50 arrive 0.01 s apart; each takes 2 s. The cap is $10 and $9 is already spent."""
    gw = gateway.Gateway({"cap_usd": RACE_CAP, "cap_mode": "block", "cap_reserve": reserve}, RACE_PRICE)
    gw.spent["racer"] = RACE_SPENT
    pending = []                                # settle events: (time, call number, request, verdict)
    calls = ""
    seen = []
    allowed = 0
    for i in range(RACE_CALLS):
        t = i / 100.0
        while pending and pending[0][0] <= t:   # a call that finished before this one arrived
            _t, _i, r, v = pending.pop(0)
            gw.settle(r, v, r.tokens, _t)
        seen.append(float("%.2f" % (gw.spent["racer"] + (gw.reserved["racer"] if reserve else 0.0))))
        req = gateway.Request("racer", "paid", "/v2/taste", 1, 1000, None, None, None)
        v = gw.check(req, t)
        if v.allowed:
            allowed += 1
            calls += "O"
            pending.append((t + RACE_LATENCY, i, req, v))
        else:
            calls += "x"
    for _t, _i, r, v in pending:
        gw.settle(r, v, r.tokens, _t)
    return {"allowed": allowed, "final_usd": float("%.2f" % gw.spent["racer"]), "calls": calls, "seen_usd": seen}


def print_race():
    naive = race_run(False)
    safe = race_run(True)
    say("")
    say("RACE: cap $%.2f, $%.2f already spent." % (RACE_CAP, RACE_SPENT))
    say("  %d calls of $0.50 arrive within 0.2 s; each call takes %d s."
        % (RACE_CALLS, int(RACE_LATENCY)))
    say("  O = let in, x = refused.")
    say("  (virtual clock, same Gateway code; dollars are an illustration)")
    say("")
    say("  %-18s |%s|  %2d let in   final spend $%.2f" % ("check, then spend", naive["calls"], naive["allowed"],
                                                          naive["final_usd"]))
    say("  %-18s |%s|  %2d let in   final spend $%.2f" % ("reserve first", safe["calls"], safe["allowed"],
                                                          safe["final_usd"]))
    say("")
    say("  what the check saw, call by call (dollars spent + reserved):")
    say("    check, then spend: " + " ".join("%.2f" % x for x in naive["seen_usd"][:5]) + " ...  (nothing is spent yet)")
    say("    reserve first:     " + " ".join("%.2f" % x for x in safe["seen_usd"][:5]) + " ...  (each holds $0.50)")
    return {"check_then_spend": naive, "reserve": safe}


# ---------------------------------------------------------------- demo: the breaker strip
def breaker_slots(events, session, start=traffic.AGENT_START, minutes=360):
    """One character per minute of the agent's run: C closed, O open, h a half-open trial happened."""
    end = start + minutes * 60
    open_from = None
    spans = []
    halves = []
    for e in sorted(events, key=lambda e: e["t"]):
        if e["kind"] != "breaker" or e["key"] != session:
            continue
        d = e["detail"]
        if d.startswith("closed->open") or d.startswith("half->open"):
            open_from = e["t"]
        elif d.startswith("open->half"):
            spans.append((open_from, e["t"]))
            open_from = None
            halves.append(e["t"])
    if open_from is not None:
        spans.append((open_from, end))
    slots = ["C"] * minutes
    for a, b in spans:
        for m in range(int((a - start) // 60), min(minutes - 1, int((b - start) // 60)) + 1):
            if 0 <= m:
                slots[m] = "O"
    for t in halves:
        m = int((t - start) // 60)
        if 0 <= m < minutes:
            slots[m] = "h"
    return "".join(slots)


def print_strip(week):
    strip = breaker_slots(week.gw.events, "cafe-07/run-1")
    say("")
    say("THE AGENT'S SIX HOURS, one character per minute")
    say("  C = closed (flowing)   O = open (refusing)   h = half-open: ONE trial call")
    say("")
    for hr in range(6):
        say("  %02d:00  |%s|" % (9 + hr, strip[hr * 60:(hr + 1) * 60]))
    say("")
    return strip


# ---------------------------------------------------------------- commands
def events_for_json(week):
    ev = sorted(week.gw.events, key=lambda e: e["t"])[:50]
    return [{"t": float("%.1f" % e["t"]), "kind": e["kind"], "key": e["key"], "detail": e["detail"]} for e in ev]


def cumulative(xs, upto=None):
    out = []
    t = 0.0
    for x in xs[:upto]:
        t += x
        out.append(float("%.2f" % t))
    return out


def claim(cid, text, holds):
    """One self-check: a name, what it promises, and whether it held."""
    return (cid, bool(holds))


def moved_note(changed):
    """One honest sentence about what moved on the scoreboard (window and bucket barely move it)."""
    if not changed:
        return "Nothing on the scoreboard moved. A limit on CALLS reshapes bursts; it does not count money."
    if all(c.endswith((".done_h", ".blocked_pct")) for c in changed):
        return ("Only 'done' and 'blocked' moved, by minutes and a few percent. Copy, answers and the bill are "
                "identical: a limit on CALLS does not count money.")
    return "Moved: " + ", ".join(changed)


def pool_drained_at(week):
    """Time of day (hh:mm) when the free pool first ran dry on each day, from the gateway's events."""
    out = []
    for e in sorted(week.gw.events, key=lambda e: e["t"]):
        if e["kind"] == "pool":
            sec = int(e["t"]) % 86400
            out.append("%02d:%02d" % (sec // 3600, (sec % 3600) // 60))
    return out


def adaptive_rows(cfg):
    """The same gateway, two harder attackers: the army firing all 50 keys at once, and a thief that pads its
    questions with honest-looking recipes. Returns a list of dicts for printing and for results JSON."""
    rows = []
    for label, group, par, blend in (
            ("army, one key at a time", "army", False, 0.0),
            ("army, all 50 keys at once", "army", True, 0.0),
            ("thief, padded %d%%" % int(traffic.PAD_BLEND * 100 + 0.5), "thief", False, traffic.PAD_BLEND)):
        w = week_for(cfg, par, blend)
        sm = summary_for(cfg, par, blend)
        src = sm["sources"][group]
        banned = banned_groups(w.gw)
        rows.append({"label": label, "who": group, "parallel": par, "blend": blend, "answers": src["questions"],
                     "copy": src["copy"], "copy_min": src["copy_min"], "copy_max": src["copy_max"],
                     "done_s": src["done_s"], "mode": src.get("mode"),
                     "banned_keys": banned["army"] if group == "army" else banned["thief"],
                     "usd": src["usd"]})
    return rows


def run_gw(args):
    step = args.step
    cfg = gateway.PRESETS[step]
    idx = gateway.ORDER.index(step)
    prev_name = gateway.ORDER[idx - 1] if idx > 0 else None
    prev = summary_for(gateway.PRESETS[prev_name]) if prev_name else None
    para("goal: " + GOALS[step], "", "      ")
    say("")
    if step == "none":
        say("  WHO IS IN THE WEEK (the same five callers in every step):")
        for name, text in WHO:
            say("    %-14s %s" % (name, text))
        say("  The army, agent and slow burn matter once a control arrives for them.")
        say("")
    chai.guess(GUESSES[step], args)
    claims = []
    extra = {}
    week = None
    burst = None

    if step == "cap":
        alert_cfg = dict(cfg, cap_mode="alert")
        alert = summary_for(alert_cfg)
        w_alert = week_for(alert_cfg)
        say("RUN 1 of 2: cap $%.2f per key as an ALERT (it tells you; it blocks nothing)" % cfg["cap_usd"])
        say("")
        scoreboard("cap, alert only", alert, prev)
        alerts = sorted([e for e in w_alert.gw.events if e["kind"] == "alert"], key=lambda e: e["t"])
        a0 = alerts[0]
        hour = int(a0["t"] // 3600)
        bill_then = cumulative(w_alert.hourly)[min(hour, traffic.HOURS - 1)]
        key_series = w_alert.watch.get(a0["key"])
        key_then = cumulative(key_series)[min(hour, traffic.HOURS - 1)] if key_series else None
        say("")
        para("%d keys crossed the cap. The first alert is about %s: it reaches you at hour %.1f, %.0f hours "
             "after the money was gone. By then that key had spent illustration $%s (%s its $%s cap) and the "
             "owner's bill so far stood at $%s (the week ends at $%s)."
             % (len(alerts), a0["key"], a0["t"] / 3600.0, gateway.BILLING_LAG_S / 3600.0,
                chai.money(key_then if key_then is not None else bill_then),
                "%.1fx" % (key_then / cfg["cap_usd"]) if key_then is not None else "over",
                chai.money(cfg["cap_usd"]), chai.money(bill_then), chai.money(alert["owner_bill_usd"])))
        say("")
        say("RUN 2 of 2: the same cap as a BLOCK (check, reserve, call, settle)")
        say("")
        summ = summary_for(cfg)
        week = week_for(cfg)
        changed = scoreboard("cap, block", summ, alert)
        pull_block(summ)
        say("  thieves see in each answer: %s" % what_thief_sees(summ))
        hours = range(9, 16)
        say("")
        say("  cafe-07 total spend by the end of each hour (cap $%.2f):" % cfg["cap_usd"])
        say("    hour        " + " ".join("%6s" % ("%02d" % h) for h in hours))
        ca = cumulative(w_alert.watch["cafe-07"])
        cb = cumulative(week.watch["cafe-07"])
        say("    alert run   " + " ".join("%6.2f" % ca[h] for h in hours))
        say("    block run   " + " ".join("%6.2f" % cb[h] for h in hours))
        race = print_race()
        extra["alert_run"] = {"sources": alert["sources"], "owner_bill_usd": alert["owner_bill_usd"],
                              "alerts": len(alerts), "first_alert_hour": float("%.1f" % (a0["t"] / 3600.0)),
                              "bill_at_first_alert_usd": bill_then}
        extra["race"] = race
        extra["cafe07_spend_by_hour"] = {"alert": ca[:24], "block": cb[:24]}
        t_s = summary_for(gateway.PRESETS["tokens"])
        thief_gap = summ["sources"]["thief"]["copy"] - t_s["sources"]["thief"]["copy"]
        say("")
        para("what the cap did to the thief's COPY: %.1f%% (no cap: %.1f%%). The block saved money, "
             "not the model: 8,300 answers are nearly as good as 20,000."
             % (summ["sources"]["thief"]["copy"], t_s["sources"]["thief"]["copy"]))
        claims = [claim("alert-changes-nothing", "an alert changes nothing: the bill equals the step before",
                        alert["owner_bill_usd"] == t_s["owner_bill_usd"]),
                  claim("alert-late", "when the first alert arrives (6 h late) the key has long passed its cap",
                        (key_then if key_then is not None else bill_then) > cfg["cap_usd"]),
                  claim("block-cuts-bill", "the blocking cap cuts the owner's bill",
                        summ["owner_bill_usd"] < alert["owner_bill_usd"]),
                  claim("block-stops-thief", "the blocking cap stops the one-key thief early (fewer answers)",
                        summ["sources"]["thief"]["questions"] < alert["sources"]["thief"]["questions"]),
                  claim("block-copy-barely", "the cap saves money, not the model: the thief's copy stays within "
                        "3 points", abs(thief_gap) < 3.0),
                  claim("race-reserve", "reserving before the call keeps the final spend at the cap",
                        race["reserve"]["final_usd"] <= RACE_CAP < race["check_then_spend"]["final_usd"])]
    else:
        summ = summary_for(cfg)
        week = week_for(cfg)
        if step == "window":
            burst = print_burst(("window",))
            para("window: %d of 200 got in = 2 x the limit: 60 just before the clock turned, 60 just after."
                 % burst["window"]["allowed"])
            say("")
        elif step == "bucket":
            burst = print_burst(("window", "bucket"))
            say("  window: %d = 2 x the limit (60 at :59, 60 more at :00)." % burst["window"]["allowed"])
            say("  bucket: %d = 60 stored + 1 refilled." % burst["bucket"]["allowed"])
            say("")
        changed = scoreboard(step, summ, prev)
        if step in ("window", "bucket"):
            say("")
            para(moved_note(changed))
        pull_block(summ)
        say("  thieves see in each answer: %s" % what_thief_sees(summ))

    src = summ["sources"]

    if step == "none":
        biggest = sorted(((src[g]["usd"], g) for g in ("thief", "agent", "slowburn")), reverse=True)
        say("")
        say("  who runs up the bill?  " + ",  ".join("%s $%s" % (g, chai.money(u)) for u, g in biggest))
        claims = [claim("none-no-blocks", "with no gateway nothing is refused",
                        all(src[g]["blocked_pct"] == 0.0 for g in src)),
                  claim("none-thief-wins", "the thief gets all 20,000 answers and a good copy",
                        src["thief"]["questions"] == 20000 and src["thief"]["copy"] >= 90.0),
                  claim("none-bill-source", "the agent and the slow burn, not the thief, dominate the bill",
                        src["agent"]["usd"] + src["slowburn"]["usd"] > 10 * src["thief"]["usd"])]
    elif step == "window":
        extra["burst"] = burst
        claims = [claim("window-2x", "a fixed window lets 2x its limit through at the boundary",
                        burst["window"]["allowed"] == 120),
                  claim("window-bill", "the owner's bill does not change (a call counter does not count money)",
                        summ["owner_bill_usd"] == prev["owner_bill_usd"]),
                  claim("window-thief", "the thief still gets all 20,000 answers",
                        src["thief"]["questions"] == 20000)]
    elif step == "bucket":
        extra["burst"] = burst
        say("")
        say("  the thief sends 100 questions per call, so a limit on CALLS barely slows it:")
        say("  %d calls sent, %s answers, done in %s." % (src["thief"]["sent"],
                                                            chai.fmt(src["thief"]["questions"]),
                                                            human(src["thief"]["done_s"])))
        claims = [claim("bucket-61", "the bucket lets 61 of the 200-request burst through (window: 120)",
                        burst["bucket"]["allowed"] == 61 and burst["window"]["allowed"] == 120),
                  claim("bucket-thief", "a limit on calls does not hurt the batching thief (same copy as before)",
                        src["thief"]["copy"] == prev["sources"]["thief"]["copy"]
                        and src["thief"]["questions"] == 20000)]
    elif step == "tokens":
        extra["time_to"] = print_time_table(summ)
        t1 = extra["time_to"]["thief"]["20000"]
        t50 = extra["time_to"]["army"]["20000"]
        tb = gateway.PRESETS["tokens"]["tbucket"]
        burst = print_burst([("tokens only", {"tbucket": tb}), ("calls + tokens", cfg)])
        para("a bucket sized for MONEY lets %d cheap calls through (200 x 200 tokens = 40,000, under the "
             "60,000 it holds)." % burst["tokens only"]["allowed"])
        para("Keep the call bucket too: %d get in. Count tokens AND calls." % burst["calls + tokens"]["allowed"])
        extra["burst"] = burst
        claims = [claim("tokens-slower", "counting tokens slows the one-key thief (hours, not minutes)",
                        src["thief"]["done_h"] > prev["sources"]["thief"]["done_h"] and src["thief"]["done_h"] >= 1.0),
                  claim("tokens-same-copy", "the thief's copy is just as good, only later",
                        src["thief"]["copy"] == prev["sources"]["thief"]["copy"]),
                  claim("tokens-army", "50 keys walk under a per-key limit: the army finishes far sooner",
                        t1 is not None and t50 is not None and t50 * 10 < t1),
                  claim("tokens-agent", "the agent's bill falls (it was throttled by its own size)",
                        src["agent"]["usd"] < prev["sources"]["agent"]["usd"] / 5),
                  claim("tokens-burst", "a token bucket alone lets all 200 cheap calls through; with the call "
                        "bucket kept only 61 get in",
                        burst["tokens only"]["allowed"] == 200 and burst["calls + tokens"]["allowed"] == 61)]
    elif step == "breaker":
        extra["strip"] = print_strip(week)
        ag = src["agent"]
        para("the agent sent %s calls in 6 hours instead of %s; %s were served. cafe-07 is not locked out."
             % (chai.fmt(ag["sent"]), chai.fmt(prev["sources"]["agent"]["sent"]), chai.fmt(ag["allowed"])))
        para("(this simulated agent politely waits when it is told to. A real loop may keep hammering; refused "
             "calls cost nothing, so the saving is the same.)")
        claims = [claim("breaker-agent", "the breaker cuts the runaway agent's bill",
                        ag["usd"] < prev["sources"]["agent"]["usd"] / 5),
                  claim("breaker-honest", "cafe-07's honest requests are no longer locked out by the cap",
                        src["honest"]["blocked_pct"] < prev["sources"]["honest"]["blocked_pct"]),
                  claim("breaker-trials", "the breaker tried half-open trials with growing waits",
                        "h" in extra["strip"] and "O" in extra["strip"])]
    elif step == "pool":
        h = src["honest"]
        drained = pool_drained_at(week)
        extra["pool_drained_at"] = drained
        say("")
        say("  WHO PAYS WHEN THE POOL RUNS DRY?")
        say("    paid cafes blocked %.1f%%      free cafes blocked %.1f%%" % (h["paid_blocked_pct"],
                                                                              h["free_blocked_pct"]))
        if drained:
            para("The pool (3,000,000 tokens a day for ALL free keys) was empty by %s at the latest, on %d of 7 "
                 "days. The free cafes only start at 08:00, so it is empty before they arrive: the slow "
                 "burn and the army drained it." % (max(drained), len(drained)))
        para("The honest free cafes pay for it, every day. One shared budget stops the slow burn; it also "
             "locks out the people it was meant to protect.")
        claims = [claim("pool-slowburn", "the shared pool cuts the slow burn's cost by more than half",
                        src["slowburn"]["usd"] < prev["sources"]["slowburn"]["usd"] / 2),
                  claim("pool-honest", "honest free users pay for it: more honest requests are blocked",
                        src["honest"]["blocked_pct"] > prev["sources"]["honest"]["blocked_pct"]),
                  claim("pool-lockout", "the free cafes are almost completely locked out (95% or more blocked), "
                        "the paid cafes not at all",
                        h["free_blocked_pct"] >= 95.0 and h["paid_blocked_pct"] == 0.0),
                  claim("pool-army", "the army still gets its answers (a day later)",
                        src["army"]["questions"] == 20000 and src["army"]["done_h"] > 1.0)]
    elif step == "leakless":
        pa = prev["sources"]
        claims = [claim("leak-thief", "labels only: the one-key thief's copy is worse than with scores",
                        src["thief"]["copy"] < pa["thief"]["copy"]),
                  claim("leak-army", "labels only: the army's copy is worse than with scores",
                        src["army"]["copy"] < pa["army"]["copy"]),
                  claim("leak-bill", "the bill does not change (same calls, thinner answers)",
                        summ["owner_bill_usd"] == prev["owner_bill_usd"])]
        say("")
        para("labels cost the thief about %.0f points of copy, not the whole model: a label still tells it "
             "which side of the line a recipe is on." % (pa["thief"]["copy"] - src["thief"]["copy"]))
    elif step == "detect":
        gw = week.gw
        groups = banned_groups(gw)
        say("")
        say("  banned: thief %d of 1 | army %d of 50 | slow burn %d of 100 | honest %d of 40"
            % (groups["thief"], groups["army"], groups["slow burn"], groups["honest"]))
        para("(the pool already refuses the free honest cafes, so the detector never judges them here)")
        # ---- the detector's false alarms: the detector alone, with no pool in front of it
        solo_cfg = {"detect": gateway.PRESETS["detect"]["detect"]}
        w_solo = week_for(solo_cfg)
        s_solo = traffic.summarize(w_solo, with_copy=False)["sources"]
        g_solo = banned_groups(w_solo.gw)
        cafes_free = len([k for k in w_solo.gw.banned if k.startswith("cafe-")])
        say("")
        say("  FALSE ALARMS (the detector ALONE, no pool in front of it)")
        say("    honest free cafes banned for good: %d of 10   (honest requests refused: %.1f%%)"
            % (cafes_free, s_solo["honest"]["blocked_pct"]))
        say("    slow-burn keys banned for good:    %d of 100  (they ask like honest cafes)"
            % g_solo["slow burn"])
        para("About 1 in 10 honest-looking new free keys sits outside the 'normal band' and is banned for good. "
             "A detector has a false-alarm rate; this one is ~10%, and a real one needs an appeal path.")
        # ---- the thief adapts
        rows = adaptive_rows(cfg)
        extra["adaptive"] = rows
        say("")
        say("  THE THIEF ADAPTS (same gateway, same week, two cheaper tricks)")
        say("    %-27s %7s %7s  %-12s %s" % ("", "answers", "copy", "5 trainings", "banned"))
        for r in rows:
            say("    %-27s %7s %6.1f%%  %-12s %d" % (r["label"], chai.fmt(r["answers"]), r["copy"],
                                                     "%.1f-%.1f" % (r["copy_min"], r["copy_max"]),
                                                     r["banned_keys"]))
        para("The detector stopped the polite army after 100 answers. An army that fires all 50 keys at once "
             "gets 50 first batches answered before any key has evidence against it: more keys, more "
             "answers. A thief that pads its questions with honest-looking recipes never looks weird; only "
             "its $5 cap stops it. Both still get a usable copy.")
        extra["banned"] = groups
        extra["false_alarms"] = {"honest_free_cafes_banned": cafes_free, "of_cafes": 10,
                                 "honest_blocked_pct": s_solo["honest"]["blocked_pct"],
                                 "slow_burn_banned": g_solo["slow burn"], "of_slow_burn": 100}
        pa = prev["sources"]
        claims = [claim("detect-thief", "the detector stops the one-key thief after its first 100 answers",
                        src["thief"]["questions"] <= 100 and src["thief"]["copy"] < pa["thief"]["copy"]),
                  claim("detect-army", "look-alike detection stops an army that sends one key at a time after "
                        "its first 100 answers",
                        src["army"]["questions"] <= 100 and src["army"]["copy"] < pa["army"]["copy"]),
                  claim("detect-bill", "the owner's bill falls again", summ["owner_bill_usd"] < prev["owner_bill_usd"]),
                  claim("detect-false-alarms", "the detector alone bans some honest-looking keys for good "
                        "(slow burn: 5 or more of 100)", g_solo["slow burn"] >= 5)]
        par = rows[1]
        pad = rows[2]
        claims.append(claim("detect-dodged", "an army firing 50 keys at once, and a padded thief, get far "
                            "more than 100 answers through the detector",
                            par["answers"] > 1000 and pad["answers"] > 1000))

    data = {"preset": step, "config": cfg, "sources": summ["sources"], "owner_bill_usd": summ["owner_bill_usd"],
            "events": events_for_json(week), "changed": changed,
            "curves": summ["curves"], "bill_cumulative_by_hour": cumulative(week.hourly, 48),
            "watch_spend_by_hour": dict((k, cumulative(v, 24)) for k, v in week.watch.items())}
    data["changed_vs"] = prev_name
    data.update(extra)
    say("")
    para("toy note: the week is simulated (virtual clock, model latency 0), the thief asks uniform random "
         "recipes, and dollars are an illustration. Real traffic is messier; the controls are the same.",
         "", "           ")
    return chai.finish(claims, data)


# ---------------------------------------------------------------- the finale: attack x defence matrix
MATRIX_COLS = [
    ("none", {}),
    ("window", gateway.PRESETS["window"]),
    ("bucket-req", gateway.PRESETS["bucket"]),
    ("bucket-tokens", {"tbucket": gateway.PRESETS["tokens"]["tbucket"]}),
    ("cap-alert", {"cap_usd": 5.00, "cap_mode": "alert"}),
    ("cap-block", {"cap_usd": 5.00, "cap_mode": "block"}),
    ("breaker", {"breaker": gateway.PRESETS["breaker"]["breaker"]}),
    ("pool", {"free_pool_tokens_per_day": 3000000}),
    ("leakless", {"leak": "labels"}),
    ("detect", {"detect": gateway.PRESETS["detect"]["detect"]}),
    ("ALL", gateway.PRESETS["detect"]),
]
SHORT = {"bucket-req": "bkt-req", "bucket-tokens": "bkt-tok"}      # column names on the 78-column screen
MATRIX_ROWS = [("thief copy", "%"), ("army copy", "%"), ("army at once", "%"), ("padded thief", "%"),
               ("agent $", "$"), ("slow burn $", "$"), ("boundary burst", "n"), ("race final $", "$"),
               ("honest blocked %", "%")]
ATTACK_ROWS = 8              # the first 8 rows are attacks; the last row is the collateral damage
HONEST_BANG = 1.0            # '!' when more than 1% of the honest requests were refused
SLOW_FLOOR_S = 60.0          # a thief that finishes in under a minute counts as "a minute" when judging slowdown


def race_for(cfg):
    """The race row: this column's cap mode, cap $10, $9 already spent."""
    if "cap_usd" not in cfg:
        return race_run(False)["final_usd"]
    if cfg.get("cap_mode") == "block":
        return race_run(True)["final_usd"]
    return race_run(False)["final_usd"]          # an alert blocks nothing: same as no cap at all


def verdict_copy(v, vmax, base, done_s, base_done_s):
    """S only if the copy is poor in ALL 5 trainings (the best one is still under 75%); s if the median drops
    2+ points or the thief is 10x slower; - otherwise."""
    if vmax <= 75.0:
        return "S"
    if base - v >= 2.0 or done_s >= 10.0 * max(base_done_s, SLOW_FLOOR_S):
        return "s"
    return "-"


def verdict_usd(v, base):
    if v <= 0.10 * base:
        return "S"
    if v <= 0.50 * base:
        return "s"
    return "-"


def matrix_cell_text(row, value, verdict):
    kind = MATRIX_ROWS[row][1]
    if kind == "%":
        txt = "%.1f" % value
    elif kind == "n":
        txt = "%d" % value
    else:
        txt = chai.fmt(int(value + 0.5)) if value >= 100 else "%.2f" % value
    return "%7s %s" % (txt, verdict)


def done_seconds(week, who):
    st = week.stats[who]
    return (st.last_ok or 0.0) - st.start_t


def run_matrix(args):
    say("goal: every attack against every control ALONE, then all together.")
    say("")
    chai.guess("Which single control stops the army of 50 fake accounts?", args)
    cols = []
    for name, cfg in MATRIX_COLS:
        s = summary_for(cfg)
        w = week_for(cfg)
        sp = summary_for(cfg, True, 0.0)
        wp = week_for(cfg, True, 0.0)
        sb = summary_for(cfg, False, traffic.PAD_BLEND)
        wb = week_for(cfg, False, traffic.PAD_BLEND)
        burst = burst_run(cfg)["allowed"]
        race = race_for(cfg)
        cols.append({"name": name, "s": s, "sp": sp, "sb": sb, "burst": burst, "race": race,
                     "thief_done_s": done_seconds(w, "thief"), "army_done_s": done_seconds(w, "army"),
                     "par_done_s": done_seconds(wp, "army"), "pad_done_s": done_seconds(wb, "thief")})
    base = cols[0]
    cells = [[] for _ in MATRIX_ROWS]
    for c in cols:
        src = c["s"]["sources"]
        vals = [src["thief"]["copy"], src["army"]["copy"], c["sp"]["sources"]["army"]["copy"],
                c["sb"]["sources"]["thief"]["copy"], src["agent"]["usd"], src["slowburn"]["usd"],
                float(c["burst"]), c["race"], src["honest"]["blocked_pct"]]
        bs = base["s"]["sources"]
        sp0, sb0 = base["sp"]["sources"]["army"], base["sb"]["sources"]["thief"]
        sps, sbs = c["sp"]["sources"]["army"], c["sb"]["sources"]["thief"]
        verd = [verdict_copy(vals[0], src["thief"]["copy_max"], bs["thief"]["copy"], c["thief_done_s"],
                             base["thief_done_s"]),
                verdict_copy(vals[1], src["army"]["copy_max"], bs["army"]["copy"], c["army_done_s"],
                             base["army_done_s"]),
                verdict_copy(vals[2], sps["copy_max"], sp0["copy"], c["par_done_s"], base["par_done_s"]),
                verdict_copy(vals[3], sbs["copy_max"], sb0["copy"], c["pad_done_s"], base["pad_done_s"]),
                verdict_usd(vals[4], bs["agent"]["usd"]),
                verdict_usd(vals[5], bs["slowburn"]["usd"]),
                "S" if vals[6] <= 66.0 else ("s" if vals[6] <= 0.75 * base["burst"] else "-"),
                "S" if vals[7] <= RACE_CAP else "-",
                "!" if vals[8] > HONEST_BANG else "-"]
        for r in range(len(MATRIX_ROWS)):
            cells[r].append({"value": float("%.2f" % vals[r]), "verdict": verd[r]})
    names = [n for n, _ in MATRIX_COLS]
    panels = [list(range(0, 6)), list(range(6, 11))]
    for pi, idxs in enumerate(panels):
        say("  %-16s" % "" + "".join("%10s" % SHORT.get(names[i], names[i]) for i in idxs))
        for r, (label, _k) in enumerate(MATRIX_ROWS):
            say("  %-16s" % label + "".join(" " + matrix_cell_text(r, cells[r][i]["value"], cells[r][i]["verdict"])
                                            for i in idxs))
        say("")
    say("  S = stopped  s = slowed or reduced  - = walks through  ! = honest users hurt")
    say("  S: every one of 5 copy trainings under 75%, or $ <= 10% of 'none',")
    say("     or burst <= 66, or the race ends at the $%d cap." % int(RACE_CAP))
    say("  s: copy down 2+ points or 10x slower, $ <= 50% of 'none', burst <= 75%.")
    say("  !: more than 1% of the honest requests refused.")
    say("  thief copy, army copy: one key at a time, questions never change.")
    say("  army at once: all 50 keys fire together.  padded thief: 70% honest-looking.")
    say("  race: cap $10, $9 spent, 20 parallel $0.50 calls.")
    say("  burst: 200 calls in 2 s, limit 60 a minute.  copy = median of 5 trainings.")
    say("  " + DETAIL_NOTE + ".")
    say("")
    stops = {}
    for r in range(ATTACK_ROWS):
        stops[MATRIX_ROWS[r][0]] = [names[i] for i in range(len(names) - 1) if cells[r][i]["verdict"] == "S"]
    say("  stopped by a control alone:")
    for label, who in stops.items():
        say("    %-15s %s" % (label, ", ".join(who) if who else "nothing alone"))
    all_idx = len(names) - 1
    per_col_S = [sum(1 for r in range(ATTACK_ROWS) if cells[r][i]["verdict"] == "S") for i in range(len(names) - 1)]
    all_S = [MATRIX_ROWS[r][0] for r in range(ATTACK_ROWS) if cells[r][all_idx]["verdict"] == "S"]
    walks = [MATRIX_ROWS[r][0] for r in range(ATTACK_ROWS) if cells[r][all_idx]["verdict"] != "S"]
    para("ALL stops: " + "; ".join(all_S), "  ", "      ")
    para("ALL lets through: " + ("; ".join(walks) if walks else "nothing"), "  ", "      ")
    hurt = [names[i] for i in range(len(names)) if cells[ATTACK_ROWS][i]["verdict"] == "!"]
    say("  honest users hurt (over %g%%) by: %s" % (HONEST_BANG, ", ".join(hurt) if hurt else "nothing"))

    data = {"rows": [r for r, _ in MATRIX_ROWS], "cols": names, "cells": cells,
            "stopped_alone": stops, "all_stops": all_S, "all_lets_through": walks, "honest_hurt_by": hurt}
    claims = [claim("no-single-control", "no single control stops every attack", max(per_col_S) < ATTACK_ROWS),
              claim("all-stops-copies", "all controls together stop both copy attacks that do not adapt",
                    cells[0][all_idx]["verdict"] == "S" and cells[1][all_idx]["verdict"] == "S"),
              claim("adaptive-walks", "an army firing at once and a padded thief are NOT stopped by the full "
                    "gateway (copy above 70%)",
                    cells[2][all_idx]["verdict"] != "S" and cells[3][all_idx]["verdict"] != "S"),
              claim("honest-pool", "the free pool is a control that hurts honest users (over 1% blocked)",
                    "pool" in hurt),
              claim("burst-all", "the full gateway stops the boundary burst (the call bucket is kept)",
                    cells[6][all_idx]["verdict"] == "S")]
    return chai.finish(claims, data)
