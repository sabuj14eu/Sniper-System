"""ANY-ASSET VIEWER — the page and its two readings (v5.304), at /crypto-hunter/viewer.

Shyam, 26 Dec 2026: a screen on which ANY Binance pair opens as a chart with the indicators the terminal has and the
scanner's entry / SL / TP1 / TP2, "only display", "no store or nothing modifying old anything", usable on a phone.

Three GETs and nothing else. No POST, no table read or written, no signal, no alert, no order field. The two data
routes ask Binance's PUBLIC market data when a person opens a chart (`app.services.asset_viewer_feed`, SPOT only, one attempt, its own
low ceiling) and answer from memory. A person must be signed in; the page keeps his choices in HIS browser only.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response

from app.deps import current_user
from app.models.user import User
from app.templating import templates

router = APIRouter(tags=["crypto-viewer"])
PREFIX = "/crypto-hunter/viewer"
NO_STORE = {"Cache-Control": "no-store"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _json(request: Request, payload: dict) -> Response:
    """The answer as JSON, compressed when the browser takes it: a chart is about 350 KB plain and a phone reads it
    again every minute."""
    raw = json.dumps(payload, separators=(",", ":"), allow_nan=False, default=str).encode()
    if "gzip" in (request.headers.get("accept-encoding") or "").lower() and len(raw) > 2048:
        return Response(gzip.compress(raw, 5), media_type="application/json", headers={**NO_STORE, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(raw, media_type="application/json", headers=NO_STORE)


@router.get(PREFIX, response_class=HTMLResponse)
def viewer_page(request: Request, user: User = Depends(current_user)):
    from app.services.asset_viewer import NOTE, QUOTES, TIMEFRAMES, catalogue
    from app.services.asset_viewer_feed import MARKET_LABEL, MARKETS, clean_symbol

    p = request.query_params
    market = p.get("market") if p.get("market") in MARKETS else MARKETS[0]
    tf = p.get("tf") if p.get("tf") in TIMEFRAMES else "15m"
    cat = catalogue()
    return templates.TemplateResponse(request, "dash/cryptohunter/viewer.html",
                                      {"user": user, "symbol": clean_symbol(p.get("symbol", "")) or "BTCUSDT", "market": market, "tf": tf,
                                       "timeframes": TIMEFRAMES, "markets": [(m, MARKET_LABEL[m]) for m in MARKETS], "indicators": cat["indicators"],
                                       "studies": cat["studies"], "study_kinds": cat["kinds"], "study_max": cat["max"], "quotes": QUOTES, "note": NOTE,
                                       "prefix": PREFIX}, headers=NO_STORE)


@router.get(PREFIX + "/list")
def viewer_list(request: Request, user: User = Depends(current_user)):
    """Every symbol of one Binance market with its 24-hour numbers, as the exchange answers now. Nothing is stored."""
    from app.services.asset_viewer import market_list
    from app.services.asset_viewer_feed import get_feed

    return _json(request, market_list(get_feed(), (request.query_params.get("market") or "spot")[:8], _now()))


@router.get(PREFIX + "/data")
def viewer_data(request: Request, user: User = Depends(current_user)):
    """One pair on one timeframe: bars read from Binance now, the terminal's own indicators on them, and what the
    scanner's rules say. Display only; nothing is stored and nothing is a signal."""
    from cryptohunter.config import ConfigError
    from app.services.asset_viewer import DEFAULT_BARS, view
    from app.services.asset_viewer_feed import get_feed

    p = request.query_params
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    try:
        out = view(get_feed(), (p.get("market") or "spot")[:8], (p.get("symbol") or "")[:32], (p.get("tf") or "15m")[:4], _now(), bars,
                   (p.get("studies") or "")[:600], p.get("smc") == "1")
    except ConfigError as exc:
        out = {"error": "the scanner's threshold file could not be read: %s" % str(exc)[:160], "kind": "CONFIG", "stored": False, "is_signal": False}
    return _json(request, out)
