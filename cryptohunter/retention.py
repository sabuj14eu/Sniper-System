"""Crypto Hunter's keeping rules — what the service deletes by itself, and what it never does (v5.303).

Shyam, 26 Dec 2026: "i want this system can run without hand minimum 1 year sir", and to the question whether the
same rule as Stock Hunter's should be built for Crypto Hunter's candidates: "Do Both if no error happend."
Measured on the box that day: `ch_candidates` 1,135 MB, no keeping rule, 962 MB eleven days earlier (about 5.5 GB a
year).

WHAT IS DELETED, once a day after 02:00 UTC, by the service's own loop:
- `ch_candidates`: a row of a scan run older than `candidates_retention_days` (60) that NEVER BECAME A SIGNAL
  (`signal_id` is empty). These are the per-cycle evaluations of every pair x family; the screener and the terminal
  read the newest run, the seven-day report reads its own days, and the evidence of what a signal did is in
  `ch_signals`, `ch_outcomes` and `ch_signal_events`, which this module never touches.
- `ch_heartbeats`: a row older than `heartbeats_retention_days` (30), never the newest row of a job.

WHAT IS NEVER DELETED HERE: a candidate row that carries a `signal_id`; `ch_signals`, `ch_signal_events`,
`ch_outcomes`, `ch_alerts`, `ch_scan_runs`, `ch_universe`, `ch_candles` (their own rule, 60 / 180 days), the study
tables (`ch_study_*`: insert-only evidence); and nothing outside the `ch_` tables — this module imports three models.

HOW: as Stock Hunter's (stockhunter/retention.py, of which this is the copy for the other tables — the two services
share no code by rule): old runs through `ch_scan_runs`, rows through the `run_id` index, small transactions, at most
`max_rows` a day, the rest the next day (`more`). 0 days = keep everything. A DELETE stops the table growing; it does
not shrink the file on disk.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from cryptohunter.clock import aware
from cryptohunter.models import ChCandidate, ChHeartbeat, ChScanRun

RULE = "crypto_hunter-retention-v1"
RUNS_PER_STEP = 40                 # runs deleted in one transaction (a run holds some hundreds of rows at most)
MAX_ROWS_PER_DAY = 250_000         # candidate rows deleted in one evening; the rest waits for the next
HEARTBEAT_STEP = 20_000


def prune_candidates(db: Session, days: int, now: datetime, max_rows: int = MAX_ROWS_PER_DAY) -> dict:
    """Delete candidate rows of runs older than `days` that never became a signal. Returns what it did."""
    out = {"rule": RULE, "table": "ch_candidates", "days": days, "deleted": 0, "runs": 0, "more": False, "cutoff": None}
    if days <= 0:
        return {**out, "note": "keeping everything (0 days)"}
    cutoff = aware(now) - timedelta(days=days)
    out["cutoff"] = cutoff.isoformat()
    has_old = (db.query(ChCandidate.id).filter(ChCandidate.run_id == ChScanRun.run_id, ChCandidate.signal_id.is_(None)).exists())
    q = db.query(ChScanRun.run_id).filter(ChScanRun.started_at < cutoff, has_old).order_by(ChScanRun.started_at)
    while out["deleted"] < max_rows:
        ids = [r[0] for r in q.limit(RUNS_PER_STEP).all()]
        if not ids:
            return out
        n = (db.query(ChCandidate).filter(ChCandidate.run_id.in_(ids), ChCandidate.signal_id.is_(None))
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
    out = {"rule": RULE, "table": "ch_heartbeats", "days": days, "deleted": 0, "more": False}
    if days <= 0:
        return {**out, "note": "keeping everything (0 days)"}
    cutoff = aware(now) - timedelta(days=days)
    keep = []                        # the newest row of each job BY TIME (a job that last ran long ago keeps its last word)
    for job, newest in db.query(ChHeartbeat.job, func.max(ChHeartbeat.started_at)).group_by(ChHeartbeat.job).all():
        row = db.query(ChHeartbeat.id).filter(ChHeartbeat.job == job, ChHeartbeat.started_at == newest).order_by(ChHeartbeat.id.desc()).first()
        if row is not None:
            keep.append(row[0])
    q = db.query(ChHeartbeat.id).filter(ChHeartbeat.started_at < cutoff)
    if keep:
        q = q.filter(ChHeartbeat.id.notin_(keep))
    for _ in range(10):
        ids = [r[0] for r in q.order_by(ChHeartbeat.id).limit(HEARTBEAT_STEP).all()]
        if not ids:
            return out
        out["deleted"] += db.query(ChHeartbeat).filter(ChHeartbeat.id.in_(ids)).delete(synchronize_session=False)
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
