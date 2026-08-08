"""Scanner Outcome Tracking — what happened AFTER each observation.

Turns stored ScanObservations into research evidence: forward return at
+15m / +1h / +4h / +1d, measured strictly from CLOSED candles that exist
after the observation timestamp. Constitutional constraints:
  - computed after the fact; nothing here looks forward at scan time;
  - outcomes are stored permanently and never recomputed once written;
  - this is research evidence, NEVER an execution signal — no code path
    from here reaches orders, signals, or dispatch (none exists);
  - insufficient samples are marked honestly (Evidence Law: n<20 is luck).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import Candle, ScanObservation
from app.models.user import utcnow
from app.services.market_time import TF_SECONDS, aware

HORIZONS = [("15m", 900), ("1h", 3600), ("4h", 14400), ("1d", 86400)]
OUTCOME_TF = "15m"           # measurement feed: finest canonical timeframe
_TF_SEC = TF_SECONDS[OUTCOME_TF]
LOW_SAMPLE_N = 20            # Evidence Law: below this it's luck, say so
GIVE_UP_AFTER = timedelta(days=5)  # no measurement feed at all -> no_data


def _direction(zone: str) -> int:
    z = (zone or "").upper()
    return 1 if "BUY" in z else -1 if "SELL" in z else 0


def _bars_window(db: Session, symbol: str, t0: datetime) -> list[Candle]:
    lo = t0 - timedelta(seconds=3 * _TF_SEC)
    hi = t0 + timedelta(seconds=86400 + 4 * _TF_SEC)
    return (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == OUTCOME_TF,
                                    Candle.ts >= lo, Candle.ts <= hi)
            .order_by(Candle.ts.asc()).all())


def _price_at(bars: list[Candle], target: datetime, now: datetime):
    """Close of the bar containing `target`; if the market was closed there,
    the last close before it (price frozen is the truth). Returns None while
    the answer isn't knowable yet from closed bars."""
    containing = last_before = None
    for c in bars:
        ts = aware(c.ts)
        end = ts + timedelta(seconds=_TF_SEC)
        if end <= target:
            last_before = c
        elif ts <= target:
            containing = c
    if containing is not None:
        return float(containing.close)
    if now >= target + timedelta(seconds=3 * _TF_SEC):
        # Horizon passed and no bar covered it -> market was closed; the
        # last known close IS the price at that time.
        return float(last_before.close) if last_before is not None else None
    return None  # still forming / not ingested yet -> stay pending


def compute_outcomes(db: Session, now: datetime | None = None, limit: int = 300) -> int:
    """Fill in any horizons that have become answerable. Idempotent and
    append-only: a horizon, once written, is never recomputed."""
    now = aware(now) if now else utcnow()
    pending = (db.query(ScanObservation)
               .filter(ScanObservation.outcome_status.in_(("pending", "partial")))
               .order_by(ScanObservation.id.asc()).limit(limit).all())
    touched = 0
    bars_cache: dict = {}
    for obs in pending:
        t0 = aware(obs.created_at)
        out = dict(obs.outcomes or {})
        key = (obs.symbol, t0.strftime("%Y%m%d%H"))
        if key not in bars_cache:
            bars_cache[key] = _bars_window(db, obs.symbol, t0)
        bars = bars_cache[key]

        baseline = out.get("baseline") or obs.snapshot.get("last_close")
        if not baseline:
            prior = [c for c in bars if aware(c.ts) + timedelta(seconds=_TF_SEC) <= t0]
            baseline = float(prior[-1].close) if prior else None
        if not baseline:
            if now - t0 > GIVE_UP_AFTER:
                obs.outcome_status = "no_data"
                touched += 1
            continue
        out.setdefault("baseline", round(float(baseline), 6))

        direction = _direction(obs.zone)
        atr = obs.snapshot.get("atr")
        changed = False
        for name, sec in HORIZONS:
            if name in out:
                continue
            target = t0 + timedelta(seconds=sec)
            if now < target:
                continue  # horizon not reached yet
            price = _price_at(bars, target, now)
            if price is None:
                if now - target > GIVE_UP_AFTER:
                    out[name] = {"pct": None, "note": "no data"}
                    changed = True
                continue
            pct = (price - baseline) / baseline * 100.0
            rec = {"pct": round(pct, 4), "price": round(price, 6),
                   "fav": round(pct * direction, 4) if direction else None,
                   "r": round((price - baseline) / atr * direction, 3)
                   if direction and atr else None}
            out[name] = rec
            changed = True

        done = sum(1 for name, _ in HORIZONS if name in out)
        new_status = ("complete" if done == len(HORIZONS)
                      else "partial" if done else obs.outcome_status)
        if changed or new_status != obs.outcome_status:
            obs.outcomes = out
            obs.outcome_status = new_status
            touched += 1
    if touched:
        db.commit()
    return touched


def aggregate_outcomes(db: Session, user_id: int) -> list[dict]:
    """Per (scan, zone) research table: n, avg favorable move and win rate
    per horizon. LOW SAMPLE below n=20 — never presented as edge."""
    rows = (db.query(ScanObservation)
            .filter(ScanObservation.user_id == user_id,
                    ScanObservation.outcome_status.in_(("partial", "complete")))
            .all())
    groups: dict = {}
    for obs in rows:
        g = groups.setdefault((obs.scan_name, obs.zone or "—"), {
            "scan": obs.scan_name, "zone": obs.zone or "—", "n": 0,
            "horizons": {name: {"favs": []} for name, _ in HORIZONS}})
        g["n"] += 1
        for name, _ in HORIZONS:
            rec = (obs.outcomes or {}).get(name) or {}
            if rec.get("fav") is not None:
                g["horizons"][name]["favs"].append(rec["fav"])
    result = []
    for g in groups.values():
        for name, _ in HORIZONS:
            favs = g["horizons"][name].pop("favs")
            h = g["horizons"][name]
            h["n"] = len(favs)
            h["avg_fav"] = round(sum(favs) / len(favs), 3) if favs else None
            h["win_rate"] = round(100 * sum(1 for f in favs if f > 0) / len(favs)) if favs else None
        g["low_sample"] = g["n"] < LOW_SAMPLE_N
        result.append(g)
    result.sort(key=lambda g: -g["n"])
    return result
