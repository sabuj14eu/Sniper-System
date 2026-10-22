"""One scan cycle. Reads the market through the provider, writes
ch_scan_runs / ch_candidates / ch_book_snapshots / ch_signals /
ch_signal_events / ch_alerts, and nothing else.

The order inside a cycle is the order of the laws:
  1. operator switch — a paused scanner records SKIPPED and reads nothing;
  2. clock gate — box clock and exchange serverTime agree, or SKIPPED;
  3. universe — the eligibility snapshot this run names;
  4. tickers + book tickers for the admitted pairs and the witnesses;
  5. witnesses — BTCUSDT/ETHUSDT candles fresh on every timeframe, or STALE
     and nothing qualifies; the market context is read from them;
  6. per pair: candles per timeframe (closed only, incremental), integrity
     (refusals, gaps, duplicates), freshness, metrics, families, levels,
     the live book, costs, gates A–E;
  7. score (ordering only), one setup per pair and direction, the daily
     new-setup limit;
  8. signals open or record a revision; events enqueue alerts; open
     signals are judged from the candles that closed since.

A cycle never raises: a fault is an INCOMPLETE run with the sentence,
and an INCOMPLETE run emits no alerts.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from cryptohunter import RULE, WITNESSES
from cryptohunter.alerts import control, enqueue
from cryptohunter.book import analyse as analyse_book, store as store_book
from cryptohunter.candles import fetch_and_store, find_gaps, load_candles
from cryptohunter.clock import aware, in_trading_window, session_of, two_clock_witnesses, utc_day
from cryptohunter.config import ensure_config_version, load_thresholds, load_universe_rule
from cryptohunter.costs import estimate as estimate_cost
from cryptohunter.families import compute_metrics, evaluate_all
from cryptohunter.gates import CONFLICT_REVIEW as G_CONFLICT, READY, run_gates
from cryptohunter.health import heartbeat_finish, heartbeat_start
from cryptohunter.indicators import zscores
from cryptohunter.levels import compute as compute_levels
from cryptohunter.market import context as market_context
from cryptohunter.models import ChCandidate, ChProviderEvent, ChScanRun, ChSignal, ChUniverse
from cryptohunter.provider.base import ProviderError
from cryptohunter.signals import TERMINAL, advance, new_setups_today, open_signal, open_signals
from cryptohunter.universe import admitted_symbols, build_universe

log = logging.getLogger("cryptohunter.scanner")

QUALIFIED, CANDIDATE, MISSED, WAIT_ENTRY, DUPLICATE, REJECTED, STALE_DATA = ("QUALIFIED", "CANDIDATE", "MISSED", "WAIT_ENTRY",
                                                                             "DUPLICATE_SETUP", "REJECTED", "STALE_DATA")
BLOCKED_DATA, WAITING_CONFIRMATION, GATE_FAIL, CONFLICT_REVIEW, DAY_LIMIT = ("BLOCKED_DATA", "WAITING_CONFIRMATION", "GATE_FAIL",
                                                                             "CONFLICT_REVIEW", "DAY_LIMIT")
WINDOWS = {"4h": timedelta(days=15), "1h": timedelta(days=6), "15m": timedelta(days=3), "5m": timedelta(days=2)}


def new_run_id(now: datetime, job: str = "scan") -> str:
    return f"{job}-{aware(now):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"


def recorder(db: Session, provider_name: str, run_id: str):
    def record(kind: str, endpoint: str = "", detail: str = "", http_status: int | None = None):
        db.add(ChProviderEvent(provider=provider_name, endpoint=(endpoint or "")[:120], kind=kind, http_status=http_status,
                               detail=str(detail)[:400], run_id=run_id))
        db.flush()
    return record


def data_label_of(provider) -> str:
    name = getattr(provider, "name", "")
    return "SYNTHETIC" if name == "synthetic" else "FIXTURE" if name == "fixture" else "LIVE" if name == "binance" else "UNKNOWN"


def fit_strings(obj) -> list[str]:
    from sqlalchemy import String

    clipped: list[str] = []
    for col in obj.__table__.columns:
        if isinstance(col.type, String) and col.type.length:
            v = getattr(obj, col.name, None)
            if isinstance(v, str) and len(v) > col.type.length:
                setattr(obj, col.name, v[:col.type.length])
                clipped.append(f"{col.name} clipped to {col.type.length}")
    return clipped


def _finish(db: Session, run: ChScanRun, hb, now: datetime, status: str, reason: str = "", counts: dict | None = None) -> ChScanRun:
    run.status, run.reason, run.finished_at = status, reason[:240], aware(now)
    if counts:
        run.counts = {**(run.counts or {}), **counts}
    db.commit()
    heartbeat_finish(db, hb, now, status, run.counts, reason, run.run_id)
    return run


def _row(run: ChScanRun, u: ChUniverse, family: str, direction: str, status: str, reason: str, session: str, evidence: dict, m, ctx: dict) -> ChCandidate:
    c = ChCandidate(run_id=run.run_id, symbol=u.symbol, family=family, direction=direction, status=status, reject_reason=(reason or "")[:240],
                    session=session, evidence=evidence, quote_volume_24h=u.quote_volume_24h, market_regime=ctx.get("regime") or "")
    if m is not None:
        c.price, c.data_ts, c.freshness, c.age_min = m.price, m.data_ts, m.freshness, m.age_min
        c.pct_change_24h, c.rvol, c.rvol_basis, c.spread_bps = m.pct_change_24h, m.rvol, m.rvol_basis, m.spread_bps
        c.atr_1h, c.atr_15m, c.atr_4h = m.atr_1h, m.atr_15m, m.atr_4h
        c.trend_4h, c.trend_1h, c.structure_15m, c.taker_buy_ratio = m.trend_4h, m.trend_1h, m.structure_15m, m.taker_buy_ratio
        if m.quote_volume_24h is not None:
            c.quote_volume_24h = m.quote_volume_24h
    clipped = fit_strings(c)
    if clipped:
        c.evidence = {**(c.evidence or {}), "clipped": clipped}
    return c


def _score(rows: list[ChCandidate], scfg: dict) -> None:
    scored = [c for c in rows if c.status in (QUALIFIED, MISSED, WAIT_ENTRY, CONFLICT_REVIEW, DAY_LIMIT)]
    if not scored:
        return
    z_rvol = zscores([c.rvol for c in scored])
    z_rr = zscores([c.rr_net for c in scored])
    z_depth = zscores([(((c.evidence or {}).get("book") or {}).get("bid_depth_quote") or 0) + (((c.evidence or {}).get("book") or {}).get("ask_depth_quote") or 0) for c in scored])
    raw = []
    for c, zr, zq, zd in zip(scored, z_rvol, z_rr, z_depth):
        align = (int(c.trend_4h == ("BULL" if c.direction == "BUY" else "BEAR")) + int(c.trend_1h == ("BULL" if c.direction == "BUY" else "BEAR"))) / 2
        raw.append(float(scfg.get("w_rvol", .3)) * (zr or 0) + float(scfg.get("w_rr_net", .3)) * (zq or 0) + float(scfg.get("w_depth", .2)) * (zd or 0)
                   + float(scfg.get("w_alignment", .2)) * align)
    order = sorted(range(len(scored)), key=lambda i: raw[i])
    n = len(scored)
    for rank, i in enumerate(order):
        scored[i].score = round(100.0 * (rank + 1) / n, 1) if n > 1 else 100.0


def run_scan(db: Session, provider, now: datetime, settings=None, cfg: dict | None = None, urule: dict | None = None, job: str = "scan") -> ChScanRun:
    from cryptohunter.settings import get_ch_settings

    s = settings or get_ch_settings()
    now = aware(now)
    cfg = cfg or load_thresholds(s.config_path)
    urule = urule or load_universe_rule(s.universe_path)
    config_version = ensure_config_version(db, cfg)
    ensure_config_version(db, urule, note="universe rule", kind="universe-rule", reason="tracked universe rule changed (config/crypto_universe.yaml)")
    run = ChScanRun(run_id=new_run_id(now, job), job=job, started_at=now, config_version=config_version, rule=RULE, status="RUNNING",
                    utc_day=utc_day(now), session=session_of(now, cfg.get("sessions")).get("name", ""),
                    provider={"name": provider.name, "market": getattr(provider, "market", ""), "delay_min": provider.delay_min, "calls": 0, "errors": 0})
    db.add(run)
    db.commit()
    hb = heartbeat_start(db, "scan", now, run.run_id)
    record = recorder(db, provider.name, run.run_id)
    calls0 = provider.calls_made()
    try:
        return _cycle(db, provider, now, s, cfg, urule, run, hb, record, calls0)
    except Exception as exc:  # noqa: BLE001 — the run row carries the fault; the loop lives
        log.exception("scan cycle fault")
        db.rollback()
        run = db.merge(run)
        run.provider = {**(run.provider or {}), "calls": provider.calls_made() - calls0}
        return _finish(db, run, hb, now, "INCOMPLETE", f"fault: {type(exc).__name__}: {str(exc)[:160]}")


def _fetch_all_tfs(db, provider, sym: str, now: datetime, record) -> tuple[dict, list[str]]:
    """Closed candles per timeframe (incremental). Returns ({tf: rows}, problems)."""
    out, problems = {}, []
    for tf, win in WINDOWS.items():
        rows, rep = fetch_and_store(db, provider, sym, tf, now - win, now)
        if rep.get("refused"):
            problems += rep["problems"]
            record("INTEGRITY", f"klines {sym} {tf}", "; ".join(rep["problems"][:3]))
        if rep.get("duplicates"):
            record("DUPLICATE", f"klines {sym} {tf}", f"{rep['duplicates']} candle(s) already stored — ignored, never updated")
        n_gaps, gaps = find_gaps(rows, tf)
        if n_gaps:
            problems.append(f"{tf}: {n_gaps} missing candle(s) in the window (first after {gaps[0]['after']})")
            record("GAP", f"klines {sym} {tf}", f"{n_gaps} missing candle(s); first after {gaps[0]['after']}")
        out[tf] = rows
    return out, problems


def _cycle(db, provider, now, s, cfg, urule, run, hb, record, calls0) -> ChScanRun:
    fcfg = cfg.get("freshness") or {}
    grace = float(fcfg.get("candle_grace_min", 3))
    session = run.session
    # 1. operator switch
    if control(db, "scanner_paused") == "on":
        return _finish(db, run, hb, now, "SKIPPED", "scanner paused by the operator (ch_controls scanner_paused=on)")
    # 2. clock gate
    st = provider.server_time()
    cw = two_clock_witnesses(now, st.server_time, float(fcfg.get("clock_skew_limit_s", 5)))
    run.witness = {"clock": cw.as_dict()}
    if cw.state != "OK":
        record("CLOCK_SKEW" if cw.state == "SKEW" else "CLOCK_UNKNOWN", "/api/v3/time", cw.reason)
        return _finish(db, run, hb, now, "SKIPPED", cw.reason)
    # 3. universe
    try:
        uinfo = build_universe(db, provider, now, urule, record, max_age_h=float(s.universe_every_h))
    except ProviderError as exc:
        record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        return _finish(db, run, hb, now, "INCOMPLETE", f"universe: {exc.kind}: {exc.detail}"[:240])
    run.universe_snapshot_id = uinfo["snapshot_id"]
    uni = admitted_symbols(db, uinfo["snapshot_id"])
    max_universe = int((cfg.get("limits") or {}).get("max_universe", 60))
    uni = uni[:max_universe]
    urows = {u.symbol: u for u in uni}
    counts = {"universe_rows": uinfo.get("rows"), "universe_admitted": uinfo.get("admitted"), "evaluated_universe": len(uni)}
    # 4. tickers + book tickers
    want = sorted({u.symbol for u in uni} | set(WITNESSES))
    try:
        tickers = {t.symbol: t for t in provider.tickers_24h(want)}
        books = {b.symbol: b for b in provider.book_tickers(None)}
    except ProviderError as exc:
        record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        return _finish(db, run, hb, now, "INCOMPLETE", f"tickers: {exc.kind}: {exc.detail}"[:240], counts)
    counts["tickers"], counts["book_tickers"] = len(tickers), len(books)
    # 5. witnesses
    wit_candles, wit = {}, {}
    stale_reason = ""
    for w in WITNESSES:
        try:
            tfs, problems = _fetch_all_tfs(db, provider, w, now, record)
        except ProviderError as exc:
            record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            return _finish(db, run, hb, now, "INCOMPLETE", f"witness {w}: {exc.kind}: {exc.detail}"[:240], counts)
        wit_candles[w] = tfs
        c5 = tfs.get("5m") or []
        if not c5:
            wit[w] = {"state": "UNKNOWN", "age_min": None}
            stale_reason = stale_reason or f"witness {w} has no closed 5m candle"
            continue
        age = round((now - (aware(c5[-1].open_time) + timedelta(minutes=5))).total_seconds() / 60, 1)
        ok = age <= 5 + grace
        wit[w] = {"state": "LIVE" if ok else "STALE", "age_min": age, "limit_min": 5 + grace, "last_open": aware(c5[-1].open_time).isoformat(),
                  "book": books.get(w).spread_bps if books.get(w) else None, "problems": problems[:3]}
        if not ok:
            stale_reason = stale_reason or f"witness {w}'s last closed 5m candle is {age} min old (limit {5 + grace})"
        if books.get(w) is None:
            stale_reason = stale_reason or f"witness {w} has no book ticker"
    run.witness = {**run.witness, "feed": wit}
    if stale_reason:
        record("WITNESS_STALE", "klines", stale_reason)
        return _finish(db, run, hb, now, "STALE", stale_reason + " — a stale feed qualifies nothing", counts)
    ctx = market_context(wit_candles, now, cfg.get("context") or {})
    run.witness = {**run.witness, "market": ctx}
    run.data_ts = min(aware(wit_candles[w]["5m"][-1].open_time) + timedelta(minutes=5) for w in WITNESSES)
    # 6. per pair
    data_label = data_label_of(provider)
    rows: list[ChCandidate] = []
    rejected: dict[str, int] = {}
    gate_counts = {"ready": 0, "blocked_data": 0, "waiting_confirmation": 0, "gate_fail": 0, "conflict_review": 0}
    min_c = fcfg.get("min_candles") or {}
    ccfg = cfg.get("costs") or {}
    gcfg = cfg.get("gates") or {}
    data_ts_max = run.data_ts
    for u in uni:
        sym = u.symbol
        try:
            if sym in wit_candles:
                tfs, problems = wit_candles[sym], []
            else:
                tfs, problems = _fetch_all_tfs(db, provider, sym, now, record)
        except ProviderError as exc:
            record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            rows.append(_row(run, u, "—", "—", REJECTED, f"provider: {exc.kind}: {exc.detail}", session, {}, None, ctx))
            rejected["provider"] = rejected.get("provider", 0) + 1
            continue
        m = compute_metrics(sym, tfs["4h"], tfs["1h"], tfs["15m"], tfs["5m"], tickers.get(sym), books.get(sym), cfg, now)
        base_ev = {"rule": RULE, "config_version": run.config_version, "metrics": m.as_dict(), "market": ctx, "clock": cw.as_dict(),
                   "universe": {"snapshot_id": uinfo["snapshot_id"], "quote_volume_24h": u.quote_volume_24h, "spread_bps": u.spread_bps,
                                "history_days": u.history_days, "tick_size": u.tick_size, "reason": u.reason},
                   "candles": {tf: {"n": len(rs), "first": aware(rs[0].open_time).isoformat() if rs else None,
                                    "last": aware(rs[-1].open_time).isoformat() if rs else None} for tf, rs in tfs.items()},
                   "source": provider.name, "data_label": data_label}
        if problems:
            rows.append(_row(run, u, "—", "—", REJECTED, problems[0], session, {**base_ev, "problems": problems[:5]}, m, ctx))
            rejected["candle integrity"] = rejected.get("candle integrity", 0) + 1
            continue
        short = [f"{tf} {len(tfs[tf])}<{int(min_c.get(tf, 0))}" for tf in tfs if len(tfs[tf]) < int(min_c.get(tf, 0))]
        if short:
            rows.append(_row(run, u, "—", "—", REJECTED, f"too few closed candles: {', '.join(short)}", session, base_ev, m, ctx))
            rejected["history"] = rejected.get("history", 0) + 1
            continue
        if m.freshness != "LIVE":
            why = f"last closed 5m candle is {m.age_min} min old (limit {5 + grace})" if m.age_min is not None else "no closed 5m candle"
            rows.append(_row(run, u, "—", "—", STALE_DATA, why, session, base_ev, m, ctx))
            rejected["stale data"] = rejected.get("stale data", 0) + 1
            continue
        if m.data_ts and m.data_ts > data_ts_max:
            data_ts_max = m.data_ts
        results = evaluate_all(cfg, m)
        all_fams = [r.as_dict() for r in results]
        passed = [r for r in results if r.passed]
        if not passed:
            best = max(results, key=lambda r: sum(1 for c in r.conditions if c["passed"]))
            failing = next((c["name"] for c in best.conditions if not c["passed"]), "conditions")
            rows.append(_row(run, u, best.family, best.direction, CANDIDATE, f"failed: {failing}", session, {**base_ev, "family": best.as_dict(), "all_families": all_fams}, m, ctx))
            continue
        for r in passed:
            lv = compute_levels(r.direction, r, m.price, m.atr_1h, u.tick_size, cfg.get("levels") or {})
            ev = {**base_ev, "family": r.as_dict(), "all_families": all_fams, "levels": lv.as_dict()}
            status = QUALIFIED if lv.status == "OK" else MISSED if lv.status == "MISSED" else WAIT_ENTRY if lv.status == "WAIT" else REJECTED
            reason = lv.reason
            if status == QUALIFIED:
                # the live book, the cost estimate and gates A–E — only for rows that would otherwise qualify
                book = {"status": "UNAVAILABLE", "why": "not fetched"}
                depth = None
                try:
                    depth = provider.depth(sym, 100)
                    book = analyse_book(depth, float(gcfg.get("depth_band_pct", 0.5)))
                    # 2026-10-22: the age is measured ON THE PROVIDER'S CLOCK at the moment of the fetch — the cycle's `now` is
                    # minutes older than the fetch and gave NEGATIVE ages (-21 s), which `<= max` waved through. The gate reads
                    # this number; a missing or negative age is not fresh.
                    eval_at = aware(provider.wall_now()) if hasattr(provider, "wall_now") else datetime.now(timezone.utc)
                    book["evaluated_at"] = eval_at.isoformat()
                    book["age_s"] = round((eval_at - datetime.fromisoformat(book["fetched_at"])).total_seconds(), 1) if book.get("fetched_at") else None
                    store_book(db, sym, book, provider.name, run.run_id, depth.received_at or now)
                except ProviderError as exc:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
                    book = {"status": "UNAVAILABLE", "why": f"{exc.kind}: {exc.detail[:80]}"}
                cost = estimate_cost(r.direction, lv.order_type, lv.entry, lv.sl, lv.tp1, lv.tp2, m.spread_bps, depth, ccfg.get("risk_budget_quote"), ccfg)
                gres = run_gates(r, r.direction, m, lv, cost, book, ctx, cw.as_dict(), data_label, now, cfg)
                ev.update({"book": book, "cost": cost.as_dict(), "gates": gres})
                if gres["verdict"] != READY:
                    status = {"BLOCKED_DATA": BLOCKED_DATA, "WAITING_CONFIRMATION": WAITING_CONFIRMATION, G_CONFLICT: CONFLICT_REVIEW}.get(gres["verdict"], GATE_FAIL)
                    reason = gres["reason"]
                gate_counts[gres["verdict"].lower()] += 1
                row = _row(run, u, r.family, r.direction, status, reason, session, ev, m, ctx)
                row.rr_net = cost.rr_net if cost.status == "OK" else None
            else:
                row = _row(run, u, r.family, r.direction, status, reason, session, ev, m, ctx)
            row.entry, row.sl, row.tp1, row.tp2, row.rr, row.r_value, row.order_type = lv.entry, lv.sl, lv.tp1, lv.tp2, lv.rr, lv.r, lv.order_type
            rows.append(row)
            if status == REJECTED:
                rejected["levels"] = rejected.get("levels", 0) + 1
    # 7. score, one setup per pair and direction, the daily limit
    _score(rows, cfg.get("score") or {})
    best_by_key: dict[tuple[str, str], ChCandidate] = {}
    for c in rows:
        if c.status != QUALIFIED:
            continue
        k = (c.symbol, c.direction)
        if k not in best_by_key or (c.score or 0) > (best_by_key[k].score or 0):
            best_by_key[k] = c
    for c in rows:
        if c.status == QUALIFIED and best_by_key[(c.symbol, c.direction)] is not c:
            c.status, c.reject_reason = DUPLICATE, f"superseded by {best_by_key[(c.symbol, c.direction)].family} (higher score)"
    day = utc_day(now)
    day_limit = int((cfg.get("limits") or {}).get("max_new_setups_per_utc_day", 0) or 0)   # 0 = no limit (Shyam, 2026-10-22)
    existing_ids = {s_.signal_id for s_ in db.query(ChSignal).filter(ChSignal.utc_day == day, ChSignal.data_source == provider.name).all()}
    budget = None if day_limit <= 0 else max(0, day_limit - len(existing_ids))   # the ALERT cap is separate and unchanged (alerts.enqueue)
    from cryptohunter.signals import signal_id as _sid

    for c in sorted([c for c in rows if c.status == QUALIFIED], key=lambda c: -(c.score or 0)):
        fam = (c.evidence or {}).get("family") or {}
        sid = _sid(day, c.symbol, c.family, c.direction, float(fam.get("level") if fam.get("level") is not None else c.entry))
        if sid in existing_ids:
            continue                       # the same setup seen again: it already holds its place
        if budget is not None and budget <= 0:
            c.status, c.reject_reason = DAY_LIMIT, f"the day's new-setup limit ({day_limit} per UTC day) is reached — recorded, not written as a signal"
            continue
        if budget is not None:
            budget -= 1
        existing_ids.add(sid)
    db.add_all(rows)
    db.flush()
    counts["quality_gates"] = gate_counts
    counts.update({"evaluated": len(rows), **{k: sum(1 for c in rows if c.status == v) for k, v in
                                               (("qualified", QUALIFIED), ("blocked_data", BLOCKED_DATA), ("waiting_confirmation", WAITING_CONFIRMATION),
                                                ("gate_fail", GATE_FAIL), ("conflict_review", CONFLICT_REVIEW), ("missed", MISSED), ("wait_entry", WAIT_ENTRY),
                                                ("candidates", CANDIDATE), ("duplicates", DUPLICATE), ("stale", STALE_DATA), ("rejected", REJECTED),
                                                ("day_limit", DAY_LIMIT))}, "rejected_by": rejected, "market": {"regime": ctx["regime"], "sudden": ctx["sudden"]}})
    # 8. signals and alerts
    ok_window, why_window = in_trading_window(now, cfg.get("trading_windows"))
    eligible, block = ok_window, "" if ok_window else why_window
    if provider.name == "synthetic" and not getattr(s, "alert_on_synthetic", False):
        eligible, block = False, "synthetic market — fabricated prices are never alerted"
    elif data_label not in ("LIVE", "SYNTHETIC", "FIXTURE"):
        eligible, block = False, f"data label {data_label} — not verified"
    lcfg = cfg.get("levels") or {}
    alert_counts = {"pending": 0, "capped": 0, "duplicate": 0, "skipped": 0, "suppressed": 0}
    events = 0
    for c in rows:
        c.evidence = {**(c.evidence or {}), "freshness": {"candle_close": aware(c.data_ts).isoformat() if c.data_ts else None, "created_at": now.isoformat(),
                                                          "age_min": c.age_min, "label": data_label, "provider": provider.name}}
        if c.status != QUALIFIED:
            continue
        famcfg = (cfg.get("families") or {}).get(c.family) or {}
        b = (c.evidence or {}).get("book") or {}
        book_age = b.get("age_s")             # the age the gate judged, on the provider's clock (never recomputed against `now`)
        sig, ev = open_signal(db, c, run.run_id, day, session, eligible, block, provider.name, data_label, run.config_version, uinfo["snapshot_id"], now,
                              famcfg, lcfg, urows[c.symbol].tick_size, book_age)
        c.signal_id = sig.signal_id
        if ev is not None:
            events += 1
            for k, v in enqueue(db, sig, ev, now, s).items():
                alert_counts[k] += v
    # lifecycle of every open signal, from the 5m candles that closed since its trigger candle
    for sig in open_signals(db):
        rows5 = load_candles(db, sig.symbol, "5m", aware(sig.qualified_at) - timedelta(minutes=5), now)
        if not rows5 or sig.symbol not in urows:
            try:
                rows5, _ = fetch_and_store(db, provider, sig.symbol, "5m", aware(sig.qualified_at) - timedelta(minutes=5), now)
            except ProviderError as exc:
                record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        after = [c for c in rows5 if aware(c.open_time) >= aware(sig.qualified_at) and aware(c.open_time) + timedelta(minutes=5) <= now]
        ev = advance(db, sig, after, run.run_id, now)
        if ev is not None:
            events += 1
            for k, v in enqueue(db, sig, ev, now, s).items():
                alert_counts[k] += v
    counts.update({"signal_events": events, "alerts": alert_counts, "open_signals": len(open_signals(db))})
    run.data_ts = data_ts_max
    run.provider = {**(run.provider or {}), "calls": provider.calls_made() - calls0, "weight_used_1m": provider.weight_used(),
                    "errors": db.query(ChProviderEvent).filter_by(run_id=run.run_id).count()}
    return _finish(db, run, hb, now, "COMPLETE", "", counts)
