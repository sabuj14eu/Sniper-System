"""Strategy Lab (v1.7 + v1.8): Strategy Builder, Backtester, Walk-forward,
Monte Carlo, and stored run comparison.

Constitutional rules:
- Backtests run on REAL ingested candles only; insufficient data refuses.
- Strategies are research artifacts — there is NO deploy-to-execution
  surface. The brain/harness remains the only path to a live bot (v2.0
  'controlled deployment' will go through it, not around it).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import BacktestRun, Candle, Strategy
from app.models.user import User
from app.services import backtest
from app.services.market_time import closed_only
from app.templating import templates

router = APIRouter(prefix="/strategy", tags=["strategy-lab"])


def _available_data(db: Session) -> list[dict]:
    rows = (
        db.query(Candle.symbol, Candle.tf, func.count(), func.min(Candle.ts), func.max(Candle.ts))
        .group_by(Candle.symbol, Candle.tf).all()
    )
    return [{"symbol": s, "tf": tf, "count": n, "start": lo, "end": hi,
             "enough": n >= backtest.MIN_CANDLES, **backtest.quality_tier(n)}
            for s, tf, n, lo, hi in rows]


def _conditions_from_form(form: dict) -> list[dict]:
    conds: list[dict] = []
    if form.get("structure") in ("HH/HL", "LH/LL", "MIXED"):
        conds.append({"field": "structure", "op": "eq", "value": form["structure"]})
    if form.get("session") in ("ASIA", "LONDON", "NEW YORK"):
        conds.append({"field": "session", "op": "eq", "value": form["session"]})
    for key, field, op in [
        ("max_vwap", "vwap_dist_atr", "lte"), ("rsi_min", "rsi", "gte"),
        ("rsi_max", "rsi", "lte"), ("vol_min", "volume_ratio", "gte"),
        ("compression_max", "compression", "lte"),
    ]:
        val = form.get(key, "")
        if val not in ("", None):
            try:
                conds.append({"field": field, "op": op, "value": float(val)})
            except ValueError:
                pass
    return conds


def _params_from_form(form: dict) -> dict:
    def num(key, default):
        try:
            return float(form.get(key) or default)
        except ValueError:
            return default

    direction = form.get("direction", "auto")
    return {
        "direction": direction if direction in ("auto", "long", "short") else "auto",
        "sl_atr": max(0.1, num("sl_atr", 1.5)),
        "tp_atr": max(0.1, num("tp_atr", 2.0)),
        "risk_pct": min(5.0, max(0.1, num("risk_pct", 1.0))),
        "spread": max(0.0, num("spread", 0.0)),
        "slippage": max(0.0, num("slippage", 0.0)),
        "commission_r": max(0.0, num("commission_r", 0.0)),
    }


@router.get("")
def strategy_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    strategies = db.query(Strategy).filter_by(user_id=user.id).order_by(Strategy.id.desc()).all()
    runs = (
        db.query(BacktestRun).filter_by(user_id=user.id)
        .order_by(BacktestRun.id.desc()).limit(10).all()
    )
    return templates.TemplateResponse(request, "dash/strategy.html", {
        "user": user, "active": "strategy",
        "data": _available_data(db), "strategies": strategies, "runs": runs,
        "params": dict(request.query_params),
    })


@router.post("/backtest")
async def run_backtest(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    form = dict(await request.form())
    symbol = str(form.get("symbol", "")).upper()
    tf = form.get("tf", "15m")
    conditions = _conditions_from_form(form)
    params = _params_from_form(form)
    name = form.get("name") or f"{symbol} {tf} custom"

    if not conditions:
        return RedirectResponse("/strategy?error=Add at least one condition", status_code=302)

    candles = closed_only(
        db.query(Candle).filter_by(symbol=symbol, tf=tf).order_by(Candle.ts.asc()).all(), tf
    )
    validation = backtest.validate_candles(candles, tf, symbol)
    result = backtest.run_backtest(candles, conditions, **params)
    if not result.get("ok"):
        return RedirectResponse(f"/strategy?error={result.get('error', 'backtest failed')}", status_code=302)

    wf = backtest.walk_forward(candles, conditions, **params)
    mc = backtest.monte_carlo(result["trade_list"], risk_pct=params["risk_pct"])
    s_hash = backtest.strategy_hash(symbol, tf, conditions, params)

    strategy_id = None
    if form.get("save_strategy"):
        # Versioning: same name + changed definition = new version, never
        # an overwrite — historical research stays reproducible.
        prior = (db.query(Strategy).filter_by(user_id=user.id, name=name[:120])
                 .order_by(Strategy.version.desc()).first())
        version = 1
        if prior:
            if prior.hash == s_hash:
                strategy_id = prior.id
            else:
                version = prior.version + 1
        if strategy_id is None:
            strategy = Strategy(user_id=user.id, name=name[:120], version=version,
                                hash=s_hash, symbol=symbol, tf=tf,
                                conditions=conditions, direction=params["direction"],
                                sl_atr=params["sl_atr"], tp_atr=params["tp_atr"],
                                risk_pct=params["risk_pct"])
            db.add(strategy)
            db.flush()
            strategy_id = strategy.id

    stored = {k: v for k, v in result.items() if k != "trade_list"}
    stored["trade_list"] = result["trade_list"][-50:]
    run = BacktestRun(
        user_id=user.id, strategy_id=strategy_id, name=name[:160], symbol=symbol, tf=tf,
        params={"conditions": conditions, **params,
                "strategy_hash": s_hash, "engine_version": backtest.ENGINE_VERSION,
                "dataset": {"count": validation["count"], "start": validation.get("start"),
                            "end": validation.get("end"), "status": validation.get("status")},
                "validation": validation},
        result=stored, walkforward=wf, montecarlo=mc)
    db.add(run)
    db.commit()
    return RedirectResponse(f"/strategy/runs/{run.id}", status_code=302)


@router.post("/{strategy_id}/backtest")
def rerun_strategy(strategy_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = db.get(Strategy, strategy_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404)
    candles = closed_only(
        db.query(Candle).filter_by(symbol=s.symbol, tf=s.tf).order_by(Candle.ts.asc()).all(), s.tf)
    validation = backtest.validate_candles(candles, s.tf, s.symbol)
    params = {"direction": s.direction, "sl_atr": s.sl_atr, "tp_atr": s.tp_atr, "risk_pct": s.risk_pct}
    result = backtest.run_backtest(candles, s.conditions, **params)
    if not result.get("ok"):
        return RedirectResponse(f"/strategy?error={result.get('error')}", status_code=302)
    wf = backtest.walk_forward(candles, s.conditions, **params)
    mc = backtest.monte_carlo(result["trade_list"], risk_pct=s.risk_pct)
    stored = {k: v for k, v in result.items() if k != "trade_list"}
    stored["trade_list"] = result["trade_list"][-50:]
    run = BacktestRun(user_id=user.id, strategy_id=s.id, name=f"{s.name} v{s.version}",
                      symbol=s.symbol, tf=s.tf,
                      params={"conditions": s.conditions, **params,
                              "strategy_hash": s.hash, "engine_version": backtest.ENGINE_VERSION,
                              "dataset": {"count": validation["count"],
                                          "start": validation.get("start"),
                                          "end": validation.get("end"),
                                          "status": validation.get("status")},
                              "validation": validation},
                      result=stored, walkforward=wf, montecarlo=mc)
    db.add(run)
    db.commit()
    return RedirectResponse(f"/strategy/runs/{run.id}", status_code=302)


@router.post("/{strategy_id}/delete")
def delete_strategy(strategy_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = db.get(Strategy, strategy_id)
    if s and s.user_id == user.id:
        db.delete(s)
        db.commit()
    return RedirectResponse("/strategy", status_code=302)


@router.get("/runs")
def runs_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    runs = db.query(BacktestRun).filter_by(user_id=user.id).order_by(BacktestRun.id.desc()).limit(50).all()
    return templates.TemplateResponse(request, "dash/backtest_runs.html", {
        "user": user, "active": "strategy", "runs": runs,
    })


@router.get("/compare")
def compare_page(request: Request, a: int = 0, b: int = 0,
                 db: Session = Depends(get_db), user: User = Depends(current_user)):
    def owned(rid):
        run = db.get(BacktestRun, rid) if rid else None
        return run if run and run.user_id == user.id else None

    run_a, run_b = owned(a), owned(b)
    if run_a is None or run_b is None:
        return RedirectResponse("/strategy/runs", status_code=302)
    metrics = [
        ("Trades", "trades"), ("Win rate %", "win_rate"), ("Profit factor", "profit_factor"),
        ("Avg R", "avg_r"), ("Avg win R", "avg_win_r"), ("Avg loss R", "avg_loss_r"),
        ("Net return %", "net_return_pct"), ("Max DD %", "max_dd_pct"),
        ("Recovery factor", "recovery_factor"), ("Sharpe/trade", "sharpe_per_trade"),
        ("Sortino/trade", "sortino_per_trade"), ("Max loss streak", "max_loss_streak"),
    ]
    rows = [{"label": label,
             "a": run_a.result.get(key), "b": run_b.result.get(key)} for label, key in metrics]
    rows.append({"label": "OOS PF", "a": run_a.walkforward.get("oos_pf"),
                 "b": run_b.walkforward.get("oos_pf")})
    rows.append({"label": "MC p5 return %", "a": run_a.montecarlo.get("p5_return_pct"),
                 "b": run_b.montecarlo.get("p5_return_pct")})
    rows.append({"label": "Overfit risk", "a": run_a.walkforward.get("overfit_risk"),
                 "b": run_b.walkforward.get("overfit_risk")})
    return templates.TemplateResponse(request, "dash/backtest_compare.html", {
        "user": user, "active": "strategy", "run_a": run_a, "run_b": run_b, "rows": rows,
    })


@router.get("/runs/{run_id}")
def run_detail(run_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    run = db.get(BacktestRun, run_id)
    if run is None or run.user_id != user.id:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "dash/backtest_result.html", {
        "user": user, "active": "strategy", "run": run,
        "r": run.result, "wf": run.walkforward, "mc": run.montecarlo,
    })


@router.get("/runs/{run_id}/trades/{idx}")
def trade_audit(run_id: int, idx: int, request: Request,
                db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Trade-by-trade audit: the historical state that produced one backtest
    trade — condition checklist, prices, and the candle window. Everything
    shown was available AT the signal bar; nothing here uses later data."""
    from datetime import datetime as _dt, timedelta as _td

    from app.services.market_time import TF_SECONDS
    from app.services.scanner import _check

    run = db.get(BacktestRun, run_id)
    if run is None or run.user_id != user.id:
        raise HTTPException(404)
    tl = (run.result or {}).get("trade_list") or []
    if idx < 0 or idx >= len(tl):
        raise HTTPException(404, "No such trade in this run")
    t = tl[idx]

    snap = t.get("snapshot") or {}
    checks = []
    for c in (run.params or {}).get("conditions") or []:
        ok, detail = _check(c, snap)
        checks.append({"field": c.get("field"), "op": c.get("op", "eq"),
                       "value": c.get("value"), "actual": detail, "ok": ok})

    # Historical candle window, located by timestamp (index-independent, so
    # later ingests never shift it). Runs from before v1.8.4 lack trade
    # timestamps — say so instead of guessing.
    window, window_note = [], None
    if t.get("signal_ts") and t.get("exit_ts"):
        tf_sec = TF_SECONDS.get(run.tf, 3600)
        sig = _dt.fromisoformat(t["signal_ts"])
        exi = _dt.fromisoformat(t["exit_ts"])
        rows = (db.query(Candle)
                .filter(Candle.symbol == run.symbol, Candle.tf == run.tf,
                        Candle.ts >= sig - _td(seconds=30 * tf_sec),
                        Candle.ts <= exi + _td(seconds=10 * tf_sec))
                .order_by(Candle.ts.asc()).all())
        window = [{"t": c.ts.isoformat()[:16], "o": c.open, "h": c.high,
                   "l": c.low, "c": c.close} for c in rows]
        if not window:
            window_note = "Candles for this window are no longer in the store."
    else:
        window_note = "Trade timestamps unavailable — run predates engine v2 trade stamping; re-run the strategy for a full audit."

    # Raw-candle cross-check: re-derive the engine's prices from the stored
    # candles, independently. If these ever disagree, the run is not trusted.
    crosscheck = []
    if window:
        by_ts = {w["t"]: w for w in window}
        costs = (run.result or {}).get("costs") or {}
        friction = float(costs.get("spread") or 0) + float(costs.get("slippage") or 0)
        long = t.get("dir") == "long"
        eb = by_ts.get((t.get("ts") or "")[:16])
        xb = by_ts.get((t.get("exit_ts") or "")[:16])
        if eb:
            expected = eb["o"] + friction if long else eb["o"] - friction
            crosscheck.append({
                "name": "entry = entry bar's open ± friction (never the signal bar)",
                "ok": abs(t["entry"] - expected) < 1e-4,
                "detail": f"bar open {eb['o']} + friction {friction} vs entry {t['entry']}"})
        if xb:
            lo, hi = xb["l"] - 1e-9, xb["h"] + 1e-9
            in_range = lo <= t["exit"] <= hi
            gap_fill = abs(t["exit"] - xb["o"]) < 1e-4  # gap-through-SL fills at open
            crosscheck.append({
                "name": "exit price offered by the exit bar (range or gap open)",
                "ok": in_range or gap_fill,
                "detail": f"exit {t['exit']} vs bar [{xb['l']} … {xb['h']}], open {xb['o']}"})
        if eb is None or xb is None:
            crosscheck.append({"name": "entry/exit bars located by timestamp",
                               "ok": False,
                               "detail": "bar(s) missing from the store — cannot verify"})

    return templates.TemplateResponse(request, "dash/trade_audit.html", {
        "user": user, "active": "strategy", "run": run, "t": t, "idx": idx,
        "checks": checks, "window": window, "window_note": window_note,
        "crosscheck": crosscheck, "total": len(tl),
    })
