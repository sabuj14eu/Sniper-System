"""🚪 ROUTES — three doors into account 52834417, three populations, never
pooled (v5.115, route-v1).

WHY THIS EXISTS. On 2026-10-10 the bot side shipped (DARK) a source gate
on v7 and a council forwarder on the brain. Account 52834417 will trade
through up to three measured routes instead of only Pine:

  pine_mirror      ROUTE A — the nginx mirror of a Pine alert (today)
  council_forward  ROUTE B — the SAME Pine alert, repeated by the v18 brain
                   only after its six-agent council approved it
  independent_bot  ROUTE C — specified, no engine yet; the gate refuses it

The contract (`docs/ROUTE_API_CONTRACT_2026-10-10.md`) binds this side:
  1. NEVER POOL ROUTES. Every v7 statistic is shown per route with n per
     cell. A pooled number is a finding only when each route agrees
     (Evidence Authority: two independent populations agreeing is the
     standard, one alone is a note).
  2. JOIN ROUTE B on `council_decision_id` (v7's decision record) ↔ the
     brain's `v7_forward.decision_id`, and both to the Pine alert on the
     signal id. The join rate is a NUMBER, not a colour.
  3. THE HEARTBEAT `source_gate` IS THE AUTHORITY for which route is
     trading — read with its staleness window. A toggle is not proof; a
     stale heartbeat is UNKNOWN (Freshness Law).
  4. `route` ABSENT = UNKNOWN. Never backfill `pine_mirror` onto old rows:
     a bot that predates the gate did not say which door it used.
  5. Refusals are evidence: in council mode the mirror's refusals
     (`source gate: pine_mirror refused`) are the control sample. Shown
     beside the forwards, never as errors.
  6. Shadow rows (`v7_forward.mode=shadow`, `would_forward=true`) are
     counted as "would have forwarded" — never as approvals that traded.

NOTHING HERE ROUTES. No button sets `V7_SOURCE_GATE` or `V7_FORWARD_MODE`
(both are .env decisions on the boxes, logged by a human), no code path
reaches a bot or an executor, and no display here says GO. The module
reads rows the platform already stores (`decision_events`, `signals`,
`trades`, the v7 heartbeat artifact) and groups them. It computes no
price, no verdict and no ranking.

WHERE THE FIELDS LIVE (all pass through `raw_payload`, append-only):
  v7 decision  — `decision_events.raw_payload.route`, `.council_decision_id`
                 (`POST /webhooks/brain/decision`, kind v7_decision)
  v7 heartbeat — `brain_artifacts.payload.source_gate` (kind v7_heartbeat)
  brain row    — `signals.raw_payload.v7_forward` (flat; this is what the
                 platform asked the mirror to append) or
                 `.signal_raw.v7_forward` (the journal row's own shape, in
                 case a reconstruction posts it). Both are read; neither is
                 invented. Until the mirror appends the record the ROUTE B
                 shadow population reads NO ROWS here, and the board says so.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.platform import SystemSetting
from app.models.trading import DecisionEvent, LaneObservation, Signal, Trade
from app.models.user import utcnow
from app.services.fingerprint import pine_key

RULE = "route-v1"
ROUTE_PINE, ROUTE_COUNCIL, ROUTE_INDEPENDENT = "pine_mirror", "council_forward", "independent_bot"
ROUTES = (ROUTE_PINE, ROUTE_COUNCIL, ROUTE_INDEPENDENT)
UNKNOWN = "UNKNOWN"
GATE_MODES = ("pine", "council", "invalid")
GATE_TRADES = {"pine": ROUTE_PINE, "council": ROUTE_COUNCIL}
TRADED = ("accepted", "executed", "approved")
GATE_PREFIX = "source gate:"
DUPLICATE_REASON = "duplicate decision_id"
# v5.116 — the gate's own refusal texts (filters/source_gate.py, verbatim prefixes).
# "<route> refused: V7_SOURCE_GATE=…" is the OTHER route refused by mode (the control
# sample); every other "<route> refused: …" is a payload that failed validation.
INVALID_APPROVAL = "source gate: council_forward refused:"
INVALID_CANDIDATE = "source gate: independent_bot refused:"
MODE_REFUSAL = "v7_source_gate="
UNSTATED = "UNSTATED"
# v5.117 — the sensor witness. On 2026-10-02 10:45Z the TradingView alerts
# expired (two-month lifetime) and no Pine alert reached the brain for eight
# days, while session-caller rows kept arriving under system v18 and every
# page looked alive. Pine silence beyond this window is a FINDING, and the
# alert expiry a human typed in (scripts/pine_alerts.py, logged) counts down.
PINE_SILENT_AFTER_H = 48          # covers a forex weekend; BTC alerts run 24/7
MT5_SILENT_AFTER_H = 48           # v5.132 — the MT5 sensor (BSmt5) posts one row per closed bar on the
                                  # same markets; the same weekend window applies
ALERTS_WARN_DAYS = 7
KEY_ALERTS_EXPIRE, KEY_ALERTS_BY, KEY_ALERTS_AT = ("pine_alerts_expire_at", "pine_alerts_set_by",
                                                   "pine_alerts_set_at")
# v5.118 — the paper book an independent engine was EARNED on. auto-live-v1 is
# auto-v1's maths ported verbatim to the bot box (auto_live.py docstring), so
# its record is the platform's own auto-v1 lane, per symbol. A symbol with no
# resolved lane row has NO RECORD, and the cell says so — the engine trading
# it on DEMO is a population starting at zero, never read against the earned
# symbols' numbers. Gross R from the lane resolver, before the spread discount
# the 2026-08-30 review applied; the discount is the review's, not this page's.
PAPER_LANE_OF = {"auto-live-v1": "auto-v1"}
PAPER_RESOLVED_EXCLUDED = ("PENDING", "NO_DATA")
LOOKBACK_H = 48
LAW = ("three routes, three populations (and one per engine inside independent_bot) — shown "
       "apart with n per cell, never pooled; "
       "the heartbeat's source_gate is the authority for which route is trading, a "
       "toggle is not; route absent is UNKNOWN, never pine; nothing on this page sets "
       "a bot flag and nothing here approves or releases anything")


# ── the words ────────────────────────────────────────────────────────

def route_of(payload) -> str:
    """The route a record CLAIMS. Absent → UNKNOWN (never defaulted to
    pine); a value outside the three is named, not folded into one."""
    v = payload.get("route") if isinstance(payload, dict) else None
    if v in (None, ""):
        return UNKNOWN
    s = str(v).strip().lower()
    return s if s in ROUTES else f"UNRECOGNISED ({str(v)[:24]})"


def engine_of(payload) -> str:
    """ROUTE C's engine as the record names it (`engine`); UNSTATED when the
    record carries none — never inferred from `system`/`pine_system`."""
    v = payload.get("engine") if isinstance(payload, dict) else None
    return str(v).strip().lower()[:32] if v not in (None, "") else UNSTATED


def candidate_id(payload) -> str:
    """The id a ROUTE B/C record joins on: the brain's council_decision_id, or
    ROUTE C's own candidate id. The bot writes the engine's id under the
    council key today (asked to add `independent_decision_id`); both read."""
    p = payload if isinstance(payload, dict) else {}
    v = p.get("independent_decision_id") or p.get("council_decision_id")
    return str(v).strip().lower() if v not in (None, "") else ""


def _refusal_kind(reason: str) -> str:
    """mode | invalid | duplicate | "" — what a gate refusal text says."""
    r = (reason or "").strip().lower()
    if r == DUPLICATE_REASON:
        return "duplicate"
    if not r.startswith(GATE_PREFIX):
        return ""
    if MODE_REFUSAL in r:
        return "mode"
    if r.startswith(INVALID_APPROVAL) or r.startswith(INVALID_CANDIDATE):
        return "invalid"
    return "mode"


def forward_record(payload) -> dict | None:
    """The brain's `v7_forward` record on a mirrored row, flat or under
    `signal_raw`. None when the row carries neither — absent, not off."""
    p = payload if isinstance(payload, dict) else {}
    rec = p.get("v7_forward")
    if not isinstance(rec, dict):
        raw = p.get("signal_raw")
        rec = raw.get("v7_forward") if isinstance(raw, dict) else None
    return rec if isinstance(rec, dict) else None


def spellings(sid) -> set[str]:
    """One Pine id, every way the two arms spell it: verbatim, bare
    (last ':' segment), and without the platform's `v7-` backfill prefix."""
    out: set[str] = set()
    s = str(sid or "").strip()
    if not s:
        return out
    out.add(s)
    if s.startswith("v7-"):
        out.add(s[3:])
    k = pine_key(s)
    if k:
        out.add(k)
    return out


def _aware(ts):
    from datetime import timezone
    return ts if ts is None or ts.tzinfo else ts.replace(tzinfo=timezone.utc)


# ── the gate: which route is trading, per the heartbeat ──────────────

def gate_state(db: Session) -> dict:
    """The effective V7_SOURCE_GATE as the bot REPORTS it in its heartbeat,
    valid only inside the heartbeat's staleness window. Four honest
    states, none of them inferred: MEASURED (fresh heartbeat names it),
    NOT REPORTED (fresh heartbeat from a bot that predates the gate),
    STALE/DOWN (the last word is too old to be the current word), NO
    HEARTBEAT. Everything but MEASURED reads mode UNKNOWN."""
    from app.services.v7_view import STALE_AFTER_S, status as v7_status

    st = v7_status(db)
    hb = st.get("payload") or {}
    reported = hb.get("source_gate")
    reported = str(reported).strip().lower() if reported not in (None, "") else None
    # v5.116 — ROUTE C's registered engines, as the heartbeat names them. A list is
    # the bot's word; absent is NOT REPORTED; the bot's own "UNKNOWN" stays UNKNOWN.
    eng = hb.get("independent_engines")
    engines = (sorted(str(e).lower() for e in eng) if isinstance(eng, list)
               else "NOT REPORTED" if eng in (None, "") else str(eng))
    base = {"rule": RULE, "reported": reported, "age_s": st.get("age_s"), "at": st.get("at"),
            "window_s": STALE_AFTER_S, "mode": UNKNOWN, "trading_route": UNKNOWN,
            "independent_engines": engines}
    if st.get("at") is None:
        return {**base, "state": "NO HEARTBEAT",
                "note": "v7 has posted no heartbeat — which route is trading is UNKNOWN"}
    # v5.121 — staleness FIRST. A 16-day-old heartbeat without source_gate read
    # "NOT REPORTED" and hid that the platform had not heard v7 at all since
    # 24 Sep; silence outranks the shape of the last word.
    if st["state"] in ("STALE", "DOWN"):
        age_h = round((st.get("age_s") or 0) / 3600, 1)
        return {**base, "state": st["state"],
                "note": (f"the last heartbeat is {age_h}h old (window {STALE_AFTER_S}s)"
                         + (f" and said source_gate={reported!r}" if reported else
                            " and carries no source_gate")
                         + " — the platform has not heard v7 since then; the trading route is "
                           "UNKNOWN and the heartbeat push itself is the first thing to check")}
    if reported is None:
        return {**base, "state": "NOT REPORTED",
                "note": ("the latest heartbeat carries no source_gate — the bot that posted it "
                         "predates the gate; the trading route is UNKNOWN, not pine")}
    mode = reported if reported in GATE_MODES else f"UNRECOGNISED ({reported[:16]})"
    trading = GATE_TRADES.get(mode, UNKNOWN)
    if mode == "invalid":
        note = ("the bot reports V7_SOURCE_GATE=invalid — every BSv18 signal is refused and "
                "the bot names the value; no route is trading")
    elif trading == UNKNOWN:
        note = f"the bot reports source_gate={reported!r}, a word this reader does not know"
    else:
        note = (f"the bot reports source_gate={mode} ({st.get('age_s')}s ago): the Pine-fed "
                f"route trading is {trading}; the other Pine-fed route is refused and journaled; "
                f"independent_bot is orthogonal to the mode and trades when its engine is "
                f"registered ({engines if isinstance(engines, str) else ', '.join(engines) or 'none'})")
    return {**base, "state": "MEASURED", "mode": mode, "trading_route": trading, "note": note}


# ── the rows ─────────────────────────────────────────────────────────

def _v7_decisions(db: Session, since, until) -> list[DecisionEvent]:
    return (db.query(DecisionEvent)
            .filter(DecisionEvent.system == "v7",
                    DecisionEvent.created_at >= since, DecisionEvent.created_at <= until)
            .order_by(DecisionEvent.id.asc()).all())


def _forwards(db: Session, since, until) -> dict:
    """Every mirrored brain row in the window that carries a v7_forward
    record: keyed by decision_id where there is one, plus the counters
    the ROUTE B shadow population is read from."""
    by_id: dict[str, dict] = {}
    modes: Counter = Counter()
    would, sent, errors, responses = 0, 0, 0, Counter()
    rows = (db.query(Signal)
            .filter(Signal.created_at >= since, Signal.created_at <= until).all())
    for s in rows:
        rec = forward_record(s.raw_payload)
        if rec is None:
            continue
        mode = str(rec.get("mode") or UNKNOWN)
        modes[mode] += 1
        if rec.get("would_forward"):
            would += 1
        if rec.get("forwarded"):
            sent += 1
            responses[str(rec.get("status") or "?")] += 1
        if rec.get("error"):
            errors += 1
        did = str(rec.get("decision_id") or "").strip().lower()
        if did:
            by_id[did] = {"signal_id": s.signal_id, "mode": mode, "forwarded": bool(rec.get("forwarded")),
                          "would_forward": bool(rec.get("would_forward")),
                          "status": rec.get("status"), "at": _aware(s.created_at),
                          "pine": spellings(s.signal_id) | spellings((s.raw_payload or {}).get("pine_signal_id"))}
    return {"by_id": by_id, "modes": dict(modes), "would_forward": would, "forwarded": sent,
            "errors": errors, "responses": dict(responses), "n_rows": sum(modes.values())}


def shadow(fw: dict) -> dict:
    """ROUTE B's shadow population: brain rows that WOULD have been
    forwarded. Counted, never read as approvals that traded."""
    n = fw["n_rows"]
    return {"state": "NO ROWS" if n == 0 else "COLLECTING", "rows": n,
            "would_forward": fw["would_forward"], "forwarded": fw["forwarded"],
            "errors": fw["errors"], "modes": fw["modes"], "responses": fw["responses"],
            "floor": 20,
            "note": ("would-have-forwarded counts from the brain's shadow forwarder — not approvals "
                     "that traded; the proposal's phase 1 needs ≥ 20 of them read by a human"
                     if n else
                     "no mirrored brain row in the window carries v7_forward — either the forwarder "
                     "is off (its default) or the mirror does not append the record yet; NO ROWS is "
                     "said, not read as zero approvals")}


SENSOR_UNKNOWN = "UNKNOWN"


def sensor_of(p: dict) -> str:
    """v5.133 — the SENSOR that fed a v7 decision, as v7 named it in
    `sensor_system` (BSv18, BSmt5, AUTOLIVE — v7 main 7bd272c). Absent =
    UNKNOWN, never inferred from the route: a pine_mirror row without the
    word is not called Pine's. Pine and the MT5 sensor are two instruments;
    their rows sit in two cells however they were routed."""
    v = str((p or {}).get("sensor_system") or "").strip()
    return v or SENSOR_UNKNOWN


def cells(db: Session, since, until) -> dict:
    """v7's decisions and fills in the window, BY ROUTE × ENGINE × SENSOR,
    n per cell. The only keys that cross cells are labelled as counts of
    rows, never as a population statistic."""
    decisions = _v7_decisions(db, since, until)
    per: dict[str, dict] = {}

    def cell(route, engine="", sensor=SENSOR_UNKNOWN):
        # v5.116 — ROUTE C is cut BY ENGINE: two engines are two populations
        # (a second registered engine must never pool with auto-live-v1).
        # v5.133 — and BY SENSOR: a BSmt5-born row never shares a cell with
        # a BSv18-born one, whatever door it came through.
        return per.setdefault((route, engine, sensor), {
            "route": route, "engine": engine, "sensor": sensor, "n": 0, "statuses": Counter(), "traded": 0,
            "gate_refusals": 0, "mode_refusals": 0, "invalid_refusals": 0,
            "duplicates": 0, "with_decision_id": 0, "symbols": set(),
            "fills": 0, "closed": 0, "net": 0.0, "by_symbol": {}})

    def sym(c, symbol):
        # v5.118 — the symbol cut inside the cell: a split sample is a smaller
        # sample, and the cell that answers "does ETH earn" is this one
        return c["by_symbol"].setdefault(symbol or "?", {
            "symbol": symbol or "?", "n": 0, "traded": 0, "fills": 0, "closed": 0, "net": 0.0})

    route_by_sid: dict[str, tuple] = {}    # every spelling of a signal id → (route, engine, sensor)
    for e in decisions:
        p = e.raw_payload or {}
        r = route_of(p)
        eng = engine_of(p) if r == ROUTE_INDEPENDENT else ""
        sen = sensor_of(p)
        c = cell(r, eng, sen)
        c["n"] += 1
        c["statuses"][e.status or "?"] += 1
        c["symbols"].add(e.symbol)
        sc = sym(c, e.symbol)
        sc["n"] += 1
        kind = _refusal_kind(e.reason)
        if e.status in TRADED:
            c["traded"] += 1
            sc["traded"] += 1
        if kind in ("mode", "invalid"):
            c["gate_refusals"] += 1
            c["mode_refusals" if kind == "mode" else "invalid_refusals"] += 1
        if kind == "duplicate":
            c["duplicates"] += 1
        if candidate_id(p):
            c["with_decision_id"] += 1
        # a traded row's route names the fill's population; a refused
        # copy of the same alert does not overwrite it
        for sp in spellings(e.signal_ref):
            if e.status in TRADED or sp not in route_by_sid:
                route_by_sid[sp] = (r, eng, sen)
    # fills: broker rows attributed (attribution-v1: ticket or comment,
    # never symbol/direction) to a signal v7 decided on
    trades = (db.query(Trade)
              .filter(Trade.open_time >= since, Trade.open_time <= until,
                      Trade.signal_id.isnot(None)).all())
    sig_rows = {s.id: s for s in db.query(Signal)
                .filter(Signal.id.in_([t.signal_id for t in trades])).all()} if trades else {}
    n_fills = 0
    for t in trades:
        s = sig_rows.get(t.signal_id)
        if s is None:
            continue
        key = next((route_by_sid[sp] for sp in spellings(s.signal_id) if sp in route_by_sid), None)
        if key is None:
            if s.system != "v7":
                continue                     # a v18 fill is not v7's population
            key = (UNKNOWN, "", SENSOR_UNKNOWN)
        c = cell(*key)
        sc = sym(c, t.symbol or s.symbol)
        c["fills"] += 1
        sc["fills"] += 1
        n_fills += 1
        if t.status == "closed":
            net = (t.profit or 0.0) + (t.commission or 0.0) + (t.swap or 0.0)
            c["closed"] += 1
            c["net"] = round(c["net"] + net, 2)
            sc["closed"] += 1
            sc["net"] = round(sc["net"] + net, 2)
    order = {r: i for i, r in enumerate(ROUTES)}
    rows = sorted(per.values(), key=lambda c: (order.get(c["route"], 9), c["route"], c["engine"], c["sensor"]))
    for c in rows:
        c["statuses"] = dict(c["statuses"])
        c["symbols"] = ", ".join(sorted(x for x in c["symbols"] if x)[:8])
        syms = sorted(c["by_symbol"].values(), key=lambda r: (-r["fills"], -r["n"], r["symbol"]))
        if c["route"] == ROUTE_INDEPENDENT:
            rec = paper_record(db, c["engine"], [r["symbol"] for r in syms])
            for r in syms:
                r["paper"] = rec[r["symbol"]]
        c["by_symbol"] = syms
        c["floor"] = ("" if c["fills"] >= 20 else
                      f"n={c['fills']} fills — under the Evidence Law floor, this cell decides nothing")
    return {"rows": rows, "n_decisions": len(decisions), "n_fills": n_fills,
            "note": ("one row per route the bot named, per ENGINE inside independent_bot "
                     "(UNSTATED = the record names none), and per SENSOR the bot named in "
                     "sensor_system (BSv18 · BSmt5 · AUTOLIVE; absent = UNKNOWN, never inferred "
                     "from the route); UNKNOWN is the bot that said nothing, "
                     "never pine; gate refusals split into BY MODE (the other Pine-fed route, the "
                     "control sample) and INVALID (a payload that failed the gate's validation — "
                     "the gate working, not an error); fills join by ticket or comment "
                     "(attribution-v1), route from the traded decision row; closed net is account "
                     "money, not R")}


def paper_record(db: Session, engine: str, symbols: list[str]) -> dict:
    """Per symbol, the resolved paper-lane record the engine was earned on:
    n resolved candidates and their summed gross R. NO RECORD when the lane
    never resolved a candidate on that symbol; UNMAPPED when the engine has
    no known lane (a second engine arrives with its own evidence, not
    auto-v1's)."""
    lane = PAPER_LANE_OF.get((engine or "").lower())
    out = {}
    if not symbols:
        return out
    if lane is None:
        return {s: {"lane": "", "n": 0, "net_r": None, "state": "UNMAPPED",
                    "note": f"no paper lane is mapped to engine {engine or UNSTATED!r}"} for s in symbols}
    rows = (db.query(LaneObservation.symbol, LaneObservation.outcome_r)
            .filter(LaneObservation.engine == lane, LaneObservation.symbol.in_(symbols),
                    LaneObservation.decision != "WAIT", LaneObservation.evaluated_at.isnot(None),
                    LaneObservation.outcome.notin_(PAPER_RESOLVED_EXCLUDED)).all())
    acc: dict[str, dict] = {s: {"n": 0, "r": 0.0} for s in symbols}
    for s, r in rows:
        a = acc.setdefault(s, {"n": 0, "r": 0.0})
        a["n"] += 1
        a["r"] += float(r or 0.0)
    for s in symbols:
        n, r = acc[s]["n"], round(acc[s]["r"], 2)
        if n == 0:
            out[s] = {"lane": lane, "n": 0, "net_r": None, "state": "NO RECORD",
                      "note": f"{lane} never resolved a candidate on {s} — this symbol trades with no record"}
        else:
            out[s] = {"lane": lane, "n": n, "net_r": r,
                      "state": "RECORD" if n >= 20 else "THIN",
                      "note": (f"{lane} paper book: n={n} resolved, gross {r:+.2f}R"
                               + ("" if n >= 20 else " — under the Evidence Law floor"))}
    return out


def route_b_join(decisions: list[DecisionEvent], fw: dict, db: Session, since, until) -> dict:
    """The three-way join for ROUTE B as numbers: v7's council_forward
    rows → brain forward record (by council_decision_id) → Pine alert
    (by signal id, any spelling). And the reverse: forwards the brain
    says it posted that v7 never answered with a decision."""
    forwards = [e for e in decisions if route_of(e.raw_payload) == ROUTE_COUNCIL]
    by_id = fw["by_id"]
    brain_ids = set()
    for s in (db.query(Signal.signal_id, Signal.raw_payload, Signal.system)
              .filter(Signal.created_at >= since - timedelta(hours=24), Signal.created_at <= until).all()):
        if s.system == "v7":
            continue
        brain_ids |= spellings(s.signal_id) | spellings((s.raw_payload or {}).get("pine_signal_id"))
    with_id = brain_matched = pine_matched = three_way = 0
    seen_ids = set()
    for e in forwards:
        did = candidate_id(e.raw_payload)
        if did:
            with_id += 1
            seen_ids.add(did)
        b = did in by_id
        p = bool(spellings(e.signal_ref) & brain_ids)
        brain_matched += b
        pine_matched += p
        three_way += (b and p)
    unanswered = [did for did, r in by_id.items() if r["forwarded"] and did not in seen_ids]
    n = len(forwards)
    return {"n": n, "with_decision_id": with_id, "brain_matched": brain_matched,
            "pine_matched": pine_matched, "three_way": three_way,
            "rate": f"{three_way}/{n}" if n else "0/0",
            "unanswered_forwards": len(unanswered), "unanswered_ids": unanswered[:10],
            "note": ("counts, not a colour: a council_forward decision closes its join when its "
                     "council_decision_id is a brain v7_forward.decision_id in the window AND its "
                     "signal id is a brain row's; an unanswered forward is one the brain says it "
                     "posted and v7 posted no decision for")}


def findings(gate: dict, cel: dict, join: dict, decisions: list[DecisionEvent], fw: dict) -> list[dict]:
    """Soak vocabulary: kind · ref · detail · explained (False = open,
    None = the stored rows cannot separate two explanations)."""
    out: list[dict] = []
    by_id = fw["by_id"]
    for e in decisions:
        p = e.raw_payload or {}
        r = route_of(p)
        if r.startswith("UNRECOGNISED"):
            out.append({"kind": "unrecognised_route", "ref": e.signal_ref or f"#{e.id}",
                        "detail": f"v7 row claims route={p.get('route')!r}, not one of {', '.join(ROUTES)}",
                        "explained": False})
        if r != ROUTE_COUNCIL:
            continue
        did = candidate_id(p)
        kind = _refusal_kind(e.reason)
        if kind == "invalid":
            # the gate refused a forward whose approval failed validation and the
            # reason text says why (confirmed intended, bot side 2026-10-10): a
            # missing or malformed id on such a row is the gate working, and an
            # id the brain never built cannot match a brain row. Counted in the
            # cell as INVALID; not a finding.
            continue
        if not did:
            out.append({"kind": "forward_without_id", "ref": e.signal_ref or f"#{e.id}",
                        "detail": (f"council_forward row ({e.status}) carries no council_decision_id "
                                   "although the gate did not refuse it as invalid — the ROUTE B "
                                   "join key is missing on the record"),
                        "explained": False})
        elif did not in by_id:
            out.append({"kind": "forward_unmatched", "ref": did,
                        "detail": (f"v7 {e.status} a council_forward for {e.symbol} with decision_id {did}, "
                                   "and no mirrored brain row in the window carries that v7_forward.decision_id "
                                   "— the mirror may not append the record yet, or the brain never built it"),
                        "explained": None})
    for did in join["unanswered_ids"]:
        out.append({"kind": "forward_unanswered", "ref": did,
                    "detail": ("the brain says it posted this council_forward to v7 and v7 posted no "
                               "decision carrying it — undelivered, or refused before the record"),
                    "explained": None})
    traded = {c["route"]: c["traded"] for c in cel["rows"]}
    if traded.get(ROUTE_PINE) and traded.get(ROUTE_COUNCIL):
        out.append({"kind": "two_routes_traded", "ref": "window",
                    "detail": (f"pine_mirror traded {traded[ROUTE_PINE]} and council_forward traded "
                               f"{traded[ROUTE_COUNCIL]} in the same window; the gate lets one route "
                               "through at a time, so either the mode changed inside the window (a logged "
                               "human .env change) or a copy got past the gate — the rows cannot say which"),
                    "explained": None})
    if gate["mode"] == "invalid" and any(c["traded"] for c in cel["rows"]):
        out.append({"kind": "gate_invalid_yet_traded", "ref": "heartbeat",
                    "detail": ("the fresh heartbeat reports source_gate=invalid (everything refused) and "
                               "the window holds traded v7 rows — the rows may predate the setting"),
                    "explained": None})
    return out


def _is_pine(rp: dict, system: str = "") -> bool:
    """A row the SENSOR produced: on one of the two Pine-fed arms (v18 / v7
    by the ingest's own normaliser — the metal/crypto EA posts `system`
    NQ-EA with a `fired_at` of its own and is NOT Pine), not the session
    caller, and carrying Pine's own version string or fire time. v5.125:
    the soak page read "Pine sensor HEARD · SOL NQ:SOLUSD…" from an EA row."""
    from app.routers.webhooks import normalize_system

    if str(rp.get("origin") or "").lower() == "session_caller":
        return False
    arm = normalize_system(str(system or rp.get("system") or ""))
    if arm not in ("v18", "v7"):
        return False
    ver = str(rp.get("pine_ver") or "").strip().lower()
    if ver and ver != "session_caller":
        return True
    return rp.get("fired_at") not in (None, "", 0)


def _is_session_caller(rp: dict) -> bool:
    return (str(rp.get("origin") or "").lower() == "session_caller"
            or str(rp.get("pine_ver") or "").lower() == "session_caller")


def alerts_expiry(db: Session, now: datetime | None = None) -> dict:
    """The TradingView alert expiry a HUMAN recorded (scripts/pine_alerts.py
    writes it with the actor to audit_log). Absent = UNKNOWN, said so: the
    platform cannot read TradingView, so it never guesses the date."""
    now = now or utcnow()
    raw = db.query(SystemSetting).filter_by(key=KEY_ALERTS_EXPIRE).first()
    by = db.query(SystemSetting).filter_by(key=KEY_ALERTS_BY).first()
    at = db.query(SystemSetting).filter_by(key=KEY_ALERTS_AT).first()
    out = {"expires_at": None, "days_left": None, "set_by": (by.value if by else ""),
           "set_at": (at.value if at else ""), "state": UNKNOWN,
           "note": ("no alert expiry recorded — TradingView alerts expire (two months on this "
                    "plan); record the date with scripts/pine_alerts.py so this counts down")}
    if raw is None or not raw.value:
        return out
    try:
        exp = _aware(datetime.fromisoformat(raw.value))
    except ValueError:
        return {**out, "note": f"pine_alerts_expire_at is unreadable ({raw.value!r}) — UNKNOWN"}
    days = (exp - now).total_seconds() / 86400
    state = "EXPIRED" if days <= 0 else "EXPIRING" if days <= ALERTS_WARN_DAYS else "VALID"
    return {**out, "expires_at": exp, "days_left": round(days, 1), "state": state,
            "note": (f"TradingView alerts recorded as valid until {exp.date()} (set by "
                     f"{out['set_by'] or 'unknown'}); "
                     + ("EXPIRED — every Pine alert is dead until they are recreated"
                        if state == "EXPIRED" else
                        f"{days:.0f} day(s) left — recreate them before then (the alert ceremony)"
                        if state == "EXPIRING" else f"{days:.0f} day(s) left"))}


def sensors(db: Session, now: datetime | None = None) -> dict:
    """WHO spoke last: the Pine sensor, the session caller, the independent
    engine. Three clocks, never one. A v18 row is not a Pine alert until its
    payload says so."""
    now = now or utcnow()

    def age_h(ts):
        return None if ts is None else round((now - _aware(ts)).total_seconds() / 3600, 1)

    from app.routers.webhooks import normalize_system

    pine = caller = mt5 = None
    for s in (db.query(Signal).order_by(Signal.created_at.desc()).limit(3000).all()):
        rp = s.raw_payload or {}
        if mt5 is None and normalize_system(s.system) == "mt5":
            mt5 = s                               # v5.132 — the third sensor, its own clock
        elif pine is None and _is_pine(rp, s.system):
            pine = s
        elif caller is None and _is_session_caller(rp):
            caller = s
        if pine is not None and caller is not None and mt5 is not None:
            break
    indep = (db.query(DecisionEvent).filter(DecisionEvent.system == "v7")
             .order_by(DecisionEvent.id.desc()).limit(3000).all())
    indep = next((e for e in indep if route_of(e.raw_payload) == ROUTE_INDEPENDENT), None)
    p_age = age_h(pine.created_at) if pine is not None else None
    # v5.125 — a negative age is a clock the platform disagrees with, never
    # a fresh word (two-witness law): name it, do not read it as HEARD
    p_state = ("NEVER HEARD" if pine is None else
               "CLOCK AHEAD" if p_age < -0.1 else
               "SILENT" if p_age > PINE_SILENT_AFTER_H else "HEARD")
    m_age = age_h(mt5.created_at) if mt5 is not None else None
    # v5.148 — the two-witness clock law on the sensor's OWN stamp: fired_at
    # ahead of the platform's receipt by more than ten minutes is a clock
    # fault (the twin EA writes TimeCurrent(), broker server time UTC+3,
    # where the contract wants TimeGMT()), said as CLOCK AHEAD with the
    # offset, never read as a fresh row
    m_skew_h = None
    if mt5 is not None and mt5.fired_at:
        m_skew_h = round((_aware(mt5.fired_at) - _aware(mt5.created_at)).total_seconds() / 3600, 2)
    m_state = ("NEVER HEARD" if mt5 is None else
               "CLOCK AHEAD" if (m_age < -0.1 or (m_skew_h is not None and m_skew_h > 0.17)) else
               "SILENT" if m_age > MT5_SILENT_AFTER_H else "HEARD")
    m_rp = (mt5.raw_payload or {}) if mt5 is not None else {}
    return {
        "mt5": {"state": m_state, "at": _aware(mt5.created_at) if mt5 else None, "age_h": m_age, "skew_h": m_skew_h,
                "fired_at": _aware(mt5.fired_at) if mt5 is not None and mt5.fired_at else None,
                "signal_id": mt5.signal_id if mt5 else "", "symbol": mt5.symbol if mt5 else "",
                "pine_ver": str(m_rp.get("pine_ver") or ""), "account": str(m_rp.get("account") or ""),
                "payload_schema": m_rp.get("payload_schema"), "silent_after_h": MT5_SILENT_AFTER_H,
                "note": ("the MT5 sensor (BSmt5) has never posted to this platform — the door is open "
                         "(contract §8, 2026-10-11); NEVER HEARD is not a finding until it has spoken once"
                         if mt5 is None else
                         f"the newest MT5-sensor row is stamped {m_skew_h if m_skew_h is not None else -m_age}h AHEAD of this clock — TimeCurrent() "
                         "(server time) in place of TimeGMT(); a clock fault, not a fresh row"
                         if m_state == "CLOCK AHEAD" else
                         f"last MT5-sensor row {m_age}h ago — beyond {MT5_SILENT_AFTER_H}h the sensor is SILENT: "
                         "check the terminal, the keep-alive task and the demo account before reading any "
                         "bot silence as a gate fault" if m_state == "SILENT" else
                         f"last MT5-sensor row {m_age}h ago")},
        "pine": {"state": p_state, "at": _aware(pine.created_at) if pine else None, "age_h": p_age,
                 "fired_at": _aware(pine.fired_at) if pine is not None and pine.fired_at else None,
                 "signal_id": pine.signal_id if pine else "", "symbol": pine.symbol if pine else "",
                 "pine_ver": str((pine.raw_payload or {}).get("pine_ver") or "") if pine else "",
                 "silent_after_h": PINE_SILENT_AFTER_H,
                 "note": ("the sensor has never spoken to this platform" if pine is None else
                          f"the newest Pine row is stamped {-p_age}h AHEAD of this clock — a clock fault on "
                          "the sender, not a fresh alert" if p_state == "CLOCK AHEAD" else
                          f"last Pine alert {p_age}h ago — beyond {PINE_SILENT_AFTER_H}h the sensor is "
                          "SILENT: check the TradingView alerts (expiry, a Pine save) before reading "
                          "any bot silence as a gate fault" if p_state == "SILENT" else
                          f"last Pine alert {p_age}h ago")},
        "session_caller": {"at": _aware(caller.created_at) if caller else None,
                           "age_h": age_h(caller.created_at) if caller else None,
                           "signal_id": caller.signal_id if caller else ""},
        "independent": {"at": _aware(indep.created_at) if indep else None,
                        "age_h": age_h(indep.created_at) if indep else None,
                        "engine": engine_of(indep.raw_payload) if indep else "",
                        "status": indep.status if indep else ""},
        "alerts": alerts_expiry(db, now),
        "law": ("a session-caller row under system v18 is NOT a Pine alert; the sensor's own "
                "clock is its pine_ver / fired_at, and silence on it is a finding, never a quiet "
                "market; the MT5 sensor (BSmt5) is a third sensor with its own clock and its own "
                "population — Pine and the EA are two instruments until the same bars give the same "
                "signals in both, so their results sit in two cells, never pooled"),
    }


def sensor_findings(sn: dict) -> list[dict]:
    out = []
    p, al = sn["pine"], sn["alerts"]
    if p["state"] == "SILENT":
        out.append({"kind": "pine_silent", "ref": p["signal_id"] or "pine",
                    "detail": (f"no Pine alert for {p['age_h']}h (last {p['symbol']} {p['signal_id']}, "
                               f"pine_ver {p['pine_ver'] or '?'}) — the sensor is silent; TradingView "
                               "alerts expire and a Pine save stops them; the session caller's rows "
                               "do not count"),
                    "explained": False})
    m = sn.get("mt5") or {}
    if m.get("state") == "SILENT":
        out.append({"kind": "mt5_silent", "ref": m.get("signal_id") or "mt5",
                    "detail": (f"no MT5-sensor row for {m['age_h']}h (last {m['symbol']} {m['signal_id']}, "
                               f"pine_ver {m.get('pine_ver') or '?'}) — the sensor is silent; the terminal, "
                               "its keep-alive task or the demo account is the thing to check"),
                    "explained": False})
    elif m.get("state") == "CLOCK AHEAD":
        out.append({"kind": "mt5_clock_ahead", "ref": m.get("signal_id") or "mt5",
                    "detail": m.get("note", ""), "explained": False})
    if al["state"] == "EXPIRED":
        out.append({"kind": "alerts_expired", "ref": str(al["expires_at"].date()),
                    "detail": f"the recorded TradingView alert expiry has passed ({al['note']})",
                    "explained": False})
    elif al["state"] == "EXPIRING":
        out.append({"kind": "alerts_expiring", "ref": str(al["expires_at"].date()),
                    "detail": al["note"], "explained": False})
    return out


def board(db: Session, since: datetime | None = None, until: datetime | None = None) -> dict:
    """The whole route picture for one window. FAULT-not-raise is the
    caller's job (soak.board wraps dimensions; the desk wraps this)."""
    until = until or utcnow()
    since = since or until - timedelta(hours=LOOKBACK_H)
    decisions = _v7_decisions(db, since, until)
    fw = _forwards(db, since, until)
    gate = gate_state(db)
    cel = cells(db, since, until)
    join = route_b_join(decisions, fw, db, since, until)
    # v5.125 — "who spoke last" is a NOW fact, whatever window the board
    # measures: the completed September soak printed the sensor at -553h
    # because it was aged against the window's end
    sn = sensors(db)
    return {"rule": RULE, "since": since, "until": until, "gate": gate, "cells": cel,
            "join": join, "shadow": shadow(fw), "sensors": sn,
            "findings": findings(gate, cel, join, decisions, fw) + sensor_findings(sn),
            "routes": ROUTES, "law": LAW}
