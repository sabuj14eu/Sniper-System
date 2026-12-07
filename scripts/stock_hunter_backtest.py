"""STOCK HUNTER RESEARCH — the harness CLI (5.192, research-v1). RESEARCH ONLY.

    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --plan
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --baseline [--cost-pass s5_c0|all]
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group E [--cost-pass all]
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --variant E1_BUFFER_0_5 --cost-pass s5_c0
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --variant <ID> --spend-holdout --cost-pass s5_c0
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group D                 # the 7 scans as PRE-FILTERS (regime L)
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group D --regime H --cost-pass all   # R2: standalone daily plans

`--plan` prints the registry, the window, the splits and the populations and writes NOTHING. Every other
mode writes `sh_research_runs` rows (and, on an explicit `--spend-holdout`, one `sh_research_holdout_spends`
row per experiment id, refused the second time) and prints the markdown of the results template. Nothing
here reads a quote, places, routes or instructs an order; the production rules are not read, let alone
changed. Regime H (5.259, R2) runs the Group D standalone daily plans over the backfilled daily history,
beside the control H0 (the same plan on every admitted name-day); Groups A and C still refuse.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true", help="print the registry, window, splits and populations; write nothing")
    ap.add_argument("--baseline", action="store_true", help="run B0 with the diagnostics (where the result comes from)")
    ap.add_argument("--group", default="", help="run every registered variant of a group: E, B or D (regime L: D's pre-filters; regime H: D's standalone plans)")
    ap.add_argument("--variant", default="", help="run one registered variant id")
    ap.add_argument("--cost-pass", default="s5_c0", help="s5_c0 | s5_c05 | s10_c0 | s10_c05 | all")
    ap.add_argument("--as-of", default="", help="the last session date of the window (YYYY-MM-DD); default today")
    ap.add_argument("--from", dest="d_from", default="", help="the first session date (YYYY-MM-DD); default the ledger's first")
    ap.add_argument("--regime", default="L", help="L (the live ledger) or H (the daily history: Group D standalone)")
    ap.add_argument("--spend-holdout", action="store_true", help="with --variant: spend the FINAL HOLDOUT once for that experiment id")
    ap.add_argument("--allow-after-23x5", action="store_true",
                    help="regime H: read daily bars after the 23/5 start (2026-12-06) — ONLY after the box has shown what those bars are")
    ap.add_argument("--max-rss-mb", type=int, default=1200, help="regime H: stop (NOT RUNNABLE) before holding more memory than this")
    ap.add_argument("--json", action="store_true", help="print the JSON after the markdown")
    ap.add_argument("--note", default="", help="a sentence stored on the run rows")
    a = ap.parse_args(argv)

    from app.database import SessionLocal, init_db
    from stockhunter.clock import ET
    from stockhunter.research import harness
    from stockhunter.research.ledger import data_fingerprint, load_records, populations, session_dates, split_sessions
    from stockhunter.research.registry import all_variants, load_registry
    from stockhunter.research.report import markdown, markdown_h, to_json

    init_db()
    db = SessionLocal()
    reg = load_registry()
    as_of = (datetime(*[int(x) for x in a.as_of.split("-")], 23, 59, 59, tzinfo=ET).astimezone(timezone.utc)
             if a.as_of else datetime.now(timezone.utc))
    d_from = date.fromisoformat(a.d_from) if a.d_from else None

    if a.plan:
        records = load_records(db, d_from or date(2026, 10, 20), as_of.astimezone(ET).date(), as_of, with_bars=False)
        dates = session_dates(records)
        print(f"registry research-v1 hash={reg['hash']} variants={len(all_variants(reg))} (cap-checked) groups="
              f"{ {g: len(s.get('variants') or []) for g, s in reg['groups'].items()} }")
        print("regime L groups runnable: B, D (pre-filters), E · regime H: D standalone (5.259) · A, C: not built")
        print(f"window: {dates[0] if dates else None} → {dates[-1] if dates else None} · sessions={len(dates)} · splits={split_sessions(dates, reg['splits'])['boundaries']}")
        print(f"populations: {populations(records)}")
        print(f"data fingerprint: {data_fingerprint(db)}")
        print("nothing written.")
        db.close()
        return 0

    if a.spend_holdout and not a.variant:
        print("--spend-holdout needs --variant <ID>: the holdout is spent per experiment id, never for a group", file=sys.stderr)
        return 2
    if a.variant:
        vids = [a.variant]
    elif a.group:
        regime_use = "standalone" if a.regime.upper() == "H" else None
        vids = [v["id"] for g, v in all_variants(reg) if g == a.group.upper()
                and (g != "D" or v.get("use") == (regime_use or "prefilter"))]
        if not vids:
            print(f"no registered variants in group {a.group!r}", file=sys.stderr)
            return 2
    elif a.baseline:
        vids = []
    else:
        ap.print_help()
        return 2
    passes = [p["name"] for p in reg["costs"]["passes"]] if a.cost_pass == "all" else [a.cost_pass]
    rc = 0
    if a.regime.upper() == "H":
        from stockhunter.research.daily import collect, run_h
        from stockhunter.research.registry import find_variant

        bad = [v for v in vids if not (find_variant(reg, v)[0] == "D" and find_variant(reg, v)[1].get("use") == "standalone")]
        if bad or not vids:
            print(f"NOT RUNNABLE: regime H runs the Group D standalone plans only; refused: {bad or 'no variant'}", file=sys.stderr)
            db.close()
            return 3
        try:
            col = collect(db, reg, vids, d_from=d_from, d_to=as_of.astimezone(ET).date(), allow_after_23x5=a.allow_after_23x5,
                          max_rss_mb=a.max_rss_mb)      # one pass over the history, shared by every cost pass
        except NotImplementedError as exc:
            print(f"NOT RUNNABLE: {exc}", file=sys.stderr)
            db.close()
            return 3
        from stockhunter.research.daily import rss_mb
        print(f"collected: {sum(len(v) for v in col.trades.values())} plans over {len(vids)} variants, control {len(col.control)}, "
              f"process memory {rss_mb()} MB", flush=True)
        for cp in passes:
            res = run_h(db, reg, vids, cp, d_from=d_from, d_to=as_of.astimezone(ET).date(), spend_holdout=a.spend_holdout,
                        note=a.note, collected=col)
            print(markdown_h(res))
            if a.json:
                print(to_json(res))
            print()
        db.close()
        return 0
    for cp in passes:
        try:
            res = harness.run(db, reg, vids, cp, as_of, d_from=d_from, regime=a.regime.upper(), spend_holdout=a.spend_holdout, note=a.note)
        except NotImplementedError as exc:
            print(f"NOT RUNNABLE: {exc}", file=sys.stderr)
            rc = 3
            continue
        print(markdown(res))
        if a.json:
            print(to_json(res))
        print()
    db.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
