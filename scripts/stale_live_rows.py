"""v5.159 — platform live rows (open / pending) the broker's reporter no longer
re-posts. The reporter posts EVERY open position and pending order every
cycle and each post stamps `Trade.updated_at`; a row untouched for
`live_opps.STALE_ROW_MIN` minutes while its account's heartbeat is FRESH is
therefore absent from the broker's live set — a platform record, not a
position. Under a stale heartbeat nothing is proven and no row is listed.

Without --apply it prints and changes nothing. With --apply it retires the
PENDING records only: status → cancelled, the reason on the row, one audit
line naming the actor. An OPEN record the reporter no longer posts is
reported and never written: its close deal, with its profit, is the
reporter's to post from the account history, and a row closed here would
carry a profit nobody measured. Nothing is ever deleted.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.stale_live_rows [--apply --actor=shyam]
"""
from __future__ import annotations

import sys

from app.database import SessionLocal


def find(db, now=None) -> list[dict]:
    """Every open/pending Trade row with the exposure read's own verdict on it."""
    from app.models.trading import Trade
    from app.models.user import utcnow
    from app.services.live_opps import mt5_exposure

    now = now or utcnow()
    live = db.query(Trade).filter(Trade.status.in_(("open", "pending"))).all()
    symbols = sorted({t.symbol for t in live})
    if not symbols:
        return []
    exp = mt5_exposure(db, symbols, now)
    by_ticket = {str(e["ticket"]): e for s in symbols for e in (exp.get(s) or [])}
    out = []
    for t in live:
        e = by_ticket.get(str(t.ticket)) or {}
        out.append({"row": t, "absent": bool(e.get("absent")), "fresh": bool(e.get("fresh")),
                    "heartbeat_min": e.get("heartbeat_min"), "touched_min": e.get("touched_min"),
                    "account": e.get("account", "?"), "why": e.get("why", "")})
    return out


def retire(db, rows: list[dict], actor: str) -> dict:
    """Retire the absent PENDING rows, audited. Returns counts."""
    from app.models.user import utcnow
    from app.services.audit import audit

    now = utcnow()
    done, skipped_open = 0, 0
    for r in rows:
        if not r["absent"]:
            continue
        t = r["row"]
        if t.status != "pending":
            skipped_open += 1
            continue
        t.status, t.close_time, t.updated_at = "cancelled", now, now
        t.notes = ((t.notes + " | ") if t.notes else "") + (
            f"cancelled on the platform {now:%Y-%m-%d %H:%MZ} by {actor}: pending absent from MT5 — "
            f"{r['why']}")
        audit(db, "trade.cancel_stale_pending",
              f"ticket {t.ticket} {t.symbol} {t.direction} pending {t.entry_price} on {r['account']} "
              f"(opened {t.open_time:%Y-%m-%d}) — absent from the broker's live set for "
              f"{r['touched_min']} min under a {r['heartbeat_min']} min heartbeat; retired by explicit decision",
              user_id=t.user_id, actor=actor, commit=False)
        done += 1
    db.commit()
    return {"retired": done, "open_reported_only": skipped_open}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    apply, actor = False, ""
    for a in argv:
        if a == "--apply":
            apply = True
        if a.startswith("--actor="):
            actor = a.split("=", 1)[1].strip()
    if apply and not actor:
        print("--apply needs --actor=<name>: a retirement is a human decision and the audit line names who made it")
        return 2
    from app.services.live_opps import HEARTBEAT_FRESH_MIN, STALE_ROW_MIN

    db = SessionLocal()
    try:
        rows = find(db)
        absent = [r for r in rows if r["absent"]]
        print(f"stale-live-rows · {len(rows)} open/pending row(s) on the platform · rule: untouched > {STALE_ROW_MIN} min "
              f"while the account heartbeat is ≤ {HEARTBEAT_FRESH_MIN} min old → absent from the broker's live set")
        for r in rows:
            t = r["row"]
            verdict = ("ABSENT — platform record, not a position" if r["absent"]
                       else "LIVE (re-posted)" if r["fresh"]
                       else "UNKNOWN — heartbeat not fresh, absence not proven")
            print(f"  {t.ticket:<12} {t.symbol:<8} {t.direction:<4} {t.status:<8} entry {t.entry_price:g} lots {t.lots:g} "
                  f"{r['account']:<14} opened {t.open_time:%Y-%m-%d} touched {r['touched_min'] if r['touched_min'] is not None else '?'} min ago "
                  f"heartbeat {r['heartbeat_min'] if r['heartbeat_min'] is not None else '?'} min · {verdict}")
        print(f"\n{len(absent)} absent · {sum(1 for r in absent if r['row'].status == 'pending')} pending (retirable) · "
              f"{sum(1 for r in absent if r['row'].status == 'open')} open (reported only — the close deal is the reporter's to post)")
        if apply:
            res = retire(db, rows, actor)
            print(f"applied by {actor}: retired {res['retired']} pending record(s) (status cancelled, reason on the row, "
                  f"audit trade.cancel_stale_pending) · {res['open_reported_only']} open record(s) left as reported")
        elif absent:
            print("nothing written — add --apply --actor=<name> to retire the pending records")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
