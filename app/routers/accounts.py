"""MT5 account management (multiple accounts per user, plan-capped),
Telegram connection, SMS preferences, VPS monitor, trade copier."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.platform import Broker, NotificationPrefs, TelegramSettings
from app.models.trading import CopierLink, MT5Account, VPSStatus
from app.models.user import User, utcnow
from app.security import decrypt_secret, encrypt_secret
from app.services.audit import audit
from app.services import public_status
from app.services.billing import current_plan
from app.services.engineering import HEARTBEAT_STALE_MIN
from app.templating import templates

router = APIRouter(tags=["accounts"])


def _page(request: Request, name: str, user: User, active: str, **ctx):
    return templates.TemplateResponse(request, f"dash/{name}.html", {"user": user, "active": active, **ctx})


def _own_account(db: Session, user: User, account_id: int) -> MT5Account:
    acc = db.get(MT5Account, account_id)
    if acc is None or acc.user_id != user.id:
        raise HTTPException(404, "Account not found")
    return acc


def _account_holds(db: Session, acc: MT5Account) -> dict:
    """v5.240 (audit DB-06) — every row that hangs off an MT5 account: the
    trades (the ONLY ORM cascade from the account: `MT5Account.trades`,
    all + delete-orphan) and the copier links (two plain foreign keys — no
    cascade, so a delete fails on Postgres and leaves a dangling link on
    SQLite). Counted in the database, every status."""
    from sqlalchemy import or_

    from app.models.trading import Trade

    q = db.query(Trade).filter(Trade.account_id == acc.id)
    return {"trades": q.count(),
            "live": q.filter(Trade.status.in_(("open", "pending"))).count(),
            "copier_links": db.query(CopierLink).filter(or_(CopierLink.master_account_id == acc.id,
                                                            CopierLink.slave_account_id == acc.id)).count()}


# --- MT5 -------------------------------------------------------------------


@router.get("/mt5")
def mt5_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    accounts = db.query(MT5Account).filter_by(user_id=user.id).all()
    brokers = db.query(Broker).filter_by(active=True).all()
    plan = current_plan(db, user.id)
    return _page(request, "mt5", user, "mt5", accounts=accounts, brokers=brokers, plan=plan,
                 error=request.query_params.get("error"))


@router.post("/mt5/add")
def mt5_add(
    request: Request,
    broker: str = Form(...),
    server: str = Form(...),
    login: str = Form(...),
    password: str = Form(...),
    password_kind: str = Form("investor"),
    account_name: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    plan = current_plan(db, user.id)
    count = db.query(MT5Account).filter_by(user_id=user.id).count()
    # Plan caps apply to customers, not to platform operators.
    if not user.is_admin and plan and count >= plan.max_mt5_accounts:
        return RedirectResponse(
            f"/mt5?error=Your {plan.name} plan allows {plan.max_mt5_accounts} MT5 account(s). Upgrade to add more.",
            status_code=302,
        )
    # Audit DB-07 — one (server, login) is one account. A second registration by the same user gave a heartbeat
    # two rows to land on and counted one broker deal twice. Refused in plain words, and the refusal is audited.
    # (Another USER holding the same login is not refused here: it is written on the audit log, see below.)
    from app.services.account_resolve import server_key

    server, login = server.strip(), login.strip()
    same = [a for a in db.query(MT5Account).filter_by(login=login).order_by(MT5Account.id).all()
            if server_key(a.server) == server_key(server)]
    mine = next((a for a in same if a.user_id == user.id), None)
    if mine is not None:
        from urllib.parse import quote

        audit(db, "mt5_connect", f"add REFUSED {broker}/{login} on {server} — already registered as account "
                                 f"#{mine.id} ({mine.account_name}); nothing was added or changed",
              user_id=user.id, request=request)
        return RedirectResponse("/mt5?error=" + quote(
            f"NOT ADDED — login {login} on server {server} is already registered here as \"{mine.account_name}\". "
            "One login on one server is one account. To change its password use Update credentials on that "
            "account; to stop using it press Deactivate."), status_code=302)
    acc = MT5Account(
        user_id=user.id, broker=broker, server=server, login=login,
        password_enc=encrypt_secret(password), password_kind=password_kind,
        account_name=account_name or f"{broker} {login}",
    )
    db.add(acc)
    audit(db, "mt5_connect", f"add {broker}/{login}"
          + (f" — NOTE: this (server, login) is also registered under another user (account row(s) "
             f"{', '.join('#' + str(a.id) for a in same)}); reports from each user's key reach that user's row"
             if same else ""), user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/mt5", status_code=302)


@router.post("/mt5/{account_id}/credentials")
def mt5_credentials(
    account_id: int,
    request: Request,
    password: str = Form(...),
    password_kind: str = Form("investor"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Update stored credentials in place — no delete/re-add, so trade
    history and heartbeats stay attached. Investor (read-only) passwords
    recommended: the platform never trades, so it never needs more."""
    acc = _own_account(db, user, account_id)
    acc.password_enc = encrypt_secret(password)
    acc.password_kind = password_kind if password_kind in ("investor", "trading") else "investor"
    audit(db, "mt5_connect", f"credentials updated ({acc.password_kind}) for {acc.login}",
          user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/mt5", status_code=302)


@router.post("/mt5/{account_id}/{action}")
def mt5_action(
    account_id: int,
    action: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    acc = _own_account(db, user, account_id)
    if action == "activate":
        acc.status = "active"
    elif action == "deactivate":
        acc.status = "inactive"
    elif action == "reconnect":
        # Real connectivity is proven only by executor heartbeats (Iron Rule 5);
        # this clears the error state and asks the agent to retry.
        acc.status = "active"
        acc.last_heartbeat_at = None
    elif action == "test":
        # Mark a pending test; the executor agent reports back via heartbeat.
        acc.status = "active" if acc.password_enc else "error"
    elif action == "delete":
        # v5.240 (audit DB-06) — the journal is the truth (Iron Rule 5) and
        # `MT5Account.trades` cascades: deleting the account deleted every
        # trade under it, notes and signal attribution included. An account
        # that holds anything is NOT deleted; the refusal is on the audit log.
        held = _account_holds(db, acc)
        if held["trades"] or held["copier_links"]:
            from urllib.parse import quote

            ident = f"account #{acc.id} {acc.broker}/{acc.login} ({acc.account_name})"
            parts = []
            if held["trades"]:
                parts.append(f"{held['trades']} trade(s) in the journal ({held['live']} open or pending)")
            if held["copier_links"]:
                parts.append(f"{held['copier_links']} copier link(s)")
            audit(db, "mt5_connect", f"delete REFUSED {ident} — holds {' and '.join(parts)}; nothing was deleted or changed",
                  user_id=user.id, request=request)
            return RedirectResponse("/mt5?error=" + quote(
                f"NOT DELETED — {acc.account_name} (login {acc.login}) holds {' and '.join(parts)}. "
                "Deleting the account would delete them, and the journal is never deleted from this page. "
                "To take the account out of use press Deactivate: it stays on record with its history."
                + (" Remove its copier link(s) on the Copier page first." if held["copier_links"] else "")),
                status_code=302)
        db.delete(acc)
    else:
        raise HTTPException(400, "Unknown action")
    audit(db, "mt5_connect", f"{action} account #{account_id} {acc.broker}/{acc.login} ({acc.account_name})",
          user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/mt5", status_code=302)


@router.get("/mt5/{account_id}/logs")
def mt5_logs(account_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    acc = _own_account(db, user, account_id)
    from app.models.user import AuditLog

    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id, AuditLog.action == "mt5_connect")
        .order_by(AuditLog.id.desc())
        .limit(100)
        .all()
    )
    return _page(request, "mt5_logs", user, "mt5", account=acc, logs=logs)


# --- Telegram --------------------------------------------------------------


TG_TEST_TEXT = "✅ SignalMesh connected. This is the test message you asked for — nothing else to do."


def _tg_stored(tg) -> dict:
    """What is stored, without showing it: the bot's public id (the digits
    before the colon — public in every t.me link) and nothing of the secret
    half. v5.239 (audit RC-10): it used to add the token's last four
    characters, which then travelled in a redirect URL and a JSON reply.
    Not even part of a secret is shown (Iron Rule 4)."""
    if not tg or not tg.bot_token_enc:
        return {"has": False, "note": "no token stored"}
    try:
        token = decrypt_secret(tg.bot_token_enc)
    except ValueError:
        return {"has": False, "note": "a token is stored but cannot be read (the platform key changed) — paste it again"}
    from app.services.notify import token_problem

    bot_id = token.split(":")[0] if ":" in token else "?"
    return {"has": True, "shape_problem": token_problem(token),
            "note": f"token stored · bot id {bot_id}"}


def _tg_apply(db: Session, user: User, bot_token: str, chat_id: str | None) -> tuple[TelegramSettings, str | None]:
    """Store what the form carried. Returns (settings, problem): a token whose
    shape is wrong is NOT stored — it is what a browser's password autofill
    leaves in this field, and storing it replaces a working token."""
    import re

    from app.services.notify import clean_token, token_problem

    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    if tg is None:
        tg = TelegramSettings(user_id=user.id)
        db.add(tg)
    token = clean_token(bot_token)
    if token:
        problem = token_problem(token)
        if problem:
            return tg, problem
        try:
            unchanged = bool(tg.bot_token_enc) and decrypt_secret(tg.bot_token_enc) == token
        except ValueError:
            unchanged = False
        if not unchanged:
            tg.bot_token_enc = encrypt_secret(token)
            tg.verified = False
            user.telegram_connected = False
    if chat_id is not None:
        cid = "".join(chat_id.split())
        if cid and not re.match(r"^(-?\d{3,20}|@[A-Za-z0-9_]{4,64})$", cid):
            return tg, ("That chat ID is not a Telegram chat ID: it is a number such as 6662202325 "
                        "(a group's starts with -100), or a public channel's @name.")
        if cid != (tg.chat_id or ""):
            tg.chat_id = cid
            tg.verified = False
            user.telegram_connected = False
    return tg, None


@router.get("/telegram")
def telegram_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    return _page(request, "telegram", user, "telegram", tg=tg, stored=_tg_stored(tg),
                 msg=request.query_params.get("msg"), err=request.query_params.get("err"))


@router.post("/telegram/save")
def telegram_save(
    request: Request,
    bot_token: str = Form(""),
    chat_id: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    from urllib.parse import quote

    tg, problem = _tg_apply(db, user, bot_token, chat_id)
    if problem:
        db.rollback()
        return RedirectResponse("/telegram?err=" + quote("NOT SAVED — " + problem), status_code=302)
    audit(db, "setting_change", "telegram settings", user_id=user.id, request=request, commit=False)
    db.commit()
    stored = _tg_stored(tg)
    return RedirectResponse("/telegram?msg=" + quote(
        f"Saved — {stored['note']} · chat ID {tg.chat_id or 'not set'}. "
        "Now press Send test message: the bot is only connected once a real message arrives."),
        status_code=302)


@router.post("/telegram/events")
async def telegram_events(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.models.platform import TELEGRAM_EVENTS

    form = await request.form()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    if tg:
        tg.events = {e: (e in form) for e in TELEGRAM_EVENTS}
        db.commit()
    return RedirectResponse("/telegram", status_code=302)


@router.post("/telegram/test")
def telegram_test(request: Request, bot_token: str = Form(""), chat_id: str | None = Form(None),
                  db: Session = Depends(get_db), user: User = Depends(current_user)):
    """v5.223 — the test sends a REAL message and reports Telegram's own
    answer. What is typed in the form is stored first, so paste → test works
    without a separate Save; `verified` becomes true only when Telegram
    confirms delivery. The page asks with `X-Requested-With: fetch` and gets
    JSON; a plain form post gets the same words on a redirect."""
    from urllib.parse import quote

    from fastapi.responses import JSONResponse

    from app.services.notify import telegram_test as run_test

    wants_json = request.headers.get("x-requested-with") == "fetch"

    def answer(result: dict):
        if wants_json:
            return JSONResponse(result)
        said = (f"Telegram said: {result['detail']}. " if result.get("asked") else
                f"Telegram was not reached ({result['detail']}). ")
        text = (f"Test message delivered ✅ — {result['hint']}" if result["ok"] else
                f"NOT DELIVERED — {said}{result['hint']}")
        return RedirectResponse("/telegram?" + ("msg=" if result["ok"] else "err=") + quote(text), status_code=302)

    tg, problem = _tg_apply(db, user, bot_token, chat_id)
    if problem:
        db.rollback()
        return answer({"ok": False, "stage": "token", "bot": "", "asked": False,
                       "detail": "nothing was sent: the text is not a bot token", "hint": problem,
                       "stored": _tg_stored(db.query(TelegramSettings).filter_by(user_id=user.id).first())["note"]})
    db.commit()
    if not tg.bot_token_enc:
        return answer({"ok": False, "stage": "token", "bot": "", "asked": False, "detail": "no bot token is stored",
                       "hint": "Paste the token from @BotFather first.", "stored": "no token stored"})
    try:
        token = decrypt_secret(tg.bot_token_enc)
    except ValueError:
        return answer({"ok": False, "stage": "token", "bot": "", "asked": False,
                       "detail": "the stored token cannot be read",
                       "hint": "The platform key changed since it was saved. Paste the token again.",
                       "stored": _tg_stored(tg)["note"]})
    result = run_test(token, tg.chat_id, TG_TEST_TEXT)
    tg.verified = result["ok"]
    user.telegram_connected = result["ok"]
    audit(db, "telegram_test", f"ok={result['ok']} stage={result['stage']} bot={result['bot']} "
          f"telegram={result['detail'][:120]} · "
          + " ".join(f"{st['step']}={'ok' if st['ok'] else 'FAIL'}/{st['seconds']}s" for st in result.get("steps", [])),
          user_id=user.id, request=request, commit=False)
    db.commit()
    result["stored"] = _tg_stored(tg)["note"]
    result["chat_id"] = tg.chat_id
    return answer(result)


# --- SMS preferences -------------------------------------------------------


@router.get("/sms")
def sms_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    prefs = db.query(NotificationPrefs).filter_by(user_id=user.id).first()
    return _page(request, "sms", user, "sms", prefs=prefs)


@router.post("/sms/save")
async def sms_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    form = await request.form()
    prefs = db.query(NotificationPrefs).filter_by(user_id=user.id).first()
    if prefs is None:
        prefs = NotificationPrefs(user_id=user.id)
        db.add(prefs)
    for field in ("sms_enabled", "sms_trade_alerts", "sms_security_alerts",
                  "sms_login_alerts", "sms_subscription_reminders"):
        setattr(prefs, field, field in form)
    audit(db, "setting_change", "sms preferences", user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/sms", status_code=302)


# --- VPS monitor -----------------------------------------------------------


@router.get("/vps")
def vps_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    vps = db.query(VPSStatus).filter_by(user_id=user.id).first()
    now = utcnow()
    # UI-03 (v5.240): what the row says is shown as CURRENT only while its
    # heartbeat is inside engineering.HEARTBEAT_STALE_MIN — the window the
    # engineering board judges the same row by (via public_status.judge).
    hb = public_status.judge(None, vps.updated_at if vps else None, now)
    return _page(request, "vps", user, "vps", vps=vps, now=now, hb=hb,
                 window_min=HEARTBEAT_STALE_MIN)


@router.post("/vps/restart")
def vps_restart(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # Queues a restart request for the user's agent; recorded, never silent.
    audit(db, "vps_restart_requested", "", user_id=user.id, request=request)
    return RedirectResponse("/vps", status_code=302)


# --- Trade copier ----------------------------------------------------------


@router.get("/copier")
def copier_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    accounts = db.query(MT5Account).filter_by(user_id=user.id).all()
    links = db.query(CopierLink).filter_by(user_id=user.id).all()
    acc_map = {a.id: a for a in accounts}
    return _page(request, "copier", user, "copier", accounts=accounts, links=links, acc_map=acc_map)


@router.post("/copier/add")
def copier_add(
    request: Request,
    master_account_id: int = Form(...),
    slave_account_id: int = Form(...),
    copy_ratio: float = Form(1.0),
    risk_multiplier: float = Form(1.0),
    reverse_copy: str = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _own_account(db, user, master_account_id)
    _own_account(db, user, slave_account_id)
    if master_account_id == slave_account_id:
        raise HTTPException(400, "Master and slave must differ")
    db.add(CopierLink(
        user_id=user.id, master_account_id=master_account_id, slave_account_id=slave_account_id,
        copy_ratio=copy_ratio, risk_multiplier=risk_multiplier, reverse_copy=bool(reverse_copy),
    ))
    audit(db, "setting_change", f"copier link {master_account_id}->{slave_account_id}",
          user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/copier", status_code=302)


@router.post("/copier/{link_id}/delete")
def copier_delete(link_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    link = db.get(CopierLink, link_id)
    if link and link.user_id == user.id:
        db.delete(link)
        audit(db, "setting_change", f"copier link #{link_id} removed", user_id=user.id, request=request, commit=False)
        db.commit()
    return RedirectResponse("/copier", status_code=302)
