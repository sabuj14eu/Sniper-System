"""CRYPTO HUNTER TERMINAL — the read model of the viewing terminal (v5.297).

A SCREEN, not an engine. Everything here READS the ch_* rows the service
already wrote and shapes them for one page: candles for a chart, the
plans drawn on it, and the list of pairs the newest complete scan
evaluated. It writes nothing, decides nothing and changes no threshold.

Laws this module carries (the package's own, restated where a chart could
break them):
- CLOSED candles only. `ch_candles` never holds a forming candle, and a
  row whose close is still ahead of `now` is dropped here all the same,
  so the chart cannot show a bar the engine could not have seen.
- The chart and the engine read ONE table. No second price source, no
  live tick, no candle built here. A gap in the stored series stays a gap
  and is counted, never filled.
- Stale is said, not hidden. Every chart answer carries the source, the
  newest closed candle's close time, its age and LIVE / STALE / UNKNOWN by
  the engine's own rule (age <= timeframe + grace, `families.compute_metrics`).
- The lines are DISPLAY. The moving averages are the SignalMesh Terminal's
  "Indicators" list (SMA 20, EMA 20 / 50 / 100 / 200), copied as a list, not
  linked: no import and no call between the two. Every EMA and the Wilder
  ATR 14 use the arithmetic of `cryptohunter.indicators` (a test holds every
  bar of each series equal to the engine's function), so the EMA 20 / 50
  drawn here are the scanner's own. No gate, score or status reads a line
  from here.
- Research, non-executable: no order field leaves this module.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter import MARKET, SYSTEM
from cryptohunter.clock import TF_MINUTES, aware, candle_close
from cryptohunter.indicators import median_quote_volume, true_range
from cryptohunter.models import ChCandidate, ChCandle, ChSignal, ChSignalEvent

RULE = "crypto_hunter-terminal-v1"
TIMEFRAMES = ("5m", "15m", "1h", "4h", "1d")        # what ch_candles stores
ATR_PERIOD = 14
RSI_PERIOD = 14
RVOL_BASE = 96                                      # the scanner's own baseline: the median of the prior 96 bars (its rule reads the 15m)
# id, label, kind, period, colour, on by default. The Terminal's five in its order, then VWAP. On at first: Shyam's
# crypto package of 25 Dec 2026 (EMA 20 / 50 / 200, VWAP; RSI 14, ATR 14 and volume are beside them, not in this list).
INDICATORS = (("sma20", "SMA 20", "sma", 20, "#eab308", False), ("ema20", "EMA 20", "ema", 20, "#38bdf8", True), ("ema50", "EMA 50", "ema", 50, "#f472b6", True),
              ("ema100", "EMA 100", "ema", 100, "#a78bfa", False), ("ema200", "EMA 200", "ema", 200, "#fb923c", True),
              ("vwap", "VWAP", "vwap", 0, "#e2e8f0", True))
DEFAULT_BARS, MAX_BARS = 300, 1000
WARMUP = 400                                        # extra bars read before the window, so a long average has bars to start from
DEFAULT_GRACE_MIN = 3.0                             # families.compute_metrics' default; the tracked YAML overrides it
PLAN_STATUSES = ("QUALIFIED", "CONFLICT_REVIEW", "WAITING_CONFIRMATION", "WAIT_ENTRY", "GATE_FAIL", "MISSED", "DAY_LIMIT")
NOTE = ("RESEARCH — NON-EXECUTABLE. Stored CLOSED candles only (the same rows the scanner reads); nothing here is a live "
        "price, and no line on this chart is a gate.")


def _epoch(dt: datetime) -> int:
    return int(aware(dt).timestamp())


def _iso(dt: datetime | None) -> str | None:
    return aware(dt).isoformat() if dt else None


def live_addresses(settings=None) -> tuple[str, str]:
    """Where the BROWSER reads the forming bar from: Binance's public market-data stream and REST address, as the
    scanner's own settings name them. Public, no key. An address that is not wss:// / https:// is not handed to a
    page (the page then says it has no stream). This server opens no connection for it and stores nothing of it."""
    if settings is None:
        from .settings import CryptoHunterSettings
        settings = CryptoHunterSettings()
    ws = (getattr(settings, "binance_ws_url", "") or "").strip().rstrip("/")
    rest = (getattr(settings, "binance_base_url", "") or "").strip().rstrip("/")
    ok = lambda u, scheme: u.startswith(scheme) and not any(ch in u for ch in ' "\'<>')        # noqa: E731
    return (ws if ok(ws, "wss://") else "", rest if ok(rest, "https://") else "")


# The Smart Money studies of the SignalMesh Terminal, copied (terminal_smc.py). id, label. All off until switched on.
SMC_STUDIES = (("sr", "S/R"), ("fvg", "FVG"), ("bos", "BOS"), ("choch", "CHoCH"), ("ob", "Order Blocks"), ("liq", "Liquidity"), ("idm", "Inducement"))


def _closed_bars(db: Session, symbol: str, tf: str, now: datetime, limit: int) -> list:
    """The newest `limit` candles of one series that are CLOSED at `now`, oldest first (the reader `chart` uses)."""
    step = timedelta(minutes=TF_MINUTES[tf])
    rows = (db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - step)
            .order_by(ChCandle.open_time.desc()).limit(limit).all())
    rows.reverse()
    return [r for r in rows if candle_close(r.open_time, tf) <= now]


def smc(db: Session, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS) -> dict:
    """The smc-v1 structures of one pair on one timeframe, from exactly the stored CLOSED bars the chart draws (no
    warm-up bars: a structure is on the screen or it does not exist). Plus the previous day / week / session extremes
    from the stored closed 1d and 1h bars. Display only; computed when asked and kept nowhere."""
    from . import terminal_smc as S

    symbol = clean_symbol(symbol)
    now = aware(now)
    bars = max(1, min(int(bars or DEFAULT_BARS), MAX_BARS))
    if tf not in TIMEFRAMES or not symbol:
        return {"symbol": symbol, "tf": tf, "state": "NOT_AVAILABLE", "note": "unknown timeframe" if symbol else "no such pair", "rule": S.RULE,
                "executable": False, "key_levels": [], "test_data": False, "as_of": now.isoformat()}
    rows = _closed_bars(db, symbol, tf, now, bars)
    as_bars = lambda rs: [{"t": _epoch(r.open_time), "o": r.open, "h": r.high, "l": r.low, "c": r.close} for r in rs]       # noqa: E731
    out = S.analyse(symbol, tf, as_bars(rows), source=rows[-1].source or "" if rows else "")
    out["calculated_at"] = now.isoformat()                      # the platform's clock, as every other reading here
    daily, hourly = _closed_bars(db, symbol, "1d", now, 30), _closed_bars(db, symbol, "1h", now, 24 * 9)
    out["key_levels"] = S.key_levels(as_bars(daily), as_bars(hourly), now) if rows and daily and hourly else []
    out["test_data"] = any((r.source or "") == "synthetic" for r in rows)
    out["executable"] = False
    out["as_of"] = now.isoformat()
    return out


def clean_symbol(symbol: str) -> str:
    """Upper-case letters and digits only, at most 24 (the column's width). Anything else is no symbol."""
    s = (symbol or "").strip().upper()
    return s if s.isalnum() and s.isascii() and len(s) <= 24 else ""


def grace_min(cfg: dict | None = None) -> float:
    """The engine's candle grace from the tracked YAML; its documented default when the file cannot be read."""
    if cfg is None:
        try:
            from cryptohunter.config import load_thresholds

            cfg = load_thresholds()
        except Exception:  # noqa: BLE001 — a screen must not fall over on a config fault; the strip already names it
            cfg = {}
    return float(((cfg or {}).get("freshness") or {}).get("candle_grace_min", DEFAULT_GRACE_MIN))


def ema_series(values: list[float], n: int) -> list[float | None]:
    """`indicators.ema` kept at every bar: SMA seed over the first n, then k = 2/(n+1). None until n values exist."""
    out: list[float | None] = [None] * len(values)
    if n <= 0 or len(values) < n:
        return out
    k = 2.0 / (n + 1)
    e = sum(values[:n]) / n
    out[n - 1] = e
    for i in range(n, len(values)):
        e = values[i] * k + e * (1 - k)
        out[i] = e
    return out


def sma_series(values: list[float], n: int) -> list[float | None]:
    """The plain mean of the last n values at every bar. None until n values exist."""
    out: list[float | None] = [None] * len(values)
    if n <= 0 or len(values) < n:
        return out
    total = sum(values[:n])
    out[n - 1] = total / n
    for i in range(n, len(values)):
        total += values[i] - values[i - n]
        out[i] = total / n
    return out


def _rsi(gain: float, loss: float) -> float | None:
    if gain == 0 and loss == 0:
        return None                                 # a flat series has no RSI: not 50, not 100
    return 100.0 if loss == 0 else 100.0 - 100.0 / (1.0 + gain / loss)


def rsi_series(values: list[float], n: int = RSI_PERIOD) -> list[float | None]:
    """Wilder's RSI at every bar: the first average gain and loss are the plain means of the first n changes, then
    each is smoothed by (previous * (n - 1) + this) / n. None until n changes exist."""
    out: list[float | None] = [None] * len(values)
    if n <= 0 or len(values) <= n:
        return out
    gain = sum(max(values[i] - values[i - 1], 0.0) for i in range(1, n + 1)) / n
    loss = sum(max(values[i - 1] - values[i], 0.0) for i in range(1, n + 1)) / n
    out[n] = _rsi(gain, loss)
    for i in range(n + 1, len(values)):
        d = values[i] - values[i - 1]
        gain, loss = (gain * (n - 1) + max(d, 0.0)) / n, (loss * (n - 1) + max(-d, 0.0)) / n
        out[i] = _rsi(gain, loss)
    return out


def vwap_series(candles: list, tf: str) -> list[float | None]:
    """The UTC-day VWAP at every bar: sum of quote volume / sum of base volume since 00:00 UTC. Both volumes are the
    exchange's own, so this is the traded average itself, not a typical-price estimate. It is not drawn where it would
    be false: None until a day's first bar (00:00 UTC) is in the series, None for the rest of a day once a bar of that
    day is missing or has no volume, and None on the 1d chart (one bar is the whole day)."""
    out: list[float | None] = [None] * len(candles)
    if tf == "1d" or tf not in TF_MINUTES:
        return out
    step, quote, base, whole, prev = TF_MINUTES[tf] * 60, 0.0, 0.0, False, None
    for i, c in enumerate(candles):
        t = _epoch(c.open_time)
        if t % 86400 == 0:
            quote, base, whole = 0.0, 0.0, True
        elif prev is None or t - prev != step:
            whole = False
        prev = t
        if whole and (c.quote_volume is None or c.volume is None or c.volume < 0 or c.quote_volume < 0):
            whole = False
        if not whole:
            continue
        quote, base = quote + c.quote_volume, base + c.volume
        if base > 0:
            out[i] = quote / base
    return out


def volume_median_series(candles: list, n: int = RVOL_BASE) -> list[float | None]:
    """At every bar, the median quote volume of the PRIOR n bars by the scanner's own function (`median_quote_volume`:
    the baseline of its relative-volume gate). The bar itself is not in its own baseline."""
    return [median_quote_volume(candles[:i], n) for i in range(len(candles))]


def atr_series(candles: list, n: int = ATR_PERIOD) -> list[float | None]:
    """`indicators.atr` (Wilder) kept at every bar. None until n+1 candles exist."""
    out: list[float | None] = [None] * len(candles)
    if n <= 0 or len(candles) < n + 1:
        return out
    trs = [true_range(candles[i], candles[i - 1]) for i in range(1, len(candles))]
    a = sum(trs[:n]) / n
    out[n] = a
    for j in range(n, len(trs)):
        a = (a * (n - 1) + trs[j]) / n
        out[j + 1] = a
    return out


def freshness(last_close: datetime | None, tf: str, now: datetime, grace: float) -> dict:
    """LIVE / STALE / UNKNOWN by the engine's own rule: age since the newest closed candle's CLOSE <= timeframe + grace."""
    limit = TF_MINUTES[tf] + grace
    if last_close is None:
        return {"state": "UNKNOWN", "age_min": None, "limit_min": limit}
    age = round((aware(now) - aware(last_close)).total_seconds() / 60, 1)
    return {"state": "LIVE" if 0 <= age <= limit else "STALE", "age_min": age, "limit_min": limit}


def chart(db: Session, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS, cfg: dict | None = None) -> dict:
    """The newest `bars` CLOSED candles of one pair on one timeframe, oldest first, with the engine's lines."""
    symbol = clean_symbol(symbol)
    now = aware(now)
    bars = max(1, min(int(bars or DEFAULT_BARS), MAX_BARS))
    base = {"rule": RULE, "system": SYSTEM, "market": MARKET, "executable": False, "symbol": symbol, "tf": tf, "as_of": now.isoformat(), "note": NOTE,
            "candles": [], "lines": {i[0]: [] for i in INDICATORS}, "rsi": [], "vol_median": [], "atr": [], "atr_last": None, "n": 0, "gaps": 0, "source": "", "sources": [],
            "last_close": None, "test_data": False}
    if tf not in TIMEFRAMES or not symbol:
        return {**base, "freshness": {"state": "UNKNOWN", "age_min": None, "limit_min": None},
                "error": "unknown timeframe" if symbol else "no such pair"}
    step = timedelta(minutes=TF_MINUTES[tf])
    rows = (db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - step)
            .order_by(ChCandle.open_time.desc()).limit(bars + WARMUP).all())
    rows.reverse()
    rows = [r for r in rows if candle_close(r.open_time, tf) <= now]          # closed at `now`, whatever the row says
    if not rows:
        return {**base, "freshness": freshness(None, tf, now, grace_min(cfg))}
    closes = [r.close for r in rows]
    l_all = {i[0]: vwap_series(rows, tf) if i[2] == "vwap" else (sma_series if i[2] == "sma" else ema_series)(closes, i[3]) for i in INDICATORS}
    rsi_all, med_all = rsi_series(closes, RSI_PERIOD), volume_median_series(rows, RVOL_BASE)
    a_all = atr_series(rows, ATR_PERIOD)
    cut = max(0, len(rows) - bars)
    shown = rows[cut:]
    gaps = sum(1 for i in range(1, len(shown)) if aware(shown[i].open_time) - aware(shown[i - 1].open_time) != step)
    sources = sorted({r.source or "" for r in shown})
    last_close = candle_close(shown[-1].open_time, tf)
    return {**base,
            "candles": [{"time": _epoch(r.open_time), "open": r.open, "high": r.high, "low": r.low, "close": r.close,
                         "volume": r.quote_volume if r.quote_volume is not None else None,
                         "rvol": round(r.quote_volume / m, 3) if m and r.quote_volume is not None else None} for r, m in zip(shown, med_all[cut:])],
            "lines": {k: [{"time": _epoch(r.open_time), "value": v} for r, v in zip(shown, line[cut:]) if v is not None] for k, line in l_all.items()},
            "atr": [{"time": _epoch(r.open_time), "value": v} for r, v in zip(shown, a_all[cut:]) if v is not None],
            "rsi": [{"time": _epoch(r.open_time), "value": v} for r, v in zip(shown, rsi_all[cut:]) if v is not None],
            "vol_median": [{"time": _epoch(r.open_time), "value": v} for r, v in zip(shown, med_all[cut:]) if v is not None],
            "atr_last": a_all[-1], "n": len(shown), "gaps": gaps, "source": shown[-1].source or "", "sources": sources,
            "test_data": "synthetic" in sources, "last_close": last_close.isoformat(), "first_open": _iso(shown[0].open_time),
            "freshness": freshness(last_close, tf, now, grace_min(cfg))}


def _levels(row) -> dict:
    return {"entry": row.entry, "sl": row.sl, "tp1": row.tp1, "tp2": row.tp2}


def plans(db: Session, symbol: str, now: datetime, signals_limit: int = 10) -> dict:
    """What the scanner has written about one pair: its rows in the newest COMPLETE scan and its newest signals, with
    the levels to draw and the times things happened. Read as stored; nothing recomputed."""
    from cryptohunter.readmodel import latest_complete_run

    symbol = clean_symbol(symbol)
    out = {"symbol": symbol, "run_id": None, "run_data_ts": None, "candidates": [], "signals": []}
    if not symbol:
        return out
    run = latest_complete_run(db)
    if run is not None:
        out["run_id"], out["run_data_ts"] = run.run_id, _iso(run.data_ts)
        for c in db.query(ChCandidate).filter_by(run_id=run.run_id, symbol=symbol).order_by(ChCandidate.score.desc().nulls_last()).all():
            out["candidates"].append({"run_id": c.run_id, "family": c.family, "direction": c.direction, "status": c.status, "reject_reason": c.reject_reason,
                                      "order_type": c.order_type, "score": c.score, "rr": c.rr, "rr_net": c.rr_net, "levels": _levels(c),
                                      "has_levels": c.entry is not None and c.sl is not None, "signal_id": c.signal_id, "data_ts": _iso(c.data_ts),
                                      "test_data": (c.evidence or {}).get("source") == "synthetic"})
    sigs = db.query(ChSignal).filter_by(symbol=symbol).order_by(ChSignal.created_at.desc()).limit(max(1, min(signals_limit, 50))).all()
    events: dict[str, list] = {}
    if sigs:
        for e in (db.query(ChSignalEvent).filter(ChSignalEvent.signal_id.in_([s.signal_id for s in sigs])).order_by(ChSignalEvent.signal_id, ChSignalEvent.seq).all()):
            events.setdefault(e.signal_id, []).append({"seq": e.seq, "kind": e.kind, "detail": e.detail, "time": _epoch(e.candle_ts) if e.candle_ts else None,
                                                       "candle_ts": _iso(e.candle_ts)})
    for s in sigs:
        out["signals"].append({"signal_id": s.signal_id, "family": s.family, "direction": s.direction, "order_type": s.order_type, "status": s.status,
                               "entry_state": s.entry_state, "levels": _levels(s), "rr": s.rr, "rr_net": s.rr_net, "result_r": s.result_r,
                               "tp1_reached": s.tp1_reached, "fill_price": s.fill_price, "qualified_at": _iso(s.qualified_at),
                               "qualified_time": _epoch(s.qualified_at) if s.qualified_at else None,
                               "triggered_time": _epoch(s.triggered_at) if s.triggered_at else None, "expires_at": _iso(s.expires_at),
                               "test_data": s.data_source == "synthetic", "events": events.get(s.signal_id, [])})
    return out


def watchlist(db: Session, now: datetime, limit: int = 300) -> dict:
    """One row per pair of the newest COMPLETE scan: its best-ranked family row (status first, then the ordering score),
    with the candle age the scan itself recorded. A pair the scan did not evaluate is not on the list."""
    from cryptohunter.readmodel import latest_complete_run, run_dict

    run = latest_complete_run(db)
    if run is None:
        return {"run": None, "rows": [], "total": 0}
    rank = {s: i for i, s in enumerate(PLAN_STATUSES)}
    best: dict[str, ChCandidate] = {}
    for c in db.query(ChCandidate).filter_by(run_id=run.run_id).all():
        key = (rank.get(c.status, len(rank)), -(c.score or 0.0))
        cur = best.get(c.symbol)
        if cur is None or key < (rank.get(cur.status, len(rank)), -(cur.score or 0.0)):
            best[c.symbol] = c
    rows = sorted(best.values(), key=lambda c: (rank.get(c.status, len(rank)), -(c.score or 0.0), c.symbol))
    return {"run": run_dict(run), "total": len(rows),
            "rows": [{"symbol": c.symbol, "family": c.family, "direction": c.direction, "status": c.status, "score": c.score, "price": c.price,
                      "pct_change_24h": c.pct_change_24h, "freshness": c.freshness, "age_min": c.age_min, "has_levels": c.entry is not None and c.sl is not None,
                      "signal_id": c.signal_id, "run_id": c.run_id, "test_data": (c.evidence or {}).get("source") == "synthetic"} for c in rows[:limit]]}


def symbol_of_signal(db: Session, signal_id: str) -> str:
    sg = db.query(ChSignal.symbol).filter_by(signal_id=signal_id).first()
    return sg[0] if sg else ""
