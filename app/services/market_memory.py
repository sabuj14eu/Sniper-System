"""📦 MARKET-STATE MEMORY (v4.2, user specification).

The Daily Brief's real product is not prose — it is a clean, immutable,
machine-readable record of what the market looked like BEFORE anything
happened. That record is what can teach the system later:

    structured snapshots + resolved outcomes
        → evidence tables → statistics → ML → shadow v7 → deployment

No shortcut, and no AI anywhere on that path. This module holds three
things and nothing else:

  1. `record_snapshot` — write the information state, once.
  2. A hard IMMUTABILITY GUARD — SQLAlchemy refuses to update any
     information-state column of a stored snapshot. A 19:00 record that
     said `news=LOW, scenario=RANGE, price=4390` must still say that after
     20:00 proves otherwise, or every future statistic is contaminated by
     look-ahead.
  3. `resolve_snapshots` — fills the OUTCOME columns, and only after the
     observation window has fully closed. Never a prediction: a
     measurement of what price actually did, by fixed rules.

Nothing here decides, gates, orders or executes anything.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import (FROZEN_SNAPSHOT_FIELDS,  # noqa: F401
                                OUTCOME_SNAPSHOT_FIELDS, Candle, MarketBrief,
                                MarketSnapshot, SnapshotImmutable)
from app.models.user import utcnow
from app.services.market_time import aware, closed_only

OUTCOME_RULESET = "snapshot-outcome-v1"
OBSERVATION_H = 24          # how long a daily/session brief is watched for
GIVE_UP_DAYS = 7            # after this, a snapshot with no candles is closed

# The immutability guard itself lives next to the table in models/trading.py
# so it is registered by importing the MODEL — no service import can be
# forgotten and quietly leave history editable.
FROZEN_FIELDS = FROZEN_SNAPSHOT_FIELDS
OUTCOME_FIELDS = OUTCOME_SNAPSHOT_FIELDS


# ----------------------------------------------------------------- record

def record_snapshot(db: Session, brief: dict, row: MarketBrief) -> MarketSnapshot:
    """Persist the machine-readable state behind one brief. Same facts the
    brief was built from — never the AI's words, which are evidence of
    nothing."""
    f = brief["facts"]
    scen = brief["scenarios"]
    bull, bear = scen.get("bull") or {}, scen.get("bear") or {}
    structures = {s["tf"]: s["structure"] for s in (f.get("structures") or [])}
    nar = brief["narration"]
    validation = {"GROUNDED": "PASSED", "REJECTED": "FAILED"}.get(
        (nar.get("grounding") or {}).get("verdict", ""),
        (nar.get("grounding") or {}).get("verdict", "NOT_CONFIGURED"))
    prev = (db.query(MarketSnapshot)
            .filter(MarketSnapshot.symbol == brief["symbol"])
            .order_by(MarketSnapshot.timestamp_utc.desc()).first())
    snap = MarketSnapshot(
        symbol=brief["symbol"], session=brief["session"],
        brief_type=brief["kind"], brief_id=row.id,
        previous_snapshot_id=prev.id if prev else None,
        snapshot_fingerprint=brief.get("fingerprint") or "",
        current_price=brief["price"], price_timestamp=brief.get("price_ts"),
        atr_by_tf=f.get("atr_by_tf") or {},
        structure_15m=structures.get("15m", ""),
        structure_1h=structures.get("1h", ""),
        structure_4h=structures.get("4h", ""),
        bias=f.get("bias") or "UNKNOWN",
        news_state=f.get("news_risk") or "UNKNOWN",
        data_freshness=brief["data_state"],
        macro=f.get("macro") or {}, news_events=brief.get("news") or [],
        levels=f.get("levels") or [],
        scenario=scen.get("current") or "UNKNOWN",
        bullish_trigger=bull.get("trigger"), bearish_trigger=bear.get("trigger"),
        bullish_targets=bull.get("targets") or [],
        bearish_targets=bear.get("targets") or [],
        bullish_invalidation=(bull.get("invalidation") or "")[:160],
        bearish_invalidation=(bear.get("invalidation") or "")[:160],
        ai_model=nar.get("model") or "", prompt_version=nar.get("prompt_version") or "",
        ai_validation=validation, narrative_source=nar.get("source") or "TEMPLATE",
        observation_h=OBSERVATION_H,
        outcome=None, resolved_at=None)          # outcome CANNOT exist yet
    db.add(snap)
    db.commit()
    return snap


# ---------------------------------------------------------------- resolve

def _bars_after(db: Session, symbol: str, start, end) -> list:
    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == "15m",
                    Candle.ts > start, Candle.ts <= end)
            .order_by(Candle.ts).all())
    return closed_only(rows, "15m")


def measure(snap: MarketSnapshot, bars: list) -> dict:
    """What price DID during the observation window. Fixed rules, applied
    identically to every snapshot; no scoring, no opinion, no R."""
    atr = (snap.atr_by_tf or {}).get("15m")
    price = snap.current_price
    out = {"outcome": "NO_MEANINGFUL_MOVE", "detail": {}, "mfe_atr": None,
           "mae_atr": None, "time_to_event_min": None}
    if not bars or price is None:
        out["outcome"] = "NO_DATA"
        return out
    hi = max(b.high for b in bars)
    lo = min(b.low for b in bars)
    if atr:
        out["mfe_atr"] = round((hi - price) / atr, 2)
        out["mae_atr"] = round((lo - price) / atr, 2)
    t0 = aware(snap.timestamp_utc)

    def _first(pred):
        for b in bars:
            if pred(b):
                return int((aware(b.ts) - t0).total_seconds() // 60)
        return None

    bt, st = snap.bullish_trigger, snap.bearish_trigger
    bull_min = _first(lambda b: bt is not None and b.high >= bt)
    bear_min = _first(lambda b: st is not None and b.low <= st)
    bull_tgt = snap.bullish_targets[0] if snap.bullish_targets else None
    bear_tgt = snap.bearish_targets[0] if snap.bearish_targets else None
    tgt_up = _first(lambda b: bull_tgt is not None and b.high >= bull_tgt)
    tgt_dn = _first(lambda b: bear_tgt is not None and b.low <= bear_tgt)
    out["detail"] = {"bull_trigger_min": bull_min, "bear_trigger_min": bear_min,
                     "bull_target_min": tgt_up, "bear_target_min": tgt_dn,
                     "high": hi, "low": lo, "close": bars[-1].close,
                     "bars": len(bars)}

    # First event wins, and reaching a target implies its trigger was passed.
    events = [(tgt_up, "BULL_TARGET_REACHED"), (tgt_dn, "BEAR_TARGET_REACHED"),
              (bull_min, "BULL_TRIGGER_FILLED"), (bear_min, "BEAR_TRIGGER_FILLED")]
    live = sorted([(m, name) for m, name in events if m is not None])
    if live:
        # the earliest minute, targets ranked above triggers on a tie
        first_min = live[0][0]
        same = [name for m, name in live if m == first_min]
        rank = ["BULL_TARGET_REACHED", "BEAR_TARGET_REACHED",
                "BULL_TRIGGER_FILLED", "BEAR_TRIGGER_FILLED"]
        out["outcome"] = sorted(same, key=rank.index)[0]
        out["time_to_event_min"] = first_min
    return out


def resolve_snapshots(db: Session, limit: int = 200) -> int:
    """Fill outcomes for snapshots whose observation window has CLOSED.
    A snapshot inside its window is left alone — writing an outcome early
    is exactly the look-ahead this table exists to prevent."""
    now = utcnow()
    rows = (db.query(MarketSnapshot)
            .filter(MarketSnapshot.outcome.is_(None))
            .order_by(MarketSnapshot.timestamp_utc).limit(limit).all())
    done = 0
    for snap in rows:
        t0 = aware(snap.timestamp_utc)
        end = t0 + timedelta(hours=snap.observation_h or OBSERVATION_H)
        if now < end:
            continue                                  # window still open
        bars = _bars_after(db, snap.symbol, t0, end)
        m = measure(snap, bars)
        if m["outcome"] == "NO_DATA" and now < t0 + timedelta(days=GIVE_UP_DAYS):
            continue                                  # candles may still arrive
        snap.outcome = ("WINDOW_EXPIRED_NO_DATA" if m["outcome"] == "NO_DATA"
                        else m["outcome"])
        snap.outcome_detail = m["detail"]
        snap.mfe_atr, snap.mae_atr = m["mfe_atr"], m["mae_atr"]
        snap.time_to_event_min = m["time_to_event_min"]
        snap.outcome_ruleset = OUTCOME_RULESET
        snap.resolved_at = now
        done += 1
    if done:
        db.commit()
    return done


# ------------------------------------------------------------- read model

def memory_stats(db: Session) -> dict:
    """Honest progress read-out for the desk: how much state memory exists,
    how much of it is resolved, and what the transitions look like so far.
    Counts only — no interpretation, no edge claimed."""
    from sqlalchemy import func

    total = db.query(func.count(MarketSnapshot.id)).scalar() or 0
    resolved = (db.query(func.count(MarketSnapshot.id))
                .filter(MarketSnapshot.outcome.isnot(None)).scalar() or 0)
    by_scenario = (db.query(MarketSnapshot.scenario, func.count(MarketSnapshot.id))
                   .group_by(MarketSnapshot.scenario)
                   .order_by(func.count(MarketSnapshot.id).desc()).all())
    by_outcome = (db.query(MarketSnapshot.outcome, func.count(MarketSnapshot.id))
                  .filter(MarketSnapshot.outcome.isnot(None))
                  .group_by(MarketSnapshot.outcome)
                  .order_by(func.count(MarketSnapshot.id).desc()).all())
    return {"total": total, "resolved": resolved, "open": total - resolved,
            "observation_h": OBSERVATION_H, "ruleset": OUTCOME_RULESET,
            "by_scenario": [{"scenario": s or "UNKNOWN", "n": n}
                            for s, n in by_scenario],
            "by_outcome": [{"outcome": o, "n": n} for o, n in by_outcome],
            "note": "counts only — Phase 2 reads this table, nothing here "
                    "claims an edge or decides anything"}
