"""Admin back office: live dashboard, user management (suspend/ban/reset/
impersonate), broker management, finance, AI control panel, trading engine
monitor, server management, notifications centre, CMS, reports, compliance,
and super-admin tools (feature flags, system settings, maintenance mode)."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import SESSION_COOKIE, admin_user, superadmin_user
from app.models.billing import Invoice, Plan, Subscription, WalletTransaction
from app.models.platform import (
    ApiKey,
    Broker,
    CMSPost,
    FeatureFlag,
    Notification,
    ServerNode,
    SystemSetting,
    Ticket,
    WebhookLog,
)
from app.models.trading import MarketBias, MT5Account, Signal, Trade
from app.models.user import AuditLog, ConsentLog, User, UserSession, utcnow
from app.security import create_session_token, hash_password
from app.services import public_status
from app.services.audit import audit
from app.services.notify import notify_user
from app.templating import templates

router = APIRouter(prefix="/admin", tags=["admin"])


def _page(request: Request, name: str, user: User, active: str, **ctx):
    return templates.TemplateResponse(request, f"admin/{name}.html", {"user": user, "active": active, **ctx})


def _pending_rows(db: Session) -> list[User]:
    """v5.223 — the registrations waiting for a decision, oldest first, for
    the notification panel (admin dashboard, Users, Notifications centre).
    v5.224: those with a VERIFIED address; a form post nobody confirmed is on
    /admin/registrations."""
    from app.services.user_admin import pending_rows

    return pending_rows(db)


# --- dashboard -------------------------------------------------------------


@router.get("")
def admin_dashboard(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    now = utcnow()
    online_cutoff = now - timedelta(minutes=5)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    stats = {
        "users": db.query(User).count(),
        "live_users": db.query(UserSession).filter(UserSession.last_seen_at >= online_cutoff,
                                                   UserSession.revoked.is_(False)).count(),
        "mt5_total": db.query(MT5Account).count(),
        "mt5_online": db.query(MT5Account).filter(MT5Account.last_heartbeat_at >= online_cutoff).count(),
        "trades_today": db.query(Trade).filter(Trade.open_time >= today).count(),
        "open_positions": db.query(Trade).filter_by(status="open").count(),
        "revenue": db.query(func.sum(Invoice.amount)).filter_by(status="paid").scalar() or 0.0,
        "subscribers": db.query(Subscription).filter_by(status="active").count(),
        "open_tickets": db.query(Ticket).filter_by(status="open").count(),
        "signals_today": db.query(Signal).filter(Signal.created_at >= today).count(),
    }
    nodes = db.query(ServerNode).all()
    recent_signals = db.query(Signal).order_by(Signal.created_at.desc()).limit(8).all()
    # UI-02 (v5.240): the badge is judged from the heartbeat, not the stored word.
    return _page(request, "dashboard", user, "dashboard", stats=stats, nodes=nodes,
                 health=public_status.judge_rows(nodes, now), services=_services_panel(db),
                 recent_signals=recent_signals, pending_rows=_pending_rows(db))


# --- user management -------------------------------------------------------




def _mail_health() -> dict | None:
    """v4.92 — SILENT MAIL DROP made loud. In production with no provider
    configured, send_email() drops every verification code with only a
    log line; the signup page still says "code sent". Health endpoints
    lie — so the admin pages say it instead."""
    from app.config import get_settings
    from app.services.mailer import db_config

    s = get_settings()
    # v4.94: this read ONLY .env, so once mail was configured through the
    # admin form the banner kept crying wolf — a health check blind to
    # half its own truth is worse than none.
    cfg = db_config()
    configured = ((cfg.get("provider") == "brevo" and cfg.get("api_key"))
                  or (cfg.get("provider") == "smtp" and cfg.get("smtp_host"))
                  or (s.email_provider == "smtp" and s.smtp_host)
                  or (s.email_provider == "brevo" and s.brevo_api_key))
    if configured or not s.is_production:
        return None
    return {"warn": ("NO EMAIL PROVIDER CONFIGURED — every verification "
                     "code is being DROPPED (users sign up and never get "
                     "a mail). Fix it in Admin → 📧 Email delivery: pick "
                     "a provider, paste the key, Save, then Send test. "
                     "Until then use 'Mark email verified' on the user "
                     "page.")}

USER_FILTERS = ("all", "PENDING_APPROVAL", "APPROVED", "REJECTED", "SUSPENDED")


@router.get("/users")
def users_page(request: Request, q: str = "", page: int = 1, status: str = "all",
               db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from app.services.user_admin import status_counts

    status = status if status in USER_FILTERS else "all"
    query = db.query(User)
    if q:
        like = f"%{q}%"
        query = query.filter((User.phone.like(like)) | (User.name.like(like)) | (User.email.like(like)))
    # v5.223 — the four account statuses, filtered from the two columns they
    # are made of (models/user.py: SUSPENDED is APPROVED + is_suspended).
    if status == "SUSPENDED":
        query = query.filter(User.approval_status == "APPROVED", User.is_suspended.is_(True))
    elif status == "APPROVED":
        query = query.filter(User.approval_status == "APPROVED", User.is_suspended.is_(False))
    elif status != "all":
        query = query.filter(User.approval_status == status)
    total = query.count()
    rows = query.order_by(User.id.desc()).offset((page - 1) * 25).limit(25).all()
    deciders = {u.id: u for u in db.query(User).filter(
        User.id.in_({r.approval_by_id for r in rows if r.approval_by_id} or {0})).all()}
    return _page(request, "users", user, "users", rows=rows, q=q, page=page,
                 pages=max(1, -(-total // 25)), total=total, status=status,
                 counts=status_counts(db), deciders=deciders, pending_rows=_pending_rows(db),
                 msg=request.query_params.get("msg"),
                 mail_health=_mail_health())


@router.get("/users/history")
def users_history(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """v5.223 — REGISTRATION HISTORY: every registration and every decision
    on an account, newest first, straight from the audit log (who, whom,
    what, when). A deleted account stays in this list by name."""
    from app.services.user_admin import HISTORY_ACTIONS

    logs = (db.query(AuditLog).filter(AuditLog.action.in_(HISTORY_ACTIONS))
            .order_by(AuditLog.id.desc()).limit(300).all())
    ids = {l.user_id for l in logs if l.user_id}
    for l in logs:
        if l.actor.startswith("admin:") and l.actor[6:].isdigit():
            ids.add(int(l.actor[6:]))
    people = {u.id: u for u in db.query(User).filter(User.id.in_(ids or {0})).all()}
    return _page(request, "users_history", user, "users", logs=logs, people=people)


@router.get("/users/{uid}")
def user_detail(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    target = db.get(User, uid)
    if target is None:
        raise HTTPException(404)
    return _user_detail_page(request, db, user, target, msg=request.query_params.get("msg"))


def _user_detail_page(request: Request, db: Session, user: User, target: User, msg: str | None = None,
                      temp_password: str = ""):
    """The user page. `temp_password` is the one-time value of a password
    reset (v5.239, audit API-02): it is rendered in the body of the POST
    that made it and travels in no URL, log line or audit detail."""
    from app.services.user_admin import data_tables, footprint, live_keys

    uid = target.id
    accounts = db.query(MT5Account).filter_by(user_id=uid).all()
    subs = db.query(Subscription).filter_by(user_id=uid).order_by(Subscription.id.desc()).limit(5).all()
    logs = db.query(AuditLog).filter_by(user_id=uid).order_by(AuditLog.id.desc()).limit(30).all()
    plans = db.query(Plan).order_by(Plan.sort_order).all()
    fp = footprint(db, uid)
    return _page(request, "user_detail", user, "users", target=target, accounts=accounts,
                 subs=subs, logs=logs, plans=plans, msg=msg, temp_password=temp_password,
                 decider=db.get(User, target.approval_by_id) if target.approval_by_id else None,
                 footprint=fp, owns=data_tables(fp) + live_keys(db, uid),
                 sessions_live=db.query(UserSession).filter_by(user_id=uid, revoked=False).count(),
                 keys_live=db.query(ApiKey).filter_by(user_id=uid, active=True).count(),
                 mail_health=_mail_health())


@router.post("/users/{uid}/action")
def user_action(
    uid: int,
    request: Request,
    action: str = Form(...),
    value: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
):
    target = db.get(User, uid)
    if target is None:
        raise HTTPException(404)
    if target.role == "superadmin" and user.role != "superadmin":
        raise HTTPException(403, "Cannot modify a super-admin")

    # v5.223 — approval, rejection, suspension, reactivation, page access and
    # deletion are decisions with their own audit rows (services/user_admin):
    # admin id, user id, action, time. `back` returns the admin to the list
    # they pressed the button on.
    from app.services.user_admin import Refused, decide, delete_user

    back = "/admin/users?status=PENDING_APPROVAL&msg=" if value == "from_list" else f"/admin/users/{uid}?msg="
    action = {"unsuspend": "reactivate"}.get(action, action)
    if action in ("approve", "reject", "suspend", "reactivate", "access_level"):
        try:
            done = decide(db, target, user, action, value="" if value == "from_list" else value, request=request)
        except Refused as exc:
            done = f"REFUSED — {exc}"
        return RedirectResponse(back + quote(done), status_code=302)
    if action == "delete":
        if target.id == user.id:
            return RedirectResponse(back + quote("REFUSED — you cannot delete your own account."), status_code=302)
        try:
            out = delete_user(db, target, actor=f"admin:{user.id}", request=request)
        except Refused as exc:
            return RedirectResponse(back + quote(f"REFUSED — {exc}"), status_code=302)
        return RedirectResponse("/admin/users?msg=" + quote("DELETED — " + out["summary"]), status_code=302)

    msg = "Done"
    temp = ""
    if action == "ban":
        target.is_banned = True
    elif action == "unban":
        target.is_banned = False
    elif action == "reset_password":
        temp = secrets.token_urlsafe(8)
        target.password_hash = hash_password(temp)
        msg = "Password reset"
    elif action == "reset_2fa":
        target.totp_enabled = False
        target.totp_secret = ""
    elif action == "assign_plan":
        plan = db.query(Plan).filter_by(slug=value).first()
        if plan is None:
            raise HTTPException(400, "Unknown plan")
        for s in db.query(Subscription).filter_by(user_id=uid, status="active").all():
            s.status = "cancelled"
        db.add(Subscription(user_id=uid, plan_id=plan.id, status="active",
                            expires_at=utcnow() + timedelta(days=30)))
    elif action == "kyc":
        target.kyc_status = value or "approved"
    # v4.92 — the two remedies the BEMgers case was missing: an admin can
    # re-send the code (and is TOLD whether it actually left the box), or
    # verify the address by hand — audited like every action, and the
    # manual path is the honest fallback while no mail provider is
    # configured.
    elif action == "resend_code":
        from app.services.otp import issue_otp

        if not target.email:
            raise HTTPException(400, "user has no email address")
        delivered = issue_otp(db, target.email, "verify_email", "email")
        msg = ("Verification code sent to " + target.email if delivered else
               "EMAIL NOT DELIVERED — the provider refused or is unset. "
               "The code was created but went nowhere. Fix it in "
               "Admin → 📧 Email delivery (Save, then Send test), or use "
               "Mark email verified below.")
    elif action == "verify_email":
        target.email_verified = True
        msg = f"{target.email} marked verified by admin"
    else:
        raise HTTPException(400, "Unknown action")

    audit(db, "admin_user_action", f"{action} {value}".strip(), user_id=uid,
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    if temp:
        # v5.239 (API-02): the temporary password used to ride this redirect
        # inside `?msg=`, i.e. into the access log. It is shown in this
        # response instead, once; a reload of the user page does not have it.
        resp = _user_detail_page(request, db, user, target, msg=msg, temp_password=temp)
        resp.headers["Cache-Control"] = "no-store"
        return resp
    return RedirectResponse(f"/admin/users/{uid}?msg={msg}", status_code=302)


@router.post("/users/{uid}/impersonate")
def impersonate(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    target = db.get(User, uid)
    if target is None:
        raise HTTPException(404)
    if target.is_admin:
        raise HTTPException(403, "Cannot impersonate another admin")
    sid = secrets.token_hex(24)
    db.add(UserSession(session_id=sid, user_id=target.id, device=f"impersonated by admin {user.id}"))
    audit(db, "admin_impersonate", f"admin {user.id} -> user {uid}", user_id=uid,
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    resp = RedirectResponse("/dashboard", status_code=302)
    resp.set_cookie(SESSION_COOKIE, create_session_token(target.id, target.role, sid),
                    httponly=True, samesite="lax", secure=get_settings().cookie_secure, max_age=3600)
    return resp


# --- 🛡 Registration guard (v5.224) ---------------------------------------
# The admin's reading of services/reg_guard.py: the emergency switch, what
# the guard refused and why, the domains the admin blocks or vouches for, and
# the registrations still waiting for their owner to confirm an address.

@router.get("/registrations")
def registrations_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from app.models.platform import RegistrationAttempt
    from app.services import reg_guard
    from app.services.user_admin import unverified_pending

    attempts = db.query(RegistrationAttempt).order_by(RegistrationAttempt.id.desc()).limit(200).all()
    return _page(request, "registrations", user, "registrations", guard=reg_guard.summary(db),
                 attempts=attempts, unverified=unverified_pending(db),
                 blocked=_get_setting(db, "reg_blocked_domains", ""),
                 allowed=_get_setting(db, "reg_allowed_domains", ""),
                 builtin=len(reg_guard.DISPOSABLE), limits=reg_guard,
                 msg=request.query_params.get("msg"))


@router.post("/registrations/switch")
def registrations_switch(request: Request, state: str = Form(...), db: Session = Depends(get_db),
                         user: User = Depends(admin_user)):
    """The emergency switch. `off` closes registration for everyone at once:
    the form is not drawn and a post is refused on the server. Audited."""
    if state not in ("on", "off"):
        raise HTTPException(400, "state is on or off")
    _set_setting(db, "registration_open", state)
    audit(db, "registration_switch", "OPEN" if state == "on" else "CLOSED",
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/registrations?msg=" + quote(
        "Registration is OPEN." if state == "on" else
        "Registration is CLOSED — nobody can register until you open it again."), status_code=302)


@router.post("/registrations/domains")
def registrations_domains(request: Request, blocked: str = Form(""), allowed: str = Form(""),
                          db: Session = Depends(get_db), user: User = Depends(admin_user)):
    _set_setting(db, "reg_blocked_domains", blocked.strip()[:8000])
    _set_setting(db, "reg_allowed_domains", allowed.strip()[:8000])
    audit(db, "registration_domains", f"blocked={len(blocked.split())} allowed={len(allowed.split())}",
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/registrations?msg=" + quote("Domain lists saved."), status_code=302)


@router.post("/registrations/clear-unverified")
def registrations_clear_unverified(request: Request, days: int = Form(3), db: Session = Depends(get_db),
                                   user: User = Depends(admin_user)):
    from app.services.user_admin import clear_unverified

    days = max(1, min(365, days))
    out = clear_unverified(db, user, days, request=request)
    return RedirectResponse("/admin/registrations?msg=" + quote(
        f"Removed {out['removed']} registration(s) that never verified their address and were older than "
        f"{days} day(s)" + (f"; left {out['left']} (they own data)." if out["left"] else ".")), status_code=302)


# --- brokers ---------------------------------------------------------------




# --- Email delivery settings (v4.93) --------------------------------------
# The BEMgers case ended with a live API key pasted into a chat window
# because configuring mail required a terminal. It does not any more:
# the key is typed into a password field, stored ENCRYPTED (Iron Rule 4),
# never rendered back, and a Send-test button proves delivery on the spot.

@router.get("/email")
def email_page(request: Request, db: Session = Depends(get_db),
               user: User = Depends(admin_user)):
    from app.services.mailer import db_config

    cfg = db_config()
    return _page(request, "email", user, "email",
                 cfg={"provider": cfg.get("provider", ""),
                      "from": cfg.get("from", ""),
                      "smtp_host": cfg.get("smtp_host", ""),
                      "smtp_port": cfg.get("smtp_port", 587),
                      "smtp_user": cfg.get("smtp_user", ""),
                      "has_key": bool(cfg.get("api_key")),
                      "key_tail": _get_setting(db, "email_api_key_tail", "")},
                 route=_mailer_route(), last=_mailer_last(),
                 msg=request.query_params.get("msg"),
                 mail_health=_mail_health())


@router.post("/email/save")
def email_save(request: Request, provider: str = Form(""),
               email_from: str = Form(""), api_key: str = Form(""),
               smtp_host: str = Form(""), smtp_port: str = Form("587"),
               smtp_user: str = Form(""),
               db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from app.security import encrypt_secret

    _set_setting(db, "email_provider", provider.strip())
    _set_setting(db, "email_from", email_from.strip())
    _set_setting(db, "email_smtp_host", smtp_host.strip())
    _set_setting(db, "email_smtp_port", (smtp_port or "587").strip())
    _set_setting(db, "email_smtp_user", smtp_user.strip())
    # an empty key field means KEEP the stored one — never wipe a working
    # secret because the form rendered it blank (it always renders blank)
    if api_key.strip():
        _set_setting(db, "email_api_key_enc", encrypt_secret(api_key.strip()))
        # v4.94: store a NON-SECRET fingerprint so the page can PROVE a
        # key is stored (last 4 chars). Shyam's screen showed a filled
        # password field — browser autofill — beside "no key stored":
        # two claims, one screen, no way to tell which was true.
        _set_setting(db, "email_api_key_tail", api_key.strip()[-4:])
    audit(db, "admin_email_settings", f"provider={provider}",
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()

    # A saved-but-unusable config is the failure this page exists to
    # prevent, so the save itself checks and SAYS so.
    from app.services.mailer import db_config

    cfg = db_config()
    if provider.strip() and not (cfg.get("api_key") or cfg.get("smtp_host")):
        return RedirectResponse(
            "/admin/email?msg=SAVED BUT NO KEY IS STORED — the key field "
            "was empty when you pressed Save (a browser can fill the dots "
            "without sending anything). Paste the key again and Save.",
            status_code=302)
    if cfg.get("provider") == "brevo" and cfg.get("api_key"):
        ok, detail = _brevo_check(cfg["api_key"])
        return RedirectResponse(
            f"/admin/email?msg=Saved — key VERIFIED with Brevo ({detail})"
            if ok else
            f"/admin/email?msg=Saved, but Brevo REJECTED the key: {detail}",
            status_code=302)
    return RedirectResponse("/admin/email?msg=Saved", status_code=302)


def _mailer_route() -> dict:
    from app.services.mailer import active_route

    return active_route()


def _mailer_last() -> dict:
    from app.services.mailer import last_send

    return last_send()


@router.post("/email/check")
def email_check(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """v5.223 — ask Brevo, now, whether the key a send would use is alive.
    Uses the key the mailer itself would use (admin form first, .env second),
    so the answer is about the key in service and not about a key somebody
    remembers saving. The call is also API activity on that key. The key is
    never returned: the page gets Brevo's account name or its refusal."""
    from app.services.mailer import active_brevo_key, active_route

    route = active_route()
    key = active_brevo_key()
    if not key:
        msg = (f"NOT CHECKED — the mail route in use is '{route['provider']}' ({route['source']}), "
               "so no Brevo key is in service on this platform.")
        ok = False
    else:
        ok, detail = _brevo_check(key)
        msg = (f"BREVO KEY IS ACTIVE — Brevo answered for account {detail} · key from {route['source']}"
               if ok else f"BREVO REFUSED THE KEY IN SERVICE ({route['source']}): {detail}")
    audit(db, "admin_email_check", f"provider={route['provider']} source={route['source']} ok={ok}",
          actor=f"admin:{user.id}", request=request)
    return RedirectResponse("/admin/email?msg=" + quote(msg), status_code=302)


def _brevo_check(api_key: str) -> tuple[bool, str]:
    """v4.94 — ask Brevo whether the key is real, at save time. A key
    that only proves itself on the first user signup is a key that
    fails in front of a user."""
    import httpx

    try:
        r = httpx.get("https://api.brevo.com/v3/account",
                      headers={"api-key": api_key}, timeout=12)
        if r.status_code == 200:
            j = r.json()
            return True, str(j.get("email") or j.get("companyName") or "account ok")[:60]
        return False, f"HTTP {r.status_code} {r.text[:120]}"
    except Exception as exc:                     # noqa: BLE001
        return False, f"{type(exc).__name__}: {str(exc)[:100]}"


@router.post("/email/test")
def email_test(request: Request, to: str = Form(...),
               db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from app.services.mailer import send_email

    ok = send_email(to.strip(), "Brother Bot test email",
                    "If you can read this, verification codes will arrive. "
                    "Nothing else to do.")
    msg = (f"SENT to {to.strip()} — check inbox and spam" if ok else
           "NOT SENT — the provider refused or is unset. Check the logs "
           "line for the exact reason: docker compose logs --tail=40 app")
    audit(db, "admin_email_test", f"to={to.strip()} ok={ok}",
          actor=f"admin:{user.id}", request=request)
    return RedirectResponse(f"/admin/email?msg={msg}", status_code=302)




# --- 🛠 Engineering (v5.00, observability milestone Part 1) ---------------
# Watchers open incidents; this page shows them and lets an admin APPROVE
# or REJECT a proposed fix. The buttons flip STATUS ONLY and write an
# audit row — there is no deploy path, no SSH and no call into the boxes
# from this platform, in any phase (Iron Rule 1).

def _window_record() -> dict:
    from app.services.control_checks import window_record

    return window_record()


@router.get("/engineering")
def engineering_page(request: Request, inc: str = "",
                     db: Session = Depends(get_db),
                     user: User = Depends(admin_user)):
    from app.models.platform import Incident
    from app.services.engineering import board

    detail = (db.query(Incident).filter_by(public_id=inc).first() if inc else None)
    return _page(request, "engineering", user, "engineering",
                 b=board(db), detail=detail,
                 # v5.26 — the schema verdict from startup, on the board
                 # where the other health facts live.
                 schema=getattr(request.app.state, "schema", None),
                 # v5.28 (B9) — who has been writing each VPS row.
                 identity=_identity_board(db),
                 # v5.257 — what the last window wrote down, as shipped in this build
                 record=_window_record(),
                 # v5.294 — the RED alerts: who is told, what is open, what happened to each message
                 alerts=_alerts_panel(db),
                 msg=request.query_params.get("msg"))


@router.get("/soak-history")
def soak_history_page(request: Request, db: Session = Depends(get_db),
                      user: User = Depends(admin_user)):
    """⏳ SOAK HISTORY (v5.31) — the immutable records `scripts.soak_report
    --record` wrote, newest first, each with its delta against the one
    before. Read-only by construction: no route on this platform can
    update or delete a soak_snapshots row."""
    from app.services.soak import history, soak_window

    w = soak_window(db)
    return _page(request, "soak_history", user, "soak_history",
                 h=history(db, started_at=w.get("started_at")), w=w)


def _identity_board(db: Session) -> dict:
    """FAULT-not-raise, like every other panel on this page."""
    try:
        from app.services.identity_journal import board

        return board(db)
    except Exception as exc:                     # noqa: BLE001
        return {"rule": "identity-journal-v1", "rows": [], "flapping": [],
                "changed": [], "fault": f"{type(exc).__name__}: {str(exc)[:140]}"}


@router.post("/engineering/run")
def engineering_run(request: Request, db: Session = Depends(get_db),
                    user: User = Depends(admin_user)):
    from app.services.engineering import run_checks

    out = run_checks(db)
    reds = [k for k, v in out.items() if v["status"] == "RED"]
    audit(db, "admin_engineering_run", f"{len(out)} checks, {len(reds)} RED",
          actor=f"admin:{user.id}", request=request)
    return RedirectResponse(
        f"/admin/engineering?msg=Ran {len(out)} check(s) — "
        f"{len(reds) or 'no'} RED", status_code=302)


def _alerts_panel(db: Session) -> dict:
    """FAULT-not-raise, like every other panel on this page."""
    try:
        from app.services.watcher_alerts import panel

        return panel(db)
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        return {"fault": f"{type(exc).__name__}: {str(exc)[:140]}", "open": [], "recent": []}


@router.post("/engineering/alerts/test")
def engineering_alert_test(request: Request, db: Session = Depends(get_db),
                           user: User = Depends(admin_user)):
    """v5.294 — ONE test message to the Telegram of the admin who pressed the button, tried at once. This is how
    real delivery is verified on the box. It sends a message and nothing else."""
    from app.services.watcher_alerts import send_test

    res = send_test(db, user)
    audit(db, "admin_alert_test", f"TEST message: {res['state']}" + (f" ({res['why'][:160]})" if res.get("why") else ""),
          actor=f"admin:{user.id}", request=request)
    said = ("Test message SENT to the server's Telegram channel (no admin has a bot of their own) — look there."
            if res["state"] == "SENT" and res.get("channel")
            else "Test message SENT to your Telegram — look there." if res["state"] == "SENT"
            else f"Test message {res['state']}: {res.get('why', '')}")
    return RedirectResponse(f"/admin/engineering?msg={quote(said)}", status_code=302)


@router.post("/engineering/alerts/{alert_id}/ack")
def engineering_alert_ack(alert_id: int, request: Request, db: Session = Depends(get_db),
                          user: User = Depends(admin_user)):
    """v5.294 — an admin has seen this RED episode: its REMINDERS stop. Its recovery and an UNKNOWN are still
    told, the watcher keeps running, and the next RED of the same watcher is a new episode."""
    from app.services.watcher_alerts import acknowledge

    row = acknowledge(db, alert_id, user)
    if row is None:
        raise HTTPException(404)
    audit(db, "admin_alert_ack", f"alert {row.id} ({row.watcher}, RED since {row.opened_at:%Y-%m-%d %H:%M} UTC) "
                                 f"acknowledged: reminders stop for this episode",
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse(
        f"/admin/engineering?msg={quote(f'Alert for {row.watcher} acknowledged — no more reminders for this episode; its recovery is still told.')}",
        status_code=302)


@router.post("/engineering/{public_id}/decide")
def engineering_decide(public_id: str, request: Request,
                       decision: str = Form(...), note: str = Form(""),
                       db: Session = Depends(get_db),
                       user: User = Depends(admin_user)):
    from app.models.platform import Incident

    row = db.query(Incident).filter_by(public_id=public_id).first()
    if row is None:
        raise HTTPException(404)
    if decision not in ("APPROVED", "REJECTED", "INVESTIGATING", "RESOLVED"):
        raise HTTPException(400, "unknown decision")
    was = row.status
    row.status = decision
    row.updated_at = utcnow()
    if decision == "APPROVED":
        row.approved_by, row.approved_at = f"admin:{user.id}", utcnow()
    if decision == "RESOLVED":
        row.resolved_at = utcnow()
    # the transition history lives in the audit log, append-only
    audit(db, "incident_decision",
          f"{public_id} {was} -> {decision}" + (f": {note[:200]}" if note else ""),
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse(
        f"/admin/engineering?inc={public_id}&msg={public_id} {was} → {decision} "
        f"(status only — this platform never deploys)", status_code=302)


@router.get("/brokers")
def brokers_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    brokers = db.query(Broker).all()
    # UI-02 (v5.240): Broker has no heartbeat column -> every row judges UNKNOWN.
    return _page(request, "brokers", user, "brokers", brokers=brokers,
                 health=public_status.judge_rows(brokers))


@router.post("/brokers/save")
def broker_save(
    request: Request,
    name: str = Form(...),
    servers: str = Form(""),
    symbols: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
):
    broker = db.query(Broker).filter_by(name=name).first()
    if broker is None:
        broker = Broker(name=name)
        db.add(broker)
    broker.servers = [s.strip() for s in servers.split(",") if s.strip()]
    broker.supported_symbols = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    audit(db, "admin_broker", f"save {name}", actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/brokers", status_code=302)


@router.post("/brokers/{bid}/toggle")
def broker_toggle(bid: int, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    broker = db.get(Broker, bid)
    if broker:
        broker.active = not broker.active
        db.commit()
    return RedirectResponse("/admin/brokers", status_code=302)


# --- finance ---------------------------------------------------------------


@router.get("/finance")
def finance_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    revenue = db.query(func.sum(Invoice.amount)).filter_by(status="paid").scalar() or 0.0
    monthly = (
        db.query(func.strftime("%Y-%m", Invoice.created_at).label("m"), func.sum(Invoice.amount))
        .filter_by(status="paid").group_by("m").order_by("m").all()
        if db.bind.dialect.name == "sqlite"
        else []
    )
    invoices = db.query(Invoice).order_by(Invoice.id.desc()).limit(30).all()
    pending_withdrawals = (
        db.query(WalletTransaction).filter_by(kind="withdrawal", status="pending")
        .order_by(WalletTransaction.id.desc()).all()
    )
    payouts = (
        db.query(WalletTransaction).filter_by(kind="referral_bonus")
        .order_by(WalletTransaction.id.desc()).limit(20).all()
    )
    subs_by_plan = (
        db.query(Plan.name, func.count(Subscription.id))
        .join(Subscription, Subscription.plan_id == Plan.id)
        .filter(Subscription.status == "active")
        .group_by(Plan.name).all()
    )
    return _page(request, "finance", user, "finance", revenue=revenue, monthly=monthly,
                 invoices=invoices, pending_withdrawals=pending_withdrawals, payouts=payouts,
                 subs_by_plan=subs_by_plan)


@router.post("/finance/withdrawals/{tx_id}/{decision}")
def withdrawal_decision(tx_id: int, decision: str, request: Request, db: Session = Depends(get_db),
                        user: User = Depends(admin_user)):
    tx = db.get(WalletTransaction, tx_id)
    if tx is None or tx.kind != "withdrawal" or tx.status != "pending":
        raise HTTPException(404)
    if decision not in ("approve", "reject"):
        raise HTTPException(400)
    tx.status = "completed" if decision == "approve" else "rejected"
    audit(db, "admin_finance", f"withdrawal #{tx_id} {decision}", user_id=tx.user_id,
          actor=f"admin:{user.id}", request=request, commit=False)
    notify_user(db, tx.user_id, "system", f"Withdrawal {tx.status}",
                f"Your withdrawal of {abs(tx.amount):.2f} was {tx.status}.", commit=False)
    db.commit()
    return RedirectResponse("/admin/finance", status_code=302)


# --- AI control panel ------------------------------------------------------

AI_SETTINGS = [
    ("ai_council_members", "6", "Number of council members"),
    ("ai_approval_threshold", "5", "Approvals required to pass"),
    ("ai_risk_threshold", "0.7", "Max risk score allowed"),
    ("ai_news_weight", "0.2", "News weight in scoring"),
    ("ai_macro_weight", "0.3", "Macro weight in scoring"),
    ("ai_truth_layer", "on", "Truth layer enabled"),
    ("ai_min_confidence", "70", "Minimum signal confidence %"),
    ("ai_emergency_disable", "off", "EMERGENCY: disable all AI approvals"),
]


def _get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.query(SystemSetting).filter_by(key=key).first()
    return row.value if row else default


def _set_setting(db: Session, key: str, value: str) -> None:
    row = db.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        db.add(SystemSetting(key=key, value=value))
    else:
        row.value = value


@router.get("/ai")
def ai_panel(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    values = {key: _get_setting(db, key, default) for key, default, _ in AI_SETTINGS}
    biases = db.query(MarketBias).all()
    return _page(request, "ai", user, "ai", settings_def=AI_SETTINGS, values=values, biases=biases)


@router.post("/ai/save")
async def ai_save(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    form = await request.form()
    changes = []
    for key, default, _ in AI_SETTINGS:
        new = str(form.get(key, default))
        old = _get_setting(db, key, default)
        if new != old:
            changes.append(f"{key}: {old} -> {new}")
            _set_setting(db, key, new)
    if changes:
        # These knobs shape live risk: full audit trail, no silent changes.
        audit(db, "admin_ai_change", "; ".join(changes), actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/ai", status_code=302)


# --- trading engine monitor ------------------------------------------------


@router.get("/engine")
def engine_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    counts = {
        status: db.query(Signal).filter_by(status=status).count()
        for status in ("pending", "approved", "rejected", "cancelled", "executed")
    }
    total = sum(counts.values())
    success = counts["approved"] + counts["executed"]
    queue = db.query(Signal).filter_by(status="pending").order_by(Signal.created_at).limit(20).all()
    recent = db.query(Signal).order_by(Signal.created_at.desc()).limit(30).all()
    webhook_logs = db.query(WebhookLog).order_by(WebhookLog.id.desc()).limit(20).all()
    return _page(request, "engine", user, "engine", counts=counts, total=total,
                 success_rate=round(success / total * 100, 1) if total else 0,
                 queue=queue, recent=recent, webhook_logs=webhook_logs)


# --- servers ---------------------------------------------------------------


@router.get("/servers")
def servers_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    nodes = db.query(ServerNode).order_by(ServerNode.role).all()
    now = utcnow()
    # UI-02 (v5.240): the badge is judged from the heartbeat, not the stored word.
    return _page(request, "servers", user, "servers", nodes=nodes, now=now,
                 health=public_status.judge_rows(nodes, now))


@router.post("/servers/save")
def server_save(request: Request, name: str = Form(...), role: str = Form(...),
                db: Session = Depends(get_db), user: User = Depends(admin_user)):
    node = db.query(ServerNode).filter_by(name=name).first()
    if node is None:
        db.add(ServerNode(name=name, role=role))
    else:
        node.role = role
    db.commit()
    return RedirectResponse("/admin/servers", status_code=302)


# --- notifications centre --------------------------------------------------


@router.get("/notify")
def notify_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    notices = (db.query(Notification).filter_by(user_id=user.id, type="registration")
               .order_by(Notification.id.desc()).limit(30).all())
    return _page(request, "notify", user, "notify", sent=request.query_params.get("sent"),
                 pending_rows=_pending_rows(db), notices=notices)


@router.post("/notify/broadcast")
def notify_broadcast(
    request: Request,
    title: str = Form(...),
    body: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
):
    count = 0
    for target in db.query(User).filter_by(is_banned=False).all():
        notify_user(db, target.id, "system", title, body, telegram_event="system_alert", commit=False)
        count += 1
    audit(db, "admin_broadcast", f"'{title}' to {count} users", actor=f"admin:{user.id}",
          request=request, commit=False)
    db.commit()
    return RedirectResponse(f"/admin/notify?sent={count}", status_code=302)


# --- CMS -------------------------------------------------------------------

CMS_TYPES = ["blog", "news", "tutorial", "faq", "documentation", "changelog", "announcement", "banner"]


@router.get("/cms")
def cms_page(request: Request, type: str = "", db: Session = Depends(get_db), user: User = Depends(admin_user)):
    q = db.query(CMSPost)
    if type:
        q = q.filter_by(type=type)
    posts = q.order_by(CMSPost.id.desc()).limit(100).all()
    return _page(request, "cms", user, "cms", posts=posts, types=CMS_TYPES, current_type=type)


@router.post("/cms/save")
def cms_save(
    request: Request,
    post_id: int = Form(0),
    type: str = Form(...),
    title: str = Form(...),
    slug: str = Form(""),
    body: str = Form(""),
    published: str = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
):
    if type not in CMS_TYPES:
        raise HTTPException(400, "Unknown content type")
    post = db.get(CMSPost, post_id) if post_id else None
    if post is None:
        post = CMSPost(type=type, title=title, author_id=user.id,
                       slug=slug or title.lower().replace(" ", "-")[:200])
        db.add(post)
    post.type, post.title, post.body = type, title, body
    if slug:
        post.slug = slug
    post.published = bool(published)
    post.updated_at = utcnow()
    db.commit()
    return RedirectResponse(f"/admin/cms?type={type}", status_code=302)


@router.post("/cms/{post_id}/delete")
def cms_delete(post_id: int, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    post = db.get(CMSPost, post_id)
    if post:
        db.delete(post)
        db.commit()
    return RedirectResponse("/admin/cms", status_code=302)


# --- reports ---------------------------------------------------------------


@router.get("/reports")
def reports_page(request: Request, window: str = "monthly", db: Session = Depends(get_db),
                 user: User = Depends(admin_user)):
    days = {"daily": 1, "weekly": 7, "monthly": 30, "yearly": 365}.get(window, 30)
    cutoff = utcnow() - timedelta(days=days)
    trades = db.query(Trade).filter(Trade.status == "closed", Trade.close_time >= cutoff).all()
    profit = round(sum(t.profit + t.commission + t.swap for t in trades), 2)
    wins = sum(1 for t in trades if t.profit + t.commission + t.swap > 0)
    revenue = db.query(func.sum(Invoice.amount)).filter(Invoice.status == "paid",
                                                        Invoice.created_at >= cutoff).scalar() or 0.0
    new_users = db.query(User).filter(User.created_at >= cutoff).count()
    signals = db.query(Signal).filter(Signal.created_at >= cutoff).count()
    return _page(request, "reports", user, "reports", window=window, profit=profit,
                 trades=len(trades), wins=wins, revenue=revenue, new_users=new_users, signals=signals)


# --- compliance ------------------------------------------------------------


@router.get("/compliance")
def compliance_page(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    consents = db.query(ConsentLog).order_by(ConsentLog.id.desc()).limit(50).all()
    counts = dict(db.query(ConsentLog.document, func.count()).group_by(ConsentLog.document).all())
    legal_posts = db.query(CMSPost).filter(CMSPost.slug.like("legal-%")).all()
    return _page(request, "compliance", user, "compliance", consents=consents, counts=counts,
                 legal_posts=legal_posts)


# --- data health -----------------------------------------------------------

TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}

# v5.225 — the dataset table's heavy half (counts, sources, the integrity
# scan) is a SNAPSHOT in services/data_health.py; this page reads the newest
# bar of each dataset live. Until 5.224 all of it ran on every request, over
# the whole candle table, and the page answered 504.


@router.get("/data")
def data_health(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """Feed health: per-dataset Research Ready verdicts, expected-vs-actual
    candle timing, and liveness (heartbeats) shown separately from event
    streams. Iron Rule 5 applied to data: stale rows, not green endpoints,
    are the truth — and 'alive' is never proof of 'producing'."""
    from app.models.trading import Candle, DecisionEvent, MT5Account
    from app.services.feed_clock import open_age_minutes
    from app.services.market_time import TF_SECONDS, WEEKEND_247, market_reference_time

    from datetime import timezone as _tz

    now = utcnow()

    def age_minutes(ts):
        if ts is None:
            return None
        if ts.tzinfo is None:
            from datetime import timezone as _tz
            ts = ts.replace(tzinfo=_tz.utc)
        return int((now - ts).total_seconds() // 60)

    # --- Clock health (v3.17) — is OUR clock right? -------------------------
    # Everything on this platform is measured against `now`, so a wrong
    # server clock silently corrupts every age, every session boundary and
    # every "in N minutes" the AI ever reads. The candle feed is an external
    # witness: the reporter stamps bars from the broker's real clock, so the
    # newest closed bar can never legitimately be in OUR future.
    newest_candle = db.query(func.max(Candle.ts)).scalar()
    clock = {"now": now, "newest_candle": newest_candle, "drift_min": None,
             "state": "UNKNOWN",
             "note": "no candles stored yet — no external witness for the clock"}
    if newest_candle is not None:
        nc = newest_candle if newest_candle.tzinfo else newest_candle.replace(tzinfo=_tz.utc)
        # Positive = our clock is BEHIND the newest bar the broker produced.
        drift = int((nc - now).total_seconds() // 60)
        clock["drift_min"] = drift
        if drift > 20:
            clock["state"] = "BEHIND"
            clock["note"] = (f"⚠ the newest stored bar is {drift}m in OUR future — "
                             "this server's clock looks BEHIND real UTC. Every age, "
                             "session boundary and 'event in N min' on the platform "
                             "is shifted by that much. Fix the host clock (NTP).")
        elif drift < -180:
            clock["state"] = "FEED BEHIND"
            clock["note"] = (f"newest bar is {-drift}m old — the FEED is behind "
                             "(or the market is closed), not necessarily the clock")
        else:
            clock["state"] = "OK"
            clock["note"] = (f"newest stored bar sits {-drift}m in the past — "
                             "consistent with this server's UTC clock")

    from app.services import data_health
    from app.services import snapshots as S

    snap = data_health.SNAP.cached(db)
    snap_ctx = S.page_context(snap, data_health.SNAP.status(), data_health.TTL_S)
    feeds = data_health.live_rows(db, snap["series"], now) if snap else []

    # --- Liveness (is it ALIVE?) — heartbeats, never event content ---------
    # One MT5 login can be registered by several platform accounts (e.g. the
    # admin seed + a user registration). The reporter heartbeats ONE of those
    # rows — judge liveness per LOGIN on the freshest heartbeat, and disclose
    # duplicates instead of showing a scary stale twin.
    by_login: dict = {}
    for acc in db.query(MT5Account).order_by(MT5Account.login).all():
        info = by_login.setdefault(acc.login, {"count": 0, "latest": None})
        info["count"] += 1
        hb = acc.last_heartbeat_at
        if hb is not None:
            if hb.tzinfo is None:
                from datetime import timezone as _tz
                hb = hb.replace(tzinfo=_tz.utc)
            if info["latest"] is None or hb > info["latest"]:
                info["latest"] = hb
    heartbeats = []
    for login, info in sorted(by_login.items()):
        hb_age = age_minutes(info["latest"])
        # v3.16 (Iron Rule 5): a heartbeat dated in the FUTURE is clock skew,
        # and it silently extends liveness — a reporter that died would keep
        # scoring "green" for the length of the skew. Flag it, never trust it.
        skewed = hb_age is not None and hb_age < -1
        color = ("yellow" if skewed
                 else "green" if hb_age is not None and 0 <= hb_age < 5
                 else "yellow" if hb_age is not None and hb_age < 60 else "red")
        why = "reporter heartbeat" if hb_age is not None else "never reported"
        if skewed:
            why = (f"⚠ CLOCK SKEW — heartbeat is {-hb_age}m in the FUTURE. "
                   "Liveness cannot be trusted until the reporter's clock "
                   "agrees with UTC; a dead feed would look alive this long.")
        if info["count"] > 1:
            why += (f" · {info['count']} registrations of this login, freshest shown"
                    " (a stale duplicate registration is not a dead reporter)")
        heartbeats.append({"name": f"MT5 {login}", "age": hb_age,
                           "expected": "every 60s", "color": color, "why": why})
    last_webhook = db.query(func.max(WebhookLog.created_at)).filter(WebhookLog.source == "brain").scalar()
    wh_age = age_minutes(last_webhook)
    heartbeats.append({"name": "brain webhook (any)", "age": wh_age,
                       "expected": "on any brain activity",
                       "color": "green" if wh_age is not None and wh_age < 120
                       else "yellow" if wh_age is not None and wh_age < 1440 else "red",
                       "why": "any POST from brain boxes (candles/decisions/bias)"})

    # --- Event streams (is it PRODUCING?) — judged on the market clock -----
    last_signal = db.query(func.max(Signal.created_at)).scalar()
    # Ingest normalizes system to v7/v18, but rows written before that fix may
    # carry brain self-labels (BSv7 etc.) — match both so tiles never lie "never".
    last_decision_v7 = db.query(func.max(DecisionEvent.created_at)).filter(
        DecisionEvent.system.in_(("v7", "BSv7"))).scalar()
    last_decision_v18 = db.query(func.max(DecisionEvent.created_at)).filter(
        DecisionEvent.system.in_(("v18", "BSv18", "BSv18ULTIMATE"))).scalar()
    market_ref = market_reference_time("GOLD", now)  # non-crypto market clock

    def stream(name, ts, expected):
        age = age_minutes(ts)
        if ts is None:
            eff = None
        else:
            t = ts if ts.tzinfo else ts.replace(tzinfo=__import__("datetime").timezone.utc)
            eff = int(max(0, (market_ref - t).total_seconds()) // 60)
        color = ("red" if eff is None else "green" if eff <= 1440
                 else "yellow" if eff <= 7200 else "red")
        why = ("no events ever received" if eff is None
               else "within a market day" if color == "green"
               else f"quiet for {eff // 1440}d on the market clock — check the mirror if this persists into market hours")
        return {"name": name, "age": age, "expected": expected, "color": color, "why": why}

    streams = [
        stream("v18 signal mirror", last_signal, "market-hours dependent"),
        stream("v18 decision stream", last_decision_v18, "several per market day"),
        stream("v7 decision stream", last_decision_v7, "several per market day"),
    ]
    return _page(request, "data", user, "data", feeds=feeds, streams=streams,
                 heartbeats=heartbeats, clock=clock, snap=snap_ctx)


# --- service map -----------------------------------------------------------

# v5.13 — WHICH MT5 LOGIN HAS NO REPORTER OF ITS OWN, and why. A recorded
# human fact with its date and reason, never an inference from silence:
# {login without a writer: the login whose reporter covers it}. An entry
# missing its cover is ignored, so a half-written line cannot silence a
# genuinely dead reporter.
REPORTER_COVERAGE = {"52901228": "52834417"}
# v5.135 — the date the coverage record speaks from. A heartbeat AFTER it
# contradicts the record; one before it is the history the record already
# knew. Compared, never assumed.
REPORTER_COVERAGE_SINCE = datetime(2026, 8, 27, tzinfo=timezone.utc)



def _sweeper_line(db) -> tuple[str, str, str]:
    """v5.236 — the sweeper's status from its own last report (services.sweeper.process_status)."""
    try:
        from app.services.sweeper import process_status

        return process_status(db)
    except Exception as exc:                     # noqa: BLE001 — a status line never breaks the page
        return "UNKNOWN", "yellow", f"could not be read: {type(exc).__name__}"


def _hunter_line(db, which: str) -> tuple[str, str, str]:
    """v5.291 — a hunter's status from the heartbeat rows it writes itself (its own `service_health`, its own
    limits and its own words). Never asked of the service: the platform ages the rows the service wrote. The app
    container's own "enabled" setting is NOT read here: it lags the service's (seen on the box, 5.166)."""
    try:
        now = utcnow()
        if which == "crypto":
            from cryptohunter.health import service_health

            h = service_health(db, now)
            state, scan = h["service"]["state"], h["jobs"]["scan"]
        else:
            from stockhunter.health import service_health

            h = service_health(db, now)
            state, scan = h["state"], h["jobs"]["scan"]
        age = scan.get("age_min")
        why = ("its scan job never wrote a heartbeat" if age is None
               else f"last scan heartbeat {age:.0f} min ago ({scan.get('status') or 'no status'}), its own limit {scan.get('limit_min'):.0f} min")
        if scan.get("detail"):
            why += f" · {scan['detail']}"
        return state, {"LIVE": "green", "IDLE": "yellow", "PAUSED": "yellow"}.get(state, "red"), why
    except Exception as exc:                     # noqa: BLE001 — a status line never breaks the page
        return "UNKNOWN", "yellow", f"could not be read: {type(exc).__name__}"


def _service_map(db: Session) -> dict:
    """The rows of the Master Service Map (the body of the /services route until v5.291, moved here unchanged so
    that the dashboard's "Server status" panel reads the SAME rows instead of the five seed rows of
    `server_nodes`, which nothing ever wrote a heartbeat to)."""
    from datetime import timezone as _tz

    from sqlalchemy import text

    from app.models.trading import Candle, DecisionEvent, MT5Account
    from app.services.market_time import market_reference_time

    now = utcnow()

    def age_minutes(ts):
        if ts is None:
            return None
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=_tz.utc)
        return int((now - ts).total_seconds() // 60)

    def market_age(ts):
        """Age on the non-crypto market clock (weekend-quiet aware)."""
        if ts is None:
            return None
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=_tz.utc)
        return int(max(0, (market_reference_time("GOLD", now) - ts).total_seconds()) // 60)

    def row(name, owner, purpose, depends, status, color, why, action="keep"):
        return {"name": name, "owner": owner, "purpose": purpose, "depends": depends,
                "status": status, "color": color, "why": why, "action": action}

    # -- Contabo: platform stack (docker-compose.yml) -----------------------
    try:
        db.execute(text("SELECT 1"))
        db_status, db_color, db_why = "UP", "green", "this page's own queries run on it"
    except Exception as e:  # pragma: no cover - db is obviously up if we render
        db_status, db_color, db_why = "DOWN", "red", str(e)[:80]
    platform_rows = [
        row("app (FastAPI)", "platform", "dashboard, mirror ingest, research", "db",
            "UP", "green", "it rendered this page"),
        row("db (Postgres 16)", "shared", "persistent truth (append-only mirrors)", "—",
            db_status, db_color, db_why),
        row("redis", "platform", "reserved for queues/rate limits", "—",
            "NOT CONSUMED", "yellow",
            "container runs but the app doesn't use it yet — no health signal, none claimed"),
        # v5.160 — bot side, 2026-10-18: there is no caddy on the box; nginx holds
        # 80/443 and serves app, brain and status (the compose caddy service is
        # not what answers the public ports)
        row("nginx (host)", "box", "TLS / reverse proxy — holds 80/443 for app, brain and status", "app",
            "NOT MONITORED", "yellow",
            "reachable-over-HTTPS is not a health check (Iron Rule 5); watch cert expiry externally"),
        row("sweeper (own process)", "platform", "offline alerts, risk stops, scan outcomes",
            "db", *_sweeper_line(db)),
        # v5.291 — the two hunters run as their own containers and write their own heartbeat rows; the map did not list them
        row("cryptohunter (own process)", "platform", "Crypto Hunter: scans closed 5m candles, alerts by Telegram",
            "db, market data provider", *_hunter_line(db, "crypto")),
        row("stockhunter (own process)", "platform", "Stock Hunter: scans in the US session, alerts by Telegram",
            "db, market data provider", *_hunter_line(db, "stock")),
    ]

    # -- Contabo: bot boxes (systemd unit read from the v7 repo) ------------
    v7_ts = db.query(func.max(DecisionEvent.created_at)).filter(
        DecisionEvent.system.in_(("v7", "BSv7"))).scalar()
    v18_ts = db.query(func.max(Signal.created_at)).scalar()
    v7_age, v18_age = market_age(v7_ts), market_age(v18_ts)
    bots_rows = [
        row("sniper-bot.service (v7)", "v7 ONLY",
            "mechanical bot — gunicorn bot:app on 127.0.0.1:5000, 1 worker BY DESIGN "
            "(shared broker socket)", "broker API, .env",
            "PRODUCING" if v7_age is not None and v7_age <= 1440 else
            "QUIET" if v7_age is not None else "NEVER SEEN",
            "green" if v7_age is not None and v7_age <= 1440 else
            "yellow" if v7_age is not None else "red",
            f"last mirrored decision {v7_age}m ago (market clock)" if v7_age is not None
            else "no decisions mirrored yet"),
        row("platform mirror (v7 thread)", "v7 ONLY",
            "one-way copy of decisions → platform; fail-silent, queued retries",
            "sniper-bot", "see above", "green" if v7_age is not None else "red",
            "same signal as the decision stream — the mirror IS the health check"),
        row("v18 council brain", "v18 ONLY", "AI council over Pine alerts",
            "TradingView webhooks",
            "PRODUCING" if v18_age is not None and v18_age <= 1440 else
            "QUIET" if v18_age is not None else "NEVER SEEN",
            "green" if v18_age is not None and v18_age <= 1440 else
            "yellow" if v18_age is not None else "red",
            f"last mirrored signal {v18_age}m ago (market clock)" if v18_age is not None
            else "no signals mirrored yet"),
    ]

    # -- Windows VPS --------------------------------------------------------
    by_login: dict = {}
    for acc in db.query(MT5Account).all():
        info = by_login.setdefault(acc.login, {"count": 0, "latest": None, "users": []})
        info["count"] += 1
        hb = acc.last_heartbeat_at
        if hb is not None:
            if hb.tzinfo is None:
                hb = hb.replace(tzinfo=_tz.utc)
            if info["latest"] is None or hb > info["latest"]:
                info["latest"] = hb
        info["users"].append((acc.user_id, age_minutes(hb), acc.status))

    def _who(info) -> str:
        """Every registration of a login, with the heartbeat each has seen —
        so "delete the stale one" names a row instead of a guess."""
        return ", ".join(
            f"user {uid}: " + ("never heartbeated" if a is None else f"heartbeat {a}m ago")
            + (f" [{st}]" if st and st != "active" else "")
            for uid, a, st in sorted(info["users"]))

    vps_rows = []
    for login, info in sorted(by_login.items()):
        a = age_minutes(info["latest"])
        # v5.13 — SILENCE IS ONLY A FAULT WHERE A REPORT IS EXPECTED. One
        # reporter serves BOTH terminals by design, so the account it is
        # not attached to has had no writer since 2026-08-27 and never
        # will. Reporting that red is a false alarm, and a board whose
        # first row is a false alarm teaches the reader to skim. The
        # covered login is NAMED, never hidden — and this is a recorded
        # human fact, not an inference from silence: "quiet long enough,
        # therefore not expected" would let a genuinely dead reporter
        # excuse itself by staying dead.
        #
        # v5.135 — AND A RECORD THE DATA CONTRADICTS IS NOT REPEATED. On
        # 2026-10-13 this row still read "no writer since 2026-08-27" while
        # Data Health, one click away, showed the same login heartbeated
        # two days earlier by a second registration. Two pages, one login,
        # two truths. The recorded fact is kept and dated; when a heartbeat
        # exists the row says WRITER SEEN with who and when, and the map
        # stops asserting what the rows disprove.
        covered_by = REPORTER_COVERAGE.get(str(login))
        if covered_by and (info["latest"] is None or info["latest"] <= REPORTER_COVERAGE_SINCE):
            vps_rows.append(row(
                f"MT5 {login} (no own reporter)", "shared (read-only)",
                "covered by the reporter attached to " + covered_by,
                "MT5 terminal", "NOT EXPECTED", "slate",
                f"by design one reporter serves both terminals; this login has "
                f"had no writer since 2026-08-27 (recorded 2026-09-02) and none "
                f"has been measured since. Liveness for it is whatever "
                f"{covered_by} reports.",
                action="keep — expect no heartbeat here"))
            continue
        if covered_by:
            vps_rows.append(row(
                f"MT5 {login} (recorded as covered by {covered_by})", "shared (read-only)",
                "the record says no own reporter; the rows say a writer exists",
                "MT5 terminal", "WRITER SEEN", "amber",
                f"the record (2026-09-02) says this login has had no writer since "
                f"2026-08-27, but it was heartbeated {a}m ago — {_who(info)}. A record "
                f"the data contradicts is not repeated: either a second reporter was "
                f"installed for this login or the shared reporter was pointed at it. "
                f"Liveness here is measured from that heartbeat, not from the record.",
                action="decide: re-record the coverage, or remove the registration that heartbeats nothing"))
            continue
        vps_rows.append(row(
            f"BrotherBotReporter service → MT5 {login}", "shared (read-only)",
            "heartbeats + closed-candle push; investor password recommended",
            "MT5 terminal, machine env vars",
            "UP" if a is not None and a < 5 else "STALE" if a is not None else "NEVER",
            "green" if a is not None and a < 5 else "yellow" if a is not None else "red",
            (f"heartbeat {a}m ago" if a is not None else "never reported")
            + (f" · {info['count']} registrations of this login" if info["count"] > 1 else ""),
            action="remove stale duplicate registration" if info["count"] > 1 else "keep"))
    # v5.13 — CORRECTED FROM THE BOX, not from the note. The 2026-08-08
    # entry said the NSSM service was REMOVED and must never be
    # reinstalled because Session 0 cannot attach to desktop MT5. That is
    # no longer what the machine does: the reporter runs as NSSM service
    # BrotherBotReporter attached to 52834417, and that is the intended
    # launcher. The old lesson is kept rather than erased — it was real
    # once — but it is dated, and a map that argues with the machine it
    # describes is worse than no map.
    vps_rows.append(row(
        "NSSM service BrotherBotReporter", "bot side",
        "the reporter's launcher — attached to MT5 52834417",
        "MT5 terminal, machine env vars", "INTENDED", "green",
        "confirmed on the box 2026-09-02 (reporter 1.7.0, PID 5336). "
        "Supersedes the 2026-08-08 note that the service was removed and "
        "the Scheduled Task was the way — that note described a real "
        "Session-0 failure at the time; WHY it now works is not recorded "
        "here, only that it is measured to.",
        action="keep — this is the launcher"))

    # -- Conflict checks (computed from data, not assumed) ------------------
    conflicts = []
    for login, info in by_login.items():
        if info["count"] > 1:
            conflicts.append(f"MT5 login {login} is registered {info['count']}× on the platform "
                             f"({_who(info)}) — liveness already dedupes; the registration that "
                             "has never heartbeated is the stale one. Deleting a registration "
                             "orphans the trades filed under it (trades.account_id), so it is a "
                             "human decision, never done from here.")
    # Multi-source feeds are ONE fact, not one warning per symbol/tf: both
    # reporters (one per MT5 account, same broker) have contributed bars.
    # Harmless — upserts are idempotent, provenance recorded — but worth one
    # line so a future third source doesn't hide in noise.
    # v5.225 — read from the Data Health snapshot (services/data_health.py).
    # Until 5.224 this page ran two passes over the whole candle table on
    # every request to learn it (a grouped COUNT DISTINCT and a DISTINCT).
    from app.services import data_health

    dh = data_health.SNAP.cached(db)
    if dh is None:
        conflicts.append("candle sources per dataset: NOT CHECKED on this view — the dataset scan is still "
                         "computing (Admin → Data Health starts it and shows its age).")
    multi = [s for s in (dh["series"] if dh else []) if len(s["integrity"].get("sources") or []) > 1]
    if multi:
        symbols = sorted({s["symbol"] for s in multi})
        sources = sorted({src for s in dh["series"] for src in (s["integrity"].get("sources") or [])})
        conflicts.append(
            f"{len(symbols)} symbols ({', '.join(symbols[:8])}{'…' if len(symbols) > 8 else ''}) "
            f"carry candles from multiple sources ({', '.join(sources)}) — historical overlap "
            "from running a reporter per account on the same broker. Harmless (idempotent "
            "upserts, provenance recorded); prefer one canonical reporter per symbol going "
            "forward.")

    guarantees = [
        "Data flows ONE WAY: bots → platform. No platform code path can dispatch, execute, or gate a trade (Iron Rule 1; enforced by tests).",
        "Each bot trades its own MT5 demo account (v18: 52901228 · v7: 52834417) — no shared execution state, no order ownership conflicts.",
        "The two bots share NO signal tables — the platform stores both streams append-only with system labels; same Pine signal appears as two decisions (v7-prefixed IDs), never overwriting.",
        "One scheduler total on the platform (the in-app sweeper); the v7 bot schedules only its own jobs in its own process.",
        "Reporter is read-only on the broker (investor password recommended) and pushes CLOSED candles only.",
        "Risk authority is the council/bot — the platform displays and audits risk; it never calculates lots.",
    ]

    return {"platform_rows": platform_rows, "bots_rows": bots_rows, "vps_rows": vps_rows,
            "conflicts": conflicts, "guarantees": guarantees}


@router.get("/services")
def service_map(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """Master service map across all three boxes. Live rows use the same
    truths Data Health uses (heartbeats, stream ages); rows without a
    heartbeat say NOT MONITORED — never a fake green (Iron Rule 5).
    Topology is read from the real configs (docker-compose.yml,
    sniper-bot.service, the VPS scheduled task), not guessed."""
    return _page(request, "services", user, "services", **_service_map(db))


_PANEL_BAD_WORDS = ("STALE", "DOWN", "NEVER", "NEVER SEEN")
_PANEL_RECORD_WORDS = ("INTENDED",)


def _services_panel(db: Session) -> dict:
    """v5.291 — the dashboard's "Server status" panel. Shyam, 19 Dec 2026, reading it: "0 of 5 nodes reporting ok
    … 5 STALE … but system maybe working". It was: the five rows are the development seeder's (`scripts/seed.py`,
    run once on 2026-07-25 17:51 UTC) and no code path has ever written a node heartbeat, so the panel was true
    about rows that never were a server and silent about every service that runs. The panel now lists the
    Service Map's rows, each with its own evidence, and counts them by what that evidence says. A row without a
    health signal is counted as that, never as up."""
    try:
        m = _service_map(db)
    except Exception as exc:                     # noqa: BLE001 — the dashboard is not lost to its status panel
        return {"rows": [], "read": False, "why": f"the service map could not be read: {type(exc).__name__}",
                "up": 0, "no_signal": 0, "bad": 0, "total": 0}
    rows = ([dict(r, box="platform stack") for r in m["platform_rows"]] + [dict(r, box="trading brains") for r in m["bots_rows"]]
            + [dict(r, box="Windows VPS") for r in m["vps_rows"]])
    for r in rows:
        # Three kinds, from the row's own colour and word. A STALE reporter is yellow on the map and is still "stale" here;
        # INTENDED is green on the map and is a dated record of how the box is set up, not a signal read now.
        r["kind"] = ("bad" if r["color"] == "red" or r["status"] in _PANEL_BAD_WORDS
                     else "up" if r["color"] == "green" and r["status"] not in _PANEL_RECORD_WORDS else "no_signal")
    return {"rows": rows, "read": True, "why": "", "total": len(rows),
            "up": sum(r["kind"] == "up" for r in rows), "no_signal": sum(r["kind"] == "no_signal" for r in rows),
            "bad": sum(r["kind"] == "bad" for r in rows)}


# --- super admin -----------------------------------------------------------


@router.get("/system")
def system_page(request: Request, db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    flags = db.query(FeatureFlag).all()
    # v5.127 — the evidence-lab snapshot row is megabytes of JSON, a cache, not a setting
    settings_rows = (db.query(SystemSetting).filter(~SystemSetting.key.like("ai_%"))
                     .filter(SystemSetting.key != "evidence_lab_snapshot")
                     .filter(~SystemSetting.key.like("snapshot:%"))
                     .filter(SystemSetting.key != "early_move:memory").all())
    maintenance = _get_setting(db, "maintenance_mode", "off")
    from app.services import reg_guard

    registration_open = reg_guard.is_open(db)
    errors = db.query(WebhookLog).filter(WebhookLog.status_code >= 400).order_by(WebhookLog.id.desc()).limit(20).all()
    api_keys = db.query(ApiKey).filter_by(active=True).count()
    return _page(request, "system", user, "system", flags=flags, settings_rows=settings_rows,
                 maintenance=maintenance, errors=errors, api_keys=api_keys,
                 registration_open=registration_open)


@router.post("/system/flags/save")
def flag_save(request: Request, key: str = Form(...), description: str = Form(""),
              db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    flag = db.query(FeatureFlag).filter_by(key=key).first()
    if flag is None:
        db.add(FeatureFlag(key=key, description=description, enabled=False))
        db.commit()
    return RedirectResponse("/admin/system", status_code=302)


@router.post("/system/flags/{fid}/toggle")
def flag_toggle(fid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    flag = db.get(FeatureFlag, fid)
    if flag:
        flag.enabled = not flag.enabled
        audit(db, "admin_flag", f"{flag.key} -> {flag.enabled}", actor=f"admin:{user.id}",
              request=request, commit=False)
        db.commit()
    return RedirectResponse("/admin/system", status_code=302)


@router.post("/system/maintenance")
def maintenance_toggle(request: Request, db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    current = _get_setting(db, "maintenance_mode", "off")
    _set_setting(db, "maintenance_mode", "on" if current == "off" else "off")
    audit(db, "admin_maintenance", f"maintenance -> {'on' if current == 'off' else 'off'}",
          actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/system", status_code=302)


@router.post("/macro/holdout/spend")
def macro_holdout_spend(request: Request, experiment: str = Form(...), note: str = Form(""),
                        db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    """v5.152 — reveal one experiment's FINAL holdout, ONCE. The keys
    revealed are frozen in the seal record; a second POST changes
    nothing; the actor and time go to the audit log. Read-only for
    trading: it changes a statistic's visibility, never a weight, a
    flag or a route."""
    from app.services import macro_validation as mv

    experiment = experiment.strip()
    try:
        keys = mv.experiment_keys(db, experiment)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    split = mv.split_holdout(keys, None)
    mv.spend_holdout(db, experiment, actor=f"admin:{user.id}", keys=split["final"], note=note)
    return RedirectResponse("/admin/system", status_code=302)


@router.post("/system/settings/save")
def system_setting_save(request: Request, key: str = Form(...), value: str = Form(""),
                        db: Session = Depends(get_db), user: User = Depends(superadmin_user)):
    _set_setting(db, key, value)
    audit(db, "admin_system_setting", key, actor=f"admin:{user.id}", request=request, commit=False)
    db.commit()
    return RedirectResponse("/admin/system", status_code=302)
