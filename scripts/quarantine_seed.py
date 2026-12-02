"""🧪 Take the development seeder's fabricated rows OUT of the live journal — without losing them (v5.241, audit DB-17).

WHY THIS EXISTS. `scripts.seed` was once run against production. It left 80 fabricated signals
(`SIG-YYYYMMDD-NNNN`) and 53 fabricated trades with a hard-coded win rate (tickets 90000000…90000079) in the
real journal of a real account; every performance page that reads the journal counts them. Since 5.239 the
seeder refuses production. The rows are still there. This tool moves them into `quarantined_rows`.

WHAT IT DOES. Without flags it only READS and prints: the selection rule, the signals by system and status, the
trades by account and system with wins and profit, every dependent row it would move with them, the seeder's
other fabrications (calendar events, server nodes, brokers — reported, not moved), and whether the totals guard
would pass.

    docker compose exec -T app python -m scripts.quarantine_seed

THE SELECTION IS A CONJUNCTION. A signal is selected only if its id is `^SIG-[0-9]{8}-[0-9]{4}$` AND it was
created before 2026-07-26 UTC AND (it has no trade, or EVERY trade linked to it has a ticket `^900000[0-9]{2}$`).
A trade is selected only if it is linked to a selected signal AND its ticket has that shape. Nothing else can be
selected: there is no flag that widens the rule.

IT REFUSES ANYTHING IT DID NOT EXPECT. Before applying it recomputes the totals and refuses unless they equal
the ones witnessed on production on 2026-12-01 (80 signals as 31/21/22/6, 53 trades, +1583.97, one account,
row 4) — or the ones the operator passes from the dry run he has JUST read:
`--expect-signals N --expect-trades M --expect-profit X`. It also refuses if a row that is NOT selected points
at a selected one (a session candidate linked to a seed signal), because it never edits a row it does not move.

It changes nothing without ALL of: --apply, --yes, --actor NAME, and --dump-file pointing at a database backup
the container can see, written in the last few hours (the same check as scripts.purge_users). Then, in ONE
transaction: every selected row and every dependent row is copied whole into `quarantined_rows`, deleted from
its live table, and three checks run before the commit — the archive holds exactly the rows selected, the live
tables hold none of them, the account's other trades still sum to what they summed to before. One failed check
rolls everything back and names itself. One `seed_quarantine` audit row records the batch and the counts.

IT CAN BE UNDONE. `--restore BATCH` puts a batch back from the archive (same flags, same transaction
discipline; it refuses if any primary key is taken). The archive rows stay — the table is append-only.

`--with-events` also moves the four seeded calendar events (and the reaction rows measured from them). The five
seeded server nodes and three seeded brokers are NEVER touched here: the pages already judge them STALE/UNKNOWN.
"""
from __future__ import annotations

import argparse
import re
import secrets
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import JSON, Date, DateTime, String, cast, delete, func, insert, inspect, null, or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.platform import Broker, Notification, QuarantinedRow, ServerNode, WebhookLog
from app.models.trading import (
    DecisionEvent,
    DeskMessage,
    EconomicEvent,
    EventReaction,
    MacroReaction,
    MT5Account,
    SessionCandidate,
    Signal,
    SignalAttribution,
    SignalEvent,
    Trade,
)
from app.models.user import AuditLog, utcnow
from app.services.backup_gate import DEFAULT_MAX_AGE_H, check_dump

TOOL = "script:quarantine_seed"
REASON = "audit DB-17: fabricated by scripts.seed, run once against production (2026-07-25)"

# ---- the selection rule (no argument changes any of these) -------------------------------------------------
SEED_SIGNAL_ID = re.compile(r"SIG-[0-9]{8}-[0-9]{4}")       # matched with fullmatch
SEED_TICKET = re.compile(r"900000[0-9]{2}")                 # matched with fullmatch
SEED_CUTOFF = datetime(2026, 7, 26, tzinfo=timezone.utc)    # a selected signal was created strictly before this

# ---- what was WITNESSED on production, and when ------------------------------------------------------------
WITNESSED_ON = "2026-12-01"          # the owner's own read-only query on the box
WITNESSED_SIGNALS = 80
WITNESSED_BY_SYSTEM_STATUS = {("v18", "approved"): 31, ("v18", "rejected"): 21,
                              ("v7", "approved"): 22, ("v7", "rejected"): 6}
WITNESSED_TRADES = 53
WITNESSED_PROFIT = Decimal("1583.97")
WITNESSED_ACCOUNT_ID = 4             # mt5_accounts row "V18-AI"

# ---- the seeder's other fabrications (scripts/seed.py) -----------------------------------------------------
# title -> (hours after the seed run, impact, currency). event_time = seed second + hours, so each row's
# event_time MINUS its hours lands on the same instant: the seed run, 2026-07-25 17:51 UTC.
SEED_EVENTS = {"US CPI": (26, "high", "USD"), "FOMC Statement": (50, "high", "USD"),
               "ECB Rate Decision": (74, "medium", "EUR"), "US NFP": (120, "high", "USD")}
SEED_RUN_MINUTE = datetime(2026, 7, 25, 17, 51, tzinfo=timezone.utc)
SEED_NODES = ("contabo-app-1", "contabo-brain", "redis-1", "pg-primary", "worker-1")
SEED_BROKERS = ("IC Markets", "Pepperstone", "FTMO")

# Dependency order. DELETE runs top to bottom (children first), RESTORE bottom to top (parents first).
T_SIGNALS, T_TRADES = Signal.__table__, Trade.__table__
DELETE_ORDER = [SignalEvent.__table__, DecisionEvent.__table__, SignalAttribution.__table__, DeskMessage.__table__,
                T_TRADES, T_SIGNALS, EventReaction.__table__, MacroReaction.__table__, EconomicEvent.__table__]
TABLES = {t.name: t for t in DELETE_ORDER}


class Failed(Exception):
    """A check inside the transaction did not hold: roll back and say which."""


def _utc(dt: datetime | None) -> datetime | None:
    """SQLite hands datetimes back naive; they were written as UTC."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _money(v) -> Decimal:
    return Decimal(str(v if v is not None else 0))


def _cents(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"))


def _chunks(items, n=500):
    items = list(items)
    for i in range(0, len(items), n):
        yield items[i:i + n]


def _rows_in(db, table, column, values, lock=False) -> list[dict]:
    out: list[dict] = []
    for chunk in _chunks(sorted(set(values))):
        q = select(table).where(column.in_(chunk)).order_by(table.c.id)
        if lock:
            q = q.with_for_update()
        out += [dict(r) for r in db.execute(q).mappings()]
    return out


def snapshot(table, row: dict) -> dict:
    """The whole row as JSON: every column of the table, datetimes and dates as ISO text."""
    out = {}
    for c in table.columns:
        v = row[c.name]
        out[c.name] = v.isoformat() if isinstance(v, (datetime, date)) else v
    return out


def unsnapshot(table, snap: dict) -> dict:
    """The inverse of `snapshot`, typed by the live column. A key the table no longer has is a refusal."""
    unknown = sorted(set(snap) - {c.name for c in table.columns})
    if unknown:
        raise Failed(f"the archived {table.name} row has column(s) {unknown} the live table does not have")
    out = {}
    for c in table.columns:
        if c.name not in snap:
            continue                                  # a column added after the quarantine keeps its default
        v = snap[c.name]
        if v is not None and isinstance(c.type, DateTime):
            v = datetime.fromisoformat(v)
        elif v is not None and isinstance(c.type, Date):
            v = date.fromisoformat(v)
        elif v is None and isinstance(c.type, JSON) and c.nullable:
            v = null()                                # SQL NULL, as the ORM wrote it — a bare None would store JSON 'null'
        out[c.name] = v
    return out


# ---------------------------------------------------------------------------------------------- selection
def build_plan(db, with_events: bool, lock: bool = False) -> dict:
    """Read everything the tool would move. Changes nothing. `lock` takes row locks (PostgreSQL) on the
    candidate signals and their trades so the rows cannot change between the snapshot and the delete."""
    q = select(T_SIGNALS).where(T_SIGNALS.c.signal_id.like("SIG-%")).order_by(T_SIGNALS.c.id)
    if lock:
        q = q.with_for_update()
    shaped = [dict(r) for r in db.execute(q).mappings() if SEED_SIGNAL_ID.fullmatch(r["signal_id"] or "")]
    old = [s for s in shaped if _utc(s["created_at"]) is not None and _utc(s["created_at"]) < SEED_CUTOFF]
    excluded = [(s["signal_id"], f"created {_utc(s['created_at']):%Y-%m-%d} — not before {SEED_CUTOFF:%Y-%m-%d}"
                 if s["created_at"] else "no created_at") for s in shaped if s not in old]

    linked = _rows_in(db, T_TRADES, T_TRADES.c.signal_id, [s["id"] for s in old], lock=lock)
    by_sig: dict[int, list[dict]] = {}
    for t in linked:
        by_sig.setdefault(t["signal_id"], []).append(t)
    signals, trades = [], []
    for s in old:
        mine = by_sig.get(s["id"], [])
        real = [t for t in mine if not SEED_TICKET.fullmatch(t["ticket"] or "")]
        if real:
            excluded.append((s["signal_id"], "linked to a trade with a REAL ticket ("
                             + ", ".join(repr(t["ticket"]) for t in real) + ") — left, with all its trades"))
            continue
        signals.append(s)
        trades += mine                                 # every one linked to a selected signal AND seed-ticketed

    sig_pks = {s["id"] for s in signals}
    sig_ids = {s["signal_id"] for s in signals}
    trade_pks = {t["id"] for t in trades}
    tickets = {t["ticket"] for t in trades}

    # A ticket string is only an identity inside (user, account). If a trade that is NOT selected carries the
    # same ticket, a desk message under that ticket could be about it — those tickets are left alone.
    shared = {t["ticket"] for t in _rows_in(db, T_TRADES, T_TRADES.c.ticket, tickets) if t["id"] not in trade_pks}
    deps = {
        "signal_events": _rows_in(db, TABLES["signal_events"], SignalEvent.__table__.c.signal_id, sig_pks, lock),
        "decision_events": _rows_in(db, TABLES["decision_events"], DecisionEvent.__table__.c.signal_ref, sig_ids, lock),
        "signal_attributions": _rows_in(db, TABLES["signal_attributions"], SignalAttribution.__table__.c.signal_id,
                                        sig_ids, lock),
        "desk_messages": _rows_in(db, TABLES["desk_messages"], DeskMessage.__table__.c.ticket, tickets - shared, lock),
    }

    blockers = []
    cands = _rows_in(db, SessionCandidate.__table__, SessionCandidate.__table__.c.council_signal_id, sig_pks)
    if cands:
        blockers.append(f"{len(cands)} session_candidates row(s) (ids {[c['id'] for c in cands][:10]}) are linked "
                        "to a selected signal through council_signal_id. A candidate is a real research row; this "
                        "tool does not edit or move it")
    stray = [t for t in _rows_in(db, T_TRADES, T_TRADES.c.signal_id, sig_pks) if t["id"] not in trade_pks]
    if stray:
        blockers.append(f"{len(stray)} trade(s) not in the selection point at a selected signal")

    # the seeder's other fabrications
    ev_all = [dict(r) for r in db.execute(select(EconomicEvent.__table__).where(
        EconomicEvent.__table__.c.title.in_(list(SEED_EVENTS))).order_by(EconomicEvent.__table__.c.id)).mappings()]
    events = []
    for e in ev_all:
        hours, impact, cur = SEED_EVENTS[e["title"]]
        origin = _utc(e["event_time"]) - timedelta(hours=hours)
        if e["impact"] == impact and e["currency"] == cur and SEED_RUN_MINUTE <= origin < SEED_RUN_MINUTE + timedelta(minutes=1):
            events.append(e)
    ev_pks = {e["id"] for e in events}
    ev_deps = {
        "event_reactions": _rows_in(db, TABLES["event_reactions"], EventReaction.__table__.c.event_id, ev_pks),
        "macro_reactions": _rows_in(db, TABLES["macro_reactions"], MacroReaction.__table__.c.event_id, ev_pks),
    }
    nodes = db.execute(select(ServerNode.name, ServerNode.status, ServerNode.last_heartbeat_at)
                       .where(ServerNode.name.in_(SEED_NODES)).order_by(ServerNode.name)).all()
    brokers = db.execute(select(Broker.name, Broker.health).where(Broker.name.in_(SEED_BROKERS))
                         .order_by(Broker.name)).all()

    # free-text mentions: no id column, so nothing to move — counted so the owner knows they exist
    mentions = {"notifications": 0, "webhook_logs": 0}
    if sig_ids:
        for title, body in db.execute(select(Notification.title, Notification.body).where(
                or_(Notification.title.like("%SIG-%"), Notification.body.like("%SIG-%")))):
            if set(re.findall(SEED_SIGNAL_ID.pattern, f"{title} {body}")) & sig_ids:
                mentions["notifications"] += 1
        for (text_,) in db.execute(select(cast(WebhookLog.payload, String)).where(
                cast(WebhookLog.payload, String).like("%SIG-%"))):
            if set(re.findall(SEED_SIGNAL_ID.pattern, text_ or "")) & sig_ids:
                mentions["webhook_logs"] += 1

    # the trades around the selection
    account_ids = sorted({t["account_id"] for t in trades}, key=lambda x: (x is None, x))
    accounts = {a.id: a.account_name for a in db.execute(select(MT5Account.id, MT5Account.account_name)
                                                         .where(MT5Account.id.in_([a for a in account_ids if a is not None])))}
    real = {a: real_trades(db, a, trade_pks) for a in account_ids if a is not None}
    loose = [t for t in db.execute(select(T_TRADES.c.id, T_TRADES.c.ticket, T_TRADES.c.account_id)
                                   .where(T_TRADES.c.ticket.like("900000%"))).all()
             if SEED_TICKET.fullmatch(t.ticket or "") and t.id not in trade_pks]

    rows = {"signals": signals, "trades": trades, **deps}
    if with_events:
        rows.update({"economic_events": events, **ev_deps})
    return {"signals": signals, "trades": trades, "deps": deps, "excluded": excluded, "blockers": blockers,
            "events": events, "ev_deps": ev_deps, "nodes": nodes, "brokers": brokers, "mentions": mentions,
            "accounts": accounts, "account_ids": account_ids, "real": real, "loose": loose, "shared": shared,
            "rows": rows, "with_events": with_events,
            "profit": _cents(sum((_money(t["profit"]) for t in trades), Decimal(0)))}


def real_trades(db, account_id: int, selected_pks: set[int]) -> tuple[int, Decimal]:
    """(count, profit sum) of the trades on this account that are NOT selected."""
    n, total = 0, Decimal(0)
    for pk, profit in db.execute(select(T_TRADES.c.id, T_TRADES.c.profit).where(T_TRADES.c.account_id == account_id)):
        if pk not in selected_pks:
            n, total = n + 1, total + _money(profit)
    return n, _cents(total)


def guard(plan: dict, expect: dict | None) -> list[str]:
    """Why the totals do not allow an apply. Empty = they do."""
    why = []
    n_s, n_t, profit = len(plan["signals"]), len(plan["trades"]), plan["profit"]
    by = Counter((s["system"], s["status"]) for s in plan["signals"])
    if expect is None:
        src = f"the totals witnessed on production on {WITNESSED_ON}"
        want_s, want_t, want_p = WITNESSED_SIGNALS, WITNESSED_TRADES, WITNESSED_PROFIT
        if dict(by) != WITNESSED_BY_SYSTEM_STATUS:
            why.append(f"signals by system/status are {dict(sorted(by.items()))}, witnessed "
                       f"{dict(sorted(WITNESSED_BY_SYSTEM_STATUS.items()))}")
        if plan["account_ids"] and plan["account_ids"] != [WITNESSED_ACCOUNT_ID]:
            why.append(f"the trades are on account(s) {plan['account_ids']}, witnessed [{WITNESSED_ACCOUNT_ID}]")
    else:
        src = "the totals passed with --expect-*"
        want_s, want_t, want_p = expect["signals"], expect["trades"], expect["profit"]
    if n_s != want_s:
        why.append(f"{n_s} signals selected, expected {want_s}")
    if n_t != want_t:
        why.append(f"{n_t} trades selected, expected {want_t}")
    if profit != want_p:
        why.append(f"trade profit sums to {profit}, expected {want_p}")
    if len(plan["account_ids"]) > 1:
        why.append(f"the trades are on {len(plan['account_ids'])} accounts {plan['account_ids']} — they must all be on ONE")
    return [f"{w} ({src})" for w in why]


# ------------------------------------------------------------------------------------------------- report
def report(db, plan: dict, applying: bool) -> None:
    sig, trades = plan["signals"], plan["trades"]
    print(f"SEED QUARANTINE — audit DB-17 · {'APPLY' if applying else 'DRY RUN (nothing changes)'}")
    print("\nSELECTION RULE (a conjunction — no flag widens it):")
    print("  a SIGNAL is selected only if  signal_id matches ^SIG-[0-9]{8}-[0-9]{4}$")
    print(f"                           AND  created_at < {SEED_CUTOFF:%Y-%m-%d} 00:00 UTC")
    print("                           AND  it has no trade, or EVERY trade linked to it has a ticket ^900000[0-9]{2}$")
    print("  a TRADE  is selected only if  trades.signal_id is a selected signal AND its ticket matches ^900000[0-9]{2}$")

    print(f"\nSIGNALS selected: {len(sig)}")
    for (system, status), n in sorted(Counter((s["system"], s["status"]) for s in sig).items()):
        print(f"  {system:<5} {status:<10} {n}")
    if sig:
        days = sorted(_utc(s["created_at"]) for s in sig)
        print(f"  created {days[0]:%Y-%m-%d} … {days[-1]:%Y-%m-%d} · ids {min(s['id'] for s in sig)}…{max(s['id'] for s in sig)}")

    print(f"\nTRADES selected: {len(trades)} · profit sum {plan['profit']:+}")
    system_of = {s["id"]: s["system"] for s in sig}
    groups: dict[tuple, list[dict]] = {}
    for t in trades:
        groups.setdefault((t["account_id"], system_of[t["signal_id"]]), []).append(t)
    for (acct, system), ts in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        wins = sum(1 for t in ts if _money(t["profit"]) > 0)
        total = _cents(sum((_money(t["profit"]) for t in ts), Decimal(0)))
        tk = sorted(t["ticket"] for t in ts)
        print(f"  account #{acct} {plan['accounts'].get(acct, '?')!r:<28} {system:<4} {len(ts):>3} trades · "
              f"{wins} wins · profit {total:+} · tickets {tk[0]}…{tk[-1]}")
    for acct, (n, total) in sorted(plan["real"].items()):
        print(f"  account #{acct}: the {n} trade(s) that STAY sum to {total:+} (checked again after the move)")

    print("\nDEPENDENT ROWS that move with them:")
    how = {"signal_events": "signal_events.signal_id → signals.id (foreign key)",
           "decision_events": "decision_events.signal_ref = signals.signal_id (text)",
           "signal_attributions": "signal_attributions.signal_id = signals.signal_id (text)",
           "desk_messages": "desk_messages.ticket = a selected trade's ticket (text)"}
    for name, rows in plan["deps"].items():
        print(f"  {name:<20} {len(rows):>4}   {how[name]}")
    if plan["shared"]:
        print(f"  desk_messages under ticket(s) {sorted(plan['shared'])} are LEFT: a trade that is not selected carries the same ticket")
    print("  free text that names a selected signal (no id column — counted, NOT moved): "
          + " · ".join(f"{k} {v}" for k, v in plan["mentions"].items()))

    print("\nLEFT ALONE although they look alike:")
    print(f"  signals with the seed id shape that are NOT selected: {len(plan['excluded'])}")
    for sid, why in plan["excluded"][:12]:
        print(f"    {sid}: {why}")
    if len(plan["excluded"]) > 12:
        print(f"    … and {len(plan['excluded']) - 12} more")
    print(f"  trades with a seed-shaped ticket that are NOT linked to a selected signal: {len(plan['loose'])}"
          + (f" (trade ids {[t.id for t in plan['loose']][:12]}{' …' if len(plan['loose']) > 12 else ''})" if plan["loose"] else ""))

    ev = plan["events"]
    print(f"\nTHE SEEDER'S OTHER FABRICATIONS — reported; "
          f"{'calendar events MOVE (--with-events)' if plan['with_events'] else 'NOT moved'}; nodes and brokers never:")
    print(f"  economic_events stamped at the seed second ({SEED_RUN_MINUTE:%Y-%m-%d %H:%M} UTC + 26/50/74/120 h): {len(ev)}"
          + ("" if plan["with_events"] else "   (move them with --with-events)"))
    for e in ev:
        print(f"    #{e['id']} {e['title']!r} {e['impact']} {e['currency']} at {_utc(e['event_time']):%Y-%m-%d %H:%M:%S} UTC")
    print("    measured from them: " + " · ".join(f"{k} {len(v)}" for k, v in plan["ev_deps"].items())
          + "   (event_id = economic_events.id, no foreign key)")
    print(f"  server_nodes with the seeder's names: {len(plan['nodes'])} of {len(SEED_NODES)} — never touched here")
    for n in plan["nodes"]:
        hb = _utc(n.last_heartbeat_at)
        print(f"    {n.name:<16} status {n.status:<8} heartbeat {hb:%Y-%m-%d %H:%M:%S} UTC" if hb
              else f"    {n.name:<16} status {n.status:<8} heartbeat never")
    print(f"  brokers with the seeder's names: {len(plan['brokers'])} of {len(SEED_BROKERS)} — never touched here")
    for b in plan["brokers"]:
        print(f"    {b.name:<16} health {b.health}")

    print("\nTOTALS: " + " · ".join(f"{name} {len(rows)}" for name, rows in plan["rows"].items())
          + f" · {sum(len(r) for r in plan['rows'].values())} rows in all")
    print(f"  expected unless --expect-* says otherwise (witnessed on production {WITNESSED_ON}): "
          f"{WITNESSED_SIGNALS} signals (v18 31 approved / 21 rejected, v7 22 / 6) · {WITNESSED_TRADES} trades · "
          f"profit {WITNESSED_PROFIT:+} · all on account #{WITNESSED_ACCOUNT_ID}")
    held = db.execute(select(QuarantinedRow.batch, func.count(), func.min(QuarantinedRow.quarantined_at))
                      .group_by(QuarantinedRow.batch).order_by(func.min(QuarantinedRow.quarantined_at))).all()
    print(f"\nARCHIVE `quarantined_rows` holds {len(held)} batch(es)" + (":" if held else "."))
    for batch, n, at in held:
        print(f"  {batch} · {n} rows · {_utc(at):%Y-%m-%d %H:%M} UTC")


# -------------------------------------------------------------------------------------------------- apply
def apply(db, plan: dict, actor: str) -> str:
    """Archive, delete, verify, audit — all in the caller's transaction. Raises Failed; the caller rolls back."""
    batch = f"seed-{utcnow():%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"
    now = utcnow()
    snaps = {name: {r["id"]: snapshot(TABLES[name], r) for r in rows} for name, rows in plan["rows"].items()}
    for name, by_pk in snaps.items():
        for pk, snap in by_pk.items():
            db.add(QuarantinedRow(batch=batch, source_table=name, source_pk=pk, row=snap, reason=REASON,
                                  quarantined_at=now, actor=actor))
    db.flush()

    for table in DELETE_ORDER:
        pks = sorted(snaps.get(table.name, {}))
        gone = sum(db.execute(delete(table).where(table.c.id.in_(chunk))).rowcount for chunk in _chunks(pks))
        if gone != len(pks):
            raise Failed(f"deleting from {table.name} removed {gone} row(s), expected {len(pks)}")

    # (a) the archive holds exactly the rows selected, whole
    # read back through the TABLE, not the session's own objects: what the database holds, not what was handed to it
    qt = QuarantinedRow.__table__
    kept = {(q.source_table, q.source_pk): q.row for q in db.execute(
        select(qt.c.source_table, qt.c.source_pk, qt.c.row).where(qt.c.batch == batch))}
    want = {(name, pk): snap for name, by_pk in snaps.items() for pk, snap in by_pk.items()}
    if kept != want:
        raise Failed(f"check (a): the archive holds {len(kept)} row(s) for this batch, the selection is {len(want)} — "
                     "or a snapshot differs from the row that was read")
    # (b) the live tables hold none of them
    for name, by_pk in snaps.items():
        left = _rows_in(db, TABLES[name], TABLES[name].c.id, by_pk)
        if left:
            raise Failed(f"check (b): {len(left)} selected row(s) are still in {name}")
    for name, column, values in (("trades", T_TRADES.c.signal_id, snaps["signals"]),
                                 ("signal_events", TABLES["signal_events"].c.signal_id, snaps["signals"])):
        if _rows_in(db, TABLES[name], column, values):
            raise Failed(f"check (b): {name} still has a row pointing at a quarantined signal")
    # (c) the rows that stay still sum to what they summed to
    for acct, before in plan["real"].items():
        after = real_trades(db, acct, set())
        if after != before:
            raise Failed(f"check (c): account #{acct}'s remaining trades are {after[0]} summing {after[1]:+}, "
                         f"the dry run said {before[0]} summing {before[1]:+}")

    counts = " ".join(f"{name}={len(by_pk)}" for name, by_pk in snaps.items())
    db.add(AuditLog(actor=actor, action="seed_quarantine",
                    detail=f"batch {batch} via {TOOL}: {counts}; trade profit {plan['profit']:+} on account(s) "
                           f"{plan['account_ids']}; restore with --restore {batch}"))
    db.flush()
    return batch


# ------------------------------------------------------------------------------------------------ restore
def restore(db, batch: str, applying: bool, actor: str, dump_file: str, max_age_h: float) -> int:
    if batch.startswith("candle-repair-"):
        # v5.244 — a batch written by the candle window repair holds candles only and is put back by its own
        # rule (a removed row inserted again, an overwritten row returned to its old values).
        from app.services.candle_repair import restore_batch

        return restore_batch(db, batch, applying, actor, dump_file, max_age_h)
    held = db.execute(select(QuarantinedRow).where(QuarantinedRow.batch == batch)
                      .order_by(QuarantinedRow.id)).scalars().all()
    print(f"SEED QUARANTINE — RESTORE batch {batch} · {'APPLY' if applying else 'DRY RUN (nothing changes)'}")
    if not held:
        print(f"\nREFUSED: `quarantined_rows` holds no batch {batch!r}. Nothing was changed.")
        return 2
    by_table: dict[str, list[QuarantinedRow]] = {}
    for q in held:
        by_table.setdefault(q.source_table, []).append(q)
    unknown = sorted(set(by_table) - set(TABLES))
    if unknown:
        print(f"\nREFUSED: the batch holds rows of table(s) {unknown} this tool does not restore. Nothing was changed.")
        return 2
    print("\nROWS to put back: " + " · ".join(f"{t.name} {len(by_table[t.name])}" for t in reversed(DELETE_ORDER)
                                              if t.name in by_table) + f" · {len(held)} in all")
    taken = {name: [r["id"] for r in _rows_in(db, TABLES[name], TABLES[name].c.id, [q.source_pk for q in rows])]
             for name, rows in by_table.items()}
    taken = {k: v for k, v in taken.items() if v}
    if taken:
        print("\nREFUSED: primary key(s) already present in the live tables — "
              + "; ".join(f"{k} ids {v[:10]}{' …' if len(v) > 10 else ''}" for k, v in sorted(taken.items()))
              + ". This batch is already restored, or the ids were reused. Nothing was changed.")
        return 2
    if not applying:
        print("\nDRY RUN — nothing was changed. To restore: --restore " + batch
              + " --apply --yes --actor <your name> --dump-file /backups/<fresh backup>.")
        return 0
    ok, said = check_dump(dump_file, max_age_h)
    if not ok:
        print(f"\n{said} Nothing was changed.")
        return 2
    print(f"\n{said}")
    try:
        for table in reversed(DELETE_ORDER):               # parents first
            for q in by_table.get(table.name, []):          # one statement per row: a row may carry a SQL NULL expression
                db.execute(insert(table).values(**unsnapshot(table, q.row)))
        db.flush()
        for name, rows in by_table.items():
            live = {r["id"]: snapshot(TABLES[name], r) for r in
                    _rows_in(db, TABLES[name], TABLES[name].c.id, [q.source_pk for q in rows])}
            bad = [q.source_pk for q in rows if live.get(q.source_pk) != q.row]
            if bad:
                raise Failed(f"{len(bad)} restored {name} row(s) do not read back equal to the archive (ids {bad[:10]})")
        counts = " ".join(f"{name}={len(rows)}" for name, rows in by_table.items())
        db.add(AuditLog(actor=actor, action="seed_quarantine_restore",
                        detail=f"batch {batch} via {TOOL}: put back {counts}; the archive rows are kept"))
        db.commit()
    except (Failed, SQLAlchemyError) as exc:
        db.rollback()
        print(f"\nFAILED AND ROLLED BACK: {exc}\nNothing was changed.")
        return 1
    print(f"\nDONE — batch {batch} is back in the live tables ({counts}). The archive rows are kept (append-only).")
    return 0


# --------------------------------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="move the rows (needs --yes, --actor and --dump-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--actor", default="", help="who is running this — written to the audit log and the archive")
    ap.add_argument("--dump-file", default="", help="a database backup, as the container sees it (/backups/…)")
    ap.add_argument("--max-dump-age-h", type=float, default=DEFAULT_MAX_AGE_H)
    ap.add_argument("--expect-signals", type=int, default=None, help="signals YOUR dry run just selected")
    ap.add_argument("--expect-trades", type=int, default=None, help="trades YOUR dry run just selected")
    ap.add_argument("--expect-profit", default=None, help="their profit sum, to the cent (e.g. 1583.97)")
    ap.add_argument("--with-events", action="store_true",
                    help="also move the four seeded economic_events and the reactions measured from them")
    ap.add_argument("--restore", default="", metavar="BATCH", help="put a quarantined batch back into the live tables")
    args = ap.parse_args(argv)

    nothing = "Nothing was read or changed."
    if args.apply and not args.yes:
        print(f"REFUSED: --apply needs --yes. {nothing}")
        return 2
    actor = args.actor.strip()
    if args.apply and not actor:
        print(f"REFUSED: --apply needs --actor <your name>: the audit log records who did this. {nothing}")
        return 2
    if len(actor) > 64:
        print(f"REFUSED: --actor is longer than the 64 characters the audit log holds. {nothing}")
        return 2
    given = [args.expect_signals, args.expect_trades, args.expect_profit]
    expect = None
    if any(v is not None for v in given):
        if any(v is None for v in given):
            print(f"REFUSED: --expect-signals, --expect-trades and --expect-profit go together, all three. {nothing}")
            return 2
        try:
            profit = Decimal(args.expect_profit)
            if not profit.is_finite() or profit != _cents(profit):
                raise InvalidOperation
        except InvalidOperation:
            print(f"REFUSED: --expect-profit wants an amount to the cent (e.g. 1583.97). {nothing}")
            return 2
        expect = {"signals": args.expect_signals, "trades": args.expect_trades, "profit": _cents(profit)}
    if args.restore and (expect or args.with_events):
        print(f"REFUSED: --restore takes a batch and nothing about the selection. {nothing}")
        return 2
    applying = args.apply and args.yes

    db = SessionLocal()
    try:
        if not inspect(db.get_bind()).has_table(QuarantinedRow.__tablename__):
            print("REFUSED: the archive table `quarantined_rows` does not exist in this database. It is created by "
                  "create_all when the app starts on 5.241 — deploy and restart first. Nothing was changed.")
            return 2
        if args.restore:
            return restore(db, args.restore.strip(), applying, actor, args.dump_file, args.max_dump_age_h)

        plan = build_plan(db, args.with_events, lock=applying)
        report(db, plan, applying)

        if not plan["signals"] and not plan["trades"] and not (args.with_events and plan["events"]):
            print("\nNOTHING TO QUARANTINE — no row in the live tables matches the selection rule"
                  " (see the archive above for what was already moved). Nothing was changed.")
            return 0
        refusals = list(plan["blockers"])
        if plan["signals"] or plan["trades"] or expect:
            refusals += guard(plan, expect)
        if args.with_events and len(plan["events"]) != len(SEED_EVENTS):
            refusals.append(f"--with-events: {len(plan['events'])} seeded calendar event(s) found, the seeder wrote "
                            f"exactly {len(SEED_EVENTS)}")
        if refusals:
            print(f"\nGUARD: {'REFUSED' if applying else 'an apply would be REFUSED'} —")
            for r in refusals:
                print(f"  · {r}")
            if applying:
                db.rollback()
                print("Nothing was changed. Read the dry run; if THESE are the rows, pass its own totals: "
                      "--expect-signals N --expect-trades M --expect-profit X.")
                return 2
        else:
            print("\nGUARD: the totals match — an apply would be allowed.")
        if not applying:
            print("\nDRY RUN — nothing was changed. To quarantine: --apply --yes --actor <your name> "
                  "--dump-file /backups/<fresh backup>.")
            return 0

        ok, said = check_dump(args.dump_file, args.max_dump_age_h)
        if not ok:
            db.rollback()
            print(f"\n{said} Nothing was changed.")
            return 2
        print(f"\n{said}")
        try:
            batch = apply(db, plan, actor)
            db.commit()
        except (Failed, SQLAlchemyError) as exc:
            db.rollback()
            print(f"\nFAILED AND ROLLED BACK: {exc}\nNothing was changed.")
            return 1
        print(f"\nDONE — batch {batch}: " + " · ".join(f"{name} {len(rows)}" for name, rows in plan["rows"].items())
              + " moved into `quarantined_rows` and removed from the live tables.")
        for acct, (n, total) in sorted(plan["real"].items()):
            print(f"  account #{acct} now holds {n} trade(s) summing {total:+}")
        print("  all three checks passed inside the transaction: archive complete · live tables clean · remaining sum unchanged")
        print(f"  to undo: python -m scripts.quarantine_seed --restore {batch} --apply --yes --actor <your name> "
              "--dump-file /backups/<fresh backup>")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
