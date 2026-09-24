"""Platform security pass, section G, as ONE script on the box (v5.99).

Every platform-side item Shyam would otherwise click or type is a
subcommand with its own verification, so each is one paste. Nothing here
prints a secret to a log or a page; a NEW key or password is printed
ONCE to the operator's terminal, which is the dashboard's own rule.

    python -m scripts.security_pass status         # reporters, heartbeats, keys, fingerprints — read-only
    python -m scripts.security_pass g1             # seeded default passwords still valid?  (read-only)
    python -m scripts.security_pass g1 --fix       # rotate any still-default seeded password; prints once
    python -m scripts.security_pass fingerprint    # sha256[:12] of BB_BRAIN_WEBHOOK_SECRET — never the value
    python -m scripts.security_pass keys issue     # one NEW write key per user that holds an active write key
    python -m scripts.security_pass keys revoke-old  # revoke older write keys ONLY where the new one has been used
"""
from __future__ import annotations

import argparse
import hashlib
import secrets
import sys
from datetime import timedelta

from app.database import SessionLocal
from app.models.platform import ApiKey
from app.models.trading import MT5Account, VPSStatus
from app.models.user import User, utcnow
from app.security import generate_api_key, hash_password, verify_password
from app.services.audit import audit
from app.services.market_time import aware

SEEDED = (("+10000000000", "admin1234"), ("+10000000001", "demo1234"))
ROTATION_LABEL = "reporter WRITE key (rotation 2026-09-24)"
USED_WITHIN_MIN = 15


def fingerprint(value: str) -> str:
    return hashlib.sha256((value or "").encode()).hexdigest()[:12]


def g1(db, fix: bool = False) -> list[dict]:
    out = []
    for phone, pw in SEEDED:
        u = db.query(User).filter_by(phone=phone).first()
        row = {"phone": phone, "exists": bool(u), "default_valid": bool(u and verify_password(pw, u.password_hash)),
               "rotated": False, "new_password": None}
        if fix and row["default_valid"]:
            new = secrets.token_urlsafe(12)
            u.password_hash = hash_password(new)
            audit(db, "password_rotated", f"seeded default replaced by security pass G-1 ({phone})",
                  user_id=u.id, actor="security_pass", commit=False)
            row.update(rotated=True, new_password=new)
        out.append(row)
    if fix:
        db.commit()
    return out


def write_key_users(db) -> list[User]:
    ids = {k.user_id for k in db.query(ApiKey).filter(ApiKey.active.is_(True)).all() if "write" in (k.permissions or [])}
    return db.query(User).filter(User.id.in_(ids)).order_by(User.id).all() if ids else []


def keys_issue(db) -> list[dict]:
    """A new WRITE key per user who already holds one. The old keys stay
    active until `revoke-old` proves the new one is in use."""
    out = []
    for u in write_key_users(db):
        if any(k.label == ROTATION_LABEL and k.active for k in db.query(ApiKey).filter_by(user_id=u.id).all()):
            out.append({"user": u.phone or u.email, "issued": False, "why": "rotation key already exists — use it"})
            continue
        full, prefix, key_hash = generate_api_key()
        db.add(ApiKey(user_id=u.id, label=ROTATION_LABEL, prefix=prefix, key_hash=key_hash, permissions=["read", "write"]))
        audit(db, "api_key_created", ROTATION_LABEL, user_id=u.id, actor="security_pass", commit=False)
        out.append({"user": u.phone or u.email, "issued": True, "prefix": prefix, "key": full})
    db.commit()
    return out


def keys_revoke_old(db, now=None) -> list[dict]:
    """Revoke every other active write key of a user ONLY when that
    user's rotation key was used within USED_WITHIN_MIN. A reporter that
    has not spoken on the new key keeps its old one — never a silent
    outage."""
    now = now or utcnow()
    out = []
    for u in write_key_users(db):
        keys = db.query(ApiKey).filter_by(user_id=u.id, active=True).all()
        new = next((k for k in keys if k.label == ROTATION_LABEL), None)
        if new is None:
            out.append({"user": u.phone or u.email, "revoked": [], "why": "no rotation key issued yet"})
            continue
        used = new.last_used_at is not None and (aware(now) - aware(new.last_used_at)) <= timedelta(minutes=USED_WITHIN_MIN)
        if not used:
            out.append({"user": u.phone or u.email, "revoked": [], "why": f"rotation key {new.prefix} not used in the last {USED_WITHIN_MIN} min — old keys kept"})
            continue
        revoked = []
        for k in keys:
            if k.id != new.id and "write" in (k.permissions or []):
                k.active = False
                audit(db, "api_key_revoked", f"{k.label} ({k.prefix}) — replaced by {new.prefix}", user_id=u.id,
                      actor="security_pass", commit=False)
                revoked.append(k.prefix)
        out.append({"user": u.phone or u.email, "revoked": revoked, "why": f"rotation key {new.prefix} in use"})
    db.commit()
    return out


def status(db, now=None) -> dict:
    now = now or utcnow()
    from app.config import get_settings

    accs = [{"account": a.account_name or a.login, "login": a.login, "server": a.server,
             "heartbeat_min": (int((aware(now) - aware(a.last_heartbeat_at)).total_seconds() // 60) if a.last_heartbeat_at else None)}
            for a in db.query(MT5Account).order_by(MT5Account.id).all()]
    vps = [{"user_id": v.user_id, "service_version": v.service_version, "file_sha256": (v.file_sha256 or "")[:12],
            "age_min": (int((aware(now) - aware(v.updated_at)).total_seconds() // 60) if v.updated_at else None)}
           for v in db.query(VPSStatus).all()]
    keys = [{"user_id": k.user_id, "label": k.label, "prefix": k.prefix, "write": "write" in (k.permissions or []),
             "last_used_min": (int((aware(now) - aware(k.last_used_at)).total_seconds() // 60) if k.last_used_at else None)}
            for k in db.query(ApiKey).filter(ApiKey.active.is_(True)).order_by(ApiKey.user_id, ApiKey.id).all()]
    s = get_settings()
    return {"accounts": accs, "vps": vps, "active_keys": keys,
            "brain_secret_fp": fingerprint(s.brain_webhook_secret),
            "brain_secret_is_default": s.brain_webhook_secret == "dev-brain-secret",
            "secret_key_is_default": s.secret_key == "dev-only-secret-change-me",
            "cookie_secure": s.cookie_secure}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status"); sub.add_parser("fingerprint")
    g = sub.add_parser("g1"); g.add_argument("--fix", action="store_true")
    k = sub.add_parser("keys"); k.add_argument("action", choices=["issue", "revoke-old"])
    a = ap.parse_args(argv)
    db = SessionLocal()
    try:
        if a.cmd == "status":
            st = status(db)
            for x in st["accounts"]:
                print(f"account {x['account']:28s} login {x['login']:10s} {x['server']:22s} heartbeat {x['heartbeat_min']} min")
            for v in st["vps"]:
                print(f"reporter user {v['user_id']}: {v['service_version'] or '(no version)'} sha {v['file_sha256'] or '-'} age {v['age_min']} min")
            for kk in st["active_keys"]:
                print(f"key user {kk['user_id']} {kk['prefix']} {'WRITE' if kk['write'] else 'read '} '{kk['label']}' last used {kk['last_used_min']} min")
            print(f"brain-secret fp {st['brain_secret_fp']} default={st['brain_secret_is_default']} · secret_key default={st['secret_key_is_default']} · cookie_secure={st['cookie_secure']}")
        elif a.cmd == "fingerprint":
            print("platform brain-secret fp:", status(db)["brain_secret_fp"])
        elif a.cmd == "g1":
            for r in g1(db, fix=a.fix):
                print(f"{r['phone']} exists={r['exists']} DEFAULT PASSWORD STILL VALID={r['default_valid']}"
                      + (f" → ROTATED, new password (shown once, store it now): {r['new_password']}" if r["rotated"] else ""))
        elif a.cmd == "keys" and a.action == "issue":
            for r in keys_issue(db):
                print(f"{r['user']}: " + (f"NEW WRITE KEY {r['prefix']}… (shown once, put it in the reporter env now): {r['key']}"
                                          if r["issued"] else r["why"]))
        else:
            for r in keys_revoke_old(db):
                print(f"{r['user']}: revoked {r['revoked'] or 'nothing'} — {r['why']}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
