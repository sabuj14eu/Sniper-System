"""🌡️ GLOBAL STRESS MONITOR (stress-monitor-v1, 5.268) — one word per market module, and the reason for it.

WHY THIS EXISTS. Shyam proposed it on 8 Dec 2026: six modules (Metals,
Forex, Bonds, Crypto, Oil, Equities), two indicators each, and three
outputs — NORMAL "No unusual stress detected", ELEVATED "Market pressure
increasing", CRITICAL "Exceptional market dislocation" — to be shown as a
small box beside each asset on the Terminal. The split, his decision the
same day: THIS platform makes the engine (a named source for each
indicator, the store, the word per asset); the Terminal window draws the
box from this module's read route; the bot side writes nothing for it.

IT IS A DISPLAY, NOT A GATE. Nothing in this repository reads a stress
word to decide anything, and no bot may read it for a trade without
evidence and Shyam's yes. `tests/test_stress_monitor_5268.py` parses the
source tree and fails if an engine, a lane, the desk or a sender imports
this module.

THE FOURTH WORD. Eleven indicators were proposed; a free, official,
machine-readable source is wired today for FOUR of them (FRED: VIX, the
high-yield credit spread, SOFR against the Fed's floor, Brent against
WTI). The other seven are registered BY NAME with the reason no source is
wired (proprietary index, no public series, an API that needs a key). A
module none of whose indicators is measured is **UNKNOWN**, never NORMAL:
"no unusual stress detected" would be a sentence about an instrument
nobody looked at (Freshness Law — missing is not low). So is a module
whose only source went stale, failed to fetch, or has too little history
to judge against. Every answer carries `measured` of `indicators`, and
the names it is blind to, so a NORMAL read on one indicator of two says
so.

THE RULE (stress-rule-v1 — a DISPLAY rule, declared here, changed only as
a new rule name, never as a side effect):
- An indicator's newest observation is ranked against ITS OWN stored
  history: `pct` = the share of earlier observations strictly below it
  (`side: high`), or — for a spread that is abnormal in either direction —
  the share whose distance from the history's median is strictly smaller
  (`side: both`).
- `pct >= 99` → CRITICAL · `pct >= 90` → ELEVATED · else NORMAL.
- Fewer than MIN_N earlier observations → NOT ENOUGH HISTORY (unmeasured).
  The newest observation older than the indicator's `fresh_days` → STALE
  (unmeasured). No stored row → NO DATA (unmeasured).
- A module's word is the WORST word among its measured indicators — so a
  module standing on three readings says ELEVATED more often than one
  standing on one (the worst of k; said on every answer).
"Unusual" therefore means unusual against the window printed beside it
(`history_from`, `n`): a 99 on three calm years is not a 99 on twenty.
The percentile is a description of where today sits in the record. It is
not a forecast, and no outcome has been measured against it.

WHAT THE SYSTEM ALREADY HOLDS (Shyam, the same evening: "most of data you
have already in system … do not make any false data"). Read against the
tables: the system holds NONE of the seven sourceless indicators (no COMEX
stock, no lease rate, no funding rate, no liquidation count, no MOVE, no
inventory, no cross-currency basis is stored anywhere), and nothing here
stands in for one under its name. What it does hold is PRICE: years of
daily candles from the MT5 reporter and the 10-year yield and WTI in the
macro store. So each module also carries ONE reading the platform ADDED
(`added: true`, never under a proposed indicator's name): the 20-day
realised volatility of its reference instrument — GOLD, EURUSD, BTC and
US100 from the candle table, the 10-year yield and WTI from the macro
store — ranked against its own history like every other reading. The
instruments were chosen for having no contract roll: a dated contract's
roll day is one large false return, which would hold a 20-day window up
for a month. A candle reading uses CLOSED daily bars of ONE source (the
one holding the newest bar; a second feed stamped at another hour would
halve every return), gives no word when the 20-day window has a hole or a
date with two bars, and says how many of each its history has.

THE STORE is the one the macro engine already uses: `macro_observations`
(append-only; a changed value for a period is a new row). No schema
change. A series the macro registry already pulls (WTI) is read, not
pulled again — one writer per series.

THE FETCH runs in the sweeper's own thread, every PULL_EVERY_H, with
`macro_sources`' fetcher (FRED CSV, hard timeout, retries). A failed
series is recorded with the HTTP word on a receipt row; the indicator
then ages into STALE by its own clock. The FRED ids were NOT tested
against FRED from the build container (no route out); the first pull on
the box is their test, and a wrong id reads SOURCE_UNAVAILABLE by name.

Read-only for every reader. Nothing here reaches v7, v18 or an executor.

5.270 (9 Dec 2026, Shyam: "improvements to measurement coverage, not
changes to trading behaviour"). SILVER_VOL: silver's own 20-day realised
volatility from SILVER's closed daily bars (the name XAGUSD is stored
as). asset-own-v1: an indicator may say which stored names it is ABOUT
(`assets`); such a name reads its module's shared indicators plus its
own, never another name's — silver no longer answers with gold's word,
and a metal with no reading of its own answers UNKNOWN. Applied to
Metals only: ETH still reads BTC's volatility and GBPUSD EURUSD's (his
call, not taken here). GOLD_SILVER_RATIO: DESCRIPTIVE — ranked and dated
like any reading, no word, in no coverage, behind no word. COMEX stocks:
investigated, NOT wired, the reason is in the registry. `freshness`
(FRESH / AGING / STALE) NAMES a reading's age; every limit of 5.268 is
the same number. `completeness` counts what stands behind a word; it is
not a confidence — nothing has measured whether a word is right. The
data cache below makes a repeated answer load no history.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

log = logging.getLogger("brotherbot.stress_monitor")

RULE = "stress-monitor-v1"
WORD_RULE = "stress-rule-v1"

NORMAL, ELEVATED, CRITICAL, UNKNOWN = "NORMAL", "ELEVATED", "CRITICAL", "UNKNOWN"
TEXT = {
    NORMAL: "No unusual stress detected.",
    ELEVATED: "Market pressure increasing.",
    CRITICAL: "Exceptional market dislocation.",
    UNKNOWN: "Not measured. This is not Normal: no indicator of this module has a usable reading.",
}
_RANK = {NORMAL: 0, ELEVATED: 1, CRITICAL: 2}

ELEVATED_PCT = 90.0
CRITICAL_PCT = 99.0
MIN_N = 250                 # about one trading year of daily observations
HISTORY_YEARS = 10          # what a first fetch keeps; the source may hold less
PULL_EVERY_H = 6
RETRY_MIN = 20              # while a series has never been stored
REREAD_DAYS = 30            # an incremental fetch re-reads this far back
HEALTH_KEY = "stress_monitor:health"
RECEIPT_ENDPOINT = "/stress/sources"
VOL_WINDOW = 20             # daily observations in a realised-volatility reading
GAP_DAYS = 5                # consecutive daily bars further apart than this = a hole
MAX_SYMBOLS = 200
CACHE_S = 120               # a worker re-reads the store at most this often; the data changes every few hours

# indicator states
MEASURED = "MEASURED"
NO_SOURCE = "NO_SOURCE"
NO_DATA = "NO_DATA"
STALE = "STALE"
NOT_ENOUGH_HISTORY = "NOT_ENOUGH_HISTORY"
GAP_IN_WINDOW = "GAP_IN_WINDOW"
DESCRIPTIVE = "DESCRIPTIVE"   # 5.270: read, dated and ranked like any other, but it gives NO word and stands behind none
ASSET_RULE = "asset-own-v1"   # 5.270: an asset reads its module's shared indicators and its OWN, never another asset's

# ── THE REGISTRY ────────────────────────────────────────────────────────
# module → the indicators Shyam named, in his order. `series` None = no
# source is wired, and `why` says which fact stands in the way. `calc`:
# level (one series) · diff (first minus second, on the days both exist) ·
# return_vol (20-day stdev of daily % changes) · change_vol (20-day stdev
# of daily changes, in basis points). `candles` = the reading comes from
# the candle table's closed daily bars of that name. `added: True` = the
# platform's own reading, not one Shyam's table named. `assets` (5.270) =
# the stored names this reading is ABOUT: it enters those assets' word and
# no other asset's; an indicator without it is shared by its whole module.
# `descriptive: True` (5.270) = shown and ranked, never a word. `calc`
# ratio = `candles` close over `over` close on the days both have one.
VOL_MEANS = ("how much the daily close has moved over the last 20 closed daily bars (the standard deviation of "
             "daily % changes); high = the market itself is moving abnormally. ADDED by the platform from its own "
             "candle table — it is not one of the proposed indicators and stands in for none of them")

MODULES: dict[str, dict] = {
    "METALS": {"label": "Metals", "indicators": [
        {"key": "COMEX", "name": "COMEX warehouse stocks (registered / eligible)", "series": None,
         "why": ("investigated 9 Dec 2026, not wired: the only official source is CME's daily spreadsheet (one day per "
                 "file, no history, no API); whether the box may fetch it is NOT WITNESSED, and a percentile would "
                 f"need {MIN_N} daily observations collected from the day a pull starts")},
        {"key": "LEASE_RATES", "name": "gold and silver lease rates", "series": None,
         "why": "no free official series: the LBMA stopped publishing GOFO in 2015 and lease rates are dealer quotes"},
        {"key": "GOLD_VOL", "name": "GOLD: 20-day realised volatility of daily closes", "candles": "GOLD",
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 6, "added": True, "means": VOL_MEANS,
         "assets": ("GOLD",)},
        {"key": "SILVER_VOL", "name": "SILVER: 20-day realised volatility of daily closes", "candles": "SILVER",
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 6, "added": True, "assets": ("SILVER",),
         "means": ("how much silver's daily close has moved over the last 20 closed daily bars of SILVER (the name "
                   "XAGUSD is stored under), the standard deviation of daily % changes. Silver's OWN reading: it is "
                   "computed from silver's bars only and gold's reading does not enter it. ADDED by the platform")},
        {"key": "GOLD_SILVER_RATIO", "name": "gold / silver ratio (daily closes)", "candles": "GOLD", "over": "SILVER",
         "calc": "ratio", "side": "high", "unit": "oz of silver per oz of gold", "fresh_days": 6, "added": True,
         "descriptive": True,
         "means": ("gold's daily close divided by silver's, on the days both have a closed bar of the same feed, and "
                   "where today's ratio sits in its own stored history (`pct` = the share of earlier days with a LOWER "
                   "ratio). DESCRIPTIVE: it gives no stress word, decides no module's or asset's word and is not "
                   "counted in any coverage — no rule here says which side of the ratio is stress. ADDED by the "
                   "platform")},
    ]},
    "FOREX": {"label": "Forex", "indicators": [
        {"key": "FX_FUNDING", "name": "FX funding stress (cross-currency basis)", "series": None,
         "why": "cross-currency basis swaps are dealer quotes; no free official series"},
        {"key": "EURUSD_VOL", "name": "EURUSD: 20-day realised volatility of daily closes", "candles": "EURUSD",
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 6, "added": True, "means": VOL_MEANS},
    ]},
    "BONDS": {"label": "Bonds", "indicators": [
        {"key": "MOVE", "name": "MOVE index (Treasury implied volatility)", "series": None,
         "why": "the ICE BofA MOVE index is proprietary and is not on FRED"},
        {"key": "REPO", "name": "repo: SOFR minus the rate on reserve balances (IORB)", "series": ["SOFR", "IORB"],
         "calc": "diff", "side": "high", "unit": "pp", "fresh_days": 7,
         "means": "the overnight repo rate against the Fed's floor; a high reading = cash is dear overnight"},
        {"key": "YIELD_VOL", "name": "10-year Treasury yield: 20-day realised volatility of daily changes",
         "series": ["DGS10"], "calc": "change_vol", "side": "high", "unit": "bp per day", "fresh_days": 7,
         "added": True,
         "means": ("how much the 10-year yield has moved per day over its last 20 observations. REALISED, from the "
                   "macro store — it is not the MOVE index, which is the option market's price for future moves")},
    ]},
    "CRYPTO": {"label": "Crypto", "indicators": [
        {"key": "FUNDING", "name": "perpetual funding rates", "series": None,
         "why": ("public on the exchanges' futures APIs, not wired in v1: whether the box reaches those hosts "
                 "is NOT TESTED")},
        {"key": "LIQUIDATIONS", "name": "liquidations", "series": None,
         "why": "aggregated liquidations come from aggregator APIs that need a key; no free official series"},
        {"key": "BTC_VOL", "name": "BTC: 20-day realised volatility of daily closes", "candles": "BTC",
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 3, "added": True, "means": VOL_MEANS},
    ]},
    "OIL": {"label": "Oil", "indicators": [
        {"key": "INVENTORY", "name": "crude inventories (EIA weekly)", "series": None,
         "why": "the EIA's API needs a key; not wired"},
        {"key": "SPREADS", "name": "spreads: Brent minus WTI, spot", "series": ["DCOILBRENTEU", "DCOILWTICO"],
         "calc": "diff", "side": "both", "unit": "$", "fresh_days": 12,
         "means": ("the gap between the two benchmarks; abnormal in either direction. The EIA posts these daily "
                   "prices to FRED about once a week, so 8 days old is their normal state")},
        {"key": "WTI_VOL", "name": "WTI spot: 20-day realised volatility of daily closes", "series": ["DCOILWTICO"],
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 12, "added": True,
         "means": ("how much WTI's daily spot price has moved over its last 20 observations, from the macro store "
                   "(FRED receives it about once a week). ADDED by the platform")},
    ]},
    "EQUITIES": {"label": "Equities", "indicators": [
        {"key": "VIX", "name": "VIX (CBOE volatility index, daily close)", "series": ["VIXCLS"],
         "calc": "level", "side": "high", "unit": "idx", "fresh_days": 7,
         "means": "the option market's price for S&P 500 swings over 30 days"},
        {"key": "CREDIT_SPREADS", "name": "credit spreads: ICE BofA US High Yield OAS", "series": ["BAMLH0A0HYM2"],
         "calc": "level", "side": "high", "unit": "%", "fresh_days": 7,
         "means": "what junk-rated companies pay over Treasuries; FRED may carry only the last three years"},
        {"key": "US100_VOL", "name": "US100: 20-day realised volatility of daily closes", "candles": "US100",
         "calc": "return_vol", "side": "high", "unit": "% per day", "fresh_days": 6, "added": True, "means": VOL_MEANS},
    ]},
}
ORDER = ("METALS", "FOREX", "BONDS", "CRYPTO", "OIL", "EQUITIES")

# ── WHICH MODULE AN ASSET READS ─────────────────────────────────────────
# Explicit names; a name not here has NO module and answers UNKNOWN with
# that reason — never a default module.
_ASSET_MODULE = {
    **{s: "METALS" for s in ("GOLD", "SILVER", "PLATINUM", "PALLADIUM", "COPPER")},
    **{s: "OIL" for s in ("OIL", "BRENT", "UKOIL")},
    **{s: "BONDS" for s in ("US10Y", "US30Y", "US02Y", "US05Y")},
    **{s: "EQUITIES" for s in ("US100", "US30", "US500", "US2000", "GER40", "UK100", "JP225", "FRA40", "VIX")},
    "DXY": "FOREX",
}


# ISO currency codes a pair may be made of. The forex-analysis module holds the same list and may be read by
# three files only (its own boundary test), so the list is repeated here and a test pins the two equal.
_CURRENCIES = frozenset((
    "USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "TRY", "ZAR",
    "MXN", "SGD", "HKD", "CNH", "CNY", "THB", "ILS", "RUB", "INR", "KRW", "BRL", "CLP", "COP", "RON", "ISK", "IDR",
    "MYR", "PHP", "TWD", "SAR", "AED", "KWD",
))


def module_of(symbol: str) -> str | None:
    """The module a stored name reads, or None. Crypto and single stocks
    by the market clock's own lists; a pair by the currency list above."""
    from app.services.market_time import is_single_stock, trades_weekend

    s = (symbol or "").upper()
    if s in _ASSET_MODULE:
        return _ASSET_MODULE[s]
    if len(s) == 6 and s[:3] in _CURRENCIES and s[3:] in _CURRENCIES and s[:3] != s[3:]:
        return "FOREX"
    if trades_weekend(s):
        return "CRYPTO"
    if is_single_stock(s):
        return "EQUITIES"
    return None


def own_series() -> list[str]:
    """The series this module pulls itself: every one an indicator names
    that the macro registry does not already pull."""
    from app.services import macro_sources as M

    theirs = {f for f, _, _ in M.all_fred_ids()}
    out: list[str] = []
    for key in ORDER:
        for ind in MODULES[key]["indicators"]:
            for sid in ind.get("series") or []:
                if sid not in theirs and sid not in out:
                    out.append(sid)
    return out


# ── THE DATA CACHE (5.270) ──────────────────────────────────────────────
# The history behind a reading changes once a day (a daily bar closes) or
# every few hours (a pull). Before 5.270 every compute loaded all of it
# again: 23,410 rows per answer at the row counts the box reported on
# 9 Dec 2026 (measured in the lab, docs/CHANGELOG.md 5.270). Now each
# input is PROBED with one small aggregate query, and its rows are loaded
# only when the probe's answer (the fingerprint) differs from the one the
# cached copy was built on. The ten-year window is counted from today's
# date, so the first answer of a UTC day loads once more — named, tested.
#   candles: per source (rows, newest open time, sum of closes, rows
#            already closed, sum of day numbers, sum of close x day) — a
#            new bar, a repaired close, a re-timed bar, a bar moved to
#            another source, and a forming bar that closes at 22:00
#            without any row changing each move it.
#   series : (rows, newest period, newest first_seen_at, sum of values,
#            sum of value x day) — a revision is a new row (the store is
#            append-only), so it moves it too.
# Per worker, never shared, never written anywhere. `stats` counts what
# was done; a test and the resource comparison read it.
_data: dict = {}
_data_lock = threading.Lock()
stats = {"probes": 0, "candle_loads": 0, "series_loads": 0, "rows_loaded": 0, "values_built": 0}


def clear_data_cache() -> None:
    with _data_lock:
        _data.clear()


def _memo(key: str, fp, build):
    hit = _data.get(key)
    if hit is not None and hit[0] == fp:
        return hit[1]
    val = build()
    with _data_lock:
        _data[key] = (fp, val)
    return val


def _DAY_MARK() -> str:
    """How a daily bar is dated right now — part of every candle fingerprint, so a copy dated by another rule
    is never served."""
    return _session_day(datetime(2026, 12, 7, 22, tzinfo=timezone.utc)).isoformat()


def _since_dt(since: date) -> datetime:
    return datetime(since.year, since.month, since.day, tzinfo=timezone.utc)


def _candle_fp(db: Session, symbol: str, since: date, now: datetime, seen: dict) -> tuple:
    """What `symbol`'s stored daily bars look like, per source: (source, rows, newest open time, sum of closes,
    rows already closed at `now`, sum of the bars' day numbers, sum of close x day number). The last two move
    when a bar is re-timed or two closes change places — a shifted clock is the fault this project has met.
    One grouped query; `seen` holds this compute's probes, so a symbol two
    indicators read is asked once."""
    from sqlalchemy import Float, case, cast, extract, func

    from app.models.trading import Candle
    from app.services.market_time import aware

    k = ("c", symbol)
    if k not in seen:
        cutoff = now - timedelta(days=1)
        day = cast(extract("epoch", Candle.ts), Float) / 86400.0 - 19000.0   # the bar's day number, kept small
        rows = (db.query(Candle.source, func.count(Candle.id), func.max(Candle.ts), func.sum(Candle.close),
                         func.sum(case((Candle.ts <= cutoff, 1), else_=0)),
                         func.sum(day), func.sum(Candle.close * day))
                .filter(Candle.symbol == symbol, Candle.tf == "1d", Candle.ts >= _since_dt(since))
                .group_by(Candle.source).all())
        stats["probes"] += 1
        seen[k] = (symbol, since.isoformat(), _DAY_MARK(),
                   tuple(sorted((src or "", int(n), aware(newest).isoformat(), round(float(total or 0.0), 6),
                                 int(closed or 0), round(float(days or 0.0), 4), round(float(mix or 0.0), 3))
                                for src, n, newest, total, closed, days, mix in rows)))
    return seen[k]


def _series_fp(db: Session, series: str, since: date, seen: dict) -> tuple:
    """What a stored macro series looks like: (rows, newest period, newest first_seen_at, sum of values, sum of
    value x day number). A revision is a new row, so the first three move in production; the sums make two
    different stores of the same shape different too."""
    from sqlalchemy import Float, cast, extract, func

    from app.models.trading import MacroObservation as O

    k = ("s", series)
    if k not in seen:
        day = cast(extract("epoch", O.period), Float) / 86400.0 - 19000.0
        n, newest, first_seen, total, mix = (
            db.query(func.count(O.id), func.max(O.period), func.max(O.first_seen_at), func.sum(O.value),
                     func.sum(O.value * day))
            .filter(O.series == series, O.period >= since).one())
        stats["probes"] += 1
        seen[k] = (series, since.isoformat(), int(n or 0), newest.isoformat() if newest is not None else None,
                   first_seen.isoformat() if first_seen is not None else None,
                   round(float(total or 0.0), 6), round(float(mix or 0.0), 3))
    return seen[k]


# ── THE STORE, READ ─────────────────────────────────────────────────────

def _history(db: Session, series: str, since: date) -> list[tuple[date, float]]:
    """(period, value) oldest first; the newest-seen value per period."""
    from app.models.trading import MacroObservation as O

    rows = (db.query(O.period, O.value)
            .filter(O.series == series, O.period >= since)
            .order_by(O.period.asc(), O.first_seen_at.asc(), O.id.asc()).all())
    stats["series_loads"] += 1
    stats["rows_loaded"] += len(rows)
    latest: dict[date, float] = {}
    for period, value in rows:
        latest[period] = float(value)                # ascending first_seen: the last wins
    return sorted(latest.items())


def _session_day(ts: datetime) -> date:
    """The last UTC day a daily bar opened at `ts` traded in: the date its reading is 'as of'."""
    return (ts + timedelta(days=1) - timedelta(seconds=1)).date()


def _daily_closes(db: Session, symbol: str, since: date, now: datetime) -> tuple[list[tuple[date, float]], dict]:
    """CLOSED daily bars of ONE source — the one holding the newest closed
    bar — oldest first, with what was left out."""
    from app.models.trading import Candle
    from app.services.market_time import aware

    rows = (db.query(Candle.ts, Candle.close, Candle.source)
            .filter(Candle.symbol == symbol, Candle.tf == "1d", Candle.ts >= _since_dt(since))
            .order_by(Candle.ts.asc()).all())
    stats["candle_loads"] += 1
    stats["rows_loaded"] += len(rows)
    closed = [(aware(ts), float(c), src or "unknown") for ts, c, src in rows
              if aware(ts) + timedelta(days=1) <= now]
    meta = {"candle_source": None, "other_source_bars": 0, "bad_closes": 0, "forming_bars": len(rows) - len(closed)}
    if not closed:
        return [], meta
    src = closed[-1][2]
    mine = [(ts, c) for ts, c, s in closed if s == src]
    # 5.269: a daily bar is dated by the LAST UTC day it traded in (its close minus one second), not by the
    # day it opened. The broker's day opens at 22:00 UTC (21:00 in summer), so the bar stamped 7 Dec 22:00 is the
    # bar that closed on 8 Dec 22:00: dating it "7 Dec" told the reader a 13-hour-old reading was two days old.
    # A bar stamped 00:00 UTC keeps its date. Every closed bar moves together, so no change or percentile moves.
    good = [(_session_day(ts), c) for ts, c in mine if c > 0]
    meta.update(candle_source=src, other_source_bars=len(closed) - len(mine), bad_closes=len(mine) - len(good))
    return good, meta


def _rolling_vol(points: list[tuple[date, float]], calc: str) -> tuple[list[tuple[date, float]], dict]:
    """(date, stdev of the last VOL_WINDOW daily changes) for every day that
    has a full window, and the holes: `gap_in_window` (days) when the
    newest window spans one, `history_gaps` the count before it."""
    import math
    from statistics import pstdev

    moves: list[tuple[date, float, int]] = []
    for (d0, v0), (d1, v1) in zip(points, points[1:]):
        if calc == "return_vol":
            if v0 <= 0 or v1 <= 0:
                continue
            m = 100.0 * math.log(v1 / v0)
        else:                                          # change_vol: percentage points → basis points
            m = 100.0 * (v1 - v0)
        moves.append((d1, m, (d1 - d0).days))
    out = [(moves[i][0], round(pstdev(m for _, m, _ in moves[i - VOL_WINDOW + 1:i + 1]), 6))
           for i in range(VOL_WINDOW - 1, len(moves))]
    gaps = [g for _, _, g in moves if g > GAP_DAYS]
    in_window = [g for _, _, g in moves[-VOL_WINDOW:] if g > GAP_DAYS]
    # two bars on one date = a second series stamped at another hour inside this feed (a wrong clock
    # makes a parallel series, CLAUDE.md): every other "daily change" would be a few hours' change
    doubles = sum(1 for _, _, g in moves if g == 0)
    doubles_in_window = sum(1 for _, _, g in moves[-VOL_WINDOW:] if g == 0)
    return out, {"gap_in_window": max(in_window) if in_window else None,
                 "history_gaps": len(gaps) - len(in_window),
                 "double_days_in_window": doubles_in_window, "double_days": doubles - doubles_in_window}


def _closes(db: Session, symbol: str, since: date, now: datetime, seen: dict) -> tuple[list[tuple[date, float]], dict]:
    """`_daily_closes`, loaded once per fingerprint."""
    fp = _candle_fp(db, symbol, since, now, seen)
    return _memo("closes:" + symbol, fp, lambda: _daily_closes(db, symbol, since, now))


def _stored(db: Session, series: str, since: date, seen: dict) -> list[tuple[date, float]]:
    """`_history`, loaded once per fingerprint."""
    fp = _series_fp(db, series, since, seen)
    return _memo("series:" + series, fp, lambda: _history(db, series, since))


def _inputs_fp(db: Session, ind: dict, since: date, now: datetime, seen: dict) -> tuple:
    names = [ind["candles"]] + ([ind["over"]] if ind.get("over") else []) if ind.get("candles") else []
    return (ind.get("calc"), VOL_WINDOW, GAP_DAYS,
            tuple(_candle_fp(db, n, since, now, seen) for n in names),
            tuple(_series_fp(db, sid, since, seen) for sid in (ind.get("series") or [])))


def _build_values(db: Session, ind: dict, since: date, now: datetime, seen: dict) -> tuple[list[tuple[date, float]], dict]:
    stats["values_built"] += 1
    calc = ind.get("calc")
    if ind.get("candles"):
        points, meta = _closes(db, ind["candles"], since, now, seen)
        meta = dict(meta)
        if calc == "ratio":
            under, umeta = _closes(db, ind["over"], since, now, seen)
            below = dict(under)
            # one feed or no ratio: a gold close of one broker over a silver close of another is not a market fact
            mixed = bool(points and under and meta.get("candle_source") != umeta.get("candle_source"))
            both = [] if mixed else [(d, round(v / below[d], 6)) for d, v in points if d in below and below[d] > 0]
            meta["mixed_feeds"] = mixed
            meta.update(over_source=umeta.get("candle_source"),
                        one_sided_days=len(points) + len(under) - 2 * len(both),
                        other_source_bars=meta.get("other_source_bars", 0) + umeta.get("other_source_bars", 0),
                        bad_closes=meta.get("bad_closes", 0) + umeta.get("bad_closes", 0),
                        forming_bars=max(meta.get("forming_bars", 0), umeta.get("forming_bars", 0)))
            return both, meta
    else:
        series = ind["series"]
        points, meta = _stored(db, series[0], since, seen), {}
        if calc == "diff":
            second = dict(_stored(db, series[1], since, seen))
            return [(d, round(v - second[d], 6)) for d, v in points if d in second], meta
    if calc in ("return_vol", "change_vol"):
        vals, vmeta = _rolling_vol(points, calc)
        return vals, {**meta, **vmeta}
    return points, meta


def _values(db: Session, ind: dict, since: date, now: datetime, seen: dict | None = None) -> tuple[list[tuple[date, float]], dict]:
    """The indicator's own series, oldest first, and what the reader must be told about it — built once per
    fingerprint of its inputs (the data cache above), read from the cache otherwise."""
    seen = {} if seen is None else seen
    fp = _inputs_fp(db, ind, since, now, seen)
    vals, meta = _memo("values:" + ind["key"], fp, lambda: _build_values(db, ind, since, now, seen))
    return vals, dict(meta)     # the caller publishes `meta` as `detail`: it gets its own copy, never the cached one


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def percentile(value: float, history: list[float], side: str = "high") -> float:
    """0–100: the share of `history` strictly below `value` (side high), or
    strictly nearer the history's median than `value` is (side both)."""
    if not history:
        raise ValueError("no history to rank against")
    if side == "both":
        mid = _median(history)
        value, history = abs(value - mid), [abs(h - mid) for h in history]
    return round(100.0 * sum(1 for h in history if h < value) / len(history), 1)


def word_for(pct: float) -> str:
    return CRITICAL if pct >= CRITICAL_PCT else ELEVATED if pct >= ELEVATED_PCT else NORMAL


def _health(db: Session) -> dict:
    """Per series: last OK / last error, from this module's pull and — for
    a series the macro registry pulls — from that pull's record."""
    from app.models.platform import SystemSetting
    from app.services import macro_sources as M

    out: dict = {}
    for key in (M.HEALTH_KEY, HEALTH_KEY):
        row = db.query(SystemSetting).filter_by(key=key).first()
        if row and row.value:
            try:
                out.update(json.loads(row.value))
            except ValueError:
                pass
    return out


FRESH, AGING = "FRESH", "AGING"
FRESH_AGE_DAYS = 1          # FRESH = dated today or yesterday; AGING = older, still inside the reading's own limit


def _indicator(db: Session, ind: dict, now: datetime, health: dict, seen: dict | None = None) -> dict:
    out = {"key": ind["key"], "name": ind["name"], "state": NO_SOURCE, "word": None,
           "source": None, "series": ind.get("series"), "why": ind.get("why", ""),
           "value": None, "unit": ind.get("unit"), "as_of": None, "age_days": None,
           "fresh_days": ind.get("fresh_days"), "pct": None, "n": 0, "history_from": None,
           "side": ind.get("side"), "calc": ind.get("calc"), "means": ind.get("means", ""),
           "fetch": None, "added": False, "detail": None,
           # 5.270 (appended, nothing above renamed)
           "freshness": None, "descriptive": bool(ind.get("descriptive")),
           "assets": list(ind["assets"]) if ind.get("assets") else None}
    out["added"] = bool(ind.get("added"))
    if not ind.get("series") and not ind.get("candles"):
        return out
    vals, meta = _values(db, ind, now.date() - timedelta(days=366 * HISTORY_YEARS), now, seen)
    out["detail"] = meta
    if ind.get("candles"):
        names = ind["candles"] + (f" over {ind['over']}" if ind.get("over") else "")
        srcs = " / ".join(x for x in (meta.get("candle_source"), meta.get("over_source")) if x)
        out["source"] = f"candle table: {names} 1d, closed bars" + (f" ({srcs})" if srcs else "")
        if not vals:
            out.update(state=NO_DATA, why=(
                f"{ind['candles']} and {ind['over']} come from different feeds ({srcs}): no ratio is made across feeds"
                if meta.get("mixed_feeds") else
                f"no day holds a closed daily bar of both {ind['candles']} and {ind['over']}: no reading"
                if ind.get("over") else
                f"fewer than {VOL_WINDOW + 1} closed daily bars of {ind['candles']} are stored: no reading"))
            return out
    else:
        out["source"] = "FRED: " + (" minus ".join(ind["series"]) if ind.get("calc") == "diff" else ind["series"][0])
        out["fetch"] = {s: {"ok_at": (health.get(s) or {}).get("ok_at"), "error": (health.get(s) or {}).get("error", "")}
                        for s in ind["series"]}
        if not vals:
            errs = "; ".join(f"{s}: {f['error']}" for s, f in out["fetch"].items() if f["error"])
            out.update(state=NO_DATA, why=("no observation is stored yet" + (f" — last fetch: {errs}" if errs else
                                           " — the first pull has not stored this series")))
            return out
    newest_d, newest_v = vals[-1]
    earlier = [v for _, v in vals[:-1]]
    age = (now.date() - newest_d).days
    limit = int(ind["fresh_days"])
    out.update(value=newest_v, as_of=newest_d.isoformat(), age_days=age, n=len(earlier),
               history_from=vals[0][0].isoformat(),
               freshness=FRESH if age <= FRESH_AGE_DAYS else AGING if age <= limit else STALE)
    if age > limit:
        out.update(state=STALE, why=(f"the newest observation is {age} days old (limit {ind['fresh_days']}): "
                                     "a stale reading gives no word"))
        return out
    if meta.get("gap_in_window"):
        out.update(state=GAP_IN_WINDOW, why=(f"the newest {VOL_WINDOW}-day window has a hole of {meta['gap_in_window']} "
                                             "days in its daily series: a volatility across a hole gives no word"))
        return out
    if meta.get("double_days_in_window"):
        out.update(state=GAP_IN_WINDOW, why=(f"the newest {VOL_WINDOW}-day window holds {meta['double_days_in_window']} "
                                             "date(s) with two bars — two series under one name: no word"))
        return out
    if len(earlier) < MIN_N:
        out.update(state=NOT_ENOUGH_HISTORY,
                   why=f"{len(earlier)} earlier observations stored; {MIN_N} are needed to rank against")
        return out
    pct = percentile(newest_v, earlier, ind.get("side", "high"))
    if out["descriptive"]:
        out.update(state=DESCRIPTIVE, pct=pct, word=None,
                   why="descriptive: ranked against its own history, gives no word and stands behind none")
        return out
    out.update(state=MEASURED, pct=pct, word=word_for(pct), why="")
    return out


def _classify(inds: list[dict]) -> dict:
    """The word a set of CLASSIFYING indicators gives, and exactly what stands behind it. One rule for a module
    and for an asset: the worst word among the MEASURED ones; UNKNOWN when none is measured."""
    measured = [i for i in inds if i["state"] == MEASURED]
    if measured:
        worst = max(measured, key=lambda i: (_RANK[i["word"]], i["pct"]))
        word, driver = worst["word"], worst["key"]
        as_of = min(i["as_of"] for i in measured)
    else:
        word, driver, as_of = UNKNOWN, None, None
    cover = f"{len(measured)} of {len(inds)} indicators measured"
    fresh = sum(1 for i in measured if i["freshness"] == FRESH)
    return {"word": word, "text": TEXT[word], "display": f"{word} ({cover})", "driver": driver,
            "measured": len(measured), "indicators_total": len(inds), "coverage": cover, "as_of": as_of,
            # 5.270 (appended)
            "measured_keys": [i["key"] for i in measured],
            "missing_keys": [i["key"] for i in inds if i["state"] != MEASURED],
            "completeness": {"measured": len(measured), "of": len(inds),
                             "pct": round(100.0 * len(measured) / len(inds), 1) if inds else 0.0,
                             "fresh": fresh, "aging": len(measured) - fresh,
                             "oldest_age_days": max((i["age_days"] for i in measured), default=None)}}


def _module(key: str, inds: list[dict]) -> dict:
    """A module's word comes from its CLASSIFYING indicators (every one that is not `descriptive`). Where some
    of them are about named assets (`assets`), `by_asset` holds each named asset's own word — the module's
    shared indicators plus that asset's own, never another asset's — and `shared` the word of every other name
    of the module."""
    judged = [i for i in inds if not i["descriptive"]]
    blind = [{"key": i["key"], "state": i["state"], "why": i["why"]} for i in judged if i["state"] != MEASURED]
    named: list[str] = []
    for i in judged:
        for a in i["assets"] or []:
            if a not in named:
                named.append(a)
    by_asset = shared = None
    if named:
        common = [i for i in judged if not i["assets"]]
        by_asset = {a: {**_classify([i for i in judged if not i["assets"] or a in i["assets"]]), "basis": "own"}
                    for a in named}
        shared = {**_classify(common), "basis": "shared"}
    return {"module": key, "label": MODULES[key]["label"], **_classify(judged),
            "blind": blind, "indicators": inds,
            "descriptive": [i["key"] for i in inds if i["descriptive"]],
            "by_asset": by_asset, "shared": shared}


def compute(db: Session, now: datetime | None = None) -> dict:
    """Every module's word, from the store as it is now."""
    now = now or datetime.now(timezone.utc)
    health = _health(db)
    seen: dict = {}     # this compute's probes: a table two indicators read is asked once
    modules = [_module(key, [_indicator(db, ind, now, health, seen) for ind in MODULES[key]["indicators"]])
               for key in ORDER]
    total = sum(m["indicators_total"] for m in modules)
    measured = sum(m["measured"] for m in modules)
    return {"modules": modules, "measured": measured, "indicators_total": total,
            "coverage": f"{measured} of {total} indicators measured",
            "descriptive_total": sum(len(m["descriptive"]) for m in modules)}


_cache: dict = {"at": 0.0, "body": None, "computed_at": None}


def _cached(db: Session) -> tuple[dict, datetime]:
    """`compute` at most once per CACHE_S in a worker (never under pytest,
    where each test must see the rows it just wrote)."""
    from app.services.snapshots import _under_pytest

    t = time.monotonic()
    if _cache["body"] is None or t - _cache["at"] >= CACHE_S or _under_pytest():
        at = datetime.now(timezone.utc)
        _cache.update(body=compute(db, at), at=t, computed_at=at)
    return _cache["body"], _cache["computed_at"]


def answer(db: Session, symbols: list[str] | None = None, now: datetime | None = None) -> dict:
    """The route's body: the six modules, and — for `symbols` — the word
    each asked name reads, name by name."""
    from app.routers.webhooks import canonical_symbol

    if now is not None:
        body, computed_at = compute(db, now), now
    else:
        body, computed_at = _cached(db)
    by_key = {m["module"]: m for m in body["modules"]}
    assets = None
    if symbols:
        assets = []
        for raw in symbols:
            asked = raw.upper()
            stored_as = canonical_symbol(asked)
            key = module_of(stored_as)
            m = by_key.get(key) if key else None
            # 5.270, asset-own-v1: where the module has readings about named assets, this name reads the
            # module's shared indicators plus ITS OWN — silver never reads gold's volatility, nor gold silver's.
            c = m
            if m and m["by_asset"] is not None:
                c = m["by_asset"].get(stored_as) or m["shared"]
            assets.append({
                "asked": asked, "stored_as": stored_as, "module": key,
                "word": c["word"] if c else UNKNOWN,
                "text": c["text"] if c else TEXT[UNKNOWN],
                "display": c["display"] if c else f"{UNKNOWN} (no stress module is mapped to this name)",
                "coverage": c["coverage"] if c else None,
                "driver": c["driver"] if c else None,
                "as_of": c["as_of"] if c else None,
                "why": "" if m else "no stress module is mapped to this name — UNKNOWN, never Normal",
                # 5.270 (appended)
                "basis": (c.get("basis") or "module") if c else None,
                "measured_keys": c["measured_keys"] if c else [],
                "missing_keys": c["missing_keys"] if c else [],
                "completeness": c["completeness"] if c else None,
            })
    return {
        "rule": RULE, "word_rule": WORD_RULE, "asset_rule": ASSET_RULE,
        "words": dict(TEXT),
        "thresholds": {"elevated_pct": ELEVATED_PCT, "critical_pct": CRITICAL_PCT, "min_n": MIN_N,
                       "history_years": HISTORY_YEARS},
        "means": ("each measured indicator's newest observation is ranked against its own stored history "
                  "(`pct`, with `n` and `history_from`); a module's word is the worst word among its MEASURED "
                  "indicators. UNKNOWN = nothing measured, and is never Normal. `coverage` says how many of a "
                  "module's indicators stand behind its word — print it beside the word. The word is the worst of "
                  "the measured readings, so a module standing on three says ELEVATED more often than one standing "
                  "on one. An indicator with `added: true` is the platform's own reading from stored prices, not "
                  "one of the proposed indicators. The data is DAILY and one to eight days old (`as_of`): this is "
                  "not an intraday alarm. 5.270: `freshness` on a reading = FRESH (dated today or yesterday), AGING "
                  "(older, still inside its own limit `fresh_days`) or STALE (beyond it: no word). An indicator with "
                  "`assets` is about those names only: in `assets`, GOLD reads the Metals module's shared indicators "
                  "plus gold's own, SILVER the shared ones plus silver's own, and any other metal the shared ones "
                  "alone (`basis`). An indicator with `descriptive: true` is ranked and shown but gives no word and "
                  "is counted in no coverage. `completeness` = how many of the indicators behind a word are "
                  "measured, and how many of those are FRESH — it measures coverage, not whether the word is right."),
        "authority": ("DISPLAY ONLY. A description of where today sits in the record — not a forecast, not a "
                      "signal, not a gate. No outcome has been measured against these words; no bot may read "
                      "them for a trade without evidence and Shyam's yes."),
        "computed_at": computed_at.isoformat(), "cache_s": CACHE_S,
        **body,
        "assets": assets,
    }


# ── THE PULL (its own thread, like macro_sources.maybe_pull) ────────────

def pull(db: Session, now: datetime | None = None, get=None, sleep=None) -> dict:
    """Fetch and store this module's own series; one receipt row naming
    each series' state."""
    from app.models.platform import SystemSetting, WebhookLog
    from app.services import macro_sources as M

    now = now or datetime.now(timezone.utc)
    row = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
    try:
        health = json.loads(row.value) if row and row.value else {}
    except ValueError:
        health = {}
    results: dict[str, dict] = {}
    for sid in own_series():
        prev = M.newest_period(db, sid)
        since = prev - timedelta(days=REREAD_DAYS) if prev is not None else None
        rows, state, note = M.fetch_series(sid, get=get, since=since, sleep=sleep)
        rec = {"state": state, "note": note}
        if state == "OK":
            rec.update(M.store_series(db, sid, rows, now, keep_years=HISTORY_YEARS, source="FRED"))
            health[sid] = {"ok_at": now.isoformat(), "source": "FRED", "error": ""}
        else:
            health[sid] = {**health.get(sid, {}), "error": f"{state}: {note}"[:200], "failed_at": now.isoformat()}
        results[sid] = rec
    if row is None:
        row = SystemSetting(key=HEALTH_KEY)
        db.add(row)
    row.value = json.dumps(health)[:60000]
    ok = sum(1 for r in results.values() if r["state"] == "OK")
    receipt = {"rule": RULE, "series": len(results), "ok": ok,
               "failed": {k: f"{v['state']}: {v['note']}"[:160] for k, v in results.items() if v["state"] != "OK"},
               "new": sum(v.get("new", 0) for v in results.values()),
               "revised": sum(v.get("revised", 0) for v in results.values())}
    db.add(WebhookLog(source="app", endpoint=RECEIPT_ENDPOINT, payload=receipt,
                      status_code=200 if ok == len(results) else 503))
    db.commit()
    log.info("stress monitor pulled: %s/%s ok, %s new, %s revised", ok, len(results), receipt["new"],
             receipt["revised"])
    return {"results": results, "receipt": receipt}


_lock = threading.Lock()
_state = {"last_started": None, "last_result": None, "running": False}


def _run_in_thread():
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _state["last_result"] = pull(db)
    except Exception:                              # noqa: BLE001
        log.exception("stress monitor pull failed")
    finally:
        db.close()
        with _lock:
            _state["running"] = False


def maybe_pull(now: datetime | None = None, run: bool = True) -> str:
    from app.config import get_settings

    if not getattr(get_settings(), "stress_pull_in_app", True):
        return "disabled"
    now = now or datetime.now(timezone.utc)
    with _lock:
        if _state["running"]:
            return "running"
        last = _state["last_started"]
        rc = (_state.get("last_result") or {}).get("receipt") or {}
        every = (timedelta(minutes=RETRY_MIN) if last is not None and rc.get("ok", 0) < rc.get("series", 1)
                 else timedelta(hours=PULL_EVERY_H))
        if last is not None and now - last < every:
            return "skipped"
        _state["last_started"] = now
        _state["running"] = True
    if run:
        threading.Thread(target=_run_in_thread, name="stress-pull", daemon=True).start()
    else:
        with _lock:
            _state["running"] = False
    return "started"
