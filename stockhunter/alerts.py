"""The alert outbox — Telegram only (decision 4), idempotent by key.

One row per (signal_id, event_seq, recipient). The unique constraint IS
the duplicate suppression: an insert that conflicts means the alert
exists, and nothing else happens. Recipients: the operator channel
(every qualified alert, exempt from every cap) and the subscribers whose
filters match. Follow-up events go only to recipients that hold the NEW
row of that signal.

The cap (decision 5): NEW-setup alerts per subscriber per
America/New_York day, max 15, reset at midnight New York. Follow-ups of
a setup already sent are not counted. Over the cap the row is written
CAPPED — visible, never sent.

Delivery: PENDING → SENDING (committed) → SENT | FAILED (backoff 30 s,
2 min, 10 min, then final). A SENDING row older than two minutes was a
crash between send and commit: it becomes UNKNOWN and is never resent,
because Telegram's API is not idempotent and a doubled message is worse
than an unsure one.

The text names the signal as RESEARCH / NON-EXECUTABLE, and no number
is rendered that the validator did not compute.
"""
from __future__ import annotations

import html
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from stockhunter import RULE
from stockhunter.clock import ET, aware
from stockhunter.models import ShAlert, ShSignal, ShSignalEvent, ShSubscription

PENDING, SENDING, SENT, FAILED, UNKNOWN, CAPPED = "PENDING", "SENDING", "SENT", "FAILED", "UNKNOWN", "CAPPED"
BACKOFF = (timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=10))
SENDING_STUCK = timedelta(minutes=2)
OPERATOR = "operator"


def _n(x, d=2) -> str:
    if x is None:
        return "UNAVAILABLE"
    try:
        return f"{float(x):,.{d}f}"
    except (TypeError, ValueError):
        return "UNAVAILABLE"


def _ts(dt: datetime | None) -> str:
    if dt is None:
        return "UNAVAILABLE"
    local = aware(dt).astimezone(ET)
    return f"{local:%Y-%m-%d %H:%M} ET"


def render(sig: ShSignal, ev: ShSignalEvent) -> str:
    arrow = "🟢" if sig.direction == "BUY" else "🔴"
    conf = f"confirmed 1h {'✓' if sig.confirmed_1h else '✗'} · 1d {'✓' if sig.confirmed_1d else '✗'}"
    fam = sig.evidence.get("family") or {}
    conds = [c for c in fam.get("conditions", []) if c.get("passed")]
    ev_line = " · ".join(f"{html.escape(str(c['name']))} {html.escape(str(c['value']))} ✓" for c in conds[:4])
    head = {
        "NEW": f"{arrow} <b>{sig.direction} {html.escape(sig.symbol)}</b> — {sig.family} · 5m ({conf})",
        "TRIGGERED": f"✅ <b>ENTRY REACHED (simulated) — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "TP1": f"🎯 <b>TP1 reached — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "UPDATE": f"✏️ <b>UPDATE — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "INVALIDATED": f"⛔ <b>INVALIDATED — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "EXPIRED": f"⏹ <b>EXPIRED — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
        "COMPLETED": f"🏁 <b>COMPLETED — {sig.direction} {html.escape(sig.symbol)}</b> ({sig.family})",
    }.get(ev.kind, f"<b>{ev.kind} — {html.escape(sig.symbol)}</b>")
    lines = [head, "<b>RESEARCH ALERT — INFORMATION ONLY, NON-EXECUTABLE</b> · a plan for a human to inspect; no order is placed by anyone", ""]
    if ev.kind == "NEW":
        bar_end = aware(sig.qualified_at)
        label = sig.data_label or "UNKNOWN"
        from stockhunter.signals import order_type_label

        order = order_type_label(sig)
        dist = abs(sig.entry - sig.price_at_qualify)
        gates = (sig.evidence or {}).get("gates") or {}
        status_word = "READY FOR REVIEW" if gates.get("verdict") == "READY" else "WAIT FOR ENTRY"
        lines += [
            f"<b>STATUS: {status_word}</b> — {order} at {_n(sig.entry)} ({_n(dist)} from the price); "
            f"window to {_ts(sig.expires_at)}; invalid if a 5m close goes back through {_n(sig.trigger_level)}",
            f"Data: <b>{html.escape(label)}</b> — closed 5m bar {_ts(bar_end - timedelta(minutes=5))}–{bar_end.astimezone(ET):%H:%M} ET · "
            f"alert created {_ts(sig.created_at)} · data age {_n(sig.data_age_min, 1)} min (feed delay {sig.provider_delay_min} min)",
            f"Price {_n(sig.price_at_qualify)} at {_ts(sig.qualified_at)} (closed 5m bar)",
            f"Entry {_n(sig.entry)} · SL {_n(sig.sl)} · TP1 {_n(sig.tp1)} · TP2 {_n(sig.tp2)}",
            f"R = {_n(sig.r_value)} · RR {_n(sig.rr, 1)} (before costs) · Session {sig.session_tier}",
            "",
            f"RVOL {_n(sig.rvol_at_qualify, 1)}× ({html.escape(str((sig.evidence.get('metrics') or {}).get('rvol_basis', '')))})"
            f" · Δ {_n(sig.pct_change_at_qualify, 1)}% · $vol {_n((sig.evidence.get('metrics') or {}).get('dollar_volume_today'), 0)}"
            f" · ATR1d {_n(((sig.evidence.get('metrics') or {}).get('atr_1d')))}",
            f"Evidence: {ev_line or 'see detail page'}",
            f"Catalyst: {html.escape((sig.evidence.get('catalyst') or 'NOT AVAILABLE (provider tier)'))}",
        ]
    else:
        lines += [html.escape(ev.detail), f"at bar {_ts(ev.bar_ts)}",
                  f"Levels: entry {_n(sig.entry)} · SL {_n(sig.sl)} · TP1 {_n(sig.tp1)} · TP2 {_n(sig.tp2)}"]
        if ev.kind in ("COMPLETED", "INVALIDATED", "EXPIRED"):
            if sig.result_r is not None and sig.entry_state == "TRIGGERED":
                lines.append(f"Result {sig.result_r:+.2f} R (paper, from closed bars, before costs)")
            else:
                lines.append("Result: UNFILLED — the entry was never reached; no win, no loss")
    lines += ["", f"Signal {html.escape(sig.signal_id)}",
              f"Source {html.escape(sig.data_source)} · {RULE} · thresholds UNTESTED"]
    return "\n".join(lines)


def _cap_day(now: datetime):
    return aware(now).astimezone(ET).date()


LIFECYCLE_KINDS = ("TRIGGERED", "TP1", "INVALIDATED", "EXPIRED", "COMPLETED")   # follow-ups worth a message


def scanner_new_today(db: Session, day) -> int:
    """Distinct setups whose NEW alert was written (not CAPPED) this New York day — the scanner-wide count (5.175)."""
    return (db.query(func.count(func.distinct(ShAlert.signal_id)))
            .filter(ShAlert.kind == "NEW", ShAlert.cap_day == day, ShAlert.status != CAPPED).scalar() or 0)


def _subscriber_recipients(db: Session, sig: ShSignal) -> list[tuple[int, ShSubscription]]:
    from app.models.platform import TelegramSettings

    out = []
    for sub in db.query(ShSubscription).filter_by(enabled=True).all():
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


def _holders_of_new(db: Session, signal_id: str) -> list[ShAlert]:
    return (db.query(ShAlert).filter(ShAlert.signal_id == signal_id, ShAlert.event_seq == 1,
                                     ShAlert.status.in_((SENT, PENDING, SENDING))).all())


def _insert(db: Session, row: ShAlert) -> bool:
    """Insert or no-op on the unique key. Returns True when inserted."""
    nested = db.begin_nested()
    try:
        db.add(row)
        db.flush()
        nested.commit()
        return True
    except IntegrityError:
        nested.rollback()
        return False


def enqueue(db: Session, sig: ShSignal, ev: ShSignalEvent, now: datetime, settings) -> dict:
    """Write the outbox rows for one event. Never raises on a duplicate."""
    out = {"pending": 0, "capped": 0, "duplicate": 0, "skipped": 0}
    if not sig.alert_eligible:
        out["skipped"] += 1
        return out
    if ev.seq > 1 and ev.kind not in LIFECYCLE_KINDS:
        out["skipped"] += 1          # a level move (UPDATE) or a reclassification is recorded as an event, never messaged (5.175)
        return out
    text = render(sig, ev)
    now = aware(now)
    day = _cap_day(now)
    cap_ceiling = int(getattr(settings, "daily_cap", 15))
    scanner_cap = int(getattr(settings, "new_per_day_scanner", 3))
    recipients: list[tuple[str, int | None, str]] = []   # (recipient, user_id, status)
    if ev.seq == 1:
        # 5.175 (Shyam): at most `scanner_cap` NEW setups per New York day across the WHOLE scanner, the
        # operator included; the rows past it are written CAPPED — visible, never sent. Zero is a fine day.
        scanner_full = scanner_new_today(db, day) >= scanner_cap
        if settings.telegram_bot_token and settings.telegram_chat_id:
            recipients.append((OPERATOR, None, CAPPED if scanner_full else PENDING))
        for user_id, sub in _subscriber_recipients(db, sig):
            cap = min(int(sub.max_per_day or cap_ceiling), cap_ceiling, scanner_cap)
            used = (db.query(ShAlert).filter(ShAlert.user_id == user_id, ShAlert.kind == "NEW",
                                             ShAlert.cap_day == day, ShAlert.status != CAPPED).count())
            recipients.append((f"user:{user_id}", user_id, PENDING if (used < cap and not scanner_full) else CAPPED))
    else:
        # lifecycle updates of an ALREADY-ALERTED setup: never capped, never repeated (the unique key)
        for holder in _holders_of_new(db, sig.signal_id):
            recipients.append((holder.recipient, holder.user_id, PENDING))
    for recipient, user_id, status in recipients:
        row = ShAlert(signal_id=sig.signal_id, event_seq=ev.seq, kind=ev.kind, recipient=recipient, user_id=user_id,
                      channel="telegram", text=text, status=status, next_attempt_at=now if status == PENDING else None,
                      cap_day=day, created_at=now)
        if _insert(db, row):
            out["pending" if status == PENDING else "capped"] += 1
        else:
            out["duplicate"] += 1
    db.commit()
    return out


def _default_send(token: str, chat_id: str, text: str) -> bool:
    from app.services.notify import send_telegram

    return send_telegram(token, chat_id, text)


def _credentials(db: Session, row: ShAlert, settings) -> tuple[str, str] | None:
    if row.recipient == OPERATOR:
        if settings.telegram_bot_token and settings.telegram_chat_id:
            return settings.telegram_bot_token, settings.telegram_chat_id
        return None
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
    """A row stuck in SENDING past the window is a crash between send and
    commit. UNKNOWN, never resent."""
    cutoff = aware(now) - SENDING_STUCK
    n = 0
    for row in db.query(ShAlert).filter(ShAlert.status == SENDING).all():
        if row.sending_since and aware(row.sending_since) <= cutoff:
            row.status = UNKNOWN
            row.last_error = "delivery unknown: process ended between send and commit; not resent"
            n += 1
    if n:
        db.commit()
    return n


def deliver(db: Session, now: datetime, settings, send=None, limit: int = 50) -> dict:
    send = send or _default_send
    now = aware(now)
    out = {"sent": 0, "failed": 0, "final_failed": 0, "no_credentials": 0, "reconciled": reconcile_sending(db, now)}
    rows = (db.query(ShAlert).filter(ShAlert.status == PENDING, ShAlert.next_attempt_at <= now)
            .order_by(ShAlert.created_at).limit(limit).all())
    for row in rows:
        creds = _credentials(db, row, settings)
        if creds is None:
            row.status, row.last_error = FAILED, "no usable Telegram credentials for this recipient"
            out["no_credentials"] += 1
            db.commit()
            continue
        row.status, row.sending_since, row.attempts = SENDING, now, row.attempts + 1
        db.commit()
        ok = False
        err = ""
        try:
            ok = bool(send(creds[0], creds[1], row.text))
        except Exception as exc:  # noqa: BLE001 — the row records it, the loop goes on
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
    out = {s: 0 for s in (PENDING, SENDING, SENT, FAILED, UNKNOWN, CAPPED)}
    for status, n in db.query(ShAlert.status, func.count(ShAlert.id)).group_by(ShAlert.status).all():
        out[status] = n
    return out
