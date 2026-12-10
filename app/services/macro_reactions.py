"""📐 ECONOMIC-EVENT REACTIONS v2 (macro-reactions-v2, v5.139) — the
historical evidence behind the questions Shyam asked on 2026-10-14:

    When US CPI is hotter or cooler than consensus, what do Gold and Silver
    actually do? Does the first move continue or reverse? Do real yields and
    the dollar confirm it? Is CPI like PCE like NFP like FOMC? How often does
    price go the wrong way first?

WHAT IT RECORDS. For every USD release in a known FAMILY (CPI, core CPI,
PCE, PPI, NFP, unemployment, wages, claims, ADP, JOLTS, retail, GDP, ISM/PMI,
FOMC) and every asset in ASSETS (GOLD, SILVER, US100, DXY, US10Y): the
release as known at measurement time (actual, consensus, previous, source,
VALIDATED or not, surprise and its standardised size), and the asset's
window from CLOSED candles — the pre-release close, returns at 5/15/30/60/
240 minutes in percent, the highest high and lowest low inside 240 minutes,
pre-release ATR (percent) and spread, the session, which timeframe was
available, which horizons could not be measured, and how many other USD
releases sit inside ±240 minutes (overlap).

THE LAWS, as code:
- NO LOOK-AHEAD: a row is written only after release + 240 min + settle,
  from bars that had CLOSED; the base is the last bar closed at or before
  the release; a 5-minute return needs 1m or 5m bars, else it is MISSING,
  never approximated from a 15m bar.
- IMMUTABLE AND IDEMPOTENT: one row per (event, asset, ruleset), never
  re-measured; a later vintage of the actual is a new fact for the engine,
  not a rewrite here.
- ONE AFTERNOON IS ONE OBSERVATION: rows whose release overlaps another
  USD release inside ±240 min are stored with `overlap_n` and EXCLUDED from
  family statistics.
- AN UNVERIFIED ACTUAL IS NOT A SURPRISE: `validated=False` rows carry the
  move but never enter a surprise bucket.
- THE LADDER (read side): RECORDED (rows exist) → PRELIMINARY (a bucket has
  ≥ PRELIM_N clean rows) → VALIDATED (the time-ordered HOLDOUT bucket alone
  has ≥ HOLDOUT_N rows and its hit-rate's Wilson lower bound clears 50 %,
  with the same sign as the search bucket) → TRADING-USEFUL (validated,
  and the holdout's mean 60-minute move in the convention's direction
  exceeds twice the pre-release spread). Nothing here grants a status by
  wording; the counts are printed beside every word.

Conventions are the publisher's and are ASSERTED, not learned: a hotter
inflation or stronger labour print is read as USD-up / yields-up /
gold-down / silver-down / US100-down; claims and unemployment higher is the
reverse. The hit-rate measures how often the market agreed with that
assertion — the point of the ledger is to find out.

Read-only for trading: nothing here reaches a plan builder, a gate or an
executor (tested with the other macro modules).
"""
from __future__ import annotations

import logging
import math
import re
import time
from datetime import datetime, timedelta, timezone
from statistics import mean, median

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, MacroReaction
from app.models.user import utcnow
from app.services.market_time import aware, closed_only, session_of

log = logging.getLogger("brotherbot.macro_reactions")

RULE = "macro-reactions-v2"  # v5.140: speeches excluded; rows written under v5.139 are superseded by the script's --rebuild
HORIZONS = (5, 15, 30, 60, 240)
WINDOW_MIN = 240
SETTLE_MIN = 10
OVERLAP_MIN = 240
ASSETS = ("GOLD", "SILVER", "US100", "DXY", "US10Y")
TFS = ("1m", "5m", "15m")              # finest first; the horizons each can honestly serve
TF_MIN = {"1m": 1, "5m": 5, "15m": 15}
PRELIM_N = 5
HOLDOUT_N = 20
HOLDOUT_SHARE = 0.2
LOOKBACK_DAYS = 400
RECORD_EVERY_S = 600                   # the sweeper runs it at most every 10 minutes
_last_run = {"at": 0.0}

# family patterns, first match wins (order matters: core before headline, ADP before NFP)
FAMILIES: list[tuple[str, str]] = [
    (r"core cpi|core consumer price", "CORE_CPI"),
    (r"\bcpi\b|consumer price", "CPI"),
    (r"core pce", "CORE_PCE"),
    (r"pce price", "PCE"),
    (r"\bppi\b|producer price", "PPI"),
    (r"\badp\b", "ADP"),
    # v5.273 — not "Nonfarm Productivity" (a quarterly report in percent): 12 of the 32 rows filed as
    # NFP on the box (2026-12-10) were productivity releases. A productivity title is no family, so
    # `prune_non_releases` removes those rows and `record_all` re-marks the overlaps they caused.
    (r"^(?!.*productiv).*(non-?farm|payroll)", "NFP"),
    (r"unemployment rate", "UNEMPLOYMENT"),
    (r"average hourly earnings", "WAGES"),
    (r"unemployment claims|jobless claims", "CLAIMS"),
    (r"jolts", "JOLTS"),
    (r"retail sales", "RETAIL"),
    (r"\bgdp\b", "GDP"),
    (r"\bism\b|\bpmi\b", "PMI"),
    (r"fomc statement|fomc meeting minutes|federal funds rate|fed interest rate|fomc economic projections", "FOMC"),
]
# v5.142 — ONE REPORT, SEVERAL ROWS. The Employment Situation is three
# calendar rows at the same minute (NFP, unemployment rate, earnings); the
# CPI report is two (headline, core); ISM is two (PMI, prices). They are one
# release of one report and never "overlap" each other — counting them as
# overlaps made every NFP, CPI, PPI and PMI row overlapping with itself and
# left 12 clean rows per asset out of 73. A row at the same minute from a
# DIFFERENT report (claims printed beside CPI on a Thursday) is still an
# overlap: two reports moved the same bars.
SAME_REPORT: list[frozenset] = [frozenset({"NFP", "UNEMPLOYMENT", "WAGES"}), frozenset({"CPI", "CORE_CPI"}),
                                frozenset({"PCE", "CORE_PCE"})]


def same_report(fam_a: str | None, fam_b: str | None) -> bool:
    if not fam_a or not fam_b:
        return False
    if fam_a == fam_b:
        return True
    return any(fam_a in g and fam_b in g for g in SAME_REPORT)


def overlaps_of(event, others: list[tuple[int, datetime, str | None]], fam: str | None) -> list[int]:
    """Ids of the other releases that contaminate this one's window: inside
    ±OVERLAP_MIN, except rows of the same report at the same minute."""
    at = aware(event.event_time)
    out = []
    for i, t, f in others:
        if i == event.id:
            continue
        if abs((t - at).total_seconds()) > OVERLAP_MIN * 60:
            continue
        if t == at and same_report(fam, f):
            continue
        out.append(i)
    return out


# the publisher's convention: for a HIGHER print, which way each asset "should" go
CONVENTION_UP_FAMILIES = {"CPI", "CORE_CPI", "PCE", "CORE_PCE", "PPI", "NFP", "ADP", "WAGES",
                          "JOLTS", "RETAIL", "GDP", "PMI"}
CONVENTION_DOWN_FAMILIES = {"UNEMPLOYMENT", "CLAIMS"}      # a higher print is a weaker economy
ASSET_SIGN = {"DXY": +1, "US10Y": +1, "GOLD": -1, "SILVER": -1, "US100": -1}   # vs a USD-positive surprise


NOT_A_RELEASE = re.compile(r"speaks|speech|testif|press conference|member |chair |governor |president |auction")


def family_of(title: str | None) -> str | None:
    """A FAMILY is a scheduled number with a consensus. A speech, a testimony,
    a press conference or an auction is not one: v5.139's first backfill filed
    292 'FOMC Member X Speaks' rows under FOMC and called 471 of 579 rows
    overlapping. v5.140: FOMC is the statement, the rate decision and the
    minutes; a speaker's row records nothing here."""
    t = (title or "").lower()
    if NOT_A_RELEASE.search(t):
        return None
    for pat, fam in FAMILIES:
        if re.search(pat, t):
            return fam
    return None


def expected_direction(family: str, surprise_sign: str, asset: str) -> int:
    """+1 up, −1 down, 0 no convention (FOMC, inline, unknown)."""
    if surprise_sign not in ("HIGHER", "LOWER"):
        return 0
    if family in CONVENTION_UP_FAMILIES:
        usd = +1 if surprise_sign == "HIGHER" else -1
    elif family in CONVENTION_DOWN_FAMILIES:
        usd = -1 if surprise_sign == "HIGHER" else +1
    else:
        return 0
    return usd * ASSET_SIGN.get(asset, 0)


# ── measurement ───────────────────────────────────────────────────────────

def _bars(db: Session, asset: str, tf: str, start: datetime, end: datetime) -> list[Candle]:
    rows = (db.query(Candle).filter(Candle.symbol == asset, Candle.tf == tf,
                                    Candle.ts >= start, Candle.ts <= end)
            .order_by(Candle.ts.asc()).all())
    return closed_only(rows, tf, now=end + timedelta(minutes=TF_MIN[tf] + 1))


def _close_at(bars: list[Candle], when: datetime, tf: str) -> tuple[float | None, datetime | None]:
    """Close of the last bar that had CLOSED at `when` (bar ts + tf ≤ when)."""
    span = timedelta(minutes=TF_MIN[tf])
    prior = [c for c in bars if aware(c.ts) + span <= when]
    if not prior:
        return None, None
    return prior[-1].close, aware(prior[-1].ts)


def measure(db: Session, event: EconomicEvent, asset: str, facts: dict | None,
            now: datetime | None = None) -> MacroReaction | None:
    """One (event, asset) row, or None when the window is still open or the
    asset has no bars around the release at all."""
    now = now or utcnow()
    release = aware(event.event_time)
    if now < release + timedelta(minutes=WINDOW_MIN + SETTLE_MIN):
        return None
    tf_used, bars = None, []
    for tf in TFS:
        bars = _bars(db, asset, tf, release - timedelta(hours=6), release + timedelta(minutes=WINDOW_MIN + 1))
        if any(aware(c.ts) + timedelta(minutes=TF_MIN[tf]) <= release for c in bars) \
                and any(aware(c.ts) > release for c in bars):
            tf_used = tf
            break
    if tf_used is None:
        return None
    # v5.157 — ONE NAME, ONE INSTRUMENT: US10Y means the yield (C10); the
    # intraday bars under it are the retired T-note PRICE, whose sign is
    # the yield's inverse. No row is written under the name from them.
    from app.services.series_identity import wrong_instrument as _wrong

    if _wrong(asset, bars):
        return None
    base, base_at = _close_at(bars, release, tf_used)
    if base is None or base <= 0:
        return None
    missing: list[str] = []
    rets: dict[int, float | None] = {}
    for h in HORIZONS:
        if h < TF_MIN[tf_used]:
            rets[h] = None
            missing.append(f"ret_{h} (needs ≤{h}m bars, have {tf_used})")
            continue
        px, _ = _close_at(bars, release + timedelta(minutes=h), tf_used)
        if px is None:
            rets[h] = None
            missing.append(f"ret_{h} (no closed bar)")
        else:
            rets[h] = round((px / base - 1) * 100, 4)
    inside = [c for c in bars if release < aware(c.ts) <= release + timedelta(minutes=WINDOW_MIN)]
    max_up = round((max(c.high for c in inside) / base - 1) * 100, 4) if inside else None
    max_down = round((min(c.low for c in inside) / base - 1) * 100, 4) if inside else None
    if not inside:
        missing.append("excursions (no bars inside the window)")
    pre = [c for c in bars if aware(c.ts) + timedelta(minutes=TF_MIN[tf_used]) <= release][-15:]
    atr_pct = None
    if len(pre) >= 2:
        trs = []
        for i in range(1, len(pre)):
            hi, lo, pc = pre[i].high, pre[i].low, pre[i - 1].close
            trs.append(max(hi - lo, abs(hi - pc), abs(lo - pc)))
        atr_pct = round(mean(trs) / base * 100, 4) if trs else None
    spreads = [c.spread for c in pre[-12:] if c.spread is not None]
    spread_pre = round(mean(spreads), 6) if spreads else None
    f = facts or {}
    actual, consensus, previous = f.get("actual"), f.get("consensus"), f.get("previous")
    surprise = round(actual - consensus, 6) if actual is not None and consensus is not None else None
    sign = ("UNKNOWN" if surprise is None else "INLINE" if abs(surprise) < 1e-9
            else "HIGHER" if surprise > 0 else "LOWER")
    return MacroReaction(
        ruleset=RULE, event_id=event.id, event_title=(event.title or "")[:255],
        family=family_of(event.title) or "OTHER", measure=(f.get("measure") or "")[:120],
        period_kind=(f.get("period_kind") or "")[:8], impact=(event.impact or "")[:16],
        release_at=release, session=session_of(release)[:16],
        actual=actual, consensus=consensus, previous=previous,
        actual_source=(f.get("actual_source") or "")[:160], validated=bool(f.get("validated")),
        surprise=surprise, surprise_z=f.get("surprise_z"), surprise_sign=sign,
        asset=asset, tf_used=tf_used, base_at=base_at, base_price=base,
        ret_5=rets[5], ret_15=rets[15], ret_30=rets[30], ret_60=rets[60], ret_240=rets[240],
        max_up_240=max_up, max_down_240=max_down, atr_pre_pct=atr_pct, spread_pre=spread_pre,
        bars_in_window=len(inside), coverage="FULL" if not missing else "PARTIAL", missing=missing,
    )


def _facts_for(db: Session, event: EconomicEvent, now: datetime) -> dict:
    """The release as the scorecard/engine know it at `now` — validated
    actual (feed or official series), consensus, previous, surprise z."""
    from app.services import macro_engine as me
    from app.services import macro_scorecard as ms

    label = None
    for _cat, patterns in ms.CATEGORIES:
        hit = ms._match(event.title, patterns)
        if hit:
            label = hit[0]
            break
    row = {"title": event.title, "period": aware(event.event_time), "state": "NO_FIGURE",
           "previous": event.previous, "expected": event.expected, "actual": event.actual,
           "validated": bool(event.actual), "actual_source": "calendar feed" if event.actual else None,
           "measure": ms.measure_key(event.title), "period_kind": ms.period_kind(event.title)}
    if label is None:
        a, c, p = ms.parse_number(event.actual), ms.parse_number(event.expected), ms.parse_number(event.previous)
        return {"actual": a, "consensus": c, "previous": p, "validated": bool(a), "surprise_z": None,
                "measure": row["measure"], "period_kind": row["period_kind"],
                "actual_source": row["actual_source"] or ""}
    try:
        hist = me.surprise_histories(db, now).get(label)
        f = me.indicator_facts(db, label, row, now, hist)
    except Exception:                              # noqa: BLE001 — a fact we cannot build is UNKNOWN
        log.exception("facts for %s failed", event.title)
        f = {}
    return {"actual": f.get("actual"), "consensus": f.get("consensus"), "previous": f.get("previous"),
            "validated": bool(f.get("validated")), "surprise_z": f.get("surprise_z"),
            "measure": row["measure"], "period_kind": row["period_kind"],
            "actual_source": f.get("actual_source") or ""}


def prune_non_releases(db: Session) -> int:
    """v5.140 — rows written for titles that are NOT releases (speeches,
    testimonies, press conferences, auctions: v5.139 filed them under FOMC)
    are removed: they were never observations of a surprise, and they made
    every real release near them 'overlapping'. Immutability protects
    measurements of releases; a row for a non-release is a population error,
    and the count removed is printed by the script and logged here."""
    rows = db.query(MacroReaction).filter(MacroReaction.ruleset == RULE).all()
    doomed = [r.id for r in rows if family_of(r.event_title) is None]
    if doomed:
        db.query(MacroReaction).filter(MacroReaction.id.in_(doomed)).delete(synchronize_session=False)
        db.commit()
        log.warning("macro reactions: pruned %d row(s) for non-release titles", len(doomed))
    return len(doomed)


def record_all(db: Session, now: datetime | None = None, lookback_days: int = LOOKBACK_DAYS,
               assets=ASSETS, limit_events: int | None = None) -> dict:
    """Write every missing (event, asset) row whose window has closed.
    Idempotent; never edits. Returns counts by family and asset."""
    now = now or utcnow()
    pruned = prune_non_releases(db)
    since = now - timedelta(days=lookback_days)
    closed_by = now - timedelta(minutes=WINDOW_MIN + SETTLE_MIN)
    all_events = (db.query(EconomicEvent)
                  .filter(EconomicEvent.currency == "USD",
                          EconomicEvent.event_time >= since,
                          EconomicEvent.event_time <= now)
                  .order_by(EconomicEvent.event_time.asc()).all())
    all_events = [e for e in all_events if family_of(e.title)]
    # v5.151 — a release whose 240-minute window has not closed is COUNTED
    # apart (it used to be filtered out before it could be counted, so
    # `window_open` always read 0) and never measured
    open_events = [e for e in all_events if aware(e.event_time) > closed_by]
    events = [e for e in all_events if aware(e.event_time) <= closed_by]
    if limit_events:
        events = events[-limit_events:]
    # overlap: other USD releases of a known family inside ±OVERLAP_MIN,
    # the same report's sibling rows excepted (v5.142)
    times = [(e.id, aware(e.event_time), family_of(e.title)) for e in events]
    fam_of = {i: f for i, _t, f in times}
    have = {(r.event_id, r.asset) for r in
            db.query(MacroReaction.event_id, MacroReaction.asset).filter(MacroReaction.ruleset == RULE).all()}
    # v5.142 — the rule changed, so stored rows are re-marked under it: the
    # measurement (returns, excursions) never changes, only the flag that
    # says whether another report shared the window
    remarked = 0
    ids_here = {i for i, _t, _f in times}
    for r in db.query(MacroReaction).filter(MacroReaction.ruleset == RULE, MacroReaction.event_id.in_(ids_here)).all():
        ev = next((e for e in events if e.id == r.event_id), None)
        if ev is None:
            continue
        ov = overlaps_of(ev, times, fam_of.get(ev.id))
        if r.overlap_n != len(ov):
            r.overlap_n, r.overlap_ids = len(ov), ov[:20]
            remarked += 1
    if remarked:
        db.commit()
    written: dict[str, int] = {}
    by_asset: dict[str, int] = {}
    skipped_window = len(open_events) * len(assets)
    no_bars = 0
    wrong_instrument = 0
    from app.services.series_identity import is_yield_symbol as _is_yield, wrong_instrument as _wrong
    for e in events:
        at = aware(e.event_time)
        overlap = overlaps_of(e, times, fam_of.get(e.id))
        facts = None
        for asset in assets:
            if (e.id, asset) in have:
                continue
            if facts is None:
                # v5.151 — the release as it was known when its window closed,
                # never as it is known today (point-in-time)
                facts = _facts_for(db, e, at + timedelta(minutes=WINDOW_MIN + SETTLE_MIN))
            if now < at + timedelta(minutes=WINDOW_MIN + SETTLE_MIN):
                skipped_window += 1                 # the window has not completed — a timing fact
                continue
            row = measure(db, e, asset, facts, now=now)
            if row is None:
                if _is_yield(asset) and _wrong(asset, _bars(db, asset, "15m", at - timedelta(hours=6),
                                                              at + timedelta(minutes=WINDOW_MIN + 1))):
                    wrong_instrument += 1           # bars exist but are another instrument (series-identity-v1)
                else:
                    no_bars += 1                    # no closed bars around the release — a data fact
                continue
            row.overlap_n, row.overlap_ids = len(overlap), overlap[:20]
            db.add(row)
            have.add((e.id, asset))
            written[row.family] = written.get(row.family, 0) + 1
            by_asset[asset] = by_asset.get(asset, 0) + 1
    if written:
        db.commit()
    return {"rule": RULE, "events": len(events), "written": sum(written.values()),
            "by_family": written, "by_asset": by_asset, "window_open": skipped_window, "no_bars": no_bars,
            "wrong_instrument": wrong_instrument,
            "no_bars_or_open": skipped_window + no_bars, "pruned": pruned, "remarked": remarked}


def maybe_record(db: Session, now: datetime | None = None) -> dict | None:
    """The sweeper's entry: at most every RECORD_EVERY_S, the last 45 days."""
    if time.monotonic() - _last_run["at"] < RECORD_EVERY_S:
        return None
    _last_run["at"] = time.monotonic()
    try:
        return record_all(db, now=now, lookback_days=45)
    except Exception:                              # noqa: BLE001 — a recorder never takes down the sweep
        db.rollback()
        log.exception("macro reactions record failed")
        return None


# ── the read side: the questions, answered with their n ───────────────────

def _wilson_low(k: int, n: int, z: float = 1.96) -> float | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round((centre - half) * 100, 1)


def _wilson_high(k: int, n: int, z: float = 1.96) -> float | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round((centre + half) * 100, 1)


def coverage_report(db: Session) -> dict:
    """Coverage per (family, asset): rows, clean rows, validated surprises,
    and how many rows carry each horizon — missing bars are a data fact
    said here; windows that have not completed are not rows at all."""
    from app.services.series_identity import PRICE, YIELD, bar_kind as _kind

    rows = db.query(MacroReaction).filter(MacroReaction.ruleset == RULE).all()
    cells: dict[tuple, dict] = {}
    for r in rows:
        c = cells.setdefault((r.family, r.asset), {"family": r.family, "asset": r.asset, "rows": 0, "clean": 0,
                                                    "validated": 0, **{f"h{h}": 0 for h in HORIZONS},
                                                    "excursions": 0, "tf": {}})
        c["rows"] += 1
        c["clean"] += r.overlap_n == 0
        c["validated"] += bool(r.validated and r.surprise is not None)
        for h in HORIZONS:
            c[f"h{h}"] += getattr(r, f"ret_{h}") is not None
        c["excursions"] += r.max_up_240 is not None
        c["tf"][r.tf_used] = c["tf"].get(r.tf_used, 0) + 1
        c["wrong_instrument"] = c.get("wrong_instrument", 0) + (_kind(r.asset, r.base_price) not in (PRICE, YIELD))
    out = sorted(cells.values(), key=lambda c: (c["family"], c["asset"]))
    return {"rule": RULE, "cells": out, "horizons": list(HORIZONS),
            "note": ("rows exist only for windows that completed; a horizon count below rows means "
                     "the bars were too coarse (5-min needs 1m/5m bars) or absent at that offset")}


def _bucket_stats(rows: list[MacroReaction], exp: int) -> dict:
    """Means per horizon, hit-rate against `exp` (+1/−1), continuation,
    adverse-first, with n for each."""
    n = len(rows)
    out: dict = {"n": n}
    for h in HORIZONS:
        vals = [getattr(r, f"ret_{h}") for r in rows if getattr(r, f"ret_{h}") is not None]
        out[f"mean_{h}"] = round(mean(vals), 4) if vals else None
        out[f"n_{h}"] = len(vals)
    v60 = [r.ret_60 for r in rows if r.ret_60 is not None]
    out["median_60"] = round(median(v60), 4) if v60 else None
    if exp:
        hits60 = [r for r in rows if r.ret_60 is not None and (r.ret_60 > 0) == (exp > 0) and r.ret_60 != 0]
        n60 = sum(1 for r in rows if r.ret_60 is not None and r.ret_60 != 0)
        out["hit_60"] = len(hits60)
        out["hit_60_n"] = n60
        out["hit_60_pct"] = round(100 * len(hits60) / n60) if n60 else None
        out["hit_60_wilson_low"] = _wilson_low(len(hits60), n60)
        out["hit_60_wilson_high"] = _wilson_high(len(hits60), n60)
        hits240 = sum(1 for r in rows if r.ret_240 is not None and r.ret_240 != 0 and (r.ret_240 > 0) == (exp > 0))
        n240 = sum(1 for r in rows if r.ret_240 is not None and r.ret_240 != 0)
        out["hit_240_pct"] = round(100 * hits240 / n240) if n240 else None
        # adverse first: the adverse excursion exceeded one pre-release ATR before the 240 close
        # landed in the expected direction
        adv = 0
        base_n = 0
        for r in rows:
            if r.ret_240 is None or r.atr_pre_pct is None or r.max_up_240 is None or r.max_down_240 is None:
                continue
            base_n += 1
            adverse = -r.max_down_240 if exp > 0 else r.max_up_240
            ended_expected = (r.ret_240 > 0) == (exp > 0) and r.ret_240 != 0
            if ended_expected and adverse >= r.atr_pre_pct:
                adv += 1
        out["adverse_first"] = adv
        out["adverse_first_n"] = base_n
        out["adverse_first_pct"] = round(100 * adv / base_n) if base_n else None
        # favourable / adverse excursions in the convention's frame
        fav = [(r.max_up_240 if exp > 0 else -r.max_down_240) for r in rows
               if r.max_up_240 is not None and r.max_down_240 is not None]
        adv_x = [(-r.max_down_240 if exp > 0 else r.max_up_240) for r in rows
                 if r.max_up_240 is not None and r.max_down_240 is not None]
        out["mfe_240_mean"] = round(mean(fav), 4) if fav else None
        out["mae_240_mean"] = round(mean(adv_x), 4) if adv_x else None
    else:
        out.update({"hit_60_pct": None, "hit_60_wilson_low": None, "hit_240_pct": None,
                    "adverse_first_pct": None, "mfe_240_mean": None, "mae_240_mean": None,
                    "abs_60_mean": round(mean(abs(v) for v in v60), 4) if v60 else None})
    # continuation: the 5-minute (else 15-minute) move's sign held at 240
    cont = rev = 0
    for r in rows:
        first = r.ret_5 if r.ret_5 is not None else r.ret_15
        if first is None or r.ret_240 is None or first == 0 or r.ret_240 == 0:
            continue
        if (first > 0) == (r.ret_240 > 0):
            cont += 1
        else:
            rev += 1
    out["continued"], out["reversed"] = cont, rev
    out["continuation_pct"] = round(100 * cont / (cont + rev)) if cont + rev else None
    return out


def _confirmation(rows: list[MacroReaction], all_rows: list[MacroReaction], exp_usd: int) -> dict:
    """Did DXY and US10Y move the convention's way at 60 min on the same events?"""
    from app.services.series_identity import NOTE_PRICE, PRICE, YIELD, bar_kind as _kind

    by_key = {(r.event_id, r.asset): r for r in all_rows}
    out = {}
    for leg in ("DXY", "US10Y"):
        agree = n = wrong = converted = 0
        for r in rows:
            l = by_key.get((r.event_id, leg))
            if l is None or l.ret_60 is None or l.ret_60 == 0 or not exp_usd:
                continue
            # v5.157 — a US10Y leg row measured on T-note PRICE bars has the
            # yield's INVERSE sign. v5.159 (Shyam's decision 2026-10-16): the
            # SIGN of the move is exactly invertible, so the leg counts with
            # its sign flipped and is counted as converted; any other foreign
            # kind stays out. The asset rows themselves (returns in % of a
            # price) are never converted — see `analysis`.
            kind = _kind(leg, l.base_price)
            if kind == NOTE_PRICE:
                sign, converted = -1, converted + 1
            elif kind in (PRICE, YIELD):
                sign = 1
            else:
                wrong += 1
                continue
            n += 1
            if (sign * l.ret_60 > 0) == (exp_usd > 0):
                agree += 1
        out[leg] = {"n": n, "agree": agree, "pct": round(100 * agree / n) if n else None,
                    "wrong_instrument": wrong, "converted": converted}
    return out


def point_size(db: Session, asset: str) -> tuple[float, str]:
    """One point in price units for `asset`: the broker's digits as the MT5
    reporter witnessed them (instrument-spec-v1), else the platform's
    precision table (which mirrors tick precision), each named."""
    try:
        from app.services.instrument_specs import specs_for

        sp = specs_for(db, [asset]).get(asset) or {}
        if sp.get("digits") is not None:
            return 10.0 ** (-int(sp["digits"])), f"broker digits={sp['digits']} ({sp.get('source') or 'reporter specs'})"
    except Exception:                              # noqa: BLE001 — a missing table is the fallback, not a crash
        pass
    from app.services.precision import SYMBOL_DECIMALS

    d = SYMBOL_DECIMALS.get(asset.upper())
    if d is None:
        # v5.157 — UNKNOWN is None, never 1.0: a point size of 1 turned a
        # 72-point spread into 72 price units and the US10Y panel printed
        # "spread 35655.9 % of risk". A number nobody can defend is worse
        # than a stated absence.
        return None, (f"UNKNOWN point size for {asset} — not in the broker specs (reporter) nor the "
                      f"precision table; a spread in raw points is not a cost")
    return 10.0 ** (-d), f"platform precision table digits={d} (not broker-witnessed)"


def _ladder(search: dict, holdout: dict, spread_cost_pct: float | None, sealed_n: int = 0) -> tuple[str, str]:
    n_all = search["n"] + holdout["n"] + sealed_n
    if n_all == 0:
        return "NONE", "no clean observations"
    if n_all < PRELIM_N:
        return "RECORDED", f"{n_all} observation(s) exist — nothing may be read into them yet"
    status = "PRELIMINARY"
    why = f"{n_all} clean observations; a pattern may be looked at, not relied on"
    if sealed_n:
        # v5.152 — the FINAL holdout is SEALED: its rows are counted, never read,
        # until a superadmin spends it once. No bucket climbs past PRELIMINARY
        # on search rows alone.
        return status, why + f"; FINAL HOLDOUT SEALED ({sealed_n} held) — a human spends it once, then it decides"
    hl = holdout.get("hit_60_wilson_low")
    if (holdout["n"] >= HOLDOUT_N and hl is not None and hl > 50
            and search.get("hit_60_pct") is not None and search["hit_60_pct"] > 50):
        status = "VALIDATED"
        why = (f"holdout n={holdout['n']} hit {holdout['hit_60_pct']}% (Wilson low {hl}%) agrees with "
               f"search {search['hit_60_pct']}%")
        m60 = holdout.get("mean_60")
        if m60 is not None and spread_cost_pct is not None and abs(m60) > 2 * spread_cost_pct:
            status = "TRADING-USEFUL"
            why += f"; holdout mean 60-min move {abs(m60):.3f}% exceeds twice the spread cost {spread_cost_pct:.3f}%"
    elif holdout["n"] < HOLDOUT_N:
        why += f"; holdout has {holdout['n']} of the {HOLDOUT_N} needed"
    return status, why


def _release_key(r: MacroReaction) -> str:
    return aware(r.release_at).isoformat()


def _blocks(rows: list[MacroReaction], exp: int, k: int = 4) -> list[dict]:
    """v5.152 — the search rows in up to `k` time-ordered blocks of equal
    size, each with its hit-60 and n: stability of the fixed convention
    over time, read by eye. Nothing is fitted — there is nothing to fit."""
    rows = sorted(rows, key=lambda r: r.release_at)
    if len(rows) < 2 * PRELIM_N or not exp:
        return []
    size = max(PRELIM_N, math.ceil(len(rows) / k))
    out = []
    for i in range(0, len(rows), size):
        chunk = rows[i:i + size]
        st = _bucket_stats(chunk, exp)
        out.append({"from": aware(chunk[0].release_at).date().isoformat(),
                    "to": aware(chunk[-1].release_at).date().isoformat(), "n": st["n"],
                    "hit_60_pct": st.get("hit_60_pct"), "hit_60_n": st.get("hit_60_n"),
                    "hit_60_wilson_low": st.get("hit_60_wilson_low"), "mean_60": st.get("mean_60")})
    return out


def analysis(db: Session, asset: str, now: datetime | None = None) -> dict:
    """Per family × surprise sign for one asset: time-ordered search/holdout
    split, means per horizon, hit-rate vs the convention, continuation,
    adverse-first, DXY and US10Y confirmation, and the ladder word."""
    now = now or utcnow()
    all_rows = (db.query(MacroReaction).filter(MacroReaction.ruleset == RULE)
                .order_by(MacroReaction.release_at.asc()).all())
    # v5.157 — rows written under a yield name from T-note PRICE bars (the
    # row's own base_price says which, ~108 against ~4) are another
    # instrument: counted apart, never bucketed, never converted.
    from app.services.series_identity import PRICE, YIELD, bar_kind as _kind

    rows = [r for r in all_rows if r.asset == asset]
    foreign = [r for r in rows if _kind(asset, r.base_price) not in (PRICE, YIELD)]
    rows = [r for r in rows if _kind(asset, r.base_price) in (PRICE, YIELD)]
    clean = [r for r in rows if r.overlap_n == 0]
    excluded_overlap = len(rows) - len(clean)
    unverified = sum(1 for r in clean if r.surprise is not None and not r.validated)
    # v5.143 — ONE OBSERVATION PER RELEASE INSTANT PER FAMILY. A CPI release is
    # two calendar rows (m/m and y/y) at the same minute; both rows measure the
    # SAME bars, so counting both doubled n and, when their surprise signs
    # differed, put the same bars in HIGHER and in LOWER with identical means
    # (seen 2026-10-14: CPI HIGHER n=2 = CPI LOWER n=2). Sibling rows collapse
    # to one observation; agreeing signs keep the sign, disagreeing ones are
    # MIXED and sit in no bucket. The stored rows are untouched.
    by_fam: dict[str, list[tuple[MacroReaction, str | None]]] = {}
    mixed: dict[str, int] = {}
    groups: dict[tuple, list[MacroReaction]] = {}
    for r in clean:
        groups.setdefault((r.family, r.release_at), []).append(r)
    collapsed = 0
    for (fam, _at), grp in sorted(groups.items(), key=lambda kv: kv[0][1]):
        grp.sort(key=lambda r: r.id)
        signs = {r.surprise_sign for r in grp if r.validated and r.surprise_sign in ("HIGHER", "LOWER")}
        sign = signs.pop() if len(signs) == 1 else ("MIXED" if signs else None)
        if sign == "MIXED":
            mixed[fam] = mixed.get(fam, 0) + 1
        collapsed += len(grp) - 1
        by_fam.setdefault(fam, []).append((grp[0], sign))
    # v5.141 — the holdout is decided per RELEASE, chronologically, over every
    # asset's clean rows of the family: the newest 20 % of release instants.
    # GOLD, SILVER and US100 therefore hold out the SAME releases, and no
    # release sits in search for one asset and in holdout for another.
    # v5.152 — and the holdout is SEALED: its statistics are not computed or
    # shown until a superadmin spends it once (macro_validation.spend_holdout,
    # audit-logged). The spend freezes the release instants revealed; later
    # releases form a new sealed holdout. Keys are release instants.
    from app.services import macro_validation as mv

    holdout_events: dict[str, set] = {}
    revealed_events: dict[str, set] = {}
    seals: dict[str, dict | None] = {}
    for fam in by_fam:
        ats = sorted({_release_key(r) for r in all_rows if r.family == fam and r.overlap_n == 0})
        split = mv.split_holdout(ats, mv.holdout_spent(db, f"reactions:{fam}"))
        holdout_events[fam] = set(split["final"])
        revealed_events[fam] = set(split["revealed"])
        seals[fam] = split["spent"]
    families = []
    for fam, fobs in sorted(by_fam.items(), key=lambda kv: -len(kv[1])):
        frs = [r for r, _s in fobs]
        buckets = []
        signs = ("HIGHER", "LOWER") if fam != "FOMC" else ("ANY",)
        for sign in signs:
            brs = ([r for r, s_ in fobs if s_ == sign] if sign != "ANY" else list(frs))
            brs.sort(key=lambda r: r.release_at)
            search = [r for r in brs if _release_key(r) not in holdout_events[fam]]
            final = [r for r in brs if _release_key(r) in holdout_events[fam]]
            holdout = [r for r in final if _release_key(r) in revealed_events[fam]]
            sealed = [r for r in final if _release_key(r) not in revealed_events[fam]]
            exp = expected_direction(fam, sign, asset) if sign != "ANY" else 0
            exp_usd = expected_direction(fam, sign, "DXY") if sign != "ANY" else 0
            # "all" and the holdout read only what is REVEALED; sealed rows are a count
            s_all = _bucket_stats(search + holdout, exp)
            s_search = _bucket_stats(search, exp)
            s_hold = {**_bucket_stats(holdout, exp), "sealed": len(sealed), "revealed": len(holdout)}
            # v5.151 — the candle spread is in POINTS (MT5 `rates.spread`, the
            # reporter copies it); it was divided by price as if it were a price,
            # 100× too large for GOLD and 1000× for SILVER. Convert through the
            # broker's digits (reporter-witnessed specs), else the platform's
            # precision table, and say which. Commission is not in the data.
            point, point_src = point_size(db, asset)
            spreads = [r.spread_pre * point / r.base_price * 100 for r in brs
                       if r.spread_pre is not None and r.base_price] if point is not None else []
            spread_cost = round(mean(spreads), 5) if spreads else None
            spread_pts = round(mean(r.spread_pre for r in brs if r.spread_pre is not None), 2) if spreads else None
            status, why = _ladder(s_search, s_hold, spread_cost, sealed_n=len(sealed))
            buckets.append({"sign": sign, "expected": exp, "all": s_all, "search": s_search,
                            "holdout": s_hold, "status": status, "why": why,
                            "blocks": _blocks(search, exp),
                            "events": len({r.event_id for r in brs}),
                            "holdout_events": len({r.event_id for r in final}),
                            "sealed_events": len({r.event_id for r in sealed}),
                            "seal": seals.get(fam),
                            "spread_cost_pct": spread_cost, "spread_points_mean": spread_pts,
                            "point_size": point, "point_source": point_src,
                            "cost_note": "spread only (points × point size ÷ price); commission is not in the candle data",
                            "confirmation": _confirmation(brs, all_rows, exp_usd),
                            "coverage": {"full": sum(1 for r in brs if r.coverage == "FULL"),
                                         "partial": sum(1 for r in brs if r.coverage != "FULL"),
                                         "tf": sorted({r.tf_used for r in brs})}})
        families.append({"family": fam, "n": len(frs), "mixed": mixed.get(fam, 0), "buckets": buckets,
                         "newest": frs[-1].release_at, "oldest": frs[0].release_at})
    return {"rule": RULE, "asset": asset, "as_of": now, "n_rows": len(rows), "n_clean": len(clean),
            "wrong_instrument": len(foreign),
            "wrong_instrument_note": (f"{len(foreign)} stored row(s) under {asset} were measured on the retired "
                                      f"T-note PRICE bars, not the yield — excluded by name, never converted "
                                      f"(series-identity-v1, C10)" if foreign else ""),
            "n_obs": sum(len(v) for v in by_fam.values()), "sibling_collapsed": collapsed,
            "mixed": sum(mixed.values()),
            "excluded_overlap": excluded_overlap, "unverified_surprises": unverified,
            "families": families, "horizons": list(HORIZONS),
            "holdout_events": {k: len(v) for k, v in holdout_events.items()},
            "sealed_events": {k: len(holdout_events[k] - revealed_events[k]) for k in holdout_events},
            "seals": {k: (v or {}).get("at") for k, v in seals.items()},
            "ladder": {"RECORDED": "rows exist", f"PRELIMINARY": f"≥{PRELIM_N} clean rows in a bucket",
                       "VALIDATED": f"FINAL holdout (newest {int(HOLDOUT_SHARE * 100)}% of releases), SPENT once by a human, n≥{HOLDOUT_N}, Wilson low >50%, same sign as search",
                       "TRADING-USEFUL": "validated and the spent holdout's mean 60-min move beats twice the spread cost"},
            "note": ("conventions asserted (publisher's), hit-rates measure how often the market agreed; "
                     "overlapping releases excluded; unverified actuals never bucketed; closed bars only")}


def summary(db: Session, now: datetime | None = None) -> dict:
    """Counts by family and asset for the completion report and the panel."""
    rows = db.query(MacroReaction).filter(MacroReaction.ruleset == RULE).all()
    by_family: dict[str, int] = {}
    by_asset: dict[str, int] = {}
    tfs: dict[str, int] = {}
    for r in rows:
        by_family[r.family] = by_family.get(r.family, 0) + 1
        by_asset[r.asset] = by_asset.get(r.asset, 0) + 1
        tfs[r.tf_used] = tfs.get(r.tf_used, 0) + 1
    return {"rule": RULE, "n": len(rows), "events": len({r.event_id for r in rows}),
            "by_family": dict(sorted(by_family.items(), key=lambda kv: -kv[1])),
            "by_asset": by_asset, "by_tf": tfs,
            "validated": sum(1 for r in rows if r.validated),
            "overlapping": sum(1 for r in rows if r.overlap_n),
            "full_coverage": sum(1 for r in rows if r.coverage == "FULL"),
            "oldest": min((r.release_at for r in rows), default=None),
            "newest": max((r.release_at for r in rows), default=None)}
