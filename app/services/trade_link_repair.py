"""v5.258 — the trades joined to a signal of ANOTHER instrument: counted, planned, and corrected on the owner's word.

WHAT THEY ARE. Before v5.257 one sender's id could name two signals (BTC and ETH under one `SS-SELL-…`), the
second post overwrote the first row, and a ticket joined to "that id" ended on a row that now prints another
instrument. The 3 Dec guard refuses new ones; `control_checks.check_trade_links` counts the old ones (RED). On
6 Dec 2026 the box held three: tickets 1970266786, 1968376617, 1982513719.

WHAT THIS DOES, per such trade, and nothing else:
  RE-POINT  when the same sender's id holds exactly one row of the trade's own instrument (identity-v1 gives
            every arm + id + symbol its own row): the trade is joined to THAT row.
  UNLINK    when it holds none (the trade's own signal never got a row, or its row was overwritten): the wrong
            join is removed and the trade stands with NO signal. A trade with no signal is the truth the platform
            holds; a trade on another instrument's row reads that row's entry, stop and target as its own.
The bot side's mapping (`signal_attributions`) is NOT touched: it names the id, and it is right. So the day the
trade's own row exists (rebuilt from the door log — a separate item, a separate word), the next trade heartbeat
joins it there by the ordinary rule (`attribution.resolve_trade` → `link_guard.choose_row`), with no second repair.

attribution-v1 says a link is "SET, never cleared". This clears three, once, by the owner's explicit word, each
written on the timeline of the row it leaves (and the row it joins) and in the audit log with its actor. It makes
no link the shipped key did not name: RE-POINT only moves inside ONE sender's id.

NOTHING HERE RUNS BY ITSELF. `plan` only reads. `apply` runs only with the digest of a plan a person has read, and
refuses if the rows have changed since (LIVE BEFORE COMMAND). No row is deleted. No signal reaches anything.
"""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.platform import WebhookLog
from app.models.trading import DecisionEvent, Signal, SignalEvent, Trade
from app.services import signal_identity as si
from app.services.link_guard import same_instrument

RULE = "trade-link-repair-v1"
REPOINT, UNLINK = "RE-POINT", "UNLINK"


def _stored_posts(db: Session, sent: str, trade_symbol: str) -> dict:
    """What the platform still holds of the trade's OWN signal under that id: posts in the door log and rows in
    the decision stream, for the trade's instrument. Read for the person deciding the next step; not used to act."""
    door = [s for (s,) in db.query(WebhookLog.payload["symbol"].as_string())
            .filter(WebhookLog.endpoint == "/webhooks/brain/signal",
                    WebhookLog.payload["signal_id"].as_string() == sent).all()]
    dec = dict(db.query(DecisionEvent.symbol, func.count(DecisionEvent.id))
               .filter(DecisionEvent.signal_ref == sent).group_by(DecisionEvent.symbol).all())
    return {"door_posts_for_the_id": len(door),
            "door_posts_for_the_trades_instrument": sum(1 for s in door if s and same_instrument(trade_symbol, s)),
            "decision_rows_for_the_id": sum(dec.values()),
            "decision_rows_for_the_trades_instrument": sum(n for s, n in dec.items() if s and same_instrument(trade_symbol, s))}


def plan(db: Session) -> dict:
    """Every linked trade whose instrument is not its signal row's (the board's own test), and what would be done
    with each. Reads only."""
    linked = (db.query(Trade, Signal).join(Signal, Signal.id == Trade.signal_id).order_by(Trade.id.asc()).all())
    items = []
    for trade, sig in linked:
        if same_instrument(trade.symbol, sig.symbol):
            continue
        sent = si.sent_id(sig)
        rows = si.rows_of(db, sent)
        own = [r for r in rows if r.id != sig.id and (r.symbol or "").strip() and same_instrument(trade.symbol, r.symbol)]
        if len(own) > 1:                                     # two arms hold the instrument: the row whose own post names the ticket
            tk = str(trade.ticket or "")
            own = [r for r in own if tk and isinstance(r.raw_payload, dict) and str(r.raw_payload.get("ticket") or "") == tk]
        target = own[0] if len(own) == 1 else None
        items.append({
            "trade_id": trade.id, "ticket": trade.ticket or "", "account": trade.account.login if trade.account else "",
            "trade_symbol": trade.symbol, "trade_status": trade.status,
            "from_row": sig.id, "from_key": sig.signal_id, "from_symbol": sig.symbol, "from_system": sig.system,
            "sent_id": sent, "rows_of_the_id": [f"{r.signal_id} ({r.system} {r.symbol})" for r in rows],
            "action": REPOINT if target is not None else UNLINK,
            "to_row": target.id if target is not None else None, "to_key": target.signal_id if target is not None else None,
            "stored": _stored_posts(db, sent, trade.symbol)})
    core = [[i["trade_id"], i["ticket"], i["from_row"], i["action"], i["to_row"]] for i in items]
    digest = hashlib.sha1(json.dumps(core, sort_keys=True).encode()).hexdigest()[:10]
    return {"rule": RULE, "linked": len(linked), "items": items, "digest": digest}


def as_text(p: dict) -> str:
    L = [f"TRADE LINK REPAIR ({p['rule']}) — linked trades {p['linked']} · joined to a signal of another instrument: {len(p['items'])}"]
    for i in p["items"]:
        s = i["stored"]
        L += [f"  ticket {i['ticket'] or '(blank)'} on {i['account'] or '?'} — a {i['trade_symbol']} trade ({i['trade_status']}), joined to "
              f"row {i['from_key']} which prints {i['from_symbol']} ({i['from_system']})",
              f"     the id {i['sent_id']!r} holds: " + " | ".join(i["rows_of_the_id"]),
              f"     still stored for the trade's own instrument under that id: door posts {s['door_posts_for_the_trades_instrument']} "
              f"of {s['door_posts_for_the_id']} · decision rows {s['decision_rows_for_the_trades_instrument']} of {s['decision_rows_for_the_id']}",
              (f"     PLAN: RE-POINT to row {i['to_key']}" if i["action"] == REPOINT else
               "     PLAN: UNLINK — no row of the trade's instrument exists under that id; the trade will stand with no "
               "signal until its own row exists (the bot's mapping is kept, so it joins by itself then)")]
    L.append(f"plan digest: {p['digest']}" if p["items"] else "nothing to do")
    return "\n".join(L)


def apply(db: Session, digest: str, actor: str) -> dict:
    """Do exactly the plan whose digest is given. Refuses (and changes nothing) if the plan made now is another one."""
    now = plan(db)
    if not now["items"]:
        return {"done": 0, "refused": "", "plan": now}
    if digest != now["digest"]:
        return {"done": 0, "plan": now,
                "refused": f"the rows have changed since that plan was read (digest now {now['digest']}, given {digest}) — nothing was changed"}
    from app.services.audit import audit

    done = 0
    for i in now["items"]:
        trade = db.get(Trade, i["trade_id"])
        if trade is None or trade.signal_id != i["from_row"]:
            continue
        what = (f"ticket {i['ticket'] or '(blank)'} is a {i['trade_symbol']} trade; this row prints {i['from_symbol']} — "
                f"the join was made on the shared id {i['sent_id']!r} before v5.257")
        payload = {"rule": RULE, "ticket": i["ticket"], "trade_symbol": i["trade_symbol"], "from": i["from_key"],
                   "to": i["to_key"], "actor": actor}
        if i["action"] == REPOINT:
            trade.signal_id = i["to_row"]
            db.add(SignalEvent(signal_id=i["from_row"], stage="attribution_moved", payload=payload,
                               detail=f"{what}; moved to its own instrument's row {i['to_key']} ({RULE}, by {actor})"))
            db.add(SignalEvent(signal_id=i["to_row"], stage="attributed", payload=payload,
                               detail=f"ticket {i['ticket'] or '(blank)'} moved here from row {i['from_key']}, which prints "
                                      f"{i['from_symbol']} ({RULE}, by {actor}; the key names the id, the row is the trade's own instrument)"))
        else:
            trade.signal_id = None
            db.add(SignalEvent(signal_id=i["from_row"], stage="attribution_removed", payload=payload,
                               detail=f"{what}; no row of {i['trade_symbol']} exists under that id, so the join is removed and the "
                                      f"trade stands with no signal ({RULE}, by {actor}; the mapping is kept)"))
        audit(db, "trade_link_repair", user_id=trade.user_id, actor=actor, commit=False,
              detail=f"{i['action']} ticket {i['ticket'] or '(blank)'} ({i['trade_symbol']}): from row {i['from_key']} "
                     f"({i['from_symbol']}) to {i['to_key'] or 'no signal'} — {RULE}")
        done += 1
    db.commit()
    return {"done": done, "refused": "", "plan": now, "after": plan(db)}
