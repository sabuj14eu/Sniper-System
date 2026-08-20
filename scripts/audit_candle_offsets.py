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

  # 2. Purge only what the audit could PROVE, after reading the report.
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

  1. RE-BACKFILL FIRST, at least as deep as the bad run went, with the
     offset pinned (BB_BROKER_UTC_OFFSET). This repairs more than it
     looks: on 1m/15m/1h a shifted bar sits on a timestamp that is
     itself a valid bar slot, so a correct run OVERWRITES it with the
     right prices. Most of the damage disappears without anyone
     deleting anything.
  2. THEN run this audit and purge. What re-backfilling cannot fix is
     the rows on timestamps that are not valid slots at all — the
     off-grid 4h/1d phantoms — because no correct bar will ever be
     written on top of them. Those are exactly what this tool proves
     and removes.
  3. RE-AUDIT to confirm, and read the AMBIGUOUS count. A residue can
     survive both steps: bars shifted into a market-closed gap, where
     no real bar exists to overwrite them and no grid rule condemns
     them. If that count is not zero, say so out loud rather than
     calling the data clean.
"""
from __future__ import annotations

import argparse
import sys

from app.database import SessionLocal
from app.models.trading import Candle
from app.services.candle_audit import DEFAULT_SHIFT_S, audit, purge_ids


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
    ap.add_argument("--dst-answered", action="store_true",
                    help="assert that the EET/EEST question below has been "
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

        print("\n── SEASONS (EET/EEST) — the test that outranks the grid ──")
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

        print("\n── WHAT A CORRECTED REBUILD WOULD DO ──")
        for f in rep["rebuild_forecast"]:
            if not f["notes"]:
                continue
            print(f"  {f['symbol']:<10} {f['tf']:<4} correct residues: "
                  f"summer {f['expected']['summer']}s / winter "
                  f"{f['expected']['winter']}s   (observed: summer "
                  f"{f['observed']['summer']}s / winter "
                  f"{f['observed']['winter']}s)")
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
