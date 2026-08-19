"""🕯️ STORED CANDLES FOR THE CHART — the base layer under the live feed
(v4.28).

WHY THIS EXISTS. The chart went blank. The bridge answered `EMPTY` six
minutes after the 21:00–22:00 metals rollover, when M1 had barely
restarted, and because the chart read ONLY the live feed there was
nothing to draw — no candles, no context, nothing — while a full history
for the same symbol sat in our own `candles` table, unused. A map that
disappears whenever the feed hiccups is the problem the chart was built
to solve, reintroduced one layer up.

So: live feed first, stored candles when it has nothing. Never merged
into one series — a fallback, not a blend. Two sources spliced together
is how one chart shows two different prices for the same minute.

READ-ONLY, and structurally so: this module SELECTs and returns plain
dicts. It writes nothing, and `tests/test_chart_bridge.py` asserts it —
that is what lets the chart router use stored bars without becoming a
path a repainting bar could travel down.

CLOSED BARS ONLY. `closed_only` runs here as everywhere else, so the
fallback layer cannot show a forming bar of its own. When the live feed
IS available its forming bar is flagged `forming:true` by the bridge and
drawn separately; these never are.

FRESHNESS LAW. The reply says which source it came from and how old the
newest bar is. "Stored" is not "live", and a chart that quietly showed
yesterday's candles as if they were current would be worse than a blank
one.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.models.user import utcnow
from app.services.market_time import aware, closed_only

# The bridge speaks minutes; our tables speak labels. One place.
TF_LABEL = {"1": "1m", "5": "5m", "15": "15m", "30": "30m",
            "60": "1h", "240": "4h", "1440": "1d"}
TF_MINUTES = {"1": 1, "5": 5, "15": 15, "30": 30, "60": 60, "240": 240,
              "1440": 1440}


def stored_candles(db: Session, symbol: str, tf: str, n: int = 180) -> dict:
    """The newest `n` CLOSED stored bars, in the bridge's own row shape so
    the page needs no second code path to draw them."""
    label = TF_LABEL.get(str(tf))
    now = utcnow()
    base = {"candles": [], "state": "ABSENT", "feed": "stored",
            "tf_label": label or "", "last_ts": None, "age_s": None,
            "forming_last": False, "closed_only": True,
            "source": "stored closed candles from this platform's own "
                      "tables — not the live feed"}
    if not label:
        return {**base, "error": f"no stored timeframe matches {tf!r}"}

    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == label)
            .order_by(Candle.ts.desc()).limit(max(1, min(1000, n)) + 2).all())
    rows = closed_only(list(reversed(rows)), label)[-n:]
    if not rows:
        return {**base, "error": f"no stored {label} candles for {symbol}"}

    last = aware(rows[-1].ts)
    age = int((now - last).total_seconds())
    # Generous: this layer exists precisely for when the live feed is
    # unavailable, so it reports its age rather than refusing to draw.
    # The page shows the number; the viewer decides what it is worth.
    stale_after = max(3600, TF_MINUTES[str(tf)] * 60 * 3)
    return {
        **base,
        "state": "STORED" if age <= stale_after else "STORED_STALE",
        "candles": [{"ts": aware(c.ts).isoformat(), "o": c.open, "h": c.high,
                     "l": c.low, "c": c.close, "v": c.volume,
                     "forming": False} for c in rows],
        "last_ts": last, "age_s": age, "stale_after_s": stale_after,
        "error": "" if age <= stale_after else
                 f"newest stored bar is {age // 60} minutes old",
    }


def has_any(db: Session, symbol: str) -> bool:
    """Cheap check used to tell 'we have no history for this symbol' apart
    from 'the live feed is down' — two different problems, two different
    things for a person to do about them."""
    return db.query(Candle).filter(
        Candle.symbol == symbol,
        Candle.ts >= utcnow() - timedelta(days=30)).first() is not None
