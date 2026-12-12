"""👯 `event_reactions`: the same measurement stored twice — told apart from history, and archived reversibly.

WHY THIS EXISTS. On production (3 Dec 2026) 1,017 (event, asset, ruleset) keys hold more than one row. That count
mixes two different things, and only one of them is a fault:

  SUPERSEDED HISTORY — by design. The recorder never edits a row. When a macro leg that was UNKNOWN in the blind
  period becomes measurable, it writes a NEWER row and the read model takes the newest; the older row stays as
  the record of what could be measured then. These rows DIFFER in what they measured. Never touched here.

  EXACT COPIES — a fault. The same measurement written again (an asset named twice in an event's list; two passes
  that both read "nothing stored"). A copy is a row whose every recorded field equals the row written just before
  it for the same key. Removing it cannot change what any page shows: the row before it says the same.

WHAT IT DOES. Without flags it only READS and prints the two counts, per ruleset, with examples.

    cd /srv/brotherbot && docker compose exec -T app python -m scripts.dedupe_reaction_twins

It changes nothing without ALL of: --apply, --yes, --actor NAME, --expect N (the number YOUR dry run printed after
"exact copies that would be archived:") and --backup-file (a fresh database backup the container can see). Then,
in ONE transaction, each copy is copied whole into `quarantined_rows` and deleted from `event_reactions`; the
first-written row of each run of copies stays. Undo: `python -m scripts.quarantine_seed --restore BATCH …`.

THERE IS NO UNIQUE INDEX ON (event_id, asset, ruleset) AND THIS TOOL DOES NOT OFFER ONE: it would forbid the
superseding row the recorder writes by design. `--events` also reports `economic_events` rows with the same
(title, currency, event_time); with an apply it archives a duplicate event only when NO reaction row points at
it, and `--create-index events` (last step, same flags) creates the unique index on those three columns once no
duplicate is left. `--event-id N` limits the run to one event.
"""
from __future__ import annotations

import argparse
from collections import Counter

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.platform import QuarantinedRow
from app.models.trading import FROZEN_REACTION_FIELDS, EconomicEvent, EventReaction, MacroReaction
from app.models.user import AuditLog
from app.services.backup_gate import DEFAULT_MAX_AGE_H, check_dump
from app.services.twin_archive import Failed, archive_and_delete, new_batch

TOOL = "script:dedupe_reaction_twins"
REASON = "the same measurement stored twice for one (event, asset, ruleset): an exact copy of the row written before it"
REASON_EVENT = "the same calendar event stored twice (title, currency, event_time); no reaction row points at this copy"
FIELDS = sorted(FROZEN_REACTION_FIELDS)
INDEX = ("uq_economic_event",
         "CREATE UNIQUE INDEX IF NOT EXISTS uq_economic_event ON economic_events (title, currency, event_time)")


def _measured(r: EventReaction) -> tuple:
    return tuple(getattr(r, f) for f in FIELDS)


def build_plan(db, event_id: int | None = None, events: bool = False) -> dict:
    q = db.query(EventReaction)
    if event_id is not None:
        q = q.filter(EventReaction.event_id == event_id)
    groups: dict[tuple, list[EventReaction]] = {}
    for r in q.order_by(EventReaction.created_at.asc(), EventReaction.id.asc()).all():
        groups.setdefault((r.event_id, r.asset, r.ruleset), []).append(r)
    copies, history, keys, examples = [], Counter(), Counter(), []
    for key, rows in groups.items():
        if len(rows) < 2:
            continue
        keys[key[2]] += 1
        kept = rows[0]
        for r in rows[1:]:
            if _measured(r) == _measured(kept):
                copies.append(r.id)
                if len(examples) < 10:
                    examples.append(f"event {key[0]} {key[1]} {key[2]}: row {r.id} is a copy of row {kept.id}")
            else:
                history[key[2]] += 1
                kept = r
    ev_copies, ev_left = [], []
    if events:
        eq = db.query(EconomicEvent).order_by(EconomicEvent.id)
        by: dict[tuple, list[EconomicEvent]] = {}
        for e in eq.all():
            by.setdefault((e.title, e.currency, e.event_time), []).append(e)
        for rows in by.values():
            for e in rows[1:]:
                if event_id is not None and e.id != event_id and rows[0].id != event_id:
                    continue
                n = (db.query(EventReaction).filter(EventReaction.event_id == e.id).count()
                     + db.query(MacroReaction).filter(MacroReaction.event_id == e.id).count())
                (ev_left if n else ev_copies).append((e.id, rows[0].id, e.title, n))
    return {"copies": sorted(copies), "history": history, "keys": keys, "examples": examples,
            "ev_copies": ev_copies, "ev_left": ev_left, "events": events}


def report(plan: dict, applying: bool) -> None:
    print(f"REACTION TWINS · {'APPLY' if applying else 'DRY RUN (nothing changes)'}")
    print(f"(event, asset, ruleset) keys holding more than one row: {sum(plan['keys'].values())}"
          + "".join(f" · {k or '(blank ruleset)'} {n}" for k, n in sorted(plan["keys"].items())))
    print(f"  superseded history (by design, never touched): {sum(plan['history'].values())}")
    print(f"  exact copies that would be archived: {len(plan['copies'])}")
    for x in plan["examples"]:
        print(f"    {x}")
    if plan["events"]:
        print(f"economic_events stored twice (same title, currency, event_time): {len(plan['ev_copies']) + len(plan['ev_left'])}")
        print(f"  event copies that would be archived (no reaction row points at them): {len(plan['ev_copies'])}")
        for eid, kept, title, _ in plan["ev_copies"][:10]:
            print(f"    event {eid} {title!r} is a copy of event {kept}")
        for eid, kept, title, n in plan["ev_left"][:10]:
            print(f"    event {eid} {title!r} (copy of {kept}) is LEFT: {n} reaction row(s) point at it")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event-id", type=int, default=None, help="limit the run to one economic_events id")
    ap.add_argument("--events", action="store_true", help="also report (and with an apply, archive) duplicate calendar events")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--actor", default="")
    ap.add_argument("--expect", type=int, default=None, help="the number YOUR dry run printed after 'would be archived:'"
                                                             " (reaction copies plus, with --events, event copies)")
    ap.add_argument("--backup-file", "--dump-file", dest="backup_file", default="")
    ap.add_argument("--max-dump-age-h", type=float, default=DEFAULT_MAX_AGE_H)
    ap.add_argument("--create-index", choices=["events"], default=None,
                    help="LAST step: the unique index on economic_events (title, currency, event_time)")
    args = ap.parse_args(argv)

    nothing = "Nothing was read or changed."
    actor = args.actor.strip()
    if args.apply and not args.yes:
        print(f"REFUSED: --apply needs --yes. {nothing}")
        return 2
    if args.apply and (not actor or len(actor) > 64):
        print(f"REFUSED: --apply needs --actor <your name> (at most 64 characters). {nothing}")
        return 2
    if args.apply and args.expect is None:
        print(f"REFUSED: --apply needs --expect N — the number your dry run printed. {nothing}")
        return 2
    applying = args.apply and args.yes
    events = args.events or args.create_index == "events"

    db = SessionLocal()
    try:
        if not inspect(db.get_bind()).has_table(QuarantinedRow.__tablename__):
            print("REFUSED: the archive table `quarantined_rows` does not exist in this database. Nothing was changed.")
            return 2
        plan = build_plan(db, args.event_id, events)
        report(plan, applying)
        total = len(plan["copies"]) + len(plan["ev_copies"])
        if applying:
            if total != args.expect:
                db.rollback()
                print(f"\nREFUSED: {total} row(s) are selected now and --expect says {args.expect}. Read the dry run "
                      "again. Nothing was changed.")
                return 2
            ok, said = check_dump(args.backup_file, args.max_dump_age_h)
            if not ok:
                db.rollback()
                print(f"\n{said} Nothing was changed.")
                return 2
            print(f"\n{said}")
            if total:
                try:
                    batch = new_batch("reaction-twins")
                    archive_and_delete(db, EventReaction.__table__, plan["copies"], batch, REASON, actor)
                    archive_and_delete(db, EconomicEvent.__table__, [e[0] for e in plan["ev_copies"]], batch,
                                       REASON_EVENT, actor)
                    after = build_plan(db, args.event_id, events)
                    if after["copies"] or after["ev_copies"]:
                        raise Failed(f"{len(after['copies'])} reaction copy(ies) and {len(after['ev_copies'])} event "
                                     "copy(ies) are still selected after the move")
                    if after["history"] != plan["history"]:
                        raise Failed("the superseded-history count changed — a row that is not a copy was touched")
                    db.add(AuditLog(actor=actor, action="reaction_twins_quarantine",
                                    detail=f"batch {batch} via {TOOL}: event_reactions={len(plan['copies'])} "
                                           f"economic_events={len(plan['ev_copies'])}; restore with "
                                           f"scripts.quarantine_seed --restore {batch}"))
                    db.commit()
                except (Failed, SQLAlchemyError) as exc:
                    db.rollback()
                    print(f"\nFAILED AND ROLLED BACK: {exc}\nNothing was changed.")
                    return 1
                print(f"\nDONE — batch {batch} : event_reactions {len(plan['copies'])} · economic_events "
                      f"{len(plan['ev_copies'])} moved into `quarantined_rows`. The first-written row of every run of "
                      "copies stays; superseded history is untouched.")
                print(f"  to undo: python -m scripts.quarantine_seed --restore {batch} --apply --yes --actor <your name> "
                      "--dump-file /backups/<fresh backup>")
            else:
                print("\nNOTHING TO ARCHIVE. Nothing was changed.")
        else:
            print(f"\nDRY RUN — nothing was changed. To archive: --apply --yes --actor <your name> --expect {total} "
                  "--backup-file /backups/<fresh backup>.")

        if args.create_index:
            name, ddl = INDEX
            left = build_plan(db, None, True)
            dup = len(left["ev_copies"]) + len(left["ev_left"])
            print(f"\nINDEX {name}: {ddl}")
            if dup:
                print(f"  {'REFUSED' if applying else 'WOULD BE REFUSED'} — {dup} duplicate calendar event(s) remain "
                      f"({len(left['ev_left'])} of them LEFT because reaction rows point at them). The index was NOT created.")
                return 2 if applying else 0
            if not applying:
                print("  no row would violate it. DRY RUN — the index was NOT created.")
                return 0
            try:
                db.execute(text(ddl))
                db.add(AuditLog(actor=actor, action="event_unique_index", detail=f"{TOOL}: {ddl}"))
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
