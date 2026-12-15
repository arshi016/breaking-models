"""gw_steps.py: `python3 lab.py gw <step>` and `python3 lab.py matrix`.

Every gw step replays the SAME simulated week through the gateway as built so far, and prints the same
scoreboard. Look only for what changed (marked <-). Copy quality is the median of 5 trainings.
"""
import json

import common
from guard import gateway, simulated_week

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
DETAIL_NOTE = "all $ are an illustration: $%s per million tokens (a lab constant)" % common.money(common.DOLLARS_PER_MILLION_TOKENS)


# ---------------------------------------------------------------- small helpers
say = common.say


def print_paragraph(text, indent="  ", sub=None):
    common.wrapped(text, 78, indent, sub)


def as_time(seconds):
    if seconds is None:
        return "-"
    if seconds < 90:
        return "%d s" % int(seconds + 0.5)
    if seconds < 5400:
        return "%d min" % int(seconds / 60.0 + 0.5)
    return "%.1f h" % (seconds / 3600.0)


def percent_bar(value, width=20, lo=0.0, hi=100.0):
    """A bar for a percentage; any value above lo shows at least one character."""
    frac = (value - lo) / (hi - lo)
    n = int(frac * width + 0.5)
    if value > lo and n == 0:
        n = 1
    n = max(0, min(width, n))
    return "#" * n + "." * (width - n)


def week_for(config, parallel=False, blend=0.0):
    """Run one week (cached inside this process: gw cap and matrix use some configs twice)."""
    key = json.dumps([config, parallel, blend], sort_keys=True)
    if key not in week_for.cache:
        week_for.cache[key] = simulated_week.run_week(config, parallel=parallel, blend=blend)
    return week_for.cache[key]


week_for.cache = {}


def summary_for(config, parallel=False, blend=0.0):
    """The scoreboard numbers for a config, with the real copy trainings (median of 5)."""
    key = json.dumps([config, parallel, blend], sort_keys=True)
    if key not in summary_for.cache:
        w = week_for(config, parallel, blend)
        s = simulated_week.summarize(w)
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
def changed_fields(summary, previous):
    """Names of the numbers that differ from the previous step, like 'thief.copy'."""
    if previous is None:
        return []
    out = []
    fields = ("copy", "done_h", "questions", "usd", "blocked_pct")
    for g, _label in LABELS:
        a, b = summary["sources"][g], previous["sources"][g]
        for f in fields:
            if a[f] != b[f]:
                out.append("%s.%s" % (g, f))
    if summary["owner_bill_usd"] != previous["owner_bill_usd"]:
        out.append("owner_bill_usd")
    return out


def scoreboard(title, summary, previous):
    """Print the scoreboard. Rows that changed since `prev` end with <-. Returns the changed field names."""
    changed = changed_fields(summary, previous)
    say("GATEWAY: %s     one simulated week, same traffic every step" % title)
    say("")
    say("  %-16s %6s %7s %8s %10s %8s" % ("", "copy", "done", "answers", "$ billed", "blocked"))
    for g, label in LABELS:
        s = summary["sources"][g]
        mark = "  <-" if any(c.startswith(g + ".") for c in changed) else ""
        copy = "%.1f%%" % s["copy"] if s["copy"] is not None else "-"
        done = "%.1f h" % s["done_h"] if s["done_h"] is not None else "-"
        ans = common.with_commas(s["questions"]) if s["questions"] is not None else "-"
        say("  %-16s %6s %7s %8s %10s %7.1f%%%s" % (label, copy, done, ans, common.money(s["usd"]),
                                                    s["blocked_pct"], mark))
    mark = "  <-" if "owner_bill_usd" in changed else ""
    say("  %-16s %6s %7s %8s %10s%s" % ("OWNER'S BILL", "", "", "", common.money(summary["owner_bill_usd"]), mark))
    honest = summary["sources"]["honest"]
    say("  honest users blocked: paid cafes %.1f%%, free cafes %.1f%%" % (honest["paid_blocked_pct"], honest["free_blocked_pct"]))
    say("")
    say("  copy = how well the thief copied ChaiBot (median of 5 trainings)")
    say("  done = hours until the thief's last answer")
    if previous is not None:
        say("  <- = this number changed because of the control you just added")
    say("  " + DETAIL_NOTE + ".")
    return changed


def pull_block(summary):
    """The three numbers that pull against each other."""
    best = max(("thief", "army"), key=lambda g: summary["sources"][g]["copy"])
    b = summary["sources"][best]
    honest = summary["sources"]["honest"]
    say("")
    say("  THE THREE THAT PULL AGAINST EACH OTHER")
    say("  1. best copy a thief built (%s): %.1f%%   (5 trainings: %.1f to %.1f)"
        % (best, b["copy"], b["copy_min"], b["copy_max"]))
    say("       coin flip |%s| perfect" % percent_bar(b["copy"], 30, 50.0, 100.0))
    say("  2. what it cost that thief: %s answers, %s, illustration $%s"
        % (common.with_commas(b["questions"]), as_time(b["done_s"]), common.money(b["usd"])))
    say("  3. honest requests blocked: %.1f%%" % honest["blocked_pct"])
    say("       none      |%s| all" % percent_bar(honest["blocked_pct"], 30))


def what_thief_sees(summary):
    mode = summary["sources"]["thief"].get("mode", "scores")
    if mode == "labels":
        return "labels only (scores dropped by the gateway)"
    return "scores and labels"


def time_table(summary):
    """Time until a copy has N answers, for the thief and the army (from the curves)."""
    marks = (5000, 10000, 20000)
    rows = []
    for g, label in (("thief", "thief, 1 key"), ("army", "army, 50 keys")):
        curve = summary["curves"][g]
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


def print_time_table(summary):
    marks, rows = time_table(summary)
    say("")
    say("  time until the copy has N answers:  " + "".join("%10s" % common.with_commas(m) for m in marks))
    for _g, label, cells in rows:
        say("    %-32s" % label + "".join("%10s" % (as_time(c) if c is not None else "never") for c in cells))
    return dict((g, dict((str(m), c) for m, c in zip(marks, cells))) for g, _l, cells in rows)


# ---------------------------------------------------------------- demo: the boundary burst
def burst_run(config, n=200):
    """200 requests spread over 2 seconds, 59.0 s to 61.0 s, one key, 200 tokens each."""
    gw = gateway.Gateway(config)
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
    for name, config in rows:
        data[name] = burst_run(config)
        say("  %-*s |%s| %3d of 200 in" % (width, name, timeline_text(data[name]["timeline"]),
                                           data[name]["allowed"]))
        if "bucket" in config and any(x is not None for x in data[name]["level"]):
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
def breaker_slots(events, session, start=simulated_week.AGENT_START, minutes=360):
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
def cumulative(xs, upto=None):
    out = []
    t = 0.0
    for x in xs[:upto]:
        t += x
        out.append(float("%.2f" % t))
    return out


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


def adaptive_rows(config):
    """The same gateway, two harder attackers: the army firing all 50 keys at once, and a thief that pads its
    questions with honest-looking recipes. Returns a list of dicts to print."""
    rows = []
    for label, group, par, blend in (
            ("army, one key at a time", "army", False, 0.0),
            ("army, all 50 keys at once", "army", True, 0.0),
            ("thief, padded %d%%" % int(simulated_week.PAD_BLEND * 100 + 0.5), "thief", False, simulated_week.PAD_BLEND)):
        w = week_for(config, par, blend)
        sm = summary_for(config, par, blend)
        callers = sm["sources"][group]
        banned = banned_groups(w.gw)
        rows.append({"label": label, "who": group, "parallel": par, "blend": blend, "answers": callers["questions"],
                     "copy": callers["copy"], "copy_min": callers["copy_min"], "copy_max": callers["copy_max"],
                     "done_s": callers["done_s"], "mode": callers.get("mode"),
                     "banned_keys": banned["army"] if group == "army" else banned["thief"],
                     "usd": callers["usd"]})
    return rows


def run_gw(args):
    step = args.step
    config = gateway.PRESETS[step]
    position = gateway.ORDER.index(step)
    previous_step = gateway.ORDER[position - 1] if position > 0 else None
    previous = summary_for(gateway.PRESETS[previous_step]) if previous_step else None
    print_paragraph("goal: " + GOALS[step], "", "      ")
    say("")
    if step == "none":
        say("  WHO IS IN THE WEEK (the same five callers in every step):")
        for name, text in WHO:
            say("    %-14s %s" % (name, text))
        say("  The army, agent and slow burn matter once a control arrives for them.")
        say("")
    common.guess(GUESSES[step], args)
    week = None
    burst = None

    if step == "cap":
        alert_cfg = dict(config, cap_mode="alert")
        alert = summary_for(alert_cfg)
        alert_week = week_for(alert_cfg)
        say("RUN 1 of 2: cap $%.2f per key as an ALERT (it tells you; it blocks nothing)" % config["cap_usd"])
        say("")
        scoreboard("cap, alert only", alert, previous)
        alerts = sorted([e for e in alert_week.gw.events if e["kind"] == "alert"], key=lambda e: e["t"])
        first_alert = alerts[0]
        hour = int(first_alert["t"] // 3600)
        bill_then = cumulative(alert_week.hourly)[min(hour, simulated_week.HOURS - 1)]
        key_series = alert_week.watch.get(first_alert["key"])
        key_then = cumulative(key_series)[min(hour, simulated_week.HOURS - 1)] if key_series else None
        say("")
        print_paragraph("%d keys crossed the cap. The first alert is about %s: it reaches you at hour %.1f, %.0f hours "
             "after the money was gone. By then that key had spent illustration $%s (%s its $%s cap) and the "
             "owner's bill so far stood at $%s (the week ends at $%s)."
             % (len(alerts), first_alert["key"], first_alert["t"] / 3600.0, gateway.BILLING_LAG_S / 3600.0,
                common.money(key_then if key_then is not None else bill_then),
                "%.1fx" % (key_then / config["cap_usd"]) if key_then is not None else "over",
                common.money(config["cap_usd"]), common.money(bill_then), common.money(alert["owner_bill_usd"])))
        say("")
        say("RUN 2 of 2: the same cap as a BLOCK (check, reserve, call, settle)")
        say("")
        summary = summary_for(config)
        week = week_for(config)
        changed = scoreboard("cap, block", summary, alert)
        pull_block(summary)
        say("  thieves see in each answer: %s" % what_thief_sees(summary))
        hours = range(9, 16)
        say("")
        say("  cafe-07 total spend by the end of each hour (cap $%.2f):" % config["cap_usd"])
        say("    hour        " + " ".join("%6s" % ("%02d" % hour) for hour in hours))
        alert_spend = cumulative(alert_week.watch["cafe-07"])
        block_spend = cumulative(week.watch["cafe-07"])
        say("    alert run   " + " ".join("%6.2f" % alert_spend[hour] for hour in hours))
        say("    block run   " + " ".join("%6.2f" % block_spend[hour] for hour in hours))
        print_race()
        tokens_summary = summary_for(gateway.PRESETS["tokens"])
        say("")
        print_paragraph("what the cap did to the thief's COPY: %.1f%% (no cap: %.1f%%). The block saved money, "
             "not the model: 8,300 answers are nearly as good as 20,000."
             % (summary["sources"]["thief"]["copy"], tokens_summary["sources"]["thief"]["copy"]))
    else:
        summary = summary_for(config)
        week = week_for(config)
        if step == "window":
            burst = print_burst(("window",))
            print_paragraph("window: %d of 200 got in = 2 x the limit: 60 just before the clock turned, 60 just after."
                 % burst["window"]["allowed"])
            say("")
        elif step == "bucket":
            burst = print_burst(("window", "bucket"))
            say("  window: %d = 2 x the limit (60 at :59, 60 more at :00)." % burst["window"]["allowed"])
            say("  bucket: %d = 60 stored + 1 refilled." % burst["bucket"]["allowed"])
            say("")
        changed = scoreboard(step, summary, previous)
        if step in ("window", "bucket"):
            say("")
            print_paragraph(moved_note(changed))
        pull_block(summary)
        say("  thieves see in each answer: %s" % what_thief_sees(summary))

    callers = summary["sources"]

    if step == "none":
        biggest = sorted(((callers[g]["usd"], g) for g in ("thief", "agent", "slowburn")), reverse=True)
        say("")
        say("  who runs up the bill?  " + ",  ".join("%s $%s" % (g, common.money(u)) for u, g in biggest))
    elif step == "bucket":
        say("")
        say("  the thief sends 100 questions per call, so a limit on CALLS barely slows it:")
        say("  %d calls sent, %s answers, done in %s." % (callers["thief"]["sent"],
                                                            common.with_commas(callers["thief"]["questions"]),
                                                            as_time(callers["thief"]["done_s"])))
    elif step == "tokens":
        print_time_table(summary)
        tb = gateway.PRESETS["tokens"]["tbucket"]
        burst = print_burst([("tokens only", {"tbucket": tb}), ("calls + tokens", config)])
        print_paragraph("a bucket sized for MONEY lets %d cheap calls through (200 x 200 tokens = 40,000, under the "
             "60,000 it holds)." % burst["tokens only"]["allowed"])
        print_paragraph("Keep the call bucket too: %d get in. Count tokens AND calls." % burst["calls + tokens"]["allowed"])
    elif step == "breaker":
        print_strip(week)
        agent = callers["agent"]
        print_paragraph("the agent sent %s calls in 6 hours instead of %s; %s were served. cafe-07 is not locked out."
             % (common.with_commas(agent["sent"]), common.with_commas(previous["sources"]["agent"]["sent"]), common.with_commas(agent["allowed"])))
        print_paragraph("(this simulated agent politely waits when it is told to. A real loop may keep hammering; refused "
             "calls cost nothing, so the saving is the same.)")
    elif step == "pool":
        honest = callers["honest"]
        drained = pool_drained_at(week)
        say("")
        say("  WHO PAYS WHEN THE POOL RUNS DRY?")
        say("    paid cafes blocked %.1f%%      free cafes blocked %.1f%%" % (honest["paid_blocked_pct"],
                                                                              honest["free_blocked_pct"]))
        if drained:
            print_paragraph("The pool (3,000,000 tokens a day for ALL free keys) was empty by %s at the latest, on %d of 7 "
                 "days. The free cafes only start at 08:00, so it is empty before they arrive: the slow "
                 "burn and the army drained it." % (max(drained), len(drained)))
        print_paragraph("The honest free cafes pay for it, every day. One shared budget stops the slow burn; it also "
             "locks out the people it was meant to protect.")
    elif step == "leakless":
        before = previous["sources"]
        say("")
        print_paragraph("labels cost the thief about %.0f points of copy, not the whole model: a label still tells it "
             "which side of the line a recipe is on." % (before["thief"]["copy"] - callers["thief"]["copy"]))
    elif step == "detect":
        gw = week.gw
        groups = banned_groups(gw)
        say("")
        say("  banned: thief %d of 1 | army %d of 50 | slow burn %d of 100 | honest %d of 40"
            % (groups["thief"], groups["army"], groups["slow burn"], groups["honest"]))
        print_paragraph("(the pool already refuses the free honest cafes, so the detector never judges them here)")
        # ---- the detector's false alarms: the detector alone, with no pool in front of it
        detector_only = {"detect": gateway.PRESETS["detect"]["detect"]}
        detector_alone_week = week_for(detector_only)
        detector_alone = simulated_week.summarize(detector_alone_week, with_copy=False)["sources"]
        detector_alone_bans = banned_groups(detector_alone_week.gw)
        cafes_free = len([k for k in detector_alone_week.gw.banned if k.startswith("cafe-")])
        say("")
        say("  FALSE ALARMS (the detector ALONE, no pool in front of it)")
        say("    honest free cafes banned for good: %d of 10   (honest requests refused: %.1f%%)"
            % (cafes_free, detector_alone["honest"]["blocked_pct"]))
        say("    slow-burn keys banned for good:    %d of 100  (they ask like honest cafes)"
            % detector_alone_bans["slow burn"])
        print_paragraph("About 1 in 10 honest-looking new free keys sits outside the 'normal band' and is banned for good. "
             "A detector has a false-alarm rate; this one is ~10%, and a real one needs an appeal path.")
        # ---- the thief adapts
        rows = adaptive_rows(config)
        say("")
        say("  THE THIEF ADAPTS (same gateway, same week, two cheaper tricks)")
        say("    %-27s %7s %7s  %-12s %s" % ("", "answers", "copy", "5 trainings", "banned"))
        for r in rows:
            say("    %-27s %7s %6.1f%%  %-12s %d" % (r["label"], common.with_commas(r["answers"]), r["copy"],
                                                     "%.1f-%.1f" % (r["copy_min"], r["copy_max"]),
                                                     r["banned_keys"]))
        print_paragraph("The detector stopped the polite army after 100 answers. An army that fires all 50 keys at once "
             "gets 50 first batches answered before any key has evidence against it: more keys, more "
             "answers. A thief that pads its questions with honest-looking recipes never looks weird; only "
             "its $5 cap stops it. Both still get a usable copy.")

    say("")
    print_paragraph("toy note: the week is simulated (virtual clock, model latency 0), the thief asks uniform random "
         "recipes, and dollars are an illustration. Real traffic is messier; the controls are the same.",
         "", "           ")
    return 0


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


def race_for(config):
    """The race row: this column's cap mode, cap $10, $9 already spent."""
    if "cap_usd" not in config:
        return race_run(False)["final_usd"]
    if config.get("cap_mode") == "block":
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
        txt = common.with_commas(int(value + 0.5)) if value >= 100 else "%.2f" % value
    return "%7s %s" % (txt, verdict)


def done_seconds(week, who):
    st = week.stats[who]
    return (st.last_ok or 0.0) - st.start_t


def run_matrix(args):
    say("goal: every attack against every control ALONE, then all together.")
    say("")
    common.guess("Which single control stops the army of 50 fake accounts?", args)
    cols = []
    for name, config in MATRIX_COLS:
        s = summary_for(config)
        w = week_for(config)
        army_at_once = summary_for(config, True, 0.0)
        army_at_once_week = week_for(config, True, 0.0)
        padded_thief = summary_for(config, False, simulated_week.PAD_BLEND)
        padded_thief_week = week_for(config, False, simulated_week.PAD_BLEND)
        burst = burst_run(config)["allowed"]
        race = race_for(config)
        cols.append({"name": name, "s": s, "sp": army_at_once, "sb": padded_thief, "burst": burst, "race": race,
                     "thief_done_s": done_seconds(w, "thief"), "army_done_s": done_seconds(w, "army"),
                     "par_done_s": done_seconds(army_at_once_week, "army"), "pad_done_s": done_seconds(padded_thief_week, "thief")})
    base = cols[0]
    cells = [[] for _ in MATRIX_ROWS]
    for c in cols:
        callers = c["s"]["sources"]
        values = [callers["thief"]["copy"], callers["army"]["copy"], c["sp"]["sources"]["army"]["copy"],
                c["sb"]["sources"]["thief"]["copy"], callers["agent"]["usd"], callers["slowburn"]["usd"],
                float(c["burst"]), c["race"], callers["honest"]["blocked_pct"]]
        before_any_control = base["s"]["sources"]
        army_at_once_before, padded_thief_before = base["sp"]["sources"]["army"], base["sb"]["sources"]["thief"]
        army_at_once_now, padded_thief_now = c["sp"]["sources"]["army"], c["sb"]["sources"]["thief"]
        verdicts = [verdict_copy(values[0], callers["thief"]["copy_max"], before_any_control["thief"]["copy"], c["thief_done_s"],
                             base["thief_done_s"]),
                verdict_copy(values[1], callers["army"]["copy_max"], before_any_control["army"]["copy"], c["army_done_s"],
                             base["army_done_s"]),
                verdict_copy(values[2], army_at_once_now["copy_max"], army_at_once_before["copy"], c["par_done_s"], base["par_done_s"]),
                verdict_copy(values[3], padded_thief_now["copy_max"], padded_thief_before["copy"], c["pad_done_s"], base["pad_done_s"]),
                verdict_usd(values[4], before_any_control["agent"]["usd"]),
                verdict_usd(values[5], before_any_control["slowburn"]["usd"]),
                "S" if values[6] <= 66.0 else ("s" if values[6] <= 0.75 * base["burst"] else "-"),
                "S" if values[7] <= RACE_CAP else "-",
                "!" if values[8] > HONEST_BANG else "-"]
        for r in range(len(MATRIX_ROWS)):
            cells[r].append({"value": float("%.2f" % values[r]), "verdict": verdicts[r]})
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
    all_S = [MATRIX_ROWS[r][0] for r in range(ATTACK_ROWS) if cells[r][all_idx]["verdict"] == "S"]
    walks = [MATRIX_ROWS[r][0] for r in range(ATTACK_ROWS) if cells[r][all_idx]["verdict"] != "S"]
    print_paragraph("ALL stops: " + "; ".join(all_S), "  ", "      ")
    print_paragraph("ALL lets through: " + ("; ".join(walks) if walks else "nothing"), "  ", "      ")
    hurt = [names[i] for i in range(len(names)) if cells[ATTACK_ROWS][i]["verdict"] == "!"]
    say("  honest users hurt (over %g%%) by: %s" % (HONEST_BANG, ", ".join(hurt) if hurt else "nothing"))

    return 0
