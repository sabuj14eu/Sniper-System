"""The webhook log's keeping rule — telemetry receipts only (v5.303).

Shyam, 26 Dec 2026: "i want this system can run without hand minimum 1 year sir" and, to the question whether an
auto-delete for the webhook log should be built: "Do Both if no error happend." Measured that day: `webhook_logs`
445 MB, 1.45 million rows, 181,753 new rows in seven days, oldest row 31 July — nothing was ever deleted.

WHAT IS DELETED: a row whose endpoint is one of the three TELEMETRY doors (`TELEMETRY_ENDPOINTS`) and that is older
than `webhook_telemetry_receipts_retention_days` (30). Such a row is a four-key receipt (symbol, account mode, clock
skew, rows pruned) written beside every telemetry post; the telemetry itself is in `metal_telemetry` (kept 14 days by
its own rule). No page, report, watcher or script reads a telemetry receipt by its endpoint.

WHAT IS NEVER DELETED: every other endpoint — the signal door, the decision door, news, incidents, the pull receipts
(COT, macro, stress, calendar), a user's own webhooks. Those are the record of what the brain and the bots sent, and
readers ask for them by signal id over all of history (`trade_link_repair`, `ea_performance`). And never the newest
row of a telemetry endpoint, whatever its age: "when did this door last hear anything" must stay answerable.

HOW: at most `MAX_ROWS_PER_RUN` rows a run, in steps of `STEP` ids, each its own transaction; a run that stopped at
its limit is followed ten minutes later, a finished one a day later (the first clean-up of about a million rows
takes about half a day and never one long lock). 0 days = keep everything. A DELETE stops the table growing; it does not
shrink the file on disk.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.platform import WebhookLog

RULE = "webhook-telemetry-receipts-v1"
TELEMETRY_ENDPOINTS = ("/webhooks/metal/telemetry", "/webhooks/crypto/telemetry", "/webhooks/forex/telemetry")
STEP = 5_000
MAX_ROWS_PER_RUN = 20_000           # a run sits inside a sweep: kept to seconds (the sweep's own alarm is at 180 s)
AGAIN_AFTER_MORE = timedelta(minutes=10)
AGAIN_AFTER_DONE = timedelta(hours=24)

_next_run: datetime | None = None          # in-process: a restarted sweeper simply looks once more


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def prune_telemetry_receipts(db: Session, days: int, now: datetime, max_rows: int = MAX_ROWS_PER_RUN) -> dict:
    """Delete telemetry receipts older than `days`, never an endpoint's newest row. Returns what it did."""
    out = {"rule": RULE, "table": "webhook_logs", "days": days, "deleted": 0, "more": False, "cutoff": None}
    if days <= 0:
        return {**out, "note": "keeping everything (0 days)"}
    cutoff = _aware(now) - timedelta(days=days)
    out["cutoff"] = cutoff.isoformat()
    keep = [i for (i,) in db.query(func.max(WebhookLog.id)).filter(WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS)).group_by(WebhookLog.endpoint).all() if i is not None]
    q = db.query(WebhookLog.id).filter(WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS), WebhookLog.created_at < cutoff)
    if keep:
        q = q.filter(WebhookLog.id.notin_(keep))
    while out["deleted"] < max_rows:
        ids = [r[0] for r in q.order_by(WebhookLog.id).limit(min(STEP, max_rows - out["deleted"])).all()]
        if not ids:
            return out
        n = (db.query(WebhookLog).filter(WebhookLog.id.in_(ids), WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS))
             .delete(synchronize_session=False))
        db.commit()
        out["deleted"] += n
        if n == 0:                   # ids were just read: nothing deleted means another writer; never loop on nothing
            out["note"] = "stopped: nothing was deleted for rows read a moment ago"
            return out
    out["more"] = db.query(q.exists()).scalar() is True
    return out


def run_due(db: Session, now: datetime | None = None, days: int | None = None) -> dict | None:
    """Called by every sweep; does the work only when it is due. None = not due."""
    global _next_run
    now = _aware(now or datetime.now(timezone.utc))
    if _next_run is not None and now < _next_run:
        return None
    if days is None:
        from app.config import get_settings

        days = int(get_settings().webhook_telemetry_receipts_retention_days)
    _next_run = now + AGAIN_AFTER_DONE        # set first: a fault is said once and tried again tomorrow, not every sweep
    out = prune_telemetry_receipts(db, days, now)
    if out.get("more"):
        _next_run = now + AGAIN_AFTER_MORE
    return out
