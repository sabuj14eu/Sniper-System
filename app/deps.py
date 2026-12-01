"""Auth & tenancy dependencies. Session cookie → User; role gates for
admin/superadmin; API-key auth for /api/v1.

v5.223 — two gates live here and nowhere else, so no route can forget them:
`User.has_access` (APPROVED, not suspended, not banned) decides whether a
session or an API key is a user at all, and `services.access.may_open`
decides which pages that user may open. Both run on the server before the
handler; the menu only mirrors them."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.platform import ApiKey
from app.models.user import User, UserSession, utcnow
from app.security import decode_session_token, hash_api_key

SESSION_COOKIE = "bb_session"


class LoginRequired(Exception):
    def __init__(self, next_url: str = "/"):
        self.next_url = next_url


def login_redirect_handler(request: Request, exc: LoginRequired):
    return RedirectResponse(f"/login?next={exc.next_url}", status_code=302)


class PageForbidden(Exception):
    """An approved user asked for a page outside their access level."""

    def __init__(self, path: str = "/", home: str = "/desk"):
        self.path = path
        self.home = home


def page_forbidden_handler(request: Request, exc: PageForbidden):
    msg = "This page is not part of your access."
    if exc.path.endswith(".json") or "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"detail": msg}, status_code=403)
    return HTMLResponse(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Not available</title></head>"
        "<body style='font-family:sans-serif;background:#020617;color:#e2e8f0;text-align:center;padding-top:18vh'>"
        f"<h1 style='font-size:1.4rem'>🚪 {msg}</h1>"
        "<p style='color:#94a3b8'>Your account opens the Terminal, the Trade Desk, the v7 Desk, Live, "
        "the Signal Feed and your own account pages. An administrator decides anything more.</p>"
        f"<p><a style='color:#22c55e' href='{exc.home}'>Go to the Trade Desk</a> · "
        "<a style='color:#94a3b8' href='/logout'>Log out</a></p></body></html>",
        status_code=403)


def _resolve_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    payload = decode_session_token(token)
    if not payload:
        return None
    sess = db.query(UserSession).filter_by(session_id=payload.get("sid", ""), revoked=False).first()
    if sess is None:
        return None
    sess.last_seen_at = utcnow()
    user = db.get(User, int(payload["sub"]))
    # v5.223 — a session is a user only while the account is APPROVED and
    # neither suspended nor banned. Read on every request, so a rejection or
    # a suspension takes effect on the next click, whatever cookie is held.
    if user is None or not user.has_access:
        return None
    return user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    return _resolve_user(request, db)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = _resolve_user(request, db)
    if user is None:
        raise LoginRequired(next_url=str(request.url.path))
    from app.services.access import STANDARD_HOME, may_open

    if not may_open(user, request.method, request.url.path):
        raise PageForbidden(path=request.url.path, home=STANDARD_HOME)
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


def superadmin_user(user: User = Depends(current_user)) -> User:
    if user.role != "superadmin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Super-admin access required")
    return user


LAST_USED_EVERY_S = 300


def api_key_auth(request: Request, db: Session = Depends(get_db)) -> tuple[User, ApiKey]:
    """API-key auth: Authorization: Bearer bb_xxx. Keys are strictly scoped:
    'read' = read-only endpoints; 'write' = heartbeat write-backs for the
    key owner's OWN accounts only. No API key can create/modify signals,
    change settings or risk, or touch other users — those surfaces simply
    don't exist under key auth (brain ingest uses the shared secret)."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing API key")
    key = db.query(ApiKey).filter_by(key_hash=hash_api_key(auth[7:].strip()), active=True).first()
    if key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    user = db.get(User, key.user_id)
    if user is None or not user.has_access:      # v5.223: a key is only as good as its owner's approval
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account unavailable")
    # v5.236 — `last_used_at` is written at most once every LAST_USED_EVERY_S, not on every request. Until
    # 1 Dec 2026 each API call UPDATEd and COMMITted the key's row; the Terminal polls with ONE key a few hundred
    # times a minute, so every one of its reads was also a write to the same row (a row lock, a WAL record and a
    # dead tuple each). The page prints this time to the minute; five minutes of resolution loses nothing.
    now = utcnow()
    last = key.last_used_at
    if last is not None and last.tzinfo is None:
        last = last.replace(tzinfo=now.tzinfo)
    if last is None or (now - last).total_seconds() >= LAST_USED_EVERY_S:
        key.last_used_at = now
        db.commit()
    return user, key


def api_user(auth: tuple[User, ApiKey] = Depends(api_key_auth)) -> User:
    return auth[0]


def api_user_write(auth: tuple[User, ApiKey] = Depends(api_key_auth)) -> User:
    user, key = auth
    if "write" not in (key.permissions or []):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "This API key is read-only — heartbeat write scope required")
    return user
