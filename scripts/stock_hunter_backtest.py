"""STOCK HUNTER RESEARCH — the harness CLI (5.186, research-v1). RESEARCH ONLY.

    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --plan
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --baseline [--cost-pass s5_c0|all]
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group E [--cost-pass all]
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --variant E1_BUFFER_0_5 --cost-pass s5_c0
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --variant <ID> --spend-holdout --cost-pass s5_c0

`--plan` prints the registry, the window, the splits and the populations and writes NOTHING. Every other
mode writes `sh_research_runs` rows (and, on an explicit `--spend-holdout`, one `sh_research_holdout_spends`
row per experiment id, refused the second time) and prints the markdown of the results template. Nothing
here reads a quote, places, routes or instructs an order; the production rules are not read, let alone
changed. Regime H refuses until R2 (the replay engine over backfilled history).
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
    ap.add_argument("--group", default="", help="run every registered variant of a group: E or B (regime L)")
    ap.add_argument("--variant", default="", help="run one registered variant id")
    ap.add_argument("--cost-pass", default="s5_c0", help="s5_c0 | s5_c05 | s10_c0 | s10_c05 | all")
    ap.add_argument("--as-of", default="", help="the last session date of the window (YYYY-MM-DD); default today")
    ap.add_argument("--from", dest="d_from", default="", help="the first session date (YYYY-MM-DD); default the ledger's first")
    ap.add_argument("--regime", default="L", help="L (ledger) — H refuses until R2")
    ap.add_argument("--spend-holdout", action="store_true", help="with --variant: spend the FINAL HOLDOUT once for that experiment id")
    ap.add_argument("--json", action="store_true", help="print the JSON after the markdown")
    ap.add_argument("--note", default="", help="a sentence stored on the run rows")
    a = ap.parse_args(argv)

    from app.database import SessionLocal, init_db
    from stockhunter.clock import ET
    from stockhunter.research import harness
    from stockhunter.research.ledger import data_fingerprint, load_records, populations, session_dates, split_sessions
    from stockhunter.research.registry import all_variants, load_registry
    from stockhunter.research.report import markdown, to_json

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
        print(f"regime L groups runnable now: B (1h now; daily needs the backfill), E · regime H (A, C, D): R2 after the backfill")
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
        vids = [v["id"] for g, v in all_variants(reg) if g == a.group.upper()]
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
