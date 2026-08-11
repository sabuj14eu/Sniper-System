"""Scanner Engine — v1.6.

Architectural rules (platform constitution):
- ONE canonical data source: the same MarketBias / Signal / Candle /
  EconomicEvent rows that feed Radar, asset pages and charts. The scanner
  has NO private calculation path.
- The scanner detects conditions; it NEVER executes. Results are zones and
  facts, not entry instructions (same law as the Radar: plans, never shoots).
- Never calculate from stale data silently: symbols whose candle-derived
  conditions can't be trusted are EXCLUDED with the reason shown.
- Every result is explainable: each condition reports pass/fail with the
  actual value it saw.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from statistics import pstdev

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, MarketBias, Signal, Trade
from app.models.user import utcnow

# Symbols whose bias exists but that are context, not scan targets.
MACRO_SYMBOLS = {"DXY", "US10Y", "VIX"}

TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
BIAS_MAX_AGE_H = 24  # market-clock hours; beyond this bias is STALE, not used
STALE_BARS = 3  # candle data older than 3 bars is stale for scanning

# Central market-time rules (sessions, weekend staleness) — one truth.
from app.services.market_time import (  # noqa: E402,F401
    WEEKEND_247,
    closed_only,
    market_reference_time,
)


# --- indicators (computed from canonical Candle rows only) ------------------


def rsi(closes: list[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    diffs = [closes[i] - closes[i - 1] for i in range(len(closes) - period, len(closes))]
    gains = sum(d for d in diffs if d > 0) / period
    losses = sum(-d for d in diffs if d < 0) / period
    if losses == 0:
        return 100.0
    rs = gains / losses
    return round(100 - 100 / (1 + rs), 1)


def atr(candles: list[Candle], period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(len(candles) - period, len(candles)):
        c, prev = candles[i], candles[i - 1]
        trs.append(max(c.high - c.low, abs(c.high - prev.close), abs(c.low - prev.close)))
    return round(sum(trs) / period, 5)


def session_vwap(candles: list[Candle]) -> float | None:
    """VWAP of the current UTC day from stored candles."""
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    day = [c for c in candles if _aware(c.ts) >= today]
    if not day:
        return None
    num = den = 0.0
    for c in day:
        typical = (c.high + c.low + c.close) / 3
        vol = c.volume or 1.0
        num += typical * vol
        den += vol
    return round(num / den, 5) if den else None


def volume_ratio(candles: list[Candle], lookback: int = 20) -> float | None:
    if len(candles) < lookback + 1 or not any(c.volume for c in candles[-lookback - 1:-1]):
        return None
    avg = sum(c.volume for c in candles[-lookback - 1:-1]) / lookback
    return round(candles[-1].volume / avg, 2) if avg else None


def compression(candles: list[Candle], lookback: int = 20) -> float | None:
    """Range compression proxy: stdev(closes)/mean — low = squeezed."""
    closes = [c.close for c in candles[-lookback:]]
    if len(closes) < lookback:
        return None
    mean = sum(closes) / len(closes)
    return round(pstdev(closes) / mean * 100, 3) if mean else None


def structure_state(candles: list[Candle], swing: int = 3) -> str | None:
    """HH/HL vs LH/LL from the last two confirmed swing highs and lows."""
    if len(candles) < swing * 2 + 5:
        return None
    highs, lows = [], []
    for i in range(swing, len(candles) - swing):
        window = candles[i - swing:i + swing + 1]
        if candles[i].high == max(c.high for c in window):
            highs.append(candles[i].high)
        if candles[i].low == min(c.low for c in window):
            lows.append(candles[i].low)
    if len(highs) < 2 or len(lows) < 2:
        return None
    hh, hl = highs[-1] > highs[-2], lows[-1] > lows[-2]
    lh, ll = highs[-1] < highs[-2], lows[-1] < lows[-2]
    if hh and hl:
        return "HH/HL"
    if lh and ll:
        return "LH/LL"
    return "MIXED"


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


# --- snapshot ---------------------------------------------------------------


def bias_freshness(bias, symbol: str):
    """FRESHNESS LAW gate for ANY MarketBias consumer: returns
    (valid_bias_or_None, stale_hours_or_None), age measured on the market
    clock (weekend-quiet aware). Pages must never read MarketBias without
    passing it through here — a 16-day-old 'BULLISH 81' is INVALID, not a
    buy zone."""
    if bias is None or bias.updated_at is None:
        return None, None
    age_s = (market_reference_time(symbol) - _aware(bias.updated_at)).total_seconds()
    if age_s > BIAS_MAX_AGE_H * 3600:
        return None, round(age_s / 3600, 1)
    return bias, None


def build_snapshot(db: Session, symbol: str, tf: str = "15m", user_id: int | None = None) -> dict:
    """Everything the scanner (and its WHY panel) knows about one symbol,
    from canonical data only."""
    from app.routers.workspace import (
        current_session,
        news_risk,
        regime_of,
        signal_lifecycle,
    )

    bias = db.query(MarketBias).filter_by(symbol=symbol).first()
    # FRESHNESS LAW: stale bias must never become a valid positive signal.
    bias, bias_stale_h = bias_freshness(bias, symbol)
    sig = db.query(Signal).filter_by(symbol=symbol).order_by(Signal.created_at.desc()).first()
    candles = (
        db.query(Candle).filter_by(symbol=symbol, tf=tf)
        .order_by(Candle.ts.desc()).limit(121).all()
    )
    candles.reverse()
    candles = closed_only(candles, tf)  # a forming bar never enters research

    candle_age_min = None
    candle_fresh = False
    if candles:
        candle_age_min = int((utcnow() - _aware(candles[-1].ts)).total_seconds() // 60)
        # Market-hours aware: weekends compare against Friday close for
        # non-crypto symbols instead of the wall clock.
        ref = market_reference_time(symbol)
        effective_age = int((ref - _aware(candles[-1].ts)).total_seconds() // 60)
        candle_fresh = effective_age <= TF_MINUTES.get(tf, 60) * STALE_BARS

    last_close = candles[-1].close if candles else None
    a = atr(candles) if candle_fresh else None
    vwap = session_vwap(candles) if candle_fresh else None
    vwap_dist_atr = None
    if a and vwap and last_close and a > 0:
        vwap_dist_atr = round(abs(last_close - vwap) / a, 2)

    has_open = False
    if user_id:
        has_open = db.query(Trade).filter_by(user_id=user_id, symbol=symbol, status="open").count() > 0

    risk_level, next_ev = news_risk(db)
    # FRESHNESS LAW: an UNKNOWN feed stays UNKNOWN per symbol — never LOW.
    symbol_news = "UNKNOWN" if risk_level == "UNKNOWN" else "LOW"
    if next_ev and symbol in (next_ev.affected_symbols or []):
        symbol_news = risk_level

    zone = "WAIT"
    if bias and bias.trend != "neutral":
        zone = "BUY ZONE" if bias.trend == "bullish" else "SELL ZONE"
    lifecycle = signal_lifecycle(sig, has_open)
    council = (sig.council_votes or {}) if sig else {}
    conflict = bool(
        sig and lifecycle == "ACTIVE"
        and ((sig.direction == "BUY" and zone != "BUY ZONE")
             or (sig.direction == "SELL" and zone != "SELL ZONE"))
    )

    return {
        "symbol": symbol,
        # Market Truth
        "trend": bias.trend if bias else None,
        "score": round(bias.confidence) if bias else None,
        "regime": regime_of(bias) if bias else None,
        "risk_level": bias.risk_level if bias else None,
        "zone": zone,
        "session": current_session(),
        "news": symbol_news,
        # Candle-derived (fresh data only)
        "candle_fresh": candle_fresh,
        "candle_age_min": candle_age_min,
        "candle_count": len(candles),
        "last_close": last_close,  # last CLOSED bar — outcome tracking baseline
        "tf": tf,
        "rsi": rsi([c.close for c in candles]) if candle_fresh else None,
        "atr": a,
        "vwap_dist_atr": vwap_dist_atr,
        "volume_ratio": volume_ratio(candles) if candle_fresh else None,
        "compression": compression(candles) if candle_fresh else None,
        "structure": structure_state(candles) if candle_fresh else None,
        "bias_stale_h": bias_stale_h,
        # Brain Truth (context, never merged into market state)
        "signal": sig,
        "lifecycle": lifecycle,
        "council_approve": council.get("approve"),
        "council_total": council.get("total"),
        "conflict": conflict,
        "bias_age_min": int((utcnow() - _aware(bias.updated_at)).total_seconds() // 60) if bias else None,
    }


# --- conditions -------------------------------------------------------------

# field -> (label, requires fresh candles)
FIELDS = {
    "trend": ("Trend", False),
    "regime": ("Regime", False),
    "score": ("Brother score", False),
    "news": ("News risk", False),
    "session": ("Session", False),
    "structure": ("Structure", True),
    "rsi": ("RSI", True),
    "vwap_dist_atr": ("VWAP distance (ATR)", True),
    "volume_ratio": ("Volume vs average", True),
    "compression": ("Compression", True),
    "council_min": ("Council approvals", False),
}

NEWS_ORDER = {"LOW": 0, "ELEVATED": 1, "HIGH": 2}


def _check(cond: dict, snap: dict) -> tuple[bool, str]:
    field, op, value = cond["field"], cond.get("op", "eq"), cond.get("value")
    if field == "council_min":
        actual = snap.get("council_approve")
        ok = actual is not None and actual >= float(value)
        return ok, f"{actual if actual is not None else 'no data'}"
    actual = snap.get(field)
    if actual is None:
        return False, "no data"
    if field == "news":
        ok = NEWS_ORDER.get(str(actual), 2) <= NEWS_ORDER.get(str(value).upper(), 0)
        return ok, str(actual)
    if op == "eq":
        ok = str(actual).lower() == str(value).lower()
    elif op == "gte":
        ok = float(actual) >= float(value)
    elif op == "lte":
        ok = float(actual) <= float(value)
    elif op == "in":
        ok = str(actual).lower() in [str(v).lower() for v in value]
    else:
        ok = False
    return ok, str(actual)


def evaluate(snap: dict, conditions: list[dict]) -> dict:
    """Explainable evaluation: matched + per-condition checklist."""
    checks = []
    matched = True
    for cond in conditions:
        label = FIELDS.get(cond["field"], (cond["field"], False))[0]
        ok, actual = _check(cond, snap)
        checks.append({
            "label": label, "ok": ok, "actual": actual,
            "want": f"{cond.get('op', 'eq')} {cond.get('value')}",
        })
        matched = matched and ok
    return {"matched": matched, "checks": checks}


def needs_candles(conditions: list[dict]) -> bool:
    return any(FIELDS.get(c["field"], ("", False))[1] for c in conditions)


def run_scan(db: Session, conditions: list[dict], universe: list[str],
             tf: str = "15m", user_id: int | None = None) -> dict:
    """Returns matches (sorted by score), non-matches, and excluded symbols
    with reasons. Stale candle data always excludes, never silently passes."""
    require_candles = needs_candles(conditions)
    matches, misses, excluded = [], [], []
    for symbol in universe:
        snap = build_snapshot(db, symbol, tf, user_id)
        if require_candles and not snap["candle_fresh"]:
            if snap["candle_count"] == 0:
                reason = "no candle data ingested"
            else:
                reason = f"stale market data (age {snap['candle_age_min']}m)"
            excluded.append({"symbol": symbol, "reason": reason})
            continue
        result = evaluate(snap, conditions)
        row = {**snap, **result}
        (matches if result["matched"] else misses).append(row)
    matches.sort(key=lambda r: r["score"] or 0, reverse=True)
    return {"matches": matches, "misses": misses, "excluded": excluded}


# --- presets ----------------------------------------------------------------

PRESETS: dict[str, dict] = {
    "strong_trend": {
        "label": "🔥 Strong Trend",
        "conditions": [
            {"field": "regime", "op": "in", "value": ["BULL TREND", "BEAR TREND"]},
            {"field": "score", "op": "gte", "value": 80},
        ],
    },
    "pullback": {
        "label": "🎯 Pullback",
        "conditions": [
            {"field": "regime", "op": "in", "value": ["BULL TREND", "BEAR TREND"]},
            {"field": "structure", "op": "in", "value": ["HH/HL", "LH/LL"]},
            {"field": "vwap_dist_atr", "op": "lte", "value": 0.35},
        ],
    },
    "breakout": {
        "label": "🚀 Breakout",
        "conditions": [
            {"field": "compression", "op": "lte", "value": 0.5},
            {"field": "volume_ratio", "op": "gte", "value": 1.5},
        ],
    },
    "brother_aplus": {
        "label": "🧠 Brother A+",
        "conditions": [
            {"field": "score", "op": "gte", "value": 85},
            {"field": "council_min", "value": 5},
            {"field": "news", "value": "LOW"},
        ],
    },
    "avoid": {
        "label": "🛑 Avoid",
        "conditions": [
            {"field": "regime", "op": "eq", "value": "RANGE"},
            {"field": "score", "op": "lte", "value": 55},
        ],
    },
}
