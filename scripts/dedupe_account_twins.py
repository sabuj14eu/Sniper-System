"""👯 One MT5 login on two `mt5_accounts` rows (audit DB-07) — what it cost, and a reversible way out.

WHY THIS EXISTS. Nothing in the schema stops the same (server, login) from being registered twice. On production
(read 2026-12-01 and 2026-12-03) login …1228 sits on row 4 (last heartbeat 15 Sep) and on row 5 (the live one),
and 20 broker tickets are stored under BOTH rows: one deal counted twice by every page that sums trades.

WHAT IT DOES. Without flags it only READS and prints, per doubled (server, login): every row with its user, status,
last heartbeat and trade counts; which row is the LIVE one (the rule of `services/account_resolve`: newest
heartbeat, then active, then lowest id); every ticket stored under more than one row; which copy would be
archived and which copies are LEFT, with the reason; and the open / pending rows on a row that is not live.

    cd /srv/brotherbot && docker compose exec -T app python -m scripts.dedupe_account_twins

WHAT AN APPLY MOVES, AND NOTHING ELSE. A trade row under a row that is NOT live whose ticket is also stored under
the LIVE row — and only when the kept row loses nothing by it. A copy is LEFT and named when the two rows disagree
on symbol or direction (a mismatch is a finding, never a clean-up), when the copy is closed and the live row's is
not, or when the copy holds a signal link, a note, an emotion or a screenshot the kept row does not. No account
row is edited, merged or removed; no trade is re-pointed; the kept row is never written to.

It changes nothing without ALL of: --apply, --yes, --actor NAME, --expect N (the number YOUR dry run just printed
after "would be archived:") and --backup-file pointing at a database backup the container can see, written in the
last few hours (the same check as scripts.quarantine_seed). Then, in ONE transaction: each selected row is copied
whole into `quarantined_rows`, deleted from `trades`, and checked (archive complete, live table clean, every kept
row still there, each account's other trades unchanged). One failed check rolls everything back.

IT CAN BE UNDONE with the tool that already exists:

    python -m scripts.quarantine_seed --restore BATCH --apply --yes --actor NAME --dump-file /backups/FILE

THE UNIQUE INDEX IS A SEPARATE, LAST STEP: `--create-index user` (one row per user, server and login — what the
accounts page now refuses) or `--create-index global` (one row per server and login on the whole platform). It
needs the same flags as an apply, runs AFTER the archive step, and is refused while any row would violate it.
It is never created at start-up. `--login L` limits everything to one login.
"""
from __future__ import annotations

import argparse
from collections import Counter

from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.platform import QuarantinedRow
from app.models.trading import MT5Account, Trade
from app.models.user import AuditLog
from app.services.account_resolve import RULE, pick, server_key
from app.services.backup_gate import DEFAULT_MAX_AGE_H, check_dump
from app.services.twin_archive import Failed, archive_and_delete, new_batch

TOOL = "script:dedupe_account_twins"
REASON = "audit DB-07: the same broker ticket stored under two account rows of one (server, login); the copy under the row that is not live"
T = Trade.__table__
JOURNAL = ("notes", "emotion", "screenshot_url")
INDEXES = {
    "user": ("uq_mt5_account_user_server_login",
             "CREATE UNIQUE INDEX IF NOT EXISTS uq_mt5_account_user_server_login "
             "ON mt5_accounts (user_id, lower(trim(server)), login)"),
    "global": ("uq_mt5_account_server_login",
               "CREATE UNIQUE INDEX IF NOT EXISTS uq_mt5_account_server_login "
               "ON mt5_accounts (lower(trim(server)), login)"),
}


def _canon(symbol: str) -> str:
    from app.routers.webhooks import canonical_symbol

    return canonical_symbol(symbol or "")


def _why_left(copy: Trade, kept: Trade) -> str:
    if _canon(copy.symbol) != _canon(kept.symbol) or (copy.direction or "").upper() != (kept.direction or "").upper():
        return (f"NOT twins — {copy.symbol} {copy.direction} against {kept.symbol} {kept.direction}: a mismatch is a "
                "finding, never a clean-up")
    if copy.status == "closed" and kept.status != "closed":
        return f"the copy carries the close and the live row's is {kept.status!r}"
    if copy.signal_id is not None and kept.signal_id is None:
        return "the copy holds a signal link the kept row does not"
    more = [f for f in JOURNAL if (getattr(copy, f) or "") and not (getattr(kept, f) or "")]
    if more:
        return f"the copy holds {', '.join(more)} the kept row does not"
    return ""


def build_plan(db, login: str = "") -> dict:
    """Read everything. Changes nothing."""
    q = db.query(MT5Account).order_by(MT5Account.id)
    if login:
        q = q.filter(MT5Account.login == login)
    by_key: dict[tuple, list[MT5Account]] = {}
    by_login: dict[str, set] = {}
    for a in q.all():
        by_key.setdefault((server_key(a.server), a.login), []).append(a)
        by_login.setdefault(a.login, set()).add(server_key(a.server))
    groups, archive = [], []
    for (server, lg), rows in sorted(by_key.items()):
        if len(rows) < 2:
            continue
        live = pick(rows)
        trades = db.query(Trade).filter(Trade.account_id.in_([a.id for a in rows])).order_by(Trade.id).all()
        by_ticket: dict[str, list[Trade]] = {}
        for t in trades:
            if (t.ticket or "").strip():
                by_ticket.setdefault(t.ticket, []).append(t)
        both = {tk: ts for tk, ts in by_ticket.items() if len({t.account_id for t in ts}) > 1}
        moves, left = [], []
        for tk, ts in sorted(both.items()):
            kept = [t for t in ts if t.account_id == live.id]
            copies = [t for t in ts if t.account_id != live.id]
            if len(kept) != 1:
                left.append((tk, [t.id for t in ts], "the LIVE row does not hold this ticket exactly once"
                             if kept else "the LIVE row does not hold this ticket — the copies are under rows that are not live"))
                continue
            for c in copies:
                why = _why_left(c, kept[0])
                if why:
                    left.append((tk, [c.id, kept[0].id], why))
                else:
                    moves.append((tk, c, kept[0]))
        per_row = {a.id: Counter(t.status for t in trades if t.account_id == a.id) for a in rows}
        ghosts = [t for t in trades if t.account_id != live.id and t.status in ("open", "pending")]
        groups.append({"server": server, "login": lg, "rows": rows, "live": live, "both": both, "moves": moves,
                       "left": left, "per_row": per_row, "ghosts": ghosts})
        archive += [c.id for _, c, _ in moves]
    stay = {}
    for g in groups:
        for a in g["rows"]:
            stay[a.id] = db.execute(select(func.count(), func.coalesce(func.sum(T.c.profit), 0.0))
                                    .where(T.c.account_id == a.id, T.c.id.notin_(archive or [-1]))).one()
    other_server = {lg: sorted(s) for lg, s in by_login.items() if len(s) > 1}
    return {"groups": groups, "archive": sorted(archive), "stay": {k: (v[0], round(float(v[1]), 2)) for k, v in stay.items()},
            "other_server": other_server}


def report(plan: dict, applying: bool) -> None:
    print(f"ACCOUNT TWINS — audit DB-07 · {'APPLY' if applying else 'DRY RUN (nothing changes)'}")
    print(f"which row is LIVE: {RULE}")
    if not plan["groups"]:
        print("\nNo (server, login) is registered on more than one row.")
    for g in plan["groups"]:
        print(f"\nLOGIN {g['login']} on server {g['server']!r}: {len(g['rows'])} rows · LIVE row #{g['live'].id}")
        for a in g["rows"]:
            c = g["per_row"][a.id]
            hb = f"{a.last_heartbeat_at:%Y-%m-%d %H:%M} UTC" if a.last_heartbeat_at else "never"
            print(f"  {'LIVE' if a.id == g['live'].id else '    '} row #{a.id} user {a.user_id} {a.account_name!r} "
                  f"status {a.status} · last heartbeat {hb} · trades {sum(c.values())} "
                  f"(closed {c['closed']}, open {c['open']}, pending {c['pending']})")
        print(f"  tickets under BOTH rows: {len(g['both'])}")
        for tk, copy, kept in g["moves"]:
            print(f"    ticket {tk}: archive trades.id {copy.id} (row #{copy.account_id}, {copy.status}, "
                  f"profit {copy.profit:+.2f}) · keep trades.id {kept.id} (row #{kept.account_id}, {kept.status}, "
                  f"profit {kept.profit:+.2f})")
        for tk, ids, why in g["left"]:
            print(f"    ticket {tk}: LEFT, trades.id {ids} — {why}")
        if g["ghosts"]:
            print(f"  open or pending on a row that is NOT live (reported, never touched here): {len(g['ghosts'])}")
            for t in g["ghosts"][:20]:
                print(f"    trades.id {t.id} ticket {t.ticket or '(blank)'} {t.symbol} {t.direction} {t.status} · "
                      f"row #{t.account_id} · last touched "
                      + (f"{t.updated_at:%Y-%m-%d %H:%M} UTC" if t.updated_at else "not recorded"))
    for lg, servers in sorted(plan["other_server"].items()):
        print(f"\nINFO: login {lg} is registered on {len(servers)} different servers {servers} — two accounts by the "
              "broker's own identity; not twins, not touched")
    print(f"\nwould be archived: {len(plan['archive'])}" if not applying else f"\nto archive: {len(plan['archive'])}")


def index_blockers(db, scope: str) -> list[str]:
    cols = (MT5Account.user_id,) if scope == "user" else ()
    out = []
    by: dict[tuple, list[int]] = {}
    for a in db.query(MT5Account).order_by(MT5Account.id).all():
        by.setdefault((*[getattr(a, c.key) for c in cols], server_key(a.server), a.login), []).append(a.id)
    for key, ids in sorted(by.items(), key=lambda kv: kv[1]):
        if len(ids) > 1:
            out.append(f"rows {ids} share " + ("(user, server, login) " if scope == "user" else "(server, login) ")
                       + repr(key))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--login", default="", help="limit the run to one login")
    ap.add_argument("--apply", action="store_true", help="archive the copies (needs --yes, --actor, --expect, --backup-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--actor", default="", help="who is running this — written to the audit log and the archive")
    ap.add_argument("--expect", type=int, default=None, help="the number YOUR dry run printed after 'would be archived:'")
    ap.add_argument("--backup-file", "--dump-file", dest="backup_file", default="",
                    help="a database backup, as the container sees it (/backups/…)")
    ap.add_argument("--max-dump-age-h", type=float, default=DEFAULT_MAX_AGE_H)
    ap.add_argument("--create-index", choices=sorted(INDEXES), default=None,
                    help="LAST step, after the archive: create the unique index (user: per user; global: platform-wide)")
    args = ap.parse_args(argv)

    nothing = "Nothing was read or changed."
    actor = args.actor.strip()
    if args.apply and not args.yes:
        print(f"REFUSED: --apply needs --yes. {nothing}")
        return 2
    if args.apply and (not actor or len(actor) > 64):
        print(f"REFUSED: --apply needs --actor <your name> (at most 64 characters): the audit log records who did this. {nothing}")
        return 2
    if args.apply and args.expect is None:
        print(f"REFUSED: --apply needs --expect N — the number your dry run printed after 'would be archived:'. {nothing}")
        return 2
    applying = args.apply and args.yes

    db = SessionLocal()
    try:
        if not inspect(db.get_bind()).has_table(QuarantinedRow.__tablename__):
            print("REFUSED: the archive table `quarantined_rows` does not exist in this database. Nothing was changed.")
            return 2
        plan = build_plan(db, args.login.strip())
        report(plan, applying)
        batch = ""
        if applying:
            if len(plan["archive"]) != args.expect:
                db.rollback()
                print(f"\nREFUSED: {len(plan['archive'])} row(s) are selected now and --expect says {args.expect}. Read the "
                      "dry run again. Nothing was changed.")
                return 2
            ok, said = check_dump(args.backup_file, args.max_dump_age_h)
            if not ok:
                db.rollback()
                print(f"\n{said} Nothing was changed.")
                return 2
            print(f"\n{said}")
            if plan["archive"]:
                try:
                    batch = new_batch("account-twins")
                    archive_and_delete(db, T, plan["archive"], batch, REASON, actor)
                    for g in plan["groups"]:
                        for tk, copy, kept in g["moves"]:
                            if db.execute(select(T.c.id).where(T.c.id == kept.id)).first() is None:
                                raise Failed(f"the kept row trades.id {kept.id} (ticket {tk}) is gone")
                    for acc_id, before in plan["stay"].items():
                        n, total = db.execute(select(func.count(), func.coalesce(func.sum(T.c.profit), 0.0))
                                              .where(T.c.account_id == acc_id)).one()
                        if (n, round(float(total), 2)) != before:
                            raise Failed(f"account row #{acc_id} now holds {n} trade(s) summing {float(total):+.2f}; the "
                                         f"plan said {before[0]} summing {before[1]:+.2f} would stay")
                    db.add(AuditLog(actor=actor, action="account_twins_quarantine",
                                    detail=f"batch {batch} via {TOOL}: trades={len(plan['archive'])} — "
                                           + "; ".join(f"login {g['login']} kept on row #{g['live'].id}, copies archived "
                                                       f"{[c.id for _, c, _ in g['moves']]}" for g in plan["groups"] if g["moves"])
                                           + f"; restore with scripts.quarantine_seed --restore {batch}"))
                    db.commit()
                except (Failed, SQLAlchemyError) as exc:
                    db.rollback()
                    print(f"\nFAILED AND ROLLED BACK: {exc}\nNothing was changed.")
                    return 1
                print(f"\nDONE — batch {batch} : {len(plan['archive'])} trade row(s) moved into `quarantined_rows` and removed "
                      "from `trades`. Every check passed inside the transaction.")
                print(f"  to undo: python -m scripts.quarantine_seed --restore {batch} --apply --yes --actor <your name> "
                      "--dump-file /backups/<fresh backup>")
            else:
                print("\nNOTHING TO ARCHIVE. Nothing was changed.")
        else:
            print("DRY RUN — nothing was changed. To archive: --apply --yes --actor <your name> --expect "
                  f"{len(plan['archive'])} --backup-file /backups/<fresh backup>.")

        if args.create_index:
            name, ddl = INDEXES[args.create_index]
            blockers = index_blockers(db, args.create_index)
            print(f"\nINDEX {name} ({args.create_index}): {ddl}")
            if blockers:
                print(f"  {'REFUSED' if applying else 'WOULD BE REFUSED'} — {len(blockers)} group(s) of rows would violate it:")
                for b in blockers[:20]:
                    print(f"    · {b}")
                print("  Which row of each group should exist is the owner's decision; this tool never merges or removes an "
                      "account row. The index was NOT created.")
                return 2 if applying else 0
            if not applying:
                print("  no row would violate it. DRY RUN — the index was NOT created.")
                return 0
            try:
                db.execute(text(ddl))
                db.add(AuditLog(actor=actor, action="account_unique_index", detail=f"{TOOL}: {ddl}"))
                db.commit()
            except SQLAlchemyError as exc:
                db.rollback()
                print(f"  FAILED AND ROLLED BACK: {exc}\n  The index was NOT created.")
                return 1
            print(f"  CREATED {name}.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
