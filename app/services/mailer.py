"""Outbound email. Providers:

- console (default): prints the mail — development only.
- smtp: any SMTP relay (Brevo/Mailjet/Gmail SMTP creds via BB_SMTP_*).
- brevo: Brevo (ex-Sendinblue) HTTP API — free tier ~300 mails/day,
  no SMTP port needed (useful on VPSes that block port 25/587).

Sends are best-effort: failures are logged, never raised into request paths.
"""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr

import httpx

from app.config import get_settings

log = logging.getLogger("brotherbot.mailer")


def _send_smtp(to: str, subject: str, body: str, cfg: dict | None = None) -> bool:
    s = get_settings()
    cfg = cfg or {}
    host = cfg.get("smtp_host") or s.smtp_host
    port = cfg.get("smtp_port") or s.smtp_port
    user = cfg.get("smtp_user") or s.smtp_user
    pwd = cfg.get("api_key") or s.smtp_password
    msg = EmailMessage()
    msg["From"] = cfg.get("from") or s.email_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    if int(port) == 465:
        server = smtplib.SMTP_SSL(host, int(port), timeout=15)
    else:
        server = smtplib.SMTP(host, int(port), timeout=15)
        server.starttls()
    try:
        if user:
            server.login(user, pwd)
        server.send_message(msg)
        return True
    finally:
        server.quit()


def _send_brevo(to: str, subject: str, body: str, cfg: dict | None = None) -> bool:
    s = get_settings()
    cfg = cfg or {}
    from_name, from_email = parseaddr(cfg.get("from") or s.email_from)
    resp = httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": cfg.get("api_key") or s.brevo_api_key,
                 "content-type": "application/json"},
        json={
            "sender": {"name": from_name or "Brother Bot", "email": from_email},
            "to": [{"email": to}],
            "subject": subject,
            "textContent": body,
        },
        timeout=15,
    )
    if resp.status_code >= 300:
        log.warning("brevo send failed %s: %s", resp.status_code, resp.text[:200])
        _note(f"Brevo answered HTTP {resp.status_code}: {resp.text[:160]}")
        return False
    _note(f"Brevo accepted the mail (HTTP {resp.status_code})")
    return True


# v5.223 — THE LAST SEND IS A RECORD, NOT A LOG LINE. "Is the application
# actually using the configured key?" could only be answered by reading the
# container log at the right moment. Every send now leaves one row
# (`email_last`: when, through what, accepted or refused and the provider's
# own words; the recipient is masked, the key is never in it), and
# /admin/email shows it. One row, overwritten: a witness, not an archive.
_detail = ""


def _note(text: str) -> None:
    global _detail
    _detail = text


def _mask(addr: str) -> str:
    name, _, domain = addr.partition("@")
    return (name[:2] + "…@" + domain) if domain else addr[:3] + "…"


def _record(to: str, subject: str, via: str, ok: bool) -> None:
    import json
    from datetime import datetime, timezone

    try:
        from app.database import SessionLocal
        from app.models.platform import SystemSetting

        value = json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ok": bool(ok),
                            "via": via, "to": _mask(to), "subject": subject[:80], "detail": _detail[:200]})
        db = SessionLocal()
        try:
            row = db.query(SystemSetting).filter_by(key="email_last").first()
            if row is None:
                db.add(SystemSetting(key="email_last", value=value))
            else:
                row.value = value
            db.commit()
        finally:
            db.close()
    except Exception as exc:                     # noqa: BLE001 — a record never breaks a send
        log.warning("email_last not recorded: %s", exc)


def last_send() -> dict:
    """The newest send's record, or {} when none was ever recorded."""
    import json

    try:
        from app.database import SessionLocal
        from app.models.platform import SystemSetting

        db = SessionLocal()
        try:
            row = db.query(SystemSetting).filter_by(key="email_last").first()
        finally:
            db.close()
        return json.loads(row.value) if row and row.value else {}
    except Exception:                            # noqa: BLE001
        return {}


def active_route() -> dict:
    """Which provider and which key a send would use RIGHT NOW, by the same
    order `send_email` decides in: the admin form's database row first, .env
    second. {provider, source, has_key, from}; never the key."""
    s = get_settings()
    cfg = db_config()
    if cfg.get("provider") == "brevo" and cfg.get("api_key"):
        return {"provider": "brevo", "source": "admin form (database)", "has_key": True, "from": cfg.get("from") or s.email_from}
    if cfg.get("provider") == "smtp" and cfg.get("smtp_host"):
        return {"provider": "smtp", "source": "admin form (database)", "has_key": bool(cfg.get("api_key")), "from": cfg.get("from") or s.email_from}
    if s.email_provider == "smtp" and s.smtp_host:
        return {"provider": "smtp", "source": ".env (BB_SMTP_*)", "has_key": bool(s.smtp_password), "from": s.email_from}
    if s.email_provider == "brevo" and s.brevo_api_key:
        return {"provider": "brevo", "source": ".env (BB_BREVO_API_KEY)", "has_key": True, "from": s.email_from}
    return {"provider": "none" if s.is_production else "console", "source": "nothing configured", "has_key": False,
            "from": s.email_from}


def active_brevo_key() -> str:
    """The Brevo key a send would use, for the admin's on-demand check. Empty
    when the active route is not Brevo. Returned to server code only."""
    route = active_route()
    if route["provider"] != "brevo":
        return ""
    if route["source"].startswith("admin form"):
        return db_config().get("api_key", "")
    return get_settings().brevo_api_key


def db_config() -> dict:
    """v4.93 — email config from the DATABASE first, .env second.

    WHY: the .env path required a terminal, a text editor and a secret
    typed at a shell prompt — and the first attempt at that ended with a
    live API key pasted into a chat window. Storing it through the admin
    form keeps the key encrypted at rest (Iron Rule 4), out of shell
    history, and out of any transcript. .env still wins nothing and
    loses nothing: it remains the fallback for boxes configured that way.
    """
    try:
        from app.database import SessionLocal
        from app.models.platform import SystemSetting
        from app.security import decrypt_secret

        db = SessionLocal()
        try:
            rows = {r.key: r.value for r in db.query(SystemSetting)
                    .filter(SystemSetting.key.like("email_%")).all()}
        finally:
            db.close()
        if not rows.get("email_provider"):
            return {}
        key = rows.get("email_api_key_enc") or ""
        return {"provider": rows.get("email_provider", ""),
                "api_key": decrypt_secret(key) if key else "",
                "from": rows.get("email_from", ""),
                "smtp_host": rows.get("email_smtp_host", ""),
                "smtp_port": int(rows.get("email_smtp_port") or 587),
                "smtp_user": rows.get("email_smtp_user", "")}
    except Exception as exc:                     # never break a send path
        log.warning("email db_config unavailable: %s", exc)
        return {}


def send_email(to: str, subject: str, body: str) -> bool:
    s = get_settings()
    cfg = db_config()
    _note("")
    via, ok = "none", False
    try:
        if cfg.get("provider") == "brevo" and cfg.get("api_key"):
            via = "brevo · admin form (database)"
            ok = _send_brevo(to, subject, body, cfg)
        elif cfg.get("provider") == "smtp" and cfg.get("smtp_host"):
            via = "smtp · admin form (database)"
            ok = _send_smtp(to, subject, body, cfg)
        elif s.email_provider == "smtp" and s.smtp_host:
            via = "smtp · .env"
            ok = _send_smtp(to, subject, body)
        elif s.email_provider == "brevo" and s.brevo_api_key:
            via = "brevo · .env"
            ok = _send_brevo(to, subject, body)
        elif s.is_production:
            log.warning("email provider not configured; mail to %s dropped", to)
            _note("no provider configured — the mail was dropped")
        else:
            print(f"[EMAIL→{to}] {subject}\n{body}")
            return True                          # development console: nothing left the box, nothing to record
    except Exception as exc:  # never break a request over a mail failure
        log.warning("email send to %s failed: %s", to, exc)
        _note(f"{type(exc).__name__}: {str(exc)[:140]}")
        ok = False
    _record(to, subject, via, ok)
    return ok
