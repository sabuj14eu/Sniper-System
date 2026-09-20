"""🟩 Autonomous Bot lane — independent candidate discovery (v3.0).

PAPER / RESEARCH ONLY. This engine reads the SAME frozen DecisionSnapshot
as every other lane and independently proposes a pending-order candidate
per asset — WITHOUT requiring a Pine/brain signal. It exists to answer
one question with evidence: does independent discovery find edge that
Pine misses? It never executes, never touches the planner, never becomes
READY, and is displayed/recorded strictly as a research lane.

Deterministic rules (v1, disclosed on every candidate; do not tune
silently — a rule change is a new engine version):
  - HARD GATES (all Freshness Law protections kept):
      candles LIVE · news != HIGH · ATR + structural levels present ·
      no bias conflict with the proposed direction · R:R >= MIN_RR.
  - SETUP (structure pullback, with-trend by construction):
      HH/HL → BUY LIMIT at recent_low,  SL = recent_low − SL_ATR·ATR,
               TP1 = recent_high, TP2 = recent_high + 1·ATR
      LH/LL → SELL LIMIT at recent_high, SL = recent_high + SL_ATR·ATR,
               TP1 = recent_low,  TP2 = recent_low − 1·ATR
      MIXED → no candidate (never manufactured).
  - SCORE = snapshot tradeability (computed, visible components).
Every number is a stored structural level or fixed ATR arithmetic from
the snapshot — nothing invented, ever.
"""
from __future__ import annotations

from app.services.precision import px_round

ENGINE_VERSION = "auto-v1"
MIN_RR = 1.0
SL_ATR = 1.0


def autonomous_candidate(ds: dict) -> dict:
    """One asset's independent verdict from ONE DecisionSnapshot.
    Returns a candidate dict (direction BUY/SELL) or a WAIT dict with the
    exact reason codes — never a manufactured entry."""
    sym = ds["meta"]["symbol"]
    base = {"engine": ENGINE_VERSION, "symbol": sym,
            "session": ds["meta"]["session"],
            "snapshot_fingerprint": ds.get("fingerprint"),
            "ts": ds["meta"]["ts"]}
    reasons = []
    m = ds["market"]
    levels = m.get("levels") or {}
    if ds["freshness"]["candles"]["state"] != "LIVE":
        reasons.append("DATA_STALE")
    if ds["news"]["risk"] == "HIGH":
        reasons.append("NEWS_HIGH")
    atr = levels.get("atr")
    r_high, r_low = levels.get("recent_high"), levels.get("recent_low")
    if not atr or r_high is None or r_low is None:
        reasons.append("NO_LEVELS")
    structure = m.get("structure")
    if reasons:
        return {**base, "decision": "WAIT", "reasons": reasons}
    if structure == "HH/HL":
        direction, entry = "BUY", r_low
        sl = entry - SL_ATR * atr
        tp1, tp2 = r_high, r_high + atr
        order_type = "BUY LIMIT"
    elif structure == "LH/LL":
        direction, entry = "SELL", r_high
        sl = entry + SL_ATR * atr
        tp1, tp2 = r_low, r_low - atr
        order_type = "SELL LIMIT"
    else:
        # v5.25 — MIXED (measured) and UNKNOWN (unmeasured) are two facts;
        # the reason code now says which. The gate itself is unchanged.
        from app.services.structure import reason_for

        return {**base, "decision": "WAIT", "reasons": [reason_for(structure)]}
    bias = m.get("validated_bias")
    if bias and ((direction == "BUY" and bias == "bearish")
                 or (direction == "SELL" and bias == "bullish")):
        return {**base, "decision": "WAIT", "reasons": ["BIAS_CONFLICT"],
                "note": f"structure says {direction} but validated bias is {bias}"}
    # v3.21: record how far the entry sat from price WHEN THE DECISION WAS
    # MADE. Without this stored number, "is 6 ATR too far?" can only ever be
    # answered by opinion — with it, the threshold is chosen from evidence.
    last_close = m.get("last_close")
    entry_dist_atr = (round(abs(last_close - entry) / atr, 2)
                      if last_close is not None and atr else None)
    risk = abs(entry - sl)
    rr1 = round(abs(tp1 - entry) / risk, 2) if risk > 0 else None
    if not rr1 or rr1 < MIN_RR:
        return {**base, "decision": "WAIT", "reasons": ["RR_TOO_LOW"],
                "note": f"R:R {rr1} < minimum {MIN_RR}"}
    return {
        **base, "decision": direction, "order_type": order_type,
        "entry": px_round(entry, sym), "sl": px_round(sl, sym),
        "tp1": px_round(tp1, sym), "tp2": px_round(tp2, sym),
        "rr1": rr1,
        "rr2": round(abs(tp2 - entry) / risk, 2) if risk > 0 else None,
        "score": m.get("tradeability"),
        "entry_dist_atr": entry_dist_atr,
        "structure": structure, "atr": atr,
        # v5.25 — ATR vintage rides with every ATR-derived level
        "atr_tf": "15m", "atr_vintage_ts": m.get("last_bar_ts"),
        "vwap_dist_atr": m.get("vwap_dist_atr"),
        "news": ds["news"]["risk"],
        "freshness": {k: ds["freshness"][k]["state"] for k in ds["freshness"]},
        "reasons": ["STRUCTURE_PULLBACK", f"RR>={MIN_RR}", "WITH_TREND"],
        "why": (f"{structure} pullback: {order_type} at structural "
                f"{'swing low' if direction == 'BUY' else 'swing high'}, "
                f"SL {SL_ATR} ATR beyond it, TP at the opposite structural level"),
    }
