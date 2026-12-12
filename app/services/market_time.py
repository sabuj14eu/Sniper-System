"""Central market-time rules — sessions and market-hours staleness.

One module, one truth: the scanner, backtester, radar and reporter docs all
use THESE definitions. Sessions are defined in UTC; DST note: London/NY DST
shifts these boundaries by 1h twice a year — a config-level offset is the
supported adjustment point (BB_SESSION_SHIFT_HOURS), never scattered
hardcoded times.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

# LEGACY fixed-UTC table (v1 → v5.100). Kept ONLY as documentation of what
# the evidence tables were tagged with before 2026-09-24; session_of() no
# longer reads it. It matched the exchange clocks in winter and was one
# hour late for New York all summer.
SESSIONS = [
    ("ASIA", 0, 7),
    ("LONDON", 7, 13),
    ("NEW YORK", 13, 21),
    ("ASIA", 21, 24),
]

# v5.101 — SESSIONS ON THE EXCHANGE CLOCKS (rule `session-clock-v2`),
# mirroring the frozen sensor: Pine v18.12 F2 runs Asia 09:00–18:00
# Asia/Tokyo, London 08:00–17:00 Europe/London, New York 08:00–17:00
# America/New_York, DST inside the clock. The platform ran a fixed UTC
# table, so the two clocks disagreed for half the year — Shyam caught it
# at 15:26 Warsaw on 2026-09-24 ("NY open 14:00"): the page said New York
# had just opened, an hour after it had. The later-opening session wins an
# overlap (New York over London, London over Asia); the gap after the New
# York close until Tokyo opens keeps the legacy label ASIA.
SESSION_CLOCKS = [
    ("NEW YORK", "America/New_York", 8, 17),
    ("LONDON", "Europe/London", 8, 17),
    ("ASIA", "Asia/Tokyo", 9, 18),
]
SESSION_RULE = "session-clock-v2"

_SHIFT = int(os.environ.get("BB_SESSION_SHIFT_HOURS", "0"))


def _zone(name: str):
    from zoneinfo import ZoneInfo

    return ZoneInfo(name)


def session_bounds(name: str, day: datetime) -> tuple[datetime, datetime]:
    """The UTC open/close of session `name` on the calendar date of `day`
    (UTC date), from the exchange's own clock. Aware datetimes."""
    day = aware(day)
    for n, tz, h0, h1 in SESSION_CLOCKS:
        if n == name:
            z = _zone(tz)
            local = day.astimezone(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
            d = local.date()
            o = datetime(d.year, d.month, d.day, h0, 0, tzinfo=z).astimezone(timezone.utc)
            c = datetime(d.year, d.month, d.day, h1, 0, tzinfo=z).astimezone(timezone.utc)
            return o + timedelta(hours=_SHIFT), c + timedelta(hours=_SHIFT)
    raise KeyError(name)

WEEKEND_247 = {"BTC", "ETH"}  # kept for compatibility — use trades_weekend()

# v4.3: crypto trades through the weekend whatever the broker calls it.
# Prefix match so XRPUSD/BTCUSD/ETHUSD variants are covered; everything
# else (FX, metals, indices, oil) closes Friday ~22:00 UTC.
CRYPTO_247 = ("BTC", "ETH", "XRP", "SOL", "DOGE", "ADA", "LTC", "BNB", "DOT",
              # v4.12: LINK was missing and a test caught it — it would have
              # been treated as a Fri-22:00-closed market, so a stalled LINK
              # feed could never go STALE on a weekend (the exact v4.3 XRP
              # bug). Any coin added bot-side must be added HERE too.
              "LINK", "AVAX", "MATIC", "TRX", "XLM", "ATOM", "UNI")

# Approximate global FX/CFD week (broker-dependent by a few minutes,
# disclosed wherever shown): Friday 22:00 UTC -> Sunday 22:00 UTC.
WEEK_CLOSE_H = 22   # Friday, UTC
WEEK_OPEN_H = 22    # Sunday, UTC


def trades_weekend(symbol: str) -> bool:
    s = (symbol or "").upper()
    return s in WEEKEND_247 or any(s.startswith(c) for c in CRYPTO_247)


def market_status(symbol: str, now: datetime | None = None) -> dict:
    """Is this symbol's market OPEN right now? The desk's weekend truth:
    a plan on a closed market cannot fill, however good it looks. Crypto
    is 24/7; everything else follows the approximate global week."""
    now = aware(now) if now else datetime.now(timezone.utc)
    if trades_weekend(symbol):
        return {"open": True, "kind": "24/7", "why": "crypto — trades through the weekend"}
    wd, h = now.weekday(), now.hour
    closed = (wd == 4 and h >= WEEK_CLOSE_H) or wd == 5 or (wd == 6 and h < WEEK_OPEN_H)
    if not closed:
        return {"open": True, "kind": "24/5",
                "why": f"inside the trading week (closes Fri {WEEK_CLOSE_H}:00 UTC)"}
    days_ahead = 6 - wd if wd < 6 else 0
    nxt = (now + timedelta(days=days_ahead)).replace(
        hour=WEEK_OPEN_H, minute=0, second=0, microsecond=0)
    mins = int((nxt - now).total_seconds() // 60)
    return {"open": False, "kind": "24/5",
            "why": f"weekend — closed Fri {WEEK_CLOSE_H}:00 UTC to Sun {WEEK_OPEN_H}:00 UTC "
                   f"(approximate; exact minutes are broker-dependent)",
            "next_open_utc": nxt.isoformat(),
            "reopens_in_min": mins,
            "reopens_in": f"{mins // 60}h {mins % 60:02d}m"}

# Canonical timeframe durations — every module measures bars with these.
TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
TF_SECONDS = {k: v * 60 for k, v in TF_MINUTES.items()}


def closed_only(candles, tf: str, now: datetime | None = None):
    """Research-grade filter: keep only candles whose bar has CLOSED
    (ts is the bar's open time; closed when ts + tf duration has passed).
    A forming bar mid-formation is a repainting hazard — backtester and
    scanner must never see it, even if one slips into storage."""
    now = aware(now) if now else datetime.now(timezone.utc)
    dur = timedelta(seconds=TF_SECONDS.get(tf, 0))
    if not dur:
        return list(candles)
    return [c for c in candles if aware(c.ts) + dur <= now]


def aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def session_of(ts: datetime) -> str:
    """Which session `ts` falls in, on the exchange clocks (session-clock-v2)."""
    ts = aware(ts) - timedelta(hours=_SHIFT)
    if ts.weekday() >= 5:
        return "WEEKEND"
    for name, tz, h0, h1 in SESSION_CLOCKS:          # later-opening session wins the overlap
        local = ts.astimezone(_zone(tz))
        if h0 <= local.hour < h1:
            return name
    return "ASIA"


# ── session-clock-v3 (v5.248, FIVE_CHECKS 2026-12-02 item 5) — BESIDE v2, NOT WIRED INTO ANY RECORDER ───────
# v2 asks "is it Saturday or Sunday on the UTC calendar". The 24/5 week reopens on Sunday evening, so every bar
# of Sunday 22:00–24:00 UTC is labelled WEEKEND while the market trades, and Friday 22:00–24:00 UTC reads ASIA
# (the after-New-York gap label) while nothing can trade. v3 changes ONE thing: WEEKEND is the CLOSED TRADING
# WEEK — the predicate market_status and market_reference_time already use (Friday WEEK_CLOSE_H:00 UTC to
# Sunday WEEK_OPEN_H:00 UTC) — and every other hour is v2's word exactly (tested every 30 minutes of a winter
# and a summer week).
# WHAT IT DOES NOT SETTLE. WEEK_OPEN_H / WEEK_CLOSE_H are fixed UTC hours ("approximate; broker-dependent").
# The week really turns at 17:00 New York, which is 21:00 UTC in summer; v3 inherits the platform's 22:00 in
# both seasons rather than move a threshold as a side effect. The broker's actual first and last bar of the
# week were not read from the box.
# WHERE IT IS USED. `session_of` stays the function every RECORDER calls (LaneObservation.session, the
# backtest's session series, spread history, macro reactions, fingerprints): the word on evidence rows is
# session-clock-v2 and is not redefined midway. v3 is read by the Workspace page's SESSION badge only.
SESSION_RULE_V3 = "session-clock-v3"


def week_closed(ts: datetime) -> bool:
    """True while the 24/5 trading week is closed — the same predicate as market_status (crypto aside)."""
    ts = aware(ts).astimezone(timezone.utc)
    wd, h = ts.weekday(), ts.hour
    return (wd == 4 and h >= WEEK_CLOSE_H) or wd == 5 or (wd == 6 and h < WEEK_OPEN_H)


def session_of_v3(ts: datetime) -> str:
    """Which session `ts` falls in (session-clock-v3): WEEKEND while the trading week is closed, otherwise the
    exchange-clock session exactly as session-clock-v2 names it."""
    ts = aware(ts)
    if week_closed(ts):
        return "WEEKEND"
    shifted = ts - timedelta(hours=_SHIFT)
    for name, tz, h0, h1 in SESSION_CLOCKS:          # later-opening session wins the overlap (as v2)
        local = shifted.astimezone(_zone(tz))
        if h0 <= local.hour < h1:
            return name
    return "ASIA"


def current_session_v3(now: datetime | None = None) -> str:
    return session_of_v3(now or datetime.now(timezone.utc))


def session_start(now: datetime) -> datetime | None:
    """UTC start of the session instance `now` is in (weekend → None; the
    post-New-York gap → the UTC midnight that opens the legacy ASIA label)."""
    now = aware(now)
    name = session_of(now)
    if name == "WEEKEND":
        return None
    try:
        o, c = session_bounds(name, now)
    except KeyError:
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if o <= now < c:
        return o
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def current_session(now: datetime | None = None) -> str:
    return session_of(now or datetime.now(timezone.utc))


def market_reference_time(symbol: str, now: datetime | None = None) -> datetime:
    """Freshness is measured against the market clock, not the wall clock:
    on weekends a Friday-close candle is the freshest a closed market can
    offer, so non-crypto symbols compare against Friday ~22:00 UTC."""
    now = aware(now) if now else datetime.now(timezone.utc)
    if trades_weekend(symbol):
        return now
    # v4.82 (bot-session perf order #6): the old test was weekday>=5,
    # which missed BOTH edges of the weekend — Friday 22:00–24:00 aged
    # every symbol against a running clock while no bar could arrive
    # (the whole site began reading falsely stale two hours before
    # Saturday), and Sunday AFTER the 22:00 reopen stayed frozen at
    # Friday. Use the same closed predicate as market_status, and
    # freeze exactly while closed.
    wd, h = now.weekday(), now.hour
    closed = (wd == 4 and h >= WEEK_CLOSE_H) or wd == 5 or (wd == 6 and h < WEEK_OPEN_H)
    if not closed:
        return now
    days_back = wd - 4  # Fri=0, Sat=1, Sun=2
    friday = (now - timedelta(days=days_back)).replace(
        hour=WEEK_CLOSE_H, minute=0, second=0, microsecond=0)
    return friday

# ── SINGLE-STOCK LIQUIDITY TIERS (v5.09) ──────────────────────────────
# A single-stock CFD does not have Asia/London/NY sessions — it has an
# exchange that is open or closed, and hours either side where the CFD
# still quotes on thin books. The SAME state at 03:00 UTC and at 15:00
# UTC is not the same fact, so every single-stock state carries the tier
# it was measured in.
#
# The window is computed in AMERICA/NEW_YORK, not as fixed UTC hours.
# 09:30-16:00 local is 13:30-20:00 UTC in summer and 14:30-21:00 in
# winter; a hardcoded UTC pair is silently wrong for four months a year,
# and this system has already paid once for a clock that looked right.
# v5.211 — AAPL and ANT join NVDA: the same New York exchange clock, the
# same five tiers. (ANT.NAS-24 began printing on 2026-11-04; a short
# history is a fact about the instrument, said on the pages, never padded.)
SINGLE_STOCKS = {"NVDA", "AAPL", "ANT"}
_US_EQUITY_TZ = "America/New_York"


def is_single_stock(symbol: str) -> bool:
    return (symbol or "").upper() in SINGLE_STOCKS


def liquidity_tier(symbol: str, now: datetime | None = None) -> dict:
    """REGULAR · PRE_MARKET · AFTER_MARKET · OVERNIGHT · WEEKEND.

    Returns the same keys in every branch. For anything that is not a
    single stock the tier is NOT_APPLICABLE — an FX pair has sessions,
    not an exchange bell, and pretending otherwise would invent a fact.
    """
    from zoneinfo import ZoneInfo

    now = aware(now) if now else datetime.now(timezone.utc)
    base = {"symbol": symbol, "tier": "NOT_APPLICABLE", "as_of": now,
            "note": "", "exchange_local": None}
    if not is_single_stock(symbol):
        return {**base, "note": ("not a single stock — this instrument has "
                                 "trading sessions, not an exchange bell")}
    local = now.astimezone(ZoneInfo(_US_EQUITY_TZ))
    base["exchange_local"] = local
    mins = local.hour * 60 + local.minute
    if local.weekday() >= 5:
        return {**base, "tier": "WEEKEND",
                "note": "exchange closed all weekend — any quote is a CFD "
                        "mark on the thinnest book of the week"}
    if 9 * 60 + 30 <= mins < 16 * 60:
        return {**base, "tier": "REGULAR",
                "note": "exchange open (09:30-16:00 New York) — the only "
                        "tier whose spread and volume are representative"}
    if 4 * 60 <= mins < 9 * 60 + 30:
        return {**base, "tier": "PRE_MARKET",
                "note": "pre-market (04:00-09:30 New York) — thin book, "
                        "gaps are normal and are not breakouts"}
    if 16 * 60 <= mins < 20 * 60:
        return {**base, "tier": "AFTER_MARKET",
                "note": "after-hours (16:00-20:00 New York) — thin book; "
                        "earnings move price here, not in the session"}
    return {**base, "tier": "OVERNIGHT",
            "note": "overnight — the exchange is shut and the CFD quotes "
                    "against nothing; treat every level as untested"}

def earnings_state(db, symbol: str) -> dict:
    """v5.09/A3 — the next scheduled earnings for a single stock, or
    UNKNOWN.

    UNKNOWN IS NOT CLEAR SKIES. For a single stock the earnings date is
    the single largest scheduled risk there is, and a card that simply
    omits it reads as "nothing scheduled" — the same failure the news
    gate was built to prevent (MISSING NEWS is UNKNOWN, never low risk).
    So the absence is printed in words until the calendar carries a row.
    """
    from app.models.trading import EconomicEvent

    now = datetime.now(timezone.utc)
    base = {"symbol": symbol, "state": "NOT_APPLICABLE", "at": None,
            "title": "", "note": ""}
    if not is_single_stock(symbol):
        return base
    row = (db.query(EconomicEvent)
           .filter(EconomicEvent.event_time >= now,
                   EconomicEvent.impact == "high",
                   EconomicEvent.title.ilike(f"%{symbol}%"))
           .order_by(EconomicEvent.event_time.asc()).first())
    if row is None:
        return {**base, "state": "UNKNOWN",
                "note": ("earnings date UNKNOWN — no MAJOR_EARNINGS row has "
                         "been posted for this symbol. UNKNOWN is not clear "
                         "skies: for a single stock this is the largest "
                         "scheduled risk there is, and nobody has told this "
                         "desk when it lands")}
    return {**base, "state": "SCHEDULED", "at": row.event_time,
            "title": row.title,
            "note": f"scheduled {row.event_time:%Y-%m-%d %H:%M} UTC"}


def spread_tier_note(symbol: str, spread_at) -> dict:
    """v5.09/A5 — label a stored spread with the tier it was SAMPLED in.

    A single number called "spread" is two different facts depending on
    when it was taken: 0.02 in the regular session and 0.02 overnight
    would be remarkable, and a card that shows one without its tier
    invites the reader to compare them as if they were the same
    measurement.

    LIMITATION, stated rather than hidden: only the NEWEST sample is
    stored (MarketBias.spread + spread_at), so this labels the one
    reading that exists. Showing a regular-session and an after-hours
    figure SIDE BY SIDE needs a spread history the platform does not
    keep — that is a schema change, not a rendering change.
    """
    base = {"tier": "UNKNOWN", "at": spread_at, "note":
            "no spread sample stored — UNKNOWN, not tight"}
    if spread_at is None:
        return base
    t = liquidity_tier(symbol, aware(spread_at))
    return {"tier": t["tier"], "at": spread_at,
            "note": (f"sampled in {t['tier']} — {t['note']}"
                     if t["tier"] != "NOT_APPLICABLE" else
                     "sampled outside single-stock hours modelling")}

