"""CANDLE HISTORY AUDIT (v5.226) — every stored bar of every instrument, READ-ONLY: which instruments, which
timeframes, which dates, how many bars, and what kind of fault.

    docker compose exec -T app python -m scripts.candle_history
    docker compose exec -T app python -m scripts.candle_history --symbols GOLD,BTC --runs 20

WHY THIS EXISTS. `scripts.candle_report` compares the timeframes at THREE moments (now, a week back, a month back).
Run twice on 2026-11-24, 46 minutes apart, it named a DIFFERENT disagreeing bar each time for the same instruments
(VIX 1h 11:00 then 12:00; XRP 4h 05:00 then 09:00) — so the fault is not three bars, it is a stretch of history,
and three samples cannot say where it starts, where it ends or how many bars it holds. Shyam, 24 Nov: "affected
instruments, timeframes, exact affected dates, number of incorrect or missing candles, corrections required,
confirmation that live candles remain unaffected — and nothing deleted without a verified correction plan."
This reads the whole table, one series at a time, and answers with dates and counts. It changes nothing.

WHAT IT MEASURES, AND WHAT EACH MEASURE CAN AND CANNOT SAY.

  A · TIMEFRAMES AGAINST EACH OTHER, every bar. A 4h bar is its four 1h bars, a 1h bar its four 15m bars, a 15m
      bar its three 5m bars: same open, same high, same low, same close. Only bars whose finer bars are ALL stored
      are compared (a missing one is counted as "not comparable", never as a disagreement). For each disagreeing
      bar the finer bars are read again one, two and three hours EARLIER and LATER: if they then agree, the two
      series were written under clocks that many hours apart, and the line says so. Consecutive disagreeing bars
      are joined into runs with their first and last stamp.
      IT CANNOT SAY WHICH OF THE TWO SERIES IS RIGHT. A disagreement proves two clocks, not which one was wrong;
      the constitution's warning applies in full (a uniformly wrong series is perfectly self-consistent). Which
      side to correct is decided against a third witness — another timeframe (printed here), the broker's own
      history (the bot side) — and that decision is the correction plan, not this report.

  B · THE SAME BAR STORED TWICE. Pairs of bars with identical open, high, low, close and volume, exactly 1, 2 or 3
      hours apart (the sizes a broker-clock error has here), with the same count at 5, 7 and 11 hours beside it as
      the CONTROL: a clock error cannot put a copy there, so that is the height coincidence reaches on this series.
      `candle_report`'s control (5.225) used 2 h and 3 h for 1h bars — offsets a clock error CAN produce — and so
      may have filed real copies under "coincidence". Corrected there and measured properly here.

  C · MISSING BARS. Every gap between two consecutive stored bars, on 15m, 1h and 4h, classified by its shape:
      weekend closure · a daily break (the same instrument silent at the same hour on many days) · a gap shared
      by several instruments at the same moment (a holiday, broker maintenance or a feed outage — the report gives
      the moment; the calendar says which) · isolated. Counts are of BARS, per class.
      For an instrument that trades 24/7 a gap is missing data whatever the class. For one that closes, a daily
      break and a holiday are not.

  D · THE LIVE EDGE. A, B and C restricted to the last three days, per instrument: the confirmation asked for.

Lines are PASS / FAIL / WARN / INFO. Exit code 1 if any FAIL. Nothing is written, deleted or repaired.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

RESULTS: Counter = Counter()
FAILS: list[str] = []

# parent, child, how many children make one parent. The last two put the FINE timeframes directly beside 4h: the
# first production run (24 Nov) showed 1h and 15m agreeing with EACH OTHER inside stretches where both disagree with
# 4h — two series shifted by the same hour pass every test against one another (internal consistency is not
# correctness), so each is also measured against the one timeframe that was repaired on 21–22 Nov.
PAIRS = (("4h", "1h", 4), ("1h", "15m", 4), ("15m", "5m", 3), ("4h", "15m", 16), ("4h", "5m", 48))
STEP = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400}
COPY_TFS = ("15m", "1h", "4h")
COPY_SHIFTS = (3600, 7200, 10800)             # what a broker-clock error can produce here
CONTROL_SHIFTS = (18000, 25200, 39600)        # 5 h, 7 h, 11 h: what it cannot
GAP_TFS = ("15m", "1h", "4h")
WITNESS_MARGIN = 0.10                         # how much better another offset must fit than "on time" to be believed
WITNESS_MIN = 48                              # bars both venues hold before a correlation is read at all
SHARED_MIN = 3                                # the same gap on this many instruments = one event
RECUR_DAYS = 5                                # the same hour silent on this many days = a daily break
LIVE_DAYS = 3


def say(verdict: str, text: str) -> None:
    if verdict != "INFO":
        RESULTS[verdict] += 1
    if verdict == "FAIL":
        FAILS.append(text)
    print(f"  {verdict:<6} {text}")


def head(title: str) -> None:
    print(f"\n== {title}")


def _ep(ts) -> int:
    return int((ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).timestamp())


def _t(ep: int) -> str:
    return datetime.fromtimestamp(ep, timezone.utc).strftime("%Y-%m-%d %H:%M")


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-7 * max(1.0, abs(a), abs(b))


def _eu_offset(ep: int) -> int:
    """UTC offset of a server that follows the EUROPEAN calendar (EET / EEST): +3 h from the last Sunday of March
    01:00 UTC to the last Sunday of October 01:00 UTC, else +2 h."""
    d = datetime.fromtimestamp(ep, timezone.utc)

    def last_sunday(month: int) -> datetime:
        end = datetime(d.year, month, 31, 1, tzinfo=timezone.utc)
        return end - timedelta(days=(end.weekday() + 1) % 7)

    return 10800 if last_sunday(3) <= d < last_sunday(10) else 7200


def _gap(ep: int) -> bool:
    """Is this instant inside a week where the broker's clock (New York + 7 h, `services/broker_clock`) and the
    European calendar disagree — the three weeks of March and the one of October–November between the two
    continents' clock changes? Those are the only weeks in which the two rules give different stamps."""
    from app.services import broker_clock

    return broker_clock.offset_s(datetime.fromtimestamp(ep, timezone.utc)) != _eu_offset(ep)


def _corr(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return 0.0 if sxx <= 0 or syy <= 0 else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sxx * syy) ** 0.5


def _runs(stamps: list[int], step: int, slack: int = 2) -> list[tuple[int, int, int]]:
    """Consecutive stamps (at most `slack` steps apart) joined: (first, last, how many)."""
    out, first, prev, n = [], None, None, 0
    for e in sorted(stamps):
        if first is None or e - prev > step * slack:
            if first is not None:
                out.append((first, prev, n))
            first, n = e, 0
        prev, n = e, n + 1
    if first is not None:
        out.append((first, prev, n))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="every stored candle, read-only: disagreements, copies and gaps with their dates")
    ap.add_argument("--symbols", default="", help="comma-separated symbols (default: every symbol with candles)")
    ap.add_argument("--runs", type=int, default=6, help="how many runs / events to print per line (default 6)")
    args = ap.parse_args(argv)

    import app as app_pkg
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.backtest import _weekend_closure
    from app.services.engineering import is_retired
    from app.services.market_time import trades_weekend

    now = datetime.now(timezone.utc)
    now_ep = int(now.timestamp())
    live_from = now_ep - LIVE_DAYS * 86400
    db = SessionLocal()
    print(f"CANDLE HISTORY AUDIT — version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC · every stored bar · read-only")

    def series(sym: str, tf: str) -> dict:
        """One series as {epoch: (open, high, low, close, volume)} — plain numbers, streamed."""
        out = {}
        q = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close, Candle.volume)
             .filter(Candle.symbol == sym, Candle.tf == tf).yield_per(20000))
        for ts, o, h, lo, c, v in q:
            out[_ep(ts)] = (o, h, lo, c, float(v or 0))
        return out

    try:
        have = defaultdict(set)
        wanted = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        for sym, tf in db.query(Candle.symbol, Candle.tf).distinct().all():
            if tf in STEP and (not wanted or sym in wanted):
                have[sym].add(tf)
        retired = sorted(s for s in have if is_retired(s))
        symbols = sorted(s for s in have if s not in retired)
        if not symbols:
            say("FAIL", "no candles on 5m, 15m, 1h or 4h for the symbols asked")
            return 1
        if retired:
            print(f"  retired by a recorded decision, not audited: {', '.join(retired)}")

        a_lines, b_lines, live, w_rows = [], [], {}, []
        totals = Counter()
        gaps: dict = defaultdict(list)                 # (sym, tf) -> [(first missing, next stored, bars missing)]
        span: dict = {}                                # (sym, tf) -> (first, last, bars)

        for sym in symbols:
            data = {tf: series(sym, tf) for tf in sorted(have[sym], key=STEP.get)}
            lv = live.setdefault(sym, Counter())
            for tf, rows in data.items():
                if rows:
                    span[(sym, tf)] = (min(rows), max(rows), len(rows))

            # ── A · the timeframes against each other ───────────────────────────────────────────────────────
            for parent, child, k in PAIRS:
                P, C = data.get(parent), data.get(child)
                if not P or not C:
                    continue
                cs = STEP[child]
                compared = incomplete = 0
                bad: dict[int, str] = {}
                for e, p in P.items():
                    kids = [C.get(e + i * cs) for i in range(k)]
                    if any(x is None for x in kids):
                        incomplete += 1
                        continue
                    compared += 1
                    if (_same(kids[0][0], p[0]) and _same(max(x[1] for x in kids), p[1])
                            and _same(min(x[2] for x in kids), p[2]) and _same(kids[-1][3], p[3])):
                        if e >= live_from:
                            lv["agree"] += 1
                        continue
                    why = "no whole-hour shift explains it"
                    for hrs in (1, -1, 2, -2, 3, -3):
                        alt = [C.get(e + hrs * 3600 + i * cs) for i in range(k)]
                        if (all(x is not None for x in alt) and _same(alt[0][0], p[0]) and _same(max(x[1] for x in alt), p[1])
                                and _same(min(x[2] for x in alt), p[2]) and _same(alt[-1][3], p[3])):
                            why = f"agrees when the {child} bars are read {abs(hrs)} h {'later' if hrs > 0 else 'earlier'}"
                            break
                    bad[e] = why
                    if e >= live_from:
                        lv["disagree"] += 1
                totals["compared"] += compared
                totals["disagree"] += len(bad)
                if bad:
                    kinds = Counter(bad.values())
                    runs = _runs(list(bad), STEP[parent])
                    a_lines.append((len(bad), f"{sym} {parent}←{child}: {len(bad):,} of {compared:,} comparable bars disagree "
                                    f"({incomplete:,} not comparable) · first {_t(min(bad))} · last {_t(max(bad))} · "
                                    + " · ".join(f"{n:,} {w}" for w, n in kinds.most_common())
                                    + f" · {len(runs)} run(s): "
                                    + " | ".join(f"{_t(a)} → {_t(b)} ({n} bars)" for a, b, n in sorted(runs, key=lambda r: -r[2])[:args.runs])))

            # ── B · the same bar stored twice ───────────────────────────────────────────────────────────────
            for tf in COPY_TFS:
                rows = data.get(tf)
                if not rows:
                    continue

                def twins(shift: int, rows=rows) -> list[int]:
                    return [e for e, r in rows.items() if r[1] != r[2] and rows.get(e - shift) == r]

                ctrl = max(len(twins(s)) for s in CONTROL_SHIFTS)
                for shift in COPY_SHIFTS:
                    found = twins(shift)
                    if not found:
                        continue
                    real = len(found) > 2 * ctrl
                    totals["copies" if real else "chance"] += len(found)
                    if real and max(found) >= live_from:
                        lv["copies"] += sum(1 for e in found if e >= live_from)
                    runs = _runs(found, STEP[tf])
                    b_lines.append((real, len(found), f"{sym} {tf}: {len(found):,} bar(s) stored again {shift // 3600} h later "
                                    f"(control at 5 / 7 / 11 h: at most {ctrl}) · first {_t(min(found))} · last {_t(max(found))} · "
                                    + " | ".join(f"{_t(a)} → {_t(b)} ({n})" for a, b, n in sorted(runs, key=lambda r: -r[2])[:args.runs])))

            # ── W · the third witness: another venue's bars, stamped in UTC by its own exchange ────────────────
            if trades_weekend(sym) and (data.get("1h") or data.get("4h")):
                try:
                    from cryptohunter.models import ChCandle

                    far = {_ep(t): (o, c) for t, o, c in db.query(ChCandle.open_time, ChCandle.open, ChCandle.close)
                           .filter(ChCandle.symbol == sym + "USDT", ChCandle.tf == "1h").yield_per(20000)}
                except Exception:               # noqa: BLE001 — no such table here: the witness is simply absent
                    db.rollback()
                    far = {}
                if far:
                    import math

                    def best(points: list[tuple[int, float]], span: int) -> tuple | None:
                        """points = (stamp, this series' log-return over `span` hours from that stamp). For each lag L
                        the same return is read from the witness L hours EARLIER: the lag with the highest correlation
                        is how many hours late this series is stamped."""
                        scores = {}
                        for lag in (-2, -1, 0, 1, 2):
                            xs, ys = [], []
                            for e, r in points:
                                a, b = far.get(e - lag * 3600), far.get(e - lag * 3600 + (span - 1) * 3600)
                                if a and b and a[0] > 0 and b[1] > 0:
                                    xs.append(r)
                                    ys.append(math.log(b[1] / a[0]))
                            if len(xs) >= WITNESS_MIN:
                                scores[lag] = (_corr(xs, ys), len(xs))
                        if 0 not in scores:
                            return None
                        # Another offset is believed only when it fits clearly better than "on time": windows that
                        # overlap (a 4h move read one hour off shares three of its four hours) fit almost as well, and
                        # an almost-tie must never be read as a shift.
                        top = max(scores, key=lambda k: scores[k][0])
                        if scores[top][0] - scores[0][0] < WITNESS_MARGIN:
                            top = 0
                        return top, scores[top][0], scores[0][0], scores[top][1]

                    for w_tf, hours in (("1h", 1), ("4h", 4)):
                        w_bars = data.get(w_tf) or {}
                        pts = [(e, math.log(r[3] / r[0])) for e, r in w_bars.items() if r[0] > 0 and r[3] > 0 and e >= min(far)]
                        res = {"gap": best([p for p in pts if _gap(p[0])], hours),
                               "control": best([p for p in pts if not _gap(p[0]) and p[0] >= now_ep - 21 * 86400], hours)}
                        w_rows.append((sym, w_tf, res))

            # ── C · gaps, collected here and classified across instruments below ────────────────────────────
            for tf in GAP_TFS:
                rows = data.get(tf)
                if not rows:
                    continue
                st = STEP[tf]
                stamps = sorted(rows)
                for prev, cur in zip(stamps, stamps[1:]):
                    missing = (cur - prev) // st - 1
                    if missing >= 1:
                        gaps[(sym, tf)].append((prev + st, cur, missing))
            del data

        # ── A ───────────────────────────────────────────────────────────────────────────────────────────────
        head("A · TIMEFRAMES AGAINST EACH OTHER — every bar whose finer bars are all stored")
        say("PASS" if not a_lines else "FAIL",
            f"{totals['compared']:,} bars compared with their finer bars (4h←1h, 1h←15m, 15m←5m): "
            f"{totals['compared'] - totals['disagree']:,} agree on open, high, low and close; {totals['disagree']:,} do NOT")
        for _, line in sorted(a_lines, key=lambda x: -x[0]):
            print(f"         {line}")
        if a_lines:
            say("INFO", "a disagreement proves the two series were written under different clocks or from different ticks; it does "
                        "NOT say which series is right — that is decided against a third witness, and is the correction plan")

        # ── B ───────────────────────────────────────────────────────────────────────────────────────────────
        head("B · THE SAME BAR STORED TWICE — identical open, high, low, close and volume 1, 2 or 3 hours apart")
        real = [ln for r, _, ln in sorted(b_lines, key=lambda x: -x[1]) if r]
        chance = [ln for r, _, ln in sorted(b_lines, key=lambda x: -x[1]) if not r]
        say("PASS" if not real else "FAIL",
            f"copies above the height coincidence reaches on the same series (more than twice the control): {totals['copies']:,} bar(s) in {len(real)} series")
        for line in real:
            print(f"         {line}")
        say("INFO", f"at or under the control (not read as copies): {totals['chance']:,} bar(s) in {len(chance)} series"
            + ("" if not chance else " — " + " ; ".join(c.split(" · first")[0] for c in chance[:args.runs])))

        # ── W ───────────────────────────────────────────────────────────────────────────────────────────────
        head("W · A THIRD WITNESS — the same hours on another venue (Binance spot, stamped in UTC by the exchange; stored by the Crypto Hunter)")
        if not w_rows:
            say("INFO", "no instrument here has bars on the other venue — which of two disagreeing series is right stays undecided by this run")
        else:
            def word(lag: int) -> str:
                return "on time" if lag == 0 else f"{abs(lag)} h {'LATE' if lag > 0 else 'EARLY'}"

            tally = Counter()
            for sym, tf, res in w_rows:
                g, c = res["gap"], res["control"]
                if c is None:
                    line, verdict = "the last three weeks hold too few bars on both venues for the control", "untested"
                elif c[0] != 0:
                    line, verdict = (f"THE CONTROL FAILED: the last three weeks read {word(c[0])} ({c[1]:.2f}; on time {c[2]:.2f}) — "
                                     f"the method is not trusted on this series"), "untested"
                elif g is None:
                    line, verdict = f"control on time ({c[1]:.2f}, {c[3]} bars) · the clock-change weeks hold too few bars on both venues", "untested"
                else:
                    line = (f"control on time ({c[1]:.2f}, {c[3]} bars) · in the clock-change weeks ({g[3]} bars) the stamps are "
                            f"{word(g[0])} ({g[1]:.2f}; read as on time {g[2]:.2f})")
                    verdict = "right" if g[0] == 0 else "shifted"
                tally[(tf, verdict)] += 1
                print(f"         {sym} {tf}: {line}")
            for tf in ("1h", "4h"):
                r, sh, u = tally[(tf, "right")], tally[(tf, "shifted")], tally[(tf, "untested")]
                say("INFO" if not sh else "FAIL",
                    f"{tf} against the other venue, in the weeks the two clock rules differ: {r} instrument(s) on time · {sh} shifted · {u} not testable")
            say("INFO", "how to read it: each series' hourly moves are laid over the other venue's at −2 … +2 hours; the offset that fits best is "
                        "how late the series is stamped. THE CONTROL is the same test on the last three weeks, where the live feed is known to "
                        "be right: it must read 'on time', or nothing above it is believed")

        # ── C ───────────────────────────────────────────────────────────────────────────────────────────────
        head("C · MISSING BARS — every gap on 15m, 1h and 4h, by the class its shape proves")
        by_moment: dict = defaultdict(set)             # (tf, first missing, next stored) -> instruments
        hour_days: dict = defaultdict(set)             # (sym, tf, hour of first missing) -> days
        for (sym, tf), rows in gaps.items():
            for a, b, n in rows:
                # The weekend test is asked with NO symbol: `_weekend_closure` answers "never" for an instrument that
                # trades 24/7 today, and that is false of its older years — this broker closed crypto at weekends
                # before it went 24/7, and the first production run counted those closures as missing bars.
                if _weekend_closure(datetime.fromtimestamp(a - STEP[tf], timezone.utc), datetime.fromtimestamp(b, timezone.utc),
                                    (b - a + STEP[tf]) / 60, STEP[tf] // 60, ""):
                    continue
                by_moment[(tf, a, b)].add(sym)
                hour_days[(sym, tf, (a % 86400) // 3600)].add(a // 86400)
        cls: dict = defaultdict(Counter)               # (sym, tf) -> class -> bars
        events: dict = defaultdict(lambda: {"syms": set(), "bars": 0})
        isolated = []
        for (sym, tf), rows in gaps.items():
            for a, b, n in rows:
                if (tf, a, b) not in by_moment or sym not in by_moment[(tf, a, b)]:
                    cls[(sym, tf)]["weekend"] += n
                elif len(hour_days[(sym, tf, (a % 86400) // 3600)]) >= RECUR_DAYS:
                    cls[(sym, tf)]["daily break"] += n
                elif len(by_moment[(tf, a, b)]) >= SHARED_MIN:
                    cls[(sym, tf)]["shared"] += n
                    ev = events[(a, b, tf)]
                    ev["syms"].add(sym)
                    ev["bars"] += n
                else:
                    cls[(sym, tf)]["isolated"] += n
                    isolated.append((a, b, n, sym, tf))
                if a >= live_from and ((tf, a, b) in by_moment and sym in by_moment[(tf, a, b)]):
                    if trades_weekend(sym) or len(hour_days[(sym, tf, (a % 86400) // 3600)]) < RECUR_DAYS:
                        live[sym]["gap bars"] += n
        tot = Counter()
        for c in cls.values():
            tot.update(c)
        say("INFO", f"bars absent between stored bars, all instruments: weekend closures {tot['weekend']:,} · daily breaks {tot['daily break']:,} · "
                    f"shared moments {tot['shared']:,} · isolated {tot['isolated']:,}")
        always = [(s, tf) for (s, tf) in cls if trades_weekend(s)]
        # THREE numbers, because they are three different things. A gap at the same hour on many days is the broker's
        # own daily break (and, with the weekend line above, its weekend closure of older years): those bars never
        # existed at the broker. Only a gap that is shared at one moment or stands alone is a bar the feed lost.
        recurring = sum(cls[k]["daily break"] for k in always)
        lost = sum(cls[k]["shared"] + cls[k]["isolated"] for k in always)
        say("PASS" if not lost else "WARN",
            f"instruments that trade 24/7 — bars the feed did not deliver (gaps at one shared moment, or isolated): {lost:,}"
            + ("" if not lost else " — " + " ; ".join(
                f"{s} {tf} {cls[(s, tf)]['shared'] + cls[(s, tf)]['isolated']:,} (shared {cls[(s, tf)]['shared']:,}, isolated {cls[(s, tf)]['isolated']:,})"
                for s, tf in sorted(always) if cls[(s, tf)]['shared'] + cls[(s, tf)]['isolated']))
            + f" · NOT counted: {recurring:,} bars inside the broker's own recurring breaks (the same hour on {RECUR_DAYS}+ days) — "
              "the calendar of those breaks is the broker's; this report does not verify it date by date")
        ev_rows = sorted(events.items(), key=lambda kv: -kv[0][0])
        say("INFO" if not ev_rows else "WARN",
            f"moments when {SHARED_MIN}+ instruments are silent together (a holiday, broker maintenance or a feed outage — the calendar says which): "
            f"{len(ev_rows)} event-timeframes"
            + ("" if not ev_rows else " — newest first: " + " | ".join(
                f"{tf} {_t(a)} → {_t(b)} on {len(ev['syms'])} ({', '.join(sorted(ev['syms'])[:5])}{'…' if len(ev['syms']) > 5 else ''}; {ev['bars']} bars)"
                for (a, b, tf), ev in ev_rows[:args.runs * 2])))
        closers_iso = sorted((x for x in isolated if not trades_weekend(x[3])), reverse=True)
        say("INFO" if not closers_iso else "WARN",
            f"instruments that close — isolated gaps (not a weekend, not a daily break, not shared): {len(closers_iso)} gap(s), "
            f"{sum(x[2] for x in closers_iso):,} bar(s)"
            + ("" if not closers_iso else " — newest first: " + " | ".join(
                f"{s} {tf} {_t(a)} → {_t(b)} ({n})" for a, b, n, s, tf in closers_iso[:args.runs * 2])))
        breaks = sorted(((s, tf, hr, len(d)) for (s, tf, hr), d in hour_days.items() if len(d) >= RECUR_DAYS and tf == "15m"),
                        key=lambda x: (x[0], x[2]))
        if breaks:
            by_sym = defaultdict(list)
            for s, tf, hr, d in breaks:
                by_sym[s].append(f"{hr:02d}:00 ({d} days)")
            say("INFO", "daily breaks seen on 15m (hour UTC of the first absent bar; two hours for one instrument = the break moved with the "
                        "broker's clock change): " + " ; ".join(f"{s} {', '.join(v)}" for s, v in sorted(by_sym.items())))

        # ── D ───────────────────────────────────────────────────────────────────────────────────────────────
        head(f"D · THE LIVE EDGE — the last {LIVE_DAYS} days, per instrument")
        dirty = {s: c for s, c in live.items() if c["disagree"] or c["copies"] or c["gap bars"]}
        clean = [s for s in symbols if s not in dirty]
        agreeing = sum(c["agree"] for c in live.values())
        say("PASS" if not dirty else "FAIL",
            f"{len(clean)} of {len(symbols)} instruments: no timeframe disagreement, no stored-twice bar and no unexplained gap in the last "
            f"{LIVE_DAYS} days ({agreeing:,} bar comparisons agree)"
            + ("" if not dirty else " — NOT clean: " + " ; ".join(
                f"{s} ({c['disagree']} disagree, {c['copies']} copies, {c['gap bars']} gap bars)" for s, c in sorted(dirty.items()))))

        head("WHAT WAS READ")
        print("  " + " · ".join(f"{tf}: {sum(1 for (s, t) in span if t == tf)} series, {sum(v[2] for (s, t), v in span.items() if t == tf):,} bars"
                               for tf in sorted(STEP, key=STEP.get)))
        oldest = min((v[0] for v in span.values()), default=now_ep)
        print(f"  oldest bar read {_t(oldest)} UTC · newest {_t(max((v[1] for v in span.values()), default=now_ep))} UTC · nothing was written")
    except Exception as exc:                    # noqa: BLE001
        say("FAIL", f"the audit STOPPED on an error of its own, so everything after this line is NOT TESTED: {type(exc).__name__}: {str(exc)[:200]}")
    finally:
        db.rollback()
        db.close()

    print(f"\nRESULT — PASS {RESULTS['PASS']} · FAIL {RESULTS['FAIL']} · WARN {RESULTS['WARN']}")
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
