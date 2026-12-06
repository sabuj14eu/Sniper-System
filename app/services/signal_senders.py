"""📡 SIGNAL SENDERS (v5.230, rule `signal-senders-v1`) — GROUP S of `/sources`: one card per SENSOR that
posts signals to this platform, with what it sent and what became of what it sent. Read-only.

WHY THIS EXISTS. Shyam, 2026-11-24, looking at `/sources`: "there have 2 EA send signal to web. so that
performance i want to see, also i want to see card pine v18 … all different, because then we can take
their decision and update signalmesh for best performance." The page had a card per source of TRADES. Two
of the three senders were on it only through the trades an arm took on their alerts (A1 for Pine, A6 for the
MT5 EA sensor), and the third — the NQ-EA, the metal scalper that journals its own plans here — had no card
at all, though its rows have been arriving since 5.106.

WHAT A SENDER CARD IS. The sensor's own rows in `signals`, and nothing joined to them:
  S1  Pine v18 (sensor BSv18)   — rows under system `v18` that are not the session caller's
  S2  MT5 EA sensor (BSmt5)     — rows under system `mt5`
  S3+ NQ-EA — Shyam's NRTR EAs (metal, crypto, forex), one card per account mode (demo / real / not
      stated) — rows under system `NQ-EA`

ONE CELL, NEVER A POOL — the page's first law, applied here. A sensor fires several kinds of signal and each
kind is its own strategy (the constitution: PULLBACK is validated; SMART_SCALP's grades are anti-predictive).
So a sender card has NO headline win rate. Its top says what was SENT; the win rates are in its tables, one
line per signal type (or per plan kind) and one per instrument, each with its own count, interval and
Evidence word. No line is added to another, ranked, coloured or called best.

WHAT THE OUTCOME IS, AND IS NOT.
  - On a Pine or BSmt5 row the outcome (win / loss / be) is the word the BRAIN's journal sent for a signal
    it traded. A signal the council rejected has no outcome. So a line's win rate is "of the signals that
    were traded and closed", never the sensor's hit rate over everything it sent — and the card says how
    many had an outcome and how many did not.
  - On an NQ-EA row the outcome is the EA's own word for its own plan (`ea_performance`, unchanged): a win
    is "reached TP1", a loss is "hit SL" or a false break. The platform re-derives none of it from prices.
  - NO R IS STORED for any of them. Net and a MEASURED break-even are UNKNOWN. What a row does carry is its
    PLANNED reward-to-risk; the card prints the average of it and the win rate at which that plan would
    earn nothing, and labels both PLANNED — a plan is not a result, and costs are not in it.
The MONEY a sender's alerts earned is on the GROUP A cards (the council's account for Pine and BSmt5); a
sender card points there and adds nothing to it.

WHAT IT MUST NEVER DO. Decide, arm, gate or rank; pool two lines; print 0 for unknown; take the page down.
A fault while reading the senders is caught and shown as a named fault on the page (`fault`), because a
card only the box can draw has taken this page down before (5.218).
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.services.stats import JUDGE_N, LOW_SAMPLE_N, wilson_ci

RULE = "signal-senders-v1"
UNKNOWN = "UNKNOWN"
OUTCOMES = ("win", "loss", "be")
SYSTEM_PINE, SYSTEM_MT5, SYSTEM_EA = "v18", "mt5", "NQ-EA"

COSTS = ("UNKNOWN — a signal row carries a win or a loss, not what it paid or cost; no spread, commission or "
         "slippage is in any figure here")
SHAPE = {"id": "", "group": "S", "name": "", "technical": "", "born": UNKNOWN, "judged_by": UNKNOWN,
         "outcome_is": UNKNOWN, "costs": COSTS, "record": UNKNOWN, "see": "", "sent": 0, "first": None,
         "last": None, "days": 0, "statuses": [], "with_outcome": 0, "without_outcome": 0, "tables": [],
         "state": "", "note": "",
         # v5.256 — rows of this arm the brain only witnessed (shadow-v1). None = not counted: a card built
         # before this key, another sender's card, or a refused read. Never shown as zero.
         "shadow": None}
ROW_SHAPE = {"label": "", "sent": 0, "filled": None, "no_fill": None, "running": None, "n": 0, "wins": 0,
             "losses": 0, "flat": 0, "win_rate": None, "ci": None, "avg_rr": None, "planned_be": None,
             "evidence": "UNPROVEN", "reading": "", "false_break": None, "unknown": None}


def _when(ts) -> str | None:
    """A stored time as UTC ISO text, whether the database handed back a datetime or its text."""
    from datetime import datetime, timezone

    if ts is None:
        return None
    if isinstance(ts, str):
        try:
            ts = datetime.fromisoformat(ts.strip().replace(" ", "T", 1))
        except ValueError:
            return None
    ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc).isoformat()


def evidence_word(n: int) -> str:
    return "UNPROVEN" if n < LOW_SAMPLE_N else "EARLY" if n < JUDGE_N else "JUDGEABLE"


def planned_break_even(avg_rr) -> float | None:
    """The win rate at which a PLANNED reward-to-risk earns nothing, in percent: 1 / (1 + RR). A plan, not a
    result — a win is assumed to pay the first target in full and a loss the whole stop, and costs are left out."""
    if avg_rr is None or avg_rr <= 0:
        return None
    return round(100.0 / (1.0 + avg_rr), 1)


def line_reading(n: int, ci, planned_be) -> str:
    """One neutral sentence. It never says good or bad, and it names the yardstick as PLANNED."""
    if n == 0:
        return "no outcome on record — nothing is known in either direction"
    if n < LOW_SAMPLE_N:
        return f"under {LOW_SAMPLE_N} — the counts only; no reading is given"
    if ci is None or planned_be is None:
        return "no planned reward-to-risk on these rows, so the win rate has nothing to be read against"
    if ci[1] < planned_be:
        word = "the whole interval sits BELOW the planned break-even"
    elif ci[0] > planned_be:
        word = "the whole interval sits ABOVE the planned break-even"
    else:
        word = "the interval CONTAINS the planned break-even — the two cannot be separated"
    return word + ("" if n >= JUDGE_N else f" (EARLY: under {JUDGE_N}, not judged)")


def stat_row(label: str, sent: int, wins: int, losses: int, flat: int, rr_sum: float, rr_n: int,
             **more) -> dict:
    """One line of a table: its own sample. `n` is the rows with an outcome; a rate is None (UNKNOWN) at n = 0."""
    n = wins + losses + flat
    avg_rr = round(rr_sum / rr_n, 2) if rr_n else None
    be = planned_break_even(avg_rr)
    ci = list(wilson_ci(wins, n)) if n else None
    return {**ROW_SHAPE, "label": label, "sent": sent, "n": n, "wins": wins, "losses": losses, "flat": flat,
            "win_rate": round(wins / n * 100, 1) if n else None, "ci": ci, "avg_rr": avg_rr, "planned_be": be,
            "evidence": evidence_word(n), "reading": line_reading(n, ci, be), **more}


ID_PREFIX_NAMES = {"SS": "SMART_SCALP", "SC": "SESSION_CALLER"}       # the two the platform already documents (v7_view)


def family(type_word, signal_word, id_prefix=None) -> str:
    """A signal's type as its sender named it (`source_parity._family`, the same order): the payload's `type`,
    else its `signal` when that is a type word, else what either holds. BUY and SELL are a side, not a type.

    v5.232 — WHEN THE PAYLOAD NAMES NO TYPE, THE ID DOES. The brain's mirror of a Pine alert carries no `type` key
    at all (read on the box, 25 Nov: every one of 741 Pine signals fell on one line, UNKNOWN), but its signal id
    begins with the trigger's own letters — `PB-SELL-20261125103000`. That prefix is the sender's word, so it is
    printed as the sender wrote it: `PB- (id prefix)`. Only the two prefixes this platform already documents are
    spelled out; nothing else is translated here."""
    t, s = str(type_word or "").strip().upper(), str(signal_word or "").strip().upper()
    if t in ("PULLBACK", "SMART_SCALP", "MANUAL_GATE"):
        return t
    if s in ("PULLBACK", "SMART_SCALP"):
        return s
    if t:
        return t[:24]
    if s and s not in ("BUY", "SELL", "LONG", "SHORT"):
        return s[:24]
    pre = str(id_prefix or "").strip().upper()
    if 1 <= len(pre) <= 6 and pre.isalpha():
        return f"{ID_PREFIX_NAMES[pre]} (from id)" if pre in ID_PREFIX_NAMES else f"{pre}- (id prefix)"
    return UNKNOWN


def is_session_caller(origin, pine_ver) -> bool:
    return str(origin or "").lower() == "session_caller" or str(pine_ver or "").lower() == "session_caller"


# ── the readers ──────────────────────────────────────────────────────

def _id_prefix(db: Session):
    """The letters before the first dash of a signal id, taken out by the database. Two spellings, because the
    two databases this runs on name the function differently; the row-by-row reader is the fallback for both."""
    from app.models.trading import Signal

    if db.get_bind().dialect.name == "postgresql":
        return func.split_part(Signal.signal_id, "-", 1)
    return func.substr(Signal.signal_id, 1, func.instr(Signal.signal_id, "-") - 1)


def _grouped_rows(db: Session, system: str) -> list[tuple]:
    """(symbol, status, outcome, type, signal, origin, pine_ver, id prefix, day, n, Σ planned RR, rows with an RR,
    first, last) — ONE grouped read, the JSON keys taken out by the database so no payload leaves it."""
    from app.models.trading import Signal

    j = Signal.raw_payload
    type_w, signal_w = j["type"].as_string(), j["signal"].as_string()
    origin, pine_ver = j["origin"].as_string(), j["pine_ver"].as_string()
    prefix, day = _id_prefix(db), func.date(Signal.created_at)
    return (db.query(Signal.symbol, Signal.status, Signal.outcome, type_w, signal_w, origin, pine_ver, prefix, day,
                     func.count(Signal.id), func.sum(case((Signal.rr > 0, Signal.rr), else_=0.0)),
                     func.sum(case((Signal.rr > 0, 1), else_=0)), func.min(Signal.created_at),
                     func.max(Signal.created_at))
            .filter(Signal.system == system)
            .group_by(Signal.symbol, Signal.status, Signal.outcome, type_w, signal_w, origin, pine_ver, prefix, day).all())


def _streamed_rows(db: Session, system: str) -> list[tuple]:
    """The same tuples read row by row — the fallback when a database refuses the grouped read."""
    from app.models.trading import Signal

    out = []
    q = (db.query(Signal.symbol, Signal.status, Signal.outcome, Signal.rr, Signal.created_at, Signal.raw_payload,
                  Signal.signal_id)
         .filter(Signal.system == system).yield_per(2000))
    for symbol, status, outcome, rr, created, rp, sid in q:
        rp = rp if isinstance(rp, dict) else {}
        ok = rr is not None and rr > 0
        sid = str(sid or "")
        out.append((symbol, status, outcome, rp.get("type"), rp.get("signal"), rp.get("origin"), rp.get("pine_ver"),
                    sid.split("-", 1)[0] if "-" in sid else "",
                    str(created)[:10], 1, float(rr) if ok else 0.0, 1 if ok else 0, created, created))
    return out


def _acc() -> dict:
    return {"sent": 0, "wins": 0, "losses": 0, "flat": 0, "rr_sum": 0.0, "rr_n": 0}


def _add(cell: dict, n: int, outcome: str, rr_sum: float, rr_n: int) -> None:
    cell["sent"] += n
    if outcome == "win":
        cell["wins"] += n
    elif outcome == "loss":
        cell["losses"] += n
    elif outcome == "be":
        cell["flat"] += n
    if outcome in OUTCOMES:                    # the planned RR of the rows that were traded and closed
        cell["rr_sum"] += rr_sum
        cell["rr_n"] += rr_n


JUDGED_BY_COUNCIL = "the v18 brain's council — a signal it rejected has no outcome at all"
OUTCOME_FROM_BRAIN = ("the brain's own journal word for a signal it traded (win / loss / be), mirrored here; the "
                      "platform derives none of it")
RECORD_OF_BRAIN = ("a forward record of what the sensor sent, kept by this platform as the rows arrived; the outcome "
                   "words arrive later from the brain")


def build_brain_sender(rows: list[tuple], *, card_id: str, name: str, technical: str, born: str, see: str,
                       skip_session_caller: bool, judged_by: str = JUDGED_BY_COUNCIL,
                       outcome_is: str = OUTCOME_FROM_BRAIN, record: str = RECORD_OF_BRAIN) -> dict:
    """Pure: the grouped tuples of one system in, its sender card out. The three sentences about who decides and
    whose word an outcome is are the SENDER's own — given by the caller, never shared between two senders."""
    by_type: dict = defaultdict(_acc)
    by_symbol: dict = defaultdict(_acc)
    statuses: dict = defaultdict(int)
    days, sent, with_outcome = set(), 0, 0
    first = last = None
    for symbol, status, outcome, type_w, signal_w, origin, pine_ver, id_prefix, day, n, rr_sum, rr_n, lo, hi in rows:
        if skip_session_caller and is_session_caller(origin, pine_ver):
            continue
        n, out = int(n or 0), str(outcome or "").lower()
        sent += n
        statuses[str(status or "(no status)")] += n
        with_outcome += n if out in OUTCOMES else 0
        days.add(str(day)[:10])
        lo, hi = _when(lo), _when(hi)
        first = lo if first is None or (lo is not None and lo < first) else first
        last = hi if last is None or (hi is not None and hi > last) else last
        _add(by_type[family(type_w, signal_w, id_prefix)], n, out, float(rr_sum or 0.0), int(rr_n or 0))
        _add(by_symbol[str(symbol or UNKNOWN)], n, out, float(rr_sum or 0.0), int(rr_n or 0))

    def table(title, cells):
        return {"title": title, "kind": "brain",
                "rows": [stat_row(k, **v) for k, v in sorted(cells.items(), key=lambda kv: (-kv[1]["sent"], kv[0]))]}

    return {**SHAPE, "id": card_id, "name": name, "technical": technical, "born": born,
            "judged_by": judged_by, "outcome_is": outcome_is, "record": record,
            "see": see, "sent": sent, "first": first, "last": last, "days": len(days),
            "statuses": sorted(statuses.items(), key=lambda kv: (-kv[1], kv[0])),
            "with_outcome": with_outcome, "without_outcome": sent - with_outcome,
            "state": "POSTED" if sent else "NEVER POSTED",
            "note": "" if sent else "no row from this sender has ever arrived — the door exists and is silent",
            "tables": [table("by signal type — each line its own sample", by_type),
                       table("by instrument — each line its own sample", by_symbol)] if sent else []}


def shadow_count(db: Session, system: str) -> int | None:
    """v5.256 — rows of one arm the brain only WITNESSED (shadow-v1: `decision_path` gate:ShadowGate, or
    `rejected_by` ShadowGate). They sit inside the status word `rejected` and are not refusals on merit. None when
    the database refuses the read — NOT COUNTED, never zero."""
    from sqlalchemy import or_

    from app.models.trading import Signal
    from app.services.brain_door import SHADOW_GATE, SHADOW_PATH

    j = Signal.raw_payload
    try:
        return int(db.query(func.count(Signal.id))
                   .filter(Signal.system == system,
                           or_(func.lower(j["decision_path"].as_string()) == SHADOW_PATH,
                               func.lower(j["rejected_by"].as_string()) == SHADOW_GATE)).scalar() or 0)
    except Exception:                              # noqa: BLE001
        db.rollback()
        return None


def _ea_grouped_rows(db: Session) -> list[tuple]:
    """(symbol, payload symbol, plan_kind, grade, payload tf, plan_status, payload status, payload outcome,
    account_mode, ea_version, magic, day, n, Σ planned RR, rows with an RR, first, last) — ONE grouped read. The EA posts
    thousands of plans a month (11,635 in thirty days on 24 Nov), so its payloads are not brought out one by one."""
    from app.models.trading import Signal

    j = Signal.raw_payload
    keys = [j[k].as_string() for k in ("symbol", "plan_kind", "tf", "plan_status", "status", "outcome", "account_mode",
                                        "ea_version", "magic")]
    day = func.date(Signal.created_at)
    cols = [Signal.symbol, keys[0], keys[1], Signal.grade, *keys[2:], day]
    return (db.query(*cols, func.count(Signal.id), func.sum(case((Signal.rr > 0, Signal.rr), else_=0.0)),
                     func.sum(case((Signal.rr > 0, 1), else_=0)), func.min(Signal.created_at), func.max(Signal.created_at))
            .filter(Signal.system == SYSTEM_EA).group_by(*cols).all())


def _ea_streamed_rows(db: Session) -> list[tuple]:
    """The same tuples read row by row — the fallback when a database refuses the grouped read."""
    from app.models.trading import Signal

    out = []
    q = (db.query(Signal.symbol, Signal.grade, Signal.rr, Signal.created_at, Signal.raw_payload)
         .filter(Signal.system == SYSTEM_EA).yield_per(2000))
    for symbol, grade, rr, created, rp in q:
        p = rp if isinstance(rp, dict) else {}
        ok = rr is not None and rr > 0

        def word(k):
            return None if p.get(k) is None else str(p.get(k))

        out.append((symbol, word("symbol"), word("plan_kind"), grade, word("tf"), word("plan_status"), word("status"),
                    word("outcome"), word("account_mode"), word("ea_version"), word("magic"), str(created)[:10], 1,
                    float(rr) if ok else 0.0, 1 if ok else 0, created, created))
    return out


def build_ea_senders(rows: list[tuple]) -> list[dict]:
    """Pure: the grouped tuples of the NQ-EA in, one card per account mode out. A plan's fate is read by
    `ea_performance._fold_final` — the EA's own status words, unchanged — once per group and counted n times."""
    from app.services import ea_performance as EA

    def fold(cell, payload, n, rr_sum, rr_n):
        one = EA._empty_cell()
        EA._fold_final(one, payload)                       # the read model's own classification, on the group's words
        for k, v in one.items():
            if k not in ("rr_sum", "rr_n"):
                cell[k] += v * n
        cell["rr_sum"] += rr_sum
        cell["rr_n"] += rr_n

    modes: dict = {}
    for (symbol, p_symbol, plan_kind, grade, p_tf, plan_status, p_status, p_outcome, account_mode, ea_version, magic,
         day, n, rr_sum, rr_n, lo, hi) in rows:
        n, rr_sum, rr_n = int(n or 0), float(rr_sum or 0.0), int(rr_n or 0)
        payload = {"plan_kind": plan_kind, "grade": grade, "tf": p_tf, "plan_status": plan_status, "status": p_status,
                   "outcome": p_outcome}
        mode = str(account_mode or "not stated").lower()
        m = modes.setdefault(mode, {"kinds": defaultdict(EA._empty_cell), "symbols": defaultdict(EA._empty_cell),
                                    "eas": defaultdict(EA._empty_cell), "statuses": defaultdict(int), "days": set(),
                                    "first": None, "last": None, "versions": set()})
        fold(m["kinds"][EA.kind_of(payload)], payload, n, rr_sum, rr_n)
        fold(m["symbols"][str(p_symbol or symbol or UNKNOWN)], payload, n, rr_sum, rr_n)
        # one EA per magic number (the metal, crypto and forex EAs post under this one system word); the number
        # is printed as the row gave it — which EA carries which number is the EA's own setting, not known here
        ea_word = (f"magic {str(magic).split('.')[0]}" if magic not in (None, "") else "magic not stated") + (
            f" · EA {str(ea_version)[:16]}" if ea_version else "")
        fold(m["eas"][ea_word], payload, n, rr_sum, rr_n)
        m["statuses"][str(plan_status or p_status or "(no status)")] += n
        m["days"].add(str(day)[:10])
        lo, hi = _when(lo), _when(hi)
        m["first"] = lo if m["first"] is None or (lo is not None and lo < m["first"]) else m["first"]
        m["last"] = hi if m["last"] is None or (hi is not None and hi > m["last"]) else m["last"]
        if ea_version:
            m["versions"].add(str(ea_version)[:24])

    def line(label, c):
        return stat_row(label, c["armed"], c["win"], c["loss"], 0, c["rr_sum"], c["rr_n"], filled=c["filled"],
                        no_fill=c["no_fill"], running=c["running"], false_break=c["false_break"],
                        unknown=c["unknown"])

    cards = []
    for i, (mode, m) in enumerate(sorted(modes.items()), start=3):
        sent = sum(c["armed"] for c in m["kinds"].values())
        closed = sum(c["win"] + c["loss"] for c in m["kinds"].values())

        def table(title, cells):
            return {"title": title, "kind": "ea",
                    "rows": [line(k, c) for k, c in sorted(cells.items(), key=lambda kv: (-kv[1]["armed"], kv[0]))]}

        cards.append({**SHAPE, "id": f"S{i}", "name": f"NQ-EA · the NRTR EAs (metal, crypto, forex) · {mode.upper()} account",
                      "technical": (f"signals under system NQ-EA · account_mode {mode} · counted by PLANS (one signal_id "
                                    f"is one plan){' · EA ' + ' / '.join(sorted(m['versions'])) if m['versions'] else ''}"),
                      "born": ("an Expert Advisor's own plan on its MT5 terminal (QML, pullback, NY trap, radar, scalp) — "
                               "Shyam's NRTR EAs, which run outside the brain, v7 and every gate of this system"),
                      "judged_by": "nobody on this platform — each EA arms, places and closes its own plans",
                      "outcome_is": ("the EA's own word for its own plan: a win is 'reached TP1' (or 'reached TP'), a loss "
                                     "is 'hit SL' or a FALSE BREAK; a plan that never filled is neither"),
                      "record": ("a forward record journaled by the EA event by event and mirrored here; the same plan "
                                 "is posted again on every event, and the last post is the row"),
                      "see": ("its trades are not on a GROUP A card: this platform joins no ticket to an NQ-EA plan, so "
                              "money is UNKNOWN here"
                              + (" — and this card's plans are on a REAL account by the EA's own word, not a demo one"
                                 if mode == "real" else "")),
                      "sent": sent, "first": m["first"], "last": m["last"], "days": len(m["days"]),
                      "statuses": sorted(m["statuses"].items(), key=lambda kv: (-kv[1], kv[0])),
                      "with_outcome": closed, "without_outcome": sent - closed, "state": "POSTED",
                      "tables": [table("by plan kind — each line its own strategy and its own sample", m["kinds"]),
                                 table("by EA — each line one Expert Advisor (its magic number and version)", m["eas"]),
                                 table("by instrument — each line its own sample", m["symbols"])]})
    if not cards:
        cards.append({**SHAPE, "id": "S3", "name": "NQ-EA · the NRTR EAs (metal, crypto, forex)",
                      "technical": "signals under system NQ-EA", "state": "NEVER POSTED",
                      "born": "the Expert Advisor's own plan on its MT5 terminal",
                      "judged_by": "nobody on this platform", "record": "no row has arrived",
                      "note": "no row from this sender has ever arrived — the door exists and is silent"})
    return cards


def compute(db: Session) -> dict:
    """GROUP S for the snapshot. Never raises: a fault is a named fault on the page, not a 500 and not zeros."""
    def brain_rows(system):
        try:
            return _grouped_rows(db, system)
        except Exception:                          # noqa: BLE001 — a dialect that refuses the grouped read
            db.rollback()
            return _streamed_rows(db, system)

    try:
        cards = [
            build_brain_sender(brain_rows(SYSTEM_PINE), card_id="S1", name="Pine v18 (sensor BSv18)",
                               technical="signals under system v18 · the session caller's rows left out · counted by signals",
                               born="a TradingView Pine alert (BrotherSniperULTIMATE), mirrored by the brain as it judged it",
                               see=("what the council's account EARNED on these alerts, in money, is card A1; what v7 "
                                    "earned on the forwarded ones is A2 and A4"),
                               skip_session_caller=True),
            build_brain_sender(brain_rows(SYSTEM_MT5), card_id="S2", name="MT5 EA sensor (BSmt5)",
                               technical="signals under system mt5 · counted by signals",
                               born=("the twin EA on its own MT5 terminal. It posts its own events straight to this "
                                     "platform — fired, placed, executed, rejected, closed — not to the brain"),
                               see="what an arm EARNED on these alerts, in money, is card A6",
                               skip_session_caller=False,
                               # v5.232 — this sender's OWN sentences. 5.230 printed the council's here, and the
                               # EA does not go through the council (OPEN_ITEMS, 14 Oct: "it posts to the
                               # platform, not the brain"; on the box its status words are cancelled / closed /
                               # pending — its own).
                               judged_by=("nobody on this platform — the EA posts its own events; the council "
                                          "does not judge these rows"),
                               outcome_is=("the EA's own word on its own row (win / loss / be) — not the brain's "
                                           "journal; the platform derives none of it"),
                               record=("a forward record journaled by the EA event by event and mirrored here; its "
                                       "rows carry no planned reward-to-risk, so no break-even can be read")),
        ]
        for c in cards:                            # v5.256 — S1 and S2 are the two arms the brain mirrors
            arm = {"S1": SYSTEM_PINE, "S2": SYSTEM_MT5}.get(c.get("id"))
            if arm:
                c["shadow"] = shadow_count(db, arm)
        try:
            ea = _ea_grouped_rows(db)
        except Exception:                          # noqa: BLE001 — a dialect that refuses the grouped read
            db.rollback()
            ea = _ea_streamed_rows(db)
        cards.extend(build_ea_senders(ea))
        return {"rule": RULE, "cards": cards, "fault": ""}
    except Exception as exc:                       # noqa: BLE001
        db.rollback()
        return {"rule": RULE, "cards": [], "fault": f"{type(exc).__name__}: {str(exc)[:160]}"}


def complete(card: dict) -> dict:
    """Every key the page reads, whoever built the card and whenever it was cached."""
    card = {**SHAPE, **(card or {})}
    card["tables"] = [{"title": t.get("title", ""), "kind": t.get("kind", "brain"),
                       "rows": [{**ROW_SHAPE, **r} for r in (t.get("rows") or [])]} for t in (card.get("tables") or [])]
    return card
