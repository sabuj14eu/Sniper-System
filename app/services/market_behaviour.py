"""🌊 MARKET BEHAVIOUR (v5.88, Shyam's architecture review 2026-09-22, rule
`behaviour-v1`).

WHY. Structure (HH/HL · LH/LL · MIXED) answers ONE question — did the
swings make a sequence — and 2026 metals often move before that sequence
exists: a range breaks and runs, liquidity is swept and price reverses in
minutes, hours of compression end in one bar, a headline moves the market
before any pullback forms. MIXED structure is not "no information", and
it must never be converted into BUY/SELL to make trades. So this is a
SECOND, INDEPENDENT evidence layer beside structure, measured from the
same closed 15m bars, deterministic, no LLM:

    TRENDING · RANGE · BREAKOUT · EXPANSION · COMPRESSION · LIQUIDITY SWEEP ·
    REVERSAL · MOMENTUM / DIRECT MOVE · EVENT-DRIVEN · TRANSITION · UNKNOWN

EVERY STATE HAS A MEASUREMENT (all disclosed in `measures`):
  prior range     = high/low of the 20 bars before the last 4
  breakout        = ≥ BREAK_CLOSES of the last 4 closes beyond the prior range
                    (persistence — one close is a poke, two are a break)
  liquidity sweep = a wick beyond the prior range in the last 3 bars with the
                    close back inside, and the latest close still inside
  momentum        = ≥ MOMO_CLOSES consecutive same-direction closes with an
                    average body/range ≥ MOMO_BODY and 8-bar displacement
                    ≥ MOMO_DISP ATR — a direct move, no pullback needed
  expansion       = market-state-v1 HIGH/EXTREME with displacement or 4-bar
                    range at/above its p90 — the market is moving, pattern unknown
  reversal        = market-state-v1's impulse rejected (≥ 50 % retrace) inside
                    the last 8 bars
  compression     = 4-bar range ≤ p20 of the baseline AND ATR14 < ATR100 AND
                    realised vol ≤ p30 — coiled
  trending        = structure HH/HL or LH/LL with 20-bar displacement ≥ 1 ATR
                    and the close in the outer 20 % of the 20-bar range
  range           = no close beyond the prior 20-bar range in 20 bars, the
                    close in the middle 60 % of it, 20-bar displacement < 1 ATR
  event-driven    = an event window is open (HIGH-impact calendar event within
                    ±EVENT_MIN, or a HIGH/CRITICAL geo headline ≤ EVENT_MIN old)
                    AND the bars show breakout / momentum / expansion
  transition      = the session changed ≤ TRANSITION_MIN ago, or none of the
                    definitions holds — between regimes, not one of them
  unknown         = fewer than MIN_BARS closed bars, or bars not LIVE

PRIORITY when several hold (fixed, disclosed): EVENT-DRIVEN → LIQUIDITY SWEEP
→ BREAKOUT → MOMENTUM → EXPANSION → REVERSAL → COMPRESSION → TRENDING →
TRANSITION (session) → RANGE → TRANSITION (unsettled).

DIRECTION is a measured fact for BREAKOUT / MOMENTUM / EXPANSION / TRENDING /
EVENT-DRIVEN (the move's own direction) and for LIQUIDITY SWEEP / REVERSAL
(against the swept / rejected side). RANGE, COMPRESSION, TRANSITION and
UNKNOWN have none. The combined context counts a directional behaviour as
a CURRENT RESPONSE fact; it never counts a convention.

ENTRY MODEL per behaviour is NAMED here and its evidence is COUNTED here —
nothing is armed. Every model ships DARK (evidence INSUFFICIENT) until the
journal's own behaviour-tagged observations reach the Evidence Law floor,
per asset: a GOLD bucket never borrows SILVER's or EURUSD's numbers. The
existing engines (auto-v1, scalp/session/swing-v1) are untouched.
"""
from __future__ import annotations

from app.services.lane_words import LANE_ENGINES as V1_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware, session_of

RULE = "behaviour-v1"
TRENDING, RANGE, BREAKOUT, EXPANSION, COMPRESSION = "TRENDING", "RANGE", "BREAKOUT", "EXPANSION", "COMPRESSION"
SWEEP, REVERSAL, MOMENTUM, EVENT, TRANSITION, UNKNOWN = ("LIQUIDITY SWEEP", "REVERSAL", "MOMENTUM / DIRECT MOVE",
                                                          "EVENT-DRIVEN", "TRANSITION", "UNKNOWN")
DIRECTIONAL = (BREAKOUT, MOMENTUM, EXPANSION, TRENDING, EVENT, SWEEP, REVERSAL)
MIN_BARS = 60
BREAK_CLOSES = 2
MOMO_CLOSES, MOMO_BODY, MOMO_DISP = 4, 0.6, 1.5
COMP_R4_PCT, COMP_RVOL_PCT = 20.0, 30.0
EXP_PCT = 90.0
EVENT_MIN = 45
TRANSITION_MIN = 30

ENTRY_MODEL = {
    TRENDING:   ("pullback / retest", "limit at the structural pullback level — the existing scalp-v1 / auto-v1 engines (panel LIMIT rows)"),
    BREAKOUT:   ("breakout continuation", "stop order beyond the broken edge in the breakout direction · stop 1.5 ATR · TP 1.0 / 1.8 ATR (panel STOP row)"),
    MOMENTUM:   ("momentum continuation", "stop order in the move's direction after a ≥ 0.5 ATR pause · same ladder (panel STOP row)"),
    RANGE:      ("range rejection", "limit at the range edge, fading it · stop 1.5 ATR beyond the edge · TP mid-range / opposite edge (panel LIMIT rows)"),
    SWEEP:      ("liquidity sweep reversal", "limit back inside the swept edge once the close returns · stop beyond the sweep wick"),
    REVERSAL:   ("rejection reversal", "limit at the rejected level after confirmation · stop beyond the impulse extreme"),
    COMPRESSION: ("compression → expansion", "stop orders armed both sides of the coil · the first break decides (panel STOP rows)"),
    EXPANSION:  ("none yet — wait", "no entry model armed: wait for a valid entry condition (pullback, retest or sweep) after the expansion"),
    EVENT:      ("none yet — wait", "event window: no entry model armed until the reaction settles and a valid condition forms"),
    TRANSITION: ("none", "between regimes — wait for the new session's first range"),
    UNKNOWN:    ("none", "not enough closed bars, or bars not LIVE"),
}
# which panel row is the model's instrument, by direction
MODEL_ROW = {BREAKOUT: "STOP", MOMENTUM: "STOP", COMPRESSION: "STOP", TRENDING: "LIMIT", RANGE: "LIMIT",
             SWEEP: "LIMIT", REVERSAL: "LIMIT"}
_CACHE: dict = {}
_EV_CACHE: dict = {}     # v5.97 — evidence per (symbol, engine, state, newest evaluated id)


def _body(b) -> float:
    rng = float(b.high) - float(b.low)
    return abs(float(b.close) - float(b.open)) / rng if rng > 0 else 0.0


def compute(bars: list, now: datetime | None = None, *, structure: str | None = None,
            event_window: dict | None = None, fresh: bool = True, ms: dict | None = None) -> dict:
    """Pure. `bars`: closed 15m candles, oldest first. `ms`: market-state-v1
    for the same bars (computed here when omitted). Never raises."""
    from app.services.market_state import compute as market_state_compute

    now = aware(now) if now else datetime.now(timezone.utc)
    out = {"rule": RULE, "as_of": now, "state": UNKNOWN, "direction": None, "since_bars": None,
           "why": "", "measures": {}, "volatility": UNKNOWN, "session": session_of(now),
           "session_regime": "", "model": ENTRY_MODEL[UNKNOWN][0], "model_rule": ENTRY_MODEL[UNKNOWN][1],
           "model_row": None, "checks": [], "event_window": event_window or {"open": False}}
    n = len(bars)
    if n < MIN_BARS or not fresh:
        out["why"] = (f"{n} closed bars — fewer than {MIN_BARS}" if n < MIN_BARS else
                      "bars are not LIVE — this described the market then, not now")
        return out
    try:
        ms = ms or market_state_compute(bars, now)
        m = ms.get("measures") or {}
        out["volatility"] = ms.get("state", UNKNOWN)
        out["vol_reason"] = (ms.get("reason") or "")[:120]
        # --- measurements
        prev = bars[-24:-4]
        prev_hi, prev_lo = max(float(b.high) for b in prev), min(float(b.low) for b in prev)
        last4 = bars[-4:]
        closes4 = [float(b.close) for b in last4]
        up_breaks = sum(1 for c in closes4 if c > prev_hi)
        dn_breaks = sum(1 for c in closes4 if c < prev_lo)
        last_c = closes4[-1]
        swept_hi = any(float(b.high) > prev_hi and float(b.close) <= prev_hi for b in bars[-3:]) and last_c <= prev_hi
        swept_lo = any(float(b.low) < prev_lo and float(b.close) >= prev_lo for b in bars[-3:]) and last_c >= prev_lo
        run, i = 0, n - 1
        sign = 0
        while i > 0:
            d = float(bars[i].close) - float(bars[i - 1].close)
            s = 1 if d > 0 else -1 if d < 0 else 0
            if s == 0 or (sign and s != sign):
                break
            sign = sign or s
            run += 1
            i -= 1
        body4 = sum(_body(b) for b in last4) / 4
        d8, d20 = m.get("disp8"), m.get("disp20")
        d8 = round(d8, 2) if d8 is not None else None
        d20 = round(d20, 2) if d20 is not None else None
        c8 = float(bars[-9].close) if n >= 9 else last_c
        move_dir = "BULLISH" if last_c > c8 else "BEARISH" if last_c < c8 else None
        pos = m.get("close_pos_20")
        pen = m.get("penetration_20") or 0
        atr14 = m.get("atr14")
        atr100 = m.get("atr100")
        imp = ms.get("impulse")
        prev_session = session_of(now - timedelta(minutes=TRANSITION_MIN))
        session_changed = prev_session != out["session"]
        ew = event_window or {"open": False}
        out["measures"] = {
            "prior_hi": prev_hi, "prior_lo": prev_lo, "up_breaks_4": up_breaks, "dn_breaks_4": dn_breaks,
            "swept_high": swept_hi, "swept_low": swept_lo, "run_closes": run, "run_dir": "UP" if sign > 0 else "DOWN" if sign < 0 else None,
            "body4": round(body4, 2), "disp8": d8, "disp20": d20, "disp8_pct": m.get("disp8_pct"),
            "range4_pct": m.get("range4_pct"), "rvol_pct": m.get("rvol_pct"), "atr_ratio": m.get("atr_ratio"),
            "close_pos_20": pos, "penetration_20": pen, "impulse": imp, "session_changed": session_changed,
            "event_window": ew.get("open", False),
        }
        # --- the decisions, in priority order; every check recorded
        checks = out["checks"]
        breakout = (up_breaks >= BREAK_CLOSES) or (dn_breaks >= BREAK_CLOSES)
        b_dir = "BULLISH" if up_breaks >= BREAK_CLOSES else "BEARISH" if dn_breaks >= BREAK_CLOSES else None
        momentum = run >= MOMO_CLOSES and body4 >= MOMO_BODY and (d8 or 0) >= MOMO_DISP
        expansion = out["volatility"] in ("HIGH", "EXTREME") and ((m.get("disp8_pct") or 0) >= EXP_PCT or (m.get("range4_pct") or 0) >= EXP_PCT)
        reversal = bool(imp and imp.get("rejected"))
        compression = ((m.get("range4_pct") is not None and m["range4_pct"] <= COMP_R4_PCT)
                       and (atr14 is not None and atr100 is not None and atr14 < atr100)
                       and (m.get("rvol_pct") is not None and m["rvol_pct"] <= COMP_RVOL_PCT))
        trending = structure in ("HH/HL", "LH/LL") and (d20 or 0) >= 1.0 and pos is not None and (pos >= 0.8 or pos <= 0.2)
        ranging = pen == 0 and pos is not None and 0.2 <= pos <= 0.8 and (d20 or 0) < 1.0
        checks += [("breakout", breakout, f"{up_breaks}↑ / {dn_breaks}↓ of last 4 closes beyond prior 20-bar range (need {BREAK_CLOSES})"),
                   ("liquidity sweep", swept_hi or swept_lo, f"wick beyond prior range with close back inside: high {swept_hi} · low {swept_lo}"),
                   ("momentum", momentum, f"{run} consecutive closes {out['measures']['run_dir'] or '—'} · body/range {body4:.2f} (need {MOMO_CLOSES}, {MOMO_BODY}) · disp8 {d8} ATR (need {MOMO_DISP})"),
                   ("expansion", expansion, f"volatility {out['volatility']} · disp8 p{m.get('disp8_pct')} · range4 p{m.get('range4_pct')} (need ≥ p{EXP_PCT:.0f})"),
                   ("reversal", reversal, f"impulse {imp['direction'] + ' rejected' if imp and imp.get('rejected') else 'none rejected'} in the last 8 bars"),
                   ("compression", compression, f"range4 p{m.get('range4_pct')} (≤ {COMP_R4_PCT:.0f}) · ATR14 {'<' if (atr14 or 0) < (atr100 or 0) else '≥'} ATR100 · rvol p{m.get('rvol_pct')} (≤ {COMP_RVOL_PCT:.0f})"),
                   ("trending", trending, f"structure {structure or 'UNKNOWN'} · disp20 {d20} ATR (≥ 1.0) · close pos {pos} (outer 20 %)"),
                   ("range", ranging, f"penetration {pen} (need 0) · close pos {pos} (0.2–0.8) · disp20 {d20} ATR (< 1.0)"),
                   ("session transition", session_changed, f"session {prev_session} → {out['session']} within {TRANSITION_MIN} min"),
                   ("event window", bool(ew.get("open")), ew.get("why", "no HIGH event within ±45 min, no fresh HIGH/CRITICAL headline"))]
        if ew.get("open") and (breakout or momentum or expansion):
            state, direction = EVENT, (b_dir or move_dir)
            why = f"event window open ({ew.get('why', '')}) and the bars are moving — {('breakout' if breakout else 'momentum' if momentum else 'expansion')}"
        elif swept_hi or swept_lo:
            state = SWEEP
            direction = "BEARISH" if swept_hi else "BULLISH"
            why = f"liquidity swept {'above the prior high' if swept_hi else 'below the prior low'} and the close came back inside — a reversal read against the sweep"
        elif breakout:
            state, direction = BREAKOUT, b_dir
            why = f"{max(up_breaks, dn_breaks)} of the last 4 closes beyond the prior 20-bar range ({'up' if b_dir == 'BULLISH' else 'down'}) — a break with persistence"
        elif momentum:
            state, direction = MOMENTUM, ("BULLISH" if sign > 0 else "BEARISH")
            why = f"{run} consecutive {out['measures']['run_dir']} closes, bodies {body4:.0%} of range, {d8} ATR in 8 bars — a direct move"
        elif expansion:
            state, direction = EXPANSION, move_dir
            why = f"volatility {out['volatility']}: disp8 p{m.get('disp8_pct')} / range4 p{m.get('range4_pct')} — the market is moving {move_dir or '—'}, pattern not settled"
        elif reversal:
            state = REVERSAL
            direction = "BEARISH" if imp.get("direction") == "UP" else "BULLISH"
            why = f"the {imp.get('direction')} impulse {imp.get('bars_ago')} bars ago was rejected ({imp.get('retrace')} retrace)"
        elif compression:
            state, direction = COMPRESSION, None
            why = f"4-bar range p{m.get('range4_pct')}, ATR14 below ATR100, rvol p{m.get('rvol_pct')} — coiled"
        elif trending:
            state = TRENDING
            direction = "BULLISH" if structure == "HH/HL" else "BEARISH"
            why = f"structure {structure} with {round(d20, 2)} ATR of 20-bar displacement and the close at the extreme"
        elif session_changed:
            state, direction = TRANSITION, None
            why = f"session changed {prev_session} → {out['session']} within {TRANSITION_MIN} min — the new session's range is not formed"
        elif ranging:
            state, direction = RANGE, None
            why = f"no close beyond the prior range in 20 bars, close at {pos} of the range, {d20} ATR displacement — no edge from behaviour"
        else:
            state, direction = TRANSITION, None
            why = "none of the definitions holds — between regimes"
        out.update(state=state, direction=direction, why=why)
        # v5.89 — WHAT WOULD CHANGE THE STATE: the next definitions, measured against their thresholds,
        # so a reader sees a break or a direct move FORMING on the closed bars instead of a bare TRANSITION
        m_up = round((prev_hi - last_c) / atr14, 2) if atr14 else None
        m_dn = round((last_c - prev_lo) / atr14, 2) if atr14 else None
        out["next_steps"] = [
            f"BREAKOUT needs {BREAK_CLOSES} of the last 4 closes beyond the prior range {prev_lo:.5g}–{prev_hi:.5g}: "
            f"{up_breaks}↑ / {dn_breaks}↓ so far · price {m_up} ATR below the high, {m_dn} ATR above the low",
            f"MOMENTUM needs {MOMO_CLOSES} consecutive closes (run {run} {out['measures']['run_dir'] or ''}), bodies ≥ {MOMO_BODY:.0%} of range "
            f"(now {body4:.0%}), 8-bar move ≥ {MOMO_DISP} ATR (now {d8})",
            f"EXPANSION needs volatility HIGH/EXTREME with disp8 or range4 ≥ p{EXP_PCT:.0f} (now {out['volatility']}, "
            f"p{m.get('disp8_pct')} / p{m.get('range4_pct')})",
            f"COMPRESSION needs range4 ≤ p{COMP_R4_PCT:.0f} (now p{m.get('range4_pct')}), ATR14 < ATR100, rvol ≤ p{COMP_RVOL_PCT:.0f} (now p{m.get('rvol_pct')})",
        ]
        forming = None
        if state not in (BREAKOUT, EVENT, MOMENTUM):
            if up_breaks == 1 or dn_breaks == 1:
                forming = f"BREAKOUT FORMING — 1 of {BREAK_CLOSES} closes {'above ' + format(prev_hi, '.5g') if up_breaks else 'below ' + format(prev_lo, '.5g')}"
            elif run >= MOMO_CLOSES - 1 and body4 >= MOMO_BODY:
                forming = f"DIRECT MOVE FORMING — {run} consecutive {out['measures']['run_dir']} closes with bodies {body4:.0%} of range"
        out["forming"] = forming
        out["model"], out["model_rule"] = ENTRY_MODEL[state]
        out["model_row"] = MODEL_ROW.get(state)
        out["session_regime"] = (f"{out['session']} · session changed {prev_session} → {out['session']} ≤ {TRANSITION_MIN} min"
                                 if session_changed else f"{out['session']} · settled")
        out["since_bars"] = None      # not measured in v1 — a duration would need a per-bar history of this read
    except Exception as exc:  # noqa: BLE001 — a read model, never a crash
        out["state"], out["why"] = UNKNOWN, f"fault: {type(exc).__name__}: {str(exc)[:100]}"
    return out


def event_window_for(db: Session, symbol: str, now: datetime) -> dict:
    """Is a scheduled or reported event inside its reaction window? A
    HIGH-impact calendar event within ±EVENT_MIN, or a HIGH/CRITICAL geo
    headline mapped to the asset published ≤ EVENT_MIN ago."""
    from app.models.trading import EconomicEvent, GeoEvent

    lo, hi = now - timedelta(minutes=EVENT_MIN), now + timedelta(minutes=EVENT_MIN)
    evs = (db.query(EconomicEvent).filter(EconomicEvent.event_time >= lo, EconomicEvent.event_time <= hi).all())
    evs = [e for e in evs if (e.impact or "").lower() == "high" and (not e.affected_symbols or symbol in (e.affected_symbols or []))]
    if evs:
        e = evs[0]
        mins = int((aware(e.event_time) - now).total_seconds() // 60)
        return {"open": True, "why": f"{e.title} ({e.impact}) {'in' if mins >= 0 else ''} {abs(mins)} min {'ago' if mins < 0 else ''}".replace("  ", " ")}
    geo = (db.query(GeoEvent).filter(GeoEvent.published_at >= now - timedelta(minutes=EVENT_MIN))
           .order_by(GeoEvent.published_at.desc()).limit(50).all())
    for g in geo:
        if (g.severity or "").upper() in ("HIGH", "CRITICAL") and symbol in (g.affected_symbols or []):
            age = int((now - aware(g.published_at)).total_seconds() // 60)
            return {"open": True, "why": f"{g.severity} headline {age} min ago: {(g.headline or '')[:60]}"}
    return {"open": False, "why": "no HIGH event within ±45 min, no fresh HIGH/CRITICAL headline"}


def behaviour(db: Session, symbol: str, now: datetime | None = None, structure: str | None = None,
              tf: str = "15m") -> dict:
    """The behaviour from the asset's own closed bars (cached per last bar)."""
    from app.models.trading import Candle
    from app.services.bar_clock import bar_age
    from app.services.market_state import BASELINE_BARS
    from app.services.market_time import closed_only, market_reference_time

    now = aware(now) if now else datetime.now(timezone.utc)
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(BASELINE_BARS).all())
    rows.reverse()
    bars = closed_only(rows, tf)
    if not bars:
        return compute([], now, structure=structure)
    last_ts = aware(bars[-1].ts)
    key = (symbol, tf, last_ts, structure, session_of(now))
    hit = _CACHE.get(key)
    if hit and (now - hit["as_of"]).total_seconds() < 60:
        return hit
    bc = bar_age(last_ts, tf, market_reference_time(symbol, now), stale_bars=3)
    fresh = bc["gate_age_min"] <= 45
    ew = event_window_for(db, symbol, now)
    out = compute(bars, now, structure=structure, event_window=ew, fresh=fresh)
    out["symbol"], out["tf"], out["bar_ts"] = symbol, tf, last_ts
    _CACHE[key] = out
    if len(_CACHE) > 64:
        _CACHE.pop(next(iter(_CACHE)))
    return out


# ------------------------------------------------------------ the fast read (sub-15m bars, when stored)

FAST_TFS = ("1m", "5m")
FAST_WINDOW_MIN = 15
FAST_MOVE_ATR = 0.75        # of the 15m ATR, inside the window — a direct move in progress
FAST_AGREE = 0.7            # share of fast closes in the move's direction


def fast_read(db: Session, symbol: str, now: datetime | None = None, atr15: float | None = None) -> dict:
    """v5.89 — what the last FAST_WINDOW_MIN minutes did, on the finest
    stored sub-15m feed. The closed-bar behaviour is 15–30 min late by
    construction (persistence needs closes); this says whether a direct
    move is IN PROGRESS right now. It changes no state — it is shown as
    `forming_fast`. No sub-15m feed stored → NO SUB-15M FEED, never quiet."""
    from app.models.trading import Candle
    from app.services.market_time import closed_only

    now = aware(now) if now else datetime.now(timezone.utc)
    for tf in FAST_TFS:
        newest = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
                  .order_by(Candle.ts.desc()).first())
        if newest is None:
            continue                                   # this feed was never stored — try the next
        rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf,
                                        Candle.ts >= now - timedelta(minutes=FAST_WINDOW_MIN + 15))
                .order_by(Candle.ts.desc()).limit(60).all())
        rows.reverse()
        bars = [b for b in closed_only(rows, tf) if aware(b.ts) >= now - timedelta(minutes=FAST_WINDOW_MIN + (1 if tf == "1m" else 5))]
        if not bars:
            age = int((now - aware(newest.ts)).total_seconds() // 60)
            return {"state": "STALE", "tf": tf, "age_min": age,
                    "detail": f"{tf} feed stored but no closed bar in the last {FAST_WINDOW_MIN} min (newest {age} min old)"}
        age = int((now - aware(bars[-1].ts)).total_seconds() // 60)
        first, last = float(bars[0].open), float(bars[-1].close)
        move = last - first
        ups = sum(1 for i in range(1, len(bars)) if float(bars[i].close) > float(bars[i - 1].close))
        dns = sum(1 for i in range(1, len(bars)) if float(bars[i].close) < float(bars[i - 1].close))
        agree = (max(ups, dns) / (len(bars) - 1)) if len(bars) > 1 else 0.0
        move_atr = round(abs(move) / atr15, 2) if atr15 else None
        direction = "BULLISH" if move > 0 else "BEARISH" if move < 0 else None
        direct = bool(move_atr is not None and move_atr >= FAST_MOVE_ATR and agree >= FAST_AGREE)
        return {"state": "DIRECT MOVE IN PROGRESS" if direct else "QUIET", "direction": direction if direct else None,
                "tf": tf, "bars": len(bars), "age_min": age, "move": round(move, 5), "move_atr": move_atr,
                "last": last, "last_ts": aware(bars[-1].ts),
                "agree": round(agree, 2),
                "detail": (f"{tf} · last {FAST_WINDOW_MIN} min: {move:+.5g} ({move_atr} ATR15) · {ups}↑ {dns}↓ closes · "
                           f"{'DIRECT MOVE ' + direction if direct else 'below ' + str(FAST_MOVE_ATR) + ' ATR15 or mixed closes'}")}
    return {"state": "NO SUB-15M FEED", "tf": None,
            "detail": "no 1m/5m candles stored for this asset — the reporter's BB_CANDLE_TFS does not include them"}


# ------------------------------------------------------------ evidence per asset × behaviour

def evidence(db: Session, symbol: str, state: str, engine: str | None = None, limit: int = 4000) -> dict:
    """The journal's own behaviour-tagged observations for THIS asset and
    THIS behaviour (tag written by the collector from v5.88 on). Status by
    the Evidence Law: INSUFFICIENT n<20 · DEVELOPING 20–99 · JUDGEABLE
    ≥100. Never VALIDATED from the paper lane alone — that word needs a
    second population (v7 fills) to agree."""
    from sqlalchemy import func

    from app.models.trading import LaneObservation

    # v5.97 — the population is re-read only when it has GROWN: one indexed
    # max(id) query decides, never a clock. Before this, every /live render
    # pulled up to `limit` JSON rows per asset per minute for a number that
    # changes only when the collector evaluates an observation.
    base = db.query(LaneObservation).filter(LaneObservation.engine.in_(V1_ENGINES),
                                            LaneObservation.symbol == symbol,
                                            LaneObservation.decision != "WAIT",
                                            LaneObservation.evaluated_at.isnot(None))
    if engine:
        base = base.filter(LaneObservation.engine == engine)
    newest = base.with_entities(func.max(LaneObservation.id)).scalar()
    key = (symbol, engine, state, limit, newest)
    hit = _EV_CACHE.get(key)
    if hit is not None:
        return hit
    q = base.order_by(LaneObservation.id.desc()).limit(limit)
    rows = [r for r in q.all() if ((r.context or {}).get("behaviour") == state)]
    rs = [r.outcome_r for r in rows if r.outcome_r is not None]
    n = len(rows)
    status = "INSUFFICIENT" if n < 20 else "DEVELOPING" if n < 100 else "JUDGEABLE"

    def _cell(sub):
        xs = [r.outcome_r for r in sub if r.outcome_r is not None]
        return {"n": len(sub), "expectancy": round(sum(xs) / len(xs), 3) if xs else None,
                "status": "INSUFFICIENT" if len(sub) < 20 else "DEVELOPING" if len(sub) < 100 else "JUDGEABLE"}

    def _align(r):
        b, d = (r.bias or "").lower(), (r.decision or "").upper()
        if not b or b in ("neutral", "mixed"):
            return "UNKNOWN"
        return "WITH-BIAS" if ((b == "bullish" and d == "BUY") or (b == "bearish" and d == "SELL")) else "AGAINST-BIAS"

    # v5.89 — the cut Shyam's complaint needs: do moves AGAINST the council bias pay in this behaviour?
    by_alignment = {k: _cell([r for r in rows if _align(r) == k]) for k in ("WITH-BIAS", "AGAINST-BIAS", "UNKNOWN")}
    out = {"symbol": symbol, "behaviour": state, "engine": engine or "all lanes", "n": n,
            "scored": len(rs), "expectancy": round(sum(rs) / len(rs), 3) if rs else None,
            "status": status, "by_alignment": by_alignment,
            "note": (f"n={n} — insufficient (Evidence Law: n<20 is luck)" if status == "INSUFFICIENT" else
                     f"n={n} — developing (~100 to judge)" if status == "DEVELOPING" else
                     f"n={n} — enough to judge; VALIDATED only when v7's own fills agree"),
            "tagged_since": "v5.88 — the collector tags every observation with the behaviour at decision time; "
                            "earlier rows carry no tag and are not guessed"}
    _EV_CACHE[key] = out
    if len(_EV_CACHE) > 128:
        _EV_CACHE.pop(next(iter(_EV_CACHE)))
    return out
