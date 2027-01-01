"""INVESTMENT PLAN — the card of a saved plan, sent to the user's OWN Telegram (5.322).

Shyam's word of 1 Jan 2027: "also send this invetment entry to Telegram massage sir". This is the ONE file of the
Investment Plan that may reach the platform's sender, and it reaches nothing else: it hands the card's text to
`notify.notify_user`, which writes the in-app notification and, when the user has a verified bot and has not switched
the event off, sends the message to that user's own chat.

It is a note to the person who made the plan, about his own numbers. It is not a signal: nothing reads it, no account,
lane, executor or service is told anything, and no other user receives it.

What it returns is what came back: {"telegram": "sent" | "failed" | "skipped", "why": ...}. "sent" means the Bot API
answered ok for this message. A sender that raises is "failed" with the error's class: the plan is already saved and a
message that did not go must not undo it.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.notify import notify_user

EVENT = "investment_plan"
SKIPPED_WORDS = "no verified bot of your own, or this message or Telegram is switched off in your settings"


def send_card(db: Session, user_id: int, title: str, plain: str, html: str) -> dict:
    try:
        got = notify_user(db, user_id, "system", title, body=plain, telegram_event=EVENT, commit=False, telegram_text=html)
        out = {"telegram": str(got.get("telegram") or "skipped"), "why": str(got.get("why") or "")}
        if out["telegram"] == "skipped" and not out["why"]:
            out["why"] = SKIPPED_WORDS
        return out
    except Exception as exc:  # noqa: BLE001 — the plan is saved; a broken sender is reported, not raised
        return {"telegram": "failed", "why": type(exc).__name__}
