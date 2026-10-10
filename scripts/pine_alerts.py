"""v5.117 — record the TradingView alert expiry, with its actor.

WHY. TradingView alerts expire (two months on this plan). On 2026-10-02 they
did, silently, and no Pine alert reached the brain for eight days. The
platform cannot read TradingView, so the only honest source for the expiry
is the human who recreated the alerts. This command writes that date to
system_settings and the act to audit_log; `routes.alerts_expiry` counts it
down (VALID / EXPIRING ≤ 7 days / EXPIRED) and the soak board files a
finding when it is near or past.

Linux box:
  cd /srv/brotherbot && docker compose exec -T app python -m scripts.pine_alerts --expires 2026-12-08 --actor shyam
  docker compose exec -T app python -m scripts.pine_alerts --show
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from app.database import SessionLocal
from app.models.platform import SystemSetting
from app.models.user import AuditLog, utcnow


def _set(db, key: str, value: str) -> None:
    row = db.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        row = SystemSetting(key=key)
        db.add(row)
    row.value = value


def record(db, expires: str, actor: str, now: datetime | None = None) -> dict:
    """Parse, store, audit. A date without a time means end of that day UTC."""
    from app.services.routes import KEY_ALERTS_AT, KEY_ALERTS_BY, KEY_ALERTS_EXPIRE, alerts_expiry

    now = now or utcnow()
    try:
        exp = datetime.fromisoformat(expires)
    except ValueError as exc:
        raise SystemExit(f"--expires must be ISO (2026-12-08 or 2026-12-08T09:00Z): {exc}")
    if len(expires) <= 10:
        exp = exp.replace(hour=23, minute=59)
    exp = exp if exp.tzinfo else exp.replace(tzinfo=timezone.utc)
    actor = (actor or "").strip()[:64]
    if not actor:
        raise SystemExit("--actor is required: the person who recreated the alerts")
    prev = db.query(SystemSetting).filter_by(key=KEY_ALERTS_EXPIRE).first()
    _set(db, KEY_ALERTS_EXPIRE, exp.isoformat())
    _set(db, KEY_ALERTS_BY, actor)
    _set(db, KEY_ALERTS_AT, now.isoformat())
    db.add(AuditLog(actor=actor, action="pine_alerts_recorded",
                    detail=(f"TradingView alerts recorded as valid until {exp.isoformat()}"
                            + (f" — replaces {prev.value}" if prev is not None and prev.value else ""))))
    db.commit()
    return alerts_expiry(db, now)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expires", help="ISO date/time the alerts expire (TradingView shows it)")
    ap.add_argument("--actor", default="", help="who recreated the alerts (goes to audit_log)")
    ap.add_argument("--show", action="store_true", help="print the recorded state and exit")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    from app.services.routes import alerts_expiry

    db = SessionLocal()
    try:
        if a.show or not a.expires:
            st = alerts_expiry(db)
        else:
            st = record(db, a.expires, a.actor)
        print(f"pine alerts: {st['state']} · expires {st['expires_at']} · days_left {st['days_left']} · "
              f"set by {st['set_by'] or '?'} at {st['set_at'] or '?'}")
        print(st["note"])
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
