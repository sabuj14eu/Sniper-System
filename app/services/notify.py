"""Notification fan-out: in-app always; Telegram/SMS per user preference.
All outbound sends are best-effort and never block the request path hard."""
from __future__ import annotations

import logging
import re
import threading
import time

import httpx
from sqlalchemy.orm import Session

from app.models.platform import Notification, NotificationPrefs, TelegramSettings
from app.security import decrypt_secret

log = logging.getLogger("brotherbot.notify")


# v5.223 — THE TELEGRAM ANSWER IS KEPT. `send_telegram` used to return a bare
# True/False and throw away what Telegram said, so every failure on the page
# read "Send failed — check token/chat ID" whether the token was wrong, the
# chat had never pressed Start, or the box could not reach Telegram at all.
# `telegram_call` returns Telegram's own description; the token never appears
# in a return value or a log line (it sits in the URL, so nothing built from
# the request or an exception is passed on unscrubbed).
_TOKEN_RE = re.compile(r"^\d{5,15}:[A-Za-z0-9_-]{30,64}$")
# httpx logs every request line at INFO, URL included — and the token is in
# the URL. Nothing configures that logger today; this keeps it that way.
logging.getLogger("httpx").setLevel(logging.WARNING)


def clean_token(raw: str | None) -> str:
    """What a paste really carries: spaces, a line break, quotes, sometimes
    the `bot` prefix copied out of an API URL."""
    token = (raw or "").strip().strip("\"'`").strip()
    token = "".join(token.split())
    if re.match(r"^bot\d+:", token):
        token = token[3:]
    return token


def token_problem(token: str) -> str | None:
    """None when the text has the shape of a BotFather token; else why not,
    in words. Shape only — whether Telegram knows it is `getMe`'s answer."""
    if not token:
        return "No bot token was received."
    if _TOKEN_RE.match(token):
        return None
    if ":" not in token:
        return ("That is not a bot token: a token looks like 1234567890:AA… (digits, a colon, "
                "then about 35 letters and digits). If you did not type this, your browser "
                "filled in a saved password — clear the field and paste the token from @BotFather.")
    return ("That text does not have the shape of a bot token (digits, a colon, then about 35 "
            "letters, digits, - or _). Copy it again from @BotFather: /mybots → your bot → API Token.")


def _scrub(text: str, bot_token: str) -> str:
    return (text or "").replace(bot_token, "<token>") if bot_token else (text or "")


# v5.224 — methods that only READ may be asked twice; a message may be re-sent
# only when the first request provably never left (no connection), never after
# a read timeout — Telegram may have delivered it, and a doubled alert is worse
# than a reported timeout.
_READ_ONLY = ("getMe", "getChat", "getWebhookInfo")
_NEVER_SENT = (httpx.ConnectError, httpx.ConnectTimeout)

# v5.239 (audit TG-02) — the answer to the last Bot API call made on THIS
# thread, so `notify_user` can say WHY a send failed while `send_telegram`
# keeps its bare True/False (callers, scripts and tests replace that name).
# It holds a status code and an exception class name: never the token.
_last = threading.local()


def failure_class(answer: dict | None) -> str:
    """A failed send in a few words fit for a record: `HTTP 403`, or
    `no answer (ReadTimeout)` when Telegram never replied — after which the
    message may or may not have arrived, so it is not counted as accepted."""
    if not answer:
        return "refused"
    if answer.get("status") is None:
        return f"no answer ({answer.get('error') or 'unknown'})"
    return f"HTTP {answer['status']}"


def telegram_call(bot_token: str, method: str, payload: dict | None = None, timeout: float = 15) -> dict:
    """One Bot API call. Always returns {ok, status, description, result,
    seconds, tries}; never raises, never returns or logs the token."""
    t0, tries, resp, failure = time.monotonic(), 0, None, ""
    while tries < 2:
        tries += 1
        try:
            resp = httpx.post(f"https://api.telegram.org/bot{bot_token}/{method}",
                              json=payload or {}, timeout=httpx.Timeout(timeout, connect=6))
            break
        except Exception as exc:                 # noqa: BLE001 — "never raises" has to include a stored text
            # that is not a URL at all (httpx.InvalidURL is not an HTTPError): one such row must not break a fan-out.
            failure = type(exc).__name__
            log.warning("telegram %s failed (try %d): %s", method, tries, failure)
            if not (method in _READ_ONLY or isinstance(exc, _NEVER_SENT)):
                break
    seconds = round(time.monotonic() - t0, 1)
    if resp is None:
        _last.answer = {"ok": False, "status": None, "error": failure}
        return {"ok": False, "status": None, "result": None, "seconds": seconds, "tries": tries,
                "error": failure, "description": f"this server got no answer from api.telegram.org ({failure}, {seconds} s, "
                               f"{tries} attempt{'s' if tries > 1 else ''})"}
    try:
        body = resp.json()
    except ValueError:
        body = {}
    ok = resp.status_code == 200 and bool(body.get("ok"))
    desc = _scrub(str(body.get("description") or ("" if ok else f"HTTP {resp.status_code}")), bot_token)[:300]
    if not ok:
        log.warning("telegram %s refused: HTTP %s %s", method, resp.status_code, desc)
    _last.answer = {"ok": ok, "status": resp.status_code, "error": ""}
    return {"ok": ok, "status": resp.status_code, "description": desc, "result": body.get("result"),
            "seconds": seconds, "tries": tries}


def send_telegram(bot_token: str, chat_id: str, text: str) -> bool:
    return telegram_call(bot_token, "sendMessage",
                         {"chat_id": chat_id, "text": text, "parse_mode": "HTML"})["ok"]


def telegram_test(bot_token: str, chat_id: str, text: str) -> dict:
    """The connection test, in the order a person would check it:
      1. token ..... is this text a bot?               (getMe)
      2. chat ...... does that bot know this chat?     (getChat — it does once START was pressed)
      3. message ... a REAL message to that chat       (sendMessage)
    "Connected" is claimed by step 3 alone, never by 1 or 2.

    Returns {ok, stage, bot, detail, hint, asked, steps}: `stage` is where it
    stopped (token | chat | network | sent); `asked` says whether Telegram
    answered at all, and only then is `detail` Telegram's own sentence;
    `hint` is what to do about it; `steps` is each step's own answer and
    seconds, for the page to show all three lines."""
    out = {"ok": False, "stage": "token", "bot": "", "detail": "", "hint": "", "asked": False, "steps": []}

    def step(name: str, res: dict, good: str) -> None:
        out["steps"].append({"step": name, "ok": res["ok"], "seconds": res["seconds"],
                             "said": good if res["ok"] else res["description"]})

    chat_id = (chat_id or "").strip()
    problem = token_problem(bot_token)
    if problem:
        out["detail"] = "nothing was sent: the text is not a bot token"
        out["hint"] = problem
        return out
    me = telegram_call(bot_token, "getMe")
    out["asked"] = me["status"] is not None      # `detail` is Telegram's sentence only when Telegram answered
    out["bot"] = "@" + str((me["result"] or {}).get("username") or "?") if me["ok"] else ""
    step("token", me, f"valid — the bot is {out['bot']}")
    if not me["ok"]:
        out["detail"] = me["description"]
        if me["status"] is None:
            out["stage"] = "network"
            out["hint"] = ("The token was not tested: Telegram did not answer this server. Try again in a minute; "
                           "if it repeats, the problem is between this server and Telegram, not your token.")
        else:
            out["hint"] = ("Telegram does not recognise this token. Copy it again from @BotFather "
                           "(/mybots → your bot → API Token) and paste it here; if the token was "
                           "revoked there, only the newest one works.")
        return out
    out["stage"] = "chat"
    if not chat_id:
        out["detail"] = "no chat ID"
        out["hint"] = f"The token is valid ({out['bot']}). Enter your chat ID, then test again."
        return out

    def chat_hint(res: dict) -> str:
        low = res["description"].lower()
        if res["status"] is None:
            out["stage"] = "network"
            return "The token is valid, but Telegram did not answer the next request. Try again in a minute."
        if "chat not found" in low or "initiate conversation" in low:
            return (f"The token is valid ({out['bot']}), but Telegram has no chat {chat_id} for this bot. "
                    f"A bot cannot write first: open Telegram, find {out['bot']}, press START (or send "
                    "/start), then test again. If it still fails the chat ID is not yours — @userinfobot "
                    "shows the right number.")
        if "blocked" in low:
            return f"You blocked {out['bot']} in Telegram. Unblock it, press START, then test again."
        if "deactivated" in low:
            return "That Telegram account is deactivated."
        return f"The token is valid ({out['bot']}); Telegram refused with the words above."

    chat = telegram_call(bot_token, "getChat", {"chat_id": chat_id})
    kind = str((chat["result"] or {}).get("type") or "chat")
    step("chat", chat, f"known to the bot ({kind} {chat_id})")
    if not chat["ok"]:
        out["detail"] = chat["description"]
        out["hint"] = chat_hint(chat)
        return out
    sent = telegram_call(bot_token, "sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML"})
    step("message", sent, "delivered")
    out["detail"] = sent["description"]
    if sent["ok"]:
        out.update(ok=True, stage="sent", detail="message delivered",
                   hint=f"{out['bot']} sent a message to chat {chat_id} — look in Telegram.")
        return out
    out["hint"] = chat_hint(sent)
    return out


def notify_user(
    db: Session,
    user_id: int,
    type: str,
    title: str,
    body: str = "",
    telegram_event: str | None = None,
    commit: bool = True,
    telegram_text: str | None = None,
) -> dict:
    """Returns what happened to the Telegram copy (v5.239, audit TG-02):
    {"telegram": "sent" | "failed" | "skipped", "why": str}. "sent" means the
    Bot API answered ok for this message and nothing else; "skipped" means no
    send was attempted (no access, no verified bot, Telegram or the event
    switched off); "failed" carries the failure class, never the token."""
    out = {"telegram": "skipped", "why": ""}
    db.add(Notification(user_id=user_id, type=type, title=title, body=body))

    # v5.223 — nothing leaves the platform for an account that may not open
    # it: a pending, rejected or suspended user gets no Telegram message,
    # whatever the caller's recipient query selected.
    from app.models.user import User

    owner = db.get(User, user_id)
    if owner is None or not owner.has_access:
        if commit:
            db.commit()
        return out

    prefs = db.query(NotificationPrefs).filter_by(user_id=user_id).first()
    tg = db.query(TelegramSettings).filter_by(user_id=user_id).first()
    wants_telegram = (prefs is None or prefs.telegram_enabled) and tg and tg.verified and tg.bot_token_enc
    event_enabled = telegram_event is None or (tg and tg.events.get(telegram_event, True))
    if wants_telegram and event_enabled:
        try:
            # `telegram_text` is the caller's own HTML (already escaped); the
            # default composition is for text the platform itself wrote.
            _last.answer = None
            ok = send_telegram(decrypt_secret(tg.bot_token_enc), tg.chat_id,
                               telegram_text or f"<b>{title}</b>\n{body}")
            out = ({"telegram": "sent", "why": ""} if ok else
                   {"telegram": "failed", "why": failure_class(getattr(_last, "answer", None))})
        except ValueError:
            out = {"telegram": "failed", "why": "token undecryptable"}
        if out["telegram"] == "failed":
            log.warning("telegram to user %s (%s) not delivered: %s", user_id, type, out["why"])

    if commit:
        db.commit()
    return out


def format_signal_message(sig, account_label: str = "") -> str:
    """Matches the canonical Telegram message format from the spec."""
    emoji = "🟢" if sig.direction == "BUY" else "🔴"
    votes = sig.council_votes or {}
    lines = [
        f"{emoji} {sig.direction} {sig.symbol}",
        "",
        f"Entry: {sig.entry}",
        f"SL: {sig.sl}",
        f"TP1: {sig.tp1}",
    ]
    if sig.tp2:
        lines.append(f"TP2: {sig.tp2}")
    if votes:
        lines += ["", f"Council: {votes.get('approve', '?')}/{votes.get('total', '?')} Approved"]
    if sig.confidence:
        lines.append(f"Confidence: {round(sig.confidence)}%")
    if account_label:
        lines += ["", f"Account:\n{account_label}"]
    # v5.240 (audit TG-01, second half): "Time:" was the moment the platform RECEIVED the row. When the sender
    # gave its own firing time and the two differ by more than a minute, both are printed and each is named —
    # the sender's stamp is shown as the sender's (some EAs stamp broker time), never silently as the truth.
    fired = getattr(sig, "fired_at", None)
    from app.services.market_time import aware as _aware     # sqlite hands stamps back naive; never mix the two

    if fired is not None and sig.created_at is not None and abs((_aware(sig.created_at) - _aware(fired)).total_seconds()) > 60:
        lines += ["", f"Fired (sender's own stamp):\n{fired:%Y-%m-%d %H:%M} UTC",
                  f"Received:\n{sig.created_at:%Y-%m-%d %H:%M} UTC"]
    else:
        lines += ["", f"Time:\n{sig.created_at:%Y-%m-%d %H:%M} UTC"]
    return "\n".join(lines)


WATCH_HEAD = "WATCH ONLY - NOT TRADED"
WATCH_SENDER = "MT5 sensor EA (BSmt5)"


def sensor_watch_message(sig, payload: dict, sent_id: str = "") -> str | None:
    """v5.257 — the text of the ONE watch-only message for a new MT5 sensor EA signal, or None when this row is
    not one. Shyam's ask of 6 Dec 2026 (bot note I): see on Telegram what the EA fires while nothing trades it.

    Which rows: the EA arm only (`mt5`), and only a row that is a SIGNAL — the EA's own journal line saying it
    fired (`event: fired`), or the brain's shadow witness of an EA alert (`decision_path: gate:ShadowGate`). A
    row the brain DECIDED is not this message (an approved one has its own). It needs a side, an entry and a stop:
    a journal line without levels is not a signal a reader can check.

    What it says and what it does not: the first line is the platform's own fact — this message places no order
    and this row is no approved plan. Whether the EA trades its own account is NOT known here and is not said.
    `received` is the platform's clock, never the sender's stamp (some EAs stamp broker time)."""
    from app.services import brain_door as bd

    if sig.system != bd.EA_SYSTEM or not isinstance(payload, dict):
        return None
    door = bd.door(sig.system, payload)
    shadow = bd.is_shadow(payload)
    if door == bd.SELF_POSTED:
        if str(payload.get("event") or "").strip().lower() != "fired":
            return None
    elif not (door == bd.BRAIN and shadow):
        return None
    if sig.direction not in ("BUY", "SELL") or not sig.symbol or sig.entry is None or sig.sl is None:
        return None
    label = str(payload.get("system") or "")[:40]
    what = " · ".join(x for x in (str(payload.get("signal") or "")[:40] if payload.get("signal") not in
                                  (None, "", sig.direction) else "",
                                  f"grade {sig.grade}" if sig.grade else "", f"tf {sig.tf}" if sig.tf else "") if x)
    lines = [WATCH_HEAD,
             f"{'🟢' if sig.direction == 'BUY' else '🔴'} {sig.direction} {sig.symbol}",
             f"Sender: {WATCH_SENDER}" + (f" — label as sent: {label}" if label else "")]
    if what:
        lines.append(what)
    lines += ["", f"Entry: {sig.entry}", f"SL: {sig.sl}", f"TP: {sig.tp1 if sig.tp1 is not None else 'none sent'}"]
    if sig.tp2:
        lines.append(f"TP2: {sig.tp2}")
    lines += ["", f"id: {sent_id or sig.signal_id}",
              f"received {sig.created_at:%H:%M} UTC on {sig.created_at:%d %b} (platform clock)",
              ("The brain witnessed this alert in shadow: not judged, not sent to any executor."
               if shadow else "The EA's own journal line: judged by nobody on this platform."),
              "This message places no order."]
    return "\n".join(lines)
