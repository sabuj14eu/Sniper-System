"""Cost ESTIMATE of one finished trade, in basis points of the entry price, and in R.

  entry by LIMIT            -> maker fee, no spread crossed
  entry by STOP or MARKET   -> taker fee, the spread crossed once
  exit at a target (TP2)    -> maker fee (a resting limit), no spread crossed
  exit at the stop, or the mark-to-close at expiry -> taker fee, the spread crossed once
  slippage                  -> `slippage_bps_round_trip`, once per trade
  everything times `cost_multiplier` (results are reported at 1 and at 2)

One spread crossing is charged the WHOLE assumed spread (as cryptohunter/costs.py does: LIMIT entry pays the spread once
for its market exit, STOP entry twice). The spread itself is an ASSUMPTION from config, not a measurement.

net R = gross R - cost_bps / 1e4 * entry / |entry - SL|
"""
from __future__ import annotations


def cost_bps(entry_type: str, exit_kind: str, symbol: str, cfg: dict, multiplier: float = 1.0) -> float:
    maker, taker = cfg.get("maker_fee_bps"), cfg.get("taker_fee_bps")
    slip = cfg.get("slippage_bps_round_trip")
    spread = (cfg.get("spread_bps") or {}).get(symbol)
    if maker is None or taker is None or slip is None or spread is None:
        raise ValueError("fee, slippage or spread assumption missing from config — never assumed zero")
    if entry_type == "LIMIT":
        fee_in, cross_in = maker, 0
    elif entry_type in ("STOP", "MARKET"):
        fee_in, cross_in = taker, 1
    else:
        raise ValueError(entry_type)
    if exit_kind == "TP2":
        fee_out, cross_out = maker, 0
    elif exit_kind in ("SL", "EXPIRED_MTM"):
        fee_out, cross_out = taker, 1
    else:
        raise ValueError(exit_kind)
    return float(multiplier) * (fee_in + fee_out + slip + spread * (cross_in + cross_out))


def cost_r(bps: float, entry: float, sl: float) -> float:
    risk = abs(entry - sl)
    if not risk > 0:
        raise ValueError("no risk")
    return bps / 1e4 * entry / risk
