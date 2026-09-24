"""🔗 DECISION CHAIN for every Trade Desk lane (v5.104, rule `decision-chain-v1`).

Shyam, 2026-09-24: "every desk lane must show exactly what counted toward
its verdict and what was only context." Transparency, not a new rule:
this module READS what the lane already computed and names it. It adds
no gate, moves no threshold, creates no engine, and never lets a
NOT-COUNTED input touch the lane's decision — the lane's own `validity`
and `reasons` are quoted, never re-derived.

COUNTED (the lane's actual gates, in the order they act):
  candles/close/ATR · structure · behaviour + entry model · council bias
  + freshness · calendar risk · exposure · verdict / row gate · the lane
  engine's own evidence cell.
NOT COUNTED (read, shown, never weighed): DXY · US02Y/US10Y · OIL ·
  headline direction · war/geopolitics · macro-event effect · any
  unvalidated relationship (VALIDATED_DIRECTIONS is empty).
HONESTY NOTES the reader must see: the desk lanes are pullback engines
  and do not gate on MT5 exposure (the structural panel's side verdicts
  do) — the exposure line says so rather than pretending; a lane's
  behaviour read is the 15m read shared by the asset, said so.
"""
from __future__ import annotations

RULE = "decision-chain-v1"


def lane_chain(lane: dict, view: dict, behaviour: dict | None, evidence: dict | None,
               mt5_state: str | None, combined: dict | None) -> dict:
    c = lane.get("c") or {}
    val = lane.get("validity") or {}
    bhv = behaviour or {}
    ev = evidence or {}
    sym = view.get("symbol")
    fr = view.get("snapshot", {}).get("freshness", {}) if isinstance(view.get("snapshot"), dict) else {}
    bias_age = (fr.get("bias") or {}).get("age_min")
    decision = c.get("decision") or "WAIT"
    from app.services.market_behaviour import MODEL_ROW

    model_row = MODEL_ROW.get(bhv.get("state"))
    counted = [
        f"candles {c.get('freshness') or c.get('feed_freshness') or '?'} · {c.get('tf', '?')} close {c.get('last_close', '?')} · ATR {c.get('atr', '?')}"
        + (f" · feed {c.get('feed_freshness')} {c.get('feed_age_min')}m" if c.get("feed_freshness") else ""),
        f"structure {c.get('structure') or 'UNKNOWN'} ({c.get('lookback', '?')}-bar) → {decision}",
        f"behaviour {bhv.get('state', 'UNKNOWN')} (15m read shared by {sym}) → model {bhv.get('model', 'none')}"
        + (f" → {model_row} row; this lane is a pullback engine (LIMIT), frozen — no engine change" if model_row else " → no entry model"),
        f"council bias {view.get('bias') or 'none (STALE or absent → not used)'}"
        + (f" · {round(bias_age / 60, 1)}h old, valid ≤ 24h" if bias_age is not None else ""),
        f"calendar news risk {view.get('news') or 'UNKNOWN'} (HIGH refuses)",
        (f"MT5 exposure {mt5_state}" if mt5_state else "MT5 exposure not read")
        + " — NOT a gate in this lane (validity-v1); the structural panel's side verdicts carry it",
        f"verdict {val.get('verdict', 'NO SETUP')} · lane gate {decision}"
        + (f" · reasons {', '.join(c.get('reasons') or [])}" if c.get("reasons") else "")
        + (f" · checks {sum(1 for x in (val.get('checks') or []) if x.get('ok'))}/{len(val.get('checks') or [])}" if val.get("checks") else ""),
        f"evidence {c.get('engine', '?')} × {bhv.get('state', 'UNKNOWN')} cell n={ev.get('n', 0)} {ev.get('status', 'INSUFFICIENT')}"
        + (f" {ev.get('expectancy')}R" if ev.get("expectancy") is not None else "") + " (never VALIDATED from the paper lane alone)",
    ]
    cc = combined or {}
    not_counted = [
        f"DXY {cc.get('dxy', 'not read')}",
        f"US10Y {cc.get('us10y', 'not read')} (council push; own 1d yield bars have no rule yet) · US02Y not read",
        f"OIL {cc.get('oil', 'not read')}",
        f"headline direction {cc.get('news', 'not read')}",
        f"war / geopolitics {cc.get('war', 'not read')}",
        f"macro event {cc.get('macro', 'not read')} → effect {cc.get('macro_effect', 'UNKNOWN')}",
        "validated relationships: NONE on record — every effect UNKNOWN; UNKNOWN never flips a verdict",
    ]
    return {"rule": RULE, "lane": lane.get("label"), "counted": counted, "not_counted": not_counted}
