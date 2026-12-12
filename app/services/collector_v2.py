"""lane-resolve-v2 -- the sweep and the read model. BESIDE `collector` (v1), which is not touched.

`resolve_all_v2` fills ONLY the five v2 columns of `lane_observations` (outcome_v2, outcome_r_v2, fill_bar_v2,
v2_detail, evaluated_v2_at). It never reads or writes `outcome`, `outcome_r`, `ruleset`, `evaluated_at`, and
it cannot emit a signal or reach an executor: it reads candles and writes five columns.

TWO THINGS V2 CORRECTS (docs/FIVE_CHECKS_2026-12-02.md, section 3+4):
  finding 1  the fill bar may not take profit (app/services/resolve_v2.py holds the rule).
  finding 4  v1 scores a row at the first sweep after `bar_ts + horizon`, with whatever closed candles exist
             at that moment. Its window ends on the bar that OPENS at `bar_ts + horizon`, and that bar is
             never closed at that moment, so what v1 read depends on when the sweep ran. v2 scores a row only
             when the window's last bar has CLOSED by the clock and a settle grace has passed on top.

WHAT V2 DOES NOT CLAIM. A row born before this ruleset is read on the candles held on the day v2 reads it,
which need not be the candles v1 read (later bars, the clock repair of 5.244). `v2_detail.v1_same_candles`
is what the frozen rule says on those same candles: where it differs from the stored `outcome`, the candles
changed, not the rule. A bar that arrives after the grace is still not seen -- v2 is write-once too; the
read-only replay (scripts/outcome_replay.py) is the tool that finds those.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import and_, case, func, inspect, or_
from sqlalchemy.orm import Session

from app.models.trading import Candle, LaneObservation
from app.models.user import utcnow
from app.services.collector import GIVE_UP_AFTER
from app.services.lanes_v2 import HORIZON_ALL as HORIZON_H, V2_ENGINES   # v1 horizons + the v2 lanes' (same hours)
from app.services.market_time import TF_SECONDS, aware, closed_only
from app.services.resolve_v2 import RULESET_V2, resolve_v2

# SETTLE GRACE. The reporter pushes closed candles every 60 s (agents/mt5_reporter, BB_INTERVAL_SECONDS), so
# on a healthy feed the window's last bar is stored about a minute after it closes. Two hours is long enough
# for a reporter restart, a platform deploy or a short broker disconnect to be caught up by the reporter's
# next pushes, and short against the shortest horizon (12 h), so a verdict is at most one sixth later than
# v1's. It is NOT long enough for a multi-day outage or a later repair; that is said in the module text.
# A constant, stamped on every row in v2_detail; moving it is a new ruleset, never a side effect.
V2_SETTLE_GRACE = timedelta(hours=2)
# One sweep reads at most this many rows (oldest first). The first sweeps after the migration work through
# every historical BUY/SELL row; unbounded, that is one very large transaction inside a sweep that is meant
# to take a minute (5.226). 300 rows a sweep is about 18,000 an hour.
V2_BATCH = 300
V2_COLUMNS = ("outcome_v2", "outcome_r_v2", "fill_bar_v2", "v2_detail", "evaluated_v2_at")
V2_LABEL = "ruleset v2 (target not counted on the fill bar)"
FILLED = ("TP1", "SL", "TIMEOUT")
LOW_SAMPLE_N = 20                                # Evidence Law: n < 20 is luck

_columns_seen: set[str] = set()                  # one entry per database that has been seen to hold them


def v2_columns_present(db: Session) -> bool:
    """Are the v2 columns in THIS database? Code ahead of its migration is a known incident class here: the
    web app answers 503 through the schema guard, and the sweeper -- its own process -- must neither crash
    nor write. Read from the database's own catalogue; a True is remembered, a False is asked again."""
    try:
        key = str(db.get_bind().url)
        if key in _columns_seen:
            return True
        have = {c["name"] for c in inspect(db.connection()).get_columns("lane_observations")}
    except Exception:                            # noqa: BLE001 -- unknown is not present
        return False
    if all(c in have for c in V2_COLUMNS):
        _columns_seen.add(key)
        return True
    return False


def _matured(now):
    """SQL pre-filter, per engine: the horizon and the grace have passed. The bar's own duration is added per
    row below (it depends on the row's timeframe)."""
    known = [and_(LaneObservation.engine == e, LaneObservation.bar_ts <= now - timedelta(hours=h) - V2_SETTLE_GRACE)
             for e, h in HORIZON_H.items()]
    other = and_(LaneObservation.engine.notin_(tuple(HORIZON_H)),
                 LaneObservation.bar_ts <= now - timedelta(hours=24) - V2_SETTLE_GRACE)
    return or_(*known, other)


def resolve_all_v2(db: Session, now=None, limit: int = V2_BATCH) -> int:
    """Read every matured BUY/SELL observation under lane-resolve-v2. Write-once; fills the v2 columns only.

    Returns the number of rows written; 0 (and nothing else) when the columns are not there yet."""
    if not v2_columns_present(db):
        return 0
    now = aware(now) if now else utcnow()
    due = (db.query(LaneObservation)
           .filter(LaneObservation.evaluated_v2_at.is_(None),
                   LaneObservation.decision.in_(("BUY", "SELL")),
                   LaneObservation.entry.isnot(None), _matured(now))
           .order_by(LaneObservation.bar_ts.asc(), LaneObservation.id.asc()).limit(limit).all())
    done = 0
    for obs in due:
        horizon = HORIZON_H.get(obs.engine, 24)
        start = aware(obs.bar_ts)
        end = start + timedelta(hours=horizon)                    # v1's own window: start < ts <= end
        bar = timedelta(seconds=TF_SECONDS.get(obs.tf, 0))
        if now < end + bar + V2_SETTLE_GRACE:
            continue                              # the window's last bar is not closed and settled: never guessed
        rows = closed_only(
            db.query(Candle)
            .filter(Candle.symbol == obs.symbol, Candle.tf == obs.tf, Candle.ts > start, Candle.ts <= end)
            .order_by(Candle.ts.asc()).all(), obs.tf, now)
        if not rows:
            if now - start > GIVE_UP_AFTER:       # v1's give-up, in v2's own columns
                obs.outcome_v2, obs.evaluated_v2_at = "NO_DATA", now
                obs.v2_detail = {"ruleset": RULESET_V2, "bars": 0}
                done += 1
            continue                              # an empty window is never scored

        def minutes_of(fill, _obs=obs, _bar=bar):
            if _obs.tf == "1m" or not _bar:
                return []
            lo = aware(fill.ts)
            got = (db.query(Candle)
                   .filter(Candle.symbol == _obs.symbol, Candle.tf == "1m", Candle.ts >= lo, Candle.ts < lo + _bar)
                   .order_by(Candle.ts.asc()).all())
            return closed_only(got, "1m", now)

        res = resolve_v2(obs.decision, obs.entry, obs.sl, obs.tp1, rows, minutes_of)
        obs.outcome_v2, obs.outcome_r_v2, obs.fill_bar_v2 = res["outcome"], res["r"], res["fill_bar"]
        obs.v2_detail = {
            "ruleset": RULESET_V2, "bars": len(rows),
            "first_bar_ts": aware(rows[0].ts).isoformat(), "last_bar_ts": aware(rows[-1].ts).isoformat(),
            "window_end": end.isoformat(), "settle_grace_min": int(V2_SETTLE_GRACE.total_seconds() // 60),
            "time_to_fill_min": res["time_to_fill_min"], "minutes_seen": res["minutes_seen"],
            # what the FROZEN rule reads on these same candles -- beside, never instead of, the stored outcome
            "v1_same_candles": res["v1"], "v1_same_candles_r": res["v1_r"]}
        obs.evaluated_v2_at = now
        done += 1
    if done:
        db.commit()
    return done


def _side(n, wins, losses, total_r) -> dict:
    n, wins, losses = int(n or 0), int(wins or 0), int(losses or 0)
    decided = wins + losses
    return {"fills": n, "tp1": wins, "sl": losses,
            "win_rate": round(wins / decided * 100, 1) if decided else None,
            "total_r": round(float(total_r or 0.0), 2),
            "avg_r": round(float(total_r or 0.0) / n, 3) if n else None}


def compare(db: Session) -> dict:
    """v1 beside v2, per engine, on the SAME rows: the rows v2 has read. No headline anywhere is taken from
    this; it is the second figure. Win rate = TP1 of TP1+SL; R = resolved fills (TP1 / SL / TIMEOUT)."""
    out = {"label": V2_LABEL, "ruleset": RULESET_V2, "state": "OK", "lanes": [], "low_sample_n": LOW_SAMPLE_N,
           "note": ("Both columns are counted on the same rows -- the rows v2 has read so far. v1 is the stored "
                    "outcome, unchanged. A row read later by v2 may also sit on candles that arrived after v1 "
                    "scored it, so not every difference is the fill bar; 'fill-bar take-profits not kept' "
                    "counts the ones that are.")}
    if not v2_columns_present(db):
        out["state"] = "NOT_MIGRATED"
        out["note"] = "The v2 columns are not in this database yet (scripts.migrate_resolve_v2). Nothing was read."
        return out
    L = LaneObservation

    def n_if(cond):
        return func.sum(case((cond, 1), else_=0))

    def r_if(cond, col):
        return func.sum(case((cond, col), else_=0.0))

    v1f = and_(L.outcome.in_(FILLED), L.outcome_r.isnot(None))
    v2f = and_(L.outcome_v2.in_(FILLED), L.outcome_r_v2.isnot(None))
    rows = (db.query(L.engine, func.count(L.id),
                     n_if(v1f), n_if(L.outcome == "TP1"), n_if(L.outcome == "SL"), r_if(v1f, L.outcome_r),
                     n_if(v2f), n_if(L.outcome_v2 == "TP1"), n_if(L.outcome_v2 == "SL"), r_if(v2f, L.outcome_r_v2),
                     n_if(and_(L.outcome == "TP1", L.outcome_v2 != "TP1",
                               L.fill_bar_v2.in_(("CONSERVATIVE_NO_1M", "CONSERVATIVE_CANNOT_SEPARATE",
                                                  "NO_TP_AFTER_FILL_1M")))),
                     n_if(L.fill_bar_v2 == "TP_AFTER_FILL_1M"),
                     n_if(L.outcome != L.outcome_v2))
            .filter(L.evaluated_v2_at.isnot(None), L.outcome_v2 != "NO_DATA", L.engine.notin_(V2_ENGINES))
            .group_by(L.engine).order_by(L.engine).all())
    for r in rows:
        v2 = _side(r[6], r[7], r[8], r[9])
        out["lanes"].append({"engine": r[0], "rows": int(r[1] or 0), "v1": _side(r[2], r[3], r[4], r[5]), "v2": v2,
                             "fill_bar_tp_not_kept": int(r[10] or 0), "fill_bar_tp_kept_1m": int(r[11] or 0),
                             "outcome_differs": int(r[12] or 0),
                             "low_sample": (v2["tp1"] + v2["sl"]) < LOW_SAMPLE_N})
    pending = (db.query(func.count(L.id))
               .filter(L.decision.in_(("BUY", "SELL")), L.entry.isnot(None), L.evaluated_v2_at.is_(None),
                       L.engine.notin_(V2_ENGINES))
               .scalar() or 0)
    out["not_read_yet"] = int(pending)
    return out
