"""Closed-candle REPLAY over STORED history — labelled BACKTEST, kept apart
from forward observations and from synthetic tests, never a source of a
signal or an alert (it writes ch_backtest_runs only).

Honesty built in:
- runs only where coverage is VALIDATED for every timeframe it reads; otherwise NOT RUNNABLE with the reason;
- at step t it sees only candles whose close time is ≤ t (no future data);
- the historical universe at each day is derived from the STORED previous day's quote volume (the exchange's
  own kline field), never from today's eligible list;
- the order book does not exist in history: spread and depth are ASSUMPTIONS from config, written on the run;
- the first 80 % of the range is the SEARCH window; the newest 20 % is the FINAL HOLDOUT, spent once per
  (symbols, config version) and never re-armed.
The fill rules are those of signals.py (STOP: entry or the open if gapped; LIMIT: trade-through by a tick at
the limit; entry+stop or stop+target in one candle = AMBIGUOUS), re-stated here for in-memory plans; a test
checks both judges agree.
"""
from __future__ import annotations

import statistics
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter import WITNESSES
from cryptohunter.candles import load_candles
from cryptohunter.clock import aware, candle_close, floor_to_tf, session_of, tf_minutes, utc_day
from cryptohunter.costs import estimate as estimate_cost
from cryptohunter.families import compute_metrics, evaluate_all
from cryptohunter.levels import compute as compute_levels
from cryptohunter.market import conflict, context as market_context
from cryptohunter.models import ChBacktestRun, ChCoverage


@dataclass
class Plan:
    symbol: str
    family: str
    direction: str
    order_type: str
    created: datetime
    entry: float
    sl: float
    tp1: float
    tp2: float
    r: float
    invalidation: float
    tick: float
    expires_at: datetime
    hold_h: float
    cost_r: float | None
    session: str
    state: str = "WAITING"
    fill: float | None = None
    triggered_at: datetime | None = None
    tp1_reached: bool = False
    status: str = "ACTIVE"
    result_r: float | None = None
    exit_kind: str = ""
    closed_at: datetime | None = None
    mae: float | None = None
    mfe: float | None = None
    extra: dict = field(default_factory=dict)


def judge(pl: Plan, c) -> None:
    """One closed 5m candle against an in-memory plan (mirrors signals.advance)."""
    if pl.status != "ACTIVE":
        return
    sign = 1 if pl.direction == "BUY" else -1
    t = aware(c.open_time)
    if pl.state == "WAITING":
        if t >= pl.expires_at:
            pl.status, pl.exit_kind, pl.closed_at = "UNFILLED", "UNFILLED", t
            return
        if pl.order_type == "LIMIT":
            crossed = (c.low <= pl.entry - pl.tick) if sign > 0 else (c.high >= pl.entry + pl.tick)
            fill = pl.entry
        else:
            crossed = (c.high >= pl.entry) if sign > 0 else (c.low <= pl.entry)
            fill = c.open if (sign > 0 and c.open > pl.entry) or (sign < 0 and c.open < pl.entry) else pl.entry
        if crossed:
            pl.state, pl.fill, pl.triggered_at = "TRIGGERED", fill, t
            if (c.low <= pl.sl) if sign > 0 else (c.high >= pl.sl):
                pl.status, pl.exit_kind, pl.closed_at = "AMBIGUOUS", "AMBIGUOUS", t
            return
        if (c.close <= pl.invalidation) if sign > 0 else (c.close >= pl.invalidation):
            pl.status, pl.exit_kind, pl.closed_at = "INVALIDATED", "UNFILLED", t
        return
    if pl.triggered_at is not None and t <= pl.triggered_at:
        return
    adverse = sign * ((c.low if sign > 0 else c.high) - pl.fill) / pl.r
    favour = sign * ((c.high if sign > 0 else c.low) - pl.fill) / pl.r
    pl.mae = adverse if pl.mae is None else min(pl.mae, adverse)
    pl.mfe = favour if pl.mfe is None else max(pl.mfe, favour)
    hit_sl = (c.low <= pl.sl) if sign > 0 else (c.high >= pl.sl)
    hit_tp2 = (c.high >= pl.tp2) if sign > 0 else (c.low <= pl.tp2)
    hit_tp1 = (c.high >= pl.tp1) if sign > 0 else (c.low <= pl.tp1)
    if hit_sl and (hit_tp2 or (hit_tp1 and not pl.tp1_reached)):
        pl.status, pl.exit_kind, pl.closed_at = "AMBIGUOUS", "AMBIGUOUS", t
        return
    if hit_sl:
        pl.status, pl.exit_kind, pl.closed_at, pl.result_r = "COMPLETED", "SL", t, round(-abs(pl.fill - pl.sl) / pl.r, 3)
        return
    if hit_tp2:
        pl.status, pl.exit_kind, pl.closed_at, pl.result_r = "COMPLETED", "TP2", t, round(abs(pl.tp2 - pl.fill) / pl.r, 3)
        return
    if hit_tp1:
        pl.tp1_reached = True
    if t >= pl.triggered_at + timedelta(hours=pl.hold_h):
        pl.status, pl.exit_kind, pl.closed_at = "EXPIRED", "EXPIRED_MTM", t
        pl.result_r = round(sign * (c.close - pl.fill) / pl.r, 3)


def _stats(plans: list[Plan]) -> dict:
    entered = [p for p in plans if p.state == "TRIGGERED"]
    resolved = [p for p in entered if p.status in ("COMPLETED", "EXPIRED") and p.result_r is not None]
    rs = [p.result_r for p in resolved]
    nets = [p.result_r - p.cost_r for p in resolved if p.cost_r is not None]
    wins = [r for r in rs if r > 0.05]
    losses = [r for r in rs if r < -0.05]
    gl = -sum(losses)
    by_exit: dict[str, int] = {}
    for p in resolved:
        by_exit[p.exit_kind] = by_exit.get(p.exit_kind, 0) + 1
    st = [p.result_r for p in resolved if p.exit_kind in ("TP2", "SL")]
    return {"plans": len(plans), "entered": len(entered), "unfilled": sum(1 for p in plans if p.status in ("UNFILLED", "INVALIDATED")),
            "ambiguous": sum(1 for p in plans if p.status == "AMBIGUOUS"), "open_at_end": sum(1 for p in plans if p.status == "ACTIVE"),
            "resolved": len(rs), "wins": len(wins), "losses": len(losses), "breakeven": len(rs) - len(wins) - len(losses),
            "win_rate_pct": round(len(wins) / len(rs) * 100, 1) if rs else None, "mean_r": round(sum(rs) / len(rs), 3) if rs else None,
            "median_r": round(statistics.median(rs), 3) if rs else None, "gross_r": round(sum(rs), 2) if rs else None,
            "net_r": round(sum(nets), 2) if nets else None, "n_with_cost": len(nets),
            "profit_factor": round(sum(wins) / gl, 2) if (gl > 0 and len(rs) >= 20) else None,
            "by_exit": by_exit, "stop_target_only": {"n": len(st), "mean_r": round(sum(st) / len(st), 3) if st else None},
            "avg_mfe_r": round(sum(p.mfe for p in entered if p.mfe is not None) / max(1, sum(1 for p in entered if p.mfe is not None)), 3) if entered else None,
            "avg_mae_r": round(sum(p.mae for p in entered if p.mae is not None) / max(1, sum(1 for p in entered if p.mae is not None)), 3) if entered else None,
            "label": "LUCK — n<20" if len(rs) < 20 else "EARLY — judge at ~100" if len(rs) < 100 else "SAMPLE OK (still a backtest)"}


def _by(plans: list[Plan], key) -> dict:
    groups: dict[str, list[Plan]] = {}
    for p in plans:
        groups.setdefault(key(p), []).append(p)
    return {k: _stats(v) for k, v in sorted(groups.items())}


def replay(db: Session, symbols: list[str], start: datetime, end: datetime, cfg: dict, urule: dict, now: datetime, step_min: int = 15,
           spend_holdout: bool = False, kind: str = "BACKTEST", max_steps: int = 20000) -> ChBacktestRun:
    start, end, now = aware(start), aware(end), aware(now)
    run = ChBacktestRun(run_id=f"replay-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}", kind=kind, started_at=now, status="RUNNING",
                        config_version=cfg.get("version", ""), symbols=list(symbols), range_from=start, range_to=end)
    db.add(run)
    db.commit()
    tfs = ("4h", "1h", "15m", "5m")
    missing = []
    for sym in list(symbols) + list(WITNESSES):
        for tf in tfs:
            cov = db.query(ChCoverage).filter_by(symbol=sym, tf=tf).first()
            if cov is None or cov.status != "VALIDATED" or cov.first_open is None or aware(cov.first_open) > start - timedelta(days=10) or candle_close(aware(cov.last_open), tf) < end - timedelta(minutes=tf_minutes(tf)):
                missing.append(f"{sym}:{tf} {'absent' if cov is None else cov.status + ' ' + str(cov.first_open)[:10] + '→' + str(cov.last_open)[:10]}")
    if missing:
        run.status, run.reason, run.finished_at = "NOT_RUNNABLE", ("coverage not VALIDATED for " + "; ".join(missing))[:240], now
        run.results = {"missing": missing}
        db.commit()
        return run
    search_end = start + (end - start) * 0.8
    prior = db.query(ChBacktestRun).filter(ChBacktestRun.kind == kind, ChBacktestRun.config_version == run.config_version, ChBacktestRun.run_id != run.run_id).all()
    spent = any(r.split.get("holdout_spent") and sorted(r.symbols or []) == sorted(symbols) for r in prior)
    use_holdout = spend_holdout and not spent
    run.split = {"search_from": start.isoformat(), "search_to": search_end.isoformat(), "holdout_from": search_end.isoformat(), "holdout_to": end.isoformat(),
                 "holdout_spent": use_holdout, "holdout_refused": "already spent for these symbols and this config version" if (spend_holdout and spent) else ""}
    costs = cfg.get("costs") or {}
    spread_assumed = float(costs.get("replay_spread_bps", 5))
    run.assumptions = {"spread_bps": spread_assumed, "fees": {k: costs.get(k) for k in ("maker_fee_bps", "taker_fee_bps", "slippage_bps")},
                       "order_book": "UNAVAILABLE in history — depth gates skipped; spread assumed", "fills": "OHLCV-only; see signals.py docstring",
                       "universe": "derived per UTC day from the stored previous day's 1d quote volume", "step_min": step_min, "no_future_data": True}
    # load everything once
    cand: dict[str, dict[str, list]] = {}
    for sym in list(symbols) + list(WITNESSES):
        cand[sym] = {tf: load_candles(db, sym, tf, start - timedelta(days=10), end) for tf in tfs}
        cand[sym]["1d"] = load_candles(db, sym, "1d", start - timedelta(days=3), end)
    min_qv = float(urule.get("min_quote_volume_24h", 20_000_000))
    plans: list[Plan] = []
    open_by_key: dict[tuple[str, str], Plan] = {}
    t = floor_to_tf(start, "15m")
    steps = 0
    windows = [(start, search_end)] + ([(search_end, end)] if use_holdout else [])
    fam_cfg = cfg.get("families") or {}
    while t < end and steps < max_steps:
        steps += 1
        t += timedelta(minutes=step_min)
        if not any(a <= t < b for a, b in windows):
            continue
        asof = {sym: {tf: [c for c in rows if candle_close(c.open_time, tf) <= t] for tf, rows in d.items()} for sym, d in cand.items()}
        ctx = market_context({w: asof[w] for w in WITNESSES}, t, cfg.get("context") or {})
        day = utc_day(t)
        for sym in symbols:
            prev_day = [c for c in asof[sym]["1d"] if utc_day(c.open_time) == day - timedelta(days=1)]
            if not prev_day or (prev_day[-1].quote_volume or 0) < min_qv:
                continue                                   # not eligible that day (historical universe)
            c5 = asof[sym]["5m"]
            if not c5 or candle_close(c5[-1].open_time, "5m") != t and (t - candle_close(c5[-1].open_time, "5m")) > timedelta(minutes=5):
                continue
            # judge open plans with the 5m candles closed since the last step
            for key, pl in list(open_by_key.items()):
                if key[0] != sym or pl.status != "ACTIVE":
                    continue
                for c in [x for x in c5 if candle_close(x.open_time, "5m") > t - timedelta(minutes=step_min) and aware(x.open_time) >= pl.created]:
                    judge(pl, c)
                if pl.status != "ACTIVE":
                    del open_by_key[key]
            class _T:  # a ticker stand-in from the stored previous day's kline
                price_change_pct = None
                quote_volume = prev_day[-1].quote_volume

            class _B:
                spread_bps = spread_assumed
            m = compute_metrics(sym, asof[sym]["4h"], asof[sym]["1h"], asof[sym]["15m"], c5, _T, _B, cfg, t)
            if m.freshness != "LIVE":
                continue
            for r in evaluate_all(cfg, m):
                if not r.passed or (sym, r.direction) in open_by_key:
                    continue
                lv = compute_levels(r.direction, r, m.price, m.atr_1h, m.price * 1e-6 if m.price else None, cfg.get("levels") or {})
                if lv.status != "OK":
                    continue
                verdict, _ = conflict(r.direction, ctx, cfg.get("context") or {})
                if verdict in ("BLOCK", "FLAG", "UNKNOWN"):
                    continue
                cost = estimate_cost(r.direction, lv.order_type, lv.entry, lv.sl, lv.tp1, lv.tp2, spread_assumed, None, costs.get("risk_budget_quote"), costs)
                g = cfg.get("gates") or {}
                if cost.status != "OK" or cost.rr_net is None or cost.rr_net < float(g.get("min_rr_net", 1.5)) or (cost.cost_r or 0) > float(g.get("max_cost_r", 0.35)):
                    continue
                f = fam_cfg.get(r.family) or {}
                pl = Plan(sym, r.family, r.direction, lv.order_type, t, lv.entry, lv.sl, lv.tp1, lv.tp2, lv.r, lv.invalidation or lv.sl, m.price * 1e-6,
                          t + timedelta(hours=float(f.get("entry_window_h", 4))), float(f.get("max_hold_h", 12)), cost.cost_r,
                          session_of(t, cfg.get("sessions")).get("name", ""), extra={"window": "holdout" if t >= search_end else "search"})
                plans.append(pl)
                open_by_key[(sym, r.direction)] = pl
    search_plans = [p for p in plans if p.extra.get("window") == "search"]
    hold_plans = [p for p in plans if p.extra.get("window") == "holdout"]
    run.results = {"label": "BACKTEST — closed candles only; order book unavailable in history; spread assumed; thresholds UNTESTED; not a forward observation",
                   "steps": steps, "search": _stats(search_plans), "holdout": _stats(hold_plans) if use_holdout else {"status": "NOT SPENT"},
                   "by_family": _by(search_plans, lambda p: p.family), "by_direction": _by(search_plans, lambda p: p.direction),
                   "by_symbol": _by(search_plans, lambda p: p.symbol), "by_session": _by(search_plans, lambda p: p.session),
                   "selection_bias": f"best-of-{len(fam_cfg)} families reported together; no family was chosen by this result"}
    run.trades = [{"symbol": p.symbol, "family": p.family, "direction": p.direction, "order": p.order_type, "created": p.created.isoformat(), "entry": p.entry,
                   "sl": p.sl, "tp2": p.tp2, "status": p.status, "exit": p.exit_kind, "result_r": p.result_r, "mae": p.mae, "mfe": p.mfe,
                   "window": p.extra.get("window")} for p in plans[:500]]
    run.status, run.finished_at = "COMPLETE", datetime.now(start.tzinfo)
    db.commit()
    return run
