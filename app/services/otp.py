"""SMS OTP issuing and verification. Providers are pluggable; the console
provider prints codes for development. OTPs are stored hashed (Iron Rule 4)."""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.user import OTPCode, utcnow
from app.security import generate_otp, hash_otp

log = logging.getLogger("brotherbot.otp")


def _send_sms(phone: str, message: str) -> None:
    s = get_settings()
    if s.sms_provider == "twilio" and s.twilio_sid:
        import httpx

        httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_sid}/Messages.json",
            auth=(s.twilio_sid, s.twilio_token),
            data={"From": s.twilio_from, "To": phone, "Body": message},
            timeout=10,
        )
    else:
        # Development: never log the code in production mode.
        if s.is_production:
            log.warning("SMS provider not configured; OTP for %s dropped", phone)
        else:
            print(f"[SMS→{phone}] {message}")


def issue_otp(db: Session, phone: str, purpose: str) -> None:
    s = get_settings()
    code = generate_otp()
    db.add(
        OTPCode(
            phone=phone,
            code_hash=hash_otp(phone, code),
            purpose=purpose,
            expires_at=utcnow() + timedelta(minutes=s.otp_ttl_minutes),
        )
    )
    db.commit()
    _send_sms(phone, f"Brother Bot verification code: {code}. Valid {s.otp_ttl_minutes} min. Never share it.")


def verify_otp(db: Session, phone: str, purpose: str, code: str) -> bool:
    s = get_settings()
    row = db.execute(
        select(OTPCode)
        .where(OTPCode.phone == phone, OTPCode.purpose == purpose, OTPCode.used.is_(False))
        .order_by(OTPCode.id.desc())
    ).scalars().first()
    if row is None:
        return False
    expires = row.expires_at
    if expires.tzinfo is None:
        from datetime import timezone
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < utcnow() or row.attempts >= s.otp_max_attempts:
        return False
    row.attempts += 1
    ok = row.code_hash == hash_otp(phone, code)
    if ok:
        row.used = True
    db.commit()
    return ok
