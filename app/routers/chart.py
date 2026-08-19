"""📈 LIVE BRIDGE — the HTTPS proxy in front of the bot box candle feed
(v4.21), and a transport-check page in front of the proxy.

THE ONLY MODULE ALLOWED TO IMPORT `app.services.bridge`. That is enforced
by `tests/test_chart_bridge.py`, not by convention: two writers of one
feed, or an analytics lane quietly reading forming candles, are exactly
the bugs the repaint firewall exists to prevent, and both start as an
innocent import somewhere else.

WHAT THIS IS NOT. It is not the chart itself. The chart, the NY column
and the position-management panel are specified in the bot box's
`TRADE_DESK_LIVE_MGMT_WORK_ORDER.md` (rev 2), which arrives as a
`kind:"doc"` artifact and is readable at `/brain-docs`. Those are built to
that file. This module is the transport underneath them, shipped first so
the bridge key can be issued in one ceremony instead of two.

Rule 1 is untouched: data flows bot box → platform → browser. There is no
request this proxy can make that places, modifies or cancels an order, and
no database write anywhere in the path.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services.bridge import (
    ALLOWED_TF,
    DEFAULT_N,
    MAX_N,
    BridgeError,
    fetch_chart_candles,
)
from app.services.bridge_config import resolve, status
from app.templating import templates

router = APIRouter(tags=["chart"])


@router.get("/chart/candles.json")
def chart_candles(symbol: str = Query(...), tf: str = Query("1"),
                  n: int = Query(DEFAULT_N, ge=1, le=MAX_N),
                  db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    """Proxy one live candle request to the bot box bridge.

    Signed-in users only — this is a dashboard data route, not a public
    API. A dead or stale bridge answers 200 with a named state so the
    page can show it; only OUR OWN bad input is a 400.
    """
    creds = resolve(db)
    try:
        data = fetch_chart_candles(symbol, tf, n,
                                   url=creds["url"], key=creds["key"])
    except BridgeError as exc:
        return JSONResponse({"state": "BAD_REQUEST", "error": str(exc),
                             "candles": []}, status_code=400)
    # Datetimes to ISO for the browser; everything else passes verbatim.
    for k in ("fetched_at", "last_ts"):
        if data.get(k) is not None:
            data[k] = data[k].isoformat()
    return JSONResponse(data)


@router.get("/live-bridge")
def live_bridge(request: Request, symbol: str = "BTC", tf: str = "1",
                n: int = 20, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """🔌 Transport check: is the live feed reachable, and what is it
    actually sending? Deliberately plain — the last few raw bars, the
    repaint flags, the age of the newest bar. When the work order's chart
    is built, this page stays as the thing you open when the chart looks
    wrong, to see whether the fault is the feed or the drawing."""
    creds = resolve(db)
    try:
        feed = fetch_chart_candles(symbol, tf, min(int(n or 20), 200),
                                   url=creds["url"], key=creds["key"])
        bad = ""
    except BridgeError as exc:
        feed, bad = None, str(exc)
    return templates.TemplateResponse(request, "dash/live_bridge.html", {
        "user": user, "active": "live_bridge", "now": utcnow(),
        "feed": feed, "bad_request": bad, "configured": bool(creds["url"]),
        "creds": status(db),
        "symbol": (symbol or "").upper(), "tf": tf, "n": n,
        "timeframes": ALLOWED_TF,
    })
