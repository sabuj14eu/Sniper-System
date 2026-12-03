"""📊 PHASE 1 — COLLECT (v4.0, docs/V7_SELF_DEPENDENCE_PLAN.md).

calculate → record → resolve. Nothing else. No learning, no decisions, no
thresholds. This service turns the deterministic Trade Desk into the
SENSOR of the V7 self-dependence project and fills the MEMORY it will
learn from.

What it records, every sweep, for EVERY tracked symbol × EVERY horizon
(scalp/intraday/session/swing) — including the WAITs, because a dataset of
only the setups that fired is a survivorship-biased lie:

    identity   symbol · engine · timeframe · lookback · closed bar · session
    decision   BUY/SELL/WAIT · order type · entry/SL/TP1/TP2 · R:R · reasons
    context    structure · ATR · entry distance in ATR · volatility ratio ·
               bias · news · regime · spread (UNKNOWN until the feed ships
               it — never guessed) · macro · snapshot fingerprint
    outcome    filled? · time to fill · MAE/MFE in R · final R ·
               invalidated-before-fill · NO-FILL · NO_DATA

IDEMPOTENT: one row per (symbol, engine, closed bar). Re-running a sweep
inserts nothing new — the candidate only changes when a bar closes.

RULE FREEZE: the engines are untouched. `resolve_detailed` REUSES the lab's
frozen outcome semantics (trigger-first, same-bar SL-first, R units, no
costs) and only ADDS measurements around them; a test asserts it agrees
with `ai_analyst._resolve` on every outcome and R. The one declared
difference is the horizon, which scales with the timeframe and is stamped
on every row as `ruleset = lane-resolve-v1`.
"""
from __future__ import annotations

from app.services.lane_words import V2_LANE_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, LaneObservation
from app.models.user import utcnow
from app.services.market_time import TF_MINUTES, aware, closed_only, current_session
from app.services.scanner import atr

RULESET = "lane-resolve-v1"

# A 4h setup cannot be judged on the 15m lane's 24h horizon. Declared per
# engine, stamped on every row, never silently changed.
HORIZON_H = {"scalp-v1": 12, "auto-v1": 24, "session-v1": 48, "swing-v1": 120}
GIVE_UP_AFTER = timedelta(days=7)      # no candles at all -> visible NO_DATA
VOL_BASELINE_BARS = 100                # window for "is volatility unusual?"


def volatility_ratio(rows: list) -> float | None:
    """Current ATR against its own recent average — "is this bar unusually
    volatile for THIS instrument?". None when history is too short; never
    a fabricated 1.0."""
    if len(rows) < VOL_BASELINE_BARS + 15:
        return None
    now_atr = atr(rows)
    samples = [atr(rows[:i]) for i in range(len(rows) - VOL_BASELINE_BARS,
                                            len(rows), 10)]
    samples = [s for s in samples if s]
    if not now_atr or not samples:
        return None
    base = sum(samples) / len(samples)
    return round(now_atr / base, 3) if base else None


def _bar_rows(db: Session, symbol: str, tf: str, limit: int = 400) -> list:
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(limit).all())
    rows.reverse()
    return closed_only(rows, tf)


SPREAD_MAX_AGE_MIN = 10     # a spread is meaningful for minutes, not hours


def current_spread(db: Session, symbol: str) -> dict:
    """The bot box's live MT5 spread for one symbol (v4.8), gated by its
    OWN age. FRESHNESS LAW: an old spread is not a small spread — it is
    UNKNOWN, and UNKNOWN is what gets recorded. Never interpolated, never
    carried forward from the last sample."""
    from app.models.trading import MarketBias

    b = db.query(MarketBias).filter(MarketBias.symbol == symbol).first()
    if b is None or b.spread is None or b.spread_at is None:
        return {"spread": None, "state": "UNKNOWN",
                "note": "bot box has not shipped a spread for this symbol"}
    age_min = (utcnow() - aware(b.spread_at)).total_seconds() / 60
    if age_min > SPREAD_MAX_AGE_MIN:
        return {"spread": None, "state": "STALE", "age_min": round(age_min, 1),
                "note": f"last sample {round(age_min)}m old (limit "
                        f"{SPREAD_MAX_AGE_MIN}m) — recorded as UNKNOWN"}
    # v5.29 (A5) — the tier the sample was taken in, beside the number.
    # Built in v5.09 and never rendered: no page called spread_tier_note
    # until now. Append-only keys; every existing reader is unchanged.
    from app.services.market_time import spread_tier_note

    tier = spread_tier_note(symbol, b.spread_at)
    return {"spread": b.spread, "points": b.spread_points, "state": "LIVE",
            "age_min": round(age_min, 1), "source": b.spread_source or "unstated",
            "tier": tier["tier"], "tier_note": tier["note"]}


def observe(db: Session, symbol: str, horizon: dict, shared: dict | None = None) -> int:
    """Record ONE lane's verdict for the newest closed bar. Returns 1 if a
    new row was written, 0 if this bar was already recorded (idempotent)."""
    from app.services.desk import tf_candidate

    tf, engine = horizon["tf"], horizon["engine"]
    rows = _bar_rows(db, symbol, tf)
    if not rows:
        return 0
    bar_ts = aware(rows[-1].ts)
    exists = (db.query(LaneObservation.id)
              .filter(LaneObservation.symbol == symbol,
                      LaneObservation.engine == engine,
                      LaneObservation.bar_ts == bar_ts).first())
    if exists:
        return 0

    if engine == "auto-v1":                       # the shared-snapshot lane
        c = dict((shared or {}).get("intraday") or {})
        c.setdefault("tf", "15m")
        c.setdefault("lookback", 40)
    else:
        c = tf_candidate(db, symbol, tf, horizon["lookback"], engine)

    ctx = (shared or {}).get("ctx") or {}
    # v4.8: the spread must not depend on which entry point recorded the
    # row — `record_all` supplies it once per symbol, a direct `observe`
    # looks it up. Either way the SAME freshness gate applies.
    # v4.11: the bar being recorded may carry its OWN spread (the bot box
    # ships it alongside /candles). That IS the spread at that bar — far
    # better than a heartbeat sampled up to 30 minutes earlier, which the
    # 10-minute freshness gate correctly rejected on 2040 of 2056 rows.
    # Order: this bar's spread → a FRESH heartbeat → UNKNOWN.
    spread = getattr(rows[-1], "spread", None)
    if spread is None:
        spread = ctx["spread"] if "spread" in ctx else current_spread(db, symbol)["spread"]
    now = utcnow()
    # v4.52 (order item 3): the distance must reproduce from the row
    # alone. Every factor of |entry − reference| / ATR is written down
    # WITH its snapshot identity — all values come from the one candidate
    # dict `c`, which was computed from one set of closed bars, so the
    # numerator and the ATR cannot come from different snapshots.
    provenance = None
    if c.get("entry") is not None:
        _entry, _ref, _atr = c.get("entry"), c.get("last_close"), c.get("atr")
        provenance = {
            # the shared DecisionSnapshot fingerprint when one existed;
            # otherwise a deterministic id naming the exact closed bar the
            # whole computation anchored to — never an empty identity
            "snapshot_id": str(ctx.get("fingerprint")
                               or c.get("snapshot_fingerprint")
                               or f"bar:{symbol}:{c.get('tf', tf)}:"
                                  f"{bar_ts.isoformat()}"),
            "snapshot_ts": str(c.get("ts") or now.isoformat()),
            "symbol": symbol, "tf": c.get("tf", tf),
            "entry": _entry, "reference_price": _ref,
            "atr_tf": c.get("tf", tf), "atr_value": _atr,
            "atr_bar_ts": bar_ts.isoformat(),
            "distance_price": (round(abs(_entry - _ref), 6)
                               if _entry is not None and _ref is not None
                               else None),
            "distance_atr": c.get("entry_dist_atr"),
            "formula": "|entry - reference_price| / ATR(tf) = distance_ATR",
        }
    db.add(LaneObservation(
        symbol=symbol, engine=engine, tf=c.get("tf", tf),
        lookback=int(c.get("lookback") or horizon["lookback"]),
        bar_ts=bar_ts, created_at=now, session=current_session(now),
        decision=c.get("decision", "WAIT"), order_type=c.get("order_type") or "",
        entry=c.get("entry"), sl=c.get("sl"), tp1=c.get("tp1"), tp2=c.get("tp2"),
        rr1=c.get("rr1"), wait_reasons=c.get("reasons") or [],
        structure=str(c.get("structure") or ""), atr=c.get("atr"),
        last_close=c.get("last_close"), entry_dist_atr=c.get("entry_dist_atr"),
        vol_ratio=volatility_ratio(rows),
        bias=str(ctx.get("bias") or ""), news=str(ctx.get("news") or ""),
        regime=str(ctx.get("regime") or ""),
        spread=spread,                          # None = UNKNOWN, by design
        score=c.get("score"), macro=ctx.get("macro") or {},
        snapshot_fingerprint=str(ctx.get("fingerprint") or ""),
        context={"why": c.get("why"), "freshness": c.get("freshness"),
                 "age_min": c.get("age_min"), "bars": c.get("bars"),
                 "recent_high": c.get("recent_high"),
                 "recent_low": c.get("recent_low"),
                 "vwap_dist_atr": c.get("vwap_dist_atr"),
                 "distance_provenance": provenance,
                 "behaviour": ctx.get("behaviour"), "behaviour_dir": ctx.get("behaviour_dir"),
                 "session_rule": "session-clock-v2"},        # v5.101 — rows before 2026-09-24 were fixed-UTC
        ruleset=RULESET,
        # A WAIT has no trade to resolve — it is complete at birth.
        outcome="PENDING" if c.get("entry") else "WAIT",
        evaluated_at=None if c.get("entry") else now))
    return 1


def record_all(db: Session) -> int:
    """Every tracked symbol × every horizon, once per closed bar."""
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.desk import HORIZONS, tracked_symbols
    from app.services.autonomous import autonomous_candidate

    written = 0
    for symbol in tracked_symbols(db):
        try:
            ds = build_decision_snapshot(db, symbol)
            intraday = autonomous_candidate(ds)
            levels = ds["market"].get("levels") or {}
            intraday.setdefault("atr", levels.get("atr"))
            intraday.setdefault("last_close", ds["market"].get("last_close"))
            intraday["freshness"] = ds["freshness"]["candles"]["state"]
            shared = {"intraday": intraday, "ctx": {
                "bias": ds["market"].get("validated_bias"),
                "news": ds["news"]["risk"],
                "regime": (ds["_plan"]["snap"].get("regime")
                           if ds.get("_plan") else None),
                # v4.8: the bot box now samples the MT5 tick at decision
                # time. Fresh only — a stale sample records as UNKNOWN.
                "spread": current_spread(db, symbol)["spread"],
                "macro": ds.get("macro") or {},
                "fingerprint": ds.get("fingerprint")}}
            # v5.88 — the behaviour at decision time rides on every observation
            # (context JSON, append-only), so evidence per asset × behaviour is
            # MEASURED from here on, never reconstructed later.
            try:
                from app.services.market_behaviour import behaviour as _behaviour

                _b = _behaviour(db, symbol, structure=ds["market"].get("structure"))
                shared["ctx"]["behaviour"] = _b["state"]
                shared["ctx"]["behaviour_dir"] = _b.get("direction")
            except Exception:
                shared["ctx"]["behaviour"] = None
        except Exception:
            shared = None
        lanes = [{"tf": "15m", "lookback": 40, "engine": "auto-v1"}] + list(HORIZONS)
        for h in lanes:
            try:
                written += observe(db, symbol, h, shared)
            except Exception:
                db.rollback()
    if written:
        db.commit()
    return written


def resolve_detailed(direction: str, entry: float, sl: float, tp1: float,
                     candles: list) -> dict:
    """The lab's frozen outcome rules PLUS the measurements Phase 3 needs.

    Identical semantics to `ai_analyst._resolve` — trigger first, then
    conservative same-bar SL-first, R units, no costs — and a test pins
    them together. Added, never altered: time to fill, MAE/MFE in R after
    the fill, and whether the structural stop was CLOSED beyond before the
    entry was ever touched (the setup died rather than waited)."""
    out = {"outcome": "WAIT", "r": None, "time_to_fill_min": None,
           "mae_r": None, "mfe_r": None, "invalidated_before_fill": False}
    if direction not in ("BUY", "SELL") or not entry or not sl or not tp1:
        return out
    risk = abs(entry - sl)
    if risk <= 0:
        out["outcome"] = "INVALIDATED"
        return out
    reward_r = abs(tp1 - entry) / risk
    triggered = False
    fill_ts = None
    mae = mfe = 0.0
    for c in candles:
        if not triggered:
            hit = c.low <= entry if direction == "BUY" else c.high >= entry
            if not hit:
                # Only an UNFILLED bar can invalidate: a bar that reached the
                # entry filled first, on its way past. FINDING (v4.0): for
                # THIS engine family the stop sits BEYOND the entry (BUY
                # LIMIT at the swing low, SL one ATR under it), so price
                # cannot close past the stop without touching the entry —
                # pre-fill invalidation is structurally unreachable here and
                # the flag stays False. Measured anyway, and documented,
                # because a future engine may place the stop on the near
                # side and because a flag that could silently never fire is
                # exactly the decorative number this platform refuses.
                closed_beyond = (c.close < sl) if direction == "BUY" else (c.close > sl)
                if closed_beyond:
                    out["invalidated_before_fill"] = True
                continue
            triggered = True
            fill_ts = aware(c.ts)
        # excursions in R, measured only after the fill
        if direction == "BUY":
            mae = min(mae, (c.low - entry) / risk)
            mfe = max(mfe, (c.high - entry) / risk)
        else:
            mae = min(mae, (entry - c.high) / risk)
            mfe = max(mfe, (entry - c.low) / risk)
        if direction == "BUY":
            if c.low <= sl:
                out.update(outcome="SL", r=-1.0)
                break
            if c.high >= tp1:
                out.update(outcome="TP1", r=round(reward_r, 3))
                break
        else:
            if c.high >= sl:
                out.update(outcome="SL", r=-1.0)
                break
            if c.low <= tp1:
                out.update(outcome="TP1", r=round(reward_r, 3))
                break
    if not triggered:
        out["outcome"] = "NO-FILL"
        return out
    if out["outcome"] == "WAIT":                  # matured without hitting either
        last = candles[-1].close
        mtm = (last - entry) / risk if direction == "BUY" else (entry - last) / risk
        out.update(outcome="TIMEOUT", r=round(mtm, 3))
    out["mae_r"] = round(mae, 3)
    out["mfe_r"] = round(mfe, 3)
    if fill_ts is not None:
        out["time_to_fill_min"] = int(
            (fill_ts - aware(candles[0].ts)).total_seconds() // 60)
    return out


def resolve_all(db: Session) -> int:
    """Score every matured observation. Write-once; never re-scored."""
    now = utcnow()
    due = (db.query(LaneObservation)
           .filter(LaneObservation.evaluated_at.is_(None),
                   LaneObservation.outcome == "PENDING").all())
    done = 0
    for obs in due:
        horizon = HORIZON_H.get(obs.engine, 24)
        start = aware(obs.bar_ts)
        if now - start < timedelta(hours=horizon):
            continue                              # not matured — never guessed
        rows = closed_only(
            db.query(Candle)
            .filter(Candle.symbol == obs.symbol, Candle.tf == obs.tf,
                    Candle.ts > start,
                    Candle.ts <= start + timedelta(hours=horizon))
            .order_by(Candle.ts.asc()).all(), obs.tf)
        if not rows:
            if now - start > GIVE_UP_AFTER:
                obs.outcome, obs.evaluated_at = "NO_DATA", now
                done += 1
            continue
        res = resolve_detailed(obs.decision, obs.entry, obs.sl, obs.tp1, rows)
        obs.outcome = res["outcome"]
        obs.outcome_r = res["r"]
        obs.time_to_fill_min = res["time_to_fill_min"]
        obs.mae_r, obs.mfe_r = res["mae_r"], res["mfe_r"]
        obs.invalidated_before_fill = res["invalidated_before_fill"]
        obs.evaluated_at = now
        done += 1
    if done:
        db.commit()
    return done


def coverage(db: Session) -> dict:
    """Phase-1 progress, honestly: what has been recorded, what is scored,
    and which dataset fields are still missing. The exit gate for Phase 1
    is >=200 RESOLVED trade candidates with every field populated."""
    from sqlalchemy import case, func

    rows = db.query(
        LaneObservation.engine,
        func.count(LaneObservation.id),
        func.sum(case((LaneObservation.decision != "WAIT", 1), else_=0)),
        func.sum(case((LaneObservation.evaluated_at.isnot(None), 1), else_=0)),
    ).filter(LaneObservation.engine.notin_(V2_LANE_ENGINES)).group_by(LaneObservation.engine).all()
    lanes = [{"engine": e, "rows": n or 0, "candidates": int(c or 0),
              "scored": int(s or 0)} for e, n, c, s in rows]
    resolved_trades = (db.query(func.count(LaneObservation.id))
                       .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES),
                               LaneObservation.decision != "WAIT",
                               LaneObservation.evaluated_at.isnot(None),
                               LaneObservation.outcome.notin_(("NO_DATA",)))
                       .scalar() or 0)
    have_spread = (db.query(func.count(LaneObservation.id))
                   .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES), LaneObservation.spread.isnot(None)).scalar() or 0)
    have_vol = (db.query(func.count(LaneObservation.id))
                .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES), LaneObservation.vol_ratio.isnot(None)).scalar() or 0)
    total = sum(l["rows"] for l in lanes)
    return {
        "lanes": sorted(lanes, key=lambda l: l["engine"]), "total": total,
        "resolved_trades": resolved_trades, "target": 200,
        "pct": round(min(resolved_trades / 200 * 100, 100), 1),
        "gaps": [
            {"field": "spread", "ok": have_spread > 0,
             "note": (f"recorded on {have_spread} of {total} rows — the bot box "
                      f"samples the MT5 tick at decision time (v4.8); rows "
                      f"written while the sample was missing or older than "
                      f"{SPREAD_MAX_AGE_MIN}m stay UNKNOWN, never back-filled"
                      if have_spread else
                      "no row carries a spread yet — the bot box ships it on the "
                      f"bias heartbeat; samples older than {SPREAD_MAX_AGE_MIN}m "
                      "are recorded as UNKNOWN, never guessed")},
            {"field": "volatility ratio", "ok": have_vol > 0,
             "note": f"populated on {have_vol} rows — needs "
                     f"{VOL_BASELINE_BARS}+15 stored bars per timeframe"},
        ],
        "ruleset": RULESET, "horizons": HORIZON_H,
    }
