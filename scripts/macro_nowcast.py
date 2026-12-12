"""`python -m scripts.macro_nowcast --job fetch|backtest|report|live` — MACRO NOWCAST, one pass.

  --job live       v5.275: refresh first prints, score what printed, write the calls that can be written,
                   then print each indicator's open call or why there is none.

  --job fetch      pull FIRST PRINTS (ALFRED via the FRED API, output_type=4) for every series the family
                   needs; needs BB_FRED_API_KEY in .env (NOT RUNNABLE without it — said, never defaulted).
  --job backtest   --indicator "Non-Farm Payrolls" [--variant leading|persist|both] [--segment search|holdout]
  --job report     the stored rows per indicator × variant × segment, recomputed from rows.
Runs inside the app container (`docker compose exec -T app python -m scripts.macro_nowcast ...`): seconds.
"""
from __future__ import annotations

import argparse
import json
import sys

from app.services.macro_nowcast import CONFIG_HASH, FAMILY, VARIANTS, fetch_first_prints, report_text, run_backtest, store_first_prints


def _db():
    from app.database import SessionLocal, init_db

    init_db()
    return SessionLocal()


def needed_series() -> list[str]:
    out = []
    for spec in FAMILY.values():
        out.append(spec["target"][0])
        for sid, _, _ in (spec.get("leading") or []):
            out.append(sid)
    return sorted(set(out))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True, choices=["fetch", "backtest", "report", "live"])
    ap.add_argument("--indicator", default="")
    ap.add_argument("--variant", default="both", choices=["leading", "persist", "both"])
    ap.add_argument("--segment", default="search", choices=["search", "holdout"])
    a = ap.parse_args(argv)
    db = _db()
    try:
        if a.job == "fetch":
            from app.config import get_settings

            key = get_settings().fred_api_key
            out = []
            for sid in needed_series():
                rows, status = fetch_first_prints(sid, key)
                rec = {"series": sid, "status": status}
                if rows:
                    rec.update(store_first_prints(db, sid, rows))
                    rec["oldest"], rec["newest"] = str(rows[0][0]), str(rows[-1][0])
                out.append(rec)
            print(json.dumps(out, indent=1))
            return 0
        if a.job == "live":
            # v5.275 — one pass of the live nowcast, as the sweeper runs it: refresh, score, make. Prints
            # one line per indicator: the open call beside the market's forecast, or why there is none.
            from app.services.macro_nowcast_live import panel, run_once

            res = run_once(db)
            print(f"live nowcast: {res['refresh']} · scored {res['scored']} · new calls {res['new_calls']}")
            for r in panel(db)["rows"]:
                if r["ours"]:
                    kind = "PREVIEW (not written)" if r["preview"] else "CALL"
                    print(f"  {r['label']:24} {r['period']:>22} | {kind} ours {r['ours']} | market {r['market'] or '-'} "
                          f"| same as last {r['same_as_last']} | 12-avg {r['average_12']} | rule {r['variant']} "
                          f"| record n={r['record']['n']}")
                else:
                    print(f"  {r['label']:24} {(r['period'] or '-'):>22} | {r['state']}: {r['why'][:150]}")
            return 0
        indicators = [a.indicator] if a.indicator else list(FAMILY)
        variants = list(VARIANTS) if a.variant == "both" else [a.variant]
        if a.job == "backtest":
            cells = [run_backtest(db, ind, v, a.segment) for ind in indicators for v in variants]
            print(json.dumps(cells, indent=1, default=str))
            print(report_text(cells))
            return 0
        from app.models.trading import MacroNowcast
        from app.services.macro_nowcast import report

        cells = []
        for ind in indicators:
            for v in variants:
                for seg in ("search", "holdout"):
                    rows = db.query(MacroNowcast).filter(MacroNowcast.kind == "backtest", MacroNowcast.segment == seg,
                                                         MacroNowcast.indicator == ind, MacroNowcast.variant == v,
                                                         MacroNowcast.config_hash == CONFIG_HASH).all()
                    if rows:
                        cells.append({"indicator": ind, "variant": v, "segment": seg, "config_hash": CONFIG_HASH,
                                      "state": "DONE", "points": len(rows), **report(rows)})
        print(report_text(cells))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
