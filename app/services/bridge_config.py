"""🔑 BRIDGE CREDENTIALS — provisioned by the bot box, never typed (v4.23).

USER DECISION, and a correct one: "take key from system automatic. if i
put then always mistake." A 48-character secret retyped by hand into a
production `.env` fails in the worst possible way — a wrong character
looks exactly like a network fault, and the person debugging it is the
person who mistyped it.

So the key travels the channel that already exists and already works. The
bot box posts it once to `/webhooks/brain/bridge-config`, authenticated
with the same `X-Brain-Secret` it uses for every candle and signal. The
platform stores it ENCRYPTED AT REST (`security.encrypt_secret`, the same
envelope as MT5 credentials) and reads it back only to build the
`X-Bridge-Key` header. Nothing types it, so nothing mistypes it.

RESOLUTION ORDER: provisioned (database) → environment → none. Env stays
supported so a machine can be brought up without the bot box, and so this
change cannot break the deploy that is already running.

WHAT IS EVER SHOWN: the fingerprint — the first 8 hex of the SHA-256 of
the key. It is not reversible, and it lets both sides confirm they hold
the SAME key without either of them printing it (the exact question a
401 raises). The key itself is never rendered, logged, returned by any
GET, or written to a changelog. Iron Rule 4.
"""
from __future__ import annotations

import hashlib
import logging

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.platform import SystemSetting
from app.models.user import utcnow
from app.security import decrypt_secret, encrypt_secret

log = logging.getLogger("brotherbot.bridge_config")

SETTING_URL = "bridge.url"
SETTING_KEY = "bridge.key.enc"       # ciphertext, never plaintext
SETTING_META = "bridge.provisioned"  # "<iso timestamp>|<fingerprint>|<note>"


def fingerprint(key: str) -> str:
    """A short, non-reversible name for a secret. Safe to print; useful
    precisely because both sides can compare it."""
    key = (key or "").strip()
    return hashlib.sha256(key.encode()).hexdigest()[:8] if key else ""


def _get(db: Session, name: str) -> str:
    row = db.query(SystemSetting).filter_by(key=name).first()
    return (row.value or "") if row else ""


def _put(db: Session, name: str, value: str) -> None:
    row = db.query(SystemSetting).filter_by(key=name).first()
    if row:
        row.value = value
    else:
        db.add(SystemSetting(key=name, value=value))


def provision(db: Session, url: str, key: str, note: str = "") -> dict:
    """Store what the bot box sent. Idempotent — re-posting the same values
    is a no-op that still refreshes the timestamp, so the bot box can run
    it on every deploy without thinking about it.

    An EMPTY key clears the stored one rather than storing an empty
    secret: "unset it" must be expressible, and must not look like "set to
    nothing" at the call site.
    """
    url = (url or "").strip().rstrip("/")
    key = (key or "").strip()
    if url:
        _put(db, SETTING_URL, url)
    _put(db, SETTING_KEY, encrypt_secret(key) if key else "")
    fp = fingerprint(key)
    _put(db, SETTING_META, f"{utcnow().isoformat()}|{fp}|{(note or '')[:120]}")
    db.commit()
    # Fingerprint only — the value itself never reaches a log line.
    log.info("bridge credentials provisioned by the bot box (key fp %s, "
             "url set: %s)", fp or "none", bool(url))
    return {"url": url, "key_set": bool(key), "fingerprint": fp}


def resolve(db: Session | None = None) -> dict:
    """The credentials to use right now, and where each one came from.

    Never raises: a missing database row, an undecryptable value (a
    rotated secret key with no old key kept) and an empty env all degrade
    to "no key", which the page reports honestly as UNAUTHORIZED or
    NOT CONFIGURED rather than pretending to be configured.
    """
    s = get_settings()
    url, key = "", ""
    url_source = key_source = "none"
    if db is not None:
        url = _get(db, SETTING_URL)
        if url:
            url_source = "provisioned"
        blob = _get(db, SETTING_KEY)
        if blob:
            try:
                key = decrypt_secret(blob)
                key_source = "provisioned"
            except Exception:            # noqa: BLE001 - honest "no key"
                log.warning("stored bridge key could not be decrypted "
                            "(secret key rotated without BB_OLD_SECRET_KEYS?)")
    if not url and (s.bridge_url or "").strip():
        url, url_source = s.bridge_url.strip().rstrip("/"), "env"
    if not key and (s.bridge_key or "").strip():
        key, key_source = s.bridge_key.strip(), "env"
    return {"url": url, "key": key,
            "url_source": url_source, "key_source": key_source}


def status(db: Session) -> dict:
    """Read model for the page. Carries the fingerprint and the source,
    NEVER the key — a screenshot of this dashboard must stay harmless."""
    r = resolve(db)
    meta = _get(db, SETTING_META)
    at, fp, note = "", "", ""
    if meta:
        parts = meta.split("|")
        at = parts[0] if parts else ""
        fp = parts[1] if len(parts) > 1 else ""
        note = parts[2] if len(parts) > 2 else ""
    return {"url": r["url"], "url_source": r["url_source"],
            "key_source": r["key_source"], "key_set": bool(r["key"]),
            "fingerprint": fingerprint(r["key"]),
            "provisioned_fingerprint": fp, "provisioned_at": at,
            "note": note}
