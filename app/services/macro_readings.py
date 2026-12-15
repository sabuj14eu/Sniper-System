"""🌐 MACRO READINGS — what stands behind the three macro symbols, said in full (5.271, `macro-readings-v1`).

WHY THIS EXISTS. On 9 Dec 2026, the day of the Fed's decision, the Terminal's "News · macro" card read
`DXY neutral · LIVE`, `US10Y UNKNOWN · STALE`, and had no line for VIX. Read on the box and answered by the bot
window the same hour: the macro part of that card was DXY alone. US10Y's bias is Pine's daily read of the yield
and its clock is the last Pine SMART_SCALP (7 Dec 22:00:09 UTC) — no Pine alert had arrived since 8 Dec. VIX
was never sent. And DXY's bias is computed from a dated broker contract by a sender that checks no candle age.

WHAT IT IS. A DESCRIPTION, display only. Per macro symbol (`scanner.MACRO_SYMBOLS`):
  bias      the stored bias row through the Freshness Law's own gate (`scanner.bias_freshness`): LIVE with its
            trend; STALE with NO trend (a stale trend is invalid, not neutral); NEVER_POSTED; or NO_ROW — a
            missing row is said aloud, never shown as nothing.
  official  the official daily series the platform already stores for the Stress Monitor (FRED `DGS10` for the
            ten-year yield, `VIXCLS` for the VIX close): the newest observation, the one before it, the
            difference, its date and its age. A daily close published the next business day — NOT a live quote.
            No trend is derived from it: a direction would be a new rule, and a rule needs evidence first.
  own_bars  the platform's own newest CLOSED 15-minute bar of that name, aged on the market clock with the
            scanner's own limit (`STALE_BARS`).
  note_price  (US10Y only, 5.281) the 10-year NOTE's own newest closed bar, stored under its own name
            `UST10Y`. A PRICE: it moves opposite to the yield and is never converted into one, and it is NOT a
            witness of the bias (the bias is Pine's read of the yield; no rule here ties the two).
  witness   only where the bias is LIVE and bars exist: AGREE when the bars are live too, DISAGREE when the
            stamp is fresh while the bars stopped. NOT an independent second source of the trend — it tests
            exactly one failure: a stamp that stays fresh over candles that ended.

WHAT IT IS NOT. It is not in the decision snapshot (whose `macro` is journaled as evidence and is untouched),
no engine, lane, desk, gate, grade or sender reads it, and it moves no threshold: every limit here is another
module's own constant: imported, or (the Stress Monitor's) written here and held equal by a test.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

RULE = "macro-readings-v1"
AUTHORITY = ("display only — a description of what is stored; never a gate, a grade, a vote or a signal, "
             "and no trend is derived from an official daily series")
OWN_TF = "15m"
LIVE, STALE, NO_ROW, NEVER = "LIVE", "STALE", "NO_ROW", "NEVER_POSTED"
MEASURED, NO_DATA, NONE = "MEASURED", "NO_DATA", "NONE"
AGREE, DISAGREE, NOT_COMPARED = "AGREE", "DISAGREE", "NOT_COMPARED"

# the official daily series the Stress Monitor already stores; DXY has none (FRED's dollar indexes are
# trade-weighted baskets, a different instrument, so none is passed off as DXY)
OFFICIAL = {
    "US10Y": {"series": "DGS10", "unit": "percent", "limit_days": 7,
              "name": "10-year Treasury yield, constant maturity, daily (FRED DGS10)"},
    "VIX": {"series": "VIXCLS", "unit": "index points", "limit_days": 7, "name": "VIX, daily close (FRED VIXCLS)"},
}
FRESH, AGING = "FRESH", "AGING"
FRESH_AGE_DAYS = 1          # FRESH = dated today or yesterday; AGING = older, inside the limit (the Stress Monitor's words)
MEANING = "an official daily close, published the next business day: not a live quote, and no trend is derived from it"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def limit_days(series: str) -> int | None:
    """The age limit of an official series, in days: the Stress Monitor's own limit for the reading built on
    the same series. The Stress Monitor may be named only by its read route and the sweeper (its own tests
    guard that), so the numbers are written here and a test holds them equal to the Stress Monitor's."""
    return next((spec["limit_days"] for spec in OFFICIAL.values() if spec["series"] == series), None)


def _bias(db: Session, symbol: str, now: datetime) -> dict:
    from app.models.trading import MarketBias
    from app.routers.webhooks import NEVER_POSTED
    from app.services.market_time import aware, market_reference_time
    from app.services.scanner import BIAS_MAX_AGE_H

    out = {"state": NO_ROW, "trend": None, "stamp": None, "age_h": None, "limit_h": BIAS_MAX_AGE_H,
           "why": f"no bias row is stored for {symbol}", "clock": "the sender's own as_of, on the market clock"}
    row = db.query(MarketBias).filter(MarketBias.symbol == symbol).first()
    if row is None:
        return out
    stamp = aware(row.updated_at) if row.updated_at else None
    out["stamp"] = stamp
    if stamp is None or stamp <= NEVER_POSTED + timedelta(days=1):
        out.update(state=NEVER, stamp=None, why="a row exists but it never carried a bias (a spread-only post)")
        return out
    # the Freshness Law's gate, `scanner.bias_freshness`, word for word — with the clock passed in, so that a
    # reading "as of" a given moment is judged at that moment (a test pins the two to the same answer)
    age_s = (market_reference_time(symbol, now) - stamp).total_seconds()
    out["age_h"] = round(age_s / 3600, 1)
    if age_s > BIAS_MAX_AGE_H * 3600:
        out.update(state=STALE, why=(f"the stamp is {out['age_h']} h old on the market clock, past the "
                                     f"{BIAS_MAX_AGE_H} h limit: the trend is INVALID and not shown"))
    else:
        out.update(state=LIVE, trend=row.trend, why="")
    return out


def _official(db: Session, symbol: str, now: datetime) -> dict | None:
    from app.models.trading import MacroObservation as O
    spec = OFFICIAL.get(symbol)
    if spec is None:
        return None
    limit = limit_days(spec["series"])
    out = {"series": spec["series"], "name": spec["name"], "unit": spec["unit"], "source": "FRED",
           "state": NO_DATA, "value": None, "as_of": None, "previous": None, "previous_as_of": None,
           "change": None, "age_days": None, "limit_days": limit, "freshness": None, "meaning": MEANING,
           "why": "no observation of this series is stored"}
    rows = (db.query(O.period, O.value).filter(O.series == spec["series"])
            .order_by(O.period.desc(), O.first_seen_at.desc(), O.id.desc()).limit(40).all())
    latest: dict = {}
    for period, value in rows:                       # newest-seen value per period: the first one met wins
        latest.setdefault(period, float(value))
    days = sorted(latest, reverse=True)
    if not days:
        return out
    age = (now.date() - days[0]).days
    out.update(value=latest[days[0]], as_of=days[0].isoformat(), age_days=age, why="")
    if len(days) > 1:
        out.update(previous=latest[days[1]], previous_as_of=days[1].isoformat(),
                   change=round(latest[days[0]] - latest[days[1]], 6))
    if limit is None or age > limit:
        out.update(state=STALE, freshness=STALE,
                   why=(f"the newest observation is {age} days old" + (f" (limit {limit})" if limit is not None else
                        " and no limit is defined for this series") + ": shown with its date, not as a current level"))
    else:
        out.update(state=MEASURED, freshness=FRESH if age <= FRESH_AGE_DAYS else AGING)
    return out


def _own_bars(db: Session, symbol: str, now: datetime) -> dict:
    from app.models.trading import Candle
    from app.services.market_time import TF_MINUTES, aware, market_reference_time
    from app.services.scanner import STALE_BARS

    width = TF_MINUTES[OWN_TF]
    limit = width * STALE_BARS
    out = {"tf": OWN_TF, "state": NONE, "newest_bar": None, "age_min": None, "limit_min": limit, "source": None,
           "why": f"the platform holds no closed {OWN_TF} bar of {symbol}"}
    bar = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == OWN_TF,
                                   Candle.ts <= now - timedelta(minutes=width))
           .order_by(Candle.ts.desc()).first())
    if bar is None:
        return out
    ts = aware(bar.ts)
    # 5.281 — a bar is the named instrument or it is not shown as it (series-identity-v1). The 15m bars stored
    # under US10Y are the T-note's PRICE of before 27 Aug 2026; the yield has no intraday bars.
    from app.services.series_identity import PRICE, RULE as IDENTITY_RULE, YIELD, bar_kind
    kind = bar_kind(symbol, bar.close, bar.source)
    if kind not in (YIELD, PRICE):
        out["why"] = (f"the newest closed {OWN_TF} bar stored under {symbol} ({ts:%d %b %Y %H:%M} UTC) is "
                      f"{kind.lower().replace('_', '-')}, not {symbol} itself: excluded, never converted ({IDENTITY_RULE})")
        return out
    age = int((market_reference_time(symbol, now) - ts).total_seconds() // 60)
    out.update(newest_bar=ts, age_min=age, source=bar.source or None, why="",
               state=LIVE if age <= limit else STALE)
    if out["state"] == STALE:
        out["why"] = f"the newest closed bar opened {age} min ago on the market clock (limit {limit})"
    return out


def _witness(symbol: str, bias: dict, bars: dict) -> dict:
    if bias["state"] != LIVE:
        return {"word": NOT_COMPARED, "why": "there is no live bias stamp to test"}
    if bars["state"] == NONE:
        return {"word": NOT_COMPARED, "why": f"the platform holds no bars of {symbol} to test the stamp against"}
    if bars["state"] == LIVE:
        return {"word": AGREE, "why": "the bias stamp is fresh and the platform's own bars are arriving"}
    return {"word": DISAGREE,
            "why": (f"the bias stamp is fresh while the platform's own {symbol} bars stopped {bars['age_min']} min ago: "
                    "a stamp is not proof that the candles behind it are still arriving — do not lean on this trend")}


def macro_readings(db: Session, now: datetime | None = None) -> dict:
    from app.services.market_time import aware
    from app.services.scanner import MACRO_SYMBOLS
    from app.services.series_identity import NOTE_PRICE_MEANING, NOTE_PRICE_SYMBOLS

    now = aware(now) if now else _utcnow()
    rows = []
    for symbol in sorted(MACRO_SYMBOLS):
        bias, bars = _bias(db, symbol, now), _own_bars(db, symbol, now)
        rows.append({"symbol": symbol, "bias": bias, "official": _official(db, symbol, now),
                     "own_bars": bars, "witness": _witness(symbol, bias, bars)})
        if symbol in NOTE_PRICE_SYMBOLS:            # 5.281, a NEW key: the note's own bars, under the note's own name
            note = NOTE_PRICE_SYMBOLS[symbol]
            rows[-1]["note_price"] = {"symbol": note, "meaning": NOTE_PRICE_MEANING, "bars": _own_bars(db, note, now)}
    return {"rule": RULE, "as_of": now, "authority": AUTHORITY, "rows": rows,
            "bias_live": sum(1 for r in rows if r["bias"]["state"] == LIVE), "bias_of": len(rows)}
