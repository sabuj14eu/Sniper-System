"""Scanner — UI over the Scanner Engine (app/services/scanner.py).

Constitutional rules enforced here:
- Results are zones and facts, never entry instructions.
- The scanner cannot execute anything (no execution surface exists).
- Stale-data exclusions are always shown, never silent.
- Every match is stored as a ScanObservation (research dataset).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import MarketBias, SavedScan, ScanObservation
from app.models.user import User
from app.services import outcomes as outcomes_svc
from app.services import scanner
from app.templating import templates

router = APIRouter(tags=["scanner"])

# v5.12 — NVDA joins. This list is what the Daily Market Brief writer
# iterates (services/brief.maybe_refresh), so a symbol absent here gets
# NO brief no matter how many candles it has — which is why NVDA showed
# a full desk and an empty brief. A hardcoded universe is a SECOND place
# that must be told about a new asset, after SYMBOL_ALIASES; both are
# now named in OPEN_ITEMS so the third one is not discovered live.
# COST, stated because it is not free: each symbol here is one AI brief
# per session block. Nine symbols instead of eight is roughly +12% brief
# spend, which is why this grew by ONE named asset rather than being
# pointed at every tracked symbol.
CORE_UNIVERSE = ["GOLD", "SILVER", "US100", "US30", "EURUSD", "USDJPY",
                 "BTC", "ETH", "NVDA"]


def _universe(db: Session) -> list[str]:
    tracked = [b.symbol for b in db.query(MarketBias).all() if b.symbol not in scanner.MACRO_SYMBOLS]
    merged = list(dict.fromkeys(CORE_UNIVERSE + tracked))
    return merged


def _conditions_from_params(p) -> list[dict]:
    """Build engine conditions from the (all-optional) form fields."""
    conds: list[dict] = []
    if p.get("trend") in ("bullish", "bearish", "neutral"):
        conds.append({"field": "trend", "op": "eq", "value": p["trend"]})
    if p.get("regime") in ("BULL TREND", "BEAR TREND", "RANGE"):
        conds.append({"field": "regime", "op": "eq", "value": p["regime"]})
    if p.get("regime") == "TRENDING":
        conds.append({"field": "regime", "op": "in", "value": ["BULL TREND", "BEAR TREND"]})
    for key, field, op in [
        ("min_score", "score", "gte"), ("council_min", "council_min", "gte"),
        ("max_vwap", "vwap_dist_atr", "lte"), ("rsi_min", "rsi", "gte"),
        ("rsi_max", "rsi", "lte"), ("vol_min", "volume_ratio", "gte"),
        ("compression_max", "compression", "lte"),
    ]:
        val = p.get(key, "")
        if val not in ("", None):
            try:
                conds.append({"field": field, "op": op, "value": float(val)})
            except ValueError:
                pass
    if p.get("structure") in ("HH/HL", "LH/LL", "MIXED"):
        conds.append({"field": "structure", "op": "eq", "value": p["structure"]})
    if p.get("news_max") in ("LOW", "ELEVATED", "HIGH"):
        conds.append({"field": "news", "value": p["news_max"]})
    return conds


@router.get("/scanner")
def scanner_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    p = dict(request.query_params)
    tf = p.get("tf", "15m")
    if tf not in scanner.TF_MINUTES:
        tf = "15m"

    scan_name, conditions = None, []
    if p.get("preset") in scanner.PRESETS:
        preset = scanner.PRESETS[p["preset"]]
        scan_name, conditions = preset["label"], preset["conditions"]
    elif p.get("saved"):
        saved = db.get(SavedScan, int(p["saved"])) if p["saved"].isdigit() else None
        if saved and saved.user_id == user.id:
            scan_name, conditions, tf = saved.name, saved.conditions, saved.tf
    elif p.get("run"):
        conditions = _conditions_from_params(p)
        scan_name = "Custom scan"

    result = None
    if conditions:
        result = scanner.run_scan(db, conditions, _universe(db), tf, user.id)
        for row in result["matches"]:
            db.add(ScanObservation(
                user_id=user.id, scan_name=scan_name or "Custom scan", symbol=row["symbol"],
                tf=tf, zone=row["zone"], score=row["score"],
                snapshot={k: row.get(k) for k in
                          ("trend", "regime", "rsi", "vwap_dist_atr", "volume_ratio",
                           "compression", "structure", "news", "session",
                           "council_approve", "council_total", "lifecycle",
                           "last_close", "atr")},  # point-in-time features
                # (last_close/atr also anchor after-the-fact outcome tracking)
            ))
        db.commit()

    saved_scans = db.query(SavedScan).filter_by(user_id=user.id).order_by(SavedScan.id.desc()).all()
    recent_obs = (
        db.query(ScanObservation).filter_by(user_id=user.id)
        .order_by(ScanObservation.id.desc()).limit(15).all()
    )
    return templates.TemplateResponse(request, "dash/scanner.html", {
        "user": user, "active": "scanner",
        "presets": scanner.PRESETS, "params": p, "tf": tf,
        "scan_name": scan_name, "conditions": conditions, "result": result,
        "saved_scans": saved_scans, "recent_obs": recent_obs,
        "universe": _universe(db),
    })


@router.post("/scanner/save")
async def scanner_save(request: Request, name: str = Form(...), db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    form = dict(await request.form())
    conditions = _conditions_from_params(form)
    if form.get("preset") in scanner.PRESETS:
        conditions = scanner.PRESETS[form["preset"]]["conditions"]
    if not conditions:
        return RedirectResponse("/scanner", status_code=302)
    tf = form.get("tf", "15m")
    db.add(SavedScan(user_id=user.id, name=name[:120], conditions=conditions,
                     tf=tf if tf in scanner.TF_MINUTES else "15m"))
    db.commit()
    return RedirectResponse("/scanner", status_code=302)


@router.post("/scanner/saved/{scan_id}/delete")
def scanner_delete(scan_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    saved = db.get(SavedScan, scan_id)
    if saved and saved.user_id == user.id:
        db.delete(saved)
        db.commit()
    return RedirectResponse("/scanner", status_code=302)


@router.get("/scanner/history")
def scanner_history(request: Request, symbol: str = "", page: int = 1,
                    db: Session = Depends(get_db), user: User = Depends(current_user)):
    outcomes_svc.compute_outcomes(db)  # fill any horizons that became answerable
    q = db.query(ScanObservation).filter_by(user_id=user.id)
    if symbol:
        q = q.filter_by(symbol=symbol.upper())
    total = q.count()
    rows = q.order_by(ScanObservation.id.desc()).offset((page - 1) * 50).limit(50).all()
    return templates.TemplateResponse(request, "dash/scanner_history.html", {
        "user": user, "active": "scanner", "rows": rows, "total": total,
        "page": page, "pages": max(1, -(-total // 50)), "symbol": symbol.upper(),
    })


@router.get("/scanner/outcomes")
def scanner_outcomes(request: Request, db: Session = Depends(get_db),
                     user: User = Depends(current_user)):
    """Aggregate what happened AFTER observations, by scan and zone.
    Research evidence for Strategy Builder — never an execution signal."""
    outcomes_svc.compute_outcomes(db)
    groups = outcomes_svc.aggregate_outcomes(db, user.id)
    pending = (db.query(ScanObservation)
               .filter_by(user_id=user.id, outcome_status="pending").count())
    return templates.TemplateResponse(request, "dash/scanner_outcomes.html", {
        "user": user, "active": "scanner", "outcome_groups": groups, "pending": pending,
        "horizons": [h for h, _ in outcomes_svc.HORIZONS],
        "low_n": outcomes_svc.LOW_SAMPLE_N, "presets": scanner.PRESETS,
    })
