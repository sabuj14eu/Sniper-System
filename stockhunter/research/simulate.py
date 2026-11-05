"""A PURE replay of the production lifecycle (`stockhunter.signals.advance`) over closed bars.

Why a second copy exists when plan §9 says "no second implementation": `advance` writes events and
mutates the signal row; research must never touch a record. So this module re-states the same rules
without a database, and `tests/test_stock_hunter_5186.py` holds the equivalence test: on the 5.175
lifecycle fixtures this simulator and `advance` must agree on entry, fill, exit kind and R. If the
production rule ever changes, that test is what breaks — and the research copy is updated with it.

Research additions, kept apart from the production arithmetic:
- `gross_r` is FILL-based (exit price − fill, in R), so an entry gap costs what it cost; the ledger's
  own arithmetic (`gross_r_ledger`: SL = −1 R, TP2 = +RR, MTM from the entry) is kept beside it for
  the equivalence check;
- the post-entry invalidation buffer is a parameter (E1); the pre-entry one stays at production 0.1 R;
- MFE / MAE from the fill.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stockhunter.clock import aware

PRE_ENTRY_BUFFER_R = 0.1     # production, fixed


@dataclass
class Plan:
    direction: str            # BUY | SELL
    order_kind: str           # STOP | LIMIT
    entry: float
    sl: float
    tp1: float
    tp2: float
    r_value: float
    trigger_level: float
    expires_at: datetime | None = None


@dataclass
class SimResult:
    entered: bool = False
    fill: float | None = None
    triggered_ts: datetime | None = None
    gap: bool = False
    exit_kind: str = "WAITING"   # WAITING | UNFILLED_EXPIRED | UNFILLED_INVALIDATED | OPEN | AMBIGUOUS | SL | TP2 | INVALIDATED_MTM | EXPIRED_MTM
    exit_ts: datetime | None = None
    exit_price: float | None = None
    gross_r: float | None = None          # fill-based
    gross_r_ledger: float | None = None   # production arithmetic
    tp1_reached: bool = False
    mfe_r: float | None = None
    mae_r: float | None = None
    bars_after_entry: int = 0

    @property
    def resolved(self) -> bool:
        return self.exit_kind in ("SL", "TP2", "INVALIDATED_MTM", "EXPIRED_MTM")


def crossed(p: Plan, b) -> bool:
    if p.order_kind == "LIMIT":
        return (b.low <= p.entry) if p.direction == "BUY" else (b.high >= p.entry)
    return (b.high >= p.entry) if p.direction == "BUY" else (b.low <= p.entry)


def gap_fill(p: Plan, b) -> tuple[float, bool]:
    if p.order_kind == "LIMIT":
        if p.direction == "BUY" and b.open < p.entry:
            return b.open, True
        if p.direction == "SELL" and b.open > p.entry:
            return b.open, True
        return p.entry, False
    if p.direction == "BUY" and b.open > p.entry:
        return b.open, True
    if p.direction == "SELL" and b.open < p.entry:
        return b.open, True
    return p.entry, False


def simulate(p: Plan, bars: list, session_over: bool, buffer_r: float | None = 0.1) -> SimResult:
    """`bars`: closed regular-session bars from the qualifying bar's end onward (what the scanner hands
    `advance`). `buffer_r=None` disables the post-entry invalidation (E1_NO_INVALIDATION)."""
    res = SimResult()
    sign = 1 if p.direction == "BUY" else -1
    r = p.r_value or 0.0

    def r_of(price: float, base: float) -> float | None:
        return round(sign * (price - base) / r, 3) if r else None

    # ── waiting for the entry ──
    idx = None
    for i, b in enumerate(bars):
        if p.expires_at is not None and aware(b.ts) >= aware(p.expires_at):
            res.exit_kind, res.exit_ts = "UNFILLED_EXPIRED", aware(b.ts)
            return res
        if crossed(p, b):
            fill, gap = gap_fill(p, b)
            res.entered, res.fill, res.gap, res.triggered_ts = True, fill, gap, aware(b.ts)
            hit_sl = (b.low <= p.sl) if sign > 0 else (b.high >= p.sl)
            if hit_sl:
                res.exit_kind, res.exit_ts = "AMBIGUOUS", aware(b.ts)
                return res
            idx = i
            break
        back = (b.close < p.trigger_level - PRE_ENTRY_BUFFER_R * r) if sign > 0 else (b.close > p.trigger_level + PRE_ENTRY_BUFFER_R * r)
        if back:
            res.exit_kind, res.exit_ts = "UNFILLED_INVALIDATED", aware(b.ts)
            return res
    if idx is None:
        if session_over:
            res.exit_kind = "UNFILLED_EXPIRED"
            res.exit_ts = aware(bars[-1].ts) if bars else None
        return res

    # ── entered: judge from the bars AFTER the trigger bar; the stop first inside a bar ──
    fill = res.fill
    after = bars[idx + 1:]
    res.bars_after_entry = len(after)
    buf = (buffer_r or 0.0) * r
    for b in after:
        adverse = r_of(b.low if sign > 0 else b.high, fill)
        favour = r_of(b.high if sign > 0 else b.low, fill)
        if adverse is not None:
            res.mae_r = adverse if res.mae_r is None else min(res.mae_r, adverse)
        if favour is not None:
            res.mfe_r = favour if res.mfe_r is None else max(res.mfe_r, favour)
        hit_sl = (b.low <= p.sl) if sign > 0 else (b.high >= p.sl)
        hit_tp2 = (b.high >= p.tp2) if sign > 0 else (b.low <= p.tp2)
        hit_tp1 = (b.high >= p.tp1) if sign > 0 else (b.low <= p.tp1)
        if hit_sl and (hit_tp2 or (hit_tp1 and not res.tp1_reached)):
            res.exit_kind, res.exit_ts = "AMBIGUOUS", aware(b.ts)
            return res
        if hit_sl:
            res.exit_kind, res.exit_ts, res.exit_price = "SL", aware(b.ts), p.sl
            res.gross_r, res.gross_r_ledger = r_of(p.sl, fill), -1.0
            return res
        if hit_tp2:
            res.exit_kind, res.exit_ts, res.exit_price = "TP2", aware(b.ts), p.tp2
            res.gross_r = r_of(p.tp2, fill)
            res.gross_r_ledger = round(abs(p.tp2 - p.entry) / r, 3) if r else None
            return res
        if hit_tp1 and not res.tp1_reached:
            res.tp1_reached = True
        if buffer_r is not None and not res.tp1_reached:
            back_through = (b.close < p.trigger_level - buf) if sign > 0 else (b.close > p.trigger_level + buf)
            if back_through:
                res.exit_kind, res.exit_ts, res.exit_price = "INVALIDATED_MTM", aware(b.ts), b.close
                res.gross_r, res.gross_r_ledger = r_of(b.close, fill), r_of(b.close, p.entry)
                return res
    if session_over:
        last = after[-1] if after else bars[idx]
        res.exit_kind, res.exit_ts, res.exit_price = "EXPIRED_MTM", aware(last.ts), last.close
        res.gross_r, res.gross_r_ledger = r_of(last.close, fill), r_of(last.close, p.entry)
        return res
    res.exit_kind = "OPEN"
    return res
