"""v5.157 — ONE NAME, ONE INSTRUMENT: the series-identity sweep over every
stored candle symbol. Per (symbol, timeframe): bars, close span, sources,
kind counts (yield-named symbols), the worst adjacent-bar seam, and whether
the symbol's timeframes agree on the level of their newest bar. Then the
point-size source per symbol (broker digits · precision table · UNKNOWN).
Prints; changes nothing. CHECK is a line to read, never an action.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.series_identity [--symbol=US10Y] [--all]
"""
from __future__ import annotations

import sys

from app.database import SessionLocal


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    only, show_all = None, False
    for a in argv:
        if a.startswith("--symbol="):
            only = [s.strip().upper() for s in a.split("=", 1)[1].split(",") if s.strip()]
        if a == "--all":
            show_all = True
    from app.services.macro_reactions import point_size
    from app.services.series_identity import RULE, SEAM_JUMP_PCT, TF_LEVEL_TOLERANCE_PCT, sweep

    db = SessionLocal()
    try:
        rows = sweep(db, only)
        print(f"{RULE} · {len(rows)} symbol(s) · SEAM = a jump ≥ {SEAM_JUMP_PCT:g} % between ADJACENT closes · "
              f"GAP = the same jump across a hole in the backfill (noted, not a CHECK) · "
              f"timeframes must agree within {TF_LEVEL_TOLERANCE_PCT:g} % on the newest close")
        flagged = 0
        for s in rows:
            if s["verdict"] == "CHECK" or show_all or only:
                print(f"\n{s['symbol']}{' (yield name)' if s['yield_name'] else ''} — {s['verdict']}"
                      f"{' · ' + ', '.join(s['flags']) if s['flags'] else ''}"
                      f" · newest closes by tf {s['newest_close_by_tf']}"
                      f"{f' · spread across tfs {s['tf_level_spread_pct']} %' if s['tf_level_spread_pct'] is not None else ''}")
                for t in s["tfs"]:
                    kinds = ", ".join(f"{k} {n}" for k, n in sorted(t["kinds"].items())) if s["yield_name"] else "—"
                    srcs = ", ".join(f"{k or '(blank)'} {n}" for k, n in sorted(t["sources"].items()))
                    print(f"  {t['tf']:>3} n={t['n']:<6} close {t['min_close']:g}–{t['max_close']:g} · newest {t['newest_close']:g} "
                          f"@ {t['newest_ts'][:16]} · {t['verdict']} · kinds {kinds} · sources {srcs}"
                          f" · worst jump {t['seam']['max_jump_pct']} %"
                          f"{(' (' + str(t['seam']['kind']) + ', ' + str(t['seam']['gap_bars']) + ' bars apart) at ' + t['seam']['at']) if t['seam']['at'] and t['seam']['max_jump_pct'] >= SEAM_JUMP_PCT else ''}"
                          f"{' · ' + ', '.join(t['flags']) if t['flags'] else ''}")
            if s["verdict"] == "CHECK":
                flagged += 1
        print(f"\n{flagged} symbol(s) to CHECK · {len(rows) - flagged} read as one instrument"
              + ("" if show_all or only else " (pass --all to list those too)"))
        print("\npoint size per symbol (a spread in raw points is not a cost; UNKNOWN is None, never 1):")
        for s in rows:
            p, src = point_size(db, s["symbol"])
            print(f"  {s['symbol']:<10} {('UNKNOWN' if p is None else f'{p:g}'):>8} · {src}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
