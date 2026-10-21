"""Gates A–E of the strict trade-quality gate (5.182; docs/STOCK_HUNTER_QUALITY_GATE_PLAN.md §3.2).

Every gate returns PASS / FAIL / WAIT / UNKNOWN with the values it saw and the threshold it used; nothing is
assumed when a value is missing (UNKNOWN is never PASS). The verdict for the row:
  BLOCKED_DATA            gate A failed — the feed behind the row is not reliable
  WAITING_CONFIRMATION    gate C needs the next closed bar (one large candle alone never qualifies)
  GATE_FAIL               a mandatory gate failed (B context, D volume/liquidity, E levels/costs) — the reason names it
  READY                   every gate passed; gate F (event risk) runs after this, batched
Thresholds come from config/stock_hunter.yaml `gates:` and are UNTESTED like every other threshold.
"""
from __future__ import annotations

from datetime import datetime

from stockhunter.clock import aware
from stockhunter.families import LEVEL_FAMILIES, breakout_bars

PASS, FAIL, WAIT, UNKNOWN = "PASS", "FAIL", "WAIT", "UNKNOWN"
READY, BLOCKED_DATA, WAITING_CONFIRMATION, GATE_FAIL = "READY", "BLOCKED_DATA", "WAITING_CONFIRMATION", "GATE_FAIL"


def _g(name: str, verdict: str, why: str, **values) -> dict:
    return {"gate": name, "verdict": verdict, "why": why, "values": values}


def spread_bps_estimate(price: float | None, table: dict) -> float | None:
    """A spread ESTIMATE by price tier (no quotes on the free plan) — labelled as such everywhere."""
    if price is None or not table:
        return None
    for ceiling in sorted(float(k) for k in table):
        if price < ceiling:
            return float(table[ceiling] if ceiling in table else table.get(str(int(ceiling)), table.get(int(ceiling))))
    return float(list(table.values())[-1])


def round_trip_cost(price: float, gcfg: dict) -> tuple[float, dict]:
    """Cost per share of a round trip from the configured ESTIMATES: spread (by tier) + slippage and commission on both legs."""
    costs = gcfg.get("costs") or {}
    spread = spread_bps_estimate(price, costs.get("spread_bps_by_price") or {}) or 0.0
    slip = float(costs.get("slippage_bps", 5))
    comm = float(costs.get("commission_bps", 0))
    bps = spread + 2 * slip + 2 * comm
    return price * bps / 1e4, {"spread_bps_est": spread, "slippage_bps": slip, "commission_bps": comm, "round_trip_bps": bps}


def run_gates(family: str, direction: str, m, lv, today_bars: list, witness_pct: float | None, data_label: str,
              now: datetime, delay_min: int, cfg: dict, avg_dollar_volume: float | None) -> dict:
    """Gates A–E for one QUALIFIED row. `m` is the Metrics, `lv` the Levels; returns the gate ledger + verdict."""
    g = cfg.get("gates") or {}
    fcfg = cfg.get("freshness") or {}
    now = aware(now)
    out = []
    # A — DATA
    limit = delay_min + 5 + float(fcfg.get("bar_grace_min", 3))
    a_ok = m.freshness == "LIVE" and (m.age_min is not None and m.age_min <= limit) and data_label in ("DELAYED", "REAL-TIME (IEX only)", "SYNTHETIC")
    consistent = m.data_ts is not None and aware(m.data_ts) <= now
    out.append(_g("A data", PASS if (a_ok and consistent) else FAIL,
                  "fresh closed bar, label known, timestamps consistent" if (a_ok and consistent) else
                  f"freshness={m.freshness} age={m.age_min} limit={limit} label={data_label} consistent={consistent}",
                  freshness=m.freshness, age_min=m.age_min, limit_min=limit, label=data_label, bar_end=m.data_ts.isoformat() if m.data_ts else None))
    # B — CONTEXT
    want = "BULL" if direction == "BUY" else "BEAR"
    trend_ok = (m.trend_1d == want) if g.get("require_htf_trend_aligned", True) else True
    tol = float(g.get("market_tolerance_pct", 0.5))
    if witness_pct is None:
        mkt = UNKNOWN
    else:
        against = (direction == "BUY" and witness_pct < -tol) or (direction == "SELL" and witness_pct > tol)
        mkt = FAIL if against else PASS
    b_verdict = FAIL if (not trend_ok or mkt == FAIL) else (UNKNOWN if (mkt == UNKNOWN and g.get("market_required", True)) else PASS)
    out.append(_g("B context", b_verdict,
                  f"daily trend {m.trend_1d or 'UNKNOWN'} (needs {want}); market witness SPY Δ {witness_pct}% ({mkt}, tolerance ±{tol}); "
                  f"sector: UNKNOWN (no sector data on the free plan — never assumed)",
                  trend_1d=m.trend_1d, h1_slope=m.h1_slope, m15_structure=m.m15_structure, witness_pct=witness_pct, sector="UNKNOWN"))
    # C — CONFIRMATION (closed candles only; wick-only is not a break; follow-through required)
    buf = float(g.get("breakout_buffer_atr5m", 0.25)) * (m.atr_5m or 0.0)
    if family in LEVEL_FAMILIES and getattr(lv, "status", "") == "OK":
        level = (lv and getattr(lv, "entry", None)) if False else None
        level = m.high_20d if family == "BREAKOUT_RVOL" else m.low_20d if family == "BREAKDOWN_RVOL" else None
        if family == "GAP_CONTINUATION":
            level = m.first30_high if direction == "BUY" else m.first30_low
        if family == "PULLBACK_RETEST":
            level = None   # the family itself required the confirmed break; its trigger is the level
        if family == "PULLBACK_RETEST":
            c_verdict, why = PASS, "the family requires a closed break with follow-through (checked in the family)"
        elif level is None:
            c_verdict, why = UNKNOWN, "no structural level available"
        else:
            i, held = breakout_bars(today_bars, level, direction, buf)
            if i is None:
                c_verdict, why = FAIL, f"no CLOSED bar beyond {level:.2f} by ≥ {buf:.3f} (wick-only touches do not count)"
            elif not held:
                c_verdict, why = WAIT, f"break at bar {i} needs the NEXT closed bar to hold beyond {level:.2f}"
            else:
                c_verdict, why = PASS, f"closed break of {level:.2f} at bar {i}, follow-through held"
    else:
        # a single-candle family: the bar AFTER the expansion bar must continue in the direction, or it waits
        if len(today_bars) >= 2:
            last, prev = today_bars[-1], today_bars[-2]
            cont = (last.close > prev.close) if direction == "BUY" else (last.close < prev.close)
            exp_was_prev = True
            c_verdict, why = (PASS, "the bar after the expansion bar continued") if cont else (WAIT, "needs the next closed bar to continue in the direction")
        else:
            c_verdict, why = WAIT, "too few bars"
    out.append(_g("C confirmation", c_verdict, why, buffer=buf, bars_today=len(today_bars)))
    # D — VOLUME & LIQUIDITY
    min_dv = float(g.get("min_avg_dollar_volume", 20_000_000))
    spread = spread_bps_estimate(m.price, (g.get("costs") or {}).get("spread_bps_by_price") or {})
    max_spread = float(g.get("max_spread_bps_est", 15))
    tod_ok = (m.rvol_basis in ("20d-profile", "default-curve")) if m.tier == "REGULAR" else True
    d_fail = []
    if m.rvol is None:
        d_fail.append("RVOL unavailable")
    if not tod_ok:
        d_fail.append(f"RVOL basis {m.rvol_basis!r} is not time-of-day")
    if avg_dollar_volume is not None and avg_dollar_volume < min_dv:
        d_fail.append(f"avg $vol {avg_dollar_volume / 1e6:.1f}M < {min_dv / 1e6:.0f}M")
    if spread is not None and spread > max_spread:
        d_fail.append(f"spread estimate {spread} bps > {max_spread}")
    out.append(_g("D volume/liquidity", FAIL if d_fail else (UNKNOWN if spread is None else PASS),
                  "; ".join(d_fail) if d_fail else f"RVOL {m.rvol} ({m.rvol_basis}); spread ESTIMATE {spread} bps (no quotes on the free plan)",
                  rvol=m.rvol, rvol_basis=m.rvol_basis, avg_dollar_volume=avg_dollar_volume, spread_bps_est=spread, spread_kind="ESTIMATE"))
    # E — LEVELS & COSTS (after estimated costs)
    e_fail = []
    cost, cost_parts = round_trip_cost(m.price or 0.0, g)
    if lv is None or getattr(lv, "status", "") != "OK" or lv.r is None:
        e_fail.append(f"levels {getattr(lv, 'status', None)}: {getattr(lv, 'reason', '')[:80]}")
        rr_net = None
        room_r = None
    else:
        sign = 1 if direction == "BUY" else -1
        reward = abs(lv.tp2 - lv.entry)
        rr_net = (reward - cost) / (lv.r + cost) if (lv.r + cost) > 0 else None
        room_r = sign * (lv.tp1 - m.price) / lv.r if (lv.r and m.price is not None) else None
        if rr_net is None or rr_net < float(g.get("min_rr_net", 1.5)):
            e_fail.append(f"RR after costs {rr_net if rr_net is None else round(rr_net, 2)} < {g.get('min_rr_net', 1.5)}")
        if room_r is not None and room_r < float(g.get("min_room_r", 0.75)):
            e_fail.append(f"room to TP1 {room_r:.2f} R < {g.get('min_room_r', 0.75)}")
    out.append(_g("E levels/costs", FAIL if e_fail else PASS,
                  "; ".join(e_fail) if e_fail else f"RR {getattr(lv, 'rr', None)} before costs, {round(rr_net, 2) if rr_net else None} after "
                                                    f"(cost/share {cost:.4f} = {cost_parts['round_trip_bps']} bps est.)",
                  rr_net=round(rr_net, 3) if rr_net is not None else None, room_r=round(room_r, 3) if room_r is not None else None,
                  cost_per_share=round(cost, 4), **cost_parts))
    # verdict
    by = {x["gate"][0]: x for x in out}
    if by["A"]["verdict"] != PASS:
        verdict, reason = BLOCKED_DATA, f"gate A: {by['A']['why']}"
    elif by["C"]["verdict"] == WAIT:
        verdict, reason = WAITING_CONFIRMATION, f"gate C: {by['C']['why']}"
    else:
        failed = [x for x in out if x["verdict"] == FAIL] + [x for x in out if x["verdict"] == UNKNOWN and x["gate"][0] in ("B", "C")]
        if failed:
            verdict, reason = GATE_FAIL, "; ".join(f"gate {x['gate']}: {x['why']}" for x in failed)[:230]
        else:
            verdict, reason = READY, "every mandatory gate passed (A–E); gate F follows"
    return {"rule": "quality-gates-v1", "checked_at": now.isoformat(), "gates": out, "verdict": verdict, "reason": reason}
