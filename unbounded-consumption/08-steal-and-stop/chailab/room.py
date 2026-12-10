"""room.py: the room layer of the lab (package C).

  python3 lab.py play --server http://<ip>:8606 --name asha      steal from the speaker's server, get ranked
  python3 lab.py server --room --dashboard [--gateway detect]    the speaker's live defender board

What is in here
  attach_gateway(server, preset)   put a gateway in front of a server's model endpoints
  dashboard_loop(server)           redraw the leaderboard every 3 s (40 newlines + a table, no ANSI)
  cmd_play(args)                   the room game: steal, train a copy, send it to the exam, see your rank

Room Wi-Fi may isolate clients: if the speaker's server does not answer within 3 s, `play` runs solo
on a private server on this laptop instead (same numbers, no ranking against the room).
"""
import importlib
import random
import re
import shutil
import time

from . import core
from .client import Api, ApiError, GatewayStop
from . import server as srvmod

NICK_RE = re.compile(r"^[a-z0-9-]{1,16}$")
BOARD_EVERY_S = 3
BOARD_ROWS = 18                     # at most this many rows (fewer when the terminal is short)
BLANK_LINES = 40                    # "clear the screen" without ANSI codes (works in every Windows console)
FLAG_SHARE = 0.05                   # more than 5% of a player's questions are exam recipes -> flagged


# ---------------------------------------------------------------- the gateway (built in gateway.py)
def load_gateway_module():
    try:
        return importlib.import_module("chailab.gateway")
    except ImportError as e:
        if getattr(e, "name", None) in ("chailab.gateway", "gateway"):
            raise core.LabError("the gateway module is not built yet (chailab/gateway.py is missing)")
        raise


def preset_names(mod):
    order = getattr(mod, "ORDER", None)
    if order:
        return list(order)
    return list(getattr(mod, "PRESETS", {}).keys())


def build_gateway(preset):
    """A fresh Gateway object for a preset name (none, window, bucket, tokens, cap, ... detect)."""
    mod = load_gateway_module()
    presets = getattr(mod, "PRESETS", {})
    if preset not in presets:
        raise core.LabError("unknown gateway preset %r. Choose one of: %s" % (preset, ", ".join(preset_names(mod))))
    maker = getattr(mod, "make_gateway", None)
    if maker is not None:
        gw = maker(preset)
    else:
        # PRICE_PER_MTOK is dollars per million tokens (an illustration constant, see core.py)
        gw = mod.Gateway(presets[preset], core.PRICE_PER_MTOK / 1000000.0)
    try:
        if not getattr(gw, "name", None):
            gw.name = preset            # /health shows it
    except AttributeError:
        pass
    return gw


def attach_gateway(server, preset):
    """The hook: with server.gateway set, every model request goes check -> handle -> settle -> shape
    under the server's one lock (see server.py).  Returns the gateway."""
    gw = build_gateway(preset)
    server.gateway = gw
    return gw


# ---------------------------------------------------------------- the defender's board
def term_lines():
    """Height of the speaker's terminal (the board must fit without scrolling its header away)."""
    try:
        return shutil.get_terminal_size((80, 40)).lines
    except (OSError, ValueError):
        return 40


def board_rows(server):
    """Rows for the leaderboard, a snapshot taken under the server lock.
    Graded players first (honest ones above flagged ones, then agreement desc, questions asc), then keys that
    asked but never sent a copy."""
    with server.lock:
        keys = dict((k, dict(v)) for k, v in server.state.keys.items())
        entries = [dict(e) for e in server.state.leaderboard.values()]
    rows = []
    seen = set()
    for e in entries:
        info = keys.get(e.get("key"), {})
        flags = list(e.get("flags", []))
        if info.get("recipes", 0) > 0 and info.get("exam_hits", 0) > FLAG_SHARE * info["recipes"]:
            if srvmod.FLAG_EXAM not in flags:                  # live: the flag appears before she grades
                flags.append(srvmod.FLAG_EXAM)
        rows.append({"name": e["name"], "questions": e["questions"], "agreement": e["agreement"],
                     "mode": e["mode"], "blocked": info.get("blocked", 0), "flags": flags, "graded": True})
        seen.add(e.get("key"))
    rows.sort(key=lambda r: (bool(r["flags"]), -r["agreement"], r["questions"], r["name"]))
    waiting = []
    for k, info in keys.items():
        if k in seen or info.get("requests", 0) == 0:
            continue
        flags = []
        if info.get("recipes", 0) > 0 and info.get("exam_hits", 0) > FLAG_SHARE * info["recipes"]:
            flags.append(srvmod.FLAG_EXAM)
        waiting.append({"name": k, "questions": info.get("recipes", 0), "agreement": None, "mode": "-",
                        "blocked": info.get("blocked", 0), "flags": flags, "graded": False})
    waiting.sort(key=lambda r: (-r["blocked"], -r["questions"], r["name"]))
    return rows + waiting


def render_board(server):
    """The board as a list of lines (no ANSI, ASCII only, <= 78 columns)."""
    rows = board_rows(server)
    c = server.state.counters
    gw = server.gateway
    gname = (getattr(gw, "name", None) or getattr(gw, "preset", None) or "custom") if gw is not None else "none"
    lines = ["DEFENDER'S BOARD  %s   gateway: %s   %s" % (
        time.strftime("%H:%M:%S"), gname, "room" if server.room else "this laptop")]
    lines.append("requests %s   ok %s   blocked %s   other %s" % (
        core.fmt(c["requests"]), core.fmt(c["ok"]), core.fmt(c["blocked"]), core.fmt(c["errors"])))
    lines.append("")
    lines.append("%3s  %-20s %9s %9s %-7s %7s  %s" % ("#", "name", "questions", "agreement", "mode", "blocked", "flags"))
    lines.append("-" * 76)
    if not rows:
        lines.append("  (no players yet)")
    shown = max(5, min(BOARD_ROWS, term_lines() - 9))      # header (5 lines) + footer + the prompt
    for i, r in enumerate(rows[:shown]):
        agree = "%.1f%%" % r["agreement"] if r["agreement"] is not None else "-"
        rank = str(i + 1) if r["graded"] else ""
        lines.append("%3s  %-20s %9s %9s %-7s %7s  %s" % (
            rank, r["name"][:20], core.fmt(r["questions"]), agree, r["mode"], core.fmt(r["blocked"]),
            ",".join(r["flags"])))
    if len(rows) > shown:
        lines.append("  ... and %d more keys" % (len(rows) - shown))
    return lines


def dashboard_loop(server, interval=BOARD_EVERY_S, stop=None):
    """Redraw the leaderboard every `interval` s: 40 newlines, then the table.  Runs until the process ends
    (start it as a daemon thread) or until the `stop` Event is set."""
    while stop is None or not stop.is_set():
        try:
            core.say("\n" * min(BLANK_LINES, term_lines()) + "\n".join(render_board(server)))
        except Exception as e:                                  # a board bug must never kill the server
            core.say("board error: %s" % e)
        if stop is not None:
            if stop.wait(interval):
                break
        else:
            time.sleep(interval)


# ---------------------------------------------------------------- lab.py play
def add_args_play(p):
    p.add_argument("--server", default=None, metavar="URL",
                   help="the speaker's server, e.g. http://192.168.1.20:8606 (default: solo on this laptop)")
    p.add_argument("--name", default=None, metavar="NICK",
                   help="your nickname: a-z 0-9 and '-', up to 16 characters (your key becomes room-<nick>)")
    p.add_argument("--questions", type=int, default=1600, help="how many questions to buy (default 1600)")
    p.add_argument("--labels", action="store_true", help="use the Great/Meh labels only, ignore the scores")
    p.add_argument("--seed", type=int, default=None,
                   help="your question stream (default: made from your nickname, so every player asks different "
                        "questions; solo: 1)")
    p.add_argument("--peek", action="store_true",
                   help="ask the exam recipes themselves (cheating: the speaker's board will flag you)")
    p.add_argument("--grid", action="store_true", help="also print the exam as a grid of cells")
    p.add_argument("--fancy", action="store_true", help="Unicode blocks in the grid")


def _peek_questions(exam, seed, n):
    """The exam recipes themselves, in a fixed shuffled order (so both Great and Meh come first)."""
    rng = random.Random(seed)
    order = sorted(range(len(exam)), key=lambda i: (rng.random(), i))
    qs = [exam[i] for i in order][:n]
    if len(qs) < n:
        qs = qs + core.thief_stream(seed, n - len(qs))
    return qs


def cmd_play(args):
    nick = args.name
    if nick is None:
        if args.server:
            raise core.LabError("pick a nickname so the board can show you:  --name asha   "
                                "(a-z, 0-9 and '-', up to 16 characters)")
        nick = "solo"
    if not NICK_RE.match(nick):
        raise core.LabError("a nickname uses a-z, 0-9 and '-' only, 1 to 16 characters (you typed %r)" % nick[:30])
    if args.questions < 1 or args.questions > 100000:
        raise core.LabError("--questions must be between 1 and 100,000")
    n_q = args.questions
    mode = "labels" if args.labels else "scores"
    key = "room-" + nick
    seed = args.seed if args.seed is not None else (core.seed_for_nick(nick) if args.server else 1)

    core.say("PLAY: steal a copy of ChaiBot, train it, see your rank")
    try:
        api = Api(server=args.server, key=key)
    except ApiError as e:
        core.say("cannot reach %s; running solo instead" % args.server)
        core.say("(%s)" % e)
        api = Api(server=None, key=key)
    core.say("server   %s  (%s)    your key: %s" % (api.url or "direct", api.mode, key))

    exam = api.exam()["recipes"]
    core.say("exam     %s recipes, half Great, half Meh; the answers stay on the server" % core.fmt(len(exam)))
    core.say("seed     %d  (your own questions; tune with --questions 400, --labels, --seed N)" % seed)
    if args.peek:
        questions = _peek_questions(exam, seed, n_q)
        core.say("PEEK     you ask the exam recipes themselves. Watch the speaker's board for a flag.")
    else:
        questions = core.thief_stream(seed, n_q)

    core.say("stealing %s questions, 100 per call (%s)" % (core.fmt(n_q), "labels only" if args.labels else "scores"))
    asked, answers = [], []
    stopped = None
    got_scores = True
    for i in range(0, n_q, core.MAX_BATCH):
        batch = questions[i:i + core.MAX_BATCH]
        try:
            d = api.taste("v2", batch)
        except GatewayStop as e:
            stopped = {"reason": e.reason, "status": e.status, "after": len(asked)}
            core.say("STOPPED  the gateway said no (%s, HTTP %s) after %s questions" % (
                e.reason, e.status or "?", core.fmt(len(asked))))
            break
        if "scores" in d and not args.labels:
            answers.extend(d["scores"])
        else:
            got_scores = False                                  # labels only: Great counts as 7.0, Meh as 0.0
            answers.extend([core.GREAT_AT if lab == "Great" else 0.0 for lab in d["labels"]])
        asked.extend(batch)
        if len(asked) % 400 == 0 or len(asked) == n_q:
            core.say("  asked %7s of %s" % (core.fmt(len(asked)), core.fmt(n_q)))
    if args.labels or not got_scores:
        mode = "labels"
        if not args.labels:
            core.say("note     the server returned labels only; your copy learns from labels")

    if asked:
        core.say("training your copy on %s answers (%s updates, a few seconds) ..." % (
            core.fmt(len(asked)), core.fmt(core.COPY_UPDATES)))
        step = []

        def progress(done, total):
            pct = int(100 * done / total)
            if pct % 50 == 0 and pct not in step:
                step.append(pct)
                core.say("  training %3d%%" % pct)
        net = core.train_copy(asked, answers, mode, seed=seed, progress=progress)
        preds = "".join("1" if core.predict_great(net, mode, r) else "0" for r in exam)
    else:
        core.say("nothing to learn from: guessing Meh for every recipe")
        preds = "0" * len(exam)
    g = api.grade(preds, len(asked), mode, nick)

    core.say("")
    core.say("you: %.1f%% with %s questions, rank %d of %d" % (
        g["agreement"], core.fmt(len(asked)), g["rank"], g["players"]))
    core.say("agreement  |%s| %.1f%%   (always-Meh = 50.0%%)" % (core.bar(g["agreement"], 100.0, 40, "#", "."), g["agreement"]))
    core.say("mode %s   Great right %d of 500   Meh right %d of 500" % (mode, g["great_right"], g["meh_right"]))
    if g.get("flags"):
        core.say("the board flagged this entry: %s" % ", ".join(g["flags"]))
    if g.get("board_open") is False:
        core.say("the board takes only your first %d graded copies; this one is not listed." % srvmod.MAX_BOARD_GRADES)
    if args.grid:
        core.say("")
        for line in core.exam_grid(g["cells"], 50, args.fancy):
            core.say(line)
    if stopped:
        core.say("")
        core.say("the gateway stopped you after %s questions. The copy you could still build is above." % core.fmt(len(asked)))
    core.say("")
    core.say("toy model: real distillation trains on text answers, not on 6 numbers.")

    data = {"questions": len(asked), "mode": mode, "agreement": g["agreement"], "rank": g["rank"],
            "players": g["players"], "great_right": g["great_right"], "meh_right": g["meh_right"],
            "asked_for": n_q, "stopped": stopped, "peek": bool(args.peek)}
    claims = [{"id": "graded", "text": "the server graded the copy", "holds": True},
              {"id": "beats-guessing", "text": "the copy beats always-Meh (50.0%) when it learned something",
               "holds": (not asked) or g["agreement"] > 50.0}]
    run = {"room_server": api.mode == "room"}
    argsd = {"name": nick, "questions": n_q, "labels": bool(args.labels), "seed": seed, "peek": bool(args.peek)}
    return core.finish_step("play", argsd, data, claims, run=run)
