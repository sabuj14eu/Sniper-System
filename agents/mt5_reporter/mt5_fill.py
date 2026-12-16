#!/usr/bin/env python3
"""mt5_fill.py -- give the platform the bars MT5 holds and the platform does not. Nothing else.

WHY. The live reporter re-sends the newest 100 closed bars of every series each
cycle. A silence longer than that -- the terminal cut off from the broker, the
platform away, a contract's new name not yet followed, a series added yesterday
-- leaves a hole nothing ever returns to. mt5_compare.py (16 Dec 2026) counted
12,962 such bars. mt5_repair.py is the wrong tool for them: it SETS a window to
MT5's bars, so it also overwrites and removes. This tool only adds.

WHAT IT DOES. For every series the reporter pushes it reads MT5 and the platform
exactly as mt5_compare.py does (it imports it: the same reporter, key, MT5 path,
per-bar time conversion, closed-bar rule, settle time and Windows-session
guard), over the same two ranges the daily comparison judges: the newest --bars
closed bars, and the past --past-days whole UTC days. A bar MT5 holds at a time
where the platform holds NO row is a missing bar. Missing bars that stand
together are one hole.

A HOLE IS FILLED ONLY WHEN THE SERIES BESIDE IT IS MT5's OWN. Of the (up to) five
held bars nearest to the hole on each side, at least four in five on ONE side
must equal MT5's bars at their own times. Otherwise the hole is LEFT and said
so: bars that differ on both sides mean the stored series is another contract
(a futures name that rolled) or a clock question, and a bar of this contract set
among them would be a price that series never had. A range in which the
comparison finds SHIFTED rows is left whole: that is a clock question first.

IT CANNOT OVERWRITE. The bars go to the reporter's own route with
`only_missing`, and the PLATFORM stores a bar only where no row is held; a row
that appeared since the read is skipped and named in the reply. Before anything
is sent the tool asks the platform, with one empty POST, whether its build knows
that rule; a build that does not is never sent a bar. It never writes unless the
clock witness says AGREE (a 24/7 market's newest bar against this machine's
clock), because a bar stamped by a doubtful clock is not added to history.

DRY RUN BY DEFAULT. Without --apply --yes no bar is sent. With them: each bar is
read from MT5 a second time (its spread comes from that read, and a bar whose
prices are not the same in both reads is not sent), sent, and then the platform
is read back; a bar counts as filled only when it is held and equal. Every
filled bar is written to a CSV beside this file (--list): the exact list to
undo by.

WHAT IT DOES TO MT5: it reads. Its own calls are initialize(), shutdown(),
last_error(), account_info(), symbol_info() and copy_rates_range(); the rest are
mt5_compare.py's read-only calls. No order, no symbol selection, no login
argument.

WHAT IT SENDS: GET /api/v1/market/candles (through mt5_compare.py) and POST
/api/v1/heartbeat/candles with only_missing. Nothing else.

  python mt5_fill.py --service BrotherBotReporter
  python mt5_fill.py --service BrotherBotReporter --apply --yes

Exit code 0: every series was read, and in an apply every bar sent is accounted
for (stored and read back, already held, or refused by the platform's own value
rule). 2 otherwise.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mt5_compare as mc  # noqa: E402

FILL_VERSION = "1.0.0"
SCRIPT_PATH = os.path.abspath(__file__)
SEP = mc.SEP
INGEST_PATH = "/api/v1/heartbeat/candles"
POST_TIMEOUT = 120
BATCH = 450                    # the route takes 500 a request; the reporter sends 450
NEAR = 5                       # held bars looked at on each side of a hole
NEAR_AGREE = 0.8               # the share of them that must equal MT5's own bars
LEFT_DIFFER = "the held bars beside it differ from MT5's (another contract, or a clock question)"
LEFT_ALONE = "the platform holds no bar beside it in the range read"
LEFT_SHIFTED = "the comparison finds SHIFTED rows in this range: a clock question first"
U = timezone.utc
out = mc.out


def post(rep, payload: dict) -> dict:
    """One POST to the reporter's candle route. The reply body, or {"ok": False, "refused": sentence}."""
    try:
        resp = rep.session_http.post(rep.PLATFORM_URL + INGEST_PATH, json=payload, timeout=POST_TIMEOUT)
    except Exception as exc:                             # noqa: BLE001
        return {"ok": False, "refused": "platform not reachable (%s)" % type(exc).__name__}
    if resp.status_code in (401, 403):
        return {"ok": False, "refused": "the platform refused the key (HTTP %s): the candle route needs "
                                        "a key with write scope" % resp.status_code}
    if resp.status_code != 200:
        return {"ok": False, "refused": "platform answered HTTP %s" % resp.status_code}
    try:
        body = resp.json()
    except Exception as exc:                             # noqa: BLE001
        return {"ok": False, "refused": "platform reply could not be read (%s)" % type(exc).__name__}
    return body if isinstance(body, dict) else {"ok": False, "refused": "platform reply is not an object"}


def door(rep, canon: str, tf: str, source: str) -> str:
    """Ask the platform, with an EMPTY batch, whether this build stores a bar only where none is held.
    '' when it says so; otherwise the sentence why no bar may be sent."""
    reply = post(rep, {"symbol": canon, "tf": tf, "candles": [], "source": source, "only_missing": True})
    if not reply.get("ok"):
        return str(reply.get("refused") or "the platform did not answer ok")
    if reply.get("only_missing") is not True:
        return ("this platform build does not know `only_missing`: it would OVERWRITE held bars. It arrives "
                "with the build that serves this tool")
    return ""


def side_of(states: list) -> str:
    """'none', 'agree' or 'differ' for the held bars nearest to a hole on one side."""
    if not states:
        return "none"
    need = int(math.ceil(NEAR_AGREE * len(states)))
    return "agree" if sum(1 for s in states if s == "I") >= need else "differ"


def plan_holes(scope: list, states: list) -> tuple:
    """`scope` is MT5's bars in time order, `states` one letter each: M missing, I held and equal,
    D held and different (or a shifted copy). Returns (bars to fill, [(bars left, why)])."""
    fill, left = [], []
    i, n = 0, len(scope)
    while i < n:
        if states[i] != "M":
            i += 1
            continue
        j = i
        while j < n and states[j] == "M":
            j += 1
        before = [s for s in reversed(states[:i]) if s != "M"][:NEAR]
        after = [s for s in states[j:] if s != "M"][:NEAR]
        a, b = side_of(before), side_of(after)
        if "agree" in (a, b):
            fill.extend(scope[i:j])
        else:
            left.append((scope[i:j], LEFT_ALONE if a == b == "none" else LEFT_DIFFER))
        i = j
    return fill, left


def read_scope(rep, symbol: str, canon: str, tf: str, args, now: float, window=None) -> dict:
    """One series over one range, read as mt5_compare.compare_pair reads it. Returns {"reason", "refused",
    "read", "missing": {ts}, "fill": {ts: bar}, "left": {ts: why}, "platform_symbol"}."""
    res = {"reason": "", "refused": False, "read": 0, "missing": set(), "fill": {}, "left": {},
           "platform_symbol": ""}
    info = rep.mt5.symbol_info(symbol)
    if info is None:
        res["reason"] = "%s is not known to this terminal" % symbol
        return res
    if not (getattr(info, "select", False) or getattr(info, "visible", False)):
        res["reason"] = "%s is not in Market Watch (this tool never selects a symbol)" % symbol
        return res
    point = float(getattr(info, "point", 0) or 0)
    if point <= 0:
        res["reason"] = "the point size of %s could not be read" % symbol
        return res
    m = mc.read_mt5(rep, symbol, tf, args.bars, now, settle_s=args.settle, window=window)
    if m["reason"]:
        res["reason"] = m["reason"]
        return res
    if window:
        p = mc.fetch_platform_window(rep, canon, tf, window[0], window[1], pause=args.pause)
    else:
        p = mc.fetch_platform(rep, canon, tf, min(mc.PLATFORM_MAX_N, args.bars + mc.PLATFORM_MARGIN))
    if p["reason"]:
        res.update(reason=p["reason"], refused=p["refused"])
        return res
    if not p["rows"]:
        res["reason"] = ("the platform holds no closed %s candle under %s: a series is started by the "
                         "reporter, never by this tool" % (tf, canon))
        return res
    res["platform_symbol"] = p["symbol"]
    c = mc.compare_series(m["bars"], m["all"], p["rows"], point, mc.HALF_POINT, platform_full=p["full"],
                          lo=window[0] if window else None, hi=window[1] if window else None)
    scope = list(m["bars"])
    if p["full"]:
        oldest = min(p["rows"])                          # older than this was not served: out of reach
        scope = [b for b in scope if b["ts"] >= oldest]
    missing = {r["ts"] for r in c["missing"]}
    other = {r["ts"] for r in c["different"]} | {r["ts"] for r in c["shifted"]}
    res["read"], res["missing"] = len(scope), missing
    if not missing:
        return res
    if c["shifted"]:
        res["left"] = {ts: LEFT_SHIFTED for ts in missing}
        return res
    states = ["M" if b["ts"] in missing else "I" if (b["ts"] in p["rows"] and b["ts"] not in other) else "D"
              for b in scope]
    fill, left = plan_holes(scope, states)
    for b in fill:
        # two server stamps on one UTC time (the clock-change hour): the later one, as the reporter stores it
        if b["ts"] not in res["fill"] or b["raw"] >= res["fill"][b["ts"]]["raw"]:
            res["fill"][b["ts"]] = b
    for bars, why in left:
        for b in bars:
            res["left"][b["ts"]] = why
    return res


def second_read(rep, symbol: str, tf: str, fill: dict) -> tuple:
    """Ask MT5 again for the bars about to be sent. Returns (bars ready to send, n not returned,
    n whose prices changed between the two reads). The spread comes from this read."""
    raws = [b["raw"] for b in fill.values()]
    rates = rep.mt5.copy_rates_range(symbol, rep._TF_CONSTS[tf], mc._dt(min(raws) - mc.RANGE_MARGIN_S),
                                     mc._dt(max(raws) + mc.RANGE_MARGIN_S))
    again = {}
    for r in (rates if rates is not None else []):
        again[int(r["time"])] = r
    ready, gone, changed = [], 0, 0
    for ts in sorted(fill):
        b = fill[ts]
        r = again.get(b["raw"])
        if r is None:
            gone += 1
            continue
        if (float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])) != (b["o"], b["h"], b["l"], b["c"]):
            changed += 1
            continue
        bar = {"ts": ts, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": float(r["tick_volume"])}
        try:
            bar["spread"] = float(r["spread"])
        except (KeyError, IndexError, TypeError, ValueError):
            pass                                         # unknown stays unknown: no spread is made up
        ready.append(bar)
    return ready, gone, changed


def send_bars(rep, canon: str, tf: str, bars: list, source: str) -> dict:
    """POST the bars in batches. Returns {"sent", "stored", "skipped": {ts}, "rejected", "refused"}."""
    res = {"sent": 0, "stored": 0, "skipped": set(), "rejected": 0, "refused": ""}
    for i in range(0, len(bars), BATCH):
        batch = bars[i:i + BATCH]
        reply = post(rep, {"symbol": canon, "tf": tf, "candles": batch, "source": source, "only_missing": True})
        if not reply.get("ok"):
            res["refused"] = str(reply.get("refused") or "the platform did not answer ok")
            return res
        if reply.get("only_missing") is not True:
            res["refused"] = "the platform's reply does not say only_missing: stopped after this batch"
            res["sent"] += len(batch)
            return res
        res["sent"] += len(batch)
        res["stored"] += int(reply.get("stored") or 0)
        res["rejected"] += sum(int(reply.get(k) or 0) for k in ("rejected_future", "rejected_forming",
                                                               "rejected_malformed"))
        for ts_raw in reply.get("skipped_existing_ts") or []:
            try:
                res["skipped"].add(mc._epoch_of(ts_raw))
            except Exception:                            # noqa: BLE001
                pass
    return res


def read_back(rep, canon: str, tf: str, bars: list, point: float, pause: float) -> tuple:
    """(set of sent times now held and equal to MT5, reason when the platform could not be read)."""
    p = mc.fetch_platform_window(rep, canon, tf, bars[0]["ts"], bars[-1]["ts"], pause=pause)
    if p["reason"]:
        return set(), p["reason"]
    tol = mc.HALF_POINT * point
    held = set()
    for b in bars:
        row = p["rows"].get(b["ts"])
        if row is not None and mc._max_diff(b, row)[0] <= tol:
            held.add(b["ts"])
    return held, ""


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Add to the platform the bars MT5 holds and it does not. "
                                             "Dry run unless --apply --yes. Never overwrites.")
    ap.add_argument("--service", default="", help="NSSM service whose BB_* settings to use")
    ap.add_argument("--reporter", default="", help="path of the reporter file to import")
    ap.add_argument("--out", default="", help="also write everything printed to this file (UTF-8)")
    ap.add_argument("--list", dest="list_path", default="", help="CSV of every bar filled "
                    "(default: mt5_fill_<UTC>.csv beside --out, or beside this file)")
    ap.add_argument("--symbols", default="", help="MT5 names, comma-separated "
                    "(default: what the reporter pushes)")
    ap.add_argument("--tfs", default=",".join(mc.DEFAULT_TFS))
    ap.add_argument("--bars", type=int, default=300, help="newest closed bars looked at per series")
    ap.add_argument("--past-days", type=int, default=7, help="whole UTC days before today also looked at")
    ap.add_argument("--apply", action="store_true", help="send the missing bars (needs --yes)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--settle", type=int, default=mc.SETTLE_S)
    ap.add_argument("--tick-wait", type=float, default=3.0)
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between platform calls")
    ap.add_argument("--allow-launch", action="store_true",
                    help="attach even if the terminal does not seem to be running")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    args = parse_args(sys.argv[1:] if argv is None else argv)
    del mc._PRINTED[:]
    try:
        return _main(args)
    finally:
        if args.out:
            try:
                with open(args.out, "w", encoding="utf-8") as f:
                    f.write("\n".join(mc._PRINTED) + "\n")
                print("(this output was also written to %s)" % args.out, flush=True)
            except OSError as exc:
                print("(--out NOT WRITTEN: %s)" % exc, flush=True)


def _main(args) -> int:
    out("mt5_fill %s%ssha256 %s%s%s" % (FILL_VERSION, SEP, mc.self_sha256(SCRIPT_PATH), SEP, SCRIPT_PATH))
    out("mt5_compare %s%ssha256 %s" % (mc.COMPARE_VERSION, SEP, mc.self_sha256()))

    def stop(why):
        out("")
        out("STOPPED: %s. Nothing was read from MT5 and nothing was changed." % why)
        return 2

    if args.apply and not args.yes:
        return stop("--apply needs --yes")
    args.writing = bool(args.apply and args.yes)
    out("MODE: " + ("APPLY -- bars MT5 holds and the platform does not WILL be added; no held bar is changed"
                    if args.writing else "DRY RUN -- no bar is sent"))
    if args.service:
        try:
            env = mc.service_environment(args.service)
        except Exception as exc:                         # noqa: BLE001
            return stop("the settings of service %s could not be read (%s: %s)"
                        % (args.service, type(exc).__name__, exc))
        for name, value in env.items():
            os.environ[name] = value
        out("settings taken from service %s (names only): %s"
            % (args.service, ", ".join(sorted(env)) or "NONE FOUND"))
    try:
        rep = mc.load_reporter(args.reporter) if args.reporter else mc.load_reporter()
    except SystemExit as exc:
        return stop("mt5_reporter.py refused to load (%s)" % exc)
    except Exception as exc:                             # noqa: BLE001
        return stop("the reporter could not be imported (%s: %s)" % (type(exc).__name__, exc))
    out("reporter %s%ssha256 %s%s%s" % (rep.REPORTER_VERSION, SEP,
                                         mc.self_sha256(rep.SCRIPT_PATH), SEP, rep.SCRIPT_PATH))
    out("platform %s%skey %s%sBB_MT5_PATH %s" % (
        rep.PLATFORM_URL, SEP, "set (never printed)" if rep.API_KEY else "NOT SET",
        SEP, rep.MT5_TERMINAL_PATH or "<not set: the default terminal>"))
    if not rep.API_KEY:
        return stop("BB_API_KEY is not set in this process (use --service NAME, or set it)")
    if args.bars < 1 or args.past_days < 0:
        return stop("--bars must be 1 or more and --past-days 0 or more")
    args.bars = min(args.bars, mc.PLATFORM_MAX_N - mc.PLATFORM_MARGIN)

    running = mc.terminal_running(rep.MT5_TERMINAL_PATH)
    if running is False and not args.allow_launch:
        return stop("no running terminal64.exe matches BB_MT5_PATH; attaching would START one")
    if isinstance(running, str) and not args.allow_launch:
        return stop(running)
    if running is None:
        out("NOTE: it could not be checked that the terminal is already running; if it is not, "
            "attaching starts it.")
    attach = rep.mt5
    kwargs = {"path": rep.MT5_TERMINAL_PATH} if rep.MT5_TERMINAL_PATH else {}
    before = mc.terminal_pids(rep.MT5_TERMINAL_PATH)
    ok = attach.initialize(**kwargs)
    started = mc.started_by_attach(before, mc.terminal_pids(rep.MT5_TERMINAL_PATH))
    if started:
        out(started)
    if not ok:
        return stop("MT5 not attached: initialize failed (%s)" % (attach.last_error(),))
    try:
        return _run(rep, args)
    finally:
        attach.shutdown()
        if started:
            out(started)


def clock_of(rep, symbols: list, args) -> str:
    """mt5_compare's clock witness, printed the same way. AGREE, DISAGREE or CANNOT MEASURE."""
    out("")
    out("== CLOCK WITNESS: newest closed 1m bar against three clocks ==")
    det_status, det_line = mc.reporter_detection(rep)
    out(det_line)
    crypto = next((s for s in symbols if s in rep.ALWAYS_ON), "") or rep.ALWAYS_ON[0]
    fx = next((s for s in symbols if s not in rep.ALWAYS_ON and re.fullmatch(r"[A-Z]{6}", s)
               and not s.startswith("XA")), "") or "EURUSD"
    w_crypto = mc.clock_witness(rep, crypto, mc.canonical_symbol(crypto), "24/7", args.tick_wait)
    w_fx = mc.clock_witness(rep, fx, mc.canonical_symbol(fx), "FX", args.tick_wait)
    for w in (w_crypto, w_fx):
        for line in w["lines"]:
            out(line)
    statuses = (det_status, w_crypto["status"], w_fx["status"])
    if "DISAGREE" in statuses:
        status = "DISAGREE"
    elif w_crypto["status"] == "AGREE":
        status = "AGREE"                                 # the 24/7 witness is the one that must speak
    else:
        status = "CANNOT MEASURE"
    out("  CLOCK: %s  (24/7 %s %s; FX %s %s; reporter detection %s)"
        % (status, crypto, w_crypto["status"], fx, w_fx["status"], det_status))
    return status


def write_list(path: str, rows: list) -> str:
    """The CSV of every bar filled. '' when written, otherwise why not."""
    try:
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "tf", "ts_utc", "ts_epoch", "open", "high", "low", "close", "tick_volume",
                        "spread"])
            for canon, tf, b in rows:
                w.writerow([canon, tf, mc.iso(b["ts"]), b["ts"], repr(b["o"]), repr(b["h"]), repr(b["l"]),
                            repr(b["c"]), repr(b["v"]), "" if "spread" not in b else repr(b["spread"])])
    except OSError as exc:
        return str(exc)
    return ""


def _run(rep, args) -> int:
    acct = rep.mt5.account_info()
    if acct is None:
        out("")
        out("STOPPED: MT5 attached but account_info() is empty. Nothing was changed.")
        return 2
    source = "mt5:%s" % acct.login
    now = mc._now()
    out("attached to MT5 account %s%sserver %s%sbroker calendar %s"
        % (acct.login, SEP, getattr(acct, "server", "?"), SEP, rep.BROKER_TZ_NAME))
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    if not symbols:
        symbols = list(rep.CANDLE_SYMBOLS)
        if hasattr(rep, "live_symbols_now"):
            live = list(rep.live_symbols_now(symbols))
            for was, now_name in zip(symbols, live):
                if was != now_name:
                    out("contract: the setting names %s, the reporter's rule proves %s live; reading %s"
                        % (was, now_name, now_name))
            symbols = live
    pushed = [t for t, _c in rep.CANDLE_TFS]
    asked = [t.strip().lower() for t in args.tfs.split(",") if t.strip()]
    tfs = [t for t in asked if t in pushed]
    if [t for t in asked if t not in pushed]:
        out("NOTE: not pushed by this reporter, so not looked at: %s"
            % ",".join(t for t in asked if t not in pushed))
    if not symbols or not tfs:
        out("")
        out("STOPPED: no symbols or no timeframes (BB_CANDLE_SYMBOLS / BB_CANDLE_TFS). Nothing was changed.")
        return 2
    window = None
    if args.past_days > 0:
        today = datetime.fromtimestamp(now, tz=U).date()
        first = (today - timedelta(days=args.past_days)).isoformat()
        last = (today - timedelta(days=1)).isoformat()
        window = mc.day_bounds(first, last)
    out("%d symbol(s)%stimeframes %s%sthe newest %d closed bars%s"
        % (len(symbols), SEP, ",".join(tfs), SEP, args.bars,
           "" if window is None else "%sand %s to %s UTC" % (SEP, mc.iso(window[0]), mc.iso(window[1]))))

    clock = clock_of(rep, symbols, args)
    out("")
    closed = door(rep, mc.canonical_symbol(symbols[0]), tfs[0], source)
    out("FILL-ONLY DOOR (one empty POST): " + ("OPEN -- this platform build stores a bar only where none "
                                                "is held" if not closed else "CLOSED -- " + closed))
    if args.writing and clock != "AGREE":
        out("")
        out("STOPPED: the clock is %s, and a bar stamped by a doubtful clock is not added. No bar was sent."
            % clock)
        return 2
    if args.writing and closed:
        out("")
        out("STOPPED: the fill-only door is closed. No bar was sent.")
        return 2

    out("")
    out("== SERIES WITH MISSING BARS (a series with none is counted, not printed) ==")
    tot = {"series": 0, "with_missing": 0, "not_read": 0, "missing": 0, "to_fill": 0, "left": 0,
           "sent": 0, "filled": 0, "already": 0, "refused_value": 0, "unaccounted": 0, "not_sent": 0}
    filled_rows, fatal = [], ""
    for symbol in symbols:
        canon = mc.canonical_symbol(symbol)
        label = symbol if canon == symbol.upper() else "%s>%s" % (symbol, canon)
        for tf in tfs:
            if fatal:
                break
            tot["series"] += 1
            scopes = [read_scope(rep, symbol, canon, tf, args, mc._now())]
            if window is not None and not scopes[0]["refused"]:
                if args.pause:
                    time.sleep(args.pause)
                scopes.append(read_scope(rep, symbol, canon, tf, args, mc._now(), window=window))
            reasons = [s["reason"] for s in scopes if s["reason"]]
            if any(s["refused"] for s in scopes):
                fatal = reasons[0]
            if len(reasons) == len(scopes):
                tot["not_read"] += 1
                out("%s %s%sNOT READ: %s" % (label, tf, SEP, reasons[0]))
                continue
            fill, missing, left = {}, set(), {}
            for s in scopes:
                fill.update(s["fill"])
                missing |= s["missing"]
            for s in scopes:
                for ts, why in s["left"].items():
                    # a bar one range leaves and the other fills is filled: one side that agrees is the rule
                    if ts not in fill:
                        left.setdefault(ts, why)
            n_missing, n_left = len(missing), len(left)
            if not n_missing:
                if reasons:
                    out("%s %s%sone range NOT READ: %s" % (label, tf, SEP, reasons[0]))
                continue
            tot["with_missing"] += 1
            tot["missing"] += n_missing
            tot["to_fill"] += len(fill)
            tot["left"] += n_left
            line = "%s %s%smissing %d%sto fill %d%sleft %d" % (label, tf, SEP, n_missing, SEP, len(fill), SEP, n_left)
            if not fill or not args.writing:
                out(line + SEP + ("WOULD FILL" if fill else "NOTHING TO FILL"))
            else:
                ready, gone, changed = second_read(rep, symbol, tf, fill)
                tot["not_sent"] += gone + changed
                note = "" if not (gone or changed) else (
                    "%snot sent %d (MT5 did not return %d a second time, %d changed between two reads)"
                    % (SEP, gone + changed, gone, changed))
                if not ready:
                    out(line + SEP + "NOTHING SENT" + note)
                else:
                    sent = send_bars(rep, canon, tf, ready, source)
                    went = ready[:sent["sent"]]
                    held, why = set(), ""
                    if went:
                        info = rep.mt5.symbol_info(symbol)
                        held, why = read_back(rep, canon, tf, went, float(getattr(info, "point", 0) or 0),
                                              args.pause)
                    mine = [b for b in went if b["ts"] in held and b["ts"] not in sent["skipped"]]
                    filled_rows.extend((canon, tf, b) for b in mine)
                    lost = sent["sent"] - len(mine) - len(sent["skipped"]) - sent["rejected"]
                    tot["sent"] += sent["sent"]
                    tot["filled"] += len(mine)
                    tot["already"] += len(sent["skipped"])
                    tot["refused_value"] += sent["rejected"]
                    tot["unaccounted"] += max(0, lost) + (len(ready) - sent["sent"])
                    out(line + SEP + "FILLED %d: platform stored %d, already held %d, refused by its value "
                        "rule %d%sread back %d of %d held and equal%s"
                        % (len(mine), sent["stored"], len(sent["skipped"]), sent["rejected"], SEP,
                           len(held), sent["sent"], note))
                    if sent["refused"]:
                        out("   REFUSED: " + sent["refused"])
                        fatal = fatal or sent["refused"]
                    if why:
                        out("   READ BACK NOT DONE: " + why)
            for why_left in sorted(set(left.values())):
                out("   left %d: %s" % (sum(1 for w in left.values() if w == why_left), why_left))
            if reasons:
                out("   one range NOT READ: " + reasons[0])
            if args.pause:
                time.sleep(args.pause)

    out("")
    out("== SUMMARY ==")
    out("series %d%swith missing bars %d%snot read %d" % (tot["series"], SEP, tot["with_missing"], SEP,
                                                         tot["not_read"]))
    out("bars: missing %d%sto fill %d%sleft as they are %d" % (tot["missing"], SEP, tot["to_fill"], SEP,
                                                              tot["left"]))
    if fatal:
        out("STOPPED EARLY: " + fatal)
    if not args.writing:
        out("DRY RUN: no bar was sent. An apply would send the %d bar(s) above%s"
            % (tot["to_fill"], "" if clock == "AGREE" and not closed else
               ", but it would STOP first: the clock is %s and the door is %s"
               % (clock, "closed" if closed else "open")))
        code = 2 if (fatal or tot["not_read"]) else 0
        out("VERDICT: " + ("DRY RUN COMPLETE" if not code else "DRY RUN, NOT EVERY SERIES READ"))
        return code
    out("sent %d%sfilled and read back %d%salready held %d%srefused by the value rule %d%snot sent %d%s"
        "NOT ACCOUNTED FOR %d" % (tot["sent"], SEP, tot["filled"], SEP, tot["already"], SEP,
                                  tot["refused_value"], SEP, tot["not_sent"], SEP, tot["unaccounted"]))
    if filled_rows:
        path = args.list_path or os.path.join(
            os.path.dirname(os.path.abspath(args.out)) if args.out else HERE,
            "mt5_fill_%s.csv" % datetime.fromtimestamp(int(now), tz=U).strftime("%Y%m%dT%H%M%SZ"))
        err = write_list(path, filled_rows)
        out("the %d filled bar(s) are listed in %s" % (len(filled_rows), path) if not err
            else "THE LIST OF FILLED BARS WAS NOT WRITTEN (%s)" % err)
    code = 2 if (fatal or tot["not_read"] or tot["unaccounted"]) else 0
    out("VERDICT: " + ("FILLED" if not code and tot["filled"] else "NOTHING TO FILL" if not code
                       else "NOT CLEAN -- read each line above"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
