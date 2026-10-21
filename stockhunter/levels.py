"""Entry / SL / TP from the trigger and structure the family found, the
DAILY ATR, and the current price. Computed, never typed; rounded to the
tick at the end; every level records the bars it came from.

Units are the daily ATR (ATR14 of daily bars), not the 5-minute one: on
a feed delayed 15 minutes the 5m ATR is noise-sized, and a chase guard
or a stop measured in it would refuse every real move and be hit by
every wobble. The level thresholds in config/stock_hunter.yaml are in
daily-ATR fractions and are UNTESTED like everything else there.

Statuses: OK · MISSED (the delayed price has already run past the chase
guard — a setup the feed's delay makes unreachable is not a setup) ·
REJECTED (ATR unavailable, RR below the floor). A stop wider than the
ceiling is CAPPED at the ceiling and the row says the structure is not
protected; a stop tighter than the floor is widened to the floor.
"""
from __future__ import annotations

from dataclasses import dataclass, field

TICK = 0.01


def tick(x: float) -> float:
    return round(round(x / TICK) * TICK, 2)


@dataclass
class Levels:
    status: str                  # OK | MISSED | REJECTED
    reason: str = ""
    entry: float | None = None
    sl: float | None = None
    tp1: float | None = None
    tp2: float | None = None
    rr: float | None = None
    r: float | None = None
    notes: list = field(default_factory=list)
    order_type: str = "STOP"          # STOP (breakout families) | LIMIT (pullback at the retest, 5.182)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def compute_limit(direction: str, level: float | None, price: float | None, atr_1d: float | None, atr_5m: float | None,
                  lcfg: dict) -> Levels:
    """5.182 — a LIMIT order at the retest of a broken level: entry a hair beyond the level on the market's side, stop
    beyond the level (in 5m ATR, bounded in daily ATR), targets in R. The price must be beyond the level (the
    order waits for the pullback) and within reach, or there is nothing to place."""
    if direction not in ("BUY", "SELL"):
        return Levels("REJECTED", "no direction", order_type="LIMIT")
    if level is None or price is None:
        return Levels("REJECTED", "level or price unavailable", order_type="LIMIT")
    if not atr_1d or atr_1d <= 0 or not atr_5m or atr_5m <= 0:
        return Levels("REJECTED", "ATR unavailable — too few bars", order_type="LIMIT")
    sign = 1 if direction == "BUY" else -1
    entry = level + sign * float(lcfg.get("limit_offset_atr1d", 0.02)) * atr_1d
    if sign * (price - entry) <= 0:
        return Levels("REJECTED", f"price {price:.2f} is not beyond the limit {entry:.2f} — a retest entry needs the price on the "
                                  f"far side of the level; the break has failed or not happened", order_type="LIMIT", entry=tick(entry))
    reach = float(lcfg.get("max_limit_distance_atr1d", 0.5)) * atr_1d
    if sign * (price - entry) > reach:
        return Levels("WAIT", f"price {price:.2f} is {sign * (price - entry) / atr_1d:.2f} daily-ATR beyond the limit {entry:.2f} "
                              f"(max {lcfg.get('max_limit_distance_atr1d', 0.5)}) — unlikely to fill; waiting for the pullback",
                      order_type="LIMIT", entry=tick(entry))
    lo = float(lcfg.get("sl_min_atr1d", 0.25)) * atr_1d
    hi = float(lcfg.get("sl_max_atr1d", 1.0)) * atr_1d
    dist = sign * (entry - (level - sign * float(lcfg.get("limit_sl_atr5m", 1.5)) * atr_5m))
    notes: list[str] = []
    if dist < lo:
        notes.append(f"stop widened to the floor ({lcfg.get('sl_min_atr1d', 0.25)} daily ATR)")
        dist = lo
    if dist > hi:
        notes.append(f"stop CAPPED at the ceiling ({lcfg.get('sl_max_atr1d', 1.0)} daily ATR)")
        dist = hi
    r = dist
    sl = entry - sign * r
    tp1 = entry + sign * float(lcfg.get("tp1_r", 1.0)) * r
    tp2 = entry + sign * float(lcfg.get("tp2_r", 2.0)) * r
    rr = abs(tp2 - entry) / r if r else None
    if rr is None or rr < float(lcfg.get("min_rr", 1.5)):
        return Levels("REJECTED", f"RR {rr} below floor {lcfg.get('min_rr', 1.5)}", order_type="LIMIT", entry=tick(entry))
    return Levels("OK", "", tick(entry), tick(sl), tick(tp1), tick(tp2), round(rr, 2), round(r, 4), notes, "LIMIT")


def compute(direction: str, trigger: float | None, structure: float | None, price: float | None,
            atr_1d: float | None, lcfg: dict) -> Levels:
    if direction not in ("BUY", "SELL"):
        return Levels("REJECTED", "no direction")
    if trigger is None or price is None:
        return Levels("REJECTED", "trigger level or price unavailable")
    if not atr_1d or atr_1d <= 0:
        return Levels("REJECTED", "daily ATR unavailable — too few daily bars")
    sign = 1 if direction == "BUY" else -1
    buf = float(lcfg.get("entry_buffer_atr1d", 0.05)) * atr_1d
    entry = trigger + sign * buf
    guard = float(lcfg.get("chase_guard_atr1d", 0.5))
    if sign * (price - entry) > guard * atr_1d:
        return Levels("MISSED", f"price {price:.2f} already {sign * (price - entry) / atr_1d:.2f} daily-ATR past entry "
                               f"{entry:.2f} (chase guard {guard}) — delayed data cannot reach this entry",
                      entry=tick(entry))
    notes: list[str] = []
    lo = float(lcfg.get("sl_min_atr1d", 0.25)) * atr_1d
    hi = float(lcfg.get("sl_max_atr1d", 1.0)) * atr_1d
    if structure is None:
        dist = lo
        notes.append("no structure level — stop at the ATR floor")
    else:
        dist = sign * (entry - structure)
        if dist <= 0:
            dist = lo
            notes.append("structure on the wrong side of entry — stop at the ATR floor")
    if dist < lo:
        notes.append(f"stop widened to the floor ({lcfg.get('sl_min_atr1d', 0.25)} daily ATR)")
        dist = lo
    if dist > hi:
        notes.append(f"structure {dist / atr_1d:.2f} daily-ATR away — stop CAPPED at the ceiling "
                     f"({lcfg.get('sl_max_atr1d', 1.0)} daily ATR); the structure is NOT protected")
        dist = hi
    r = dist
    sl = entry - sign * r
    tp1 = entry + sign * float(lcfg.get("tp1_r", 1.0)) * r
    tp2 = entry + sign * float(lcfg.get("tp2_r", 2.0)) * r
    # 5.175 (DY, 2026-10-21): the ATR guard let a SELL through with the price 1.05 R past the entry
    # and already beyond TP1, because the daily ATR was twice the stop. A pending STOP order must sit
    # on the far side of the market: past the entry by more than `max_past_entry_r` R is MISSED, and
    # a price already at or beyond TP1 is MISSED whatever the ATR says. Never move the entry to fit.
    past = sign * (price - entry)
    max_past_r = float(lcfg.get("max_past_entry_r", 0.0))
    if r and past > max_past_r * r:
        return Levels("MISSED", f"price {price:.2f} is {past / r:.2f} R past entry {entry:.2f} (max {max_past_r} R) — "
                                f"the move already happened; do not chase", entry=tick(entry), sl=tick(sl), tp1=tick(tp1),
                      tp2=tick(tp2), r=round(r, 4))
    if sign * (price - tp1) >= 0:
        return Levels("MISSED", f"price {price:.2f} already beyond TP1 {tp1:.2f} — target passed before entry", entry=tick(entry),
                      sl=tick(sl), tp1=tick(tp1), tp2=tick(tp2), r=round(r, 4))
    rr = abs(tp2 - entry) / r if r else None
    if rr is None or rr < float(lcfg.get("min_rr", 1.5)):
        return Levels("REJECTED", f"RR {rr} below floor {lcfg.get('min_rr', 1.5)}", entry=tick(entry))
    return Levels("OK", "", tick(entry), tick(sl), tick(tp1), tick(tp2), round(rr, 2), round(r, 4), notes)
