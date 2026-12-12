"""Auth — email-first registration with a verification code, optional phone
(SMS OTP once a provider is configured), login by email OR phone (+TOTP),
account recovery via emailed code. Consent to terms + risk disclaimer is
recorded (compliance)."""
from __future__ import annotations

import logging
import secrets

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import SESSION_COOKIE, optional_user
from app.models.platform import NotificationPrefs, TelegramSettings
from app.models.trading import DEFAULT_SYMBOLS, BotSettings, RiskLimits, SymbolSetting, VPSStatus
from app.models.user import ConsentLog, User, UserSession, utcnow
from app.security import (
    create_session_token,
    hash_password,
    verify_password,
    verify_totp,
)
from app.services import ratelimit
from app.services.audit import audit, client_meta
from app.services.billing import generate_referral_code
from app.services.otp import issue_otp, verify_otp

log = logging.getLogger(__name__)

router = APIRouter(tags=["auth"])


def safe_next(raw: str | None, fallback: str) -> str:
    """Only same-site absolute PATHS survive. Rejects http(s):// targets,
    protocol-relative //evil.com, and backslash tricks."""
    nxt = (raw or "").strip()
    if not nxt.startswith("/") or nxt.startswith("//") or nxt.startswith("/\\"):
        return fallback
    return nxt



def _norm_phone(phone: str) -> str:
    p = phone.strip().replace(" ", "").replace("-", "")
    return p if p.startswith("+") else "+" + p


def _norm_identifier(value: str) -> str:
    """Email → lowercased; anything else → normalized phone."""
    value = value.strip()
    return value.lower() if "@" in value else _norm_phone(value)


def _find_user(db: Session, identifier: str) -> User | None:
    if "@" in identifier:
        return db.query(User).filter_by(email=identifier).first()
    return db.query(User).filter_by(phone=identifier).first()


def _render(request: Request, name: str, **ctx):
    from app.templating import templates

    return templates.TemplateResponse(request, f"public/{name}.html", {"user": None, **ctx})


def _start_session(db: Session, request: Request, user: User) -> RedirectResponse:
    sid = secrets.token_hex(24)
    meta = client_meta(request)
    db.add(UserSession(session_id=sid, user_id=user.id, **meta))
    user.last_login_at = utcnow()
    audit(db, "login", "session started", user_id=user.id, request=request, commit=False)
    db.commit()
    from app.services.access import home_for

    dest = home_for(user)
    if dest == "/dashboard":
        from app.models.trading import MT5Account

        # New traders land on the onboarding checklist until MT5 is connected.
        has_accounts = db.query(MT5Account).filter_by(user_id=user.id).count() > 0
        dest = "/dashboard" if has_accounts else "/welcome"
    # v4.99 (#5) — OPEN REDIRECT. `next` came straight off the query
    # string, so a crafted link could bounce a freshly authenticated user
    # to any external site with the session already established. Only a
    # local path is honoured; anything else falls back to the normal
    # destination.
    nxt = safe_next(request.query_params.get("next"), dest)
    from app.services.access import may_open

    if nxt != dest and not may_open(user, "GET", nxt.split("?")[0]):
        nxt = dest                  # v5.223: never land a user on a page their access refuses
    resp = RedirectResponse(nxt, status_code=302)
    resp.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id, user.role, sid),
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        max_age=60 * 60 * 24 * 14,
    )
    return resp


def _send_verification(db: Session, user: User) -> str:
    """Sends a registration code to the user's best channel; returns the
    destination it went to (email preferred — SMS needs a configured provider)."""
    if user.email:
        issue_otp(db, user.email, "register", channel="email")
        return user.email
    issue_otp(db, user.phone, "register", channel="sms")
    return user.phone


# --- registration ----------------------------------------------------------


def _register_page(request: Request, db: Session, ref: str = "", error: str | None = None, **typed):
    """The form, with a FRESH ticket every time it is drawn (v5.224): a ticket
    is one-use, and a person correcting a field gets a new question with it.
    What they typed comes back, except the password. Closed = no form."""
    from app.services import reg_guard

    if not reg_guard.is_open(db):
        return _render(request, "register", ref=ref, error=error, closed=True, guard=None, typed={})
    return _render(request, "register", ref=ref, error=error, closed=False,
                   guard=reg_guard.issue_ticket(), typed=typed)


@router.get("/register")
def register_form(request: Request, ref: str = "", db: Session = Depends(get_db)):
    return _register_page(request, db, ref=ref)


@router.post("/register")
def register(
    request: Request,
    email: str = Form(""),
    phone: str = Form(""),
    password: str = Form(""),
    name: str = Form(""),
    country: str = Form(""),
    timezone: str = Form("UTC"),
    language: str = Form("en"),
    referral_code: str = Form(""),
    accept_terms: str = Form(None),
    accept_risk: str = Form(None),
    # v5.224 — what the guard reads (services/reg_guard.py): the signed ticket,
    # the page script's proof, the answer to the question, and the two
    # honeypots a person never sees. Declared, not read from the raw body, so
    # this route stays a plain function: it sends mail and asks DNS, and must
    # run in the worker pool, never on the event loop.
    ticket: str = Form(""),
    pow: str = Form(""),
    answer: str = Form(""),
    website: str = Form(""),
    fax_number: str = Form(""),
    db: Session = Depends(get_db),
):
    from app.services import reg_guard

    email = email.strip().lower()
    phone = _norm_phone(phone) if phone.strip() else None
    ip = request.client.host if request.client else "?"
    typed = {"email": email, "phone": phone or "", "name": name[:120], "country": country[:64]}

    def again(error: str):
        return _register_page(request, db, ref=referral_code, error=error, **typed)

    # v5.224 — THE GUARD RUNS FIRST. Everything below this block creates a
    # row or sends a mail; nothing above it does. A refusal is one log row
    # (services/reg_guard.py) and the page; no user, no code, no admin notice.
    verdict = reg_guard.judge(db, ip=ip, user_agent=request.headers.get("user-agent", ""), email=email,
                              form={"ticket": ticket, "pow": pow, "answer": answer,
                                    "website": website, "fax_number": fax_number})
    if isinstance(verdict, reg_guard.Refusal):
        return again(verdict.message)

    # v5.224 — an email address is REQUIRED: it is the verification channel.
    # (Phone alone was accepted until 5.223 and its code went nowhere: no SMS
    # provider is configured, so such a row could never be verified.)
    if not email:
        return again("An email address is required (it's how we verify your account).")
    if not accept_terms or not accept_risk:
        return again("You must accept the Terms and the Risk Disclaimer.")
    if len(password) < 8:
        return again("Password must be at least 8 characters.")
    if db.query(User).filter_by(email=email).first():
        return again("This email is already registered.")
    if phone and db.query(User).filter_by(phone=phone).first():
        return again("This phone number is already registered.")

    referrer = db.query(User).filter_by(referral_code=referral_code).first() if referral_code else None
    user = User(                                 # approval_status: PENDING_APPROVAL (the model's default)
        email=email or None,
        phone=phone,
        password_hash=hash_password(password),
        name=name[:120],
        country=country[:64],
        timezone=timezone[:64],
        language=language[:16],
        referral_code=generate_referral_code(),
        referred_by_id=referrer.id if referrer else None,
    )
    db.add(user)
    db.flush()

    # Provision per-user defaults so every module works from first login.
    db.add(BotSettings(user_id=user.id, bot="v18"))
    db.add(BotSettings(user_id=user.id, bot="v7"))
    db.add(RiskLimits(user_id=user.id))
    db.add(TelegramSettings(user_id=user.id))
    db.add(NotificationPrefs(user_id=user.id))
    db.add(VPSStatus(user_id=user.id))
    for sym in DEFAULT_SYMBOLS:
        db.add(SymbolSetting(user_id=user.id, symbol=sym, enabled=sym in ("GOLD", "SILVER", "US100", "EURUSD")))
    meta = client_meta(request)
    for doc in ("terms", "risk"):
        db.add(ConsentLog(user_id=user.id, document=doc, ip=meta["ip"]))
    audit(db, "register", f"email={email or '-'} phone={phone or '-'}",
          user_id=user.id, request=request, commit=False)
    try:
        db.commit()
    except IntegrityError as exc:
        # v5.41 (PLAT01) — the database refused a row the model allows (a
        # stale unique index). A 500 tells the person nothing and the admin
        # less; the log names the constraint, the page says what happened.
        db.rollback()
        log.error("register refused by a database constraint: %s", str(exc.orig)[:300])
        return again("Your account could not be saved: the database refused it "
                     "(a schema constraint — the platform log names it, and the "
                     "schema guard on /admin/engineering shows the fix). Nothing "
                     "was created; please tell the administrator.")

    # The accepted post is logged with its ticket number: that row is what
    # makes the ticket one-use, and what the hourly and daily counts read.
    reg_guard.record(db, reg_guard.ACCEPTED, "", ip, email, verdict["nonce"],
                     request.headers.get("user-agent", ""), user_id=user.id)

    # v5.224 — the admins are told when the ADDRESS IS VERIFIED (see /verify),
    # not here: until the emailed code comes back this is a form post from an
    # unproven mailbox, listed on /admin/registrations and nowhere louder.
    dest = _send_verification(db, user)
    return RedirectResponse(f"/verify?dest={dest}", status_code=302)


def _no_access_page(request: Request, user: User):
    """What a correct password gets when the account may not come in. Shown
    only AFTER the password (or the emailed code) proved who is asking, so a
    stranger cannot read an account's status off the login form."""
    return _render(request, "pending", status=user.account_status)


@router.get("/verify")
def verify_form(request: Request, dest: str = "", phone: str = ""):
    # `phone` kept for old links/bookmarks.
    return _render(request, "verify", dest=dest or phone, error=None)


@router.post("/verify")
def verify(request: Request, dest: str = Form(...), code: str = Form(...), db: Session = Depends(get_db)):
    dest = _norm_identifier(dest)
    user = _find_user(db, dest)
    if user is None:
        return RedirectResponse("/register", status_code=302)
    if not verify_otp(db, dest, "register", code.strip()):
        return _render(request, "verify", dest=dest, error="Invalid or expired code.")
    first_proof = not user.is_verified
    if "@" in dest:
        user.email_verified = True
        audit(db, "email_verified", dest, user_id=user.id, request=request, commit=False)
    else:
        user.phone_verified = True
        audit(db, "phone_verified", dest, user_id=user.id, request=request, commit=False)
    db.commit()
    # v5.224 — a registration is complete when its mailbox is proven; THAT is
    # when every admin is told (in-app, and on their own Telegram bot). Best
    # effort: a Telegram hiccup must not turn a verified address into an error.
    if first_proof and user.approval_status == "PENDING_APPROVAL":
        try:
            from app.services.user_admin import announce_registration

            announce_registration(db, user)
        except Exception:                        # noqa: BLE001
            db.rollback()
            log.exception("registration notice failed for user %s", user.id)
    # v5.223 — a verified address is not an approved account. The code proves
    # the mailbox; only an admin's decision opens the platform.
    if not user.has_access:
        return _no_access_page(request, user)
    return _start_session(db, request, user)


@router.post("/verify/resend")
def verify_resend(request: Request, dest: str = Form(...), db: Session = Depends(get_db)):
    """v5.224 — a code is re-sent only to an address that belongs to an
    account still waiting to verify. Until 5.223 this route mailed a code to
    ANY address typed into it, account or not: an open door for spending
    Brevo mails on strangers. The answer on screen is the same either way, so
    the route does not say which addresses are registered."""
    dest = _norm_identifier(dest)
    ip = request.client.host if request.client else "?"
    user = _find_user(db, dest)
    if (user is not None and not user.is_verified
            and ratelimit.allow("otp_send", dest) and ratelimit.allow("otp_send_ip", ip)):
        issue_otp(db, dest, "register", channel="email" if "@" in dest else "sms")
    return RedirectResponse(f"/verify?dest={dest}", status_code=302)


# --- login -----------------------------------------------------------------


@router.get("/login")
def login_form(request: Request, next: str = "", user=Depends(optional_user)):
    if user:
        from app.services.access import home_for

        return RedirectResponse("/dashboard" if user.has_full_access else home_for(user), status_code=302)
    return _render(request, "login", error=None, next=next)


@router.post("/login")
def login(
    request: Request,
    phone: str = Form(...),  # field carries email OR phone (kept name for compat)
    password: str = Form(...),
    totp: str = Form(""),
    db: Session = Depends(get_db),
):
    identifier = _norm_identifier(phone)
    ip = request.client.host if request.client else "?"
    if not ratelimit.allow("login", f"{identifier}:{ip}") or ratelimit.is_locked("login_fail", identifier):
        audit(db, "login_blocked", f"rate-limited id={identifier}", request=request)
        return _render(request, "login",
                       error="Too many attempts. This account is temporarily locked — try again in 15 minutes.",
                       next="")
    user = _find_user(db, identifier)
    if user is None or not verify_password(password, user.password_hash):
        ratelimit.record("login_fail", identifier)
        audit(db, "login_failed", f"id={identifier}", request=request)
        return _render(request, "login", error="Invalid email/phone or password.", next="")
    if user.is_banned:
        return _render(request, "login", error="This account is banned.", next="")
    if user.is_suspended:
        return _render(request, "login", error="This account is suspended — contact support.", next="")
    if not user.is_verified:
        _send_verification(db, user)
        return RedirectResponse(f"/verify?dest={user.primary_contact}", status_code=302)
    if not user.has_access:
        # v5.223 — PENDING_APPROVAL or REJECTED: the password was right and
        # there is still no session. Audited, so the admin sees who is waiting.
        audit(db, "login_denied", f"status={user.account_status}", user_id=user.id, request=request)
        return _no_access_page(request, user)
    if user.totp_enabled:
        if not totp:
            return _render(request, "login", error=None, next="", needs_totp=True, phone=identifier)
        if not verify_totp(user.totp_secret, totp.strip()):
            ratelimit.record("login_fail", identifier)
            return _render(request, "login", error="Invalid 2FA code.", next="", needs_totp=True, phone=identifier)
    ratelimit.clear("login_fail", identifier)
    return _start_session(db, request, user)


@router.get("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        from app.security import decode_session_token

        payload = decode_session_token(token)
        if payload:
            sess = db.query(UserSession).filter_by(session_id=payload.get("sid", "")).first()
            if sess:
                sess.revoked = True
                db.commit()
    resp = RedirectResponse("/", status_code=302)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


# --- account recovery (forgot password) ------------------------------------


@router.get("/forgot")
def forgot_form(request: Request):
    return _render(request, "forgot", stage="identifier", error=None, dest="")


@router.post("/forgot")
def forgot_send(request: Request, dest: str = Form(...), db: Session = Depends(get_db)):
    dest = _norm_identifier(dest)
    ip = request.client.host if request.client else "?"
    if not ratelimit.allow("forgot", ip) or not ratelimit.allow("otp_send", dest):
        return _render(request, "forgot", stage="code", error=None, dest=dest)
    user = _find_user(db, dest)
    if user:
        # Recovery codes go to the address the user typed — email preferred.
        issue_otp(db, dest, "reset", channel="email" if "@" in dest else "sms")
    # Same response either way — don't leak which accounts exist.
    return _render(request, "forgot", stage="code", error=None, dest=dest)


@router.post("/forgot/reset")
def forgot_reset(
    request: Request,
    dest: str = Form(...),
    code: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    dest = _norm_identifier(dest)
    user = _find_user(db, dest)
    if user is None or not verify_otp(db, dest, "reset", code.strip()):
        return _render(request, "forgot", stage="code", error="Invalid or expired code.", dest=dest)
    if len(password) < 8:
        return _render(request, "forgot", stage="code", error="Password must be at least 8 characters.", dest=dest)
    user.password_hash = hash_password(password)
    if "@" in dest:
        user.email_verified = True  # proving the emailed code also confirms the address
    audit(db, "password_reset", f"via code to {dest}", user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/login", status_code=302)
