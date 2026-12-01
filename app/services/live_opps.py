"""⚡ LIVE OPPORTUNITIES — the proximity layer over the Three-Lane page
(v5.82, explicit user work order 2026-09-22, rule `live-opps-v1`).

WHAT IT IS. A read model that says, for every tracked asset and each of
the three independent sources, whether a CURRENTLY VALID setup has come
close enough to the market that a person should go and look at MT5:

    ⚡ AT ZONE     ≤ 0.25 ATR    check immediately
    🟢 NEAR        ≤ 1 ATR       check MT5 / prepare
    🟡 APPROACHING ≤ 3 ATR       watch
    🔴 FAR         > 3 ATR       nothing to do

These are PROXIMITY states, never a recommendation. They reuse the desk's
own `distance_note` (same thresholds, same arithmetic), so the Trade Desk
and this board can never disagree about a distance.

WHAT IT IS NOT. Not a vote, not a score across sources, not an executor.
🟦 PINE is the production plan (planner.build_plan verbatim), 🟩 BOT is
the paper engine (auto-v1 verbatim), 🟨 AI is the latest recorded
research round. Each keeps its own validity gates; this module only ASKS
each source "do you have a valid setup right now?" and measures how far
that setup's entry is from the last closed price. Nothing here edits a
level or a status, and nothing here reaches MT5.

LEVELS UPDATE OR DISAPPEAR. Every render is built from the newest
DecisionSnapshot: when a source stops producing the setup (expired,
structure changed, news HIGH, bias conflict, stale candles, price traded
through the level) the setup is not on the board — it is listed among
the invalidated ones WITH the reason, and never shown as live.

TELEGRAM. Only `reconcile` (called by the sweeper) writes state and sends.
A page render never sends, so a refresh can never duplicate an alert.
Transition rule, per setup key (symbol · source · order type · entry):
    APPROACHING → NEAR        alert
    NEAR → AT ZONE            alert
    AT ZONE → AT ZONE         nothing
    FAR → APPROACHING         nothing
    invalid → new valid setup new key, alert if it is already NEAR/AT ZONE
    a setup that was ALERTED and then dies → one INVALIDATED message
plus a cooldown: after an alert on a key, only an escalation (a higher
state than the one last alerted) rings again within ALERT_COOLDOWN_MIN,
so price oscillating across the NEAR boundary cannot spam.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.platform import LiveOppState
from app.models.user import utcnow
from app.services.market_time import aware
from app.services.notify import notify_user
from app.services.precision import px

log = logging.getLogger("brotherbot.live_opps")

RULE = "live-opps-v2"   # v5.83: MT5 exposure on every row and in every message; v5.84 adds the scalp watch beside it
SOURCE_LABEL = {"PINE": "🟦 PRODUCTION PLAN", "BOT": "🟩 PAPER", "AI": "🟨 RESEARCH",
                "SCALP": "⚡ SCALP LANE (paper)"}          # v5.84: the desk's scalp-v1 lane, scalp watch only
SOURCE_SHORT = {"PINE": "Pine PRODUCTION", "BOT": "Bot PAPER", "AI": "AI RESEARCH",
                "SCALP": "Desk scalp lane PAPER"}
STATE_RANK = {"FAR": 0, "APPROACHING": 1, "NEAR": 2, "AT ZONE": 3}
STATE_ICON = {"FAR": "🔴", "APPROACHING": "🟡", "NEAR": "🟢", "AT ZONE": "⚡"}
STATE_ACTION = {"FAR": "nothing to do", "APPROACHING": "watch",
                "NEAR": "check MT5 / prepare", "AT ZONE": "check immediately"}
LIVE_STATES = ("APPROACHING", "NEAR", "AT ZONE")   # shown on the board
ALERT_STATES = ("NEAR", "AT ZONE")                  # Telegram on entry
AI_MAX_AGE_H = 12          # the v4.78 rule: a research round older than the signal lifecycle is history
ALERT_COOLDOWN_MIN = 60    # same key + same state: at most one alert per hour
TRANSITIONS_KEPT = 40


# ------------------------------------------------------------ setups

def _through(order_type: str, last: float, entry: float) -> bool:
    """Has price traded past the level so a pending order there is no
    longer a valid pending setup? LIMIT: BUY below / SELL above the
    market; STOP: BUY above / SELL below."""
    ot = (order_type or "").upper()
    if "LIMIT" in ot:
        return last < entry if "BUY" in ot else last > entry
    if "STOP" in ot:
        return last > entry if "BUY" in ot else last < entry
    return False


def _distance(ds: dict, entry: float, order_type: str) -> dict:
    from app.services.desk import distance_note

    m = ds["market"]
    return distance_note(m.get("last_close"), entry, m.get("atr"), order_type)


def _base(ds: dict, source: str, order_type: str, entry, sl, tp1, tp2) -> dict:
    sym = ds["meta"]["symbol"]
    fr = ds["freshness"]["candles"]
    return {
        "symbol": sym, "source": source, "source_label": SOURCE_LABEL[source],
        "source_short": SOURCE_SHORT[source],
        "order_type": order_type,
        "direction": "BUY" if "BUY" in order_type else "SELL",
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
        "entry_txt": px(entry, sym), "sl_txt": px(sl, sym),
        "tp1_txt": px(tp1, sym), "tp2_txt": px(tp2, sym),
        "structure": ds["market"].get("structure") or "UNKNOWN",
        "news": ds["news"].get("risk") or "UNKNOWN",
        "snapshot": (ds.get("fingerprint") or "")[:8],
        "candle_ts": ds["market"].get("last_bar_ts"),
        "age_min": fr.get("age_min"), "market_data": fr.get("state"),
        "key": f"{sym}|{source}|{order_type}|{px(entry, sym)}",
    }


def _finish(setup: dict, ds: dict) -> tuple[dict | None, str | None]:
    """Measure the distance, refuse a traded-through level."""
    last = ds["market"].get("last_close")
    if last is not None and _through(setup["order_type"], last, setup["entry"]):
        return None, (f"price {px(last, setup['symbol'])} has traded through the "
                      f"{setup['order_type']} level {setup['entry_txt']} — a pending "
                      f"order there is no longer a valid pending setup")
    d = _distance(ds, setup["entry"], setup["order_type"])
    if d["state"] == "UNKNOWN":
        return None, "distance unknown (no price or ATR)"
    risk = abs(setup["entry"] - setup["sl"]) if setup["sl"] is not None else 0
    setup.update(state=d["state"], icon=STATE_ICON[d["state"]],
                 action=STATE_ACTION[d["state"]], rank=STATE_RANK[d["state"]],
                 atr_away=d["atr_away"], pct_away=d["pct_away"], side=d["side"],
                 rr1=(round(abs(setup["tp1"] - setup["entry"]) / risk, 2)
                      if risk and setup["tp1"] is not None else None))
    return setup, None


def pine_setup(ds: dict) -> tuple[dict | None, str | None]:
    """🟦 The production plan — planner.build_plan verbatim. READY is the
    planner's word (fresh candles, no HIGH news, ≤12h, no bias conflict);
    anything else is the planner's own reason, quoted, never restated."""
    d = ds["decision"]
    if d.get("status") != "READY" or not (d.get("entry") and d.get("sl") and d.get("tp1")):
        if d.get("status") in (None, "", "WAIT", "NO TRADE") and not d.get("reason"):
            return None, None            # no plan at all — not an invalidation, silence
        return None, f"{d.get('status') or 'WAIT'}: {d.get('reason') or 'no valid production plan'}"
    s = _base(ds, "PINE", (d.get("order_type") or "").upper(),
              d["entry"], d["sl"], d["tp1"], d.get("tp2"))
    s["lifecycle"] = d.get("lifecycle") or ""
    s["grade"] = d.get("grade")
    return _finish(s, ds)


def bot_setup(ds: dict) -> tuple[dict | None, str | None]:
    """🟩 The paper engine — autonomous_candidate verbatim (candles LIVE,
    news ≠ HIGH, levels present, structure HH/HL or LH/LL, no bias
    conflict, R:R ≥ 1). A WAIT carries the engine's own reason codes."""
    from app.services.autonomous import autonomous_candidate

    c = autonomous_candidate(ds)
    if c.get("decision") not in ("BUY", "SELL"):
        return None, "WAIT: " + ", ".join(c.get("reasons") or ["no candidate"])
    s = _base(ds, "BOT", c["order_type"], c["entry"], c["sl"], c["tp1"], c.get("tp2"))
    s["engine"] = c.get("engine")
    return _finish(s, ds)


def ai_setup(ds: dict, rec, now: datetime) -> tuple[dict | None, str | None]:
    """🟨 The latest recorded research round for the asset. Its levels are
    the AI's own and never refresh, so it stays valid only while: the
    round is ≤ AI_MAX_AGE_H old, the candles are LIVE, news is not HIGH,
    and the structure the round saw is still the structure now."""
    if rec is None:
        return None, None
    call = rec.ai_call or {}
    if call.get("decision") not in ("BUY", "SELL") or not (call.get("entry") and call.get("sl") and call.get("tp1")):
        return None, None
    age_h = (now - aware(rec.created_at)).total_seconds() / 3600 if rec.created_at else None
    if age_h is None or age_h > AI_MAX_AGE_H:
        return None, f"EXPIRED: research round {round(age_h or 0, 1)}h old (limit {AI_MAX_AGE_H}h)"
    if ds["freshness"]["candles"]["state"] != "LIVE":
        return None, "STALE: candles are not LIVE"
    if ds["news"].get("risk") == "HIGH":
        return None, "NEWS: high-impact window"
    seen = (rec.context or {}).get("structure")
    now_s = ds["market"].get("structure")
    if seen and now_s and seen != now_s:
        return None, f"structure changed since the round ({seen} → {now_s})"
    last = ds["market"].get("last_close")
    ot = call.get("order_type")
    if not ot or ("LIMIT" not in ot.upper() and "STOP" not in ot.upper()):
        if last is None:
            return None, "no price to name the order type"
        ot = (("BUY LIMIT" if call["entry"] < last else "BUY STOP") if call["decision"] == "BUY"
              else ("SELL LIMIT" if call["entry"] > last else "SELL STOP"))
    s = _base(ds, "AI", ot.upper(), call["entry"], call["sl"], call["tp1"], call.get("tp2"))
    s["round_age_h"] = round(age_h, 1)
    return _finish(s, ds)


# ------------------------------------------------------------ MT5 exposure (heartbeat truth)

HEARTBEAT_FRESH_MIN = 10   # the sweeper's own offline rule (600 s)
# v5.159 — the reporter re-posts EVERY open position and pending order every
# cycle (60 s) and each post stamps Trade.updated_at. A row untouched this
# long while its account's heartbeat is FRESH is therefore not in the
# broker's live set: a platform record, never exposure. Under a stale
# heartbeat nothing is proven and the old rule (UNKNOWN, still blocks) holds.
# GOLD read "exposure conflict" for six weeks on a pending MT5 had dropped
# on 2026-09-01 (ticket 1900808980) before this rule existed.
STALE_ROW_MIN = 15


def mt5_exposure(db: Session, symbols: list[str], now: datetime | None = None) -> dict:
    """What MT5 already holds in each symbol, PLATFORM-WIDE, from the
    reporter's heartbeat rows (Iron Rule 5: the ticket is the truth, and
    a stale heartbeat makes that truth UNKNOWN rather than "none").
    symbol → list of {account, status, direction, entry, lots, ticket,
    heartbeat_min, fresh}.

    v5.240 (audit RM-05) — this is the SWEEPER's read (the live board's
    reconcile, the session cards' gate, scripts.stale_live_rows). It
    carries every tenant's account names and lots, so it is never handed
    to a page a user opens: a page reads `user_exposure`."""
    return _exposure(db, symbols, now, None)


def user_exposure(db: Session, user_id: int | None, symbols: list[str],
                  now: datetime | None = None) -> dict:
    """v5.240 (audit RM-05) — the DISPLAY read: the same shape and the same
    rules as `mt5_exposure`, over the signed-in user's OWN accounts only,
    filtered in the query. `_heartbeat_min` is the freshest heartbeat of
    THEIR accounts, so another tenant's live reporter can no longer turn
    this user's UNKNOWN into "NONE". No user is no scope: nothing is read
    and the answer is UNKNOWN — it never falls back to the platform-wide
    read."""
    if user_id is None:
        return {**{s: [] for s in symbols}, "_heartbeat_min": None}
    return _exposure(db, symbols, now, user_id)


def _exposure(db: Session, symbols: list[str], now: datetime | None, user_id: int | None) -> dict:
    from app.models.trading import MT5Account, Trade

    now = now or utcnow()
    acc_q = db.query(MT5Account)
    if user_id is not None:
        acc_q = acc_q.filter(MT5Account.user_id == user_id)
    accounts = {a.id: a for a in acc_q.all()}
    out: dict = {s: [] for s in symbols}
    trade_q = db.query(Trade).filter(Trade.symbol.in_(symbols),
                                     Trade.status.in_(("open", "pending")))
    if user_id is not None:
        # the account is the unit of ownership: only tickets on this user's accounts
        trade_q = trade_q.filter(Trade.account_id.in_(list(accounts)))
    rows = trade_q.all()
    for t in rows:
        a = accounts.get(t.account_id)
        hb = (int((now - aware(a.last_heartbeat_at)).total_seconds() // 60)
              if a is not None and a.last_heartbeat_at else None)
        fresh_hb = hb is not None and hb <= HEARTBEAT_FRESH_MIN
        touched = t.updated_at or t.open_time
        touched_min = int((now - aware(touched)).total_seconds() // 60) if touched else None
        absent = bool(fresh_hb and (touched_min is None or touched_min > STALE_ROW_MIN))
        name = (a.account_name or a.login) if a is not None else "?"
        out.setdefault(t.symbol, []).append({
            "account": name,
            "status": t.status, "direction": t.direction, "entry": t.entry_price,
            "lots": t.lots, "ticket": t.ticket, "heartbeat_min": hb,
            "fresh": fresh_hb and not absent,
            # v5.159 — absent from the broker's live set: the account's reporter has
            # been posting (heartbeat fresh) and has not re-posted this ticket
            "absent": absent, "touched_min": touched_min,
            "why": (f"ticket {t.ticket} not re-posted by {name}'s reporter for "
                    f"{touched_min if touched_min is not None else '?'} min while its heartbeat is {hb} min old — "
                    f"the broker's live set no longer carries it; a platform record, not a position "
                    f"(scripts.stale_live_rows retires it, audited)" if absent else "")})
    # an account with no rows still tells us whether "none" is a fresh fact
    hbs = [max(0, int((now - aware(a.last_heartbeat_at)).total_seconds() // 60))
           for a in accounts.values() if a.last_heartbeat_at]
    out["_heartbeat_min"] = min(hbs) if hbs else None
    return out


def _annotate_mt5(s: dict, exposure: list, heartbeat_min) -> None:
    """Attach the MT5 state a person must know before placing another
    order. States: POSITION OPEN (same direction open) · PENDING EXISTS
    (same direction pending) · OPPOSITE (other direction held) · NONE ·
    UNKNOWN (no fresh heartbeat — absence is not a fact)."""
    sym, d = s["symbol"], s["direction"]
    # v5.96 — Iron Rule 5 on the exposure read: a row from a heartbeat older than the
    # fresh window is a RECORD, not a fact. It can never say POSITION OPEN; it says UNKNOWN
    # with its age, and still blocks (absence is not proven either).
    # v5.159 — a row the broker's live set no longer carries is ignored as
    # exposure and listed as a STALE RECORD; it never blocks
    absent_rows = [e for e in exposure if e.get("absent")]
    exposure = [e for e in exposure if not e.get("absent")]
    stale_rows = [e for e in exposure if not e.get("fresh")]
    exposure = [e for e in exposure if e.get("fresh")]
    same_open = [e for e in exposure if e["direction"] == d and e["status"] == "open"]
    same_pend = [e for e in exposure if e["direction"] == d and e["status"] == "pending"]
    opposite = [e for e in exposure if e["direction"] != d]

    def _line(e):
        return (f"{e['status'].upper()} {e['direction']} {px(e['entry'], sym)}"
                f"{' · ' + str(e['lots']) + ' lots' if e.get('lots') else ''} · {e['account']}"
                + ("" if e["fresh"] else f" · heartbeat {e['heartbeat_min'] if e['heartbeat_min'] is not None else '?'} min old"))

    if same_open:
        state, note = "POSITION OPEN", f"EXISTING {d} POSITION OPEN — existing entry {px(same_open[0]['entry'], sym)}"
    elif same_pend:
        state, note = "PENDING EXISTS", f"EXISTING {d} PENDING ORDER — existing entry {px(same_pend[0]['entry'], sym)}"
    elif opposite:
        e = opposite[0]
        state, note = "OPPOSITE", f"OPPOSITE {e['direction']} {e['status'].upper()} at {px(e['entry'], sym)}"
    elif stale_rows:
        oldest = max((e.get("heartbeat_min") or 0) for e in stale_rows)
        state, note = "UNKNOWN", (f"{len(stale_rows)} exposure record(s) in {sym} from a heartbeat {oldest} min old — "
                                  "a stale record is not a position; verify in MT5 before placing")
    elif heartbeat_min is None or heartbeat_min > HEARTBEAT_FRESH_MIN:
        state, note = "UNKNOWN", (f"no fresh MT5 heartbeat ({heartbeat_min if heartbeat_min is not None else 'never'} min) — "
                                  "absence of a ticket is not a fact")
    else:
        state, note = "NONE", f"no {d} exposure in {sym} (heartbeat {heartbeat_min} min old)"
    if absent_rows:
        note += (f" · {len(absent_rows)} stale platform record(s) ignored — not in the broker's live set "
                 f"(ticket {', '.join(str(e['ticket']) for e in absent_rows)})")
    s["mt5"] = {"state": state, "note": note,
                "rows": [_line(e) for e in exposure + stale_rows]
                + [f"STALE RECORD (ignored): {e['status'].upper()} {e['direction']} {px(e['entry'], sym)}"
                   f"{' · ' + str(e['lots']) + ' lots' if e.get('lots') else ''} · {e['account']} · {e['why']}"
                   for e in absent_rows],
                "existing_entry": (same_open or same_pend or [{}])[0].get("entry"),
                "stale_records": len(absent_rows)}


# ------------------------------------------------------------ board

def board(snapshots: dict, ai_recs: dict, now: datetime | None = None,
          exposure: dict | None = None) -> dict:
    """The live board from snapshots already built (ONE snapshot per asset,
    shared with every lane on the page). `ai_recs` maps symbol → latest
    DecisionRecord; `exposure` is mt5_exposure() (v5.83) so every row and
    every message carries what MT5 already holds. Pure: no DB, no side
    effects."""
    now = now or utcnow()
    exposure = exposure or {}
    setups, invalid, stale = [], [], []
    for sym, ds in snapshots.items():
        fr = ds["freshness"]["candles"]
        if fr.get("state") != "LIVE":
            stale.append({"symbol": sym, "state": fr.get("state"), "age_min": fr.get("age_min"),
                          "limit_min": fr.get("limit_min"), "detail": fr.get("detail")})
            continue
        for source, fn in (("PINE", lambda: pine_setup(ds)),
                           ("BOT", lambda: bot_setup(ds)),
                           ("AI", lambda: ai_setup(ds, ai_recs.get(sym), now))):
            s, why = fn()
            if s is not None:
                _annotate_mt5(s, exposure.get(sym) or [], exposure.get("_heartbeat_min"))
                setups.append(s)
            elif why:
                invalid.append({"symbol": sym, "source": source,
                                "source_label": SOURCE_LABEL[source], "why": why})
    live = sorted([s for s in setups if s["state"] in LIVE_STATES],
                  key=lambda s: (-s["rank"], s["atr_away"] or 0, s["symbol"]))
    far = [s for s in setups if s["state"] == "FAR"]
    return {"rule": RULE, "as_of": now, "count": len(live), "live": live, "far": far,
            "invalid": invalid, "stale": stale, "setups": setups,
            "thresholds": {"at_zone": 0.25, "near": 1.0, "approaching": 3.0},
            "symbols": list(snapshots)}


def latest_ai_records(db: Session, symbols: list[str]) -> dict:
    from app.models.trading import DecisionRecord

    out = {}
    for r in (db.query(DecisionRecord).filter(DecisionRecord.symbol.in_(symbols))
              .order_by(DecisionRecord.created_at.desc()).limit(60).all()):
        out.setdefault(r.symbol, r)
    return out


def build_board(db: Session, now: datetime | None = None, user_id: int | None = None,
                symbols: list[str] | None = None) -> dict:
    """Build the snapshots and the board — for the /live page and the
    sweeper. The Three-Lane page passes its own snapshots to `board`
    instead, so both draw from one build. `user_id` scopes BOTH the
    decision snapshot and (v5.240) the MT5 exposure to that user."""
    from app.routers.scanner_page import CORE_UNIVERSE
    from app.services.decision_snapshot import build_decision_snapshot

    from app.services.scalp_watch import rows as scalp_rows

    symbols = symbols or CORE_UNIVERSE
    snaps = {s: build_decision_snapshot(db, s, user_id=user_id) for s in symbols}
    # v5.240 (audit RM-05) — a page build (user_id given) reads that user's own
    # accounts; the sweeper's build (no user) keeps the platform-wide read its
    # reconcile and the session cards' gate have always used
    exposure = (user_exposure(db, user_id, symbols, now) if user_id is not None
                else mt5_exposure(db, symbols, now))
    b = board(snaps, latest_ai_records(db, symbols), now, exposure)
    b["_snapshots"] = snaps          # v5.86: the page builds its panels from the same build
    b["_exposure"] = exposure        # v5.87: and the same MT5 read
    # v5.84 — the GOLD/SILVER scalp watch reads the same snapshots; a desk
    # scalp-lane winner is appended to the setups so ONE reconcile alerts it
    try:
        b["scalp"] = scalp_rows(db, snaps, b["setups"], exposure, now)
    except Exception as exc:  # noqa: BLE001 — the watch never takes the board down
        log.exception("scalp watch failed")
        b["scalp"] = []
        b["scalp_fault"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    return b


# ------------------------------------------------------------ reconcile + telegram

def _fmt_alert(s: dict) -> tuple[str, str]:
    """v5.83 — the message knows the MT5 state. A same-direction position
    already open is a different message class (🟣 POSITION OPEN: no new
    order action unless separately verified), never a CHECK MT5."""
    mt5 = s.get("mt5") or {"state": "UNKNOWN", "note": "MT5 state not read", "rows": []}
    sym = s["symbol"]
    if mt5["state"] == "POSITION OPEN":
        title = "🟣 SIGNALMESH — POSITION OPEN"
        lines = [f"{sym} · {s['direction']}",
                 f"{s['source_label']} · {s['state']} ({s['atr_away']} ATR)",
                 f"Existing MT5 entry: {px(mt5['existing_entry'], sym)}",
                 f"{'Production' if s['source'] == 'PINE' else 'Paper/research'} setup: {s['entry_txt']}",
                 f"MT5: {mt5['note']}"]
        lines += [f"  {r}" for r in mt5["rows"]]
        lines += ["", "No new order action required unless separately verified.",
                  f"Snapshot: {s['snapshot']}"]
        return title, "\n".join(lines)
    if s["source"] == "SCALP":
        # v5.84 — the scalp watch message, Shyam's wording
        from app.services.scalp_watch import MT5_WORD

        title = f"⚡ SIGNALMESH — {sym} SCALP CHECK"
        lines = [f"{s['order_type']}",
                 f"Entry: {s['entry_txt']}", f"SL: {s['sl_txt']}",
                 f"TP: {s['tp1_txt']} / {s['tp2_txt']}",
                 f"Distance: {s['atr_away']} ATR", f"State: {s['state']}", "",
                 f"Combined context: {(s.get('combined') or {}).get('label', 'UNKNOWN')}",
                 f"Structure: {s.get('lane_structure') or s['structure']} ({s.get('lane_tf', '15m')}, {s.get('engine', 'scalp-v1')})",
                 f"Macro: {(s.get('combined') or {}).get('macro', 'UNKNOWN')} (effect {(s.get('combined') or {}).get('macro_effect', 'UNKNOWN')})",
                 f"News: {(s.get('combined') or {}).get('news', 'UNKNOWN')} (calendar risk {s['news']})",
                 f"War: {(s.get('combined') or {}).get('war', 'UNKNOWN')}",
                 f"DXY: {(s.get('combined') or {}).get('dxy', 'UNKNOWN')} · US10Y: {(s.get('combined') or {}).get('us10y', 'UNKNOWN')}",
                 f"Behaviour: {(s.get('combined') or {}).get('behaviour', 'UNKNOWN')} · model {(s.get('combined') or {}).get('model', 'none')} · evidence {(s.get('combined') or {}).get('evidence', 'INSUFFICIENT')} (n={(s.get('combined') or {}).get('evidence_n', 0)})",
                 f"Market state: {s.get('market_state') or 'UNKNOWN'}",
                 f"Scale: {(s.get('scalp_scale') or {}).get('why', '—')}", "",
                 f"MT5: {MT5_WORD.get(mt5['state'], mt5['state'])} — {mt5['note']}"]
        lines += [f"  {r}" for r in mt5["rows"]]
        lines += ["", "CHECK MT5 / VERIFY BEFORE PLACING.",
                  "Check Trade Desk before manually placing the order.",
                  "NOT AN AUTOMATIC ORDER. Paper lane, not a production signal. Context is not a signal.",
                  f"Snapshot: {s['snapshot']}"]
        return title, "\n".join(lines)
    title = "⚡ SIGNALMESH — CHECK MT5"
    lines = [f"{sym} · {s['order_type']} · {s['state']}",
             f"{s['source_label']}",
             f"Source: {s['source_short']}",
             f"State: {s['state']} ({s['action']})",
             f"Entry: {s['entry_txt']}", f"SL: {s['sl_txt']}",
             f"TP1: {s['tp1_txt']}", f"TP2: {s['tp2_txt']}",
             f"Distance: {s['atr_away']} ATR",
             f"Structure: {s['structure']}", f"News: {s['news']}",
             f"Snapshot: {s['snapshot']}", "",
             f"MT5: {mt5['note']}"]
    lines += [f"  {r}" for r in mt5["rows"]]
    if mt5["state"] in ("PENDING EXISTS", "OPPOSITE", "UNKNOWN"):
        lines.append("Verify before placing another order.")
    if s.get("scalp_scale"):
        lines.append(f"Scalp watch: {s['scalp_scale']['why']}")
    lines.append("")
    if s["source"] == "PINE":
        lines.append("Production plan — the only executable one. NOT an automatic order.")
    else:
        lines.append("Paper/research setup — NOT an automatic order and NOT a production signal.")
    lines.append("Check the live Trade Desk before placing anything manually in MT5.")
    return title, "\n".join(lines)


def _fmt_death(row: LiveOppState, reason: str) -> tuple[str, str]:
    title = "⚠️ SIGNALMESH — SETUP INVALIDATED"
    body = "\n".join([
        f"{row.symbol} · {row.order_type}",
        f"{SOURCE_LABEL.get(row.source, row.source)}",
        f"Entry {px(row.entry, row.symbol)}",
        f"Reason: {reason}",
        "No action — the previous opportunity is no longer valid."])
    return title, body


def _fan_out(db: Session, title: str, body: str) -> int:
    from app.models.user import User

    n = 0
    for u in db.query(User).filter_by(is_banned=False, is_suspended=False,
                                     approval_status="APPROVED").all():   # v5.223: approved accounts only
        notify_user(db, u.id, "live_opportunity", title, body,
                    telegram_event="live_opportunity", commit=False)
        n += 1
    return n


def _note(row: LiveOppState, now: datetime, frm: str, to: str, what: str) -> None:
    tr = list(row.transitions or [])
    tr.append({"ts": now.isoformat(), "from": frm, "to": to, "what": what})
    row.transitions = tr[-TRANSITIONS_KEPT:]


def reconcile(db: Session, b: dict, now: datetime | None = None) -> dict:
    """Apply the transition rule against the stored state. The ONLY writer
    of live_opp_states and the ONLY sender — called from the sweeper."""
    now = now or utcnow()
    out = {"new": 0, "alerts": 0, "deaths": 0, "death_alerts": 0, "seen": len(b["setups"])}
    seen_keys = set()
    for s in b["setups"]:
        seen_keys.add(s["key"])
        row = db.query(LiveOppState).filter_by(key=s["key"]).first()
        prev = row.state if (row is not None and row.alive) else None
        if row is None:
            row = LiveOppState(key=s["key"], symbol=s["symbol"], source=s["source"],
                               order_type=s["order_type"], entry=s["entry"], sl=s["sl"],
                               tp1=s["tp1"], tp2=s["tp2"], first_seen=now, transitions=[])
            db.add(row)
            out["new"] += 1
        elif not row.alive:
            # resurrection: a new life for an old key — the memory of the
            # earlier alert must not suppress the new one
            row.alive, row.first_seen = True, now
            row.last_alert_state, row.last_alert_at, row.death_alerted_at = "", None, None
            row.invalid_reason = ""
            out["new"] += 1
        row.alive, row.state, row.last_seen = True, s["state"], now
        row.sl, row.tp1, row.tp2, row.fingerprint = s["sl"], s["tp1"], s["tp2"], s["snapshot"]
        if prev != s["state"]:
            _note(row, now, prev or "—", s["state"], "proximity")
        # entered NEAR / AT ZONE from below (or appeared there)? one alert, cooled down
        entered = (s["state"] in ALERT_STATES
                   and (prev is None or STATE_RANK.get(prev, -1) < s["rank"]))
        # cooldown: after any alert on this key, only an ESCALATION (a
        # higher state than the one last alerted) may ring again within
        # the hour — price oscillating across NEAR cannot spam
        cooled = (row.last_alert_at is None
                  or s["rank"] > STATE_RANK.get(row.last_alert_state, -1)
                  or (now - aware(row.last_alert_at)) > timedelta(minutes=ALERT_COOLDOWN_MIN))
        if entered and cooled:
            title, body = _fmt_alert(s)
            _fan_out(db, title, body)
            row.last_alert_state, row.last_alert_at = s["state"], now
            _note(row, now, prev or "—", s["state"], "telegram")
            out["alerts"] += 1
    # deaths: every alive row the board no longer produces
    why_by = {(i["symbol"], i["source"]): i["why"] for i in b["invalid"]}
    stale_by = {st["symbol"]: st for st in b["stale"]}
    for row in db.query(LiveOppState).filter_by(alive=True).all():
        if row.key in seen_keys:
            continue
        flipped = next((s for s in b["setups"] if s["symbol"] == row.symbol and s["source"] == row.source
                        and s["entry"] == row.entry and s["order_type"] != row.order_type), None)
        if row.symbol in stale_by:
            reason = f"STALE — candles {stale_by[row.symbol]['state']}, no live opportunity"
        elif flipped is not None:
            # v5.85 — the same level lives on under a new order type: price crossed
            # the entry, so a pending order placed as the old type would have filled
            reason = (f"order type changed {row.order_type} → {flipped['order_type']}: price crossed the "
                      f"entry level, a pending {row.order_type} there would have filled — see the new row")
        else:
            reason = why_by.get((row.symbol, row.source)) or "the source no longer produces this setup (levels moved)"
        row.alive, row.invalid_reason, row.last_seen = False, reason[:240], now
        _note(row, now, row.state, "DEAD", reason[:120])
        out["deaths"] += 1
        if row.last_alert_state and row.death_alerted_at is None:
            title, body = _fmt_death(row, reason)
            _fan_out(db, title, body)
            row.death_alerted_at = now
            out["death_alerts"] += 1
    db.commit()
    return out


def sweep(db: Session) -> dict:
    """One sweeper pass: build the board from the newest snapshots and
    reconcile. Failures stay inside this stage."""
    try:
        b = build_board(db)
        r = reconcile(db, b)
        r["count"] = b["count"]
        return r
    except Exception as exc:  # noqa: BLE001 — a stage, never the sweeper down
        db.rollback()
        log.exception("live opportunities sweep failed")
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}


def history(db: Session, limit: int = 40) -> list[LiveOppState]:
    return (db.query(LiveOppState).order_by(LiveOppState.last_seen.desc()).limit(limit).all())
