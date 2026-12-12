"""THE PLATFORM'S HALF OF THE BOT SIDE'S NOTE OF 2026-11-24 (v5.227) — READ-ONLY, one paste.

    docker compose exec -T app python -m scripts.reply_witness

WHY THIS EXISTS. The bot side answered our note of 24 Nov from its journal and its terminal, and asked for our
count beside each of its own — "two populations agreeing closes it". Every section below is one of those
questions, answered from this platform's tables and from nothing else. It SELECTs and prints. It writes
nothing, deletes nothing, moves no stamp, calls no engine, and sends nothing.

  W1 · THE CLOCK, BAR BY BAR. They read 25 one-hour bars from the terminal (five instruments, one of each class,
       the week of 26–30 October 2026) and gave each bar's TRUE hour in UTC from three outside events. Each bar
       is looked for here BY ITS FOUR PRICES, and the stamp we hold it under is printed beside the true one.
       Their claim: we hold it one hour LATE. This is the third witness of the candle plan, read from our side.
  W2 · VIX. Their terminal now serves only the December contract (VIX_Z6): its highest high between 12 Nov 16:00
       and 13 Nov 21:00 UTC is 20.02 in the hour 13 Nov 16:00, and 21.57 in the hour 16 Nov 20:00. The timeframe
       of ours that prints those numbers is December's; one that prints others holds another contract.
  W3 · STOPS ON THE WRONG SIDE. Their journal: ONE v7 trade ever had its stop on the wrong side of its entry at
       placement, and all SIX GBPUSD trades carry a stop on a whole cent. Our mirror's count of the same.
  W4 · THE PAPER CELLS. v7's nine `lane-live-v3` trades fall in four cells (side × the bias). The platform's own
       lane plans in the same cells — by PLANS (`lane-cells-v2`: one entry level is one plan, its first resolved
       fill speaks), n and the number of distinct days in every cell, and the bias split four ways, because
       NEUTRAL and NOT VALID are two facts that `UNKNOWN` carries as one.
  W5 · WHAT WE HOLD ON 1h, 15m AND 5m — first bar, last bar and count per instrument: the depth a re-send
       should reach, and no deeper.

ADDED THE SAME NIGHT (5.229), each for one question the evening left open — run them alone with `--only W6,W7,W8`:

  W6 · THE BROKER'S CONTRACT AS OUR TABLE HOLDS IT (`instrument_specs`, fed by the reporter's heartbeat): the bot
       side asked for eleven instruments it never laid beside the broker, to check v7's table of constants.
  W7 · EVERY SIGNAL OF THIRTY DAYS WITH ITS STOP ON THE WRONG SIDE, with what the SENDER's own row says about it:
       the payload's `risk` beside |entry − sl|, its event and status words, and every post of that signal with
       the stop each one carried. A stop that differs from post to post was moved; one that never differs was
       placed. Read from the sender's rows — the shape alone decided this wrongly once already.
  W8 · WHAT THE REACTION RECORDER STILL MEASURES EVERY SWEEP (5.228 skips what nothing can change): the pairs it
       would measure now, by reason, with the seconds each group costs. It measures and DISCARDS — nothing is added.

PAPER LANES ARE A HYPOTHESIS GENERATOR, NEVER A GATE AUTHORITY (the constitution). W4 prints counts; under 20
plans a cell is luck, under about 100 it is too few to judge, and a cell born on fewer than 20 distinct days does
not speak whatever its n. Nothing here is a verdict, and nothing reads this output but a person.
"""
from __future__ import annotations

import argparse
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

UTC = timezone.utc

# W1 — the bot side's table, verbatim (their note §4.1, W2 block of 24 Nov 19:44 UTC). TRUE hour in UTC, then
# open / high / low / close per broker name, in this order:
W1_NAMES = ("EURUSD", "XAUUSD", "USTEC", "NVDA.NAS-24", "BTCUSD")
W1_BARS = (
    ("2026-10-26 07:00", ((1.12159, 1.12167, 1.12035, 1.12051), (4006.45, 4011.44, 4003.43, 4009.78),
                          (28923.2, 28985.0, 28916.6, 28919.5), (211.22, 211.54, 211.17, 211.30),
                          (80000.97, 80124.44, 79828.99, 79912.52))),
    ("2026-10-27 13:00", ((1.11518, 1.11533, 1.11425, 1.11446), (4023.24, 4032.16, 4020.66, 4029.84),
                          (29439.3, 29527.3, 29364.9, 29415.5), (218.20, 218.46, 215.92, 216.16),
                          (80215.95, 80265.85, 79800.61, 79920.23))),
    ("2026-10-28 00:00", ((1.11266, 1.11321, 1.11243, 1.11253), (4062.72, 4070.91, 4059.44, 4062.01),
                          (29693.0, 29710.7, 29647.0, 29704.9), (218.13, 218.13, 217.33, 217.75),
                          (80793.48, 80801.05, 80577.98, 80638.96))),
    ("2026-10-29 13:00", ((1.11278, 1.11374, 1.11047, 1.11355), (4020.63, 4037.76, 4019.84, 4023.48),
                          (29509.9, 29555.1, 29256.7, 29396.6), (214.39, 215.20, 212.08, 213.04),
                          (79960.38, 80324.47, 79789.46, 80195.93))),
    ("2026-10-30 17:00", ((1.11576, 1.11598, 1.11504, 1.11516), (3896.41, 3896.88, 3879.43, 3883.62),
                          (28372.1, 28382.6, 28234.1, 28250.5), (203.85, 204.04, 202.40, 202.80),
                          (77245.32, 77392.69, 76980.43, 77068.25))),
)
W1_SEARCH_H = 6                    # how far either side of the true hour a bar is looked for

# W2 — VIX_Z6 as the terminal printed it (their note §4.3).
VIX_WINDOW = ("2026-11-12 16:00", "2026-11-13 21:00")
VIX_Z6_HIGH, VIX_Z6_HIGH_HOUR = 20.02, "2026-11-13 16:00"
VIX_HOUR, VIX_Z6_HOUR_HIGH = "2026-11-16 20:00", 21.57
VIX_TOL = 0.011
# stamps well before the roll, printed so the bot side can lay December's own bar beside ours before any re-send
VIX_PROBES = ("2026-08-03 14:00", "2026-09-01 14:00", "2026-10-01 14:00", "2026-11-03 15:00", "2026-11-10 15:00")

# W4
FILLED = ("TP1", "SL", "TIMEOUT")
LANE_SYMBOLS = ("GOLD", "US100", "SILVER")
BIAS_CLASSES = ("WITH", "AGAINST", "NEUTRAL", "NOT VALID")
GAP_WEEK = ("2026-10-25 00:00", "2026-11-02 00:00")      # the clock-change week: fine bars were an hour late in it
V3_FROM, V3_TO = "2026-11-22 00:00", "2026-11-25 00:00"
LUCK, JUDGE, DAYS_FLOOR = 20, 100, 20

FINE_TFS = ("1h", "15m", "5m")
TF_SECONDS = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400}


def _dt(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def _aware(ts):
    if ts is None:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def _same(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= 1e-7 * max(1.0, abs(a), abs(b))


def head(title: str) -> None:
    print(f"\n== {title}")


def line(text: str) -> None:
    print(f"  {text}")


def offsets_of(rows, true_ts: datetime, prices) -> list[int]:
    """Whole hours between the true hour and every stored 1h bar that holds these four prices. Empty when none."""
    out = []
    for ts, o, h, lo, c in rows:
        if _same(o, prices[0]) and _same(h, prices[1]) and _same(lo, prices[2]) and _same(c, prices[3]):
            out.append(round((_aware(ts) - true_ts).total_seconds() / 3600))
    return sorted(out)


def bias_class(decision: str, bias: str) -> str:
    """WITH / AGAINST for a bullish or bearish word; NEUTRAL when the platform SAID neutral; NOT VALID when the row
    carries no usable word (empty, stale, unknown). The last two are different facts and are never pooled here."""
    b = (bias or "").strip().lower()
    bull, bear = "bull" in b, "bear" in b
    if decision not in ("BUY", "SELL") or (bull and bear):
        return "NOT VALID"
    if bull or bear:
        return "WITH" if (decision == "BUY") == bull else "AGAINST"
    return "NEUTRAL" if b == "neutral" else "NOT VALID"


def evidence_word(n: int, days: int) -> str:
    if n == 0:
        return "none"
    if n < LUCK:
        return "luck"
    if days < DAYS_FLOOR:
        return f"under the {DAYS_FLOOR}-day floor"
    return "too few to judge" if n < JUDGE else "may be read"


def cell_text(plans: list) -> str:
    """`plans` is a list of (R, day ordinal). n, wins, mean R, distinct days and the Evidence word — never a verdict."""
    n = len(plans)
    if not n:
        return "n=0"
    wins = sum(1 for r, _ in plans if r > 0)
    days = len({d for _, d in plans})
    return f"n={n} wins={wins} mean={sum(r for r, _ in plans) / n:+.2f}R days={days} [{evidence_word(n, days)}]"


def whole_cent(value) -> bool:
    return value is not None and abs(value * 100 - round(value * 100)) < 1e-6


def wrong_side(direction: str, entry, sl) -> bool:
    if not entry or not sl:
        return False
    return sl >= entry if direction == "BUY" else sl <= entry if direction == "SELL" else False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the platform's counts beside the bot side's note of 24 Nov — read-only")
    ap.add_argument("--only", default="", help="comma-separated sections to print (W1 … W8); default all")
    args = ap.parse_args(argv)
    only = {s.strip().upper() for s in args.only.split(",") if s.strip()}

    import app as app_pkg
    from sqlalchemy import func

    from app.database import SessionLocal
    from app.models.trading import Candle, LaneObservation as L, MT5Account, Signal, Trade
    from app.routers.webhooks import canonical_symbol

    now = datetime.now(UTC)
    db = SessionLocal()
    print(f"REPLY WITNESS — version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC · read-only · "
          f"beside the bot side's note of 2026-11-24")
    try:
        if not only or "W1" in only:
            w1(db, Candle, canonical_symbol)
        if not only or "W2" in only:
            w2(db, Candle)
        if not only or "W3" in only:
            w3(db, Signal, Trade, MT5Account)
        if not only or "W4" in only:
            w4(db, L, func, now)
        if not only or "W5" in only:
            w5(db, Candle, func)
        if not only or "W6" in only:
            w6(db, canonical_symbol)
        if not only or "W7" in only:
            w7(db, Signal, now)
        if not only or "W8" in only:
            w8(db, now)
    finally:
        db.rollback()
        db.close()
    print(f"\nNothing was written. Paste everything above. (version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC)")
    return 0


def w1(db, Candle, canonical_symbol) -> None:
    head("W1 · the terminal's 25 one-hour bars, found here by their prices (true hour in UTC → the stamp we hold)")
    tally: dict = defaultdict(lambda: defaultdict(int))
    for true_text, per_name in W1_BARS:
        true_ts = _dt(true_text)
        for name, prices in zip(W1_NAMES, per_name):
            sym = canonical_symbol(name)
            rows = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                    .filter(Candle.symbol == sym, Candle.tf == "1h",
                            Candle.ts >= true_ts - timedelta(hours=W1_SEARCH_H),
                            Candle.ts <= true_ts + timedelta(hours=W1_SEARCH_H)).all())
            found = offsets_of(rows, true_ts, prices)
            if not rows:
                word = "NO 1h BAR STORED within six hours"
                tally[sym]["none stored"] += 1
            elif not found:
                word = f"NOT FOUND among {len(rows)} stored bars (prices differ — another feed, or the bar is absent)"
                tally[sym]["not found"] += 1
            else:
                word = " and ".join(f"{true_ts + timedelta(hours=k):%d %b %H:%M} ({k:+d} h)" if k else
                                    f"{true_ts:%d %b %H:%M} (ON TIME)" for k in found)
                for k in found:
                    tally[sym][f"{k:+d} h" if k else "on time"] += 1
            line(f"{sym:<7} true {true_text} · held at {word}")
    for sym, counts in tally.items():
        line(f"SUM {sym:<7} " + " · ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    line("READ: '+1 h' on every line is the bot side's claim confirmed bar by bar — this series is one hour LATE in "
         "that week. 'on time' beside '+1 h' means a right bar already sits next to the late one.")


def w2(db, Candle) -> None:
    head("W2 · VIX — which contract each timeframe holds (the terminal's VIX_Z6: 20.02 in the hour 13 Nov 16:00; "
         "21.57 in the hour 16 Nov 20:00)")
    lo, hi = _dt(VIX_WINDOW[0]), _dt(VIX_WINDOW[1])
    hour = _dt(VIX_HOUR)
    for tf in ("4h", "1h", "15m", "5m"):
        rows = (db.query(Candle.ts, Candle.high).filter(Candle.symbol == "VIX", Candle.tf == tf,
                                                        Candle.ts >= lo, Candle.ts < hi).all())
        if not rows:
            line(f"VIX {tf:<3} holds no bar between {VIX_WINDOW[0]} and {VIX_WINDOW[1]} UTC")
            continue
        top_ts, top = max(((_aware(t), h) for t, h in rows), key=lambda x: x[1])
        in_hour = [h for (h,) in db.query(Candle.high).filter(Candle.symbol == "VIX", Candle.tf == tf, Candle.ts >= hour,
                                                              Candle.ts < hour + timedelta(hours=1)).all()]
        # The bar that holds the high must CONTAIN December's hour — on 4h that is a bar opened up to four hours
        # before it. (The first run, 24 Nov, compared the hour's text and so called the 4h bar of 13 Nov 14:00,
        # high 20.02, "neither": it contains the hour 16:00. A fault of this tool's label, not of the data.)
        z6_hour = _dt(VIX_Z6_HIGH_HOUR)
        same_high = abs(top - VIX_Z6_HIGH) <= VIX_TOL and top_ts <= z6_hour < top_ts + timedelta(seconds=TF_SECONDS[tf])
        second = (f"{max(in_hour):.2f}" if in_hour else "no bar") if tf != "4h" else "not read on 4h"
        same_hour = bool(in_hour) and tf != "4h" and abs(max(in_hour) - VIX_Z6_HOUR_HIGH) <= VIX_TOL
        word = ("the first window is VIX_Z6's (the 16 Nov hour is not read on 4h)" if same_high and tf == "4h" else
                "BOTH numbers are VIX_Z6's" if same_high and same_hour else
                "the first window is VIX_Z6's, the 16 Nov hour is NOT" if same_high else
                "the 16 Nov hour is VIX_Z6's, the first window is NOT" if same_hour else
                "NEITHER number is VIX_Z6's — another contract, or another clock")
        line(f"VIX {tf:<3} {len(rows):>4} bars · highest high {top:.2f} in the bar of {top_ts:%d %b %H:%M} UTC · "
             f"hour 16 Nov 20:00 high {second} → {word}")
    line("bars well before the roll, for the bot side to lay VIX_Z6's own bar beside (open / high / low / close):")
    for text in VIX_PROBES:
        ts = _dt(text)
        parts = []
        for tf in ("1h", "15m"):
            r = (db.query(Candle.open, Candle.high, Candle.low, Candle.close)
                 .filter(Candle.symbol == "VIX", Candle.tf == tf, Candle.ts == ts).first())
            parts.append(f"{tf} " + (" / ".join(f"{v:.2f}" for v in r) if r else "no bar"))
        line(f"VIX {text} UTC · " + " · ".join(parts))


def w3(db, Signal, Trade, MT5Account) -> None:
    head("W3 · v7 stops on the wrong side of the entry, and GBPUSD by its stop (their journal: 1, and 6 of 6 on a whole cent)")
    sigs = (db.query(Signal.signal_id, Signal.symbol, Signal.direction, Signal.entry, Signal.sl, Signal.tp1,
                     Signal.status, Signal.created_at, Signal.raw_payload)
            .filter(Signal.system == "v7").order_by(Signal.created_at).all())
    by_system: dict = defaultdict(int)
    wrong = []
    for s in sigs:
        by_system[str((s.raw_payload or {}).get("system") or "(not stated)") if isinstance(s.raw_payload, dict) else "(not stated)"] += 1
        if wrong_side(s.direction, s.entry, s.sl):
            wrong.append(s)
    line(f"signals mirrored from v7, all time: {len(sigs)} · by the payload's own system word: "
         + (" · ".join(f"{k} {v}" for k, v in sorted(by_system.items())) or "none"))
    every = (db.query(Signal.system, Signal.direction, Signal.entry, Signal.sl).all())
    by_col: dict = defaultdict(lambda: [0, 0])
    for system, direction, entry, sl in every:
        by_col[system or "(empty)"][0] += 1
        by_col[system or "(empty)"][1] += 1 if wrong_side(direction, entry, sl) else 0
    line("every signal on record, by the system COLUMN (rows · stop on the wrong side): "
         + " · ".join(f"{k} {v[0]} · {v[1]}" for k, v in sorted(by_col.items())))
    line(f"of the v7 rows, stop on the WRONG side of the entry: {len(wrong)}")
    for s in wrong[:12]:
        line(f"   {s.signal_id} {s.direction} entry {s.entry} sl {s.sl} tp1 {s.tp1} · {s.status} · {str(s.created_at)[:19]}")
    gbp = [s for s in sigs if s.symbol == "GBPUSD" and s.sl]
    line(f"GBPUSD signals with a stop: {len(gbp)} · on a whole cent: {sum(1 for s in gbp if whole_cent(s.sl))}")
    for s in gbp[:40]:
        line(f"   {s.signal_id} {s.direction} entry {s.entry} sl {s.sl} · {s.status} · {str(s.created_at)[:19]}")

    per_sig: dict = defaultdict(lambda: [0, 0, 0, 0])      # with a stop, whole cent, closed with a stop, closed whole cent
    for s in sigs:
        if s.sl:
            cell = per_sig[s.symbol]
            cent, closed = whole_cent(s.sl), str(s.status or "").lower() == "closed"
            cell[0] += 1
            cell[1] += 1 if cent else 0
            cell[2] += 1 if closed else 0
            cell[3] += 1 if closed and cent else 0
    line("v7 signals by instrument — the stop AS SENT (their table: GBPUSD 6 of 6, SILVER 53 of 83, USDJPY 5 of 37, EURUSD 0 of 2):")
    for sym in sorted(per_sig, key=lambda k: -per_sig[k][0])[:16]:
        a, b, c, d = per_sig[sym]
        line(f"   {sym:<8} with a stop {a:>5} · on a whole cent {b:>5} | of them status closed {c:>5} · on a whole cent {d:>5}")

    from app.services.source_cards import V7_LOGIN

    ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login == V7_LOGIN).all()]
    trades = (db.query(Trade.ticket, Trade.symbol, Trade.direction, Trade.entry_price, Trade.sl, Trade.status, Trade.open_time)
              .filter(Trade.account_id.in_(ids)).order_by(Trade.open_time).all()) if ids else []
    seen, rows = set(), []
    for t in trades:                                   # one row per ticket; a ticket mirrored twice is one trade
        key = str(t.ticket or "").strip() or id(t)
        if key not in seen:
            seen.add(key)
            rows.append(t)
    line(f"trades on account {V7_LOGIN}, all time: {len(rows)} tickets ({len(trades)} rows) · with a stop: "
         f"{sum(1 for t in rows if t.sl)} · stop at or beyond the entry on its profit side: "
         f"{sum(1 for t in rows if wrong_side(t.direction, t.entry_price, t.sl))} (placed there OR moved there later — see NOTE)")
    per: dict = defaultdict(lambda: [0, 0])
    for t in rows:
        if t.sl:
            per[t.symbol][0] += 1
            per[t.symbol][1] += 1 if whole_cent(t.sl) else 0
    for sym in sorted(per, key=lambda k: -per[k][0]):
        line(f"   {sym:<8} trades with a stop {per[sym][0]:>4} · the broker's last stop on a whole cent {per[sym][1]:>4}")
    line("NOTE: a SIGNAL row carries what v7's mirror sent — by the bot side's reading of its code, the stop AS PLACED. "
         "A TRADE row carries what the reporter last read at the broker: a stop moved after the fill shows there as "
         "moved. So the count on signals is the count of placement faults; the count on trades is not.")


def w4(db, L, func, now: datetime) -> None:
    head("W4 · the platform's paper lane PLANS in v7's cells — side × the bias on the plan's first resolved bar")
    line("one plan = one entry level inside engine × structure × side × symbol; its FIRST resolved fill speaks "
         "(`lane-cells-v2`). Paper is a hypothesis generator, never a gate authority.")
    filled = (L.decision.in_(("BUY", "SELL")), L.outcome.in_(FILLED), L.outcome_r.isnot(None), L.symbol.in_(LANE_SYMBOLS),
              L.engine.notin_(("auto-v2", "scalp-v2", "session-v2", "swing-v2")))      # v2-lane rows have their own reading
    first = (db.query(L.engine, L.symbol, L.structure, L.decision, L.entry, func.min(L.bar_ts))
             .filter(*filled).group_by(L.engine, L.symbol, L.structure, L.decision, L.entry).all())
    want = defaultdict(set)                        # (engine, symbol) -> {first bar of each plan}
    for engine, symbol, _st, _d, _e, ts in first:
        want[(engine, symbol)].add(_aware(ts))
    plans = []                                     # (engine, symbol, side, bias class, R, born)
    for (engine, symbol), stamps in want.items():
        q = (db.query(L.bar_ts, L.decision, L.bias, L.outcome_r)
             .filter(L.engine == engine, L.symbol == symbol, *filled[:3]).yield_per(5000))
        for ts, decision, bias, r in q:
            if _aware(ts) in stamps:
                plans.append((engine, symbol, decision, bias_class(decision, bias), float(r), _aware(ts)))
    line(f"plans read: {len(plans)} on {', '.join(LANE_SYMBOLS)} · engines: "
         + (", ".join(sorted({p[0] for p in plans})) or "none"))
    gap_lo, gap_hi = _dt(GAP_WEEK[0]), _dt(GAP_WEEK[1])
    windows = (
        ("22–24 Nov (the days lane-live-v3 traded)", lambda t: _dt(V3_FROM) <= t < _dt(V3_TO)),
        ("last 30 days", lambda t: t >= now - timedelta(days=30)),
        ("last 30 days WITHOUT the clock-change week of 25 Oct – 1 Nov", lambda t: t >= now - timedelta(days=30) and not gap_lo <= t < gap_hi),
        ("all time", lambda t: True),
    )
    for title, inside in windows:
        print(f"\n  -- plans born in: {title}")
        cells: dict = defaultdict(list)
        for engine, symbol, side, cls, r, born in plans:
            if inside(born):
                day = born.date().toordinal()
                cells[(engine, symbol, side, cls)].append((r, day))
                cells[(engine, "ALL 3", side, cls)].append((r, day))
        if not cells:
            line("no plan was born in this window")
            continue
        keys = sorted({k[:3] for k in cells})
        for engine, symbol, side in keys:
            line(f"{engine:<10} {symbol:<6} {side:<4} " + " | ".join(
                f"{cls} {cell_text(cells.get((engine, symbol, side, cls), []))}" for cls in BIAS_CLASSES))
    line("READ: WITH and AGAINST are a bullish or bearish word the platform held as valid; NEUTRAL is the platform "
         "SAYING neutral; NOT VALID is no usable word on the row. v7's `UNKNOWN` is the last two together.")


def w5(db, Candle, func) -> None:
    head("W5 · what this platform holds on 1h, 15m and 5m — the depth a re-send should reach, and no deeper")
    rows = (db.query(Candle.symbol, Candle.tf, func.count(Candle.id), func.min(Candle.ts), func.max(Candle.ts))
            .filter(Candle.tf.in_(FINE_TFS)).group_by(Candle.symbol, Candle.tf).all())
    table: dict = defaultdict(dict)
    for sym, tf, n, lo, hi in rows:
        table[sym][tf] = (int(n), _aware(lo), _aware(hi))
    for sym in sorted(table):
        line(f"{sym:<8} " + " | ".join(
            (f"{tf} {table[sym][tf][0]:>6} from {table[sym][tf][1]:%Y-%m-%d %H:%M} to {table[sym][tf][2]:%Y-%m-%d %H:%M}"
             if tf in table[sym] else f"{tf} none") for tf in FINE_TFS))
    line(f"{len(table)} instruments · stamps are the ones STORED (UTC as this platform holds them, late weeks included)")


# ── the sections added the same night (5.229) ───────────────────────────

W6_BROKER_NAMES = ("BTCUSD", "ETHUSD", "LTCUSD", "XRPUSD", "USDJPY", "EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDCAD",
                   "USDCHF", "XAGUSD", "XAUUSD", "USTEC")       # the bot side's eleven, then the three it has witnessed
W7_DAYS = 30
W7_POSTS = 14
RISK_TOL = 0.02                                    # the payload's `risk` and |entry − sl| within 2 % are the same number


def stop_history(posts: list[dict]) -> dict:
    """What a signal's own posts say about its stop. `posts` are the payloads received for one signal_id, oldest
    first. distinct = the different stops it was posted with, in order of first appearance."""
    seen = []
    for p in posts:
        sl = p.get("sl")
        try:
            sl = float(sl)
        except (TypeError, ValueError):
            continue
        if not any(_same(sl, x) for x in seen):
            seen.append(sl)
    word = ("no post of it is on record" if not posts else
            "no post carried a stop" if not seen else
            "ONE stop on every post — the stop as it was first sent" if len(seen) == 1 else
            f"{len(seen)} different stops across its posts — it was MOVED after the first")
    return {"posts": len(posts), "distinct": seen, "word": word}


def risk_word(entry, sl, risk) -> str:
    """The sender's own `risk` (the plan's stop distance) beside the distance this row shows."""
    try:
        shown, said = abs(float(entry) - float(sl)), float(risk)
    except (TypeError, ValueError):
        return "the payload states no risk"
    if said <= 0:
        return "the payload states no risk"
    if abs(shown - said) <= RISK_TOL * max(said, shown):
        return f"payload risk {said:g} = |entry − sl| {shown:g}: this IS the plan's own stop distance"
    return f"payload risk {said:g} ≠ |entry − sl| {shown:g}: the stop on this row is NOT the plan's original"


def w6(db, canonical_symbol) -> None:
    head("W6 · the broker's contract as `instrument_specs` holds it (the reporter's heartbeat writes it; nothing is typed)")
    from app.models.trading import InstrumentSpec

    rows = db.query(InstrumentSpec).order_by(InstrumentSpec.symbol, InstrumentSpec.server).all()
    by_symbol: dict = defaultdict(list)
    for r in rows:
        by_symbol[r.symbol].append(r)
    line(f"rows in the table: {len(rows)} · symbols: {len(by_symbol)} · servers: "
         + (", ".join(sorted({r.server or '(not stated)' for r in rows})) or "none"))
    for name in W6_BROKER_NAMES:
        sym = canonical_symbol(name)
        got = by_symbol.get(sym, [])
        if not got:
            line(f"{name:<7} ({sym}) NO ROW — never witnessed here; it is not sized on this platform")
            continue
        for r in got:
            line(f"{name:<7} ({sym}) contract {r.contract_size:g} · digits {r.digits} · lot min {r.volume_min} step "
                 f"{r.volume_step} · profit currency {r.quote_ccy or '?'} · as the terminal names it "
                 f"{r.broker_symbol or '?'} · server {r.server or '?'} · witnessed {str(_aware(r.witnessed_at))[:16]} "
                 f"by {r.source or '?'}")
    line("READ: contract size is units per lot. Money per 1.00 of price per lot = contract size × the profit "
         "currency's worth in the account's currency — this table holds no tick value, and says so.")


def w7(db, Signal, now: datetime) -> None:
    head(f"W7 · signals of the last {W7_DAYS} days with the stop on the wrong side of the entry — what the sender's own rows say")
    from app.models.platform import WebhookLog

    since = now - timedelta(days=W7_DAYS)
    rows = (db.query(Signal).filter(Signal.created_at >= since, Signal.direction.in_(("BUY", "SELL")),
                                    Signal.entry.isnot(None), Signal.sl.isnot(None)).order_by(Signal.created_at).all())
    wrong = [r for r in rows if wrong_side(r.direction, r.entry, r.sl)]
    by_sys: dict = defaultdict(lambda: [0, 0])
    for r in rows:
        by_sys[r.system or "(empty)"][0] += 1
    for r in wrong:
        by_sys[r.system or "(empty)"][1] += 1
    line("by system (signals with an entry and a stop · of them on the wrong side): "
         + " · ".join(f"{k} {v[0]} · {v[1]}" for k, v in sorted(by_sys.items())))
    if not wrong:
        line("none on the wrong side")
        return
    for r in wrong[:10]:
        p = r.raw_payload if isinstance(r.raw_payload, dict) else {}
        print(f"\n  {r.signal_id} · system {r.system} · {r.direction} entry {r.entry} sl {r.sl} tp1 {r.tp1} tp2 {r.tp2}")
        line(f"   stored {str(_aware(r.created_at))[:19]} UTC · status {r.status or '-'} · outcome {r.outcome or '-'} · "
             f"grade {r.grade or '-'} · tf {r.tf or '-'}")
        line("   the payload's own words: " + " · ".join(
            f"{k} {str(p.get(k))[:40]}" for k in ("event", "plan_status", "plan_kind", "status", "outcome", "risk", "rr",
                                                  "level", "level2", "price", "ticket", "lot", "ea_version", "account_mode")
            if p.get(k) not in (None, "")) or "   the payload's own words: none of the known keys")
        line("   " + risk_word(r.entry, r.sl, p.get("risk")))
        lo = _aware(r.created_at) - timedelta(hours=2)
        logs = (db.query(WebhookLog.payload, WebhookLog.created_at)
                .filter(WebhookLog.endpoint == "/webhooks/brain/signal", WebhookLog.created_at >= lo,
                        WebhookLog.created_at <= lo + timedelta(days=4)).order_by(WebhookLog.created_at).all())
        posts = [(pl, at) for pl, at in logs if isinstance(pl, dict) and str(pl.get("signal_id") or "") in
                 (r.signal_id, r.signal_id.split(":", 1)[-1])]
        hist = stop_history([pl for pl, _ in posts])
        line(f"   posts of this signal on record: {hist['posts']} · {hist['word']}"
             + (f" · stops in order: {', '.join(f'{x:g}' for x in hist['distinct'])}" if hist["distinct"] else ""))
        for pl, at in posts[:W7_POSTS]:
            line(f"      {str(_aware(at))[11:19]} · event {pl.get('event') or '-'} · status {pl.get('status') or '-'} · "
                 f"plan_status {str(pl.get('plan_status') or '-')[:28]} · entry {pl.get('entry')} sl {pl.get('sl')} "
                 f"tp1 {pl.get('tp1')}")
    line("READ: a stop that is the same on every post was SENT that way; a stop that changes between posts was moved "
         "by its sender. Only the first is a placement fault. Neither is decided by the shape of the row.")


def w8(db, now: datetime) -> None:
    head("W8 · what the reaction recorder still measures on every sweep (it measures here and DISCARDS — nothing is added)")
    import time

    try:
        from app.models.trading import EconomicEvent, EventReaction
        from app.services import reaction as rx

        rx._legs_that_could_change, rx._macro_bar_times, rx._has_bar_near     # noqa: B018 — 5.228 or newer
    except (ImportError, AttributeError):
        line("this image is older than 5.228: the recorder still measures every pair, and there is nothing to split")
        return
    lookback = 30
    events = (db.query(EconomicEvent).filter(EconomicEvent.event_time <= now,
                                             EconomicEvent.event_time >= now - timedelta(days=lookback))
              .order_by(EconomicEvent.event_time.asc()).all())
    times = rx._macro_bar_times(db, now - timedelta(days=lookback, minutes=rx.LEG_WINDOW_BEFORE_MIN),
                                now + timedelta(minutes=rx.LEG_WINDOW_AFTER_MIN))
    line(f"events in {lookback} days: {len(events)} · macro bars read once: "
         + " · ".join(f"{k} {len(v)}" for k, v in times.items()))
    groups: dict = defaultdict(lambda: [0, 0.0])            # reason -> [pairs, seconds]
    skipped = pairs = 0
    assets_no_tf: dict = defaultdict(int)
    t_all = time.monotonic()
    for ev in events:
        for asset in (ev.affected_symbols or []):
            if asset in rx.NOT_AN_ASSET:
                continue
            pairs += 1
            stored = (db.query(EventReaction).filter_by(event_id=ev.id, asset=asset, ruleset=rx.RULESET)
                      .order_by(EventReaction.created_at.desc()).first())
            when = _aware(ev.event_time)
            if stored is not None and not any(rx._has_bar_near(times.get(sym, []), when)
                                              for sym in rx._legs_that_could_change(stored)):
                skipped += 1
                continue
            t0 = time.monotonic()
            row = rx.measure_event(db, ev, asset, now=now)          # built in memory, never added to the session
            took = time.monotonic() - t0
            if stored is not None:
                reason = ("a stored row whose missing leg HAS bars near the event — measured, "
                          + ("and it WOULD be superseded" if row is not None and rx._upgraded_legs(stored, row)
                             else "and nothing gained (the bars do not cover the leg)"))
            elif row is not None:
                reason = "never recorded and measurable NOW — the next sweep writes it"
            elif rx._finest_tf(db, asset) is None:
                reason = "never recorded: the asset has no 5m or 15m candles at all"
                assets_no_tf[asset] += 1
            elif now < when + timedelta(minutes=max(h[2] for h in rx.HORIZONS_BY_TF.values()) + rx.SETTLE_MIN):
                reason = "never recorded: the event's window has not closed yet"
            else:
                reason = "never recorded: the asset has candles, but no bar under this event"
            groups[reason][0] += 1
            groups[reason][1] += took
    line(f"pairs (event × asset): {pairs} · skipped without measuring: {skipped} · measured: {pairs - skipped} · "
         f"this pass took {time.monotonic() - t_all:.1f} s here")
    for reason, (n, secs) in sorted(groups.items(), key=lambda kv: -kv[1][1]):
        line(f"   {n:>5} pairs · {secs:>6.1f} s · {reason}")
    if assets_no_tf:
        line("   assets named by events that hold no fine candles: "
             + ", ".join(f"{a} ({n})" for a, n in sorted(assets_no_tf.items(), key=lambda kv: -kv[1])[:20]))
    db.expunge_all()
    line("READ: every group but 'skipped' is asked again on every sweep. A group that can never produce a row — an "
         "asset with no candles — is the next thing to stop asking, and it needs its own proof that no row changes.")


if __name__ == "__main__":
    raise SystemExit(main())
