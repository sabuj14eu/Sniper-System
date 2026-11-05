"""Visible order-book evidence at a moment. Temporary by nature: a resting
order can be cancelled; nothing here is a wall, a block or an institution."""
from __future__ import annotations

from datetime import datetime

from cryptohunter.clock import aware
from cryptohunter.models import ChBookSnapshot


def analyse(depth, band_pct: float = 0.5) -> dict:
    if depth is None or not depth.bids or not depth.asks:
        return {"status": "UNAVAILABLE", "why": "no depth snapshot"}
    bid, ask = depth.bids[0][0], depth.asks[0][0]
    if bid <= 0 or ask < bid:
        return {"status": "UNAVAILABLE", "why": f"crossed or empty book bid={bid} ask={ask}"}
    mid = (bid + ask) / 2
    lo, hi = mid * (1 - band_pct / 100), mid * (1 + band_pct / 100)
    bid_q = sum(p * q for p, q in depth.bids if p >= lo)
    ask_q = sum(p * q for p, q in depth.asks if p <= hi)
    imb = (bid_q - ask_q) / (bid_q + ask_q) if (bid_q + ask_q) > 0 else None
    return {"status": "OK", "best_bid": bid, "best_ask": ask, "spread_bps": round((ask - bid) / mid * 1e4, 3),
            "bid_depth_quote": round(bid_q, 2), "ask_depth_quote": round(ask_q, 2), "imbalance": round(imb, 4) if imb is not None else None,
            "band_pct": band_pct, "levels": min(len(depth.bids), len(depth.asks)), "last_update_id": depth.last_update_id,
            "fetched_at": aware(depth.received_at).isoformat() if depth.received_at else None}


def store(db, symbol: str, a: dict, source: str, run_id: str, fetched_at: datetime) -> ChBookSnapshot | None:
    if a.get("status") != "OK":
        return None
    row = ChBookSnapshot(symbol=symbol, fetched_at=aware(fetched_at), last_update_id=a.get("last_update_id"), best_bid=a["best_bid"],
                         best_ask=a["best_ask"], spread_bps=a["spread_bps"], bid_depth_quote=a["bid_depth_quote"],
                         ask_depth_quote=a["ask_depth_quote"], imbalance=a["imbalance"], band_pct=a["band_pct"], levels=a["levels"],
                         source=source, run_id=run_id)
    db.add(row)
    return row
