"""One scan cycle. Reads the market through the provider, writes
sh_scan_runs / sh_candidates / sh_signals / sh_signal_events /
sh_alerts, and nothing else.

The order inside a cycle is the order of the laws:
  1. clock gate — two witnesses agree on the session tier, or SKIPPED;
  2. snapshot — SPY and QQQ fresh within delay + one slot + grace, or STALE and
     nothing qualifies;
  3. coarse filter on the snapshot (time-of-day RVOL or |Δ%|);
  4. bars for the survivors, integrity-checked, closed only; a symbol
     with a broken bar is REJECTED with the sentence;
  5. families report every condition with its value;
  6. levels from trigger / structure / ATR, chase guard, stop bounds;
  7. score (ordering only), one setup per symbol and direction;
  8. signals open or update, events enqueue alerts (regular session
     only), active signals are judged from the bars that closed since.

A cycle never raises: a fault is an INCOMPLETE run with the sentence,
and an INCOMPLETE run emits no alerts.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from stockhunter import RULE, WITNESSES
from stockhunter.bars import day_window, fetch_and_store, load_bars, regular_only
from stockhunter.clock import (CLOSED, PRE_MARKET, REGULAR, UNKNOWN, aware, calendar_state, previous_trading_day,
                               session_bounds, slot_of, slots_of, trading_days_back, two_witnesses)
from stockhunter.config import ensure_config_version, load_thresholds, load_universe_rule
from stockhunter.families import compute_metrics, evaluate_all
from stockhunter.health import heartbeat_finish, heartbeat_start
from stockhunter.indicators import default_cum_fraction, zscores
from stockhunter.levels import compute as compute_levels
from stockhunter.levels import compute_limit
from stockhunter.families import LIMIT_FAMILIES
from stockhunter.gates import READY, run_gates
from stockhunter.models import ShBar, ShCandidate, ShProviderEvent, ShScanRun, ShUniverse
from stockhunter.provider.base import ProviderError
from stockhunter.signals import active_signals, advance, open_signal, reclassify_closed_legacy, session_is_over
from stockhunter.universe import UniverseTooBig, admitted_symbols, build_universe, load_profile
from stockhunter.alerts import enqueue

log = logging.getLogger("stockhunter.scanner")

QUALIFIED, CANDIDATE, MISSED, DUPLICATE, REJECTED, STALE_DATA = (
    "QUALIFIED", "CANDIDATE", "MISSED", "DUPLICATE_SETUP", "REJECTED", "STALE_DATA")
CONFLICT_REVIEW, EVENT_RISK = "CONFLICT_REVIEW", "EVENT_RISK"      # 5.179 — gate F verdicts; neither reaches a signal
BLOCKED_DATA, WAITING_CONFIRMATION, GATE_FAIL = "BLOCKED_DATA", "WAITING_CONFIRMATION", "GATE_FAIL"   # 5.182 — gates A–E
CATALYST_NA = "NEWS NOT VERIFIED · EARNINGS DATA UNAVAILABLE"   # 5.177: the words the plan requires until the collector ships


def new_run_id(now: datetime, job: str = "scan") -> str:
    return f"{job}-{aware(now):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"


def recorder(db: Session, provider_name: str, run_id: str):
    def record(kind: str, endpoint: str = "", detail: str = "", http_status: int | None = None):
        db.add(ShProviderEvent(provider=provider_name, endpoint=endpoint[:120], kind=kind, http_status=http_status,
                               detail=str(detail)[:400], run_id=run_id))
        db.flush()
    return record


def _finish(db: Session, run: ShScanRun, hb, now: datetime, status: str, reason: str = "", counts: dict | None = None):
    run.status = status
    run.reason = reason[:240]
    run.finished_at = aware(now)
    if counts:
        run.counts = {**(run.counts or {}), **counts}
    db.commit()
    heartbeat_finish(db, hb, now, status, run.counts, reason, run.run_id)
    return run


def _score(rows: list[ShCandidate], scfg: dict) -> None:
    scored = [c for c in rows if c.status in (QUALIFIED, MISSED)]
    if not scored:
        return
    z_rvol = zscores([c.rvol for c in scored])
    z_pct = zscores([abs(c.pct_change) if c.pct_change is not None else None for c in scored])
    z_dol = zscores([c.dollar_volume_today for c in scored])
    raw = []
    for c, zr, zp, zd in zip(scored, z_rvol, z_pct, z_dol):
        confirm = (int(bool(c.confirmed_1h)) + int(bool(c.confirmed_1d))) / 2
        rr = min(c.rr or 0.0, 3.0) / 3.0
        raw.append(float(scfg.get("w_rvol", .35)) * (zr or 0) + float(scfg.get("w_pct", .25)) * (zp or 0)
                   + float(scfg.get("w_dollar", .15)) * (zd or 0) + float(scfg.get("w_confirm", .15)) * confirm
                   + float(scfg.get("w_rr", .10)) * rr)
    order = sorted(range(len(scored)), key=lambda i: raw[i])
    n = len(scored)
    for rank, i in enumerate(order):
        scored[i].score = round(100.0 * (rank + 1) / n, 1) if n > 1 else 100.0


def run_scan(db: Session, provider, now: datetime, settings=None, cfg: dict | None = None,
             urule: dict | None = None, job: str = "scan") -> ShScanRun:
    from stockhunter.settings import get_sh_settings

    s = settings or get_sh_settings()
    now = aware(now)
    cfg = cfg or load_thresholds(s.config_path)
    urule = urule or load_universe_rule(s.universe_path)
    config_version = ensure_config_version(db, cfg)
    # 5.181: RUNNING until _finish names the outcome — before, a run in flight read INCOMPLETE from birth and the
    # verification could not tell a 40-second scan from a crash (the 18:17Z "failure" was a scan still running).
    run = ShScanRun(run_id=new_run_id(now, job), job=job, started_at=now, config_version=config_version, rule=RULE, status="RUNNING",
                    provider={"name": provider.name, "delay_min": provider.delay_min, "calls": 0, "errors": 0,
                              "feed": getattr(provider, "feed", None), "feed_note": getattr(provider, "feed_note", None)})
    db.add(run)
    db.commit()
    hb = heartbeat_start(db, "scan", now, run.run_id)
    record = recorder(db, provider.name, run.run_id)
    calls0 = provider.calls_made()
    delay = int(provider.delay_min)
    try:
        return _cycle(db, provider, now, s, cfg, urule, run, hb, record, delay, calls0)
    except Exception as exc:  # noqa: BLE001 — the run row carries the fault; the loop lives
        log.exception("scan cycle fault")
        db.rollback()
        run = db.merge(run)
        run.provider = {**(run.provider or {}), "calls": provider.calls_made() - calls0}
        return _finish(db, run, hb, now, "INCOMPLETE", f"fault: {type(exc).__name__}: {str(exc)[:160]}")


def _cycle(db, provider, now, s, cfg, urule, run, hb, record, delay, calls0) -> ShScanRun:
    # 1. clock gate
    try:
        ms = provider.market_status()
    except ProviderError as exc:
        record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        ms = None
    cal = calendar_state(now)
    w = two_witnesses(cal, ms.market if ms else None, ms.early_hours if ms else None, ms.after_hours if ms else None)
    run.witness = {"calendar": cal.as_dict(), "provider_market": ms.market if ms else None, "agree": w["agree"],
                   "state": w["state"], "reason": w["reason"]}
    run.tier = w["state"]
    run.session_date = cal.session_date
    if w["state"] == UNKNOWN:
        record("WITNESS_DISAGREE", "", w["reason"])
        return _finish(db, run, hb, now, "SKIPPED", w["reason"])
    if w["state"] == CLOSED:
        return _finish(db, run, hb, now, "SKIPPED", f"market closed ({cal.reason})")
    tier = w["state"]
    sd = cal.session_date

    # 2. universe
    try:
        uinfo = build_universe(db, provider, sd, urule, record)
    except UniverseTooBig as exc:
        return _finish(db, run, hb, now, "SKIPPED", str(exc))
    except ProviderError as exc:
        record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        return _finish(db, run, hb, now, "INCOMPLETE", f"universe: {exc.detail}")
    uni = admitted_symbols(db, sd)
    urows = {u.symbol: u for u in uni}
    counts = {"universe": len(uni), "universe_rows": uinfo.get("rows")}

    # 3. snapshot + witnesses
    try:
        if getattr(provider, "prefers_many", False):
            want = [u.symbol for u in uni] + list(WITNESSES)
            snaps = {sn.symbol: sn for sn in provider.snapshot_all(want)}
        else:
            snaps = {sn.symbol: sn for sn in provider.snapshot_all()}
    except ProviderError as exc:
        record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
        return _finish(db, run, hb, now, "INCOMPLETE", f"snapshot: {exc.detail}", counts)
    counts["snapshot"] = len(snaps)
    # A witness price that comes from a CLOSED 5-minute bar is up to one
    # slot older than the delay before it is late (5.164: the first box
    # run read "SPY 19.8 min old, limit 18" and never completed a cycle).
    grace = float((cfg.get("freshness") or {}).get("witness_grace_min", 3))
    wit_limit = delay + 5 + grace
    wit = {}
    stale_reason = ""
    for sym in WITNESSES:
        sn = snaps.get(sym)
        if sn is None or sn.price_ts is None:
            wit[sym] = {"age_min": None, "state": "UNKNOWN"}
            stale_reason = stale_reason or f"witness {sym} missing from the snapshot"
            continue
        age = round((now - aware(sn.price_ts)).total_seconds() / 60, 1)
        ok = age <= wit_limit
        wit[sym] = {"age_min": age, "limit_min": wit_limit, "state": "LIVE" if ok else "STALE",
                    "price_ts": aware(sn.price_ts).isoformat()}
        if not ok:
            stale_reason = stale_reason or f"witness {sym} is {age} min old (limit {wit_limit})"
    run.witness = {**run.witness, "feed": wit}
    if stale_reason:
        record("WITNESS_STALE", "snapshot", stale_reason)
        return _finish(db, run, hb, now, "STALE", stale_reason + " — a stale feed qualifies nothing", counts)
    run.data_ts = min(aware(snaps[w_].price_ts) for w_ in WITNESSES)

    # 4. coarse filter
    ccfg = cfg.get("coarse") or {}
    min_pct = float(ccfg.get("min_abs_pct_change", 2.0))
    min_rvol = float(ccfg.get("min_rvol", 1.5))
    nslots = slots_of(sd)
    survivors = []
    # Why a symbol fell at the coarse filter, counted (5.174: a pre-market run read "coarse_pass 0 of
    # 1,761" and nothing said whether no symbol moved or no symbol had a price).
    coarse = {"no_snapshot": 0, "no_price": 0, "no_prev_close": 0, "no_volume": 0, "below_both": 0,
              "max_abs_pct": None, "max_rvol": None, "min_abs_pct_change": min_pct, "min_rvol": min_rvol}
    for u in uni:
        sn = snaps.get(u.symbol)
        if sn is None:
            coarse["no_snapshot"] += 1
            continue
        if sn.price is None:
            coarse["no_price"] += 1
            continue
        if not sn.prev_close:
            coarse["no_prev_close"] += 1
            continue
        if sn.day_volume is None:
            coarse["no_volume"] += 1
            continue
        pct = (sn.price - sn.prev_close) / sn.prev_close * 100
        if tier == REGULAR:
            ref = aware(sn.price_ts) if sn.price_ts else now - timedelta(minutes=delay)
            slot = slot_of(ref - timedelta(minutes=1), sd)
        else:
            slot = None
        expected = None
        if tier == REGULAR and slot is not None and u.avg_shares_20d:
            expected = u.avg_shares_20d * default_cum_fraction(slot, nslots)
        elif u.avg_shares_20d:
            expected = u.avg_shares_20d
        rv = (sn.day_volume / expected) if expected else None
        if coarse["max_abs_pct"] is None or abs(pct) > coarse["max_abs_pct"]:
            coarse["max_abs_pct"] = round(abs(pct), 2)
        if rv is not None and (coarse["max_rvol"] is None or rv > coarse["max_rvol"]):
            coarse["max_rvol"] = round(rv, 2)
        if abs(pct) >= min_pct or (rv is not None and rv >= min_rvol):
            survivors.append((u, sn, pct, rv or 0.0))
        else:
            coarse["below_both"] += 1
    counts["coarse_pass"] = len(survivors)
    counts["coarse"] = coarse
    survivors.sort(key=lambda t: abs(t[2]) * max(t[3], 0.1), reverse=True)
    survivors = survivors[: int(s.max_survivors)]
    counts["survivors"] = len(survivors)

    # 5-7. bars, families, levels
    d0 = previous_trading_day(sd)
    win_lo, win_hi = day_window(sd)
    d0_lo, _ = day_window(d0)
    daily_lo = session_bounds(trading_days_back(sd, 70)[0])[0]
    daily_hi = session_bounds(d0)[1]
    fcfg = cfg.get("freshness") or {}
    rows: list[ShCandidate] = []
    rejected: dict[str, int] = {}
    data_ts_max = run.data_ts
    # 5.182 — the market witness for gate B: SPY's day change from the snapshot (None = UNKNOWN, never assumed)
    spy = snaps.get("SPY")
    witness_pct = (round((spy.price - spy.prev_close) / spy.prev_close * 100, 3)
                   if (spy is not None and spy.price is not None and spy.prev_close) else None)
    data_label_now = data_label_of(provider)
    gate_counts = {"ready": 0, "blocked_data": 0, "waiting_confirmation": 0, "gate_fail": 0}
    if getattr(provider, "prefers_many", False) and survivors:
        # Batched prefetch (Alpaca: ~200 symbols per call) so the loop
        # below reads the store instead of calling once per symbol.
        syms = [u.symbol for u, _, _, _ in survivors]
        try:
            got = provider.aggregates_many(syms, "5m", d0_lo, now)
            from stockhunter.bars import upsert_bars
            from stockhunter.clock import is_closed as _is_closed

            upsert_bars(db, [b for bl in got.values() for b in bl if _is_closed(b.ts, "5m", now)], provider.name)
            need_daily = [sym for sym in syms if len(load_bars(db, sym, "1d", daily_lo, daily_hi)) < 50]
            if need_daily:
                got = provider.aggregates_many(need_daily, "1d", daily_lo, daily_hi)
                upsert_bars(db, [b for bl in got.values() for b in bl], provider.name)
            db.commit()
        except ProviderError as exc:
            record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
    for u, sn, pct, rv in survivors:
        sym = u.symbol
        try:
            have_prev = db.query(ShBar.id).filter_by(symbol=sym, tf="5m").filter(
                ShBar.ts >= d0_lo, ShBar.ts < win_lo).count() >= 60
            start = win_lo if have_prev else d0_lo
            if getattr(provider, "prefers_many", False) and load_bars(db, sym, "5m", win_lo, now):
                problems = []           # prefetched above; integrity is checked at ingest
            else:
                _, problems = fetch_and_store(db, provider, sym, "5m", start, now, now)
            daily = load_bars(db, sym, "1d", daily_lo, daily_hi)
            if len(daily) < 50:
                _, dproblems = fetch_and_store(db, provider, sym, "1d", daily_lo, daily_hi, now)
                problems += dproblems
                daily = load_bars(db, sym, "1d", daily_lo, daily_hi)
        except ProviderError as exc:
            record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            rows.append(_row(run, u, "—", "—", REJECTED, f"provider: {exc.detail}", tier, {}, None))
            rejected["provider"] = rejected.get("provider", 0) + 1
            continue
        today_all = load_bars(db, sym, "5m", win_lo, now)
        today_bars = [b for b in today_all if b.session_tier == tier and aware(b.ts) + timedelta(minutes=5) <= now]
        prev_day_bars = regular_only(load_bars(db, sym, "5m", d0_lo, win_lo))
        profile = load_profile(db, sym) if tier == REGULAR else None
        m = compute_metrics(sym, u.name, tier, daily, today_bars, prev_day_bars, sn, profile, cfg, now, delay, sd,
                            int(((cfg.get("families") or {}).get("BREAKOUT_RVOL") or {}).get("lookback_days", 20)))
        base_ev = {"rule": RULE, "config_version": run.config_version, "metrics": m.as_dict(),
                   "universe": {"avg_dollar_volume_20d": u.avg_dollar_volume_20d, "avg_shares_20d": u.avg_shares_20d,
                                "n_days": u.n_days, "reason": u.reason},
                   "witness": run.witness, "catalyst": CATALYST_NA,
                   "bars": {"today_n": len(today_bars), "first_ts": aware(today_bars[0].ts).isoformat() if today_bars else None,
                            "last_ts": aware(today_bars[-1].ts).isoformat() if today_bars else None,
                            "daily_n": len(daily), "source": provider.name}}
        if problems:
            rows.append(_row(run, u, "—", "—", REJECTED, problems[0], tier, {**base_ev, "problems": problems[:5]}, m))
            rejected["bar integrity"] = rejected.get("bar integrity", 0) + 1
            continue
        if m.freshness != "LIVE":
            why = (f"last closed bar is {m.age_min} min old (limit {delay + 5 + float(fcfg.get('bar_grace_min', 3))})"
                   if m.age_min is not None else "no closed bars today in this tier")
            rows.append(_row(run, u, "—", "—", STALE_DATA, why, tier, base_ev, m))
            rejected["stale data"] = rejected.get("stale data", 0) + 1
            continue
        if m.n_daily < int(fcfg.get("min_daily_bars", 20)):
            rows.append(_row(run, u, "—", "—", REJECTED, f"only {m.n_daily} daily bars", tier, base_ev, m))
            rejected["history"] = rejected.get("history", 0) + 1
            continue
        if len(today_bars) < int(fcfg.get("min_5m_bars_today", 3)):
            rows.append(_row(run, u, "—", "—", REJECTED, f"only {len(today_bars)} closed 5m bars today", tier, base_ev, m))
            rejected["too few bars"] = rejected.get("too few bars", 0) + 1
            continue
        if m.data_ts and m.data_ts > data_ts_max:
            data_ts_max = m.data_ts
        results = evaluate_all(cfg, m)
        all_fams = [r.as_dict() for r in results]
        passed = [r for r in results if r.passed]
        if not passed:
            best = max(results, key=lambda r: sum(1 for c in r.conditions if c["passed"]))
            failing = next((c["name"] for c in best.conditions if not c["passed"]), "conditions")
            ev = {**base_ev, "family": best.as_dict(), "all_families": all_fams}
            rows.append(_row(run, u, best.family, best.direction, CANDIDATE, f"failed: {failing}", tier, ev, m))
            continue
        for r in passed:
            if r.family in LIMIT_FAMILIES:
                lv = compute_limit(r.direction, r.trigger_level, m.price, m.atr_1d, m.atr_5m, cfg.get("levels") or {})
            else:
                lv = compute_levels(r.direction, r.trigger_level, r.structure_level, m.price, m.atr_1d, cfg.get("levels") or {})
            ev = {**base_ev, "family": r.as_dict(), "all_families": all_fams,
                  "levels": {**lv.as_dict(), "from_bars": {"trigger_bar_ts": aware(today_bars[-1].ts).isoformat(),
                                                           "atr_1d": m.atr_1d, "atr_5m": m.atr_5m,
                                                           "daily_bars": len(daily), "structure_level": r.structure_level}}}
            status = (QUALIFIED if lv.status == "OK" else MISSED if lv.status == "MISSED"
                      else CANDIDATE if lv.status == "WAIT" else REJECTED)
            reason = lv.reason
            # 5.182 — gates A–E on every row that would qualify; the verdict and its ledger ride on the row
            if status == QUALIFIED:
                gres = run_gates(r.family, r.direction, m, lv, today_bars, witness_pct, data_label_now, now, delay, cfg,
                                 u.avg_dollar_volume_20d)
                ev["gates"] = gres
                if gres["verdict"] != READY:
                    status = {"BLOCKED_DATA": BLOCKED_DATA, "WAITING_CONFIRMATION": WAITING_CONFIRMATION}.get(gres["verdict"], GATE_FAIL)
                    reason = gres["reason"]
                gate_counts[gres["verdict"].lower()] += 1
            row = _row(run, u, r.family, r.direction, status, reason, tier, ev, m)
            row.entry, row.sl, row.tp1, row.tp2, row.rr, row.r_value = lv.entry, lv.sl, lv.tp1, lv.tp2, lv.rr, lv.r
            rows.append(row)
            if status == REJECTED:
                rejected["levels"] = rejected.get("levels", 0) + 1

    # 7b. gate F — event risk (5.179): news, filings, earnings for every row that reached the level stage,
    # BEFORE anything is QUALIFIED. One batched news call; one EDGAR call per symbol; verdicts on the row.
    gate_rows = [c for c in rows if c.status in (QUALIFIED, MISSED)]
    if gate_rows and provider.name == "synthetic":
        # fabricated companies have no news and no filings: the gate is NOT APPLICABLE, said on every row
        # (synthetic rows are never alerted anyway — 5.163)
        for c in gate_rows:
            c.evidence = {**(c.evidence or {}), "catalysts": {"skipped": "synthetic market — gate F not applicable",
                                                             "class": "A", "decision": "ALLOW", "decision_reason": "synthetic market",
                                                             "news": {"status": "NOT CHECKED (synthetic)", "n": 0, "items": [], "error": None},
                                                             "filings": {"status": "NOT CHECKED (synthetic)", "n": 0, "items": [], "error": None},
                                                             "earnings": {"status": "NOT CHECKED (synthetic)", "upcoming": "NOT CHECKED", "released": None},
                                                             "checked_at": now.isoformat(), "rule": "event-risk-gate-v1"}}
            c.catalyst = "TEST DATA — synthetic market, gate F not applicable"
        counts["event_gate"] = {"checked": 0, "allow": 0, "flag": 0, "block": 0, "skipped_synthetic": len(gate_rows)}
    elif gate_rows:
        from stockhunter.catalysts import BLOCK, FLAG, check_symbols, judge, summary

        ccfg = cfg.get("catalysts") or {}
        edgar = make_edgar(s)
        try:
            names = {c.symbol: c.name for c in gate_rows}
            facts = check_symbols(db, provider, edgar, sorted({c.symbol for c in gate_rows}), now, ccfg, record, names=names)
        except Exception as exc:  # noqa: BLE001 — a gate fault FLAGS every row; it never ends the cycle (5.180)
            log.exception("gate F fault")
            db.rollback()
            run = db.merge(run)
            record("GATE_FAULT", "catalysts", f"{type(exc).__name__}: {str(exc)[:300]}")
            facts = {c.symbol: {"news": [], "news_error": f"gate fault: {type(exc).__name__}: {str(exc)[:100]}",
                                "filings": [], "filings_error": f"gate fault: {type(exc).__name__}"} for c in gate_rows}
        gate_counts = {"checked": 0, "allow": 0, "flag": 0, "block": 0}
        for c in gate_rows:
            j = judge(c.symbol, c.direction, facts.get(c.symbol) or {}, now, ccfg, name=c.name)
            c.evidence = {**(c.evidence or {}), "catalysts": j}
            c.catalyst = summary(j)
            gate_counts["checked"] += 1
            gate_counts[j["decision"].lower()] += 1
            if c.status == QUALIFIED and j["decision"] in (FLAG, BLOCK):
                c.status = CONFLICT_REVIEW if j["decision"] == FLAG else EVENT_RISK
                c.reject_reason = f"gate F: {j['decision_reason']}"[:240]
        counts["event_gate"] = gate_counts
    _score(rows, cfg.get("score") or {})
    best_by_key: dict[tuple[str, str], ShCandidate] = {}
    for c in rows:
        if c.status != QUALIFIED:
            continue
        k = (c.symbol, c.direction)
        if k not in best_by_key or (c.score or 0) > (best_by_key[k].score or 0):
            best_by_key[k] = c
    for c in rows:
        if c.status == QUALIFIED and best_by_key[(c.symbol, c.direction)] is not c:
            c.status = DUPLICATE
            c.reject_reason = f"superseded by {best_by_key[(c.symbol, c.direction)].family} (higher score)"
    db.add_all(rows)
    db.flush()
    counts["quality_gates"] = gate_counts
    counts.update({"evaluated": len(rows), "qualified": sum(1 for c in rows if c.status == QUALIFIED),
                   "blocked_data": sum(1 for c in rows if c.status == BLOCKED_DATA),
                   "waiting_confirmation": sum(1 for c in rows if c.status == WAITING_CONFIRMATION),
                   "gate_fail": sum(1 for c in rows if c.status == GATE_FAIL),
                   "conflict_review": sum(1 for c in rows if c.status == CONFLICT_REVIEW),
                   "event_risk": sum(1 for c in rows if c.status == EVENT_RISK),
                   "missed": sum(1 for c in rows if c.status == MISSED),
                   "candidates": sum(1 for c in rows if c.status == CANDIDATE),
                   "duplicates": sum(1 for c in rows if c.status == DUPLICATE),
                   "stale": sum(1 for c in rows if c.status == STALE_DATA),
                   "rejected": sum(1 for c in rows if c.status == REJECTED), "rejected_by": rejected})

    # 8. signals and alerts
    regular_only_alerts = bool(getattr(s, "alerts_regular_session_only", True))
    eligible = w["agree"] and (tier == REGULAR or not regular_only_alerts)
    block = "" if eligible else ("extended hours — display only (decision 3)" if tier != REGULAR else w["reason"])
    if provider.name == "synthetic" and not getattr(s, "alert_on_synthetic", False):
        eligible, block = False, "synthetic market — fabricated prices are never alerted"

    upd_r = float((cfg.get("levels") or {}).get("update_threshold_r", 0.25))
    window_min = int((cfg.get("lifecycle") or {}).get("entry_window_min", 60))
    data_label = data_label_of(provider)
    alert_counts = {"pending": 0, "capped": 0, "duplicate": 0, "skipped": 0}
    events = 0
    for c in rows:
        c.evidence = {**(c.evidence or {}), "freshness": {"bar_end": aware(c.data_ts).isoformat() if c.data_ts else None,
                                                          "created_at": now.isoformat(), "age_min": c.age_min,
                                                          "label": data_label, "provider": provider.name,
                                                          "feed_delay_min": delay}}
        if c.status != QUALIFIED:
            continue
        sig, ev = open_signal(db, c, run.run_id, sd, tier, eligible, block, provider.name, delay, run.config_version,
                              now, upd_r, data_label=data_label, entry_window_min=window_min)
        c.signal_id = sig.signal_id
        if ev is not None:
            events += 1
            for k, v in enqueue(db, sig, ev, now, s).items():
                alert_counts[k] += v
    # signals closed before 5.175 get their entry state beside the untouched record (one-off, bounded)
    counts["reclassified_legacy"] = reclassify_closed_legacy(db, now, run.run_id)
    # lifecycle of every ACTIVE signal, from the bars that closed since
    for sig in active_signals(db):
        over = sig.session_date < sd or session_is_over(sig.session_date, now - timedelta(minutes=delay))
        lo, hi = day_window(sig.session_date)
        bars = regular_only(load_bars(db, sig.symbol, "5m", lo, min(hi, now)))
        if not bars or (sig.session_date == sd and sig.symbol not in {r.symbol for r in rows}):
            try:
                fetch_and_store(db, provider, sig.symbol, "5m", lo, min(hi, now), now)
            except ProviderError as exc:
                record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
            bars = regular_only(load_bars(db, sig.symbol, "5m", lo, min(hi, now)))
        after = [b for b in bars if aware(b.ts) >= aware(sig.qualified_at) and aware(b.ts) + timedelta(minutes=5) <= now]
        ev = advance(db, sig, after, run.run_id, now, over)
        if ev is not None:
            events += 1
            for k, v in enqueue(db, sig, ev, now, s).items():
                alert_counts[k] += v
    counts.update({"signal_events": events, "alerts": alert_counts})
    run.data_ts = data_ts_max
    run.provider = {**(run.provider or {}), "calls": provider.calls_made() - calls0,
                    "errors": db.query(ShProviderEvent).filter_by(run_id=run.run_id).count()}
    return _finish(db, run, hb, now, "COMPLETE", "", counts)


def make_edgar(s):
    """The EDGAR client when the User-Agent is configured; None reads UNAVAILABLE on every row (never 'no filing')."""
    ua = getattr(s, "sec_user_agent", "") or ""
    if not ua or "@" not in ua:
        return None
    from stockhunter.provider.edgar import EdgarClient

    return EdgarClient(ua)


def data_label_of(provider) -> str:
    """REAL-TIME, DELAYED, SYNTHETIC or UNKNOWN — from the provider's verified property, never from hope (5.175)."""
    if getattr(provider, "name", "") == "synthetic":
        return "SYNTHETIC"
    delay = int(getattr(provider, "delay_min", 0) or 0)
    if delay > 0:
        return "DELAYED"
    if getattr(provider, "feed", None) == "iex":
        return "REAL-TIME (IEX only)"
    return "UNKNOWN"


def fit_strings(obj) -> list[str]:
    """Clip every String(n) attribute of an ORM row to n. Postgres refuses a
    longer value (DataError) and the WHOLE cycle died INCOMPLETE on the
    box's first after-hours scan with survivors (5.173: rvol_basis, 38
    chars into String(24)); sqlite — the test database — never enforced
    it. A clipped label is named in the returned list so the row can say
    so; a clipped KEY would be a lie, so keys are never clipped here (the
    symbol, run and signal ids are generated short)."""
    from sqlalchemy import String

    clipped: list[str] = []
    for col in obj.__table__.columns:
        if isinstance(col.type, String) and col.type.length:
            v = getattr(obj, col.name, None)
            if isinstance(v, str) and len(v) > col.type.length:
                setattr(obj, col.name, v[:col.type.length])
                clipped.append(f"{col.name} clipped to {col.type.length}")
    return clipped


def _row(run: ShScanRun, u: ShUniverse, family: str, direction: str, status: str, reason: str, tier: str,
         evidence: dict, m) -> ShCandidate:
    c = ShCandidate(run_id=run.run_id, symbol=u.symbol, name=u.name, family=family, direction=direction, status=status,
                    reject_reason=(reason or "")[:240], session_tier=tier, evidence=evidence,
                    avg_dollar_volume=u.avg_dollar_volume_20d, catalyst=CATALYST_NA)
    if m is not None:
        c.price, c.data_ts, c.freshness, c.age_min = m.price, m.data_ts, m.freshness, m.age_min
        c.pct_change, c.rvol, c.rvol_basis = m.pct_change, m.rvol, m.rvol_basis
        c.dollar_volume_today, c.atr_5m, c.atr_1d, c.day_range_atr = m.dollar_volume_today, m.atr_5m, m.atr_1d, m.day_range_atr
        c.trend_1d, c.vwap = m.trend_1d, m.vwap
        if direction == "BUY":
            c.confirmed_1h = m.confirmed_1h_buy
            c.confirmed_1d = m.trend_1d == "BULL"
        elif direction == "SELL":
            c.confirmed_1h = m.confirmed_1h_sell
            c.confirmed_1d = m.trend_1d == "BEAR"
    clipped = fit_strings(c)
    if clipped:
        c.evidence = {**(c.evidence or {}), "clipped": clipped}
    return c
