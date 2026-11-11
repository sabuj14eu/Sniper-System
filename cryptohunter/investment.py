"""Long-term investment RESEARCH support — not the intraday scanner, not
advice, not a recommendation of capital. Reads STORED daily candles
and the latest universe row; computes what the exchange's own data
can honestly support (liquidity, realised volatility, drawdowns, a
200-day reference, analytical accumulation zones) and marks everything
else UNAVAILABLE with the reason, instead of inventing tokenomics,
supply, unlocks, adoption or announcements.

An intraday signal never becomes a thesis: nothing here reads the
signal tables, and a test asserts it.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter.candles import load_candles
from cryptohunter.clock import aware
from cryptohunter.indicators import ema, max_drawdown, realized_vol_annualized, swings
from cryptohunter.models import ChThesisRevision, ChUniverse, ChWatchlist

HORIZONS = ("SHORT_WATCH", "MEDIUM", "LONG")
VERDICTS = ("FURTHER_RESEARCH", "WATCHLIST", "NOT_RECOMMENDED_NOW")
UNAVAILABLE_CRITERIA = [
    ("asset_purpose", "Asset purpose and utility", "QUALITATIVE — entered in the thesis by the researcher; not computed"),
    ("network_activity", "Network activity and adoption", "UNAVAILABLE — no on-chain / adoption data provider is configured (none purchased); not invented"),
    ("supply_dilution", "Token supply and dilution", "UNAVAILABLE — supply schedules are not served by Binance market data; no provider configured; not invented"),
    ("unlock_concentration", "Concentration and unlock risk", "UNAVAILABLE — requires a tokenomics / holder-distribution source; none configured; not invented"),
    ("security_governance", "Security, governance and protocol risk", "QUALITATIVE — entered in the thesis; not computed"),
    ("competitive_position", "Competitive position", "QUALITATIVE — entered in the thesis; not computed"),
    ("cycle_dependence", "Dependence on market cycles", "PARTIAL — the drawdown history below is the only measured input; interpretation is the researcher's"),
]


def _liquidity_class(qv: float | None, liquid_floor: float) -> str:
    if qv is None:
        return "UNKNOWN"
    return "HIGH" if qv >= liquid_floor * 10 else "MEDIUM" if qv >= liquid_floor else "LOW"


def _vol_class(v: float | None) -> str:
    if v is None:
        return "UNKNOWN"
    return "LOW" if v < 0.5 else "MEDIUM" if v < 1.0 else "HIGH" if v < 1.6 else "EXTREME"


def research(db: Session, symbol: str, now: datetime, cfg: dict) -> dict:
    """Everything the page shows for one asset, each item tagged VERIFIED (exchange data), ESTIMATE (an
    analytical construction from that data) or UNAVAILABLE / QUALITATIVE."""
    now = aware(now)
    icfg = cfg.get("investment") or {}
    daily = load_candles(db, symbol, "1d")
    daily = [c for c in daily if c.close_time <= now]
    uni = db.query(ChUniverse).filter(ChUniverse.symbol == symbol).order_by(ChUniverse.built_at.desc()).first()
    items: list[dict] = []
    out = {"symbol": symbol, "asset": symbol[:-4] if symbol.endswith("USDT") else symbol, "market": "BINANCE_SPOT", "as_of": now.isoformat(),
           "disclaimer": "research support only — not individualised financial advice, no guarantee of suitability or return; zones are analytical estimates, not guaranteed support"}
    if not daily:
        out.update({"data_confidence": "NONE", "criteria": items + [{"key": k, "label": lb, "status": "UNAVAILABLE", "value": None, "note": n} for k, lb, n in UNAVAILABLE_CRITERIA],
                    "verdict": "NOT_RECOMMENDED_NOW", "verdict_reason": "DATA UNAVAILABLE — no stored daily candles for this pair (run the history job); nothing is estimated from nothing",
                    "history_days": 0, "zones": [], "last_candle": None})
        return out
    closes = [c.close for c in daily]
    first, last = daily[0], daily[-1]
    days = round((last.close_time - first.open_time).total_seconds() / 86400, 1)
    data_age_h = round((now - last.close_time).total_seconds() / 3600, 1)
    items.append({"key": "price", "label": "Last daily close", "status": "VERIFIED", "value": last.close, "note": f"closed 1d candle {last.open_time:%Y-%m-%d} (source {last.source}); {data_age_h} h old"})
    items.append({"key": "history", "label": "Stored daily history", "status": "VERIFIED", "value": days, "note": f"{len(daily)} closed 1d candles from {first.open_time:%Y-%m-%d}; nothing before that is known here"})
    qv = uni.quote_volume_24h if uni else None
    liq = _liquidity_class(qv, float(icfg.get("min_quote_volume_24h_liquid", 50_000_000)))
    items.append({"key": "liquidity", "label": "Liquidity (24h quote volume, last universe snapshot)", "status": "VERIFIED" if qv is not None else "UNAVAILABLE",
                  "value": qv, "note": f"class {liq}; spread {uni.spread_bps if uni else None} bps at snapshot {aware(uni.built_at):%Y-%m-%d %H:%M}Z" if uni else "no universe snapshot holds this pair"})
    v30 = realized_vol_annualized(closes[-31:]) if len(closes) >= 31 else None
    v365 = realized_vol_annualized(closes[-366:]) if len(closes) >= 60 else None
    items.append({"key": "volatility", "label": "Realised volatility (annualised, daily closes)", "status": "VERIFIED" if v365 or v30 else "UNAVAILABLE",
                  "value": {"30d": round(v30, 3) if v30 else None, "1y": round(v365, 3) if v365 else None}, "note": f"class {_vol_class(v365 or v30)} (1y window where available)"})
    dd = max_drawdown(closes)
    items.append({"key": "drawdown", "label": "Drawdown history (stored closes)", "status": "VERIFIED", "value": dd,
                  "note": f"max drawdown {dd['max_drawdown_pct']}% peak {daily[dd['peak_index']].open_time:%Y-%m-%d} → trough {daily[dd['trough_index']].open_time:%Y-%m-%d}; "
                          f"now {dd['current_drawdown_pct']}% below the highest stored close"})
    e200 = ema(closes, 200) if len(closes) >= 200 else None
    items.append({"key": "ema200", "label": "200-day EMA reference", "status": "VERIFIED" if e200 else "UNAVAILABLE", "value": round(e200, 8) if e200 else None,
                  "note": "price vs the 200-day EMA: " + (f"{(last.close / e200 - 1) * 100:+.1f}%" if e200 else "fewer than 200 daily closes stored")})
    ret = {}
    for label, n in (("30d", 30), ("90d", 90), ("1y", 365)):
        if len(closes) > n:
            ret[label] = round((closes[-1] / closes[-1 - n] - 1) * 100, 2)
    items.append({"key": "returns", "label": "Trailing returns (closes)", "status": "VERIFIED" if ret else "UNAVAILABLE", "value": ret, "note": "past returns are not forecasts"})
    # analytical accumulation zones: weekly pivot lows below the price, the 200-day EMA, the max-drawdown trough — ESTIMATES
    zones = []
    weekly = []
    for i in range(0, len(daily) - 6, 7):
        g = daily[i:i + 7]
        weekly.append(type("W", (), {"high": max(c.high for c in g), "low": min(c.low for c in g), "open_time": g[0].open_time})())
    _, lows = swings(weekly, 2, 2)
    for idx, lv in lows[-4:]:
        if lv < last.close:
            zones.append({"zone": round(lv, 8), "method": f"weekly pivot low of {weekly[idx].open_time:%Y-%m-%d}", "status": "ESTIMATE", "pct_below": round((lv / last.close - 1) * 100, 1)})
    if e200 and e200 < last.close:
        zones.append({"zone": round(e200, 8), "method": "200-day EMA", "status": "ESTIMATE", "pct_below": round((e200 / last.close - 1) * 100, 1)})
    zones = sorted(zones, key=lambda z: -z["zone"])[:4]
    for k, lb, note in UNAVAILABLE_CRITERIA:
        items.append({"key": k, "label": lb, "status": "UNAVAILABLE" if note.startswith("UNAVAILABLE") else "QUALITATIVE" if note.startswith("QUALITATIVE") else "PARTIAL", "value": None, "note": note})
    conf = "HIGH" if (days >= 365 and liq in ("HIGH", "MEDIUM") and data_age_h <= 48) else "MEDIUM" if (days >= 180 and liq != "UNKNOWN") else "LOW"
    vol_cls = _vol_class(v365 or v30)
    if liq == "LOW" or conf == "LOW":
        verdict, why = "NOT_RECOMMENDED_NOW", f"liquidity {liq} / data confidence {conf} — not enough verified evidence for further work now"
    elif vol_cls in ("HIGH", "EXTREME") or (dd["current_drawdown_pct"] is not None and dd["current_drawdown_pct"] < -60):
        verdict, why = "WATCHLIST", f"volatility {vol_cls}, current drawdown {dd['current_drawdown_pct']}% — monitor; fundamentals UNAVAILABLE here"
    else:
        verdict, why = "FURTHER_RESEARCH", f"liquidity {liq}, volatility {vol_cls}, confidence {conf} — suitable for further research; fundamentals must come from the researcher"
    out.update({"data_confidence": conf, "criteria": items, "zones": zones, "liquidity_class": liq, "volatility_class": vol_cls, "history_days": days,
                "last_candle": last.open_time.isoformat(), "verdict": verdict, "verdict_reason": why,
                "verdict_rule": "liquidity LOW or confidence LOW → NOT_RECOMMENDED_NOW; volatility HIGH/EXTREME or drawdown < −60% → WATCHLIST; else FURTHER_RESEARCH (research-suitability only)"})
    return out


def add_or_revise(db: Session, user_id: int, asset: str, symbol: str, horizon: str, thesis: str, evidence: str, risks: str, invalidation: str,
                  verdict: str, reason: str, actor: str, now: datetime, research_snapshot: dict | None, cfg: dict) -> tuple[ChWatchlist, ChThesisRevision]:
    now = aware(now)
    horizon = horizon if horizon in HORIZONS else "LONG"
    verdict = verdict if verdict in VERDICTS else "FURTHER_RESEARCH"
    cadence = int(((cfg.get("investment") or {}).get("horizons") or {}).get(horizon, 30))
    item = db.query(ChWatchlist).filter_by(user_id=user_id, asset=asset).first()
    if item is None:
        item = ChWatchlist(user_id=user_id, asset=asset, symbol=symbol, horizon=horizon, verdict=verdict, review_every_days=cadence,
                           next_review_at=now + timedelta(days=cadence), current_seq=0, created_at=now, updated_at=now)
        db.add(item)
        db.flush()
        reason = reason or "original thesis"
    item.horizon, item.verdict, item.review_every_days = horizon, verdict, cadence
    item.next_review_at, item.updated_at, item.symbol = now + timedelta(days=cadence), now, symbol or item.symbol
    item.current_seq += 1
    rev = ChThesisRevision(watchlist_id=item.id, seq=item.current_seq, thesis=thesis, evidence=evidence, risks=risks, invalidation=invalidation,
                           horizon=horizon, verdict=verdict, reason=(reason or "revised")[:240], research=research_snapshot or {}, actor=actor, created_at=now)
    db.add(rev)
    db.flush()
    return item, rev


def revisions(db: Session, item: ChWatchlist) -> list[ChThesisRevision]:
    return db.query(ChThesisRevision).filter_by(watchlist_id=item.id).order_by(ChThesisRevision.seq).all()
