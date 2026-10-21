"""Entry / SL / TP from the family's level and raw stop, bounded in the
1-hour ATR, rounded to the pair's tick size, with a chase guard. Computed,
never typed. Statuses: OK · WAIT (LIMIT not yet in reach / STOP too far
above the price) · MISSED (the price already ran past the plan — do not
chase) · REJECTED (ATR or tick unavailable, RR below the floor).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


def tick_round(x: float, tick: float | None, direction_up: bool | None = None) -> float:
    if not tick or tick <= 0:
        return float(f"{x:.8g}")
    q = x / tick
    n = math.ceil(q) if direction_up else math.floor(q) if direction_up is False else round(q)
    return float(f"{n * tick:.12g}")


@dataclass
class Levels:
    status: str
    reason: str = ""
    order_type: str = "LIMIT"
    entry: float | None = None
    sl: float | None = None
    tp1: float | None = None
    tp2: float | None = None
    rr: float | None = None
    r: float | None = None
    level: float | None = None
    invalidation: float | None = None
    distance_to_entry: float | None = None       # signed: positive = the price still has to come to the entry
    distance_to_entry_atr1h: float | None = None
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def compute(direction: str, fr, price: float | None, atr_1h: float | None, tick: float | None, lcfg: dict) -> Levels:
    """`fr` is the FamilyResult (order_type, level, entry_raw, stop_raw, invalidation, tp2_cap)."""
    kind = fr.order_type
    if direction not in ("BUY", "SELL"):
        return Levels("REJECTED", "no direction", kind)
    if fr.entry_raw is None or fr.stop_raw is None or price is None:
        return Levels("REJECTED", "entry, stop or price unavailable", kind)
    if not atr_1h or atr_1h <= 0:
        return Levels("REJECTED", "1h ATR unavailable — too few 1h candles", kind)
    if tick is None:
        return Levels("REJECTED", "tick size unknown — exchangeInfo filter missing; levels cannot be rounded honestly", kind)
    sign = 1 if direction == "BUY" else -1
    notes: list[str] = []
    entry = tick_round(fr.entry_raw, tick)
    dist = sign * (entry - fr.stop_raw)
    lo = float(lcfg.get("sl_min_atr1h", 0.4)) * atr_1h
    hi = float(lcfg.get("sl_max_atr1h", 1.5)) * atr_1h
    if dist <= 0:
        dist = lo
        notes.append("stop on the wrong side of the entry — stop at the ATR floor")
    if dist < lo:
        notes.append(f"stop widened to the floor ({lcfg.get('sl_min_atr1h', 0.4)} ATR 1h)")
        dist = lo
    if dist > hi:
        notes.append(f"stop CAPPED at the ceiling ({lcfg.get('sl_max_atr1h', 1.5)} ATR 1h); the structure is NOT protected")
        dist = hi
    r = dist
    sl = tick_round(entry - sign * r, tick)
    r = abs(entry - sl)
    tp1 = tick_round(entry + sign * float(lcfg.get("tp1_r", 1.0)) * r, tick)
    tp2 = tick_round(entry + sign * float(lcfg.get("tp2_r", 2.0)) * r, tick)
    if fr.tp2_cap is not None:
        capped = (fr.tp2_cap < tp2) if sign > 0 else (fr.tp2_cap > tp2)
        if capped:
            tp2 = tick_round(fr.tp2_cap, tick)
            notes.append("TP2 capped at the range midpoint")
    rr = abs(tp2 - entry) / r if r else None
    # where the price is relative to the plan
    to_entry = sign * (price - entry) if kind == "LIMIT" else sign * (entry - price)
    to_entry_atr = round(to_entry / atr_1h, 3)
    base = dict(order_type=kind, entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=round(rr, 2) if rr else None, r=round(r, 10),
                level=fr.level, invalidation=fr.invalidation, distance_to_entry=round(to_entry, 10), distance_to_entry_atr1h=to_entry_atr, notes=notes)
    if kind == "LIMIT":
        if to_entry < 0:
            # the price is already through the limit: a LIMIT there would fill at once as a market order — not a pending plan
            return Levels("MISSED", f"price {price:.6g} is already beyond the LIMIT {entry:.6g} — the pullback came and went; do not chase", **base)
        if to_entry > float(lcfg.get("max_limit_distance_atr1h", 1.5)) * atr_1h:
            return Levels("WAIT", f"price {price:.6g} is {to_entry_atr} ATR1h from the LIMIT {entry:.6g} (max {lcfg.get('max_limit_distance_atr1h', 1.5)}) — unlikely to fill", **base)
    else:
        max_past_r = float(lcfg.get("max_past_entry_r", 0.0))
        if -to_entry > max_past_r * r:
            return Levels("MISSED", f"price {price:.6g} is {-to_entry / r:.2f} R past the STOP entry {entry:.6g} — the move already happened; do not chase", **base)
        if to_entry > float(lcfg.get("max_stop_distance_atr1h", 0.75)) * atr_1h:
            return Levels("WAIT", f"STOP entry {entry:.6g} is {to_entry_atr} ATR1h above the price (max {lcfg.get('max_stop_distance_atr1h', 0.75)}) — too far to be a plan", **base)
    if kind == "STOP" and sign * (price - tp1) >= 0:
        return Levels("MISSED", f"price {price:.6g} already beyond TP1 {tp1:.6g} — target passed before entry", **base)
    if rr is None or rr < float(lcfg.get("min_rr", 1.5)):
        return Levels("REJECTED", f"RR {rr if rr is None else round(rr, 2)} below floor {lcfg.get('min_rr', 1.5)}", **base)
    return Levels("OK", "", **base)
