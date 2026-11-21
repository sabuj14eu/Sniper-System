"""🚨 Audit (and optionally purge) timestamp-shifted candles.

THE INCIDENT THIS WAS WRITTEN FOR (2026-08-20 23:50 UTC). The MT5
reporter auto-detected the broker offset from a STALE gold tick during
the metals rollover break and got +2h; the true offset was +3h. Every
bar pushed in that window is stamped ONE HOUR LATE. Because the unique
key is (symbol, tf, ts), the shifted rows did not overwrite the correct
ones — the database now holds two parallel series for the same bars.

USAGE — on the platform host (Contabo), inside the app container:

  # 1. LOOK FIRST. Deletes nothing, prints the evidence.
  docker compose exec app python -m scripts.audit_candle_offsets \
      --symbols GOLD,SILVER,BTCUSD,ETHUSD

  # 2. Prove MT5 can give back what a wipe removes (run this on the
  #    WINDOWS box first, it is the only machine that can ask MT5):
  #        python mt5_reporter.py depth
  #    Then dump, then wipe one series at a time. NOTE THE PATH: this
  #    script runs INSIDE the app container, so the dump must be
  #    somewhere the container can see. docker-compose mounts the repo's
  #    ./backups directory read-only at /backups for exactly this:
  #        docker compose exec -T db pg_dump -U brotherbot -d brotherbot \
  #            -t candles > ./backups/candles-$(date +%F).sql
  #        docker compose exec app python -m scripts.audit_candle_offsets \
  #            --symbols GOLD --tfs 4h --wipe \
  #            --dump-file /backups/candles-$(date +%F).sql --yes
  #
  # 3. Purge only what the audit could PROVE, after reading the report.
  docker compose exec app python -m scripts.audit_candle_offsets \
      --symbols GOLD,SILVER,BTCUSD,ETHUSD --purge --yes

Use the platform's CANONICAL symbol names (XAUUSD arrives as GOLD),
and run with no --symbols to sweep every symbol that has candles.

WHAT IT WILL NOT DO. It never deletes a row it cannot prove is wrong.
Shifted bars whose correct twin was never stored are indistinguishable
from real ones inside a single series — for those it reports the size
of the problem and stops. The honest remedy there is to re-backfill
that symbol/timeframe from MT5, which is authoritative.

THE FULL REMEDY, IN THIS ORDER — and the order matters:

  0. DEPTH PROBE on the Windows box (`python mt5_reporter.py depth`).
     Nothing may be deleted until MT5 has PROVEN it will serve back at
     least what the table holds. The terminal's Max-bars ceiling is
     real and we have hit it. A deleted bar the terminal will not
     re-serve is the one failure in this whole incident with no fix.
  1. PG_DUMP the affected rows and keep the file until the re-audit
     reads clean. The wipe checks that the dump exists, is a plausible
     size, and actually mentions the symbol.
  2. DEPLOY the corrected writer (reporter v1.5.0, per-bar DST), then
     WIPE each affected symbol/timeframe, then re-backfill. Wiping
     first is what makes the rebuild produce ONE population: per-bar
     conversion moves winter bars to a different timestamp, so
     rebuilding on top of scalar rows would leave corrected bars, old
     scalar bars and shifted copies interleaved with no rule to
     separate them.
  3. THEN purge whatever the audit can still prove, and RE-AUDIT. Read
     the AMBIGUOUS count out loud: bars shifted into a market-closed
     gap survive everything and cannot be proven wrong. If that count
     is not zero, say so rather than calling the data clean.

  (An earlier version of this file said "re-backfill first, then
  purge, with the offset pinned". That is SUPERSEDED: pinning a scalar
  stops the drift but does not make winter bars correct.)
"""
from __future__ import annotations

import argparse
import sys

from app.database import SessionLocal
from app.models.trading import Candle
from app.services.candle_audit import (DEFAULT_SHIFT_S, audit, purge_ids,
                                       wipe_series)


def _fmt(ts) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--symbols", default="",
                    help="comma-separated canonical names; default: all")
    ap.add_argument("--tfs", default="1m,15m,1h,4h,1d")
    ap.add_argument("--shift", type=int, default=DEFAULT_SHIFT_S,
                    help="suspected shift in seconds (default 3600)")
    ap.add_argument("--purge", action="store_true",
                    help="delete the PROVABLE rows (needs --yes)")
    ap.add_argument("--yes", action="store_true",
                    help="confirm the deletion; without it, --purge only "
                         "prints what it would delete")
    ap.add_argument("--wipe", action="store_true",
                    help="delete the named symbol/timeframe ENTIRELY so a "
                         "corrected run can rebuild it. Requires "
                         "--dump-file and a fresh depth probe proving MT5 "
                         "will serve at least what is stored; refuses "
                         "otherwise. Dry-run unless --yes.")
    ap.add_argument("--dump-file", default="",
                    help="path to the pg_dump taken BEFORE the wipe. It is "
                         "checked for size and for actually mentioning the "
                         "symbol — keep it until the re-audit reads clean.")
    ap.add_argument("--wipe-rebuilt", action="store_true",
                    help="wipe a series even though it already shows the "
                         "two-grid seasonal shape of a fresh rebuild. "
                         "Without this, such a series is refused — a "
                         "re-pasted wipe command deleted 7,483 freshly "
                         "rebuilt rows on 2026-08-21.")
    ap.add_argument("--accept-depth-shortfall", action="store_true",
                    help="proceed when MT5 serves fewer bars than the table "
                         "holds ONLY because the difference is provably "
                         "off-grid rows being deleted anyway (state "
                         "SHORTFALL_IS_FLAGGED). Does nothing for "
                         "TOO_SHALLOW, where real bars would be lost.")
    ap.add_argument("--dst-answered", action="store_true",
                    help="assert that the broker-season question below has been "
                         "read and resolved for this dataset. Without it, "
                         "purging is refused whenever the seasonal analysis "
                         "says the grid test cannot be trusted.")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        if args.symbols.strip():
            symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        else:
            symbols = sorted({r[0] for r in db.query(Candle.symbol).distinct()})
        tfs = [t.strip() for t in args.tfs.split(",") if t.strip()]
        print(f"auditing {len(symbols)} symbol(s) x {len(tfs)} timeframe(s), "
              f"suspected shift {args.shift}s\n")

        rep = audit(db, symbols, tfs, shift_s=args.shift)

        print("── OFF-GRID (decisive where a shift cannot land on the grid) ──")
        for g in rep["grids"]:
            if g["state"] in ("CLEAN", "UNKNOWN") and not g["offgrid"]:
                continue
            print(f"  {g['symbol']:<10} {g['tf']:<4} {g['state']:<14} "
                  f"{len(g['offgrid'])} off-grid of {g['rows']} — {g['note']}")
            for r in g["offgrid"][:5]:
                print(f"      id={r['id']:<9} {_fmt(r['ts'])} "
                      f"({r['residue_delta_s']:+d}s off the grid)")
            if len(g["offgrid"]) > 5:
                print(f"      … and {len(g['offgrid']) - 5} more")
        if not rep["offgrid_ids"]:
            print("  none")

        print("\n── SHIFTED TWINS (same bar twice, identical OHLC+volume) ──")
        for t in rep["twins"]:
            if not t["pairs"]:
                continue
            print(f"  {t['symbol']:<10} {t['tf']:<4} {len(t['pairs'])} pair(s)")
            for p in t["pairs"][:5]:
                print(f"      {_fmt(p['earlier_ts'])} (id {p['earlier_id']})"
                      f"  ==  {_fmt(p['later_ts'])} (id {p['later_id']})"
                      f"   close={p['close']}")
            if len(t["pairs"]) > 5:
                print(f"      … and {len(t['pairs']) - 5} more")
        if not any(t["pairs"] for t in rep["twins"]):
            print("  none")

        print("\n── SEASONS (broker clock: New York + 7 h) — the test that outranks the grid ──")
        for sc in rep["seasons"]:
            if sc["state"] in ("UNKNOWN",) and not sc["rows"]:
                continue
            print(f"  {sc['symbol']:<10} {sc['tf']:<4} {sc['state']:<17} "
                  f"summer={sc['summer_residues']} winter={sc['winter_residues']}")
            if sc["state"] in ("SCALAR_SUSPECTED", "SEASON_AWARE",
                               "MIXED_GRIDS"):
                print(f"      {sc['note']}")

        if rep["offgrid_sources"]:
            print("\n── WHO WROTE THE OFF-GRID ROWS ──")
            if rep.get("source_sample_note"):
                print(f"  {rep['source_sample_note']}")
            for src, n in rep["offgrid_sources"].items():
                print(f"  {src:<28} {n}")
            print("  by season: " + ", ".join(
                f"{k}={v}" for k, v in rep["offgrid_seasons"].items()))

        if args.wipe:
            if not args.symbols.strip():
                print("--wipe needs an explicit --symbols list.")
                return 2
            rc = 0
            for sym in symbols:
                for tf in tfs:
                    # v4.50 — ONE REFUSAL MUST NOT ABORT THE SWEEP. On
                    # 2026-08-21 a --yes run wiped SILVER's four
                    # timeframes, hit the freshly-rebuilt guard on
                    # SILVER 1d, raised, and left BTC entirely
                    # untouched — a half-done rebuild that LOOKED like
                    # a completed command. The dry run already reports
                    # and continues; the real run now matches it.
                    try:
                        res = wipe_series(
                            db, sym, tf, dry_run=not args.yes,
                            dump_path=args.dump_file,
                            accept_shortfall=args.accept_depth_shortfall,
                            force_rebuilt=args.wipe_rebuilt)
                    except PermissionError as exc:
                        rc = 2
                        print(f"  {sym:<10} {tf:<4} {'':>7}       REFUSED")
                        print(f"      {exc}")
                        continue
                    head = f"  {sym:<10} {tf:<4} {res['rows']:>7} rows"
                    if res["blocked"]:
                        rc = 2
                        print(f"{head}  REFUSED")
                        for b in res["blocked"]:
                            print(f"      {b}")
                    elif res["dry_run"]:
                        print(f"{head}  would delete (both proofs in hand; "
                              f"add --yes)")
                    else:
                        print(f"{head}  DELETED {res['deleted']}")
            print("\nBackup: " + (args.dump_file or "none given"))
            if rc:
                print("Some series were REFUSED (see above). The sweep "
                      "continued past them — re-read this list before "
                      "assuming the rebuild is complete.")
            return rc

        print("\n── WHAT A CORRECTED REBUILD WOULD DO ──")
        for f in rep["rebuild_forecast"]:
            if not f["notes"]:
                continue
            def _res(v):
                return "none" if v is None else f"{v}s"

            print(f"  {f['symbol']:<10} {f['tf']:<4} correct residues: "
                  f"summer {_res(f['expected']['summer'])} / winter "
                  f"{_res(f['expected']['winter'])}   (observed: summer "
                  f"{_res(f['observed']['summer'])} / winter "
                  f"{_res(f['observed']['winter'])})")
            for n in f["notes"]:
                print(f"      {n}")

        d = rep["direction"]
        print(f"\n── DIRECTION OF THE ERROR ── {d['direction']}\n   {d['note']}")

        if rep["id_window"]:
            w = rep["id_window"]
            print(f"\n── ID WINDOW OF THE BAD RUN ── ids {w['first_id']}"
                  f"–{w['last_id']}: {w['rows_inside']} rows inside, "
                  f"{w['flagged_inside']} provably bad, "
                  f"{w['unflagged_inside']} AMBIGUOUS.\n   {w['note']}")

        print(f"\n── VERDICT ── {rep['verdict']}\n   "
              f"{len(rep['candidate_ids'])} candidate row(s) "
              f"({len(rep['offgrid_ids'])} off-grid, "
              f"{len(rep['twin_ids'])} shifted twins); "
              f"{len(rep['provable_ids'])} safe to delete")

        if rep["purge_block"]:
            print("\n── PURGE BLOCKED ──")
            for i, reason in enumerate(rep["purge_block"], 1):
                print(f"  {i}. {reason}")

        if not args.purge:
            if rep["purge_block"]:
                print("\nRead-only run — and --purge would be REFUSED right "
                      "now for the reasons above. Answer them first; the "
                      "rebuild forecast says what a corrected run will do.")
            else:
                print("\nRead-only run. Add --purge --yes to delete the "
                      "provable rows above.")
            return 0
        # ORDER MATTERS. The block is checked FIRST: with a blocked
        # report `provable_ids` is empty by design, so testing that
        # first printed a reassuring "nothing to purge" over thousands
        # of unexamined candidates. Silence that reads as safety is the
        # failure family this whole file exists to end.
        if rep["purge_block"] and not args.dst_answered:
            print("\nREFUSING TO PURGE. The reasons above are not warnings, "
                  "they are unanswered questions, and every one of them can "
                  "turn correct history into a deletion. Resolve them, then "
                  "re-run with --dst-answered if you still want the purge.")
            return 2
        if not rep["provable_ids"]:
            print("\nNothing provable to purge.")
            return 0
        if not args.yes:
            print(f"\nWOULD DELETE {len(rep['provable_ids'])} row(s). "
                  f"Re-run with --yes to actually delete.")
            return 0
        n = purge_ids(db, rep["provable_ids"])
        print(f"\nDELETED {n} row(s).")
        after = audit(db, symbols, tfs, shift_s=args.shift)
        print(f"re-audit: {after['verdict']} "
              f"({len(after['provable_ids'])} provable rows remain)")
        if after["id_window"].get("unflagged_inside"):
            print("Ambiguous rows remain in the bad run's id window — "
                  "re-backfill those symbols/timeframes from MT5 to be sure.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
