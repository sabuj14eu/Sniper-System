"""🤖 v7 DESK — a read-only mirror of what v7 itself decided (v4.14).

USER'S BINDING CONSTRAINT, in his words: *"no need new rules or code only
take data."* So this module computes NOTHING about the market. It reads
what v7 emitted and shows it. If a field is absent the page says UNKNOWN
— never a platform-computed substitute, because a number the bot did not
send is not v7's opinion.

What it must never do (Iron Rule 1 + the head-to-head's integrity):
  - derive an entry, SL, TP, grade or score v7 did not report;
  - re-run our own engines and present the result as v7's view — the
    Trade Desk lanes are OUR competitors in a measured experiment, and
    blending them into v7's page destroys the comparison;
  - reach an executor, or feed anything back to the bot.

Iron Rule 5 across the boundary: v7 posts a heartbeat, so *silence* is a
state we can name. "v7 has said nothing for an hour" and "v7 looked and
found nothing" are different facts and must never render the same.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import BrainArtifact, DecisionEvent, Signal, Trade
from app.models.user import utcnow
from app.services.market_time import aware, market_status

HEARTBEAT_EVERY_S = 300                  # v7 writes locally every 60s, but the
                                         # PUSH is throttled bot-side to one
                                         # artifact per ~5 min (v7 core/v7_status.py)
STALE_AFTER_S = HEARTBEAT_EVERY_S * 2    # two missed beats, then STALE
DOWN_AFTER_S = HEARTBEAT_EVERY_S * 6     # half an hour of silence: DOWN
LOOKBACK_H = 48
# v7's live emitter posts kind="v7_heartbeat"; the older guessed names stay
# accepted so nothing already stored goes dark (append-only, both directions).
STATUS_KINDS = ("v7_heartbeat", "v7_status", "v7_state")


def status(db: Session) -> dict:
    """v7's own heartbeat: pause/kill state, equity, slots, bridge health.
    Absent is UNKNOWN — never 'healthy'."""
    blank = {"state": "UNKNOWN", "age_s": None, "at": None, "paused": None,
             "kill": None, "equity": None, "open_slots": None, "bridge": None,
             "record": None, "day_pnl": None, "week_pnl": None, "payload": {},
             "note": "v7 has not posted a heartbeat to the platform yet — its "
                     "liveness is UNKNOWN, which is not the same as healthy."}
    row = (db.query(BrainArtifact).filter(BrainArtifact.kind.in_(STATUS_KINDS))
           .order_by(BrainArtifact.created_at.desc()).first())
    if row is None:
        return blank
    p = row.payload or {}
    ts = aware(row.generated_at or row.created_at)
    age = int((utcnow() - ts).total_seconds())
    paused = p.get("paused") or p.get("pause_reason") or None
    # v7's live field names (core/v7_status.py): hard_stopped, bridge_ok,
    # balance, total_wins/total_losses, open_slots as a per-slot dict. These
    # mappings only rename/summarize what v7 itself sent — nothing is derived.
    kill = (p.get("kill") or p.get("kill_switch")
            or ("hard_stopped" if p.get("hard_stopped") else None))
    equity = p.get("equity") if p.get("equity") is not None else p.get("balance")
    bridge = p.get("bridge") or p.get("bridge_health")
    if bridge is None and p.get("bridge_ok") is not None:
        bridge = "OK" if p.get("bridge_ok") else "DOWN"
    record = p.get("record")
    if record is None and (p.get("total_wins") is not None
                           or p.get("total_losses") is not None):
        record = f"W{p.get('total_wins', '?')} / L{p.get('total_losses', '?')}"
    slots = p.get("open_slots")
    if isinstance(slots, dict):
        held = [f"{name}: {t.get('symbol')} {t.get('side') or ''} #{t.get('ticket')}"
                for name, t in slots.items() if isinstance(t, dict)]
        slots = f"{len(held)}/{len(slots)}" + (" — " + " · ".join(held) if held else "")
    state = ("DOWN" if age > DOWN_AFTER_S else "STALE" if age > STALE_AFTER_S
             else "KILLED" if kill else "PAUSED" if paused else "LIVE")
    return {**blank, "payload": p, "at": ts, "age_s": age, "state": state,
            "paused": paused, "kill": kill, "equity": equity,
            "open_slots": slots,
            "bridge": bridge,
            "record": record, "day_pnl": p.get("day_pnl"),
            "week_pnl": p.get("week_pnl"),
            "note": (f"last heartbeat {age}s ago (cadence {HEARTBEAT_EVERY_S}s) "
                     f"— treated as stale, not as running" if age > STALE_AFTER_S
                     else f"v7 reports PAUSED: {paused} — no trades now means "
                          f"v7 is not looking, NOT that nothing qualified"
                     if paused else "v7 reported running at its last heartbeat")}


def _events(db: Session, symbol: str | None = None) -> list[DecisionEvent]:
    q = (db.query(DecisionEvent)
         .filter(DecisionEvent.system == "v7",
                 DecisionEvent.created_at >= utcnow() - timedelta(hours=LOOKBACK_H)))
    if symbol:
        q = q.filter(DecisionEvent.symbol == symbol)
    return q.order_by(DecisionEvent.created_at.desc()).all()


def symbols(db: Session) -> list[str]:
    """Only markets v7 has actually spoken about — the page never invents
    coverage the bot has not demonstrated."""
    a = db.query(DecisionEvent.symbol).filter(DecisionEvent.system == "v7").distinct().all()
    b = db.query(Signal.symbol).filter(Signal.system == "v7").distinct().all()
    # A row without a real symbol is not a market — drop the placeholder
    # strings that once produced a literal "NONE" card on the page.
    junk = {None, "", "NONE", "None", "UNKNOWN"}
    return sorted(({r[0] for r in a} | {r[0] for r in b}) - junk)


def gate_distribution(db: Session) -> list[dict]:
    """Why v7 did NOT trade, counted. Gate names are v7's own words
    (GATE-SLOT, GATE-NEWS, GATE-EV, GATE-AI-FILTER, GATE-RR …). Counts
    only — a frequent gate is not thereby a wrong gate; that question
    needs outcomes, which live on the evidence pages."""
    out: dict[str, dict] = {}
    for e in _events(db):
        if e.status in ("accepted", "executed"):
            continue
        key = (e.reason or e.status or "UNSTATED").strip()[:80]
        row = out.setdefault(key, {"gate": key, "n": 0, "syms": set()})
        row["n"] += 1
        row["syms"].add(e.symbol)
    return sorted(({"gate": r["gate"], "n": r["n"],
                    "symbols": ", ".join(sorted(r["syms"])[:6])}
                   for r in out.values()), key=lambda r: -r["n"])


def symbol_view(db: Session, symbol: str, user_id: int | None = None) -> dict:
    """Everything v7 said about ONE market, plus the broker's own truth."""
    evs = _events(db, symbol)
    sig = (db.query(Signal)
           .filter(Signal.system == "v7", Signal.symbol == symbol)
           .order_by(Signal.created_at.desc()).first())
    live = []
    if user_id is not None:
        live = (db.query(Trade)
                .filter(Trade.user_id == user_id, Trade.symbol == symbol,
                        Trade.status.in_(("open", "pending"))).all())
    last = evs[0] if evs else None
    return {
        "symbol": symbol, "market": market_status(symbol),
        "stance": ("UNKNOWN" if last is None else
                   "TRADE" if last.status in ("accepted", "executed") else "NO TRADE"),
        "last_event": last,
        "last_age_min": (int((utcnow() - aware(last.created_at)).total_seconds() // 60)
                         if last else None),
        "events": evs[:8], "signal": sig,
        "pine_system": sig.pine_system if sig else "",
        "live_orders": live, "n_events": len(evs),
        "note": ("" if evs else
                 f"v7 has posted nothing about this market in {LOOKBACK_H}h — "
                 f"UNKNOWN, not 'no setup'"),
    }


def desk(db: Session, user_id: int | None = None) -> dict:
    syms = symbols(db)
    return {"status": status(db), "symbols": syms,
            "cards": [symbol_view(db, s, user_id) for s in syms],
            "gates": gate_distribution(db)[:12], "lookback_h": LOOKBACK_H,
            "heartbeat_s": HEARTBEAT_EVERY_S,
            "note": "Every value on this page was emitted by v7. The platform "
                    "computes nothing here and can send nothing back."}
