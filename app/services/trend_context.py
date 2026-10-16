"""📏 TREND CONTEXT — EMA200 + multi-timeframe trend, MEASUREMENT ONLY
(v4.38, built to the two-sides spec of 2026-08-20).

WHAT THIS IS. For each timeframe it answers three descriptive questions
from our own stored CLOSED candles: where is EMA200, how far is price
from it (%), and is the EMA rising, flat or falling. That is the whole
job. The output is context a person (or a later evidence table) can
read — it never approves, rejects, gates, freezes or flips anything,
and no engine module is allowed to import this file (a test enforces
it). EVIDENCE AUTHORITY applies before any of this may ever influence
a decision: two independent populations, n over the floor.

THE INSUFFICIENT-HISTORY LAW (bot box catch, 2026-08-20). EMA200 needs
200 closed bars PER TIMEFRAME. The macro legs this context matters most
for — DXY, US10Y, the young crypto/FX feeds — have ~100 bars per tf
until the reporter backfill runs. An EMA200 computed from 100 bars is a
DIFFERENT NUMBER wearing the same label, and it would quietly poison
the alignment leg it is being built for. So under 200 bars the state is
UNKNOWN with "insufficient history (n/200 bars)" and NOTHING is
computed. The floor never lowers (Quant Lab law parity).

FRESHNESS LAW. A trend read from bars that stopped arriving is not a
current trend. When the newest closed bar is older than 3× the
timeframe the state is STALE: the numbers are still shown with their
age, but the trend label collapses to UNKNOWN so no consumer can read
a stale slope as a live one.

ONE WORD, TWO CAUSES (v5.16). Both of the laws above end at the same
word, and that word was doing two jobs. "15m EMA200 65.136 · flat ·
UNKNOWN STALE" says the EMA200 is missing (the insufficient-history
law) while printing the EMA200 (65.136), because here UNKNOWN meant the
other thing — a real number whose LABEL is withheld. `label_state`
splits them: NO_DATA (no EMA200 exists) versus WITHHELD (one exists and
is deliberately not published) versus TREND. `label` itself is
unchanged — append-only, every existing consumer reads what it always
did.

READ-ONLY, structurally: this module SELECTs and returns dicts. It
writes nothing, imports no engine, and is imported only by routers.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from datetime import timedelta

from app.models.trading import Candle
from app.models.user import utcnow
from app.services.market_time import aware, closed_only, trades_weekend


def _market_age_s(symbol: str, bar_ts, now) -> int:
    """Age on the MARKET clock (v4.60). A 1d bar whose newest close was
    Friday reads 84 wall-hours old on Monday morning — but 48 of those
    hours the market was CLOSED and could not have printed a bar, so a
    weekend must not age a non-24/7 symbol into a false STALE. Weekend
    (Sat/Sun) seconds inside the interval are excluded; crypto ages on
    the wall clock, because its market never closed. A FALSE stale is
    as corrosive as a hidden one: it teaches the reader to ignore the
    label that matters."""
    age = (now - bar_ts).total_seconds()
    if trades_weekend(symbol):
        return int(age)
    weekend, cur = 0.0, bar_ts
    while cur < now:
        nxt = min(now, (cur + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0))
        if cur.weekday() >= 5:                   # Sat=5, Sun=6
            weekend += (nxt - cur).total_seconds()
        cur = nxt
    return int(age - weekend)

RULE = "trend-ctx-v1"
EMA_PERIOD = 200          # the floor; never lowered, never seeded short
SLOPE_LOOKBACK = 5        # closed bars between the two EMA readings
SLOPE_FLAT_PCT = 0.05     # |ΔEMA| under this % of price reads as flat
# Fetch depth: extra bars beyond the seed converge the EMA toward its
# true value (a 200-bar-exact EMA equals the SMA). More is better; the
# floor is still the floor.
FETCH_BARS = EMA_PERIOD * 3 + SLOPE_LOOKBACK
CONTEXT_TFS = ("15m", "1h", "4h", "1d")
_TF_MINUTES = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def _ema_series(closes: list[float], period: int) -> list[float]:
    """Standard EMA: SMA seed over the first `period` values, then the
    recursion. Returns one reading per bar from the seed bar onward."""
    seed = sum(closes[:period]) / period
    k = 2.0 / (period + 1.0)
    out = [seed]
    for value in closes[period:]:
        out.append(value * k + out[-1] * (1.0 - k))
    return out


def ema200_context(db: Session, symbol: str, tf: str) -> dict:
    """One timeframe's context. Every key exists in every state so the
    template can `.get()` without branching on shape."""
    base = {"tf": tf, "state": "UNKNOWN", "reason": "", "bars": 0,
            "ema200": None, "price": None, "dist_pct": None,
            "slope": "unknown", "label": "UNKNOWN",
            # v5.16 — WHY the label is UNKNOWN, as a fact rather than a
            # word the reader has to disambiguate. `label` keeps its
            # existing values (append-only: context_counts and every
            # other consumer read it unchanged); `label_state` says
            # which of the three causes produced it:
            #   TREND     — a real trend label (UP/DOWN/MIXED)
            #   NO_DATA   — no EMA200 exists (under 200 closed bars)
            #   WITHHELD  — an EMA200 exists but the bars are stale, so
            #               the label is deliberately not published
            # Shyam read "flat · UNKNOWN STALE" beside a printed EMA200
            # of 65.136 and could not tell which. Two facts, two fields.
            "label_state": "NO_DATA", "label_reason": "", "age_s": None,
            # v5.25 — the closed bar this reading was measured through,
            # so a structure read and an EMA read can prove they came
            # from the same closed-bar snapshot.
            "bar_ts": None}
    if tf not in _TF_MINUTES:
        return {**base, "label_reason": f"no context timeframe named {tf!r}",
                "reason": f"no context timeframe named {tf!r}"}

    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(FETCH_BARS + 2).all())
    rows = closed_only(list(reversed(rows)), tf)
    # v5.157 — ONE NAME, ONE INSTRUMENT (series-identity-v1). US10Y's 1d
    # series held ~250 T-note PRICE bars (~108) and then the Treasury's
    # par YIELD bars (~5): the EMA200 over both read 83.233 and the label
    # said DOWN. Bars that are not the named instrument are excluded by
    # name before anything is computed; they are never converted.
    from app.services.series_identity import note_for as _id_note, split as _id_split

    _ident = _id_split(symbol, rows)
    rows = _ident["kept"]
    base["excluded_bars"] = _ident["excluded_n"]
    base["identity_note"] = _id_note(symbol, _ident["kinds"]) if _ident["excluded_n"] else ""
    n = len(rows)
    base["bars"] = n
    if n < EMA_PERIOD:
        _tail = (f" — {_ident['excluded_n']} bar(s) under this name are another instrument "
                 f"and were excluded ({base['identity_note']})" if _ident["excluded_n"] else "")
        return {**base, "label_state": "NO_DATA",
                "label_reason": f"no EMA200 exists yet — {n} of "
                                f"{EMA_PERIOD} closed bars stored" + _tail,
                "reason": f"insufficient history ({n}/{EMA_PERIOD} bars)" + _tail}

    closes = [float(r.close) for r in rows]
    base["bar_ts"] = aware(rows[-1].ts)
    series = _ema_series(closes, EMA_PERIOD)
    ema_now, price = series[-1], closes[-1]
    dist_pct = round((price - ema_now) / ema_now * 100.0, 2)

    slope = "unknown"
    if len(series) > SLOPE_LOOKBACK:
        delta_pct = (series[-1] - series[-1 - SLOPE_LOOKBACK]) / price * 100.0
        slope = ("flat" if abs(delta_pct) < SLOPE_FLAT_PCT
                 else "rising" if delta_pct > 0 else "falling")

    age_s = _market_age_s(symbol, aware(rows[-1].ts), utcnow())
    stale_after = max(3600, _TF_MINUTES[tf] * 60 * 3)
    if age_s > stale_after:
        # Values shown with their age; the LABEL is withheld — a stale
        # slope must never be consumed as a live trend.
        return {**base, "state": "STALE", "bars": n, "ema200": ema_now,
                "price": price, "dist_pct": dist_pct, "slope": slope,
                "label": "UNKNOWN", "label_state": "WITHHELD",
                "label_reason": f"the EMA200 and slope below are real and "
                                f"were computed from {n} closed bars — the "
                                f"TREND LABEL is withheld because those "
                                f"bars are stale, not because they are "
                                f"missing",
                "age_s": age_s,
                "reason": f"newest closed bar is {age_s // 3600}h old on "
                          f"the market clock — this described the market "
                          f"then, not now"}

    if slope == "unknown":
        label = "UNKNOWN"
    elif price > ema_now and slope == "rising":
        label = "UP"
    elif price < ema_now and slope == "falling":
        label = "DOWN"
    else:
        label = "MIXED"
    return {**base, "state": "OK", "bars": n, "ema200": ema_now,
            "price": price, "dist_pct": dist_pct, "slope": slope,
            "label": label,
            "label_state": "TREND" if label != "UNKNOWN" else "WITHHELD",
            "label_reason": ("" if label != "UNKNOWN" else
                             "slope could not be measured over "
                             f"{SLOPE_LOOKBACK} bars"),
            "age_s": age_s}


def mtf_context(db: Session, symbol: str) -> dict:
    """All context timeframes for one symbol, plus the sentence that
    travels with them everywhere they are shown."""
    return {"rule": RULE, "symbol": symbol,
            "authority": "CONTEXT ONLY — describes the market, never "
                         "approves, rejects or colours a signal",
            "tfs": [ema200_context(db, symbol, tf) for tf in CONTEXT_TFS]}


MACRO_LEGS = ("DXY", "US10Y")


def context_counts(db: Session, symbol: str) -> dict:
    """The arithmetic that replaces "confidence" (v4.39 sharpening, both
    sides): Low/Medium/High is a probability wearing an adjective, so no
    adjective is produced ANYWHERE — only counts a reader can check:
    how many timeframes have a known trend label, how many of those
    agree on a direction, and whether the macro legs are KNOWN or
    UNKNOWN. The counts render beside every outlook; the reader does
    the feeling."""
    tfs = [ema200_context(db, symbol, tf) for tf in CONTEXT_TFS]
    known = [t for t in tfs if t["label"] in ("UP", "DOWN", "MIXED")]
    dirs = [t["label"] for t in known if t["label"] in ("UP", "DOWN")]
    agree, agree_dir = 0, ""
    for d in ("UP", "DOWN"):
        if dirs.count(d) > agree:
            agree, agree_dir = dirs.count(d), d
    macro_known = [leg for leg in MACRO_LEGS
                   if ema200_context(db, leg, "1h")["state"] == "OK"]
    return {"rule": RULE,
            "tf_known": len(known), "tf_total": len(tfs),
            "tf_agree": agree, "tf_agree_dir": agree_dir,
            "macro_known": len(macro_known), "macro_total": len(MACRO_LEGS),
            "macro_known_legs": macro_known}
