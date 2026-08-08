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
from app.templating import templates

router = APIRouter(prefix="/strategy", tags=["strategy-lab"])


def _available_data(db: Session) -> list[dict]:
    rows = (
        db.query(Candle.symbol, Candle.tf, func.count(), func.min(Candle.ts), func.max(Candle.ts))
        .group_by(Candle.symbol, Candle.tf).all()
    )
    return [{"symbol": s, "tf": tf, "count": n, "start": lo, "end": hi,
             "enough": n >= backtest.MIN_CANDLES}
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

    candles = (
        db.query(Candle).filter_by(symbol=symbol, tf=tf).order_by(Candle.ts.asc()).all()
    )
    result = backtest.run_backtest(candles, conditions, **params)
    if not result.get("ok"):
        return RedirectResponse(f"/strategy?error={result.get('error', 'backtest failed')}", status_code=302)

    wf = backtest.walk_forward(candles, conditions, **params)
    mc = backtest.monte_carlo(result["trade_list"], risk_pct=params["risk_pct"])

    strategy_id = None
    if form.get("save_strategy"):
        strategy = Strategy(user_id=user.id, name=name[:120], symbol=symbol, tf=tf,
                            conditions=conditions, direction=params["direction"],
                            sl_atr=params["sl_atr"], tp_atr=params["tp_atr"],
                            risk_pct=params["risk_pct"])
        db.add(strategy)
        db.flush()
        strategy_id = strategy.id

    stored = {k: v for k, v in result.items() if k != "trade_list"}
    stored["trade_list"] = result["trade_list"][-50:]
    run = BacktestRun(user_id=user.id, strategy_id=strategy_id, name=name[:160],
                      symbol=symbol, tf=tf,
                      params={"conditions": conditions, **params},
                      result=stored, walkforward=wf, montecarlo=mc)
    db.add(run)
    db.commit()
    return RedirectResponse(f"/strategy/runs/{run.id}", status_code=302)


@router.post("/{strategy_id}/backtest")
def rerun_strategy(strategy_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = db.get(Strategy, strategy_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404)
    candles = db.query(Candle).filter_by(symbol=s.symbol, tf=s.tf).order_by(Candle.ts.asc()).all()
    params = {"direction": s.direction, "sl_atr": s.sl_atr, "tp_atr": s.tp_atr, "risk_pct": s.risk_pct}
    result = backtest.run_backtest(candles, s.conditions, **params)
    if not result.get("ok"):
        return RedirectResponse(f"/strategy?error={result.get('error')}", status_code=302)
    wf = backtest.walk_forward(candles, s.conditions, **params)
    mc = backtest.monte_carlo(result["trade_list"], risk_pct=s.risk_pct)
    stored = {k: v for k, v in result.items() if k != "trade_list"}
    stored["trade_list"] = result["trade_list"][-50:]
    run = BacktestRun(user_id=user.id, strategy_id=s.id, name=s.name, symbol=s.symbol, tf=s.tf,
                      params={"conditions": s.conditions, **params},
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


@router.get("/runs/{run_id}")
def run_detail(run_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    run = db.get(BacktestRun, run_id)
    if run is None or run.user_id != user.id:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "dash/backtest_result.html", {
        "user": user, "active": "strategy", "run": run,
        "r": run.result, "wf": run.walkforward, "mc": run.montecarlo,
    })
