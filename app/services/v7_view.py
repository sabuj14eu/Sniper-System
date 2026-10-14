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

from datetime import datetime, timedelta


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
    # v5.25.4 — BOT-SIDE FINDING (JOB3_ISOLATION_2026-09-04 §1): the
    # EquityGuard behind equity / peak_balance / day_pnl / week_pnl is fed
    # by ICMarketsClient.get_balance(), which returns 1000.0 on a bridge
    # 503 and the configured ACCOUNT_BALANCE when unreachable. So when the
    # bridge is not OK those numbers are FABRICATED, and the desk shows
    # them as UNKNOWN — never as money, never graded.
    bridge_down = (p.get("bridge_ok") is False) or (str(bridge or "").upper() == "DOWN")
    money_state = "UNKNOWN" if bridge_down else ("MEASURED" if equity is not None else "UNKNOWN")
    day_pnl, week_pnl, peak = p.get("day_pnl"), p.get("week_pnl"), p.get("peak_balance")
    if bridge_down:
        equity, day_pnl, week_pnl, peak = None, None, None, None
    # §3 — the bridge's own reason text beside the red light, so "mt5
    # disconnected" and a future "wrong account" can be told apart.
    bridge_msg = p.get("bridge_msg") or p.get("msg") or p.get("bridge_reason") or ""
    # §2 — account IDENTITY is a measurement only when the heartbeat
    # carries the login; until then it is a configured label, said so.
    login = p.get("account_login") or p.get("account")
    account = {"login": login, "trade_mode": p.get("trade_mode"),
               "state": "MEASURED" if login else "CONFIGURED LABEL — not measured",
               "note": ("heartbeat carries account_login" if login else
                        "the heartbeat names no account login; which MT5 "
                        "account this arm is on cannot be verified from here")}
    return {**blank, "payload": p, "at": ts, "age_s": age, "state": state,
            "paused": paused, "kill": kill, "equity": equity,
            "open_slots": slots,
            "bridge": bridge, "bridge_msg": bridge_msg, "bridge_down": bridge_down,
            "money_state": money_state, "peak_balance": peak, "account": account,
            "record": record, "day_pnl": day_pnl,
            "week_pnl": week_pnl,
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


# v7's own catch-all tags: the last rule of a status, matched by ".*"
GENERIC_GATES = {"GATE-EQUITY-GUARD", "GATE-SL-LIMITS", "GATE-SKIP", "GATE-AI-FILTER", "GATE-PAUSED", "UNKNOWN"}


def gate_label(e: DecisionEvent) -> str:
    """v7's own gate tag with its stage and, for an executor refusal, the
    HTTP code (v5.145: `gate`, `stage`, `executor_http` on the decision row
    from v7 daab31b); older rows fall back to the reason text."""
    p = e.raw_payload or {}
    gate = str(p.get("gate") or "").strip()
    if not gate:
        return (e.reason or e.status or "UNSTATED").strip()[:80]
    stage = str(p.get("stage") or "").strip()
    http = p.get("executor_http")
    label = gate
    if gate in GENERIC_GATES and e.reason:
        # v5.147 — v7's catch-all tags (a "blocked" that matched no rule
        # reads GATE-EQUITY-GUARD) say nothing about the cause; the reason's
        # first clause is shown beside the tag so the mismatch is visible:
        # 24 source-gate refusals wore GATE-EQUITY-GUARD on 2026-10-14.
        head = e.reason.split(":")[0].strip()[:40]
        if head and head.upper() not in gate:
            label += f" — {head}"
    if stage:
        label += f" · {stage}"
    if http not in (None, ""):
        label += f" (HTTP {http})"
    return label[:80]


def gate_distribution(db: Session) -> list[dict]:
    """Why v7 did NOT trade, counted. Gate names are v7's own words
    (GATE-SLOT, GATE-NEWS, GATE-EV, GATE-AI-FILTER, GATE-RR …). Counts
    only — a frequent gate is not thereby a wrong gate; that question
    needs outcomes, which live on the evidence pages."""
    out: dict[str, dict] = {}
    for e in _events(db):
        if e.status in ("accepted", "executed"):
            continue
        key = gate_label(e)
        row = out.setdefault(key, {"gate": key, "n": 0, "syms": set()})
        row["n"] += 1
        row["syms"].add(e.symbol)
    return sorted(({"gate": r["gate"], "n": r["n"],
                    "symbols": ", ".join(sorted(r["syms"])[:6])}
                   for r in out.values()), key=lambda r: -r["n"])


TRADE_STALE_AFTER_H = 24      # v5.149 — a live row no reporter has touched for a day is STALE, said so


def symbol_view(db: Session, symbol: str, user_id: int | None = None, v7_flat_login: str | None = None) -> dict:
    """Everything v7 said about ONE market, plus the broker's own truth.

    v5.149 — `v7_flat_login`: when v7's heartbeat reconciliation says its
    account is FLAT (bridge listed zero positions), every live row on that
    login is CONTRADICTED by the bridge and said so; a row no reporter has
    written for TRADE_STALE_AFTER_H is STALE. The rows are never edited:
    the platform has no broker record of their close, so it says what it
    knows (two witnesses disagree) and invents nothing."""
    evs = _events(db, symbol)
    sig = (db.query(Signal)
           .filter(Signal.system == "v7", Signal.symbol == symbol)
           .order_by(Signal.created_at.desc()).first())
    live = []
    live_login: dict[int, str] = {}
    if user_id is not None:
        live = (db.query(Trade)
                .filter(Trade.user_id == user_id, Trade.symbol == symbol,
                        Trade.status.in_(("open", "pending"))).all())
        # v5.148 — "broker truth" names WHOSE broker: the reporter's account
        # login per row, so a position on the v18 executor's account (or a
        # stale reporter row) is never read as v7's
        from app.models.trading import MT5Account

        ids = {t.account_id for t in live if t.account_id}
        acct_hb: dict[int, datetime | None] = {}
        if ids:
            for a in db.query(MT5Account).filter(MT5Account.id.in_(ids)).all():
                live_login[a.id] = str(a.login or "")
                acct_hb[a.id] = a.last_heartbeat_at
    now = utcnow()
    live_flags: dict[int, list[str]] = {}
    for t in live:
        flags = []
        login = live_login.get(t.account_id or -1, "")
        wrote = t.updated_at or t.open_time
        age_h = round((now - aware(wrote)).total_seconds() / 3600, 1) if wrote else None
        if v7_flat_login and login and login == str(v7_flat_login):
            flags.append(f"CONTRADICTED by v7: its bridge lists no position on {login} (reconciliation FLAT)")
        if age_h is not None and age_h > TRADE_STALE_AFTER_H:
            flags.append(f"STALE: last reporter write {age_h:.0f}h ago")
        hb = acct_hb.get(t.account_id or -1)
        if hb is not None:
            hb_age = round((now - aware(hb)).total_seconds() / 3600, 1)
            if hb_age > TRADE_STALE_AFTER_H:
                flags.append(f"account's reporter silent {hb_age:.0f}h")
        live_flags[t.id] = flags

    last = evs[0] if evs else None
    lp = (last.raw_payload or {}) if last is not None else {}
    return {
        "symbol": symbol, "market": market_status(symbol),
        # v5.145 — v7's own gate / stage / executor HTTP code, verbatim
        "last_gate": str(lp.get("gate") or ""), "last_stage": str(lp.get("stage") or ""),
        "last_executor_http": lp.get("executor_http"),
        "last_bot_status": str(lp.get("status") or ""),
        "stance": ("UNKNOWN" if last is None else
                   "TRADE" if last.status in ("accepted", "executed") else "NO TRADE"),
        "last_event": last,
        "last_age_min": (int((utcnow() - aware(last.created_at)).total_seconds() // 60)
                         if last else None),
        "events": evs[:8], "signal": sig,
        "pine_system": sig.pine_system if sig else "",
        "live_orders": live, "n_events": len(evs),
        "live_logins": {t.id: live_login.get(t.account_id or -1, "") for t in live},
        "live_flags": live_flags,
        "note": ("" if evs else
                 f"v7 has posted nothing about this market in {LOOKBACK_H}h — "
                 f"UNKNOWN, not 'no setup'"),
    }


# v4.16 — v7's own reconciliation labels. This table is for COLOUR ONLY:
# the label is decided bot-side and rendered verbatim. Nothing here judges
# a position, and an unrecognised label still renders (with its own words).
RECON_TONE = {
    "CONSISTENT": "ok", "FLAT": "ok", "EXPLAINED_BY_HISTORY": "ok",
    "NOT_PLACED_BY_V7": "info", "MIXED_OWNERSHIP": "info",
    "PROVENANCE_UNKNOWN": "warn", "DIRECTION_MISMATCH": "warn",
    "ORPHAN": "bad", "GHOST": "bad",
}


def reconciliation(st: dict) -> dict:
    """v7's account reconciliation, carried inside the heartbeat (v4.16).

    v7 compares what IT believes it holds against what the broker actually
    shows and labels each market itself. The platform renders those labels;
    it does not compute ownership, and it never decides that a position is
    fine. **An absent key is UNKNOWN — never 'all clear'** (the bot box
    asked for this explicitly, and it is the Freshness Law anyway: missing
    evidence of a problem is not evidence of no problem)."""
    rows = (st.get("payload") or {}).get("reconciliation")
    if not isinstance(rows, list):
        return {"state": "UNKNOWN", "rows": [], "counts": {},
                "note": "v7 has not sent a reconciliation in its latest "
                        "heartbeat — the account's consistency is UNKNOWN, "
                        "which is NOT the same as all clear."}
    if not rows:
        # v5.148 — ABSENT is unknown; EMPTY is flat. An empty list with the
        # bridge OK means the bridge listed zero positions and v7 tracks
        # zero: the account is measured flat (bot side, v7 c134223). An empty
        # list while the bridge is down is not a measurement.
        login = ((st.get("account") or {}).get("login")) or "v7's account"
        if st.get("bridge_down"):
            return {"state": "UNKNOWN", "rows": [], "counts": {}, "attention": 0,
                    "note": (f"v7 sent an empty reconciliation while its bridge is DOWN — the bridge listed "
                             f"nothing because it could not list; {login} is UNKNOWN, not flat")}
        return {"state": "FLAT", "rows": [], "counts": {}, "attention": 0,
                "note": (f"{login} is FLAT, MEASURED — the bridge listed zero positions and v7 tracks zero; "
                         "any open position shown elsewhere on this page is on another account's reporter rows")}
    out, counts = [], {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        label = str(r.get("label") or "PROVENANCE_UNKNOWN")
        counts[label] = counts.get(label, 0) + 1
        out.append({"symbol": r.get("symbol") or "UNKNOWN", "label": label,
                    "tone": RECON_TONE.get(label, "warn"),
                    "why": r.get("why") or "", "stance": r.get("v7_stance"),
                    "gate": r.get("v7_gate"),
                    "positions": r.get("positions") or []})
    attention = [r for r in out if r["tone"] in ("warn", "bad")]
    return {"state": "OK" if out else "EMPTY", "rows": out, "counts": counts,
            "attention": len(attention),
            "note": ("v7's own labels, rendered verbatim — the platform does "
                     "not judge ownership or decide that a position is fine")}


def _setup_edge(p: dict) -> dict:
    """v7's SETUP EDGE block (v4.17) — conditional performance by setup
    family, computed entirely bot-side.

    Three rules the bot box set, all honoured here and none of them ours
    to soften:
      1. `verdict` and `provisional` render EXACTLY as given. The platform
         never upgrades a label — no promoting UNPROVEN to anything.
      2. `coverage_pct` is shown beside every family, because **low
         coverage means NOT MEASURED, not "no edge"**. A family whose
         rows cover 8% of trades has said almost nothing, and a reader
         who mistakes that for "no edge here" draws the exact wrong
         conclusion.
      3. `{"state": "UNAVAILABLE"}` is a real state and is shown as one —
         never as an empty table, which reads as "measured, found
         nothing"."""
    blk = p.get("setup_edge")
    if not isinstance(blk, dict):
        return {"state": "ABSENT",
                "note": "v7's evidence report carries no setup_edge block — "
                        "conditional edge is UNKNOWN, not absent"}
    declared = blk.get("state")
    if declared and str(declared).upper() != "OK":
        return {"state": str(declared).upper(), "families": [],
                "note": blk.get("note")
                or f"v7 reports setup edge {declared} — that is its state, "
                   f"not an empty result"}
    fams = [f for f in (blk.get("families") or []) if isinstance(f, dict)]
    return {"state": "OK", "min_n": blk.get("min_n"),
            "note": blk.get("note") or "", "families": fams,
            "caveat": "coverage is the share of trades these rows actually "
                      "describe — a low number means NOT MEASURED, never "
                      "'no edge here'"}


def evidence(db: Session) -> dict:
    """v7's nightly evidence report (kind='v7_evidence'), rendered AS SENT.

    Every verdict — GOOD GATE / COSTLY GATE / NEUTRAL / UNPROVEN, and
    STRONG / WEAK / NEUTRAL / UNPROVEN on the breakdowns — is computed
    bot-side against the VALIDATE half of a 70/30 time split and stays
    UNPROVEN under n=20. The bot box asked that we neither recompute nor
    re-threshold, and we don't: this function selects the newest row and
    hands its lists to the template untouched. Re-deriving a win rate here
    would produce a second, quietly different truth."""
    row = (db.query(BrainArtifact).filter(BrainArtifact.kind == "v7_evidence")
           .order_by(BrainArtifact.created_at.desc()).first())
    if row is None:
        return {"state": "NONE", "at": None, "age_h": None,
                "note": "v7 has not posted an evidence report yet — it is "
                        "written nightly, so a fresh install has none."}
    p = row.payload or {}
    ts = aware(row.generated_at or row.created_at)
    age_h = round((utcnow() - ts).total_seconds() / 3600, 1)
    return {"state": "OK", "at": ts, "age_h": age_h,
            "gates": p.get("gates") or [],
            "by_session": p.get("by_session") or [],
            "by_symbol": p.get("by_symbol") or [],
            "by_grade": p.get("by_grade") or [],
            "by_strategy": p.get("by_strategy") or [],
            "excursions": p.get("excursions") or {},
            "setup_edge": _setup_edge(p),
            "split": p.get("split") or "70/30 time split, VALIDATE half",
            "note": ("every verdict below was decided by v7 against the "
                     "VALIDATE half of its own 70/30 time split — displayed "
                     "as sent, never recomputed or re-thresholded here")}


def freshness_shadow_report(db: Session) -> dict:
    """v4.57 — the SHADOW evidence for the freshness gate (V7 autonomy
    plan, stage 2). The bot's `filters/freshness_gate.py` runs in shadow:
    it blocks nothing, but every decision it WOULD have blocked arrives
    tagged `freshness_shadow`. This counts those rows so the enforce
    decision is made from a page, not a grep. Counts only: a
    would-have-blocked row is not evidence the block was right — that
    needs the outcomes of the trades that went ahead anyway."""
    try:
        rows = (db.query(DecisionEvent)
                .filter(DecisionEvent.system == "v7",
                        DecisionEvent.reason.contains("freshness_shadow"))
                .order_by(DecisionEvent.created_at.desc()).all())
    except Exception as exc:                     # noqa: BLE001
        return {"state": "FAULT",
                "fault": f"could not read shadow rows: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}
    cutoff = utcnow() - timedelta(hours=LOOKBACK_H)
    recent = [r for r in rows if aware(r.created_at) >= cutoff]
    by_symbol: dict[str, int] = {}
    for r in rows:
        by_symbol[r.symbol] = by_symbol.get(r.symbol, 0) + 1
    n = len(rows)
    return {"state": "COLLECTING" if n else "NO ROWS YET",
            "total": n, "recent": len(recent), "lookback_h": LOOKBACK_H,
            "by_symbol": sorted(({"symbol": s, "n": c}
                                 for s, c in by_symbol.items()),
                                key=lambda x: -x["n"]),
            "latest": [{"symbol": r.symbol, "direction": r.direction,
                        "reason": (r.reason or "")[:160],
                        "at": aware(r.created_at)} for r in rows[:8]],
            "floor": 20,
            "verdict": ("ENFORCE DECISION POSSIBLE — read the reasons and "
                        "decide deliberately" if n >= 20 else
                        f"COLLECTING — {n} of 20 shadow rows before the "
                        f"enforce conversation even starts (n<20 is luck)"),
            "note": ("would-have-blocked counts from the bot's shadow "
                     "gate; the gate blocks nothing until a human sets "
                     "V7_FRESHNESS_GATE=enforce after reading this")}


def source_split(db: Session) -> dict:
    """v4.58 — v7 decisions and closed outcomes BY SOURCE, so "who is
    better — Pine's engines, the session caller, v7's own filters" is a
    page-read once the collection week produces outcomes.

    Attribution uses v7's OWN words only: the payload's `system` field,
    else the signal-id prefix (SS- = SMART_SCALP, SC- = session caller),
    else UNSTATED — the platform invents no attribution. Outcomes are
    closed broker trades in ACCOUNT MONEY, not R: R-multiples live in
    v7's own journal, which is the other population. Counts only; no
    source is ranked until n>=20 closed per source, and even then two
    populations must agree before anything moves."""
    sigs = db.query(Signal).filter(Signal.system == "v7").all()
    # v5.115 — ROUTE IS THE FIRST CONFOUNDER (route-v1). Two doors into the
    # same account are two populations; a source read across them is a
    # pooled number. Route comes from v7's own decision rows (the traded
    # row's word wins over a refused copy's); a signal no row names is
    # UNKNOWN, never pine.
    from app.services import routes as R

    route_by_sid: dict[str, str] = {}
    for e in (db.query(DecisionEvent.signal_ref, DecisionEvent.status, DecisionEvent.raw_payload)
              .filter(DecisionEvent.system == "v7").all()):
        r = R.route_of(e.raw_payload)
        for sp in R.spellings(e.signal_ref):
            if e.status in R.TRADED or sp not in route_by_sid:
                route_by_sid[sp] = r

    def route_of_sig(sig: Signal) -> str:
        return next((route_by_sid[sp] for sp in R.spellings(sig.signal_id) if sp in route_by_sid),
                    R.UNKNOWN)

    def source_of(sig: Signal) -> str:
        rp = sig.raw_payload or {}
        s = str(rp.get("system") or rp.get("pine_system") or "").strip()
        if s:
            return s.upper()[:24]
        sid = (sig.signal_id or "")
        if sid.startswith(("SS-", "v7-SS-")):
            return "SMART_SCALP (from id)"
        if sid.startswith(("SC-", "v7-SC-")):
            return "SESSION_CALLER (from id)"
        return "UNSTATED"

    src_by_sig_id = {s.id: (route_of_sig(s), source_of(s)) for s in sigs}
    groups: dict[tuple, dict] = {}
    for s in sigs:
        g = groups.setdefault(src_by_sig_id[s.id], {
            "signals": 0, "status": {}, "closed": 0, "wins": 0,
            "losses": 0, "net_profit": 0.0})
        g["signals"] += 1
        st = (s.status or "?")
        g["status"][st] = g["status"].get(st, 0) + 1
    if src_by_sig_id:
        closed = (db.query(Trade)
                  .filter(Trade.signal_id.in_(list(src_by_sig_id)),
                          Trade.status == "closed").all())
        for t in closed:
            g = groups[src_by_sig_id[t.signal_id]]
            g["closed"] += 1
            net = (t.profit or 0.0) + (t.commission or 0.0) + (t.swap or 0.0)
            g["net_profit"] = round(g["net_profit"] + net, 2)
            if net > 0:
                g["wins"] += 1
            elif net < 0:
                g["losses"] += 1
    rows = [{"route": k[0], "source": k[1], **v,
             "verdict": ("" if v["closed"] >= 20 else
                         f"n={v['closed']} closed — under the floor, "
                         f"comparison decides nothing")}
            for k, v in groups.items()]
    order = {r: i for i, r in enumerate(R.ROUTES)}
    rows.sort(key=lambda r: (order.get(r["route"], 9), r["route"], -r["signals"]))
    return {"rows": rows, "n_signals": len(sigs),
            "note": ("cut by ROUTE first (route-v1: a signal no v7 decision row "
                     "names is UNKNOWN, never pine), then by source — v7's own "
                     "words (payload `system`, else the id prefix); outcomes are "
                     "closed broker trades in account money, not R — v7's journal "
                     "is the other population and both must agree before any "
                     "source is trusted or retired; cells are never pooled across routes")}


def _routes_board(db: Session) -> dict:
    try:
        from app.services import routes as R

        return R.board(db)
    except Exception as exc:                     # noqa: BLE001
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}


def desk(db: Session, user_id: int | None = None) -> dict:
    syms = symbols(db)
    st = status(db)
    rc = reconciliation(st)
    flat_login = (st.get("account") or {}).get("login") if rc.get("state") == "FLAT" else None
    return {"status": st, "symbols": syms,
            "cards": [symbol_view(db, s, user_id, v7_flat_login=flat_login) for s in syms],
            "gates": gate_distribution(db)[:12], "lookback_h": LOOKBACK_H,
            "heartbeat_s": HEARTBEAT_EVERY_S,
            "recon": rc, "evidence": evidence(db),
            # v4.57 — stage-2 shadow evidence, so enforce is a page-read
            "freshness_shadow": freshness_shadow_report(db),
            # v4.58 — decisions/outcomes by source (Pine engine, session
            # caller, unstated), so "who is better" is a page-read once
            # the collection week produces closed outcomes
            "sources": source_split(db),
            # v5.115 — three doors, three populations (route-v1): the gate from
            # the heartbeat, n per route cell, the ROUTE B join as a number,
            # the shadow counter. FAULT-not-raise: a reader error is a row.
            "routes": _routes_board(db),
            "note": "Every value on this page was emitted by v7. The platform "
                    "computes nothing here and can send nothing back."}

