"""🧭 EXTERNAL TECHNICAL VIEWS — somebody else's opinion, dated (v5.63).

KOG is the first. The module is named for the CLASS, not the publisher,
because a second one will arrive and `kog.py` would have to be renamed
on the day it did.

WHAT THIS IS. A record of a published technical view: when it was
written, which asset, which horizon it was written FOR, what bias it
stated, which levels it named. It is stored, dated and displayed.

WHAT IT IS NOT. A signal. Nothing here creates a BUY or a SELL, produces
an entry, a stop or a target, modifies the production plan, or reaches
the council, the planner, the risk engine or MT5. Those are enforced by
tests over the import graph, not promised in this docstring.

**ITS BIAS IS THE AUTHOR'S, NOT OURS.** `stated_bias` is rendered as
what the report said and is never fed to `bias_card`, never counted as
evidence, never summed with anything. This is the same rule that keeps
`geo_news`'s stated conventions out of CURRENT BIAS — applied to a human
author rather than a keyword table, and for the same reason: an opinion
that has never been scored against a filled trade is an opinion however
well written it is.

FRESHNESS IS JUDGED AGAINST THE REPORT'S OWN HORIZON, WHICH IS THE ONE
IDEA IN THIS FILE. A single 24-hour window would call a three-day-old
weekly view dead and a six-hour-old scalp alive, and both of those are
wrong. So the horizon the author wrote for decides:

    FRESH               inside its own working window
    AGING               past that window, still inside its horizon
    STALE_FOR_INTRADAY  too old to trade intraday, kept as context
    STRUCTURAL          an old view on a long horizon — still the view
    EXPIRED             past any use, including as context

**STALE_FOR_INTRADAY IS NOT EXPIRED**, and that distinction is the
reason this file exists rather than a single `age_h > 24` check. A
two-day-old 4H call is not worthless; it is worthless *for an intraday
entry*, and saying which is the difference between information and a
binary nobody trusts.

NO EXTRAPOLATION. A report about gold is a report about gold. `for_symbol`
matches the symbol the report names and widens to nothing.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import ExternalReport
from app.services.market_time import aware

RULE = "external-view-v1"
AUTHORITY = ("an external author's published technical view — recorded with "
             "its date and horizon, never measured on this system's data, "
             "and never a signal. No engine reads it; it gates nothing")

BULLISH, BEARISH, NEUTRAL, UNKNOWN = "BULLISH", "BEARISH", "NEUTRAL", "UNKNOWN"
BIASES = (BULLISH, BEARISH, NEUTRAL, UNKNOWN)

FRESH, AGING = "FRESH", "AGING"
STALE_FOR_INTRADAY, STRUCTURAL, EXPIRED = "STALE_FOR_INTRADAY", "STRUCTURAL", "EXPIRED"
FRESHNESS_STATES = (FRESH, AGING, STALE_FOR_INTRADAY, STRUCTURAL, EXPIRED)

# ── THE HORIZON TABLE ──────────────────────────────────────────────────
# Per horizon: how long the view is FRESH, how long it remains AGING, and
# how long it keeps any use at all. Hours. It is DATA at the top of the
# file, like every other rule table in this codebase — adding a horizon
# is an edit here and a test, never a change to the classifier.
#
# `intraday` marks the horizons a day-trader would act on. Only those can
# reach STALE_FOR_INTRADAY; a weekly view was never an intraday view, so
# calling it "stale for intraday" would be answering a question nobody
# asked of it.
HORIZONS: dict[str, dict] = {
    "SCALP":   {"fresh_h": 2,    "aging_h": 6,     "useful_h": 12,    "intraday": True},
    "1H":      {"fresh_h": 4,    "aging_h": 12,    "useful_h": 24,    "intraday": True},
    "4H":      {"fresh_h": 12,   "aging_h": 24,    "useful_h": 96,    "intraday": True},
    "INTRADAY": {"fresh_h": 8,   "aging_h": 16,    "useful_h": 24,    "intraday": True},
    "DAILY":   {"fresh_h": 24,   "aging_h": 72,    "useful_h": 240,   "intraday": False},
    "WEEKLY":  {"fresh_h": 72,   "aging_h": 168,   "useful_h": 720,   "intraday": False},
    "MONTHLY": {"fresh_h": 168,  "aging_h": 720,   "useful_h": 2160,  "intraday": False},
    "SWING":   {"fresh_h": 48,   "aging_h": 168,   "useful_h": 504,   "intraday": False},
}

# A report whose horizon the ingest could not read. It is NOT silently
# treated as intraday or as structural: both would be a guess, and the
# guess decides whether it is shown or hidden.
UNKNOWN_HORIZON_NOTE = (
    "the report's horizon is not recorded, so its freshness cannot be judged "
    "— a view is only fresh or stale RELATIVE to what it was written for")


def normalise_horizon(raw: str) -> str:
    """Map what a publisher writes to a horizon this table knows."""
    text = (raw or "").strip().upper().replace(" ", "")
    aliases = {
        "M1": "SCALP", "M5": "SCALP", "M15": "SCALP", "5M": "SCALP",
        "15M": "SCALP", "30M": "SCALP", "M30": "SCALP",
        "H1": "1H", "60M": "1H",
        "H4": "4H", "240M": "4H",
        "D1": "DAILY", "D": "DAILY", "DAY": "DAILY",
        "W1": "WEEKLY", "W": "WEEKLY", "WEEK": "WEEKLY",
        "MN": "MONTHLY", "M": "MONTHLY", "MONTH": "MONTHLY",
        "POSITION": "SWING",
    }
    text = aliases.get(text, text)
    return text if text in HORIZONS else "UNKNOWN"


def freshness(horizon: str, published_at: datetime,
              now: datetime | None = None) -> dict:
    """Which of the five states, judged against the report's OWN horizon."""
    now = aware(now) if now else datetime.now(timezone.utc)
    age_h = (now - aware(published_at)).total_seconds() / 3600.0
    out = {"age_h": round(age_h, 2), "age_days": round(age_h / 24.0, 1),
           "horizon": horizon}

    if age_h < 0:
        # A future timestamp is a broken clock, not a fresh report.
        return {**out, "state": UNKNOWN, "note":
                "published_at is in the future — the source's clock disagrees "
                "with ours, so freshness is not claimed"}

    spec = HORIZONS.get(horizon)
    if spec is None:
        return {**out, "state": UNKNOWN, "note": UNKNOWN_HORIZON_NOTE}

    if age_h <= spec["fresh_h"]:
        return {**out, "state": FRESH, "note":
                f"within the {spec['fresh_h']}h working window of a "
                f"{horizon} view"}
    if age_h <= spec["aging_h"]:
        return {**out, "state": AGING, "note":
                f"past the {spec['fresh_h']}h working window but inside the "
                f"{horizon} horizon"}
    if age_h <= spec["useful_h"]:
        # THE DISTINCTION THIS FILE EXISTS FOR. An intraday view this old
        # is stale FOR INTRADAY and still readable as context; a
        # long-horizon view this old is simply the view, still standing.
        if spec["intraday"]:
            return {**out, "state": STALE_FOR_INTRADAY, "note":
                    f"{round(age_h / 24, 1)} days old on a {horizon} horizon — "
                    f"too old to trade intraday, still readable as context. "
                    f"This is NOT expired."}
        return {**out, "state": STRUCTURAL, "note":
                f"{round(age_h / 24, 1)} days old on a {horizon} horizon — "
                f"long-horizon views age slowly, so this is still the view"}
    return {**out, "state": EXPIRED, "note":
            f"older than the {spec['useful_h']}h any {horizon} view keeps, "
            f"so it is history rather than context"}


def make_external_id(source: str, symbol: str, horizon: str,
                     published_at: datetime, title: str) -> str:
    """A stable id when the publisher gives none, so one report ingested
    twice is one row rather than two views that appear to agree.

    **THE TIMESTAMP IS ROUNDED TO THE MINUTE.** A found test showed the
    same report ingested twice, seconds apart, producing two rows —
    because the basis carried microseconds. A publisher's timestamp is
    minute-granular at best, and two copies of one view read as two
    authors agreeing, which is the one thing a dedup key exists to
    prevent.
    """
    stamp = aware(published_at).replace(second=0, microsecond=0).isoformat()
    basis = f"{source}|{symbol}|{horizon}|{stamp}|{title}"
    return hashlib.sha256(basis.encode()).hexdigest()[:32]


def view(row: ExternalReport, now: datetime | None = None) -> dict:
    """One stored report as a structured, readable view."""
    now = aware(now) if now else datetime.now(timezone.utc)
    fresh = freshness(row.horizon or "UNKNOWN", row.published_at, now)
    return {
        "rule": RULE, "source": row.source, "external_id": row.external_id,
        "symbol": row.symbol, "title": row.title, "url": row.url,
        "horizon": row.horizon or "UNKNOWN",
        # THE AUTHOR'S, and the key says so. Nothing downstream may read
        # this as the desk's bias.
        "stated_bias": row.stated_bias or UNKNOWN,
        "stated_bias_means": ("what the external author wrote. It is NOT this "
                              "system's bias, is not evidence, and has never "
                              "been scored against a filled trade here."),
        "levels": list(row.levels or []),
        "levels_means": ("the author's own numbers, shown as theirs. They are "
                         "never merged into this platform's level ladder, "
                         "where they would be indistinguishable from levels "
                         "this system measured."),
        "summary": row.summary or "",
        "published_at": aware(row.published_at),
        "ingested_at": aware(row.ingested_at) if row.ingested_at else None,
        "ingest_note": row.ingest_note or "",
        "freshness": fresh,
        "authority": AUTHORITY,
        "executable": False,
    }


def for_symbol(db: Session, symbol: str, now: datetime | None = None,
               source: str = "KOG", limit: int = 5) -> dict:
    """The external views for ONE asset. Never widened, never raises.

    NO EXTRAPOLATION: a report about gold is a report about gold. An
    asset with no report gets NO_COVERAGE, which is a reading and not a
    directional conclusion.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    out = {"rule": RULE, "source": source, "symbol": symbol, "as_of": now,
           "coverage": "NO_COVERAGE", "views": [], "latest": None,
           "expired_suppressed": 0, "authority": AUTHORITY, "fault": "",
           "note": (f"{source} publishes on the assets it chooses. No report "
                    f"for {symbol} means no coverage — it is not a neutral "
                    f"view and it is not a bias.")}
    try:
        rows = (db.query(ExternalReport)
                .filter(ExternalReport.source == source,
                        ExternalReport.symbol == symbol)
                .order_by(ExternalReport.published_at.desc()).limit(40).all())
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        out["fault"] = f"external views unavailable: {type(exc).__name__}"
        return out

    views = [view(r, now) for r in rows]
    expired = [v for v in views if v["freshness"]["state"] == EXPIRED]
    live = [v for v in views if v["freshness"]["state"] != EXPIRED]
    out["expired_suppressed"] = len(expired)
    if not live:
        return out
    out["coverage"] = "COVERED"
    out["views"] = live[:limit]
    out["latest"] = live[0]
    return out


# The filter offered on /external. Every asset the platform tracks — a
# publisher's coverage is ITS choice, so an asset with no report must be
# selectable in order to show NO COVERAGE. Hiding it would leave a reader
# unable to tell "no report" from "we never asked".
ASSET_FILTER = ["GOLD", "SILVER", "OIL", "US100", "US30", "NAS100", "NVDA",
                "DXY", "US10Y", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD",
                "NZDUSD", "USDCAD", "USDCHF", "BTC", "ETH", "LTC", "SOL", "XRP"]


def board(db: Session, symbol: str = "", now: datetime | None = None,
          source: str = "KOG", limit: int = 40) -> dict:
    """Every recorded report, optionally filtered to one asset — /external.

    EXPIRED REPORTS ARE RETURNED SEPARATELY, not dropped. The desk hides
    them; this page is the audit surface, and a suppression nobody can
    see is indistinguishable from a publisher who went quiet.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    q = db.query(ExternalReport).filter(ExternalReport.source == source)
    if symbol:
        q = q.filter(ExternalReport.symbol == symbol)
    rows = q.order_by(ExternalReport.published_at.desc()).limit(200).all()

    views = [view(r, now) for r in rows]
    expired = [v for v in views if v["freshness"]["state"] == EXPIRED]
    live = [v for v in views if v["freshness"]["state"] != EXPIRED]
    return {"rule": RULE, "source": source, "symbol": symbol, "as_of": now,
            "assets": ASSET_FILTER, "views": live[:limit],
            "expired": expired[:limit], "authority": AUTHORITY,
            "counts": {"total": len(views), "live": len(live),
                       "expired": len(expired)}}


def store(db: Session, items: list[dict], source: str = "KOG",
          now: datetime | None = None) -> dict:
    """Record reports. Upsert on (source, external_id).

    INGEST ONLY — it writes rows and returns counts. It fetches nothing:
    there is no scraper here and no network call, because how a report
    reaches this table is a decision for tomorrow's architecture review,
    and a half-built fetcher is the kind of thing that quietly becomes
    the design.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    stored = dup = skipped = 0
    for item in items or []:
        symbol = str(item.get("symbol") or "").upper()
        title = str(item.get("title") or "").strip()
        published = item.get("published_at")
        if not symbol or not published:
            skipped += 1
            continue
        try:
            pub = aware(datetime.fromisoformat(str(published)))
        except (TypeError, ValueError):
            skipped += 1
            continue

        horizon = normalise_horizon(str(item.get("horizon") or ""))
        bias = str(item.get("stated_bias") or UNKNOWN).upper()
        if bias not in BIASES:
            bias = UNKNOWN
        ext_id = str(item.get("external_id") or "").strip() or make_external_id(
            source, symbol, horizon, pub, title)

        if db.query(ExternalReport).filter(
                ExternalReport.source == source,
                ExternalReport.external_id == ext_id).first():
            dup += 1
            continue

        db.add(ExternalReport(
            source=source, external_id=ext_id[:128], title=title[:300],
            url=str(item.get("url") or "")[:500], symbol=symbol[:32],
            horizon=horizon, stated_bias=bias,
            levels=list(item.get("levels") or []),
            summary=str(item.get("summary") or "")[:1000],
            published_at=pub, ingested_at=now,
            ingest_note=str(item.get("ingest_note") or "")[:300]))
        db.flush()
        stored += 1
    db.commit()
    return {"stored": stored, "duplicate": dup, "skipped": skipped}
