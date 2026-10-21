"""The universe (daily) and the volume profiles (nightly).

The universe is REBUILT each trading day from the provider's reference
list and the stored daily bars, and the day's list is stored with the
number that admitted or excluded each symbol — so every run names the
exact list it ran on, and the universe page can show why a symbol is
not there.

Decision 2: common stocks (type CS) on NYSE / Nasdaq / Arca; ETFs out;
SPY and QQQ stored as witnesses, never admitted.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from stockhunter.bars import load_bars, regular_only, upsert_bars
from stockhunter.clock import ET, aware, session_bounds, slots_of, slot_of, trading_days_back
from stockhunter.models import ShBar, ShUniverse, ShVolumeProfile
from stockhunter.provider.base import ProviderError

PROFILE_RULE = "profile-v1"
PROFILE_DAYS = 20


class UniverseTooBig(Exception):
    pass


def ensure_daily_history(db: Session, provider, session_date: date, n_days: int, record=None) -> dict:
    """Grouped daily bars for the n trading days before session_date,
    fetched only for days the store lacks."""
    days = trading_days_back(session_date, n_days)
    fetched, inserted, failed = 0, 0, []
    for d in days:
        ts = session_bounds(d)[0]
        have = db.query(ShBar.id).filter(ShBar.tf == "1d", ShBar.ts == ts).first()
        if have:
            continue
        try:
            bars = provider.grouped_daily(d)
        except ProviderError as exc:
            failed.append(d.isoformat())
            if record:
                record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            continue
        fetched += 1
        n, _ = upsert_bars(db, bars, provider.name)
        inserted += n
    db.commit()
    return {"days": len(days), "fetched": fetched, "inserted": inserted, "failed": failed}


def build_universe(db: Session, provider, session_date: date, rule: dict, record=None, force: bool = False) -> dict:
    """Rebuild the day's list. Idempotent for the SAME provider: an existing
    day built by this provider is returned as-is. A day built by another
    provider is replaced (5.166: the box kept the synthetic list of seven
    fake symbols after the service moved to alpaca, and scanned those)."""
    tag = f"{rule.get('rule', 'universe-v1')}@{provider.name}"
    existing_rows = db.query(ShUniverse).filter_by(session_date=session_date).all()
    replaced = 0
    if existing_rows:
        admitted_before = sum(1 for r in existing_rows if r.admitted)
        if all(r.rule == tag for r in existing_rows) and admitted_before > 0 and not force:
            return {"session_date": session_date.isoformat(), "existing": True, "rows": len(existing_rows),
                    "admitted": admitted_before, "built_by": tag}
        # A list with ZERO admitted symbols is a failed build, not a list
        # (5.169: the box kept a 13,505-row list of "0 daily bars" from a
        # run under the wrong feed, because the builder tag matched).
        replaced = len(existing_rows)
        # The old list is replaced only once the new one is READY (5.167:
        # the first build deleted first, then ran for minutes, and the
        # table read "0 rows" meanwhile — an empty universe is a lie too).
    refs = provider.tickers()
    days = trading_days_back(session_date, int(rule.get("min_days", 20)))
    lo, hi = session_bounds(days[0])[0], session_bounds(days[-1])[0]
    witnesses_ = set(rule.get("witnesses") or [])
    exchanges_ = set(rule.get("exchanges") or [])
    types_ = set(rule.get("types") or ["CS"])
    if getattr(provider, "prefers_many", False):
        # One batched call per ~200 symbols over the whole window (Alpaca):
        # the candidates by exchange and type, plus the witnesses.
        wanted = [r.symbol for r in refs if r.symbol in witnesses_ or
                  (r.type in types_ and (not exchanges_ or r.exchange in exchanges_))]
        # A symbol is fetched unless the store holds a bar for EVERY day of
        # the window. 5.170 checked the LAST day only, so the 6,800 symbols
        # stored with 19 bars by the 5.169 request (which missed the first
        # day) were never fetched again and stayed at 19 (5.173, measured
        # by the verification: 2026-09-22 missing for 57 of 60 probed).
        from sqlalchemy import func as _f

        have_n = dict(db.query(ShBar.symbol, _f.count(ShBar.id)).filter(ShBar.tf == "1d", ShBar.ts >= lo, ShBar.ts <= hi)
                      .group_by(ShBar.symbol).all())
        missing = [sym for sym in wanted if have_n.get(sym, 0) < len(days)]
        fetched = 0
        failed: list[str] = []
        for i in range(0, len(missing), 1000):
            chunk = missing[i:i + 1000]
            try:
                got = provider.aggregates_many(chunk, "1d", lo, session_bounds(days[-1])[1])
            except ProviderError as exc:
                failed.append(f"{exc.kind}: {exc.detail}")
                if record:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
                continue
            bars = [b for bl in got.values() for b in bl]
            upsert_bars(db, bars, provider.name)
            fetched += len(chunk)
        db.commit()
        hist = {"days": len(days), "wanted": len(wanted), "fetched_symbols": fetched, "failed": failed, "batched": True}
    else:
        hist = ensure_daily_history(db, provider, session_date, int(rule.get("min_days", 20)), record)
    rows_by_symbol: dict[str, list[ShBar]] = {}
    for r in db.query(ShBar).filter(ShBar.tf == "1d", ShBar.ts >= lo, ShBar.ts <= hi).all():
        rows_by_symbol.setdefault(r.symbol, []).append(r)
    witnesses = set(rule.get("witnesses") or [])
    exchanges = set(rule.get("exchanges") or [])
    types = set(rule.get("types") or ["CS"])
    # A symbol the grouped days did not carry (a new listing, a rename, a
    # day fetched before it existed) gets its own daily fetch — bounded,
    # so a nightly build cannot run away on a broken reference list.
    filled = 0
    fill_limit = int(rule.get("history_fill_limit", 300))
    for ref in refs:
        if filled >= fill_limit:
            break
        if ref.symbol in witnesses or ref.type not in types or (exchanges and ref.exchange not in exchanges):
            continue
        if len(rows_by_symbol.get(ref.symbol, [])) >= int(rule.get("min_days", 20)):
            continue
        try:
            bars = provider.aggregates(ref.symbol, "1d", lo, hi)
        except ProviderError as exc:
            if record:
                record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            continue
        filled += 1
        upsert_bars(db, bars, provider.name)
        rows_by_symbol[ref.symbol] = (db.query(ShBar).filter(ShBar.symbol == ref.symbol, ShBar.tf == "1d",
                                                             ShBar.ts >= lo, ShBar.ts <= hi).all())
    out_rows: list[ShUniverse] = []
    admitted = 0
    for ref in refs:
        bars = sorted(rows_by_symbol.get(ref.symbol, []), key=lambda b: b.ts)
        n = len(bars)
        last_close = bars[-1].close if bars else None
        avg_dv = (sum(b.close * b.volume for b in bars) / n) if n else None
        avg_sh = (sum(b.volume for b in bars) / n) if n else None
        reason, ok = "", True
        if ref.symbol in witnesses:
            ok, reason = False, "witness — freshness reference, never a candidate"
        elif not ref.active:
            ok, reason = False, "inactive listing"
        elif ref.type == "ETF?":
            ok, reason = False, (f"name suggests a fund ({ref.note or 'name heuristic'}; the provider has no type field) "
                                 "— common stocks only")
        elif ref.type not in types:
            ok, reason = False, (f"type {ref.type or '?'}{' (' + ref.note + ')' if ref.note else ''} "
                                 "— common stocks only (decision 2)")
        elif exchanges and ref.exchange not in exchanges:
            ok, reason = False, f"exchange {ref.exchange or '?'} not in rule"
        elif n < int(rule.get("min_bars_in_window", rule.get("min_days", 20))):
            ok, reason = False, (f"only {n} daily bars in the {int(rule.get('min_days', 20))}-day window "
                                 f"(need {int(rule.get('min_bars_in_window', rule.get('min_days', 20)))}) — no history, not admitted")
        elif last_close is not None and last_close < float(rule.get("min_price", 5.0)):
            ok, reason = False, f"last close {last_close:.2f} below min price"
        elif avg_dv is not None and avg_dv < float(rule.get("min_avg_dollar_volume_20d", 0)):
            ok, reason = False, (f"avg dollar volume {_money(avg_dv)} below rule "
                                 f"({_money(float(rule.get('min_avg_dollar_volume_20d', 0)))})")
        elif avg_sh is not None and avg_sh < float(rule.get("min_avg_shares_20d", 0)):
            ok, reason = False, f"avg shares {avg_sh / 1e3:.0f}K below rule ({float(rule.get('min_avg_shares_20d', 0)) / 1e3:.0f}K)"
        if ok:
            reason = "admitted"
            admitted += 1
        out_rows.append(ShUniverse(session_date=session_date, symbol=ref.symbol, name=ref.name[:160],
                                   exchange=ref.exchange, type=ref.type, last_close=last_close,
                                   avg_dollar_volume_20d=avg_dv, avg_shares_20d=avg_sh, n_days=n,
                                   admitted=ok, reason=reason, witness=ref.symbol in witnesses,
                                   rule=tag))
    cap = int(rule.get("max_symbols", 2500))
    if admitted > cap:
        raise UniverseTooBig(f"{admitted} admitted symbols exceed the hard cap {cap} — the scan refuses")
    if replaced:
        db.query(ShUniverse).filter_by(session_date=session_date).delete(synchronize_session=False)
    db.add_all(out_rows)
    db.commit()
    return {"session_date": session_date.isoformat(), "existing": False, "rows": len(out_rows),
            "admitted": admitted, "history": hist, "filled_per_symbol": filled, "built_by": tag,
            "replaced_rows_of_another_provider": replaced, "forced": bool(force)}


def _money(x: float) -> str:
    """$18.3K, not "0.0M" (5.171: 404 rows read "avg dollar volume 0.0M" — true, and unreadable)."""
    if x >= 1e9:
        return f"${x / 1e9:.2f}B"
    if x >= 1e6:
        return f"${x / 1e6:.1f}M"
    return f"${x / 1e3:.1f}K"


def admitted_symbols(db: Session, session_date: date) -> list[ShUniverse]:
    return (db.query(ShUniverse).filter_by(session_date=session_date, admitted=True)
            .order_by(ShUniverse.symbol).all())


def latest_universe_date(db: Session) -> date | None:
    row = db.query(ShUniverse.session_date).order_by(ShUniverse.session_date.desc()).first()
    return row[0] if row else None


# ── volume profiles ──────────────────────────────────────────────────────

def build_profiles(db: Session, symbols: list[str], session_date: date, n_days: int = PROFILE_DAYS) -> dict:
    """Mean cumulative REGULAR-session volume per 5-minute slot over the
    last n trading days, from stored 5m bars. A symbol with no stored
    history gets no profile (and the scanner says `default-curve`)."""
    days = trading_days_back(session_date, n_days)
    built, skipped = 0, 0
    for sym in symbols:
        lo = session_bounds(days[0])[0]
        hi = session_bounds(days[-1])[1]
        rows = regular_only(load_bars(db, sym, "5m", lo, hi))
        per_day: dict[date, dict[int, float]] = {}
        for r in rows:
            d = r.ts.astimezone(ET).date()
            s = slot_of(r.ts, d)
            if s is None:
                continue
            per_day.setdefault(d, {})[s] = per_day.get(d, {}).get(s, 0.0) + r.volume
        complete = {d: v for d, v in per_day.items() if len(v) >= slots_of(d) - 2}
        if len(complete) < 5:
            skipped += 1
            continue
        nslots = max(slots_of(d) for d in complete)
        means = []
        for s in range(nslots):
            vals = []
            for d, v in complete.items():
                vals.append(sum(v.get(k, 0.0) for k in range(s + 1)))
            means.append(sum(vals) / len(vals))
        db.query(ShVolumeProfile).filter_by(symbol=sym).delete(synchronize_session=False)
        for s, m in enumerate(means):
            db.add(ShVolumeProfile(symbol=sym, slot=s, mean_cum_volume=m, n_days=len(complete), rule=PROFILE_RULE))
        built += 1
    db.commit()
    return {"built": built, "skipped_no_history": skipped, "days": n_days}


def load_profile(db: Session, symbol: str) -> dict[int, float] | None:
    rows = db.query(ShVolumeProfile).filter_by(symbol=symbol).order_by(ShVolumeProfile.slot).all()
    if not rows:
        return None
    return {r.slot: r.mean_cum_volume for r in rows}


def backfill_5m(db: Session, provider, symbols: list[str], session_date: date, n_days: int, now: datetime,
                limit: int, record=None) -> dict:
    """Fetch the last n days of 5m bars for symbols that lack them — at
    most `limit` symbols per call, so a nightly job bounds its calls."""
    from stockhunter.bars import fetch_and_store

    days = trading_days_back(session_date, n_days)
    lo = datetime(days[0].year, days[0].month, days[0].day, 4, 0, tzinfo=ET).astimezone(timezone.utc)
    hi = datetime(days[-1].year, days[-1].month, days[-1].day, 20, 0, tzinfo=ET).astimezone(timezone.utc)
    done, failed = 0, 0
    todo = []
    for sym in symbols:
        if len(todo) >= limit:
            break
        have = db.query(ShBar.id).filter(ShBar.symbol == sym, ShBar.tf == "5m", ShBar.ts >= lo, ShBar.ts <= hi).count()
        if have < 60 * min(n_days, 5):
            todo.append(sym)
    if getattr(provider, "prefers_many", False):
        for i in range(0, len(todo), 50):
            chunk = todo[i:i + 50]
            try:
                got = provider.aggregates_many(chunk, "5m", lo, hi)
                upsert_bars(db, [b for bl in got.values() for b in bl], provider.name)
                done += len(chunk)
            except ProviderError as exc:
                failed += len(chunk)
                if record:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            db.commit()
    else:
        for sym in todo:
            try:
                fetch_and_store(db, provider, sym, "5m", lo, hi, now)
                done += 1
            except ProviderError as exc:
                failed += 1
                if record:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
    db.commit()
    return {"backfilled": done, "failed": failed, "limit": limit, "batched": bool(getattr(provider, "prefers_many", False))}
