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
              f"{res['window_open']} (event, asset) windows not yet complete · {res['no_bars']} without closed bars · "
              f"{res['pruned']} non-release rows pruned (speeches/testimonies/auctions) · "
              f"{res['remarked']} rows re-marked under the same-report overlap rule")
        from app.services.macro_reactions import coverage_report

        cov = coverage_report(db)
        print("coverage (family · asset: rows / clean / validated · 5m 15m 30m 60m 240m · excursions · bars)")
        for c in cov["cells"]:
            print(f"  {c['family']:13s} {c['asset']:6s} {c['rows']:3d}/{c['clean']:3d}/{c['validated']:3d} · "
                  f"{c['h5']:3d} {c['h15']:3d} {c['h30']:3d} {c['h60']:3d} {c['h240']:3d} · {c['excursions']:3d} · {c['tf']}")
        s = summary(db)
        print(f"stored: {s['n']} rows over {s['events']} releases · validated surprises {s['validated']} · "
              f"overlapping {s['overlapping']} · full coverage {s['full_coverage']} · by tf {s['by_tf']}")
        print("by family: " + ", ".join(f"{k} {v}" for k, v in s["by_family"].items()))
        print("by asset:  " + ", ".join(f"{k} {v}" for k, v in s["by_asset"].items()))
        for asset in ("GOLD", "SILVER", "US100"):
            a = analysis(db, asset)
            print(f"\n{asset}: {a['n_obs']} clean observations from {a['n_clean']} clean rows "
                  f"({a['sibling_collapsed']} sibling rows collapsed, {a['mixed']} mixed-sign in no bucket, "
                  f"{a['excluded_overlap']} overlapping excluded, {a['unverified_surprises']} unverified surprises not bucketed)")
            for fam in a["families"]:
                for b in fam["buckets"]:
                    st = b["all"]
                    print(f"  {fam['family']:13s} {b['sign']:6s} n={st['n']:3d} ev={b['events']:3d} "
                          f"mean5 {st.get('mean_5')} mean60 {st.get('mean_60')} mean240 {st.get('mean_240')} "
                          f"hit60 {st.get('hit_60_pct')}% cont {st.get('continuation_pct')}% "
                          f"adverse-first {st.get('adverse_first_pct')}% · holdout n={b['holdout']['n']} "
                          f"(events {b['holdout_events']}) hit {b['holdout'].get('hit_60_pct')}% "
                          f"[{b['holdout'].get('hit_60_wilson_low')}–{b['holdout'].get('hit_60_wilson_high')}] · {b['status']}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
