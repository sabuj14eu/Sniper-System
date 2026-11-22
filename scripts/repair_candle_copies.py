"""🧹 Remove wrong-stamp candle rows that are PROVEN copies of a right-stamp row (v5.215).

WHY THIS EXISTS. Until reporter 1.12.0 (2026-11-21) bars were stamped through the wrong DST calendar, and
earlier still with one scalar offset. After the back-fill on the corrected reporter each 4h and 1d series
holds its bars on the right stamp and, beside them, the old rows on a wrong one. Those extra rows double
bars, break "one bar per day", and keep a series marked SERIES FAULT.

WHAT IT REMOVES, AND NOTHING ELSE. A row whose stamp is off the grid the broker's clock gives for its
season AND which has a right-stamp partner holding the same five values (`candle_audit.copy_proof`). The
bar loses nothing. A wrong-stamp row with no partner, or whose partner holds another value, is LEFT and
printed. A row within two hours of a clock change is never touched.

USAGE — on the platform host, inside the app container. LOOK FIRST:

    docker compose exec -T app python -m scripts.repair_candle_copies --symbols US100,US30

It deletes nothing without ALL of: --apply, --yes, and --dump-file pointing at a backup of these rows that
the container can see (./backups on the host is /backups here), written in the last few hours, and
mentioning the symbol. One series at a time; a series that fails a check is skipped and named.

4h and 1d only: on finer timeframes a one-hour shift lands on another bar's slot and cannot be proven.

v5.221 — `--rule prices` or `--rule partner`, for ONE symbol per run (DXY, on Shyam's word, 2026-11-22).
The default rule is unchanged (five identical values). `prices` also removes a wrong-stamp row whose
right-stamp partner holds the same four prices and another volume. `partner` also removes one whose
partner holds other prices: that row is SUPERSEDED, not a copy, and the tool prints both rows' values
for every one before anything is deleted. A row with no partner is never removed under any rule.
"""
from __future__ import annotations

import argparse
import os
import time

from app.database import SessionLocal
from app.services.candle_audit import COPY_PROOF_TFS, COPY_RULES, _dump_covers, copy_proof, purge_ids

CHUNK = 1000


def _dump_ok(path: str, symbol: str, max_age_h: float) -> tuple[bool, str]:
    ok, note = _dump_covers(path, symbol)
    if not ok:
        return False, note
    age_h = (time.time() - os.path.getmtime(path)) / 3600
    if age_h > max_age_h:
        return False, (f"{path} was written {age_h:.1f} h ago — older than {max_age_h:g} h. Rows have changed "
                       f"since (a back-fill); take the backup again, now")
    return True, f"{note}, written {age_h * 60:.0f} min ago"


def _line(rep: dict) -> str:
    return (f"{rep['symbol']:<7} {rep['tf']:<3} right stamp {rep['right']:>6} | wrong stamp {rep['wrong']:>5} | "
            f"proven copies {len(rep['copies']):>5} | NOT a copy {rep['not_copy']:>4} | "
            f"of those beside a clock change {rep['undecided']:>3}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbols", required=True, help="comma-separated canonical names; there is no 'all'")
    ap.add_argument("--tfs", default="1d,4h")
    ap.add_argument("--apply", action="store_true", help="delete the proven copies (needs --yes and --dump-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dump-file", default="", help="backup of these rows, as the container sees it (/backups/…)")
    ap.add_argument("--max-dump-age-h", type=float, default=6.0)
    ap.add_argument("--rule", default="five", choices=COPY_RULES,
                    help="five (default): identical values. prices: same four prices, volume may differ. "
                         "partner: a right-stamp partner exists. The two wider rules take ONE symbol per run")
    args = ap.parse_args(argv)

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    tfs = [t.strip() for t in args.tfs.split(",") if t.strip()]
    bad = [t for t in tfs if t not in COPY_PROOF_TFS]
    if not symbols or bad:
        print(f"REFUSED: name the symbols, and only {' and '.join(COPY_PROOF_TFS)} can be proven"
              + (f" (not {', '.join(bad)})" if bad else ""))
        return 2
    if args.rule != "five" and len(symbols) != 1:
        print(f"REFUSED: --rule {args.rule} widens what counts as the same bar, so it takes exactly ONE symbol "
              f"per run ({len(symbols)} named). Nothing was read or deleted.")
        return 2
    applying = args.apply and args.yes
    if args.apply and not args.yes:
        print("REFUSED: --apply needs --yes. Nothing was deleted.")
        return 2
    print(("APPLY — proven copies are deleted, one series at a time" if applying else
           "DRY RUN — nothing is deleted") + f" · calendar and proof: candle_audit.copy_proof"
          + ("" if args.rule == "five" else
             f" · RULE {args.rule.upper()}: " + ("the partner holds the same four prices; its volume may differ"
                                                 if args.rule == "prices" else
                                                 "a right-stamp partner exists; a row whose partner holds other "
                                                 "prices is SUPERSEDED and printed below")))
    db = SessionLocal()
    total_deleted = total_left = 0
    verdicts = []
    try:
        for symbol in symbols:
            for tf in tfs:
                rep = copy_proof(db, symbol, tf, rule=args.rule)
                print(_line(rep))
                for kind, n in rep["kinds"].items():
                    print(f"          {n:>5}  {kind}")
                for sup in rep["superseded"]:
                    print(f"            superseded {sup['ts']:%Y-%m-%d %H:%M}Z o/h/l/c/v {sup['removed']}  "
                          f"-> kept {sup['kept_ts']:%Y-%m-%d %H:%M}Z {sup['kept']}  (differs: {sup['differs']})")
                if not applying or not rep["copies"]:
                    total_left += rep["not_copy"]
                    verdicts.append((symbol, tf, rep["state"], rep["not_copy"], rep["undecided"]))
                    continue
                ok, note = _dump_ok(args.dump_file, symbol, args.max_dump_age_h)
                if not ok:
                    print(f"          SKIPPED, NOTHING DELETED — no usable backup: {note}")
                    total_left += rep["not_copy"]
                    verdicts.append((symbol, tf, "SKIPPED_NO_BACKUP", rep["not_copy"], rep["undecided"]))
                    continue
                deleted = 0
                for i in range(0, len(rep["copies"]), CHUNK):
                    deleted += purge_ids(db, rep["copies"][i:i + CHUNK])
                after = copy_proof(db, symbol, tf, rule=args.rule)
                total_deleted += deleted
                total_left += after["not_copy"]
                kept = "right-stamp rows unchanged" if after["right"] == rep["right"] else (
                    f"🚨 RIGHT-STAMP ROWS CHANGED {rep['right']} -> {after['right']} — STOP AND READ")
                print(f"          DELETED {deleted} proven copies ({note}) · after: wrong stamp {after['wrong']}, "
                      f"{kept}")
                verdicts.append((symbol, tf, after["state"], after["not_copy"], after["undecided"]))
    finally:
        db.close()
    print()
    print("PER SERIES:")
    for symbol, tf, state, left, undecided in verdicts:
        word = {"CLEAN": "REPAIRED — every bar on one stamp",
                "ALL_COPIES": "READY — every wrong-stamp row is a proven copy (dry run: not removed yet)",
                "SOME_NOT_COPIES": f"NOT YET — {left} wrong-stamp row(s) are not a proven copy and were left",
                "SKIPPED_NO_BACKUP": "SKIPPED — no usable backup, nothing deleted"}[state]
        print(f"  {symbol:<7} {tf:<3} {word}" + (f" · {undecided} of them beside a clock change"
                                                   if undecided else ""))
    print(f"TOTAL: deleted {total_deleted} · wrong-stamp rows left because they are not a proven copy: {total_left}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
