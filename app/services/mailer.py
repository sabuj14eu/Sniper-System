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
        return False
    return True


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
    try:
        if cfg.get("provider") == "brevo" and cfg.get("api_key"):
            return _send_brevo(to, subject, body, cfg)
        if cfg.get("provider") == "smtp" and cfg.get("smtp_host"):
            return _send_smtp(to, subject, body, cfg)
        if s.email_provider == "smtp" and s.smtp_host:
            return _send_smtp(to, subject, body)
        if s.email_provider == "brevo" and s.brevo_api_key:
            return _send_brevo(to, subject, body)
        if s.is_production:
            log.warning("email provider not configured; mail to %s dropped", to)
            return False
        print(f"[EMAIL→{to}] {subject}\n{body}")
        return True
    except Exception as exc:  # never break a request over a mail failure
        log.warning("email send to %s failed: %s", to, exc)
        return False
