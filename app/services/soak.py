"""⏳ THE 7-DAY SHADOW SOAK — evidence board (v5.30).

WHY THIS EXISTS. Shyam's order at the end of the platform work: stop
development, run a 7-day shadow/demo soak, and collect evidence on
seven questions before anyone talks about real money —

  1. brain ↔ executor signal agreement
  2. account identity / envelope correctness
  3. rejects and incidents
  4. duplicate / idempotency behaviour
  5. stop / modify behaviour
  6. freshness / data integrity
  7. unexplained decision or execution mismatches

— and then have a HUMAN read it. "The 7 days are evidence, not an
automatic approval." This board is that evidence, measured from rows
the platform already stores (the mirror, the trade heartbeats, the
watchers, the journals). It computes NO verdict about real money and
has no button that could: the strongest thing it says is which
dimensions are CLEAN and which carry findings, with every finding
listed so the review has something to read instead of a colour.

THE VOCABULARY (one word, one fact — the v5.16 law):
  CLEAN            measured, nothing found
  FINDING          measured, something to explain — listed by name
  CANNOT SEPARATE  measured, and the stored rows cannot tell two
                   explanations apart (an approved limit with no fill is
                   a miss OR a limit price never reached; only a broker
                   fact separates them)
  UNKNOWN          nothing to measure yet (no rows in the window)
  NOT MEASURED     the platform has no source for this — said, not hidden

STARTING THE SOAK IS A LOGGED HUMAN ACTION (`start_soak`): it writes
the start to `system_settings` and a row to `audit_log` with the actor.
Before that the board shows the trailing 7 days and says so. Snapshots
(`record_snapshot`) append the whole board to `audit_log` so the
evidence outlives the page.

NOT A GATE. Nothing here approves, rejects, colours or routes anything.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.platform import EngineeringCheck, Incident, SoakSnapshot, SystemSetting
from app.models.trading import (DecisionEvent, DeskMessage, MT5Account, Signal,
                                SignalEvent, Trade)
from app.models.user import AuditLog, utcnow

import logging

log = logging.getLogger("brotherbot.soak")

RULE = "soak-v1"
SOAK_DAYS = 7
CLEAN, FINDING, CANNOT_SEPARATE, UNKNOWN, NOT_MEASURED = (
    "CLEAN", "FINDING", "CANNOT SEPARATE", "UNKNOWN", "NOT MEASURED")
# v5.36 — the executor's own word that it filled, with no broker-side
# row to confirm it. One witness is not two (the two-witness law), and it
# is not CANNOT SEPARATE either: the executor's ticket separates "miss"
# from "unreached limit" perfectly well. It is its own fact.
# v5.160 — the v18 account (52901228) HAS its own reporter since
# 2026-10-14 01:32Z (NSSM BrotherBotReporterV18, log service_err_v18.log;
# bot side, 18 Oct). A missing broker row is therefore a finding on that
# ticket, never "no reporter runs there" — the 2 Sep wording was stale.
ONE_WITNESS = "ONE WITNESS"
KEY_START, KEY_BY = "soak_started_at", "soak_started_by"
APPROVED = ("approved", "executed")
REJECTED = ("rejected", "blocked", "filtered", "skipped", "paused", "cancelled", "ignored")
PRICE_TOL = 1e-6


def _aware(ts):
    return ts if ts is None or ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _setting(db: Session, key: str) -> str:
    row = db.query(SystemSetting).filter_by(key=key).first()
    return (row.value or "") if row else ""


def _set(db: Session, key: str, value: str) -> None:
    row = db.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        row = SystemSetting(key=key)
        db.add(row)
    row.value = value


# ── the clock ─────────────────────────────────────────────────────────

def soak_window(db: Session, now: datetime | None = None) -> dict:
    """NOT_STARTED / RUNNING / COMPLETE, with the window every dimension
    measures over. Before the start the trailing 7 days are shown, and
    the state says so — a preview is not a soak."""
    now = now or utcnow()
    raw = _setting(db, KEY_START)
    by = _setting(db, KEY_BY)
    base = {"rule": RULE, "days": SOAK_DAYS, "now": now, "started_by": by}
    if not raw:
        return {**base, "state": "NOT_STARTED", "started_at": None, "day": None,
                "ends_at": None, "since": now - timedelta(days=SOAK_DAYS), "until": now,
                "note": ("the soak has not been started — showing the TRAILING "
                         f"{SOAK_DAYS} days as a preview; press Start to open "
                         "the window and log who did")}
    try:
        started = _aware(datetime.fromisoformat(raw))
    except ValueError:
        return {**base, "state": "NOT_STARTED", "started_at": None, "day": None,
                "ends_at": None, "since": now - timedelta(days=SOAK_DAYS), "until": now,
                "note": f"soak_started_at is unreadable ({raw!r}) — treated as not started"}
    ends = started + timedelta(days=SOAK_DAYS)
    elapsed_h = max(0.0, (now - started).total_seconds() / 3600)
    day = min(SOAK_DAYS, int(elapsed_h // 24) + 1)
    complete = now >= ends
    return {**base, "state": "COMPLETE" if complete else "RUNNING",
            "started_at": started, "ends_at": ends, "day": day,
            "elapsed_h": round(elapsed_h, 1),
            "since": started, "until": min(now, ends),
            "note": (f"day {day} of {SOAK_DAYS} · started {started.strftime('%d %b %H:%M')} UTC"
                     f" by {by or 'unknown'} · ends {ends.strftime('%d %b %H:%M')} UTC"
                     + (" · WINDOW COMPLETE — the review is human" if complete else ""))}


def start_soak(db: Session, actor: str, now: datetime | None = None) -> dict:
    """An explicit human action, logged with its actor. Restarting is
    allowed and is ALSO logged, with the previous start kept in the
    audit row — a soak restarted quietly would be a soak nobody ran."""
    now = now or utcnow()
    prev = _setting(db, KEY_START)
    _set(db, KEY_START, now.isoformat())
    _set(db, KEY_BY, actor[:64])
    db.add(AuditLog(actor=actor[:64], action="soak_restarted" if prev else "soak_started",
                    detail=(f"7-day shadow soak window opened at {now.isoformat()}"
                            + (f" — replaces the start at {prev}" if prev else ""))))
    db.commit()
    return soak_window(db, now)


# ── dimensions ───────────────────────────────────────────────────────

def _dim(key, title, question, source, state, n, findings, detail, note=""):
    return {"key": key, "title": title, "question": question, "source": source,
            "state": state, "n": n, "findings": findings, "detail": detail,
            "note": note}


def _is_backfill(sig) -> bool:
    return bool((sig.raw_payload or {}).get("backfill"))


def _signals(db, w):
    """Approved decisions HEARD in the window. A backfilled row (the bot
    side's reconstruction of the five lost journal days, `backfill: true`)
    is heard now but was decided then: it is counted apart, never as a
    fresh approval — see dim_agreement's detail line."""
    rows = (db.query(Signal)
            .filter(Signal.created_at >= w["since"], Signal.created_at <= w["until"],
                    Signal.status.in_(APPROVED)).all())
    return [r for r in rows if not _is_backfill(r)]


def _backfilled(db, w):
    rows = (db.query(Signal)
            .filter(Signal.created_at >= w["since"], Signal.created_at <= w["until"],
                    Signal.status.in_(APPROVED)).all())
    return [r for r in rows if _is_backfill(r)]


def _trades(db, w):
    return (db.query(Trade)
            .filter(Trade.open_time >= w["since"], Trade.open_time <= w["until"]).all())


def _executions(db, w):
    return (db.query(SignalEvent)
            .filter(SignalEvent.stage == "mt5_execution",
                    SignalEvent.created_at >= w["since"],
                    SignalEvent.created_at <= w["until"]).all())


ATTRIBUTION_OWE = ("no broker row in the window is attributed to a decision. The join "
                   "is attribution-v1 (v5.34): v7 rows by the MT5 position comment ↔ "
                   "v7_heartbeat.open_slots.<slot>.comment/signal_id, v18 rows by "
                   "(executor_account, ticket) from the brain's decision mirror. It needs "
                   "reporter 1.8.0 on the Windows box (sends the comment), v7 66bc480 and "
                   "brain b86c0ba deployed (send the mapping). Until those three are live, "
                   "agreement, envelope and stop comparisons CANNOT BE MEASURED here — "
                   "said, not hidden")


def attribution(db: Session, w: dict) -> dict:
    """The fact the join-based dimensions stand on: how many broker rows
    in the window carry a signal_id at all. Zero of many is a structural
    absence, not seven separate findings."""
    trades = _trades(db, w)
    attributed = [t for t in trades if t.signal_id]
    with_comment = sum(1 for t in trades if getattr(t, "comment", ""))
    return {"trades": len(trades), "attributed": len(attributed),
            "with_comment": with_comment,
            "absent": bool(trades) and not attributed}


_ASK = object()


def _executor_word(db: Session, sig, newest=_ASK) -> dict:
    """What the brain's mirror says the EXECUTOR did with this decision
    (since 6 Sep: `ticket`, `executor_account`; since 11 Sep:
    `executor_status`, `executor_reason`). Read from the signal row's own
    payload first, then the newest decision row for the same id. Empty
    values stay empty — nothing here is inferred."""
    out = {"ticket": "", "account": "", "status": "", "reason": "",
           "outcome": "", "pnl_net": "", "exit_reason": "", "closed_at": "",
           # v5.42 — the executor's PLACED levels and the close receipt
           # (append-only fields, live on the mirror since 15 Sep 19:17Z)
           "exec_sl": "", "exec_tp": "", "close_price": "", "deal_ticket": ""}
    sources = [sig.raw_payload or {}]
    # v5.258 — `newest` is the newest decision row's payload for this id when the caller already read it for many
    # signals at once (the hit check: 8,000 single reads were over half its time); None = that id has no decision
    # row. Left out, the row is read here exactly as before.
    if newest is _ASK:
        ev = (db.query(DecisionEvent).filter(DecisionEvent.signal_ref == sig.signal_id)
              .order_by(DecisionEvent.id.desc()).first())
        newest = None if ev is None else (ev.raw_payload or {})
    if newest is not None:
        sources.append(newest or {})
    for p in sources:
        for key, field in (("ticket", "ticket"), ("executor_account", "account"),
                           ("executor_status", "status"), ("executor_reason", "reason"),
                           ("outcome", "outcome"), ("pnl_net", "pnl_net"),
                           ("exit_reason", "exit_reason"), ("closed_at", "closed_at"),
                           ("exec_sl", "exec_sl"), ("exec_tp", "exec_tp"),
                           ("close_price", "close_price"), ("deal_ticket", "deal_ticket")):
            if not out[field] and p.get(key) not in (None, "", False):
                out[field] = str(p.get(key))[:120]
    return out


_REFUSAL_WORDS = ("reject", "refus", "block", "skip", "cancel", "fail", "error")


def dim_agreement(db: Session, w: dict) -> dict:
    """1. Did what the brain decided become what the executor did?"""
    sigs = _signals(db, w)
    trades = _trades(db, w)
    attr = attribution(db, w)
    back = _backfilled(db, w)
    back_note = (f" · {len(back)} backfilled decision(s) heard in the window but decided "
                 f"earlier (reconstruction, `backfill: true`) — counted apart, never as "
                 f"fresh approvals" if back else "")
    if attr["absent"]:
        # One structural fact, named once — never N orphan findings that
        # are really the same absence wearing N tickets.
        return _dim("agreement", "1 · brain ↔ executor agreement",
                    "did every approved decision become exactly one broker action, and every "
                    "broker action come from a decision?",
                    "signals (mirror) · trades (heartbeat) · signal_events.mt5_execution",
                    NOT_MEASURED, len(sigs),
                    [{"kind": "attribution_absent", "ref": f"{attr['trades']} broker rows",
                      "detail": ATTRIBUTION_OWE, "explained": False}],
                    f"{len(sigs)} approved/executed decisions in window · {attr['trades']} broker "
                    f"rows, 0 attributed · {attr['with_comment']} carry a position comment "
                    f"(reporter 1.8.0 {'live' if attr['with_comment'] else 'not yet seen'}) — "
                    f"the join this dimension needs does not exist yet" + back_note,
                    "a bot-side owe, recorded in OPEN_ITEMS; the platform cannot attribute a "
                    "broker row to a decision by guessing symbol and direction")
    by_sig = {}
    for t in trades:
        if t.signal_id:
            by_sig.setdefault(t.signal_id, []).append(t)
    fails = [e for e in _executions(db, w) if (e.payload or {}).get("ok") is False]
    findings = []
    filled, no_fill, attested, refused = 0, [], [], []
    for s in sigs:
        if s.id in by_sig:
            filled += 1
            continue
        word = _executor_word(db, s)
        if word["ticket"]:
            attested.append((s, word))
        elif word["status"] and any(x in word["status"].lower() for x in _REFUSAL_WORDS):
            refused.append((s, word))
        else:
            no_fill.append(s)
    for s, word in attested:
        # v5.74 — record #9 disagreed with itself: dimension 1 said "no
        # broker row" for a ticket dimension 5 listed twice. The broker row
        # EXISTS and is joined to ANOTHER decision: the executor answered a
        # second approval with an existing position's ticket. One position,
        # two decisions — named for what it is, never as an absent row.
        owner = (db.query(Trade).filter(Trade.ticket == str(word["ticket"]),
                                        Trade.signal_id.isnot(None)).first())
        if owner is not None and owner.signal_id != s.id:
            other = db.get(Signal, owner.signal_id)
            findings.append({"kind": "ticket_shared",
                             "ref": f"{s.signal_id} {s.symbol} {s.direction}",
                             "detail": (f"the executor answered this approval with ticket {word['ticket']}, "
                                        f"which the broker row joins to "
                                        f"{other.signal_id if other else f'signal row {owner.signal_id}'} "
                                        f"(opened {owner.open_time:%d %b %H:%M} UTC) — one position, two "
                                        f"decisions; the second placed nothing new. Bot side: the executor's "
                                        f"reply must say EXISTING, not submitted"),
                             "explained": False})
            continue
        findings.append({"kind": "executor_attested",
                         "ref": f"{s.signal_id} {s.symbol} {s.direction}",
                         "detail": (f"the executor attests a fill — ticket {word['ticket']}"
                                    + (f" on account …{word['account'][-4:]}" if word['account'] else "")
                                    + (f", status {word['status']}" if word['status'] else "")
                                    + (f"; outcome {word['outcome']}" if word['outcome'] else "")
                                    + (f", pnl_net {word['pnl_net']}" if word['pnl_net'] else "")
                                    + (f", exit {word['exit_reason']}" if word['exit_reason'] else "")
                                    + (f", closed_at {word['closed_at']} (as sent — clock unverified)"
                                       if word['closed_at'] else "")
                                    + " — and no broker-side row exists for this ticket. The "
                                      "account's reporter (BrotherBotReporterV18 on 52901228, "
                                      "since 2026-10-14 01:32Z) posts every position, pending and "
                                      "closed deal each cycle, so a fill it never posted is a "
                                      "finding on this ticket (wrong account, wrong magic, or the "
                                      "reporter was down then). One witness, not two"),
                         "explained": None})
    for s, word in refused:
        findings.append({"kind": "executor_refused",
                         "ref": f"{s.signal_id} {s.symbol} {s.direction}",
                         "detail": f"the council approved and the executor {word['status']}"
                                   + (f": {word['reason']}" if word['reason'] else
                                      " — no reason text; the mirror names the agent that refused"),
                         "explained": True})
    for e in fails:
        findings.append({"kind": "execution_failed", "ref": f"signal row {e.signal_id}",
                         "detail": e.detail[:200], "explained": False})
    orphans = [t for t in trades if not t.signal_id]
    for t in orphans:
        findings.append({"kind": "unattributed_trade",
                         "ref": f"ticket {t.ticket or t.id} {t.symbol} {t.direction}",
                         "detail": "a broker position with no signal attribution — "
                                   "manual, or an execution the mirror never explained; "
                                   "the platform cannot tell which (ORPHAN, named)",
                         "explained": False})
    if fails or orphans:
        state = FINDING
    elif no_fill:
        state = CANNOT_SEPARATE
    elif attested:
        state = ONE_WITNESS
    elif sigs:
        state = CLEAN
    else:
        state = UNKNOWN
    detail = (f"{len(sigs)} approved/executed decisions in window · {filled} with a broker "
              f"row · {len(attested)} executor-attested with no broker row · {len(refused)} "
              f"executor-refused · {len(no_fill)} with no executor word at all · {len(fails)} "
              f"execution failures reported · {len(orphans)} broker rows with no signal" + back_note)
    note = ("an approved decision with NO executor word and no broker row is EITHER a missed "
            "execution OR a limit price never reached — stored rows cannot separate them"
            if no_fill else
            "the executor's word is one witness; a broker-side row is the second, and the "
            "v18 account's reporter posted none for these — ONE WITNESS is said, never rounded up to CLEAN"
            if attested else "")
    return _dim("agreement", "1 · brain ↔ executor agreement",
                "did every approved decision become exactly one broker action, and every "
                "broker action come from a decision?",
                "signals (mirror) · trades (heartbeat) · signal_events.mt5_execution",
                state, len(sigs), findings + [
                    {"kind": "approved_no_fill", "ref": f"{s.signal_id} {s.symbol} {s.direction}",
                     "detail": f"approved at {_aware(s.created_at).strftime('%d %b %H:%M')} UTC, "
                               f"no broker row — miss or unreached limit: CANNOT SEPARATE",
                     "explained": None} for s in no_fill[:50]],
                detail, note)


def dim_identity(db: Session, w: dict) -> dict:
    """2. Is each position on the account its system owns, with the
    envelope the decision carried, from one writer per row?"""
    from app.services.identity_journal import FLAPPING, UNKNOWN as IJ_UNKNOWN, board

    findings = []
    ij = board(db)
    for r in ij["flapping"]:
        findings.append({"kind": "identity_flapping", "ref": f"user {r['user_id']}",
                         "detail": r["note"], "explained": False})
    trades = [t for t in _trades(db, w) if t.signal_id]
    sig_by_id = {s.id: s for s in db.query(Signal).filter(
        Signal.id.in_([t.signal_id for t in trades] or [0])).all()}
    acc_by_id = {a.id: a for a in db.query(MT5Account).all()}
    routing: dict[str, set] = {}
    for t in trades:
        s = sig_by_id.get(t.signal_id)
        if s is None:
            continue
        if s.symbol and t.symbol != s.symbol:
            findings.append({"kind": "envelope_symbol", "ref": f"ticket {t.ticket or t.id}",
                             "detail": f"trade {t.symbol} vs decision {s.symbol}", "explained": False})
        if s.direction and t.direction != s.direction:
            findings.append({"kind": "envelope_direction", "ref": f"ticket {t.ticket or t.id}",
                             "detail": f"trade {t.direction} vs decision {s.direction}", "explained": False})
        acc = acc_by_id.get(t.account_id)
        login = acc.login if acc else "?"
        routing.setdefault(s.system, set()).add(login)
    for system, logins in routing.items():
        if len(logins) > 1:
            findings.append({"kind": "routing_split", "ref": system,
                             "detail": f"{system} decisions filled on {len(logins)} accounts "
                                       f"— one system, one account is the isolation contract",
                             "explained": False})
    shared = Counter(l for logins in routing.values() for l in logins)
    for login, k in shared.items():
        if k > 1:
            findings.append({"kind": "routing_shared", "ref": f"account …{login[-4:]}",
                             "detail": f"{k} systems filled on one account", "explained": False})
    contract = db.query(EngineeringCheck).filter_by(name="payload_contract").first()
    if contract is not None and contract.status in ("RED", "AMBER"):
        findings.append({"kind": "payload_contract", "ref": "payload_contract",
                         "detail": contract.detail[:200], "explained": False})
    n = len(trades)
    attr = attribution(db, w)
    if findings:
        state = FINDING
    elif attr["absent"] and not ij["rows"]:
        state = NOT_MEASURED
    elif n or ij["rows"]:
        state = CLEAN
    else:
        state = UNKNOWN
    if attr["absent"]:
        findings.append({"kind": "attribution_absent", "ref": f"{attr['trades']} broker rows",
                         "detail": "envelope and routing cannot be checked: " + ATTRIBUTION_OWE,
                         "explained": False})
        if state == CLEAN:
            state = NOT_MEASURED
    detail = (f"{n} attributed broker rows checked for symbol/direction · routing "
              + (", ".join(f"{s}→{len(l)} account(s)" for s, l in routing.items()) or "none yet")
              + f" · identity journal {len(ij['rows'])} row(s), {len(ij['flapping'])} flapping"
              + (" · journal UNKNOWN (no rows yet)" if not ij["rows"] else ""))
    return _dim("identity", "2 · account identity / envelope",
                "is each broker position on the account its system owns, carrying the "
                "symbol and direction the decision carried, written by one reporter?",
                "trades ⋈ signals · mt5_accounts · vps_identity_journal · payload_contract",
                state, n, findings, detail,
                "entry price is NOT compared: a fill differs from a decision price by "
                "construction; stops and targets are dimension 5")


def dim_rejects(db: Session, w: dict) -> dict:
    """3. What was refused, and what broke?"""
    evs = (db.query(DecisionEvent)
           .filter(DecisionEvent.created_at >= w["since"], DecisionEvent.created_at <= w["until"],
                   DecisionEvent.status.in_(REJECTED)).all())
    # v5.37 — a council that could not run is a COST fact, not a market
    # signal: "weekly AI budget exhausted" refusals are counted apart from
    # the gates' refusals and never read as the market being bad.
    cost = [e for e in evs if "budget" in (e.reason or "").lower()]
    gated = [e for e in evs if e not in cost]
    by_sys = Counter(e.system for e in gated)
    reasons = Counter((e.system, (e.reason or "unstated")[:60]) for e in gated)
    incs = (db.query(Incident)
            .filter(Incident.detected_at >= w["since"], Incident.detected_at <= w["until"]).all())
    open_high = [i for i in incs if i.severity == "HIGH"]
    fails = [e for e in _executions(db, w) if (e.payload or {}).get("ok") is False]
    findings = [{"kind": "incident", "ref": i.public_id,
                 "detail": f"{i.severity} {i.status} {i.check_name}: {i.title}",
                 "explained": i.status in ("RESOLVED", "REJECTED")} for i in incs]
    findings += [{"kind": "execution_failed", "ref": f"signal row {e.signal_id}",
                  "detail": e.detail[:200], "explained": False} for e in fails]
    never_ran = db.query(EngineeringCheck).filter(EngineeringCheck.last_run_at.is_(None)).count()
    ran = db.query(EngineeringCheck).filter(EngineeringCheck.last_run_at.isnot(None)).count()
    if open_high or fails:
        state = FINDING
    elif ran == 0:
        state = UNKNOWN
    else:
        state = CLEAN
    top = "; ".join(f"{s} {r} ×{k}" for (s, r), k in reasons.most_common(5))
    detail = (f"{len(gated)} gate refusals ({', '.join(f'{s} {k}' for s, k in by_sys.items()) or 'none'})"
              f" · {len(cost)} cost refusals (council could not run: AI budget) — a cost fact, not a market signal"
              f" · {len(incs)} incident(s) detected, {len(open_high)} HIGH · {len(fails)} "
              f"execution failures · watchers run: {ran}, never run: {never_ran}"
              + (f" · top reasons: {top}" if top else ""))
    return _dim("rejects", "3 · rejects and incidents",
                "what did the gates refuse, why, and what did the watchers catch?",
                "decision_events · incidents · signal_events.mt5_execution · engineering_checks",
                state, len(evs), findings, detail,
                "a refusal is not a finding — it is the gates working, counted; a HIGH "
                "incident or an execution failure is")


def dim_duplicates(db: Session, w: dict) -> dict:
    """4. Did anything happen twice that should have happened once?"""
    from app.services.trade_twins import find_twins

    findings = []
    twins = find_twins(db)
    for group in twins:
        findings.append({"kind": "trade_twins", "ref": f"ticket {group[0].ticket}",
                         "detail": f"{len(group)} rows for one broker ticket", "explained": False})
    trades = [t for t in _trades(db, w) if t.signal_id]
    per = Counter((t.signal_id, t.account_id) for t in trades)
    for (sid, acc), k in per.items():
        if k > 1:
            findings.append({"kind": "double_execution", "ref": f"signal row {sid}",
                             "detail": f"{k} broker tickets for one signal on one account",
                             "explained": False})
    devs = (db.query(DecisionEvent)
            .filter(DecisionEvent.created_at >= w["since"], DecisionEvent.created_at <= w["until"],
                    DecisionEvent.signal_ref != "").all())
    # v5.38 — an executor-outcome row (kind executor_outcome, status
    # "executed") sits beside the decision that dispatched it; it is a
    # WITNESS row, not a second decision. Counted apart.
    outcomes = [d for d in devs if (d.raw_payload or {}).get("kind") == "executor_outcome"]
    devs = [d for d in devs if (d.raw_payload or {}).get("kind") != "executor_outcome"]
    # v5.44 — a row flagged exec_update is the executor's placed levels
    # re-posted for a close stored before they existed (v5.42 contract:
    # stored as a NEW row, never an overwrite). It is an UPDATE by design,
    # counted apart; the 103 "duplicates" of record #8 were these.
    updates = [d for d in outcomes if (d.raw_payload or {}).get("exec_update")]
    outcomes = [d for d in outcomes if not (d.raw_payload or {}).get("exec_update")]
    dup_out = Counter((d.signal_ref, (d.raw_payload or {}).get("ticket")) for d in outcomes)
    for (ref, tk), k in dup_out.items():
        if k > 1:
            findings.append({"kind": "duplicate_outcome", "ref": f"{ref} ticket {tk}",
                             "detail": f"{k} executor-outcome rows for one ticket — the cron "
                                       f"re-posted and the ingest stored twice (pre-v5.38 rows: "
                                       f"run scripts.dedupe_decision_twins)",
                             "explained": False})
    # v5.42 — keyed by SYSTEM too: v7's verdict and v18's verdict on the
    # same Pine id are two arms speaking, never a duplicate (the SS-SELL
    # "twice" of 15 Sep was one BSv7 row + one BSv18 row).
    dup_dec = Counter((d.signal_ref, d.system or "?", d.status) for d in devs)
    for (ref, system, st), k in dup_dec.items():
        if k > 1:
            findings.append({"kind": "duplicate_decision", "ref": f"{ref} ({system})",
                             "detail": f"{k} {system} decision rows say {st} for one signal — "
                                       f"the same alert evaluated {k} times on one arm",
                             "explained": False})
    merged = (db.query(SignalEvent)
              .filter(SignalEvent.stage == "duplicate_ingest",
                      SignalEvent.created_at >= w["since"],
                      SignalEvent.created_at <= w["until"]).count())
    fb = db.query(EngineeringCheck).filter_by(name="fallback_id").first()
    if fb is not None and fb.status == "RED":
        findings.append({"kind": "fallback_id", "ref": "fallback_id",
                         "detail": fb.detail[:200], "explained": False})
    n = len(trades) + len(devs)
    state = FINDING if findings else (CLEAN if n or merged else UNKNOWN)
    detail = (f"{len(twins)} twin group(s) · {sum(1 for k in per.values() if k > 1)} double "
              f"executions · {sum(1 for k in dup_dec.values() if k > 1)} duplicate decision rows"
              f" · {len(outcomes)} executor-outcome rows ({sum(1 for k in dup_out.values() if k > 1)} duplicated)"
              f" · {len(updates)} exec_update rows (placed levels re-posted — updates by contract, never duplicates)"
              f" · {merged} re-deliveries merged by pine_signal_id (idempotency working)")
    return _dim("duplicates", "4 · duplicate / idempotency",
                "did any signal, decision or ticket get recorded or executed twice?",
                "trades (uq_trade_ticket) · decision_events · signal_events.duplicate_ingest · fallback_id",
                state, n, findings, detail,
                "a merged re-delivery is the idempotency guard WORKING and is counted, "
                "not flagged")


def dim_stops(db: Session, w: dict) -> dict:
    """5. Did any stop or target move, and did anything trade through?"""
    findings = []
    trades = [t for t in _trades(db, w) if t.signal_id]
    sig_by_id = {s.id: s for s in db.query(Signal).filter(
        Signal.id.in_([t.signal_id for t in trades] or [0])).all()}
    compared = 0
    # v5.42 — ONE row per ticket. Two broker rows for one ticket under two
    # users is the v5.23 twin shape (two writers on one terminal); it is
    # named once as what it is, never as two stop findings.
    by_ticket: dict[str, list] = {}
    for t in trades:
        by_ticket.setdefault(t.ticket or f"row{t.id}", []).append(t)
    for tk, rows in by_ticket.items():
        users = sorted({r.user_id for r in rows})
        if len(rows) > 1 and len(users) > 1:
            findings.append({"kind": "trade_twin_across_users", "ref": f"ticket {tk} {rows[0].symbol}",
                             "detail": f"{len(rows)} broker rows for one ticket under users "
                                       f"{users} — two writers on one terminal (the v5.23 shape); "
                                       f"one reporter per terminal, each with BB_MT5_PATH set",
                             "explained": False})
        t = rows[0]
        s = sig_by_id.get(t.signal_id)
        if s is None or t.sl is None:
            continue
        # v5.42 — the reference is the EXECUTOR's placed stop when the mirror
        # carries it (exec_sl, live since 15 Sep 19:17Z): v18 stops are
        # computed with an ATR pad and never equal Pine's print, so broker
        # vs print disagrees by design. Broker vs exec_sl is the comparison;
        # broker vs print only when the executor sent nothing, and it says so.
        word = _executor_word(db, s)
        try:
            ref_sl = float(word["exec_sl"]) if word["exec_sl"] else None
        except ValueError:
            ref_sl = None
        ref_name = "executor stop (exec_sl)"
        if ref_sl is None:
            if s.sl is None:
                continue
            ref_sl, ref_name = float(s.sl), "printed stop (the executor sent no exec_sl — print, not placement)"
        compared += 1
        if abs(float(t.sl) - ref_sl) > PRICE_TOL * max(1.0, abs(ref_sl)):
            widened = ((t.direction == "BUY" and float(t.sl) < ref_sl) or
                       (t.direction == "SELL" and float(t.sl) > ref_sl))
            findings.append({"kind": "stop_widened" if widened else "stop_moved",
                             "ref": f"ticket {t.ticket or t.id} {t.symbol}",
                             "detail": f"broker stop {t.sl} vs {ref_name} {ref_sl} — "
                                       + ("WIDENED (Iron Rule 3)" if widened else
                                          "moved (tighter or breakeven); the platform cannot "
                                          "say who moved it"),
                             "explained": False})
    msgs = (db.query(DeskMessage)
            .filter(DeskMessage.created_at >= w["since"], DeskMessage.created_at <= w["until"]).all())
    # A STOP_THROUGH message is a finding only while the ROW IS STILL OPEN:
    # a journal line about a ticket the broker has since closed is history,
    # not an open stop. One finding per ticket, however many bars it held.
    through_tickets = {m.ticket for m in msgs if m.state == "STOP_THROUGH"}
    still_open = {t.ticket for t in db.query(Trade)
                  .filter(Trade.status == "open", Trade.ticket.in_(list(through_tickets) or ["-"]))
                  .all()}
    through = sorted(through_tickets & still_open)
    sym_of = {m.ticket: m.symbol for m in msgs}
    for tk in through:
        findings.append({"kind": "stop_through", "ref": f"ticket {tk} {sym_of.get(tk, '?')}",
                         "detail": "price closed beyond the broker stop and the row is STILL "
                                   "open — a stale row or a stop not where the row says; "
                                   "verify the ticket in MT5 (Iron Rule 6)",
                         "explained": False})
    attr = attribution(db, w)
    if findings:
        state = FINDING
    elif attr["absent"]:
        state = NOT_MEASURED
        findings.append({"kind": "attribution_absent", "ref": f"{attr['trades']} broker rows",
                         "detail": "broker stops cannot be compared with their decision: " + ATTRIBUTION_OWE,
                         "explained": False})
    else:
        state = CLEAN if compared or msgs else UNKNOWN
    detail = (f"{compared} broker stops compared with their decision · {len(msgs)} management "
              f"messages journaled UNVALIDATED, 0 executed by construction (no Desk→MT5 path)"
              f" · {len(through)} STOP_THROUGH on rows still open "
              f"({len(through_tickets) - len(through)} historical, rows since closed)")
    return _dim("stops", "5 · stop / modify behaviour",
                "did any broker stop differ from its decision, widen, or fail to fire?",
                "trades.sl ⋈ signals.sl · desk_messages (mgmt-v1, shadow only)",
                state, compared, findings, detail,
                "the runner is FROZEN at the v4.88 baseline and every management message is "
                "advice; a moved stop here was moved by a bot or a hand, and the platform "
                "names the difference without guessing the hand")


def dim_freshness(db: Session, w: dict) -> dict:
    """6. Was the data the decisions read current and whole?"""
    names = ("candle_freshness", "bias_coverage", "heartbeats", "git_production_match",
             "identity_flapping", "news_feed_age")
    checks = {c.name: c for c in db.query(EngineeringCheck).filter(EngineeringCheck.name.in_(names)).all()}
    findings = []
    red_now = [c for c in checks.values() if c.status == "RED"]
    for c in red_now:
        findings.append({"kind": "check_red", "ref": c.name, "detail": c.detail[:200],
                         "explained": False})
    incs = (db.query(Incident)
            .filter(Incident.detected_at >= w["since"], Incident.detected_at <= w["until"],
                    Incident.check_name.in_(names)).all())
    for i in incs:
        if i.status not in ("RESOLVED", "REJECTED"):
            continue
        findings.append({"kind": "incident_resolved", "ref": i.public_id,
                         "detail": f"{i.check_name}: {i.title} (resolved "
                                   f"{_aware(i.resolved_at).strftime('%d %b %H:%M') if i.resolved_at else '?'} UTC)",
                         "explained": True})
    ran = [c for c in checks.values() if c.last_run_at is not None]
    if red_now:
        state = FINDING
    elif not ran:
        state = UNKNOWN
    else:
        state = CLEAN
    detail = " · ".join(f"{n} {checks[n].status if n in checks else 'NEVER RUN'}" for n in names)
    return _dim("freshness", "6 · freshness / data integrity",
                "were candles, bias, heartbeats and the running build current and whole "
                "while decisions were being made?",
                "engineering_checks · incidents (candle_freshness, bias_coverage, heartbeats, "
                "git_production_match, identity_flapping, news_feed_age)",
                state, len(ran), findings, detail,
                "the broker clock's two-witness refusals live in the reporter's own log "
                "(bot side) — NOT MEASURED here; a Freshness Law gate that held is invisible "
                "by design")


def dim_routes(db: Session, w: dict) -> dict:
    """7. (v5.115, route-v1) Are v7's three doors measured as three
    populations, and does the ROUTE B join close? Read model in
    `app.services.routes`; this dimension only puts its words into the
    soak vocabulary. UNKNOWN until a bot that carries the source gate has
    posted a row — route absent is UNKNOWN, never pine, never backfilled."""
    from app.services import routes as R

    b = R.board(db, since=w["since"], until=w["until"])
    rows, n = b["cells"]["rows"], b["cells"]["n_decisions"]
    gate, sh, jn = b["gate"], b["shadow"], b["join"]
    cells = " · ".join(f"{c['route']}{(' [' + c['engine'] + ']') if c['engine'] else ''}"
                       f"{(' <' + c['sensor'] + '>') if c.get('sensor') and c['sensor'] != 'UNKNOWN' else ''} n={c['n']} "
                       f"(traded {c['traded']} · refused by mode {c['mode_refusals']} · refused invalid "
                       f"{c['invalid_refusals']} · fills {c['fills']})" for c in rows)
    sn = b["sensors"]
    tail = (f" · ROUTE B shadow would-forward n={sh['would_forward']} · live forwards "
            f"n={sh['forwarded']} · join {jn['rate']} three-way · gate {gate['mode']} ({gate['state']})"
            f" · Pine sensor {sn['pine']['state']}"
            + (f" ({sn['pine']['age_h']}h)" if sn['pine']['age_h'] is not None else "")
            + f" · MT5 sensor {sn.get('mt5', {}).get('state', 'NEVER HEARD')}"
            + f" · alerts {sn['alerts']['state']}"
            + (f" ({sn['alerts']['days_left']}d)" if sn['alerts']['days_left'] is not None else ""))
    note = ("never pooled: a v7 number across routes is not a population statistic; two "
            "independent populations agreeing is the standard, one alone is a note; the gate "
            "word comes from the heartbeat inside its window, not from any toggle")
    sensor_f = R.sensor_findings(b["sensors"])
    if sensor_f and n == 0 and sh["rows"] == 0:
        return _dim("routes", "7 · routes kept apart",
                    "is each of v7's doors (pine_mirror · council_forward · independent_bot) its own population?",
                    "route-v1 · v7_decision.route · heartbeat.source_gate · mirror v7_forward · pine_ver/fired_at",
                    FINDING, 0, sensor_f, "no v7 decision in the window, and the SENSOR is silent" + tail, note)
    if n == 0 and sh["rows"] == 0:
        return _dim("routes", "7 · routes kept apart",
                    "is each of v7's doors (pine_mirror · council_forward · independent_bot) its own population?",
                    "route-v1 · v7_decision.route · heartbeat.source_gate · mirror v7_forward",
                    UNKNOWN, 0, [], f"no v7 decision and no forward record in the window · gate {gate['mode']} ({gate['state']})", note)
    known = [c for c in rows if c["route"] in R.ROUTES]
    if not known and sh["rows"] == 0:
        return _dim("routes", "7 · routes kept apart",
                    "is each of v7's doors (pine_mirror · council_forward · independent_bot) its own population?",
                    "route-v1 · v7_decision.route · heartbeat.source_gate · mirror v7_forward",
                    FINDING if sensor_f else UNKNOWN, n, sensor_f,
                    f"route absent on all {n} v7 rows — the bot that posted them predates the source "
                    f"gate; nothing is backfilled (absent = UNKNOWN, never pine) · gate {gate['mode']} ({gate['state']})",
                    note)
    f = b["findings"]
    state = (FINDING if any(x["explained"] is False for x in f)
             else CANNOT_SEPARATE if any(x["explained"] is None for x in f) else CLEAN)
    return _dim("routes", "7 · routes kept apart",
                "is each of v7's doors (pine_mirror · council_forward · independent_bot) its own population, and does the ROUTE B join close?",
                "route-v1 · v7_decision.route · heartbeat.source_gate · mirror v7_forward",
                state, n, f, cells + tail, note)


def dim_unexplained(dims: list[dict]) -> dict:
    """8. Everything from 1-7 that nobody has explained yet, in one list."""
    items = []
    for d in dims:
        for f in d["findings"]:
            if f.get("explained") is False or f.get("explained") is None:
                items.append({**f, "dimension": d["key"]})
    n = len(items)
    state = CLEAN if n == 0 else FINDING
    return _dim("unexplained", "8 · unexplained mismatches",
                "what is still unexplained after the seven dimensions above?",
                "dimensions 1-7", state, n, items,
                f"{n} item(s) without an explanation" if n else "nothing unexplained in the window",
                "an item leaves this list only when a human writes down why it happened — "
                "the platform never explains a mismatch away")


def board(db: Session, now: datetime | None = None) -> dict:
    """The whole board. Every dimension is FAULT-not-raise."""
    now = now or utcnow()
    w = soak_window(db, now)
    dims = []
    for fn in (dim_agreement, dim_identity, dim_rejects, dim_duplicates, dim_stops, dim_freshness,
               dim_routes):
        try:
            dims.append(fn(db, w))
        except Exception as exc:                 # noqa: BLE001 — a row, never a blank
            dims.append(_dim(fn.__name__.replace("dim_", ""), fn.__name__, "",
                             "", "FAULT", 0, [], f"{type(exc).__name__}: {str(exc)[:160]}"))
    dims.append(dim_unexplained(dims))
    counts = Counter(d["state"] for d in dims)
    snapshots = (db.query(SoakSnapshot)
                 .order_by(SoakSnapshot.id.desc()).limit(50).all())
    # v5.115 — the per-route cells beside the dimension, so the page shows n
    # per cell as a table and not only as a sentence. FAULT-not-raise.
    try:
        from app.services import routes as R

        routes = R.board(db, since=w["since"], until=w["until"])
    except Exception as exc:                     # noqa: BLE001
        routes = {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}
    return {"rule": RULE, "window": w, "dims": dims, "counts": dict(counts), "routes": routes,
            "summary": (f"{counts.get(CLEAN, 0)} CLEAN · {counts.get(FINDING, 0)} FINDING · "
                        f"{counts.get(CANNOT_SEPARATE, 0)} CANNOT SEPARATE · "
                        f"{counts.get(UNKNOWN, 0)} UNKNOWN · {counts.get('FAULT', 0)} FAULT"),
            "snapshots": [{"id": s.id, "at": _aware(s.recorded_at), "actor": s.actor,
                           "day": s.soak_day} for s in snapshots],
            "law": ("the 7 days are evidence, not an approval — this page computes no "
                    "verdict about real money and has no button that could; the final "
                    "review is a human reading the findings")}


def platform_identity(db: Session) -> dict:
    """WHO produced this record: platform version + commit (a label —
    read from BB_GIT_COMMIT or a DEPLOYED_COMMIT sidecar, "" when absent,
    never guessed), the schema verdict (a measurement), every reporter's
    current journaled identity, and the council's status state."""
    import os
    from pathlib import Path

    from app.version import VERSION

    commit = (os.environ.get("BB_GIT_COMMIT") or "").strip()
    if not commit:
        side = Path(__file__).resolve().parents[2] / "DEPLOYED_COMMIT"
        try:
            commit = side.read_text().split()[0] if side.exists() and side.read_text().split() else ""
        except OSError:
            commit = ""
    try:
        from app.database import engine
        from app.services.schema_guard import check_schema

        sch = check_schema(engine)
        schema = {"state": sch["state"],
                  "missing": sch["missing_tables"] + sch["missing_columns"] + sch["missing_indexes"]}
    except Exception as exc:                     # noqa: BLE001
        schema = {"state": "UNCHECKED", "error": f"{type(exc).__name__}: {str(exc)[:100]}"}
    try:
        from app.services.identity_journal import board as ij_board

        reporters = [{"user_id": r["user_id"], "identity": r["current"], "state": r["state"]}
                     for r in ij_board(db)["rows"]]
    except Exception as exc:                     # noqa: BLE001
        reporters = [{"fault": f"{type(exc).__name__}: {str(exc)[:100]}"}]
    try:
        from app.services.brain_status import latest_status

        bs = latest_status(db)
        council = {"state": bs.get("state"), "age_min": bs.get("age_min")}
    except Exception as exc:                     # noqa: BLE001
        council = {"state": "UNKNOWN", "fault": f"{type(exc).__name__}: {str(exc)[:100]}"}
    return {"app_version": VERSION, "git_commit": commit or "",
            "commit_note": "" if commit else "no BB_GIT_COMMIT / DEPLOYED_COMMIT — UNKNOWN, not guessed",
            "schema": schema, "reporters": reporters, "council": council}


def _serial(v):
    return v.isoformat() if isinstance(v, datetime) else v


def record_snapshot(db: Session, actor: str, now: datetime | None = None) -> dict:
    """Append ONE immutable record of the whole board to soak_snapshots,
    with the identity of the system that produced it. Never edited; a
    short audit_log line names the row for the actor trail."""
    now = now or utcnow()
    b = board(db, now)
    ident = platform_identity(db)
    w = b["window"]
    row = SoakSnapshot(
        recorded_at=now, actor=actor[:64], soak_state=w["state"],
        soak_started_at=w.get("started_at"), soak_day=w.get("day"),
        window_since=w.get("since"), window_until=w.get("until"),
        app_version=ident["app_version"], git_commit=ident["git_commit"][:64],
        schema_state=ident["schema"].get("state", ""), identity=ident,
        summary=b["summary"][:255], counts=b["counts"], rule=b["rule"],
        dims=[{"key": d["key"], "title": d["title"], "question": d["question"],
               "state": d["state"], "n": d["n"], "detail": d["detail"], "note": d["note"],
               "source": d["source"],
               "findings": [{k: _serial(v) for k, v in f.items()} for f in d["findings"]]}
              for d in b["dims"]])
    db.add(row)
    db.flush()
    db.add(AuditLog(actor=actor[:64], action="soak_snapshot",
                    detail=f"soak snapshot #{row.id} recorded — {w['state']} day {w.get('day')} · "
                           f"{b['summary']} · v{ident['app_version']}"))
    db.commit()
    b["snapshot_id"] = row.id
    b["identity"] = ident
    return b


DAILY_ACTOR = "sweeper-daily"


def maybe_record_daily(db: Session, now: datetime | None = None) -> dict | None:
    """v5.135 — ONE record per soak day, written by the sweeper on the first
    sweep of each day of a RUNNING soak (and once more on completion, as
    day 7), unless a record for that (start, day) already exists — a hand
    `--record` the same day is kept and nothing is added.

    WHY. The 2026-09 soak ended with records on days 2, 6 and 7 of seven;
    the 2026-10 soak reached day 4 with none. "A day without a record is a
    day whose evidence is only the live page" was true, and the warning
    that said so did nothing about it. The v5.31 law stands unchanged: the
    PAGE never runs the command and nothing can edit or delete a record.
    The sweeper is not the page; it writes the same immutable row the
    command writes, with its own actor name, so every record still says
    who produced it. Never raises: a failed record is logged, and the day
    is retried on the next sweep."""
    now = now or utcnow()
    w = soak_window(db, now)
    if w["state"] == "NOT_STARTED" or not w.get("day"):
        return None
    day, started = w["day"], _aware(w["started_at"])
    for r in db.query(SoakSnapshot).filter(SoakSnapshot.soak_day == day).all():
        if r.soak_started_at is not None and _aware(r.soak_started_at) == started:
            return None
    try:
        return record_snapshot(db, actor=DAILY_ACTOR, now=now)
    except Exception:                            # noqa: BLE001 — a monitor never takes down the sweep
        db.rollback()
        log.exception("daily soak record failed (day %s)", day)
        return None


def history(db: Session, limit: int = 60, started_at: datetime | None = None) -> dict:
    """Every record, newest first, each with its DELTA against the record
    before it: dimensions whose state changed, findings that appeared,
    findings that are gone. The records themselves are never touched.

    v5.135 — `days_covered` counts only the records of THE SOAK NOW RUNNING
    (`started_at`, the window's own start). On 2026-10-13 the page read
    "day 4 of 7 · days with a record: 2, 6, 7" — those days were
    September's soak (started 10 Sep), shown as if they covered October's
    (started 10 Oct), and the one true fact — that the running soak had
    no record at all — was invisible. Earlier soaks' records stay listed;
    they are counted apart."""
    rows = db.query(SoakSnapshot).order_by(SoakSnapshot.id.desc()).limit(limit).all()
    out = []
    for i, r in enumerate(rows):
        prev = rows[i + 1] if i + 1 < len(rows) else None
        delta = {"state_changes": [], "new_findings": [], "gone_findings": [], "first": prev is None}
        if prev is not None:
            pd = {d["key"]: d for d in (prev.dims or [])}
            for d in (r.dims or []):
                q = pd.get(d["key"])
                if q is not None and q.get("state") != d.get("state"):
                    delta["state_changes"].append(f"{d['key']}: {q.get('state')} → {d.get('state')}")
                mine = {(f.get("kind"), f.get("ref")) for f in d.get("findings", [])}
                theirs = {(f.get("kind"), f.get("ref")) for f in (q or {}).get("findings", [])}
                delta["new_findings"] += [f"{d['key']}: {k} {ref}" for k, ref in sorted(mine - theirs, key=str)]
                delta["gone_findings"] += [f"{d['key']}: {k} {ref}" for k, ref in sorted(theirs - mine, key=str)]
        out.append({"row": r, "delta": delta,
                    "states": {d["key"]: d.get("state") for d in (r.dims or [])}})
    mine = [r for r in rows
            if started_at is not None and r.soak_started_at is not None
            and _aware(r.soak_started_at) == _aware(started_at)]
    days = sorted({r.soak_day for r in mine if r.soak_day})
    return {"rule": RULE, "records": out, "n": len(rows), "days_covered": days,
            "n_this_soak": len(mine), "n_earlier": len(rows) - len(mine),
            "note": ("append-only: every record is the board as it was when recorded, "
                     "with the system that produced it; nothing here can edit or delete one")}


def as_text(b: dict) -> str:
    """The board as terminal text — the same facts, for the paste."""
    w = b["window"]
    lines = [f"7-DAY SHADOW SOAK · {b['rule']} · {w['state']} · {w['note']}",
             f"summary: {b['summary']}", ""]
    for d in b["dims"]:
        lines.append(f"[{d['state']}] {d['title']} — {d['detail']}")
        for f in d["findings"][:20]:
            tag = "explained" if f.get("explained") else ("?" if f.get("explained") is None else "OPEN")
            lines.append(f"    - {f.get('kind')} {f.get('ref')}: {f.get('detail')} [{tag}]")
        if d.get("note"):
            lines.append(f"    note: {d['note']}")
    rt = b.get("routes") or {}
    if rt.get("cells"):
        lines.append("")
        lines.append(f"ROUTES ({rt['rule']}) · gate {rt['gate']['mode']} ({rt['gate']['state']}) · "
                     f"ROUTE B join {rt['join']['rate']} · shadow would-forward {rt['shadow']['would_forward']}")
        sn = rt.get("sensors") or {}
        if sn:
            lines.append(f"SENSORS · Pine {sn['pine']['state']} age_h={sn['pine']['age_h']} "
                         f"last={sn['pine']['symbol']} {sn['pine']['signal_id']} pine_ver={sn['pine']['pine_ver']} · "
                         f"MT5 {sn.get('mt5', {}).get('state', 'NEVER HEARD')} age_h={sn.get('mt5', {}).get('age_h')} "
                         f"ver={sn.get('mt5', {}).get('pine_ver', '')} · "
                         f"session_caller age_h={sn['session_caller']['age_h']} · "
                         f"independent age_h={sn['independent']['age_h']} engine={sn['independent']['engine']} · "
                         f"alerts {sn['alerts']['state']} days_left={sn['alerts']['days_left']}")
        for c in rt["cells"]["rows"]:
            lines.append(f"    {c['route']}{(' [' + c['engine'] + ']') if c.get('engine') else ''}"
                         f"{(' <' + c['sensor'] + '>') if c.get('sensor') and c['sensor'] != 'UNKNOWN' else ''}: n={c['n']} "
                         f"traded={c['traded']} refused_by_mode={c['mode_refusals']} refused_invalid={c['invalid_refusals']} "
                         f"duplicates={c['duplicates']} fills={c['fills']} closed={c['closed']}")
            if c.get("route") == "independent_bot":
                for r in c.get("by_symbol") or []:
                    pp = r.get("paper") or {}
                    lines.append(f"        {r['symbol']}: n={r['n']} traded={r['traded']} fills={r['fills']} "
                                 f"closed={r['closed']} · paper {pp.get('state', '?')}"
                                 + (f" (n={pp['n']} {pp['net_r']:+.2f}R gross)" if pp.get('n') else ""))
        if not rt["cells"]["rows"]:
            lines.append("    no v7 decision in the window — every cell UNKNOWN")
    lines += ["", b["law"]]
    return "\n".join(lines)
