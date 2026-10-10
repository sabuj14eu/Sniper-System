"""🚪 EXIT REPLAY C — regime-flip close + time stop, counterfactual, per route
(v5.119, exit-replay-v1).

WHY. Shyam asked for better trade management, pointing at the NRTR metal
EA, whose exits are: close when the regime flips against the position, and
close after a time stop if neither stop nor target was hit. v7 today does a
partial at +1R and a break-even move, nothing else. Changing v7's exits by
hand would break the Evidence Law on both sides, so this module does what
the ladder-versus-trail replay (v4.89) already does for runners: it replays
the SAME closed broker trades bar by bar and prints what variant C WOULD
have done beside what actually happened. Counterfactual. A replayed exit is
not an exit, and this page refuses to call C "better".

THE RULE (versioned, frozen as exit-replay-v1 — a different rule is a new
version, never an edit):
  regime  NRTR on CLOSED bars of the trade's own timeframe (15m by default):
          ATR(14) × 2.0 trailing-reverse, the EA's parameters moved from M5
          to v7's 15m because that is the bar v7 decides on and the bar the
          platform's candle store carries for every symbol. Exit at the CLOSE
          of the first bar after entry whose regime is against the position.
  time    3 closed bars after the entry bar (45 min, the EA's 45 × M1) with
          neither SL nor TP1 touched → exit at that bar's close.
  levels  SL and TP1 are the trade's own. Touched intrabar, checked before
          the close rules. Both touched in ONE bar → AMBIGUOUS: the stored
          bars cannot say which came first (CANNOT SEPARATE), counted apart,
          never summed.
  actual  R from the broker's own exit price; a trade without one is
          skipped and the skip is counted.

POPULATIONS. Every trade is cut by ARM (the signal's system: v18 council
arm, v7, or UNATTRIBUTED) and, for v7, by ROUTE (route-v1, the traded
decision row's word, UNKNOWN when absent), then by symbol inside the cell.
A cell under n=20 decides nothing and says so. v7's own journal
(learning/trades.jsonl) is the second population: the same rule must be
run there before any exit changes (ASK-ROUTE-3 in the contract).

NOTHING HERE TRADES OR MANAGES. No bot flag, no order, no stop is touched.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, DecisionEvent, Signal, Trade
from app.models.user import utcnow
from app.services import routes as R
from app.services.market_time import aware

RULE = "exit-replay-v1"
ATR_PERIOD, NRTR_K = 14, 2.0
TIME_STOP_BARS = 3
WARMUP_BARS = 40
TF_MINUTES = {"5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240}
FLOOR = 20
AMBIGUOUS = "AMBIGUOUS"
LAW = ("counterfactual: a replayed exit is not an exit; numbers per arm, route and symbol, "
       "never pooled; a cell under n=20 decides nothing; v7's own journal is the second "
       "population and both must agree before any exit rule moves — this page names no winner"
       " and ranks nothing")


# ── the regime ───────────────────────────────────────────────────────

def nrtr_regimes(bars: list, period: int = ATR_PERIOD, k: float = NRTR_K) -> list[int]:
    """+1 / -1 regime after each bar's close, 0 while ATR is warming up.
    bars: (ts, high, low, close) tuples, oldest first. Pure."""
    out, trs = [], []
    prev_close = None
    direction, level = 0, None
    for _, h, l, c in bars:
        tr = (h - l) if prev_close is None else max(h - l, abs(h - prev_close), abs(l - prev_close))
        trs.append(tr)
        prev_close = c
        if len(trs) < period:
            out.append(0)
            continue
        atr = sum(trs[-period:]) / period
        if direction == 0:
            direction, level = 1, c - k * atr
        elif direction > 0:
            if c < level:
                direction, level = -1, c + k * atr
            else:
                level = max(level, c - k * atr)
        else:
            if c > level:
                direction, level = 1, c - k * atr
            else:
                level = min(level, c + k * atr)
        out.append(direction)
    return out


# ── the populations ──────────────────────────────────────────────────

def _arm_and_route(db: Session, trades: list[Trade]) -> dict:
    sig_ids = [t.signal_id for t in trades if t.signal_id]
    sigs = {s.id: s for s in db.query(Signal).filter(Signal.id.in_(sig_ids)).all()} if sig_ids else {}
    route_by_sid: dict[str, str] = {}
    for e in (db.query(DecisionEvent.signal_ref, DecisionEvent.status, DecisionEvent.raw_payload)
              .filter(DecisionEvent.system == "v7").all()):
        r = R.route_of(e.raw_payload)
        for sp in R.spellings(e.signal_ref):
            if e.status in R.TRADED or sp not in route_by_sid:
                route_by_sid[sp] = r
    out = {}
    for t in trades:
        s = sigs.get(t.signal_id) if t.signal_id else None
        if s is None:
            out[t.id] = ("UNATTRIBUTED", "")
            continue
        arm = s.system or "?"
        if arm == "v7":
            route = next((route_by_sid[sp] for sp in R.spellings(s.signal_id) if sp in route_by_sid),
                         R.UNKNOWN)
            out[t.id] = (arm, route)
        else:
            out[t.id] = (arm, "")
    return out


# ── one trade ────────────────────────────────────────────────────────

def entry_levels(t: Trade, sig: Signal | None) -> tuple:
    """(sl, tp1, source). The broker row's own stop and target when the
    reporter sent them; else the DECISION row the trade is attributed to —
    the executor's placed levels (exec_sl / exec_tp, append-only since
    15 Sep) first, then the signal's printed levels. The decision row holds
    the ENTRY stop, which never moves; the broker row may hold a stop that
    was moved later, which is the wrong stop to replay. Never symbol or
    direction; never a guess."""
    if t.sl and t.tp:
        return float(t.sl), float(t.tp), "broker_row"
    if sig is None:
        return None, None, ""
    rp = sig.raw_payload or {}

    def num(v):
        try:
            return float(v) if v not in (None, "", 0, "0") else None
        except (TypeError, ValueError):
            return None

    sl = num(rp.get("exec_sl")) or num(rp.get("sl")) or (float(sig.sl) if sig.sl else None)
    tp = num(rp.get("exec_tp")) or num(rp.get("tp1")) or num(rp.get("tp")) or (float(sig.tp1) if sig.tp1 else None)
    if sl and tp:
        return sl, tp, ("decision_exec" if num(rp.get("exec_sl")) else "decision_print")
    return None, None, ""


def replay_trade(t: Trade, bars: list, tf_min: int, sl=None, tp1=None) -> dict | None:
    """bars: (ts, high, low, close) oldest first, including WARMUP before
    the entry. sl / tp1 default to the broker row's. Returns the row, a
    {"skip": reason} dict, or None with no levels / exit price."""
    entry = t.entry_price
    sl = sl if sl is not None else t.sl
    tp1 = tp1 if tp1 is not None else t.tp
    if not entry or not sl or not tp1 or t.exit_price in (None, 0):
        return None
    risk = abs(entry - sl)
    if not risk:
        return None
    buy = (t.direction or "").upper() == "BUY"

    def r_of(px):
        return round(((px - entry) if buy else (entry - px)) / risk, 2)

    opened = aware(t.open_time)
    first = next((i for i, b in enumerate(bars) if aware(b[0]) + timedelta(minutes=tf_min) > opened), None)
    if first is None or first < ATR_PERIOD:
        return {"skip": "no_warmup"}
    # v5.121 — a trade whose entry is not on the bars' price scale (the seed's
    # demo rows: BTC at 1007 against bars at 65 000) is not this market's
    # trade; replaying it would be a number about nothing
    ref = bars[first][3]
    if not ref or not (0.5 * ref <= entry <= 2.0 * ref):
        return {"skip": "price_scale_mismatch"}
    regimes = nrtr_regimes(bars)
    side = 1 if buy else -1
    end = aware(t.close_time) if t.close_time else None
    exit_px, why, held = None, None, 0
    for i in range(first, len(bars)):
        ts, h, l, c = bars[i]
        bar_close_at = aware(ts) + timedelta(minutes=tf_min)
        if end is not None and aware(ts) > end:
            break
        held += 1
        sl_hit = (l <= sl) if buy else (h >= sl)
        tp_hit = (h >= tp1) if buy else (l <= tp1)
        if sl_hit and tp_hit:
            exit_px, why = None, AMBIGUOUS
            break
        if sl_hit:
            exit_px, why = sl, "SL"
            break
        if tp_hit:
            exit_px, why = tp1, "TP1"
            break
        reg = regimes[i]
        if reg != 0 and reg != side and i > first:
            exit_px, why = c, "REGIME_FLIP"
            break
        if held > TIME_STOP_BARS:
            exit_px, why = c, "TIME_STOP"
            break
    if why is None:
        exit_px, why = t.exit_price, "TRADE_CLOSED"      # the bars ran out before any rule fired
    actual_r = r_of(t.exit_price)
    row = {"ticket": t.ticket or str(t.id), "symbol": t.symbol, "direction": t.direction,
           "opened": opened, "actual_r": actual_r, "replay_why": why, "bars_replayed": held,
           "regime_at_entry": regimes[first] if first < len(regimes) else 0}
    if why == AMBIGUOUS:
        row.update({"replay_r": None, "delta_r": None})
    else:
        rr = r_of(exit_px)
        row.update({"replay_r": rr, "replay_exit": exit_px, "delta_r": round(rr - actual_r, 2)})
    return row


# ── the report ───────────────────────────────────────────────────────

def report(db: Session, days: int = 60, tf: str = "15m", now: datetime | None = None) -> dict:
    now = now or utcnow()
    tf_min = TF_MINUTES.get(tf, 15)
    since = now - timedelta(days=days)
    trades = (db.query(Trade)
              .filter(Trade.status == "closed", Trade.open_time >= since)
              .order_by(Trade.open_time.asc()).all())
    tags = _arm_and_route(db, trades)
    sig_ids = [t.signal_id for t in trades if t.signal_id]
    sigs = {s.id: s for s in db.query(Signal).filter(Signal.id.in_(sig_ids)).all()} if sig_ids else {}
    rows, skipped, level_sources = [], Counter(), Counter()
    for t in trades:
        sl, tp1, src = entry_levels(t, sigs.get(t.signal_id) if t.signal_id else None)
        if not sl or not tp1:
            skipped["no_sl_tp_on_row_or_decision"] += 1
            continue
        if t.exit_price in (None, 0):
            skipped["no_exit_price"] += 1
            continue
        start = aware(t.open_time) - timedelta(minutes=tf_min * WARMUP_BARS)
        stop = (aware(t.close_time) if t.close_time else now) + timedelta(minutes=tf_min)
        bars = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
                .filter(Candle.symbol == t.symbol, Candle.tf == tf,
                        Candle.ts >= start, Candle.ts <= stop)
                .order_by(Candle.ts.asc()).all())
        if len(bars) < ATR_PERIOD + 2:
            skipped["no_bars"] += 1
            continue
        row = replay_trade(t, bars, tf_min, sl=sl, tp1=tp1)
        if row is None:
            skipped["no_levels_or_exit"] += 1
            continue
        if "skip" in row:
            skipped[row["skip"]] += 1
            continue
        arm, route = tags[t.id]
        row.update({"arm": arm, "route": route, "levels_from": src, "sl": sl, "tp1": tp1})
        level_sources[src] += 1
        rows.append(row)

    def cell_of(key, items):
        clean = [r for r in items if r["replay_why"] != AMBIGUOUS]
        amb = len(items) - len(clean)
        n = len(clean)
        act = round(sum(r["actual_r"] for r in clean), 2)
        rep = round(sum(r["replay_r"] for r in clean), 2)
        whys = Counter(r["replay_why"] for r in items)
        return {"key": key, "n": n, "ambiguous": amb,
                "actual_r": act, "replay_r": rep, "delta_r": round(rep - act, 2),
                "actual_wins": sum(1 for r in clean if r["actual_r"] > 0),
                "replay_wins": sum(1 for r in clean if r["replay_r"] > 0),
                "exits": dict(whys),
                "verdict": (f"n={n} — under the Evidence Law floor ({FLOOR}); this cell decides nothing"
                            if n < FLOOR else
                            "numbers only: v7's own journal must show the same sign before any exit rule moves")}

    cells = []
    for key in sorted({(r["arm"], r["route"]) for r in rows}):
        items = [r for r in rows if (r["arm"], r["route"]) == key]
        c = cell_of(key, items)
        c["arm"], c["route"] = key
        c["by_symbol"] = [cell_of(sym, [r for r in items if r["symbol"] == sym])
                          for sym in sorted({r["symbol"] for r in items})]
        cells.append(c)
    return {"rule": RULE, "days": days, "tf": tf, "params": {"atr": ATR_PERIOD, "k": NRTR_K,
                                                              "time_stop_bars": TIME_STOP_BARS},
            "n_trades": len(trades), "n_replayed": len(rows), "skipped": dict(skipped),
            "levels_from": dict(level_sources),
            "cells": cells, "rows": rows[-40:], "floor": FLOOR, "law": LAW,
            "note": ("variant C = close at the first closed bar whose NRTR(14, 2.0) regime is against the "
                     f"position, else after {TIME_STOP_BARS} bars with neither SL nor TP1 touched; A = what "
                     "the broker actually did; both in R of the trade's own stop; AMBIGUOUS bars (SL and TP1 "
                     "in one bar) are counted apart and never summed")}


def as_text(rep: dict) -> str:
    lines = [f"EXIT REPLAY C · {rep['rule']} · last {rep['days']}d · tf {rep['tf']} · "
             f"replayed {rep['n_replayed']} of {rep['n_trades']} closed trades · skipped {rep['skipped']} · "
             f"levels from {rep.get('levels_from', {})}",
             rep["note"], ""]
    for c in rep["cells"]:
        lines.append(f"[{c['arm']}{(' / ' + c['route']) if c['route'] else ''}] n={c['n']} ambiguous={c['ambiguous']} · "
                     f"A actual {c['actual_r']:+.2f}R (wins {c['actual_wins']}) · C replay {c['replay_r']:+.2f}R "
                     f"(wins {c['replay_wins']}) · delta {c['delta_r']:+.2f}R · exits {c['exits']}")
        lines.append(f"    verdict: {c['verdict']}")
        for s in c["by_symbol"]:
            lines.append(f"    {s['key']}: n={s['n']} A {s['actual_r']:+.2f}R · C {s['replay_r']:+.2f}R · "
                         f"delta {s['delta_r']:+.2f}R · {s['exits']}")
    if not rep["cells"]:
        lines.append("no closed trade with levels, an exit price and 15m bars in the window — nothing replayed")
    lines += ["", rep["law"]]
    return "\n".join(lines)
