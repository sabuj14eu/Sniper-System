"""v5.139 — record every closed (release × asset) reaction window by hand and
print the counts by family and asset (the sweeper does the same every 10 min).

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_reactions
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.services.macro_reactions import analysis, record_all, summary


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    days = 400
    for a in argv:
        if a.startswith("--days="):
            days = int(a.split("=", 1)[1])
    db = SessionLocal()
    try:
        res = record_all(db, lookback_days=days)
        print(f"reactions v2: {res['events']} releases in {days} days · {res['written']} new rows · "
              f"{res['no_bars_or_open']} (event, asset) pairs without bars or still open · "
              f"{res['pruned']} non-release rows pruned (speeches/testimonies/auctions)")
        s = summary(db)
        print(f"stored: {s['n']} rows over {s['events']} releases · validated surprises {s['validated']} · "
              f"overlapping {s['overlapping']} · full coverage {s['full_coverage']} · by tf {s['by_tf']}")
        print("by family: " + ", ".join(f"{k} {v}" for k, v in s["by_family"].items()))
        print("by asset:  " + ", ".join(f"{k} {v}" for k, v in s["by_asset"].items()))
        for asset in ("GOLD", "SILVER", "US100"):
            a = analysis(db, asset)
            print(f"\n{asset}: {a['n_clean']} clean rows ({a['excluded_overlap']} overlapping excluded, "
                  f"{a['unverified_surprises']} unverified surprises not bucketed)")
            for fam in a["families"]:
                for b in fam["buckets"]:
                    st = b["all"]
                    print(f"  {fam['family']:13s} {b['sign']:6s} n={st['n']:3d} "
                          f"mean5 {st.get('mean_5')} mean60 {st.get('mean_60')} mean240 {st.get('mean_240')} "
                          f"hit60 {st.get('hit_60_pct')}% cont {st.get('continuation_pct')}% "
                          f"adverse-first {st.get('adverse_first_pct')}% · holdout n={b['holdout']['n']} · {b['status']}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
