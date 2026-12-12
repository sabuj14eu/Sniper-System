"""🧭 LONG-TERM POSITION CARD (v5.233, rule `position-card-v1`) — where an asset's price stands against its own
stored history. One card per asset; read-only; NOT A FORECAST.

WHY THIS EXISTS. Shyam, 2026-11-25, showing a public "accumulation radar" for Bitcoin: "we try to make forecast
card 2/3 times fails so if you can make and show on desk page or somewhere and terminal can take and show each
asset under indicator tab … we need card forecast for Evidence Board also." The earlier attempts failed for a
reason this platform measured: its own tests of calling tops and bottoms ended NO ROBUST EDGE (Turning Point,
19 Nov), and a card that prints a direction without one is a card that lies with confidence.

WHAT IT IS INSTEAD. The same raw measurements such radars are built from, each on its own line and each from this
platform's own closed DAILY candles (the broker's, MT5) — and nothing added on top:
  - price against its 200-day average (the "Mayer multiple"), with the share of days in our own history on which
    that ratio stood LOWER than it does now;
  - price against its 200-week average;
  - the weekly RSI (14, Wilder);
  - where the price sits inside its 52-week range;
  - how far it is below the highest bar WE HOLD, and how many days ago that bar was.

WHAT IT REFUSES, on purpose. A score, a "confluence" count, a BUY or SELL word, a colour for good or bad. Those
indicators are all computed from ONE price series — eight readings of one witness are not eight witnesses, and
adding them up manufactures agreement. A line that cannot be computed is UNKNOWN (the 200-candle floor never
lowers: under 200 closed daily bars the averages are not shown); a series whose newest daily bar is old is STALE
and prints no reading at all (the Freshness Law: stale data must never look like a current fact). "The highest
bar we hold" is said in those words — it is the history this platform stores, not the asset's whole life.

NOTHING READS IT. No gate, lane, engine or bot takes a value from here (a test searches for that). Turning any of
these lines into a forecast is a Model Lab question — out-of-sample, with a holdout — and is not answered here.
"""
from __future__ import annotations

import time
from bisect import bisect_left
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

RULE = "position-card-v1"
FLOOR = 200                          # closed daily bars before a 200-day figure is shown; never lowered
WEEKS = 200
RSI_N = 14
STALE_DAYS = 5                       # the newest closed daily bar older than this: STALE, no reading
TTL_S = 900
UNKNOWN = "UNKNOWN"
NOT_A_FORECAST = ("NOT A FORECAST. Each line says where the price stands against this asset's own stored history. "
                  "Nothing here predicts a direction, and no rule, lane or bot reads it.")
ONE_WITNESS = ("Every line is computed from the same price series, so the lines are not independent of each other: "
               "several of them agreeing is one fact seen several ways, not several confirmations.")

_CACHE: dict = {}


def _aware(ts):
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def weekly_closes(days: list[tuple]) -> list[float]:
    """The last close of each ISO week, oldest first. `days` is [(ts, high, low, close)] oldest first."""
    out, key = [], None
    for ts, _h, _l, close in days:
        k = _aware(ts).isocalendar()[:2]
        if k == key:
            out[-1] = close
        else:
            out.append(close)
            key = k
    return out


def week_start(ts) -> datetime:
    """Monday 00:00 UTC of the ISO week `ts` falls in."""
    ts = _aware(ts)
    return (ts - timedelta(days=ts.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_is_unfinished(last_ts, now: datetime) -> bool:
    """True while the ISO week of the newest daily bar has not ended (before the next Monday 00:00 UTC). The ISO
    week is the grouping `weekly_closes` uses, so this is the same week by construction. On a Saturday a 24/5
    market's week is in fact over; it still reads unfinished here until Monday — said on the row, not guessed."""
    return _aware(now) < week_start(last_ts) + timedelta(days=7)


def closed_weekly_closes(days: list[tuple], now: datetime) -> list[float]:
    """`weekly_closes` without the week that has not ended (v5.248, FIVE_CHECKS item 7)."""
    weeks = weekly_closes(days)
    if days and week_is_unfinished(days[-1][0], now):
        return weeks[:-1]
    return weeks


def _unfinished(row: dict, unfinished: bool, last_ts, closed_value, closed_text: str) -> dict:
    """Append-only keys on a weekly row: `value` and `text` keep the number every reader already has (it
    includes the newest daily close as the unfinished week's "weekly close"); the closed-weeks-only figure and
    the sentence that says so ride beside it."""
    note = ""
    if unfinished:
        note = (f"includes the unfinished week (the week of Monday {week_start(last_ts).date().isoformat()}, "
                f"read through the newest closed daily bar) — on closed weeks only: {closed_text}")
    return {**row, "includes_unfinished_week": unfinished, "closed_weeks_value": closed_value,
            "closed_weeks_text": closed_text, "unfinished_note": note}


def rsi(closes: list[float], n: int = RSI_N) -> float | None:
    """Wilder's RSI of the last value. None under n + 1 closes."""
    if len(closes) < n + 1:
        return None
    gains = losses = 0.0
    for a, b in zip(closes[:n], closes[1:n + 1]):
        gains += max(b - a, 0.0)
        losses += max(a - b, 0.0)
    avg_g, avg_l = gains / n, losses / n
    for a, b in zip(closes[n:-1], closes[n + 1:]):
        avg_g = (avg_g * (n - 1) + max(b - a, 0.0)) / n
        avg_l = (avg_l * (n - 1) + max(a - b, 0.0)) / n
    if avg_l == 0:
        return 100.0 if avg_g > 0 else 50.0
    return round(100.0 - 100.0 / (1.0 + avg_g / avg_l), 1)


def _row(key: str, name: str, value, text: str, what: str, **more) -> dict:
    return {"key": key, "name": name, "value": value, "text": text if value is not None else UNKNOWN, "what": what, **more}


def build(symbol: str, days: list[tuple], now: datetime) -> dict:
    """Pure: the closed daily bars of one asset in, its card out. `days` is [(ts, high, low, close)] oldest first."""
    card = {"rule": RULE, "symbol": symbol, "state": UNKNOWN, "as_of": None, "close": None, "bars": len(days),
            "history_from": None, "rows": [], "note": "", "not_a_forecast": NOT_A_FORECAST, "one_witness": ONE_WITNESS}
    if not days:
        card["note"] = "no closed daily candle is stored for this asset"
        return card
    last_ts, _h, _l, close = days[-1]
    last_ts = _aware(last_ts)
    age_d = (now - (last_ts + timedelta(days=1))).total_seconds() / 86400
    card.update({"as_of": last_ts.isoformat(), "close": close, "history_from": _aware(days[0][0]).date().isoformat(),
                 "age_days": round(max(age_d, 0.0), 1)})
    if age_d > STALE_DAYS:
        card.update({"state": "STALE", "note": (f"the newest closed daily bar is {age_d:.0f} days old — no reading is "
                                                f"given from a stale series")})
        return card
    closes = [d[3] for d in days]
    rows = []

    # price against its 200-day average, and where that ratio stands in our own history of it
    if len(closes) >= FLOOR:
        window = sum(closes[:FLOOR])
        ratios = [closes[FLOOR - 1] / (window / FLOOR)]
        for i in range(FLOOR, len(closes)):
            window += closes[i] - closes[i - FLOOR]
            ratios.append(closes[i] / (window / FLOOR))
        now_ratio = ratios[-1]
        below = bisect_left(sorted(ratios), now_ratio) / len(ratios) * 100
        rows.append(_row("mayer", "Price ÷ 200-day average", round(now_ratio, 3), f"{now_ratio:.2f}×",
                         "above 1 the price is over its 200-day average, below 1 under it",
                         history=f"on {below:.0f} % of the {len(ratios)} days we can compute, this ratio stood lower than now",
                         lower_share=round(below, 1)))
    else:
        rows.append(_row("mayer", "Price ÷ 200-day average", None, "", f"needs {FLOOR} closed daily bars; {len(closes)} are stored"))

    weeks = weekly_closes(days)
    # v5.248 — the last entry of `weeks` is the UNFINISHED week whenever the newest daily bar is mid-week. The
    # two weekly rows keep their number (the Terminal reads `value` through /api/v1) and now say what it
    # includes, with the closed-weeks-only figure beside it. Display only: nothing reads this card.
    unfinished = week_is_unfinished(last_ts, now)
    closed_w = weeks[:-1] if unfinished else weeks
    if len(weeks) >= WEEKS:
        avg = sum(weeks[-WEEKS:]) / WEEKS
        w200 = _row("w200", "Price ÷ 200-week average", round(close / avg, 3), f"{close / avg:.2f}×",
                    "the same ratio on a four-year average of weekly closes")
    else:
        w200 = _row("w200", "Price ÷ 200-week average", None, "", f"needs {WEEKS} weekly closes; {len(weeks)} are stored")
    c_avg = sum(closed_w[-WEEKS:]) / WEEKS if len(closed_w) >= WEEKS else None
    rows.append(_unfinished(w200, unfinished and w200["value"] is not None, last_ts,
                            round(close / c_avg, 3) if c_avg else None, f"{close / c_avg:.2f}×" if c_avg else UNKNOWN))

    r = rsi(weeks)
    rsi_w = _row("rsi_w", f"Weekly RSI ({RSI_N})", r, f"{r:.1f}" if r is not None else "",
                 "0 to 100; a measure of how one-sided the last weeks' closes were — not a signal by itself"
                 if r is not None else f"needs {RSI_N + 1} weekly closes; {len(weeks)} are stored")
    c_r = rsi(closed_w)
    rows.append(_unfinished(rsi_w, unfinished and r is not None, last_ts, c_r, f"{c_r:.1f}" if c_r is not None else UNKNOWN))

    year = [d for d in days if _aware(d[0]) >= last_ts - timedelta(days=365)]
    hi52, lo52 = max(d[1] for d in year), min(d[2] for d in year)
    if hi52 > lo52 and len(year) >= 100:
        pos = (close - lo52) / (hi52 - lo52) * 100
        rows.append(_row("range52", "Place in the 52-week range", round(pos, 1), f"{pos:.0f} %",
                         f"0 % is the year's low ({lo52:g}), 100 % its high ({hi52:g})"))
    else:
        rows.append(_row("range52", "Place in the 52-week range", None, "", f"needs most of a year of daily bars; {len(year)} are stored"))

    top_i = max(range(len(days)), key=lambda i: days[i][1])
    top, top_ts = days[top_i][1], _aware(days[top_i][0])
    dd = (close / top - 1.0) * 100
    rows.append(_row("drawdown", "Below the highest bar we hold", round(dd, 1), f"{dd:.0f} %",
                     f"the highest daily high in the history stored here is {top:g}, on {top_ts.date().isoformat()} — "
                     f"our history begins {card['history_from']}, so this is not claimed as an all-time high"))
    since = (last_ts.date() - top_ts.date()).days
    rows.append(_row("days_since_high", "Days since that high", since, f"{since} d", "calendar days, to the newest closed daily bar"))

    card.update({"state": "OK", "rows": rows})
    return card


def _daily(db: Session, symbol: str, now: datetime) -> list[tuple]:
    from app.models.trading import Candle

    rows = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
            .filter(Candle.symbol == symbol, Candle.tf == "1d").order_by(Candle.ts.asc()).all())
    return [tuple(r) for r in rows if _aware(r[0]) + timedelta(days=1) <= now]         # CLOSED bars only


def card(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """One asset's card, cached for a quarter of an hour (a daily bar does not change faster). Never raises:
    a fault is a card that says so."""
    symbol = (symbol or "").strip().upper()
    now = now or datetime.now(timezone.utc)
    hit = _CACHE.get(symbol)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    try:
        out = build(symbol, _daily(db, symbol, now), now)
    except Exception as exc:                         # noqa: BLE001 — a card must never take a page down
        out = {"rule": RULE, "symbol": symbol, "state": "FAULT", "rows": [], "bars": 0, "close": None, "as_of": None,
               "history_from": None, "note": f"{type(exc).__name__}: {str(exc)[:120]}",
               "not_a_forecast": NOT_A_FORECAST, "one_witness": ONE_WITNESS}
    _CACHE[symbol] = (time.monotonic() + TTL_S, out)
    return out


def symbols(db: Session) -> list[str]:
    """Every asset with a stored daily series that is not retired, by name."""
    from app.models.trading import Candle
    from app.services.engineering import is_retired

    names = [s for (s,) in db.query(Candle.symbol).filter(Candle.tf == "1d").distinct().all()]
    return sorted(s for s in names if s and not is_retired(s))


def cards(db: Session, now: datetime | None = None) -> list[dict]:
    return [card(db, s, now) for s in symbols(db)]
