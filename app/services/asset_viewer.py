"""ANY-ASSET VIEWER — the read model (v5.304).

Shyam, 26 Dec 2026: "Maret overview if any asset i click then show chart and wt indicator we have then show entry sl
tp1 and tp2 only display sir so this i can see any chart anytime without restriction" · "even gold silver any binace
asset" · "no store or nothing modifying old anything."

A SCREEN for any pair Binance lists on SPOT, scanned or not. It lives on the APP side (`app/services`); no module
of the `cryptohunter` package knows it. What it is and is not:
- NOTHING IS STORED. The bars are read from Binance's public SPOT market data when the chart is opened
  (`asset_viewer_feed`), put in a database that exists in memory for that one answer, and dropped with it.
- THE SAME INDICATORS, BY THE SAME CODE. That memory database holds the bars in the terminal's own table shape, so
  the terminal's own readers (`terminal.chart`, `terminal_studies.studies`, `terminal.smc`) draw them: no formula is
  written a second time here, and no line of the terminal, the scanner or their tables was changed for this page.
- CLOSED BARS for every line and every level. The bar that is still forming is handed over apart, marked FORMING,
  so the chart can show where the price is; no indicator and no rule reads it.
- ENTRY / SL / TP1 / TP2 come from the scanner's own three rules (`families.evaluate_all`) and its own level rule
  (`levels.compute`) with the tracked thresholds, on the scanner's own windows. They are shown as a plan only when
  every condition of a rule is met and the newest 5m bar is fresh. Otherwise the answer is NO PLAN NOW, with the
  conditions that failed. A level is never made up.
- NOT A SIGNAL. No row, no alert, no order field, no status in any other page. The scanner's later gates (cost
  after fees, the order book, the market context, the daily limit) are NOT run here, and the pairs the scanner
  leaves out were left out for a reason (thin trading). The five-year replay of these rules (P1d) was NEGATIVE.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from cryptohunter import MARKET, SYSTEM
from cryptohunter.clock import TF_MINUTES, aware, candle_close
from app.services.asset_viewer_feed import MARKET_LABEL, MARKETS, SOURCE, FeedError, clean_symbol

RULE = "crypto_hunter-viewer-v1"
KEY = "VIEWED"                                      # the one name the bars carry inside the memory database
TIMEFRAMES = ("5m", "15m", "1h", "4h", "1d")        # what the terminal's readers draw
PLAN_TFS = ("4h", "1h", "15m", "5m")
# The scanner's own windows per timeframe (`scanner.WINDOWS`), copied so this module does not import the scanner; a
# test holds the two equal.
PLAN_WINDOWS = {"4h": timedelta(days=15), "1h": timedelta(days=6), "15m": timedelta(days=3), "5m": timedelta(days=2)}
DEFAULT_BARS, MAX_BARS = 300, 500                   # warm-up of 400 on top stays inside one question of 1000 bars
SMC_DAILY, SMC_HOURLY = 30, 24 * 9                  # what `terminal.smc` reads for the previous day / week / session levels
LIST_MAX = 4000
QUOTES = ("USDT", "USDC", "FDUSD", "BTC", "ETH", "BNB", "EUR", "TRY")
NOTE = ("DISPLAY ONLY — NOT A SIGNAL. Read from Binance's public market data when this chart was opened; nothing is stored. "
        "Lines and levels use CLOSED bars only.")
PLAN_NOTE = ("The scanner's own three rules and level rule on this pair's closed bars. NOT run here: cost after fees, the order "
             "book, the market context and the daily limit. A pair the scanner does not scan was left out for thin trading. "
             "The five-year replay of these rules was NEGATIVE: this is a picture of the rule, not a tested entry.")
NO_SILVER = ("Binance lists plain gold and silver only on its futures market. This server does not read that market (a rule of 5.298), so they "
             "are not here. Gold on spot: PAXG and XAUT.")
STATE_TEXT = {"PLAN": "PLAN — every condition of the rule is met", "FAR": "conditions met, but the price is too far from the entry",
              "MISSED": "conditions met, but the price already ran past the entry — not chased",
              "REJECTED": "conditions met, but the level rule refuses the plan", "NO_PLAN": "NO PLAN NOW — a condition is not met",
              "STALE": "NOT READ — the newest 5m bar is not fresh", "NO_DATA": "NOT READ — too few bars"}


def _epoch(dt: datetime) -> int:
    return int(aware(dt).timestamp())


def _memory(closed: dict, source: str):
    """A database in memory holding `closed` ({tf: [Candle]}) in the terminal's table shape. It lives for one answer."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from cryptohunter.models import ChCandle

    eng = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ChCandle.__table__.create(eng)
    db = Session(eng)
    rows = [{"symbol": KEY, "tf": tf, "open_time": c.open_time, "close_time": c.close_time, "open": c.open, "high": c.high, "low": c.low,
             "close": c.close, "volume": c.volume, "quote_volume": c.quote_volume, "n_trades": c.n_trades, "taker_buy_base": c.taker_buy_base,
             "taker_buy_quote": c.taker_buy_quote, "source": source} for tf, cs in closed.items() for c in cs]
    if rows:
        db.bulk_insert_mappings(ChCandle, rows)
        db.flush()
    return db, eng


def plan(symbol: str, closed: dict, ticker, book, tick: float | None, cfg: dict, now: datetime) -> dict:
    """What the scanner's three rules say about one pair at `now`, from closed bars. Display only."""
    from cryptohunter.config import family_label
    from cryptohunter.families import compute_metrics, evaluate_all
    from cryptohunter.levels import compute as compute_levels

    now = aware(now)
    tfs = {tf: [c for c in closed.get(tf, []) if aware(c.open_time) >= now - PLAN_WINDOWS[tf]] for tf in PLAN_TFS}
    m = compute_metrics(symbol, tfs["4h"], tfs["1h"], tfs["15m"], tfs["5m"], ticker, book, cfg, now)
    out = {"rule": RULE, "executable": False, "is_signal": False, "note": PLAN_NOTE, "as_of": now.isoformat(), "price": m.price,
           "price_at": m.data_ts.isoformat() if m.data_ts else None, "freshness": m.freshness, "age_min": m.age_min, "tick": tick,
           "trend_4h": m.trend_4h, "trend_1h": m.trend_1h, "structure_15m": m.structure_15m, "atr_1h": m.atr_1h, "rvol": m.rvol,
           "spread_bps": m.spread_bps, "bars": dict(m.n), "items": [], "plans": 0}
    for r in evaluate_all(cfg, m):
        lv = compute_levels(r.direction, r, m.price, m.atr_1h, tick, cfg.get("levels") or {})
        has = lv.entry is not None and lv.sl is not None
        if m.price is None:
            state = "NO_DATA"
        elif m.freshness != "LIVE":
            state = "STALE"
        elif not r.passed:
            state = "NO_PLAN"
        else:
            state = {"OK": "PLAN", "WAIT": "FAR", "MISSED": "MISSED"}.get(lv.status, "REJECTED")
        out["items"].append({"family": r.family, "label": r.family.replace("_", " "), "tested": family_label(cfg, r.family),
                             "direction": r.direction if r.direction in ("BUY", "SELL") else None, "order_type": r.order_type, "state": state,
                             "state_text": STATE_TEXT[state], "is_plan": state == "PLAN", "why": lv.reason or r.note or "",
                             "met": sum(1 for c in r.conditions if c["passed"]), "of": len(r.conditions),
                             "conditions": [{"name": c["name"], "value": c["value"] if isinstance(c["value"], (int, float, str)) or c["value"] is None else str(c["value"]),
                                             "op": c["op"], "threshold": c["threshold"] if isinstance(c["threshold"], (int, float, str)) else str(c["threshold"]),
                                             "passed": c["passed"]} for c in r.conditions],
                             "levels": {"entry": lv.entry, "sl": lv.sl, "tp1": lv.tp1, "tp2": lv.tp2} if has else None,
                             "rr": lv.rr if has else None, "level_notes": list(lv.notes or [])})
    out["plans"] = sum(1 for i in out["items"] if i["is_plan"])
    return out


def catalogue() -> dict:
    """What the page may offer, read from the terminal's own lists so the two screens cannot drift apart."""
    from cryptohunter.terminal import INDICATORS, STUDIES
    from cryptohunter.terminal_studies import MAX_ITEMS, catalogue as kinds

    return {"indicators": INDICATORS, "studies": STUDIES, "kinds": kinds(), "max": MAX_ITEMS}


def view(feed, market: str, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS, spec: str = "", smc: bool = False,
         cfg: dict | None = None) -> dict:
    """One pair on one timeframe: the terminal's own chart answer on bars read just now, the forming bar apart, and
    the scanner's rules on it. Nothing is stored. A fault is an answer with `error`, never a guess."""
    from cryptohunter import terminal

    now = aware(now)
    symbol = clean_symbol(symbol)
    base = {"rule": RULE, "system": SYSTEM, "stored_market": MARKET, "market": market, "market_label": MARKET_LABEL.get(market, ""), "symbol": symbol,
            "tf": tf, "as_of": now.isoformat(), "executable": False, "is_signal": False, "stored": False, "note": NOTE}
    if market not in MARKETS:
        return {**base, "error": "unknown market", "kind": "INPUT"}
    if not symbol:
        return {**base, "error": "that is not a symbol", "kind": "INPUT"}
    if tf not in TIMEFRAMES:
        return {**base, "error": "unknown timeframe", "kind": "INPUT"}
    bars = max(50, min(int(bars or DEFAULT_BARS), MAX_BARS))
    need = {t: PLAN_WINDOWS[t] // timedelta(minutes=TF_MINUTES[t]) + 2 for t in PLAN_TFS}
    need[tf] = max(need.get(tf, 0), bars + terminal.WARMUP + 1)
    if smc:
        need["1h"] = max(need["1h"], SMC_HOURLY + 2)
        need["1d"] = max(need.get("1d", 0), SMC_DAILY + 2)
    closed, forming, read_at = {}, None, None
    try:
        for t, n in need.items():
            rows, at = feed.klines(market, symbol, t, n)
            closed[t] = [c for c in rows if candle_close(c.open_time, t) <= now]
            if t == tf:
                read_at = at
                live = [c for c in rows if aware(c.open_time) <= now < candle_close(c.open_time, t)]
                forming = live[-1] if live else None
        if not closed.get(tf) and forming is None:
            return {**base, "error": f"{MARKET_LABEL[market]} has no {tf} bars for {symbol}", "kind": "EMPTY"}
        info = feed.info(market, symbol)
    except FeedError as exc:
        return {**base, "error": exc.detail, "kind": exc.kind, "retry_s": exc.retry_s}
    problems = []
    ticker = book = None
    try:
        ticker = feed.ticker(market, symbol)
    except FeedError as exc:
        problems.append("24-hour ticker not read: " + exc.detail)
    try:
        book = feed.book(market, symbol)
    except FeedError as exc:
        problems.append("best bid / ask not read: " + exc.detail)
    if cfg is None:
        from cryptohunter.config import load_thresholds
        cfg = load_thresholds()
    db, eng = _memory(closed, SOURCE[market])
    try:
        chart = terminal.chart(db, KEY, tf, now, bars, cfg)
        studies = None
        if (spec or "").strip():
            from cryptohunter.terminal_studies import studies as read_studies
            studies = read_studies(db, KEY, tf, now, bars, spec)
            studies["symbol"] = symbol
        structures = None
        if smc:
            structures = terminal.smc(db, KEY, tf, now, bars)
            structures["symbol"] = symbol
    finally:
        db.close()
        eng.dispose()
    chart.update({"symbol": symbol, "note": NOTE, "rule": RULE})
    rules = plan(symbol, closed, ticker, book, info.get("tick"), cfg, now)
    return {**base, "chart": chart, "studies": studies, "smc": structures, "plan": rules, "problems": problems,
            "read_at": read_at.isoformat() if read_at else None, "source": MARKET_LABEL[market] + " public market data",
            "info": {"status": info.get("status") or None, "base": info.get("base") or None, "quote": info.get("quote") or None,
                     "tick": info.get("tick"), "listed": bool(info)},
            "ticker": None if ticker is None else {"last": ticker.last_price, "change_pct": ticker.price_change_pct, "high": ticker.high, "low": ticker.low,
                                                   "quote_volume": ticker.quote_volume, "trades": ticker.n_trades,
                                                   "at": ticker.close_time.isoformat() if ticker.close_time else None},
            "book": None if book is None else {"bid": book.bid, "ask": book.ask, "spread_bps": book.spread_bps},
            "forming": None if forming is None else {"time": _epoch(forming.open_time), "open": forming.open, "high": forming.high, "low": forming.low,
                                                     "close": forming.close, "volume": forming.quote_volume,
                                                     "closes_at": candle_close(forming.open_time, tf).isoformat()}}


def market_list(feed, market: str, now: datetime) -> dict:
    """Every symbol of one market with its 24-hour numbers, as Binance answered just now. Largest turnover first."""
    now = aware(now)
    base = {"rule": RULE, "market": market, "market_label": MARKET_LABEL.get(market, ""), "as_of": now.isoformat(), "stored": False, "quotes": list(QUOTES),
            "rows": [], "n": 0, "note": "Binance's own 24-hour numbers, read when this list was opened; nothing is stored. "
                                        "A pair on this list is NOT a pair the scanner admits.", "no_silver": NO_SILVER}
    if market not in MARKETS:
        return {**base, "error": "unknown market", "kind": "INPUT"}
    try:
        rows, at = feed.tickers(market)
    except FeedError as exc:
        return {**base, "error": exc.detail, "kind": exc.kind, "retry_s": exc.retry_s}
    live = [t for t in rows if t.last_price and (t.n_trades or 0) > 0]
    live.sort(key=lambda t: t.quote_volume or 0.0, reverse=True)
    return {**base, "read_at": at.isoformat(), "n": len(live), "quiet": len(rows) - len(live),
            "rows": [{"s": t.symbol, "p": t.last_price, "c": t.price_change_pct, "v": t.quote_volume} for t in live[:LIST_MAX]]}
