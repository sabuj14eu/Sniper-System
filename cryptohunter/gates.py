"""Gates A–E — every one returns PASS / FAIL / WAIT / UNKNOWN with the values
it saw and the threshold it used; UNKNOWN is never PASS. The verdict:
  BLOCKED_DATA           gate A failed — the data behind the row is not reliable
  WAITING_CONFIRMATION   gate C needs the next closed 5m candle
  CONFLICT_REVIEW        gate B flagged the market context — shown, never alerted
  GATE_FAIL              a mandatory gate failed (B blocked, D liquidity, E levels/costs)
  READY                  every gate passed
"""
from __future__ import annotations

from datetime import datetime

from cryptohunter.clock import aware
from cryptohunter.market import conflict

PASS, FAIL, WAIT, UNKNOWN = "PASS", "FAIL", "WAIT", "UNKNOWN"
READY, BLOCKED_DATA, WAITING_CONFIRMATION, GATE_FAIL, CONFLICT_REVIEW = "READY", "BLOCKED_DATA", "WAITING_CONFIRMATION", "GATE_FAIL", "CONFLICT_REVIEW"


def _g(name: str, verdict: str, why: str, **values) -> dict:
    return {"gate": name, "verdict": verdict, "why": why, "values": values}


def run_gates(fr, direction: str, m, lv, cost, book: dict, ctx: dict, clock: dict, data_label: str, now: datetime, cfg: dict) -> dict:
    g = cfg.get("gates") or {}
    now = aware(now)
    out = []
    # A — DATA: every timeframe fresh and closed, the clock witnessed, the label known, the book (when required) current
    stale = [tf for tf, f in m.tf_fresh.items() if f["state"] != "LIVE"]
    book_required = bool(g.get("order_book_required", True))
    max_age = float(g.get("max_book_age_s", 120))
    book_age = book.get("age_s")                       # measured at the fetch on the provider's clock (scanner)
    if book_age is None and book.get("fetched_at"):    # older evidence without it: against `now`, same rule
        book_age = round((now - datetime.fromisoformat(book["fetched_at"])).total_seconds(), 1)
    # a NEGATIVE age means the snapshot is stamped after the clock it is judged by — a clock-order fault, never "fresh"
    book_ok = (book.get("status") == "OK" and book_age is not None and 0 <= book_age <= max_age)
    a_fail = []
    if stale:
        a_fail.append(f"stale/unknown timeframes {stale}")
    if clock.get("state") != "OK":
        a_fail.append(f"clock {clock.get('state')}: {clock.get('reason')}")
    if data_label not in ("LIVE", "SYNTHETIC", "FIXTURE"):
        a_fail.append(f"data label {data_label}")
    if book_required and not book_ok:
        if book_age is not None and book_age < 0:
            a_fail.append(f"order book stamped {abs(book_age)}s AFTER the evaluation clock — clock order inconsistent, not fresh (max age {max_age:g}s)")
        else:
            a_fail.append(f"order book {book.get('status')} age {book_age}s (max {max_age:g})")
    if m.data_ts is not None and aware(m.data_ts) > now:
        a_fail.append("candle close time is in the future — clock discrepancy")
    out.append(_g("A data", FAIL if a_fail else PASS, "; ".join(a_fail) if a_fail else "every timeframe fresh and closed; clock witnessed; book current",
                  tf_fresh=m.tf_fresh, clock=clock, label=data_label, book_age_s=book_age))
    # B — CONTEXT: higher-timeframe alignment and the market regime
    want_4h = "BULL" if direction == "BUY" else "BEAR"
    htf_ok = True
    if g.get("require_4h_not_against", True) and fr.family != "RANGE_EDGE_LIMIT":
        # a range family asserts the 4h RANGE itself (EMA20 ≈ EMA50); the trend word at a range edge is not a verdict against it
        htf_ok = m.trend_4h != ("BEAR" if direction == "BUY" else "BULL") and m.trend_4h != ""
    mkt, why_m = conflict(direction, ctx, cfg.get("context") or {})
    if not htf_ok:
        b_verdict, why_b = FAIL, f"4h trend {m.trend_4h or 'UNKNOWN'} is against a {direction}"
    elif mkt == "BLOCK":
        b_verdict, why_b = FAIL, why_m
    elif mkt == "FLAG":
        b_verdict, why_b = "FLAG", why_m
    elif mkt == "UNKNOWN":
        b_verdict, why_b = UNKNOWN, why_m
    else:
        b_verdict, why_b = PASS, f"4h {m.trend_4h} / 1h {m.trend_1h} · {why_m}"
    out.append(_g("B context", b_verdict, why_b, trend_4h=m.trend_4h, trend_1h=m.trend_1h, regime=ctx.get("regime"), sudden=ctx.get("sudden"),
                  high_volatility=ctx.get("high_volatility"), wanted_4h=want_4h))
    # C — CONFIRMATION on the 5m: the last closed 5m candle must not be a wide candle against the direction
    sign = 1 if direction == "BUY" else -1
    last5 = m.c5[-1] if m.c5 else None
    if last5 is None or not m.atr_5m:
        c_verdict, why_c = UNKNOWN, "no closed 5m candle"
    else:
        rng_atr = (last5.high - last5.low) / m.atr_5m if m.atr_5m else 0
        against = (last5.close < last5.open) if sign > 0 else (last5.close > last5.open)
        wide = rng_atr >= float(g.get("against_candle_atr5m", 1.5))
        if against and wide and fr.order_type == "STOP":
            c_verdict, why_c = WAIT, f"last closed 5m candle is a wide ({rng_atr:.2f} ATR5m) candle against the {direction} — needs the next closed candle"
        else:
            c_verdict, why_c = PASS, f"last closed 5m candle {'with' if not against else 'against but small'} ({rng_atr:.2f} ATR5m); family confirmation checked in the family"
    out.append(_g("C confirmation", c_verdict, why_c, last5_close_loc=m.last5_close_loc, structure_15m=m.structure_15m))
    # D — VOLUME & LIQUIDITY: 24h quote volume, live spread, depth in the band, book slippage
    d_fail = []
    min_qv = float(g.get("min_quote_volume_24h", 20_000_000))
    if m.quote_volume_24h is None:
        d_fail.append("24h quote volume UNKNOWN")
    elif m.quote_volume_24h < min_qv:
        d_fail.append(f"24h quote volume {m.quote_volume_24h / 1e6:.1f}M < {min_qv / 1e6:.0f}M")
    max_spread = float(g.get("max_spread_bps", 10))
    if m.spread_bps is None:
        d_fail.append("spread UNKNOWN (no book ticker)")
    elif m.spread_bps > max_spread:
        d_fail.append(f"spread {m.spread_bps} bps > {max_spread}")
    min_depth = float(g.get("min_depth_quote_in_band", 100_000))
    if book.get("status") == "OK":
        side_depth = book["ask_depth_quote"] if direction == "BUY" else book["bid_depth_quote"]
        if side_depth < min_depth:
            d_fail.append(f"visible {'ask' if direction == 'BUY' else 'bid'} depth {side_depth:,.0f} within ±{book['band_pct']}% < {min_depth:,.0f}")
    elif book_required:
        d_fail.append("depth UNAVAILABLE")
    if m.rvol is None:
        d_fail.append("relative volume UNAVAILABLE")
    if cost is not None and cost.status == "OK" and cost.book_slippage_bps is not None and cost.book_slippage_bps > float(g.get("max_book_slippage_bps", 10)):
        d_fail.append(f"book slippage for the hypothetical size {cost.book_slippage_bps} bps > {g.get('max_book_slippage_bps', 10)}")
    out.append(_g("D volume/liquidity", FAIL if d_fail else PASS, "; ".join(d_fail) if d_fail else
                  f"24h quote vol {m.quote_volume_24h / 1e6:.1f}M · spread {m.spread_bps} bps (live) · rvol {m.rvol} · depth ok",
                  quote_volume_24h=m.quote_volume_24h, spread_bps=m.spread_bps, rvol=m.rvol, rvol_basis=m.rvol_basis, book=book))
    # E — LEVELS & COSTS
    e_fail = []
    if lv is None or lv.status != "OK" or lv.r is None:
        e_fail.append(f"levels {getattr(lv, 'status', None)}: {getattr(lv, 'reason', '')[:80]}")
    if cost is None or cost.status != "OK":
        e_fail.append(f"costs {getattr(cost, 'status', 'UNKNOWN')}: {getattr(cost, 'reason', '')[:80]}")
    rr_net = cost.rr_net if (cost is not None and cost.status == "OK") else None
    if rr_net is not None and rr_net < float(g.get("min_rr_net", 1.5)):
        e_fail.append(f"RR after costs {round(rr_net, 2)} < {g.get('min_rr_net', 1.5)}")
    if cost is not None and cost.status == "OK" and cost.cost_r is not None and cost.cost_r > float(g.get("max_cost_r", 0.35)):
        e_fail.append(f"round-trip cost {cost.cost_r} R > {g.get('max_cost_r', 0.35)} R — the reward is too small for the costs")
    room = None
    if lv is not None and lv.status == "OK" and m.price is not None and lv.r and fr.order_type == "STOP":
        # a STOP entry must leave room to TP1 from where the price is; a LIMIT's room is its full tp1_r by construction
        room = round(sign * (lv.tp1 - m.price) / lv.r, 3)
        if room < float(g.get("min_room_r", 0.75)):
            e_fail.append(f"room to TP1 {room} R < {g.get('min_room_r', 0.75)}")
    out.append(_g("E levels/costs", FAIL if e_fail else PASS, "; ".join(e_fail) if e_fail else
                  f"RR {lv.rr} before costs, {round(rr_net, 2)} after ({cost.total_bps} bps = {cost.cost_r} R est.)",
                  rr=getattr(lv, "rr", None), rr_net=rr_net, cost=cost.as_dict() if cost is not None else None, room_r=room))
    by = {x["gate"][0]: x for x in out}
    if by["A"]["verdict"] != PASS:
        verdict, reason = BLOCKED_DATA, f"gate A: {by['A']['why']}"
    elif by["C"]["verdict"] == WAIT:
        verdict, reason = WAITING_CONFIRMATION, f"gate C: {by['C']['why']}"
    else:
        failed = [x for x in out if x["verdict"] == FAIL] + [x for x in out if x["verdict"] == UNKNOWN and x["gate"][0] in ("B", "C")]
        if failed:
            verdict, reason = GATE_FAIL, "; ".join(f"gate {x['gate']}: {x['why']}" for x in failed)[:230]
        elif by["B"]["verdict"] == "FLAG":
            verdict, reason = CONFLICT_REVIEW, f"gate B: {by['B']['why']}"
        else:
            verdict, reason = READY, "every mandatory gate passed (A–E)"
    return {"rule": "crypto-quality-gates-v1", "checked_at": now.isoformat(), "gates": out, "verdict": verdict, "reason": reason}
