"""🧹 Remove a series left under a RAW BROKER NAME, where the platform's own name holds the same bars (v5.221).

WHY THIS EXISTS. On 2026-11-10 a back-fill ran before the platform knew three broker names. About 97,000 bars
landed under BNBUSD, DE40 and DOTUSD; the names were then folded into BNB, GER40 and DOT and the back-fill ran
again. The raw-name rows have been dead copies since. Shyam, 2026-11-22: "please finish this also".

WHAT IT REMOVES, AND NOTHING ELSE. A row under the raw name whose bar the canonical series holds: the same
timestamp and five identical values — or, on 1d and 4h, the same five values one hour away (where the candle
repair left the bar). The raw name must be one the ingest folds into that canonical name TODAY, so the row can
never be written again; a name it does not fold is REFUSED. A raw-name row that is the ONLY copy of its bar is
LEFT and counted. The canonical series is never touched.

USAGE — on the platform host, inside the app container. LOOK FIRST:

    docker compose exec -T app python -m scripts.remove_raw_name_series --pairs BNBUSD:BNB,DE40:GER40,DOTUSD:DOT

It deletes nothing without ALL of: --apply, --yes, and --dump-file pointing at a backup of these rows that the
container can see (./backups on the host is /backups here), written in the last few hours and naming the raw
symbol. `--rule prices` also accepts a canonical bar with the same four prices and another volume.

v5.222 — `--move-only-copies`. A raw-name row that is the ONLY copy of its bar is never deleted. With this
flag (and the same --apply, --yes and backup) it is MOVED to the canonical name instead, when the canonical
series holds no bar on that stamp, the timeframe is finer than 4h, and the stamp is outside the weeks in which
the old reporter's clock was an hour off. The canonical series then GAINS those rows; the tool prints its row
count before and after. Anything it will not move stays under the raw name and is named.
"""
from __future__ import annotations

import argparse
import os
import time

from app.database import SessionLocal
from app.models.trading import Candle
from app.services.candle_audit import _dump_covers, move_to_canonical, purge_ids, raw_name_proof

CHUNK = 1000


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", required=True, help="RAW:CANONICAL, comma-separated; there is no 'all'")
    ap.add_argument("--rule", default="five", choices=("five", "prices"))
    ap.add_argument("--apply", action="store_true", help="delete the proven copies (needs --yes and --dump-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dump-file", default="", help="backup of these rows, as the container sees it (/backups/…)")
    ap.add_argument("--max-dump-age-h", type=float, default=6.0)
    ap.add_argument("--move-only-copies", action="store_true",
                    help="a raw-name row that is the only copy of its bar takes the canonical name (never on 1d/4h, "
                         "never inside a clock-gap week); needs --apply --yes and the backup like a delete")
    args = ap.parse_args(argv)

    pairs = [tuple(x.strip().upper() for x in p.split(":")) for p in args.pairs.split(",") if p.strip()]
    if not pairs or any(len(p) != 2 or not all(p) for p in pairs):
        print("REFUSED: --pairs wants RAW:CANONICAL, comma-separated. Nothing was read or deleted.")
        return 2
    if args.apply and not args.yes:
        print("REFUSED: --apply needs --yes. Nothing was deleted.")
        return 2
    applying = args.apply and args.yes
    print(("APPLY — proven copies under a raw name are deleted, one name at a time" if applying else
           "DRY RUN — nothing is deleted") + f" · proof: candle_audit.raw_name_proof · rule {args.rule}")
    db = SessionLocal()
    total_deleted = total_left = 0
    verdicts = []
    try:
        for raw, canonical in pairs:
            rep = raw_name_proof(db, raw, canonical, rule=args.rule)
            if rep["refused"]:
                print(f"{raw:<8} REFUSED — {rep['refused']}. Nothing deleted.")
                verdicts.append((raw, canonical, "REFUSED", 0, 0))
                continue
            before = db.query(Candle).filter(Candle.symbol == canonical).count()
            for t in rep["tfs"]:
                print(f"{raw:<8} {t['tf']:<4} rows {t['rows']:>6} | {canonical} holds {t['canonical_rows']:>6} | "
                      f"removable {t['removable']:>6} | left {t['left']:>5}")
                for kind, n in t["kinds"].items():
                    print(f"          {n:>6}  {kind}")
                for ts in t["only_examples"]:
                    print(f"            only under the raw name, e.g. {ts:%Y-%m-%d %H:%M}Z")
                if t["left"]:
                    print(f"            of the {t['left']} left: {t['movable']} can be MOVED to {canonical} "
                          f"(--move-only-copies); {t['left'] - t['movable']} stay whatever the flag")
            wants_move = args.move_only_copies and bool(rep["movable"])
            if not applying or not (rep["ids"] or wants_move):
                total_left += rep["left"]
                verdicts.append((raw, canonical, "DRY" if not applying else "NOTHING", len(rep["ids"]), rep["left"]))
                continue
            ok, note = _dump_covers(args.dump_file, raw)
            if ok:
                age_h = (time.time() - os.path.getmtime(args.dump_file)) / 3600
                if age_h > args.max_dump_age_h:
                    ok, note = False, f"{args.dump_file} was written {age_h:.1f} h ago — take the backup again, now"
            if not ok:
                print(f"          SKIPPED, NOTHING DELETED — no usable backup: {note}")
                total_left += rep["rows"]
                verdicts.append((raw, canonical, "SKIPPED", 0, rep["rows"]))
                continue
            deleted = 0
            for i in range(0, len(rep["ids"]), CHUNK):
                deleted += purge_ids(db, rep["ids"][i:i + CHUNK])
            after = db.query(Candle).filter(Candle.symbol == canonical).count()
            still = db.query(Candle).filter(Candle.symbol == raw).count()
            kept = (f"{canonical} rows unchanged ({after})" if after == before else
                    f"🚨 {canonical} ROWS CHANGED {before} -> {after} — STOP AND READ")
            print(f"          DELETED {deleted} rows under {raw} ({note}) · {still} left under {raw} · {kept}")
            if wants_move and after == before:
                moved = move_to_canonical(db, rep["movable"], canonical)
                gained = db.query(Candle).filter(Candle.symbol == canonical).count()
                still = db.query(Candle).filter(Candle.symbol == raw).count()
                word = (f"{canonical} rows {after} -> {gained} (+{gained - after})" if gained - after == moved else
                        f"🚨 {canonical} ROWS {after} -> {gained}, expected +{moved} — STOP AND READ")
                print(f"          MOVED {moved} row(s) to {canonical} — each was the only copy of its bar"
                      + ("" if moved == len(rep["movable"]) else
                         f" (asked {len(rep['movable'])}: a stamp was taken since the proof, so NOTHING was moved)")
                      + f" · {still} left under {raw} · {word}")
            total_deleted += deleted
            total_left += still
            verdicts.append((raw, canonical, "DONE", deleted, still))
    finally:
        db.close()
    print()
    print("PER NAME:")
    for raw, canonical, state, n, left in verdicts:
        word = {"REFUSED": "REFUSED — not a name the ingest folds into that series; nothing deleted",
                "DRY": f"{n} row(s) are proven copies of {canonical} (dry run: not removed yet); {left} would be left",
                "NOTHING": f"nothing removable; {left} left",
                "SKIPPED": "SKIPPED — no usable backup, nothing deleted",
                "DONE": (f"GONE — no row left under this name" if left == 0 else
                         f"NOT YET — {left} row(s) are not a proven copy of {canonical} and were left")}[state]
        print(f"  {raw:<8} -> {canonical:<6} {word}")
    print(f"TOTAL: deleted {total_deleted} · rows left under a raw name: {total_left}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
