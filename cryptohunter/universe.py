"""The eligibility snapshot: every USDT-quoted Binance SPOT pair with the
numbers that admitted or excluded it, under the tracked rule, stored
with a snapshot id that each scan run names. A replay never uses today's
list for a past date (replay.py builds its own from stored history).
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from cryptohunter.candles import upsert_candles
from cryptohunter.clock import aware
from cryptohunter.models import ChCandle, ChUniverse
from cryptohunter.provider.base import ProviderError

LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def is_leveraged_token(base: str) -> bool:
    b = base.upper()
    return any(b.endswith(s) and len(b) > len(s) for s in LEVERAGED_SUFFIXES)


def fetch_tickers(provider, symbols: list[str], record=None) -> list:
    """24h tickers for `symbols` through the batched `symbols` form; when the exchange refuses a batch with 400 (-1100 or
    -1121) the sanitized request and the exchange's answer are recorded and the DOCUMENTED unbatched form (every ticker,
    weight 80, filtered locally) answers instead — the same endpoint, no validation bypassed, the fault on the ledger."""
    try:
        return provider.tickers_24h(symbols)
    except ProviderError as exc:
        if exc.http_status != 400 or exc.kind not in ("INVALID_SYMBOL", "HTTP_ERROR"):
            raise
        if record:
            record(exc.kind, exc.endpoint, f"batched symbols refused — {exc.detail[:300]}; falling back to the unbatched ticker call (weight 80)", 400)
        want = set(symbols)
        return [t for t in provider.tickers_24h(None) if t.symbol in want]


def latest_snapshot(db: Session) -> tuple[str | None, datetime | None, str]:
    r = db.query(ChUniverse.snapshot_id, ChUniverse.built_at, ChUniverse.rule).order_by(ChUniverse.built_at.desc()).first()
    return (r[0], aware(r[1]), r[2]) if r else (None, None, "")


def admitted_symbols(db: Session, snapshot_id: str) -> list[ChUniverse]:
    return (db.query(ChUniverse).filter(ChUniverse.snapshot_id == snapshot_id, ChUniverse.admitted.is_(True))
            .order_by(ChUniverse.quote_volume_24h.desc().nulls_last()).all())


def snapshot_hash(symbols: list[str], rule_version: str) -> str:
    return hashlib.sha1(("|".join(sorted(symbols)) + rule_version).encode()).hexdigest()[:10]


def build_universe(db: Session, provider, now: datetime, rule: dict, record=None, force: bool = False,
                   max_age_h: float = 6.0) -> dict:
    """Rebuild when the latest snapshot is older than `max_age_h`, was built by another provider, or `force`."""
    now = aware(now)
    # the tag carries the RULE VERSION: a changed rule builds a NEW snapshot at the next scan; the old rows stay as they were
    tag = f"{rule.get('rule', 'crypto-universe-v1')}@{provider.name}@{rule.get('version', '')}"
    sid, built, rtag = latest_snapshot(db)
    if sid and not force and rtag == tag and built and (now - built) < timedelta(hours=max_age_h):
        adm = db.query(ChUniverse).filter(ChUniverse.snapshot_id == sid, ChUniverse.admitted.is_(True)).count()
        if adm > 0:
            return {"snapshot_id": sid, "existing": True, "built_at": built.isoformat(), "admitted": adm,
                    "rows": db.query(ChUniverse).filter(ChUniverse.snapshot_id == sid).count(), "built_by": tag}
    infos = provider.exchange_info()
    quotes = set(rule.get("quote_assets") or ["USDT"])
    ex_bases = set(rule.get("exclude_bases") or [])
    ex_tokenized = set(rule.get("exclude_bases_tokenized_stocks") or [])
    ex_syms = set(rule.get("exclude_symbols") or [])
    witnesses = set(rule.get("witnesses") or [])
    rows: dict[str, dict] = {}
    for s in infos:
        if s.quote not in quotes:
            continue
        why = ""
        if s.status != str(rule.get("require_status", "TRADING")):
            why = f"status {s.status} — not TRADING"
        elif rule.get("require_spot_allowed", True) and s.spot_allowed is False:
            why = "spot trading not allowed"
        elif rule.get("exclude_leveraged_tokens", True) and is_leveraged_token(s.base):
            why = "leveraged token (UP/DOWN/BULL/BEAR) — excluded"
        elif s.base in ex_bases:
            why = f"base {s.base} excluded (stablecoin / fiat / wrapped twin)"
        elif s.base in ex_tokenized:
            why = f"base {s.base} excluded (tokenized stock — an equity tracker, not a crypto asset)"
        elif s.symbol in ex_syms:
            why = "symbol on the exclusion list"
        rows[s.symbol] = {"info": s, "why": why, "ticker": None, "book": None, "history_days": None}
    if not rows:
        raise ProviderError("EMPTY", "no USDT-quoted spot symbols in exchangeInfo", "/api/v3/exchangeInfo")
    # every candidate is validated against Binance's own symbol pattern BEFORE its ticker, candles or book are asked for;
    # an offender is excluded with the reason, never sent (error -1100 is the exchange naming that pattern)
    from cryptohunter.provider.binance import invalid_symbols

    for sym in invalid_symbols([s_ for s_, r in rows.items() if not r["why"]]):
        rows[sym]["why"] = "symbol outside Binance's symbols pattern [A-Z0-9-_.]{1,20} — excluded, never requested"
        if record:
            record("INVALID_SYMBOL", "universe", f"{sym!r} fails the symbols pattern; excluded")
    live = [sym for sym, r in rows.items() if not r["why"]]
    tickers = {t.symbol: t for t in fetch_tickers(provider, live, record)}
    books = {b.symbol: b for b in provider.book_tickers(None)}
    min_qv = float(rule.get("min_quote_volume_24h", 20_000_000))
    max_spread = float(rule.get("max_spread_bps", 10))
    max_age = float(rule.get("max_data_age_min", 15))
    min_hist = int(rule.get("min_history_days", 60))
    max_universe = int(rule.get("max_universe", 60))
    ranked = sorted(live, key=lambda s: (tickers[s].quote_volume or 0) if s in tickers else 0, reverse=True)
    # history is checked for the pairs that could be admitted: the liquid top plus the witnesses
    check_hist = [s for s in ranked if s in tickers and (tickers[s].quote_volume or 0) >= min_qv][: max_universe + 10]
    for w in witnesses:
        if w in rows and w not in check_hist:
            check_hist.append(w)
    hist_fetched = 0
    for sym in check_hist:
        n_stored = db.query(func.count(ChCandle.id)).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").scalar() or 0
        if n_stored < min_hist + 1:
            try:
                got = provider.klines(sym, "1d", None, None, min(1000, max(min_hist + 5, 70)))
                upsert_candles(db, got, provider.name, now)
                hist_fetched += 1
            except ProviderError as exc:
                if record:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        first = db.query(func.min(ChCandle.open_time)).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").scalar()
        n_stored = db.query(func.count(ChCandle.id)).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").scalar() or 0
        rows[sym]["history_days"] = round((now - aware(first)).total_seconds() / 86400, 1) if first else 0.0
        rows[sym]["history_n"] = n_stored
    db.flush()
    snapshot_id = f"uni-{now:%Y%m%d-%H%M%S}"
    admitted_syms: list[str] = []
    out_rows: list[ChUniverse] = []
    for sym in ranked + [s for s in rows if s not in live]:
        r = rows[sym]
        info, t, b = r["info"], tickers.get(sym), books.get(sym)
        why = r["why"]
        dq = "OK"
        spread = b.spread_bps if b else None
        age_min = round((now - aware(t.close_time)).total_seconds() / 60, 1) if (t and t.close_time) else None
        if not why:
            if t is None:
                why, dq = "no 24h ticker served", "NO_TICKER"
            elif t.quote_volume is None or t.quote_volume < min_qv:
                why = f"24h quote volume {(t.quote_volume or 0) / 1e6:.1f}M below {min_qv / 1e6:.0f}M"
            elif b is None or spread is None:
                why, dq = "no book ticker (spread unknown)", "NO_BOOK"
            elif spread > max_spread:
                why = f"spread {spread} bps above {max_spread}"
            elif age_min is not None and age_min > max_age:
                why, dq = f"ticker data {age_min} min old (max {max_age}) — STALE", "STALE"
            elif r["history_days"] is None:
                why = "history not checked (below the liquidity rank)"
            elif r["history_days"] < min_hist:
                why = f"only {r['history_days']} days of history (min {min_hist})"
            elif len(admitted_syms) >= max_universe and sym not in witnesses:
                why = f"beyond the {max_universe} most liquid admitted pairs"
        admitted = not why
        if admitted:
            admitted_syms.append(sym)
        out_rows.append(ChUniverse(
            snapshot_id=snapshot_id, built_at=now, symbol=sym, base=info.base, quote=info.quote, market=getattr(provider, "market", "BINANCE_SPOT"),
            status=info.status, spot_allowed=info.spot_allowed, tick_size=info.tick_size, step_size=info.step_size,
            min_notional=info.min_notional, last_price=t.last_price if t else None, quote_volume_24h=t.quote_volume if t else None,
            base_volume_24h=t.base_volume if t else None, n_trades_24h=t.n_trades if t else None, spread_bps=spread,
            volatility_24h_pct=round((t.high - t.low) / t.last_price * 100, 3) if (t and t.high and t.low and t.last_price) else None,
            history_days=r["history_days"], last_data_ts=t.close_time if t else None, data_quality=dq, admitted=admitted,
            reason=(why or "admitted")[:200], witness=sym in witnesses, rule=tag, rule_version=rule.get("version", "")))
    db.add_all(out_rows)
    db.commit()
    return {"snapshot_id": snapshot_id, "existing": False, "built_at": now.isoformat(), "rows": len(out_rows),
            "admitted": len(admitted_syms), "built_by": tag, "history_fetched": hist_fetched,
            "hash": snapshot_hash(admitted_syms, rule.get("version", ""))}
