"""Stock Hunter's keeping rules — what the service deletes by itself, and what it never does (v5.302).

Shyam, 26 Dec 2026: "check data store and auto delete only for stockhunter other wise server will full."
Measured on the box (15 Dec 2026): `sh_candidates` 2.3 GB, no keeping rule, about 88,000 rows a week (15 GB a year);
`sh_bars` 2.3 GB, 5m bars already deleted at 400 days (his decision of 5 Nov 2026, not changed here).

WHAT IS DELETED, once a day at the first loop turn after 21:00 New York (every day), by the service's own loop:
- `sh_candidates`: a row older than `candidates_retention_days` (60) that NEVER BECAME A SIGNAL (`signal_id` is empty).
  These are the per-cycle evaluations of every symbol × family; no page or report reads one older than its report
  window (seven days by default), and the Performance evidence is in `sh_signals`, `sh_outcomes` and
  `sh_signal_events`, which this module never touches.
- `sh_heartbeats`: a row older than `heartbeats_retention_days` (30), never the newest row of a job (the health read
  model ages the newest row; an older one is read by nothing).

WHAT IS NEVER DELETED HERE: a candidate row that carries a `signal_id` (the evidence of what a signal was made from);
`sh_signals`, `sh_signal_events`, `sh_outcomes`, `sh_alerts`, `sh_scan_runs`, `sh_universe`, `sh_catalysts`,
`sh_provider_events`, the research tables and their manifests; and nothing outside the `sh_` tables — this module
imports no other model.

HOW: the old rows are found through `sh_scan_runs` (small, indexed by time) and deleted run by run through the
`run_id` index, in small transactions, at most `max_rows` a day, so the first clean-up cannot hold a long lock or fill
the write-ahead log; what is left is taken the next evening and the answer says so (`more`). 0 days = keep everything.
A DELETE gives the space back to the TABLE (it stops growing); it does not shrink the file on disk.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from stockhunter.clock import aware
from stockhunter.models import ShCandidate, ShHeartbeat, ShScanRun

RULE = "stock_hunter-retention-v1"
RUNS_PER_STEP = 40                 # runs deleted in one transaction (a run holds some hundreds of rows at most)
MAX_ROWS_PER_DAY = 250_000         # candidate rows deleted in one evening; the rest waits for the next
HEARTBEAT_STEP = 20_000


def prune_candidates(db: Session, days: int, now: datetime, max_rows: int = MAX_ROWS_PER_DAY) -> dict:
    """Delete candidate rows of runs older than `days` that never became a signal. Returns what it did."""
    out = {"rule": RULE, "table": "sh_candidates", "days": days, "deleted": 0, "runs": 0, "more": False, "cutoff": None}
    if days <= 0:
        return {**out, "note": "keeping everything (0 days)"}
    cutoff = aware(now) - timedelta(days=days)
    out["cutoff"] = cutoff.isoformat()
    has_old = (db.query(ShCandidate.id).filter(ShCandidate.run_id == ShScanRun.run_id, ShCandidate.signal_id.is_(None)).exists())
    q = db.query(ShScanRun.run_id).filter(ShScanRun.started_at < cutoff, has_old).order_by(ShScanRun.started_at)
    while out["deleted"] < max_rows:
        ids = [r[0] for r in q.limit(RUNS_PER_STEP).all()]
        if not ids:
            return out
        n = (db.query(ShCandidate).filter(ShCandidate.run_id.in_(ids), ShCandidate.signal_id.is_(None))
             .delete(synchronize_session=False))
        db.commit()
        out["deleted"] += n
        out["runs"] += len(ids)
        if n == 0:                  # the runs were just found WITH such rows: nothing deleted means another writer; never loop on nothing
            out["note"] = "stopped: nothing was deleted for runs that held rows a moment ago"
            return out
    out["more"] = db.query(q.exists()).scalar() is True
    return out


def prune_heartbeats(db: Session, days: int, now: datetime) -> dict:
    """Delete heartbeat rows older than `days`, never the newest row of a job."""
    out = {"rule": RULE, "table": "sh_heartbeats", "days": days, "deleted": 0, "more": False}
    if days <= 0:
        return {**out, "note": "keeping everything (0 days)"}
    cutoff = aware(now) - timedelta(days=days)
    keep = []                        # the newest row of each job BY TIME (a job that last ran long ago keeps its last word)
    for job, newest in db.query(ShHeartbeat.job, func.max(ShHeartbeat.started_at)).group_by(ShHeartbeat.job).all():
        row = db.query(ShHeartbeat.id).filter(ShHeartbeat.job == job, ShHeartbeat.started_at == newest).order_by(ShHeartbeat.id.desc()).first()
        if row is not None:
            keep.append(row[0])
    q = db.query(ShHeartbeat.id).filter(ShHeartbeat.started_at < cutoff)
    if keep:
        q = q.filter(ShHeartbeat.id.notin_(keep))
    for _ in range(10):
        ids = [r[0] for r in q.order_by(ShHeartbeat.id).limit(HEARTBEAT_STEP).all()]
        if not ids:
            return out
        out["deleted"] += db.query(ShHeartbeat).filter(ShHeartbeat.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    out["more"] = True
    return out


def run_retention(db: Session, now: datetime, s) -> dict:
    """Both rules, each on its own: a fault in one is said and does not stop the other."""
    out = {}
    for name, fn, days in (("candidates", prune_candidates, s.candidates_retention_days), ("heartbeats", prune_heartbeats, s.heartbeats_retention_days)):
        try:
            out[name] = fn(db, int(days), now)
        except Exception as exc:  # noqa: BLE001 — a keeping rule must never stop the service
            db.rollback()
            out[name] = {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}
    return out
