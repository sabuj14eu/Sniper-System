"""CRYPTO HUNTER TERMINAL — the two reading panels beside the chart (v5.299): DETAILS and PERFORMANCE.

A SCREEN, not an engine. Shyam's word of 26 Dec 2026: "make terminal more informatic as tradingview also look
trendspider they have strategy better performance". Two panels that READ what is already stored:

- DETAILS: one pair on every stored timeframe at once (trend of the scanner's own EMA 20 / 50, where the close is
  against EMA 200, RSI 14, MACD histogram, ATR as % of price, relative volume, how old the newest closed bar is),
  and how far the price has moved over fixed spans of stored closed bars.
- PERFORMANCE: what happened to the scanner's OWN paper signals, in the Performance page's own numbers and words
  (`readmodel.performance`), plus the running sum of R as a curve.

Laws this module carries:
- CLOSED candles only, from `ch_candles`; nothing fetched, nothing stored, nothing written.
- NO TOTAL, NO VERDICT. The table states each reading and where it comes from. It deliberately has no "strong buy"
  gauge: adding readings up with hand-set weights would be an untested rule wearing a dial (the same reason the
  crypto plan gives for Chart Read's total). A row whose newest bar is STALE says STALE, and its readings are greyed
  by the page, never passed off as current (Freshness Law).
- PERFORMANCE IS EVIDENCE, NOT A RANKING. Paper outcomes of real (not synthetic) signals, with the Evidence Law label
  of every cell (n < 20 is luck; judge at about 100) and the page's own sentence that no edge is claimed. Cells are
  listed by family and direction in name order, never sorted by return.
- No engine module may import this file (a test holds that).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter.clock import TF_MINUTES, aware, candle_close
from cryptohunter.models import ChSignal

from .terminal import (ATR_PERIOD, RSI_PERIOD, RVOL_BASE, TIMEFRAMES, _closed_bars, atr_series, clean_symbol, ema_series, freshness, grace_min, macd_series,
                       rsi_series)
from cryptohunter.indicators import median_quote_volume

RULE = "crypto_hunter-terminal-panels-v1"
OVERVIEW_BARS = 420                       # enough for an EMA 200 to have settled on every timeframe that stores them
# label, the timeframe whose stored closed bars are read, how many of its bars back
SPANS = (("1h", "5m", 12), ("4h", "15m", 16), ("24h", "1h", 24), ("7d", "4h", 42), ("30d", "1d", 30))
OVERVIEW_NOTE = ("Readings of the STORED CLOSED bars, one row per timeframe. No total and no verdict: these are measurements, not a plan — "
                 "the scanner's plan is the only plan on this screen. UNTESTED as a set.")
CURVE_NOTE = ("Running sum of result R over the resolved paper signals, in the order their outcome candle closed. GROSS R as the outcome "
              "recorder wrote it (the cost estimate is in the table). Paper, closed candles, not a backtest; no edge is claimed.")


def _epoch(dt: datetime) -> int:
    return int(aware(dt).timestamp())


def _pct(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None or b == 0 else round((a - b) / b * 100.0, 3)


def tf_row(rows: list, tf: str, now: datetime, grace: float) -> dict:
    """What one timeframe's stored closed bars measure at their newest bar. Every field is None when it does not exist."""
    out = {"tf": tf, "n": len(rows), "close": None, "last_close": None, "freshness": freshness(None, tf, now, grace), "ema20": None, "ema50": None, "ema200": None,
           "trend": None, "vs_ema200": None, "rsi": None, "macd_hist": None, "macd_side": None, "atr": None, "atr_pct": None, "rvol": None, "gaps": 0,
           "test_data": False}
    if not rows:
        return out
    step = timedelta(minutes=TF_MINUTES[tf])
    closes = [r.close for r in rows]
    last = rows[-1]
    e20, e50, e200 = ema_series(closes, 20)[-1], ema_series(closes, 50)[-1], ema_series(closes, 200)[-1]
    hist = macd_series(closes)[2][-1]
    atr = atr_series(rows, ATR_PERIOD)[-1]
    med = median_quote_volume(rows[:-1], RVOL_BASE)
    lc = candle_close(last.open_time, tf)
    out.update({"close": last.close, "last_close": aware(lc).isoformat(), "freshness": freshness(lc, tf, now, grace), "ema20": e20, "ema50": e50, "ema200": e200,
                "trend": None if e20 is None or e50 is None else "UP" if e20 > e50 else "DOWN" if e20 < e50 else "FLAT",
                "vs_ema200": None if e200 is None else "ABOVE" if last.close > e200 else "BELOW" if last.close < e200 else "AT",
                "rsi": rsi_series(closes, RSI_PERIOD)[-1], "macd_hist": hist, "macd_side": None if hist is None else "+" if hist > 0 else "-" if hist < 0 else "0",
                "atr": atr, "atr_pct": None if atr is None or not last.close else round(atr / last.close * 100.0, 3),
                "rvol": round(last.quote_volume / med, 3) if med and last.quote_volume is not None else None,
                "gaps": sum(1 for i in range(1, len(rows)) if aware(rows[i].open_time) - aware(rows[i - 1].open_time) != step),
                "test_data": any((r.source or "") == "synthetic" for r in rows)})
    return out


def span_change(rows: list, tf: str, back: int, now: datetime, grace: float) -> dict:
    """The newest stored close against the close `back` bars before it — only when those bars are all there (the two
    bars must be exactly `back` steps apart) and the newest one is fresh. Otherwise the reason, never a number."""
    if len(rows) <= back:
        return {"pct": None, "why": "not enough stored %s bars" % tf}
    a, b = rows[-1], rows[-1 - back]
    if aware(a.open_time) - aware(b.open_time) != timedelta(minutes=TF_MINUTES[tf] * back):
        return {"pct": None, "why": "a hole in the stored %s bars" % tf}
    f = freshness(candle_close(a.open_time, tf), tf, now, grace)
    if f["state"] != "LIVE":
        return {"pct": None, "why": "the newest stored %s bar is %s" % (tf, f["state"])}
    return {"pct": _pct(a.close, b.close), "why": "", "from": aware(candle_close(b.open_time, tf)).isoformat(), "to": aware(candle_close(a.open_time, tf)).isoformat(),
            "high": max(r.high for r in rows[-back:]), "low": min(r.low for r in rows[-back:])}


def overview(db: Session, symbol: str, now: datetime, cfg: dict | None = None) -> dict:
    """One pair on every stored timeframe, and its moves over fixed spans. Read-only; computed when asked, kept nowhere."""
    symbol = clean_symbol(symbol)
    now = aware(now)
    out = {"rule": RULE, "symbol": symbol, "as_of": now.isoformat(), "executable": False, "tested": False, "note": OVERVIEW_NOTE, "rows": [], "spans": [],
           "range_24h": None, "test_data": False}
    if not symbol:
        return {**out, "error": "no such pair"}
    grace = grace_min(cfg)
    bars = {tf: _closed_bars(db, symbol, tf, now, OVERVIEW_BARS) for tf in TIMEFRAMES}
    out["rows"] = [tf_row(bars[tf], tf, now, grace) for tf in TIMEFRAMES]
    out["test_data"] = any(r["test_data"] for r in out["rows"])
    for label, tf, back in SPANS:
        out["spans"].append({"label": label, "tf": tf, "bars": back, **span_change(bars[tf], tf, back, now, grace)})
    day = out["spans"][2]
    if day.get("pct") is not None:
        out["range_24h"] = {"high": day["high"], "low": day["low"], "close": bars["1h"][-1].close, "from": day["from"], "to": day["to"],
                            "source": "the last 24 stored closed 1h bars"}
    return out


def performance_panel(db: Session, now: datetime, symbol: str = "", curve_limit: int = 2000) -> dict:
    """The Performance page's own numbers (`readmodel.performance`: real signals only, synthetic excluded) and the
    running sum of result R, plus the same for one pair. Nothing is judged here and nothing is ranked."""
    from cryptohunter.readmodel import _resolved, _stats, evidence_label, performance
    from cryptohunter.models import ChOutcome

    symbol = clean_symbol(symbol)
    now = aware(now)
    perf = performance(db)
    sigs = db.query(ChSignal).filter(ChSignal.data_source != "synthetic").order_by(ChSignal.created_at).all()
    resolved = _resolved(sigs)
    resolved.sort(key=lambda s: (aware(s.status_candle_ts or s.updated_at or s.created_at), s.signal_id))
    run, peak, curve = 0.0, 0.0, []
    for s in resolved:
        run += s.result_r
        peak = max(peak, run)
        curve.append({"time": _epoch(s.status_candle_ts or s.updated_at or s.created_at), "r": round(s.result_r, 3), "cum": round(run, 3), "dd": round(run - peak, 3),
                      "symbol": s.symbol, "family": s.family, "direction": s.direction})
    mine = [s for s in resolved if s.symbol == symbol] if symbol else []
    outcomes = {o.signal_id: o for o in db.query(ChOutcome).filter(ChOutcome.signal_id.in_([s.signal_id for s in mine] or [""])).all()}
    keep = ("n", "wins", "losses", "breakeven", "win_rate_pct", "mean_r", "median_r", "gross_r", "net_r", "expectancy_net_r", "n_with_cost_model", "profit_factor",
            "profit_factor_note", "max_drawdown_r", "max_drawdown_note", "label", "verdict", "by_exit")
    slim = lambda st: {k: st.get(k) for k in keep}                                                    # noqa: E731
    return {"rule": RULE, "as_of": now.isoformat(), "executable": False, "validation": perf["validation"], "holdout": perf["holdout"], "note": CURVE_NOTE,
            "total": slim(perf["total"]), "by_direction": {d: slim(v) for d, v in perf["by_direction"].items()},
            "cells": [{"family": c["family"], "direction": c["direction"], **slim(c)} for c in perf["cells"]],
            "signals": perf["signals"], "open": perf["open"], "unfilled": perf["unfilled"], "ambiguous": perf["ambiguous"],
            "curve": curve[-curve_limit:], "curve_total": len(curve), "curve_label": evidence_label(len(curve)),
            "symbol": symbol, "pair": slim(_stats(mine, outcomes)) if symbol else None,
            "pair_rows": [{"signal_id": s.signal_id, "family": s.family, "direction": s.direction, "result_r": round(s.result_r, 3), "status": s.status,
                           "time": _epoch(s.status_candle_ts or s.updated_at or s.created_at)} for s in mine[-30:]][::-1],
            "synthetic_excluded": True}
