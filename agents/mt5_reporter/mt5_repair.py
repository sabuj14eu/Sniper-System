#!/usr/bin/env python3
"""mt5_repair.py -- set a past window of the platform's candles to what MT5 holds.

WHY. mt5_compare.py (2 Dec 2026) found that in the weeks where the US and
the EU clocks disagree the platform's 1m / 5m / 15m / 30m bars are stamped
one hour late, in place of the bar that belongs there, and that 1h carries
stray extra bars in the closed hour. A re-push cannot fix that: the late
tail stays behind as rows MT5 never had. This tool reads the window from
the terminal exactly as mt5_compare.py does (it imports it: the same
reporter, key, MT5 path, per-bar time conversion, closed-bar rule and
Windows-session guard) and sends the bars to the platform's repair route,
which sets the window to them.

DRY RUN BY DEFAULT. Without --apply --yes --actor NAME --backup-file NAME
nothing is written anywhere: the platform answers what it WOULD do. With
them, the platform archives every row it overwrites or removes (nothing is
deleted for good; `scripts.quarantine_seed --restore BATCH` puts a batch
back), writes, reads the window back and answers what it stored.

WHAT IT DOES TO MT5: it reads. Its own calls are initialize(),
shutdown(), last_error(), account_info() and one copy_rates_from() of a
single bar (is there history before the window?); the bars are read by
mt5_compare.py with copy_rates_range(). No order, no symbol selection, no
login argument.

WHAT IT SENDS: GET /api/v1/market/candles (through mt5_compare.py) and one
POST per series to /api/v1/market/candles/repair. Nothing else.

A SERIES IS SKIPPED, never guessed, when: the platform holds no row in the
window (nothing to repair); MT5 holds no closed bar in it; MT5's history
does not reach back BEFORE the window (a short history must not be read as
"these bars do not exist"; a market closed when the window opens is NOT a
short history: the one bar before it is asked for).

A DOUBLED STAMP (1.0.2) is two MT5 bars that convert to one UTC time, in the hour of a US clock
change. 1.0.1 narrowed the window by that whole UTC day and left it as it was, so the day's late
rows were never repaired. Now every other bar of the day is repaired as on any other day, and for
the doubled stamp the bar with the LATER server stamp is sent: that is what the live reporter
stores (it pushes in MT5's order and the platform keeps the last word of a batch) and what
mt5_compare compares. The line names the stamp(s).

  python mt5_repair.py --service BrotherBotReporter --from 2026-10-25 --to 2026-10-31
  python mt5_repair.py --service BrotherBotReporter --from 2026-10-25 --to 2026-10-31 ^
      --apply --yes --actor shyam --backup-file pre-candle-repair-20261203.sql.gz

Exit code 0: every series was answered and none refused. 2 otherwise.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mt5_compare as mc  # noqa: E402

REPAIR_VERSION = "1.0.2"
DAY_S = 86400
PROBE_BACK_S = 4 * 3600        # server time is at most UTC+3: a bar read ending here is before the window
SCRIPT_PATH = os.path.abspath(__file__)
SEP = mc.SEP
DEFAULT_TFS = ("1m", "5m", "15m", "30m", "1h")
REPAIR_PATH = "/api/v1/market/candles/repair"
POST_TIMEOUT = 300
U = timezone.utc
out = mc.out


def new_batch(now: float) -> str:
    return "candle-repair-%s-%s" % (
        datetime.fromtimestamp(int(now), tz=U).strftime("%Y%m%dT%H%M%SZ"), secrets.token_hex(3))


def send(rep, payload: dict) -> dict:
    """One POST to the repair route. Returns the reply body, or
    {"ok": False, "refused": sentence} when there is no readable reply."""
    try:
        resp = rep.session_http.post(rep.PLATFORM_URL + REPAIR_PATH, json=payload,
                                     timeout=POST_TIMEOUT)
    except Exception as exc:                             # noqa: BLE001
        return {"ok": False, "refused": "platform not reachable (%s)" % type(exc).__name__}
    if resp.status_code in (401, 403):
        return {"ok": False, "refused": "the platform refused the key (HTTP %s): the repair route "
                                        "needs a key with write scope" % resp.status_code}
    if resp.status_code == 404:
        return {"ok": False, "refused": "this platform build has no repair route (HTTP 404): it "
                                        "arrives with the build that serves this tool"}
    if resp.status_code != 200:
        return {"ok": False, "refused": "platform answered HTTP %s" % resp.status_code}
    try:
        body = resp.json()
    except Exception as exc:                             # noqa: BLE001
        return {"ok": False, "refused": "platform reply could not be read (%s)" % type(exc).__name__}
    return body if isinstance(body, dict) else {"ok": False, "refused": "platform reply is not an object"}


def reaches_back(rep, symbol: str, tf: str, lo: int, m: dict) -> bool:
    """True when MT5 holds a bar of this series OLDER than the window. The window read looks only
    RANGE_MARGIN_S before `lo`; a window that opens on a closed weekend has no bar there although the
    history is deep (1.0.0 skipped every non-24/7 symbol for it). So ask for the one bar before."""
    if any(ts < lo for ts in m["all"]):
        return True
    try:
        rates = rep.mt5.copy_rates_from(symbol, rep._TF_CONSTS[tf], mc._dt(lo - PROBE_BACK_S), 1)
    except Exception:                                    # noqa: BLE001
        return False
    if rates is None or len(rates) == 0:
        return False
    return any(rep.server_epoch_to_utc(int(r["time"])) < lo for r in rates)


def repair_series(rep, symbol: str, canon: str, tf: str, lo: int, hi: int, now: float,
                  args, batch: str, source: str) -> dict:
    """One symbol and timeframe. Returns {"label", "state", "line", "reply"}; state is SKIPPED,
    REFUSED, DRY or APPLIED."""
    label = symbol if symbol == canon else "%s>%s" % (symbol, canon)
    res = {"label": label, "tf": tf, "state": "SKIPPED", "line": "", "reply": {}}
    held = mc.fetch_platform_window(rep, canon, tf, lo, hi, pause=args.pause)
    if held["reason"]:
        res["state"] = "REFUSED"
        res["line"] = "NOT READ: " + held["reason"]
        return res
    n_held = sum(1 for ts in held["rows"] if lo <= ts <= hi)
    if not n_held:
        res["line"] = "SKIPPED: nothing held by the platform in this window"
        return res
    m = mc.read_mt5(rep, symbol, tf, 0, now, window=(lo, hi))
    if m["reason"]:
        res["line"] = "SKIPPED: " + m["reason"]
        return res
    note = ""
    inside = sorted(t for t in set(m.get("collided") or []) if lo <= t <= hi)
    if m["collisions"] and "collided" not in m:
        res["line"] = ("SKIPPED: %d MT5 bar(s) share a UTC time with another after conversion and "
                       "this mt5_compare.py cannot say which (fetch 1.0.2)" % m["collisions"])
        return res
    if inside:
        # 1.0.2. Two server stamps on one UTC time happen in the hour of a clock change: at the US
        # spring-forward the server's wall clock skips from 08:59 to 10:00 (New York 01:59 -> 03:00), so
        # a bar the terminal stamps 09:00 -- a wall time that does not exist in New York -- converts
        # (fold 0 = the old offset) to the same UTC time as the real 10:00 bar. 1.0.1 narrowed the
        # window by that whole UTC day and left it as it was; the day's late rows were never repaired.
        # Now every UTC stamp that is NOT doubled is sent as on any other day, and a doubled one is
        # settled as the LIVE REPORTER settles it: it pushes rates in MT5's order, and the platform
        # keeps the last word of a batch (upsert_candles_report), so the bar with the LATER server
        # stamp is the one stored -- and the one mt5_compare compares (its lookup is last-wins too).
        # Order of the bars at one UTC stamp is MT5's own (read_mt5 sorts stably; "raw" is the server
        # stamp), and the later "raw" is chosen here explicitly rather than by position.
        last = {}
        for b in m["bars"]:
            if b["ts"] not in last or b["raw"] >= last[b["ts"]]["raw"]:
                last[b["ts"]] = b
        m["bars"] = [last[t] for t in sorted(last)]
        note = (SEP + "DOUBLED STAMP %d at %s UTC: two MT5 bars share it after conversion (the clock-change "
                "hour); the bar with the later server stamp is sent, as the reporter's push stores it; "
                "every other bar of the window is repaired as usual"
                % (len(inside), ", ".join(mc.iso(t) for t in inside)))
    if not reaches_back(rep, symbol, tf, lo, m):
        res["line"] = ("SKIPPED: MT5's history does not reach back before the window (its oldest "
                       "bar read is %s UTC); a short history is not evidence that bars do not exist"
                       % mc.iso(min(m["all"])))
        return res
    payload = {"symbol": canon, "tf": tf, "from_ts": lo, "to_ts": hi, "dry_run": not args.writing,
               "actor": args.actor, "batch": batch, "backup_file": args.backup_file, "source": source,
               "bars": [{"ts": b["ts"], "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"]}
                        for b in m["bars"]]}
    reply = send(rep, payload)
    res["reply"] = reply
    if not reply.get("ok"):
        res["state"] = "REFUSED"
        res["line"] = "REFUSED: " + str(reply.get("refused") or "no reason given")
        return res
    counts = ("MT5 %d%splatform %d%sidentical %d%soverwrite %d%sinsert %d%sremove %d"
              % (len(m["bars"]), SEP, reply.get("platform_rows", -1), SEP, reply.get("identical", -1), SEP,
                 reply.get("would_overwrite", -1), SEP, reply.get("would_insert", -1), SEP,
                 reply.get("would_remove", -1)))
    if reply.get("applied"):
        res["state"] = "APPLIED"
        res["line"] = ("%s%sAPPLIED: archived %s, stored %s row(s), %s identical to MT5"
                       % (counts, SEP, reply.get("archived"), reply.get("stored_rows"),
                          reply.get("stored_identical_to_set")))
    else:
        res["state"] = "DRY"
        res["line"] = counts + SEP + ("ALREADY EQUAL" if reply.get("note") else
                                      ("DRY RUN" if not args.writing else "NOT APPLIED"))
    res["line"] += note
    return res


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Set a past window of the platform's candles to MT5's. "
                                             "Dry run unless --apply --yes --actor --backup-file.")
    ap.add_argument("--service", default="", help="NSSM service whose BB_* settings to use")
    ap.add_argument("--reporter", default="", help="path of the reporter file to import")
    ap.add_argument("--out", default="", help="also write everything printed to this file (UTF-8)")
    ap.add_argument("--symbols", default="", help="MT5 names, comma-separated "
                    "(default: the reporter's BB_CANDLE_SYMBOLS)")
    ap.add_argument("--tfs", default=",".join(DEFAULT_TFS))
    ap.add_argument("--from", dest="date_from", required=True, help="UTC date YYYY-MM-DD")
    ap.add_argument("--to", dest="date_to", required=True, help="UTC date YYYY-MM-DD, inclusive")
    ap.add_argument("--apply", action="store_true", help="write (needs --yes, --actor, --backup-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--actor", default="", help="who is running this: written to the audit log")
    ap.add_argument("--backup-file", default="", help="NAME of a fresh database backup in the "
                    "Linux box's ./backups folder")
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
    out("mt5_repair %s%ssha256 %s%s%s" % (REPAIR_VERSION, SEP, mc.self_sha256(SCRIPT_PATH), SEP, SCRIPT_PATH))
    out("mt5_compare %s%ssha256 %s" % (mc.COMPARE_VERSION, SEP, mc.self_sha256()))

    def stop(why):
        out("")
        out("STOPPED: %s. Nothing was read from MT5 and nothing was changed." % why)
        return 2

    args.actor = (args.actor or "").strip()
    args.backup_file = (args.backup_file or "").strip()
    if args.apply and not args.yes:
        return stop("--apply needs --yes")
    if args.apply and not args.actor:
        return stop("--apply needs --actor NAME: the audit log records who did this")
    if args.apply and not args.backup_file:
        return stop("--apply needs --backup-file NAME: a fresh backup in the Linux box's ./backups")
    args.writing = bool(args.apply and args.yes)
    out("MODE: " + ("APPLY -- the platform's candles in the window WILL be changed (archived first)"
                    if args.writing else "DRY RUN -- nothing is changed anywhere"))
    try:
        lo, hi = mc.day_bounds(args.date_from, args.date_to)
    except ValueError as exc:
        return stop("--from/--to are UTC dates YYYY-MM-DD (%s)" % exc)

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
    tfs = [t.strip().lower() for t in args.tfs.split(",") if t.strip()]
    bad = [t for t in tfs if t not in DEFAULT_TFS]
    if bad or not tfs:
        return stop("--tfs takes only %s (got %s)" % (",".join(DEFAULT_TFS), ",".join(bad) or "none"))
    symbols = [s.strip() for s in (args.symbols or ",".join(rep.CANDLE_SYMBOLS)).split(",") if s.strip()]
    if not symbols:
        return stop("no symbols: pass --symbols, or set BB_CANDLE_SYMBOLS")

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
        return _run(rep, args, symbols, tfs, lo, hi)
    finally:
        attach.shutdown()
        if started:
            out(started)


def _run(rep, args, symbols, tfs, lo, hi) -> int:
    acct = rep.mt5.account_info()
    if acct is None:
        out("")
        out("STOPPED: MT5 attached but account_info() is empty. Nothing was changed.")
        return 2
    source = "mt5:%s" % acct.login
    now = mc._now()
    batch = new_batch(now) if args.writing else ""
    out("attached to MT5 account %s%sserver %s%sbroker calendar %s"
        % (acct.login, SEP, getattr(acct, "server", "?"), SEP, rep.BROKER_TZ_NAME))
    out("window %s to %s UTC (bar open times)%stimeframes %s%s%d symbol(s)"
        % (mc.iso(lo), mc.iso(hi), SEP, ",".join(tfs), SEP, len(symbols)))
    if batch:
        out("batch %s%sactor %s%sbackup file %s" % (batch, SEP, args.actor, SEP, args.backup_file))
    out("")
    results = []
    for symbol in symbols:
        canon = mc.canonical_symbol(symbol)
        for tf in tfs:
            r = repair_series(rep, symbol, canon, tf, lo, hi, now, args, batch, source)
            results.append(r)
            out("%s %s%s%s" % (r["label"], tf, SEP, r["line"]))
            if args.pause:
                time.sleep(args.pause)
    count = {s: sum(1 for r in results if r["state"] == s) for s in ("APPLIED", "DRY", "SKIPPED", "REFUSED")}

    def total(key):
        return sum(int(r["reply"].get(key) or 0) for r in results if r["reply"].get("ok"))

    out("")
    out("== SUMMARY ==")
    out("series %d%sapplied %d%sdry %d%sskipped %d%srefused %d"
        % (len(results), SEP, count["APPLIED"], SEP, count["DRY"], SEP, count["SKIPPED"], SEP, count["REFUSED"]))
    out("rows: overwrite %d%sinsert %d%sremove %d%sidentical %d"
        % (total("would_overwrite"), SEP, total("would_insert"), SEP, total("would_remove"), SEP,
           total("identical")))
    if args.writing:
        out("archived %d row(s) under batch %s" % (total("archived"), batch))
        out("to undo, on the Linux box: python -m scripts.quarantine_seed --restore %s  (a dry run; it "
            "prints the apply line)" % batch)
    else:
        out("DRY RUN: nothing was changed. The counts above are what an apply would do.")
        if any(r["reply"].get("apply_allowed_for_this_key") is False for r in results):
            out("NOTE: this key's owner is not an admin on the platform, so an apply with it would be "
                "refused.")
    if count["REFUSED"]:
        out("VERDICT: %d series REFUSED -- read each line above" % count["REFUSED"])
        return 2
    out("VERDICT: " + ("APPLIED" if args.writing else "DRY RUN COMPLETE"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
