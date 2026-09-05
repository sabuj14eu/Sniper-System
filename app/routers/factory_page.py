"""Strategy Factory + Model Lab pages.

Constitutional: the Factory's objective is robust, reproducible OOS edges —
with NO ROBUST STRATEGY as a first-class outcome. Research only; nothing
here can execute, dispatch, or gate a live trade."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import Candle, Experiment, MLModel
from app.models.user import User
from app.routers.strategy_lab import _conditions_from_form, _params_from_form
from app.services import factory, modellab
from app.services import scanner as scanner_svc
from app.templating import templates

router = APIRouter(tags=["factory"])


def _symbols(db: Session) -> list[str]:
    return sorted({s for (s,) in db.query(Candle.symbol).distinct().all()})


@router.get("/factory")
def factory_home(request: Request, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    experiments = (db.query(Experiment).filter_by(user_id=user.id)
                   .order_by(Experiment.id.desc()).limit(50).all())
    return templates.TemplateResponse(request, "dash/factory.html", {
        "user": user, "active": "factory", "experiments": experiments,
        "symbols": _symbols(db), "max_variants": factory.MAX_VARIANTS,
        "holdout_pct": int(factory.HOLDOUT_FRACTION * 100),
    })


@router.post("/factory/run")
async def factory_run(request: Request, db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    form = dict(await request.form())
    symbol = str(form.get("symbol", "")).upper()
    tf = form.get("tf", "15m")
    family = form.get("family", "sessions")
    if family not in ("sessions", "exits"):
        family = "sessions"
    conditions = _conditions_from_form(form)
    if not conditions:
        conditions = [{"field": "rsi", "op": "gte", "value": 0}]  # explicit "always-on" base
    params = _params_from_form(form)
    name = form.get("name") or f"{symbol} {tf} {family} matrix"
    exp = factory.run_experiment(db, user.id, name, family, symbol, tf, conditions, params)
    return RedirectResponse(f"/factory/{exp.id}", status_code=302)


@router.post("/factory/from-scan")
def factory_from_scan(preset: str = Form(...), symbol: str = Form(...),
                      tf: str = Form("15m"), db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    """Scanner → Factory pipeline: a preset's own conditions become the seed;
    its forward-return outcomes ride along as evidence."""
    p = scanner_svc.PRESETS.get(preset)
    if p is None:
        raise HTTPException(404, "No such scanner preset")
    from app.services.outcomes import aggregate_outcomes

    evidence_rows = [g for g in aggregate_outcomes(db, user.id) if g["scan"] == p["label"]]
    conds = [c for c in p["conditions"]
             if c.get("field") in ("rsi", "vwap_dist_atr", "volume_ratio",
                                   "compression", "structure", "session")]
    if not conds:
        conds = [{"field": "rsi", "op": "gte", "value": 0}]
    exp = factory.run_experiment(
        db, user.id, f"{p['label']} → {symbol.upper()} {tf}", "scan_seed",
        symbol.upper(), tf, conds,
        {"direction": "auto", "sl_atr": 1.5, "tp_atr": 2.0, "risk_pct": 1.0,
         "spread": 0.0, "slippage": 0.0, "commission_r": 0.0},
        evidence={"scan": p["label"], "forward_returns": evidence_rows})
    return RedirectResponse(f"/factory/{exp.id}", status_code=302)


def _own_experiment(db: Session, exp_id: int, user: User) -> Experiment:
    exp = db.get(Experiment, exp_id)
    if exp is None or exp.user_id != user.id:
        raise HTTPException(404)
    return exp


@router.get("/factory/{exp_id}")
def factory_detail(exp_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    exp = _own_experiment(db, exp_id, user)
    return templates.TemplateResponse(request, "dash/factory_detail.html", {
        "user": user, "active": "factory", "exp": exp,
    })


@router.post("/factory/{exp_id}/holdout")
def factory_holdout(exp_id: int, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    exp = _own_experiment(db, exp_id, user)
    factory.confirm_holdout(db, exp)
    return RedirectResponse(f"/factory/{exp_id}", status_code=302)


@router.post("/factory/{exp_id}/crossmarket")
def factory_crossmarket(exp_id: int, db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    exp = _own_experiment(db, exp_id, user)
    factory.cross_market(db, exp)
    return RedirectResponse(f"/factory/{exp_id}", status_code=302)


@router.post("/factory/{exp_id}/ablation")
def factory_ablation(exp_id: int, db: Session = Depends(get_db),
                     user: User = Depends(current_user)):
    exp = _own_experiment(db, exp_id, user)
    factory.ablation(db, exp)
    return RedirectResponse(f"/factory/{exp_id}", status_code=302)


# --- Model Lab --------------------------------------------------------------


@router.get("/modellab")
def modellab_home(request: Request, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    models = (db.query(MLModel).filter_by(user_id=user.id)
              .order_by(MLModel.id.desc()).limit(50).all())
    return templates.TemplateResponse(request, "dash/modellab.html", {
        "user": user, "active": "modellab", "models": models, "symbols": _symbols(db),
    })


@router.post("/modellab/train")
def modellab_train(symbol: str = Form(...), tf: str = Form("15m"),
                   horizon: int = Form(8), name: str = Form(""),
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    horizon = max(1, min(96, int(horizon)))
    result = modellab.train_model(
        db, user.id, name or f"{symbol.upper()} {tf} +{horizon} bars",
        symbol.upper(), tf, horizon)
    if isinstance(result, dict):
        return RedirectResponse(f"/modellab?error={result.get('error', 'training failed')}",
                                status_code=302)
    return RedirectResponse(f"/modellab/{result.id}", status_code=302)


@router.get("/modellab/{model_id}")
def modellab_detail(model_id: int, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    model = db.get(MLModel, model_id)
    if model is None or model.user_id != user.id:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "dash/modellab_detail.html", {
        "user": user, "active": "modellab", "m": model,
        # v5.27 — SEALED / SPENT / SPENT_BY_OTHER / LEGACY, with the row.
        "holdout": modellab.holdout_state(db, model),
        "msg": request.query_params.get("msg", ""),
        "error": request.query_params.get("error", ""),
    })


@router.post("/modellab/{model_id}/holdout")
def modellab_holdout(model_id: int, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(current_user)):
    """THE one shot per experiment (v5.27). Audit-logged with its actor;
    refused with the reason when the experiment already spent it."""
    from urllib.parse import quote

    from app.services.audit import audit

    model = db.get(MLModel, model_id)
    if model is None or model.user_id != user.id:
        raise HTTPException(404)
    out = modellab.spend_holdout(db, model, actor=f"user:{user.id}")
    if out.get("error"):
        audit(db, "modellab_holdout_refused", f"model {model.id}: {out['error'][:200]}",
              user_id=user.id, request=request)
        return RedirectResponse(f"/modellab/{model.id}?error={quote(out['error'][:300])}",
                                status_code=302)
    audit(db, "modellab_holdout_spent",
          f"model {model.id} experiment {out['result'].get('experiment_key')} "
          f"acc {out['result'].get('accuracy')} base {out['result'].get('base_rate')}",
          user_id=user.id, request=request)
    return RedirectResponse(f"/modellab/{model.id}?msg=holdout+spent", status_code=302)


# --- Research Brief (v2.1 automated research engine) ------------------------


@router.get("/research-brief")
def research_brief(request: Request, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    from app.models.trading import ResearchBrief

    briefs = db.query(ResearchBrief).order_by(ResearchBrief.id.desc()).limit(30).all()
    return templates.TemplateResponse(request, "dash/research_brief.html", {
        "user": user, "active": "research_brief", "briefs": briefs,
        "latest": briefs[0] if briefs else None,
    })


@router.post("/research-brief/run")
def research_brief_run(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Manual trigger (admin): same bounded pass the nightly runs."""
    if not user.is_admin:
        raise HTTPException(403)
    from app.services import research_engine

    if not research_engine._running.is_set():
        research_engine._running.set()
        import threading

        threading.Thread(target=research_engine._thread_body, daemon=True).start()
    return RedirectResponse("/research-brief?started=1", status_code=302)
