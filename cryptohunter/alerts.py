"""The alert outbox — Telegram, idempotent by (signal_id, event_seq,
recipient). The operator channel is Crypto Hunter's OWN (BB_CRYPTOHUNTER_
TELEGRAM_*); subscribers are rows of ch_subscriptions and deliver to their
own verified bot. Nothing here reads Stock Hunter's settings or writes its
tables.

The cap: at most `new_per_day_scanner` NEW-setup alerts per UTC calendar
day across the WHOLE scanner, operator included; lifecycle follow-ups of
an already-alerted setup never count and are never repeated (the unique
key). Over the cap the row is written CAPPED — visible, never sent.
A kill switch (settings.alerts_enabled, or the ch_controls row
alerts_paused=on) writes SUPPRESSED rows instead of sending.
"""
from __future__ import annotations

import html
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from cryptohunter import RULE
from cryptohunter.clock import aware, utc_day
from cryptohunter.models import ChAlert, ChControl, ChSignal, ChSignalEvent, ChSubscription

PENDING, SENDING, SENT, FAILED, UNKNOWN, CAPPED, SUPPRESSED = "PENDING", "SENDING", "SENT", "FAILED", "UNKNOWN", "CAPPED", "SUPPRESSED"
BACKOFF = (timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=10))
SENDING_STUCK = timedelta(minutes=2)
OPERATOR = "operator"
LIFECYCLE_KINDS = ("TRIGGERED", "TP1", "INVALIDATED", "UNFILLED", "EXPIRED", "COMPLETED", "AMBIGUOUS")


def _n(x, d=None) -> str:
    if x is None:
        return "UNAVAILABLE"
    try:
        return f"{float(x):.{d}f}" if d is not None else f"{float(x):.8g}"
    except (TypeError, ValueError):
        return "UNAVAILABLE"


def _ts(dt: datetime | None) -> str:
    return f"{aware(dt):%Y-%m-%d %H:%M}Z" if dt else "UNAVAILABLE"


def render(sig: ChSignal, ev: ChSignalEvent) -> str:
    arrow = "🟢" if sig.direction == "BUY" else "🔴"
    fam = (sig.evidence or {}).get("family") or {}
    conds = [c for c in fam.get("conditions", []) if c.get("passed")]
    ev_line = " · ".join(f"{html.escape(str(c['name']))} {html.escape(str(c['value']))} ✓" for c in conds[:4])
    head = {
        "NEW": f"{arrow} <b>{sig.direction} {html.escape(sig.symbol)}</b> — {sig.family} · Binance SPOT · {sig.order_type}",
        "TRIGGERED": f"✅ <b>ENTRY REACHED (simulated) — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "TP1": f"🎯 <b>TP1 reached (simulated) — {sig.direction} {html.escape(sig.symbol)}</b>",
        "INVALIDATED": f"⛔ <b>INVALIDATED — {sig.direction} {html.escape(sig.symbol)}</b>",
        "UNFILLED": f"⏹ <b>UNFILLED — {sig.direction} {html.escape(sig.symbol)}</b>",
        "EXPIRED": f"⏹ <b>EXPIRED — {sig.direction} {html.escape(sig.symbol)}</b>",
        "COMPLETED": f"🏁 <b>COMPLETED — {sig.direction} {html.escape(sig.symbol)}</b>",
        "AMBIGUOUS": f"❔ <b>AMBIGUOUS — {sig.direction} {html.escape(sig.symbol)}</b>",
    }.get(ev.kind, f"<b>{ev.kind} — {html.escape(sig.symbol)}</b>")
    lines = [head, "<b>RESEARCH ALERT — INFORMATION ONLY, NON-EXECUTABLE</b> · a plan for a human to inspect; no order is placed by anyone", ""]
    if ev.kind == "NEW":
        cost = ((sig.evidence or {}).get("cost") or {})
        lines += [
            f"<b>STATUS: WAIT FOR ENTRY</b> — {sig.direction} {sig.order_type} at {_n(sig.entry)}; window to {_ts(sig.expires_at)}; "
            f"invalid if a 5m candle CLOSES through {_n(sig.invalidation)}",
            f"Data: <b>{html.escape(sig.data_label)}</b> — closed 5m candle to {_ts(sig.qualified_at)} · written {_ts(sig.created_at)} · "
            f"data age {_n(sig.data_age_min, 1)} min · book age {_n(sig.book_age_s, 0)} s",
            f"Price {_n(sig.price_at_qualify)} (closed 5m) · Entry {_n(sig.entry)} · SL {_n(sig.sl)} · TP1 {_n(sig.tp1)} · TP2 {_n(sig.tp2)}",
            f"R = {_n(sig.r_value)} · RR {_n(sig.rr, 2)} before costs · <b>{_n(sig.rr_net, 2)} after est. costs</b> "
            f"(fees+spread+slippage ≈ {_n(cost.get('total_bps'), 1)} bps = {_n(sig.cost_r, 3)} R; {html.escape(str(cost.get('fee_label') or ''))[:80]})",
            f"4h {sig.trend_4h or '?'} · 1h {sig.trend_1h or '?'} · market {sig.market_regime or '?'} · RVOL {_n(sig.rvol_at_qualify, 2)}× · "
            f"spread {_n(sig.spread_bps_at_qualify, 1)} bps · ATR1h {_n(sig.atr_1h)} · session {sig.session}",
            f"Evidence: {ev_line or 'see detail page'}",
        ]
    else:
        lines += [html.escape(ev.detail), f"at 5m candle {_ts(ev.candle_ts)}",
                  f"Levels: entry {_n(sig.entry)} · SL {_n(sig.sl)} · TP1 {_n(sig.tp1)} · TP2 {_n(sig.tp2)}"]
        if ev.kind in ("COMPLETED", "EXPIRED"):
            if sig.result_r is not None and sig.entry_state == "TRIGGERED":
                lines.append(f"Result {sig.result_r:+.2f} R gross (paper, from closed candles, before costs; est. cost {_n(sig.cost_r, 3)} R)")
        if ev.kind in ("INVALIDATED", "UNFILLED"):
            lines.append("Result: UNFILLED — the entry was never reached; no win, no loss")
        if ev.kind == "AMBIGUOUS":
            lines.append("Result: AMBIGUOUS — no result claimed")
    lines += ["", f"Signal {html.escape(sig.signal_id)}", f"Source {html.escape(sig.data_source)} · {RULE} · thresholds UNTESTED"]
    return "\n".join(lines)


def control(db: Session, key: str) -> str:
    row = db.query(ChControl).filter_by(key=key).first()
    return (row.value or "") if row else ""


def scanner_new_today(db: Session, day) -> int:
    """Distinct setups whose NEW alert was written and not CAPPED/SUPPRESSED this UTC day — the scanner-wide count."""
    return (db.query(func.count(func.distinct(ChAlert.signal_id)))
            .filter(ChAlert.kind == "NEW", ChAlert.cap_day == day, ChAlert.status.notin_((CAPPED, SUPPRESSED))).scalar() or 0)


def _subscriber_recipients(db: Session, sig: ChSignal) -> list[tuple[int, ChSubscription]]:
    from app.models.platform import TelegramSettings

    out = []
    for sub in db.query(ChSubscription).filter_by(enabled=True).all():
        if sig.direction not in (sub.directions or ["BUY", "SELL"]):
            continue
        if sub.families and sig.family not in sub.families:
            continue
        if sub.min_score and (sig.score or 0) < sub.min_score:
            continue
        tg = db.query(TelegramSettings).filter_by(user_id=sub.user_id).first()
        if not tg or not tg.verified or not tg.bot_token_enc or not tg.chat_id:
            continue
        out.append((sub.user_id, sub))
    return out


def _holders_of_new(db: Session, signal_id: str) -> list[ChAlert]:
    return db.query(ChAlert).filter(ChAlert.signal_id == signal_id, ChAlert.event_seq == 1, ChAlert.status.in_((SENT, PENDING, SENDING))).all()


def _insert(db: Session, row: ChAlert) -> bool:
    nested = db.begin_nested()
    try:
        db.add(row)
        db.flush()
        nested.commit()
        return True
    except IntegrityError:
        nested.rollback()
        return False


def enqueue(db: Session, sig: ChSignal, ev: ChSignalEvent, now: datetime, settings) -> dict:
    """Write the outbox rows for one event. Never raises on a duplicate; never sends for synthetic data."""
    out = {"pending": 0, "capped": 0, "duplicate": 0, "skipped": 0, "suppressed": 0}
    if not sig.alert_eligible:
        out["skipped"] += 1
        return out
    if sig.data_source == "synthetic" and not getattr(settings, "alert_on_synthetic", False):
        out["skipped"] += 1
        return out
    if ev.seq > 1 and ev.kind not in LIFECYCLE_KINDS:
        out["skipped"] += 1          # ACTIVE and REVISION are recorded, never messaged
        return out
    paused = (not getattr(settings, "alerts_enabled", True)) or control(db, "alerts_paused") == "on"
    text = render(sig, ev)
    now = aware(now)
    day = utc_day(now)
    cap_ceiling = int(getattr(settings, "daily_cap", 5))
    scanner_cap = int(getattr(settings, "new_per_day_scanner", 5))
    recipients: list[tuple[str, int | None, str]] = []
    if ev.seq == 1:
        scanner_full = scanner_new_today(db, day) >= scanner_cap
        status_op = SUPPRESSED if paused else (CAPPED if scanner_full else PENDING)
        if settings.telegram_bot_token and settings.telegram_chat_id:
            recipients.append((OPERATOR, None, status_op))
        for user_id, sub in _subscriber_recipients(db, sig):
            cap = min(int(sub.max_per_day or cap_ceiling), cap_ceiling, scanner_cap)
            used = db.query(ChAlert).filter(ChAlert.user_id == user_id, ChAlert.kind == "NEW", ChAlert.cap_day == day,
                                            ChAlert.status.notin_((CAPPED, SUPPRESSED))).count()
            st = SUPPRESSED if paused else (PENDING if (used < cap and not scanner_full) else CAPPED)
            recipients.append((f"user:{user_id}", user_id, st))
    else:
        for holder in _holders_of_new(db, sig.signal_id):
            recipients.append((holder.recipient, holder.user_id, SUPPRESSED if paused else PENDING))
    for recipient, user_id, status in recipients:
        row = ChAlert(signal_id=sig.signal_id, event_seq=ev.seq, kind=ev.kind, recipient=recipient, user_id=user_id, channel="telegram",
                      text=text, status=status, next_attempt_at=now if status == PENDING else None, cap_day=day, created_at=now)
        if _insert(db, row):
            out[{PENDING: "pending", CAPPED: "capped", SUPPRESSED: "suppressed"}[status]] += 1
        else:
            out["duplicate"] += 1
    db.commit()
    return out


def _default_send(token: str, chat_id: str, text: str) -> bool:
    from app.services.notify import send_telegram

    return send_telegram(token, chat_id, text)


def _credentials(db: Session, row: ChAlert, settings) -> tuple[str, str] | None:
    if row.recipient == OPERATOR:
        return (settings.telegram_bot_token, settings.telegram_chat_id) if (settings.telegram_bot_token and settings.telegram_chat_id) else None
    from app.models.platform import TelegramSettings
    from app.security import decrypt_secret

    tg = db.query(TelegramSettings).filter_by(user_id=row.user_id).first()
    if not tg or not tg.bot_token_enc or not tg.chat_id:
        return None
    try:
        return decrypt_secret(tg.bot_token_enc), tg.chat_id
    except ValueError:
        return None


def reconcile_sending(db: Session, now: datetime) -> int:
    cutoff = aware(now) - SENDING_STUCK
    n = 0
    for row in db.query(ChAlert).filter(ChAlert.status == SENDING).all():
        if row.sending_since and aware(row.sending_since) <= cutoff:
            row.status, row.last_error = UNKNOWN, "delivery unknown: process ended between send and commit; not resent"
            n += 1
    if n:
        db.commit()
    return n


def deliver(db: Session, now: datetime, settings, send=None, limit: int = 50) -> dict:
    send = send or _default_send
    now = aware(now)
    out = {"sent": 0, "failed": 0, "final_failed": 0, "no_credentials": 0, "reconciled": reconcile_sending(db, now), "paused": 0}
    rows = db.query(ChAlert).filter(ChAlert.status == PENDING, ChAlert.next_attempt_at <= now).order_by(ChAlert.created_at).limit(limit).all()
    paused = (not getattr(settings, "alerts_enabled", True)) or control(db, "alerts_paused") == "on"
    for row in rows:
        if paused:
            row.status, row.last_error = SUPPRESSED, "alerts paused (kill switch) at delivery time"
            out["paused"] += 1
            db.commit()
            continue
        # a signal whose source is synthetic can never leave the box, whatever the row says
        sig = db.query(ChSignal).filter_by(signal_id=row.signal_id).first()
        if sig is not None and sig.data_source == "synthetic" and not getattr(settings, "alert_on_synthetic", False):
            row.status, row.last_error = SUPPRESSED, "synthetic market — never delivered"
            out["paused"] += 1
            db.commit()
            continue
        creds = _credentials(db, row, settings)
        if creds is None:
            row.status, row.last_error = FAILED, "no usable Telegram credentials for this recipient"
            out["no_credentials"] += 1
            db.commit()
            continue
        row.status, row.sending_since, row.attempts = SENDING, now, row.attempts + 1
        db.commit()
        ok, err = False, ""
        try:
            ok = bool(send(creds[0], creds[1], row.text))
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {str(exc)[:160]}"
        if ok:
            row.status, row.sent_at, row.sending_since, row.last_error = SENT, now, None, ""
            out["sent"] += 1
        else:
            row.sending_since = None
            row.last_error = err or "send returned false"
            if row.attempts - 1 < len(BACKOFF):
                row.status, row.next_attempt_at = PENDING, now + BACKOFF[row.attempts - 1]
                out["failed"] += 1
            else:
                row.status, row.next_attempt_at = FAILED, None
                out["final_failed"] += 1
        db.commit()
    return out


def outbox_counts(db: Session) -> dict:
    out = {s: 0 for s in (PENDING, SENDING, SENT, FAILED, UNKNOWN, CAPPED, SUPPRESSED)}
    for status, n in db.query(ChAlert.status, func.count(ChAlert.id)).group_by(ChAlert.status).all():
        out[status] = n
    return out
