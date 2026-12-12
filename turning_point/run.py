"""`python -m turning_point.run --job measure|skill|call|outcomes|calibration` — one pass, prints JSON.

Runs in its own container (compose service `turning_point`, profile `research`, never started
by `docker compose up -d`). The app process never imports this module.

  --job measure   one symbol, one tf, newest window: seconds per call, the resolved model
                  revision (PIN IT), the probabilities. Nothing stored. Run this FIRST and size
                  --step / --max-points from the number, never from hope.
  --job skill     P1: per symbol × tf, --segment search (default) or holdout (spent once).
  --job call      P2: one shadow call per symbol × tf at the newest closed bar (stale → UNKNOWN).
  --job outcomes  fill outcomes that have H closed bars behind them.
  --job calibration   per-cell n / hit rate / Brier / label.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone

from turning_point.config import FROZEN_HASH, QUESTION


def _db():
    from app.database import SessionLocal, init_db

    init_db()
    return SessionLocal()


def _now(s: str | None):
    return datetime.fromisoformat(s) if s else datetime.now(timezone.utc)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True, choices=["measure", "skill", "call", "outcomes", "calibration"])
    ap.add_argument("--sampler", default="kronos", choices=["kronos", "fake", "analog"])
    ap.add_argument("--symbol", default="")
    ap.add_argument("--tf", default="")
    ap.add_argument("--segment", default="search", choices=["search", "holdout"])
    ap.add_argument("--step", type=int, default=24, help="bars between as-of points")
    ap.add_argument("--max-points", type=int, default=60)
    ap.add_argument("--now", default=None)
    a = ap.parse_args(argv)

    from turning_point.sampler import build_sampler
    from turning_point.settings import get_tp_settings

    s = get_tp_settings()
    symbols = [a.symbol.upper()] if a.symbol else s.symbol_list()
    tfs = [a.tf] if a.tf else s.tf_list()
    now = _now(a.now)
    db = _db()
    try:
        if a.job == "measure":
            from app.models.trading import Candle
            from app.services.market_time import closed_only
            from turning_point.question import atr, probabilities, word

            sym, tf = symbols[0], tfs[0]
            t0 = time.monotonic()
            sampler = build_sampler(a.sampler)
            load_s = time.monotonic() - t0
            from turning_point.sampler import draw, history_needed

            closed = closed_only(db.query(Candle).filter(Candle.symbol == sym, Candle.tf == tf)
                                 .order_by(Candle.ts.asc()).all(), tf, now)
            bars = closed[-QUESTION["lookback_bars"]:]
            if len(bars) < QUESTION["min_bars"] or len(closed) < history_needed(sampler):
                out = {"state": "TOO_FEW", "symbol": sym, "tf": tf, "closed_bars": len(closed),
                       "needed": max(QUESTION["min_bars"], history_needed(sampler))}
            else:
                av = atr(bars)
                t1 = time.monotonic()
                paths = draw(sampler, bars, tf, QUESTION["paths"], QUESTION["horizon_bars"], history=closed)
                secs = time.monotonic() - t1
                pr = probabilities(paths, bars[-1].close, av)
                from turning_point.sampler import paths_diagnostics
                diag = paths_diagnostics(paths, bars[-1].close)
                out = {"state": "MEASURED" if not diag["fault"] else "FAULT", "diagnostics": diag, "symbol": sym, "tf": tf, "as_of": bars[-1].ts.isoformat(),
                       "closed_bars": len(closed), "model_repo": sampler.repo, "model_revision": sampler.revision,
                       "config_hash": FROZEN_HASH, "paths": pr["n"], "seconds_load": round(load_s, 1),
                       "seconds_per_call": round(secs, 1), "p_up": pr["p_up"], "p_down": pr["p_down"],
                       "p_range": pr["p_range"], "word": word(pr["p_up"], pr["p_down"]) if not diag["fault"] else "UNKNOWN",
                       "atr": av, "threads": getattr(s, "threads", None),
                       "note": "nothing stored; pin BB_TURNING_POINT_MODEL_REVISION to model_revision"}
            print(json.dumps(out, indent=1, default=str))
            return 0
        if a.job == "skill":
            from turning_point.skill_test import report_text, run_cell

            sampler = build_sampler(a.sampler)
            cells = [run_cell(db, sampler, sym, tf, a.segment, a.step, a.max_points, now)
                     for sym in symbols for tf in tfs]
            print(json.dumps(cells, indent=1, default=str))
            print(report_text(cells))
            return 0
        if a.job == "call":
            from turning_point.calls import make_call

            sampler = build_sampler(a.sampler)
            print(json.dumps([make_call(db, sampler, sym, tf, now) for sym in symbols for tf in tfs],
                             indent=1, default=str))
            return 0
        if a.job == "outcomes":
            from turning_point.calls import fill_outcomes

            print(json.dumps({"filled": fill_outcomes(db, now)}))
            return 0
        from turning_point.calls import calibration

        print(json.dumps(calibration(db, a.symbol.upper() or None, a.tf or None), indent=1, default=str))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
