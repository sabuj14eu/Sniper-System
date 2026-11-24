"""🕯 Candle data report — READ-ONLY: the newest bar of every instrument, and whether the series can be believed (v5.225).

WHY THIS EXISTS. On 2026-11-24 Shyam asked for the candle data to be verified, not described: live updates;
correct timestamps and time zones; M1, M5, M15, H1 and H4; historical loading; no stale, duplicated or missing
candles; the data source and its delay; correct handling of market closures — "show the actual last-candle
timestamp and data age for each instrument".

WHAT IT IS. A reader: SELECT statements over `candles`, and the platform's own rules applied to what comes back.
It writes nothing and calls no feed.

    docker compose exec -T app python -m scripts.candle_report
    docker compose exec -T app python -m scripts.candle_report --tfs 1m,5m,15m,30m,1h,4h,1d --symbols GOLD,BTC

THE RULES IT USES ARE THE PLATFORM'S, NOT NEW ONES:
  schedule ........ ON SCHEDULE / DELAYED / STALE exactly as Admin → Data Health judges them: the silence since the
                    newest bar, counted over the symbol's OPEN hours (`feed_clock`, learned from its own bars), against
                    2 and 6 bars of the timeframe
  closure ......... `backtest._weekend_closure` and the feed clock's learned breaks: a hole over a closed market is
                    not a missing candle
  season .......... `candle_audit.season_check` on 4h — were the broker's summer and winter hours each converted
  shifted copy .... `candle_audit.twin_check`'s rule: the same five values exactly one hour apart

AND TWO WITNESSES OF ITS OWN, BECAUSE INTERNAL CONSISTENCY IS NOT CORRECTNESS (CLAUDE.md):
  the clock ....... the newest closed 1m bar of the 24/7 instruments against THIS server's clock. A feed stamped an
                    hour late or early cannot hide here: its newest bar is in the future, or an hour stale on every
                    instrument at once
  the timeframes .. a 1h bar is the same hour as its 1m, 5m and 15m bars, and a 4h bar the same four hours as its
                    1h bars: same open, high, low and close. Checked at the newest complete hour, about a week back,
                    and about a month back (the far side of the broker's last clock change). A timeframe whose
                    stamps are an hour off does not agree with the others

WHAT A LINE MEANS: PASS, FAIL, WARN, NOT TESTED (with what would test it), INFO. Exit code 1 on any FAIL.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

RESULTS: Counter = Counter()
FAILS: list[str] = []
WINDOW = 3000                  # newest bars of a series read for stamps, holes and copies
SHARED_MIN = 3                 # the same gap on this many instruments at once = one feed outage, not that many faults
RECUR_DAYS = 3                 # the same instrument silent at the same hour on this many days = a scheduled break
HOLE_BARS = 3                  # consecutive bars missing while the market was open = a hole worth a line
ANCHOR_DAYS = (0, 8, 30)       # where the timeframes are compared with each other


def say(verdict: str, text: str) -> None:
    if verdict != "INFO":
        RESULTS[verdict] += 1
    if verdict == "FAIL":
        FAILS.append(text)
    print(f"  {verdict:<10} {text}")


def head(title: str) -> None:
    print(f"\n== {title}")


def aw(ts):
    return ts if ts is None or ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def ago(minutes: float) -> str:
    m = int(minutes)
    if m < 0:
        return f"{-m} min in the FUTURE"
    return f"{m} min" if m < 120 else f"{m / 60:.1f} h" if m < 2880 else f"{m / 1440:.1f} d"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tfs", default="1m,5m,15m,1h,4h", help="timeframes to report (default: 1m,5m,15m,1h,4h)")
    ap.add_argument("--symbols", default="", help="comma-separated symbols (default: every symbol with candles)")
    args = ap.parse_args(argv)

    from sqlalchemy import func

    import app as app_pkg
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services import candle_audit
    from app.services.backtest import _weekend_closure
    from app.services.engineering import is_retired
    from app.services.feed_clock import learn, open_age_minutes, slot_of
    from app.services.market_time import TF_MINUTES, trades_weekend

    tfs = [t for t in (x.strip().lower() for x in args.tfs.split(",")) if t in TF_MINUTES]
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    print(f"CANDLE DATA REPORT — version {app_pkg.__version__} · server clock {now:%Y-%m-%d %H:%M:%S} UTC ({now:%A}) · "
          f"timeframes {', '.join(tfs)} · read-only")

    def section(fn) -> None:
        try:
            fn()
        except Exception as exc:                # noqa: BLE001 — one section never takes the others down
            db.rollback()
            say("FAIL", f"this section could not be read: {type(exc).__name__}: {str(exc)[:160]}")

    try:
        wanted = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        pairs = db.query(Candle.symbol, Candle.tf).distinct().all() if not wanted else [
            (s, t) for s in wanted for t in TF_MINUTES]
        have: dict[str, set] = {}
        for sym, tf in pairs:
            have.setdefault(sym, set()).add(tf)
        shown = sorted(have)
        if not shown:
            say("FAIL", "the candles table holds no bars")
            return 1
        # An instrument retired by a recorded decision (`engineering.RETIRED_SYMBOLS`: its date and its reason) is
        # LISTED, with its last bar, and judged by nothing below. Its silence is the decision. The first production
        # run (2026-11-24) read US10Y — retired 2026-08-27 — as four STALE feeds and four FAILs.
        retired = {s: r for s in shown if (r := is_retired(s))}
        symbols = [s for s in shown if s not in retired]
        facts: dict[tuple, dict] = {}           # (symbol, tf) -> what section 1 read
        windows: dict[tuple, list] = {}         # (symbol, tf) -> newest WINDOW bars, oldest first

        def read_series(sym: str, tf: str) -> dict | None:
            last, first, n = db.query(func.max(Candle.ts), func.min(Candle.ts), func.count(Candle.id)).filter(
                Candle.symbol == sym, Candle.tf == tf).one()
            if not n:
                return None
            rows = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close, Candle.volume, Candle.source)
                    .filter(Candle.symbol == sym, Candle.tf == tf).order_by(Candle.ts.desc()).limit(WINDOW).all())
            rows.reverse()
            windows[(sym, tf)] = rows
            return {"last": aw(last), "first": aw(first), "n": n}

        # ── 1 · the newest bar of every instrument ──────────────────────────────────────────────────────
        def s1() -> None:
            head("1 · THE NEWEST BAR OF EVERY INSTRUMENT — its stamp (UTC), when it closed, how long ago, and the verdict")
            print(f"  {'symbol':<10}{'tf':<5}{'last candle opened':<19}{'closed':<8}{'age since close':<19}{'verdict':<13}"
                  f"{'bars':>10}  {'history from':<13}source")
            for sym in shown:
                for tf in tfs:
                    if sym in retired:
                        last, n = db.query(func.max(Candle.ts), func.count(Candle.id)).filter(
                            Candle.symbol == sym, Candle.tf == tf).one()
                        if n:
                            print(f"  {sym:<10}{tf:<5}{aw(last):%Y-%m-%d %H:%M}   {'':<8}{ago((now - aw(last)).total_seconds() / 60) + ' ago':<19}"
                                  f"{'RETIRED':<13}{n:>10,}  — not judged")
                        continue
                    if tf not in have[sym]:
                        print(f"  {sym:<10}{tf:<5}{'— no bars on this timeframe —'}")
                        facts[(sym, tf)] = {"verdict": "NO DATA"}
                        continue
                    f = read_series(sym, tf)
                    if f is None:
                        print(f"  {sym:<10}{tf:<5}{'— no bars on this timeframe —'}")
                        facts[(sym, tf)] = {"verdict": "NO DATA"}
                        continue
                    tfm = TF_MINUTES[tf]
                    closed_at = f["last"] + timedelta(minutes=tfm)
                    age = (now - closed_at).total_seconds() / 60          # since the newest stored bar CLOSED
                    eff, clock = open_age_minutes(db, sym, f["last"], now)
                    if age < 0:
                        verdict = "FORMING"                               # the newest stored row is a bar still open
                    elif eff <= tfm * 2:
                        verdict = "ON SCHEDULE"
                    elif eff <= tfm * 6:
                        verdict = "DELAYED"
                    else:
                        verdict = "STALE"
                    src = Counter((r.source or "unknown") for r in windows[(sym, tf)][-500:])
                    f.update(verdict=verdict, age=age, eff=eff, clock=clock, sources=src, closed_at=closed_at)
                    facts[(sym, tf)] = f
                    print(f"  {sym:<10}{tf:<5}{f['last']:%Y-%m-%d %H:%M}   {closed_at:%H:%M}   {ago(age) + ' ago':<19}{verdict:<13}"
                          f"{f['n']:>10,}  {f['first']:%Y-%m-%d}   {', '.join(src)}"
                          + ("" if clock == "learned" else "  [calendar clock: under two weeks of 15m bars]"))
            for sym, (when, why) in retired.items():
                say("INFO", f"{sym} is RETIRED by a recorded decision ({when}: {str(why)[:150]}) — listed above, judged by nothing below")

        # ── 2 · live updates ────────────────────────────────────────────────────────────────────────────
        def s2() -> None:
            head("2 · LIVE UPDATES — is each timeframe still receiving bars (the Data Health rule: silence over OPEN hours, 2 and 6 bars)")
            barless = [s for s in symbols if all(facts.get((s, tf), {}).get("verdict") == "NO DATA" for tf in tfs)]
            if barless:
                say("INFO", f"no bars on any of {', '.join(tfs)} for: {', '.join(barless)} — these hold other timeframes only "
                            "(run with --tfs to see them); not counted as missing below")
            for tf in tfs:
                rows = [(s, facts[(s, tf)]) for s in symbols if facts.get((s, tf), {}).get("verdict") not in (None, "NO DATA")]
                if not rows:
                    say("NOT TESTED", f"{tf}: no instrument has bars on this timeframe")
                    continue
                by = Counter(f["verdict"] for _, f in rows)
                late = [f"{s} {f['verdict']} ({ago(f['eff'])} of open time)" for s, f in rows if f["verdict"] in ("DELAYED", "STALE")]
                missing = [s for s in symbols if facts.get((s, tf), {}).get("verdict") == "NO DATA" and s not in barless]
                verdict = "FAIL" if by["STALE"] else "WARN" if by["DELAYED"] else "PASS"
                say(verdict, f"{tf}: {by['ON SCHEDULE'] + by['FORMING']} of {len(rows)} instruments on schedule"
                             + (f" · {by['DELAYED']} delayed · {by['STALE']} stale: " + "; ".join(late[:10]) if late else "")
                             + (f" · no {tf} bars at all for: {', '.join(missing)}" if missing else ""))

        # ── 3 · timestamps and time zone ────────────────────────────────────────────────────────────────
        def s3() -> None:
            head("3 · TIMESTAMPS AND TIME ZONE")
            # a. the server clock against the 24/7 feeds
            witnesses = []
            for sym in symbols:
                f = facts.get((sym, "1m")) or facts.get((sym, "5m"))
                if f and f.get("verdict") not in (None, "NO DATA") and trades_weekend(sym):
                    witnesses.append((sym, f["age"]))
            if len(witnesses) < 2:
                say("NOT TESTED", f"the clock against the feeds — it needs two 24/7 instruments with 1m or 5m bars; found {len(witnesses)}")
            else:
                ages = sorted(a for _, a in witnesses)
                median = ages[len(ages) // 2]
                shown = ", ".join(f"{s} {ago(a)}" for s, a in witnesses[:8])
                if median < -1:
                    say("FAIL", f"the newest bars of the 24/7 instruments are in THIS SERVER'S FUTURE (median {ago(median)}) — "
                                f"the stamps are ahead of real UTC or the server clock is behind: {shown}")
                elif 50 <= median <= 70 or 110 <= median <= 130 or 170 <= median <= 190:
                    say("FAIL", f"the newest bars of the 24/7 instruments are all about {round(median / 60)} h old (median {ago(median)}), "
                                f"which is the shape of a WHOLE-HOUR clock error, not of a quiet feed: {shown}")
                elif median <= 10:
                    say("PASS", f"{len(witnesses)} instruments that trade 24/7 closed their newest bar a median {ago(median)} ago by this "
                                f"server's clock — the stamps are in real UTC, not an hour off: {shown}")
                else:
                    say("WARN", f"the 24/7 instruments' newest bars are a median {ago(median)} old — a delayed feed; not the shape of "
                                f"a whole-hour error: {shown}")
            # b. nothing in the future
            future = [(s, tf, f) for (s, tf), f in facts.items() if f.get("verdict") not in (None, "NO DATA")
                      and (f["last"] - now).total_seconds() > TF_MINUTES[tf] * 60]
            say("PASS" if not future else "FAIL",
                "no bar opens later than the server's clock allows"
                + ("" if not future else ": " + "; ".join(f"{s} {tf} opens {f['last']:%m-%d %H:%M}" for s, tf, f in future[:8])))
            forming = [f"{s} {tf}" for (s, tf), f in facts.items() if f.get("verdict") == "FORMING"]
            say("INFO" if not forming else "WARN",
                "newest stored bar still open (a forming bar in the table): " + (", ".join(forming[:12]) if forming else "none")
                + (" — readers take closed bars only (`closed_only`), so it is not served as a fact; it should be overwritten when it closes" if forming else ""))
            # c. every stamp on its minute grid
            off = []
            for (sym, tf), rows in windows.items():
                step = TF_MINUTES[tf]
                if step > 60:
                    continue                                   # 4h and 1d sit on the broker's seasonal grid: see (d)
                bad = sum(1 for r in rows if aw(r.ts).second or aw(r.ts).microsecond or aw(r.ts).minute % step)
                if bad:
                    off.append(f"{sym} {tf} {bad} of {len(rows)}")
            say("PASS" if not off else "FAIL",
                f"every stamp of the newest {WINDOW:,} bars sits on its timeframe's minute grid (1m…1h)"
                + ("" if not off else " — OFF GRID: " + "; ".join(off[:8])))
            # d. the broker's two seasons, on 4h
            if "4h" not in tfs:
                say("NOT TESTED", "the seasonal hour — it is decidable on 4h (and 1d) only; add 4h to --tfs")
            else:
                states: dict[str, list] = {}
                for sym in symbols:
                    if "4h" in have[sym]:
                        rep = candle_audit.season_check(db, sym, "4h")
                        states.setdefault(rep["state"], []).append(sym)
                for state, syms in sorted(states.items()):
                    verdict = {"SEASON_AWARE": "PASS", "SINGLE_SEASON": "NOT TESTED", "SCALAR_SUSPECTED": "FAIL",
                               "MIXED_GRIDS": "FAIL"}.get(state, "NOT TESTED")
                    why = {"SEASON_AWARE": "summer and winter 4h bars sit one hour apart, as correct per-bar conversion of the broker's clock produces",
                           "SINGLE_SEASON": "the 4h history does not span both broker seasons, so the seasonal hour cannot be judged from it",
                           "SCALAR_SUSPECTED": "summer and winter 4h bars share ONE grid: one fixed offset was applied to both seasons, so about half the history is an hour wrong",
                           "MIXED_GRIDS": "the two seasons differ by something other than an hour: more than one writer or offset"}.get(state, state)
                    say(verdict, f"4h season check (candle_audit.season_check) {state}: {len(syms)} instrument(s) — {why}: "
                                 f"{', '.join(syms[:40])}")
                say("NOT TESTED", "the seasonal hour on 1m…1h BY ITSELF — an hour is a whole number of those bars, so that test cannot see it "
                                  "there; (e) below compares those timeframes with 4h and with each other instead")
            # e. the timeframes against each other

            def bars_in(sym: str, tf: str, start, end) -> list:
                return (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                        .filter(Candle.symbol == sym, Candle.tf == tf, Candle.ts >= start, Candle.ts < end)
                        .order_by(Candle.ts.asc()).all())

            def same(a: float, b: float) -> bool:
                return abs(a - b) <= 1e-7 * max(1.0, abs(a), abs(b))

            compared, mismatches, untested = 0, [], []
            for sym in symbols:
                for parent, children, span in (("1h", ("15m", "5m", "1m"), 1), ("4h", ("1h",), 4)):
                    if parent not in have[sym]:
                        continue
                    for days in ANCHOR_DAYS:
                        target = now - timedelta(days=days, hours=span + 1)
                        p = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                             .filter(Candle.symbol == sym, Candle.tf == parent, Candle.ts <= target)
                             .order_by(Candle.ts.desc()).first())
                        if p is None or (target - aw(p.ts)) > timedelta(days=4):
                            continue
                        start, end = aw(p.ts), aw(p.ts) + timedelta(hours=span)
                        for child in children:
                            if child not in have[sym]:
                                continue
                            kids = bars_in(sym, child, start, end)
                            if not kids:
                                untested.append(f"{sym} {parent}←{child} at {start:%m-%d %H:%M}")
                                continue
                            compared += 1
                            got = (kids[0].open, max(k.high for k in kids), min(k.low for k in kids), kids[-1].close)
                            want = (p.open, p.high, p.low, p.close)
                            diff = [n for n, a, b in zip("OHLC", got, want) if not same(a, b)]
                            if diff:
                                mismatches.append((start, f"{sym} {parent} {start:%Y-%m-%d %H:%M} vs its {len(kids)} {child} bars: "
                                                          f"{''.join(diff)} differ (high/low {parent} {want[1]}/{want[2]}, "
                                                          f"{child} {got[1]}/{got[2]})"))
            if not compared:
                say("NOT TESTED", "the timeframes against each other — no hour was found that two timeframes both hold")
            else:
                mismatches.sort(reverse=True)
                recent = [m for t, m in mismatches if (now - t).days < 3]
                say("PASS" if not mismatches else "FAIL",
                    f"{compared} comparisons of a 1h bar with its 15m / 5m / 1m bars and a 4h bar with its 1h bars, at the newest "
                    f"complete hour, about {ANCHOR_DAYS[1]} days back and about {ANCHOR_DAYS[2]} days back: {compared - len(mismatches)} agree on "
                    f"open, high, low and close"
                    + ("" if not mismatches else f"; {len(mismatches)} do NOT ({len(recent)} of them in the last 3 days, "
                       f"{len(mismatches) - len(recent)} older), newest first: " + " | ".join(m for _, m in mismatches[:6])))
                if mismatches and not recent:
                    say("INFO", "every disagreement is in OLDER bars and the live edge agrees: this is the shape of history written under "
                                "an earlier clock rule (OPEN_ITEMS: '1h and below are not repaired'), not of today's feed")
            if untested:
                say("INFO", f"{len(untested)} comparison(s) had no finer bars to compare (outside that timeframe's stored history): "
                            + ", ".join(untested[:6]))

        # ── 4 · history ─────────────────────────────────────────────────────────────────────────────────
        def s4() -> None:
            head("4 · HISTORICAL LOADING — what is stored, and a read of it the way the chart and the API read it")
            from app.services.backtest import MIN_CANDLES
            from app.services.market_time import closed_only

            thin, total = [], 0
            for (sym, tf), f in sorted(facts.items()):
                if f.get("verdict") in (None, "NO DATA"):
                    continue
                total += f["n"]
                if f["n"] < MIN_CANDLES:
                    thin.append(f"{sym} {tf} {f['n']}")
            say("PASS" if not thin else "WARN",
                f"{sum(1 for f in facts.values() if f.get('n'))} series hold {total:,} bars in all (per series: section 1, 'bars' and "
                f"'history from')" + ("" if not thin else f" · under the {MIN_CANDLES}-bar research floor: " + ", ".join(thin[:12])))
            bad = []
            reads = 0
            for (sym, tf), rows in windows.items():
                if not rows:
                    continue
                closed = closed_only(rows, tf, now)[-500:]
                reads += 1
                stamps = [aw(b.ts) for b in closed]
                if stamps != sorted(stamps) or len(set(stamps)) != len(stamps):
                    bad.append(f"{sym} {tf}")
                elif closed and (aw(closed[-1].ts) + timedelta(minutes=TF_MINUTES[tf])) > now:
                    bad.append(f"{sym} {tf} (a forming bar was served)")
            say("PASS" if not bad else "FAIL",
                f"{reads} series read as the API reads them (newest 500 closed bars): each comes back oldest-first, no stamp twice, "
                f"no forming bar" + ("" if not bad else " — NOT so for: " + ", ".join(bad[:10])))

        # ── 5 · duplicates, shifted copies, holes ───────────────────────────────────────────────────────
        def s5() -> None:
            head(f"5 · DUPLICATED AND MISSING CANDLES — in the newest {WINDOW:,} bars of each series")
            dup, twins, chance, holes, quiet, breaks, weekends, unclassified = [], [], [], [], 0, 0, 0, 0
            for (sym, tf), rows in sorted(windows.items()):
                tfm = TF_MINUTES[tf]
                stamps = [aw(r.ts) for r in rows]
                c = Counter(stamps)
                d = sum(v - 1 for v in c.values() if v > 1)
                if d:
                    dup.append(f"{sym} {tf} {d}")
                by_ts = {int(aw(r.ts).timestamp()): r for r in rows}

                def same_at(shift: int) -> int:
                    k = 0
                    for ep, r in by_ts.items():
                        e = by_ts.get(ep - shift)
                        if (e is not None and r.high != r.low and r.open == e.open and r.high == e.high and r.low == e.low
                                and r.close == e.close and float(r.volume or 0) == float(e.volume or 0)):
                            k += 1
                    return k

                # THE CONTROL. "Real data does not repeat all five numbers an hour later" is true of a 1h bar of
                # EURUSD and false of a 1m bar of a coin quoted to four decimals, where a quiet minute repeats
                # itself all day. So the same question is asked at offsets where no clock error could put a copy:
                # a shifted copy is a PEAK at exactly 60 minutes; coincidence is the same height everywhere.
                # v5.226 — the offsets are 5, 7 and 11 HOURS. 5.225 asked one and two bars either side of the hour,
                # which for a 1h series is 2 h and 3 h: the very sizes a broker-clock error has here. On the box it
                # filed US100, US30, EURUSD and USDJPY under "coincidence" against a control that may itself have
                # been copies. `scripts.candle_history` counts 1, 2 and 3 h separately over the whole history.
                tw = same_at(3600)
                if tw:
                    ctrl = max(same_at(o) for o in (18000, 25200, 39600))
                    (twins if tw > 2 * ctrl else chance).append(f"{sym} {tf} {tw} (same test at 5 / 7 / 11 h: at most {ctrl})")
                clock = learn(db, sym, now)
                for prev, cur in zip(stamps, stamps[1:]):
                    delta = (cur - prev).total_seconds() / 60
                    if delta <= tfm * 1.5:
                        continue
                    if _weekend_closure(prev, cur, delta, tfm, sym):
                        weekends += 1
                        continue
                    if not clock["valid"]:
                        unclassified += 1
                        continue
                    missing_open = 0
                    t = prev + timedelta(minutes=tfm)
                    steps = 0
                    while t < cur and steps < 5000:
                        if slot_of(t) in clock["open_slots"]:
                            missing_open += 1
                        t += timedelta(minutes=tfm)
                        steps += 1
                    if missing_open == 0:
                        breaks += 1
                    elif missing_open < HOLE_BARS or tf == "1m" and missing_open < 15:
                        quiet += missing_open
                    else:
                        holes.append({"sym": sym, "tf": tf, "prev": prev, "cur": cur, "n": missing_open})
            say("PASS" if not dup else "FAIL", "no timestamp is stored twice in any series (the table's unique key is symbol + timeframe + stamp)"
                + ("" if not dup else " — DUPLICATES: " + "; ".join(dup[:10])))
            say("PASS" if not twins else "FAIL",
                "no bar is stored a second time one hour later with the same five values (the shifted-copy shape; `candle_audit.twin_check`'s rule)"
                + ("" if not twins else " — SHIFTED COPIES: " + "; ".join(twins[:12])))
            say("INFO" if not chance else "WARN",
                "identical bars an hour apart at the height coincidence produces (no peak at 60 minutes — not read as shifted copies): "
                + ("none" if not chance else "; ".join(chance[:8])))
            # A raw count of holes reads as that many faults. The first production run printed 299, of which the
            # ones shown were ONE hour on every 24/7 instrument and one instrument's daily break. So each hole is
            # put in the class its shape proves, and only the class nothing explains is a fault of its own:
            #   one outage ....... the same gap, to the minute, on SHARED_MIN+ instruments: the feed was absent once.
            #                      The candles ARE missing — it is one event, not that many.
            #   daily break ...... the same instrument silent at the same hour on RECUR_DAYS+ days: a scheduled break
            #                      the learned clock has not caught up with (it straddles a clock change). No candle
            #                      is missing — the market was shut.
            #   isolated ......... everything else.
            for h in holes:
                h["start"] = h["prev"] + timedelta(minutes=TF_MINUTES[h["tf"]])      # the first bar that is not there
            days: dict = {}
            for h in holes:
                days.setdefault((h["sym"], h["tf"], h["start"].hour), set()).add(h["start"].date())
            recurring = {k: v for k, v in days.items() if len(v) >= RECUR_DAYS}
            rest = sorted((h for h in holes if (h["sym"], h["tf"], h["start"].hour) not in recurring), key=lambda h: h["start"])
            outages, isolated, cluster = [], [], []

            def close_cluster() -> None:
                syms = {h["sym"] for h in cluster}
                if len(syms) >= SHARED_MIN:
                    outages.append({"from": min(h["start"] for h in cluster), "to": max(h["cur"] for h in cluster), "syms": syms})
                else:
                    isolated.extend(cluster)

            edge = None
            for h in rest:                       # the same absence is a 1m gap and a 5m gap with different edges:
                if cluster and h["start"] >= edge:   # holes that overlap in time are one cluster, whatever the timeframe
                    close_cluster()
                    cluster = []
                cluster.append(h)
                edge = h["cur"] if len(cluster) == 1 else max(edge, h["cur"])
            if cluster:
                close_cluster()
            week = now - timedelta(days=7)
            outages.sort(key=lambda o: o["to"], reverse=True)
            fresh_out = [o for o in outages if o["to"] >= week]
            say("PASS" if not outages else ("FAIL" if fresh_out else "WARN"),
                f"shared silences — {SHARED_MIN}+ instruments with overlapping gaps (a feed outage, broker maintenance or a holiday: the calendar says which): {len(outages)} in the window read"
                + (f" · {len(fresh_out)} in the last 7 days" if outages else "")
                + ("" if not outages else " — newest first: " + " | ".join(
                    f"{o['from']:%a %m-%d %H:%M} → {o['to']:%a %m-%d %H:%M} UTC on {len(o['syms'])} instruments ({', '.join(sorted(o['syms'])[:6])}{'…' if len(o['syms']) > 6 else ''})"
                    for o in outages[:5])
                   + " · for an instrument that trades 24/7 those candles ARE missing; `scripts.candle_history` counts them per instrument"))
            say("PASS" if not recurring else "WARN",
                f"daily breaks the learned clock has not caught up with — the same instrument silent at the same hour on {RECUR_DAYS}+ days: "
                + ("none" if not recurring else " | ".join(f"{sym} {tf} at {hr:02d}:00 UTC on {len(v)} days"
                                                           for (sym, tf, hr), v in sorted(recurring.items())[:8])
                   + " · the market was shut: no candle is missing, the clock's picture of the week is behind"))
            isolated.sort(key=lambda h: h["cur"], reverse=True)
            fresh = [h for h in isolated if h["cur"] >= week]
            say("PASS" if not isolated else ("FAIL" if fresh else "WARN"),
                f"isolated holes of {HOLE_BARS}+ bars while the instrument's own feed clock says its market was open (1m: 15+): {len(isolated)}"
                + (f" · {len(fresh)} of them in the last 7 days" if isolated else "")
                + ("" if not isolated else " — newest first: " + " | ".join(
                    f"{h['sym']} {h['tf']}: {h['n']} bars missing between {h['prev']:%m-%d %H:%M} and {h['cur']:%m-%d %H:%M}" for h in isolated[:8])))
            say("INFO", f"not counted as missing: {weekends} weekend closures · {breaks} scheduled breaks (learned from each instrument's own bars) · "
                        f"{quiet} single short absences inside open hours (a minute or a bar with no tick has no candle)"
                        + (f" · {unclassified} holes on instruments with under two weeks of 15m bars could not be classified" if unclassified else ""))

        # ── 6 · source and delay ────────────────────────────────────────────────────────────────────────
        def s6() -> None:
            head("6 · MARKET DATA SOURCE AND DELAY")
            sources: Counter = Counter()
            mixed = []
            for (sym, tf), f in facts.items():
                if f.get("verdict") in (None, "NO DATA"):
                    continue
                sources.update(f["sources"])
                if len(f["sources"]) > 1:
                    mixed.append(f"{sym} {tf} ({', '.join(f'{k} {v}' for k, v in f['sources'].most_common())})")
            say("INFO", "where the newest 500 bars of each series came from: " + " · ".join(f"{k}: {v:,} bars" for k, v in sources.most_common()))
            say("PASS" if "unknown" not in sources else "WARN", "every recent bar names its source"
                + ("" if "unknown" not in sources else f" — {sources['unknown']:,} bars carry no source"))
            say("INFO" if not mixed else "WARN",
                "series whose recent bars come from more than one source: " + ("none" if not mixed else "; ".join(mixed[:8])))
            for tf in tfs:
                live = sorted(f["age"] for (s, t), f in facts.items() if t == tf and f.get("verdict") in ("ON SCHEDULE", "FORMING"))
                if not live:
                    say("NOT TESTED", f"{tf} delay: no instrument is on schedule on this timeframe")
                    continue
                med, worst = live[len(live) // 2], live[-1]
                say("PASS" if worst <= TF_MINUTES[tf] * 2 + 5 else "WARN",
                    f"{tf} delay (how long ago the newest stored bar closed, instruments on schedule): median {ago(med)}, "
                    f"worst {ago(worst)} — a bar is due every {TF_MINUTES[tf]} min, so up to one bar of age is the feed working")
            say("NOT TESTED", "the delay between the BROKER's tick and the reporter's push — the platform sees only when a bar's stamp "
                              "is and when it reads the table; the reporter's own log on the Windows box has its push times")

        # ── 7 · market closures ─────────────────────────────────────────────────────────────────────────
        def s7() -> None:
            head("7 · MARKET CLOSURES — the last weekend, as each instrument's bars show it (15m, else the finest timeframe held)")
            days_back = (now.weekday() - 5) % 7 or 7                   # the most recent Saturday that is over or under way
            sat = (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)
            if sat + timedelta(days=2) > now:
                sat -= timedelta(days=7)                                # the weekend must be finished to be read
            sun_end = sat + timedelta(days=2)
            inside_bad, crypto_ok, crypto_thin, lines = [], [], [], []
            for sym in symbols:
                tf = "15m" if "15m" in have[sym] else next((t for t in ("5m", "1m", "30m", "1h") if t in have[sym]), None)
                if tf is None:
                    continue
                span = (db.query(Candle.ts).filter(Candle.symbol == sym, Candle.tf == tf,
                                                   Candle.ts >= sat - timedelta(days=1), Candle.ts < sun_end + timedelta(days=1))
                        .order_by(Candle.ts.asc()).all())
                stamps = [aw(r.ts) for r in span]
                if not stamps:
                    lines.append(f"{sym}: no {tf} bars around that weekend")
                    continue
                core = [t for t in stamps if sat + timedelta(hours=2) <= t < sat + timedelta(hours=40)]   # Sat 02:00 → Sun 16:00 UTC
                if trades_weekend(sym):
                    expected = 38 * 60 // TF_MINUTES[tf]
                    (crypto_ok if len(core) >= 0.8 * expected else crypto_thin).append(f"{sym} {len(core)}/{expected}")
                    continue
                before = [t for t in stamps if t < sat + timedelta(hours=2)]
                after = [t for t in stamps if t >= sat + timedelta(hours=40)]
                lines.append(f"{sym}: last bar {before[-1]:%a %H:%M} · first bar {after[0]:%a %H:%M}" if before and after
                             else f"{sym}: weekend edge not in the stored bars")
                if core:
                    inside_bad.append(f"{sym} {len(core)} bars between Sat 02:00 and Sun 16:00 UTC")
            print(f"  weekend read: {sat:%Y-%m-%d} (Sat) – {sat + timedelta(days=1):%Y-%m-%d} (Sun), all times UTC")
            for line in lines:
                print(f"    {line}")
            say("PASS" if not inside_bad else "FAIL",
                "instruments that close for the weekend hold no bars inside it" + ("" if not inside_bad else " — BARS INSIDE THE CLOSURE: " + "; ".join(inside_bad[:10])))
            if crypto_ok or crypto_thin:
                say("PASS" if not crypto_thin else "WARN",
                    f"instruments that trade 24/7 kept printing through it: {', '.join(crypto_ok) or 'none'}"
                    + ("" if not crypto_thin else " — THIN over the weekend: " + ", ".join(crypto_thin)))
            closed_now = [s for s in symbols if not trades_weekend(s) and facts.get((s, tfs[0]), {}).get("clock") == "learned"
                          and facts[(s, tfs[0])]["age"] > facts[(s, tfs[0])]["eff"] + TF_MINUTES[tfs[0]] * 2]
            say("INFO", "instruments inside a scheduled break right now (their silence is not counted against them): "
                        + (", ".join(closed_now[:20]) if closed_now else "none"))

        for fn in (s1, s2, s3, s4, s5, s6, s7):
            section(fn)
    finally:
        db.rollback()
        db.close()

    print(f"\nRESULT — PASS {RESULTS['PASS']} · FAIL {RESULTS['FAIL']} · WARN {RESULTS['WARN']} · NOT TESTED {RESULTS['NOT TESTED']}")
    for f in FAILS:
        print(f"  FAILED: {f[:240]}")
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
