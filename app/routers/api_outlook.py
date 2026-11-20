"""OUTLOOK READ ROUTES (v5.210) — three GETs so the Terminal can show what three pages show.

Shyam, 2026-11-20: "the terminal page needs to update". The Terminal recalculates nothing; it shows what the
platform hands it. Market Outlook (5.209), the system's own calls (5.210) and the Turning Point record
(5.204) were HTML only. These are their doors — each returns the page's own read model, verbatim, with its
rule and `as_of`. Not one calculation is new.

    GET /api/v1/market/outlook?symbol=    market_scenarios.daily_read + overview + the system's record
    GET /api/v1/ledger/system             analyst_ledger.system_ledger (the system's calls and scoreboard)
    GET /api/v1/turning-points?rows=0|1   turning_point_record.record (rows left out unless asked for)

GET only, `api_or_brain` like every read route. Nothing here writes, and nothing that can reach an executor
reads these: a state, a level and a count are information — never a direction for a setup. UNKNOWN and
SERIES FAULT are answers (200), not errors; 404 stays "this build has no such route".
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import utcnow
from app.routers.api_evidence import READER_CONTRACT, wire
from app.routers.api_v1 import api_or_brain

router = APIRouter(prefix="/api/v1", tags=["api-outlook"])

PLAIN = {
    "outlook": "Three questions from closed daily candles: where price HAS been heading, the level where it gets "
               "interesting, and the daily close that would prove the reading wrong. A state, not a forecast.",
    "ledger": "The system writes down its own daily-trend call per asset and the candles score it. Equal distance "
              "both ways, so a coin is right half the time. Under 20 finished calls the verdict is UNPROVEN.",
    "turning_points": "The score of an old exam, not today's price: how often a model's 'falls first' or 'rises "
                      "first' came true, against how often it happens anyway.",
}


@router.get("/market/outlook")
def market_outlook_feed(symbol: str = "", db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """What `/market-outlook` shows: the three answers for one asset, the one-line table for the core universe,
    and the system's counted record. The EMA context is not repeated here — `evidence/context` carries it."""
    from app.routers.scanner_page import CORE_UNIVERSE
    from app.routers.webhooks import canonical_symbol
    from app.services import analyst_ledger as ledger
    from app.services import market_scenarios as ms

    now = utcnow()
    sym = canonical_symbol(symbol) if symbol.strip() else CORE_UNIVERSE[0]
    symbols = list(CORE_UNIVERSE) + ([sym] if sym not in CORE_UNIVERSE else [])
    return wire({"rule": ms.RULE, "as_of": now, "symbol": sym, "authority": ms.AUTHORITY, "plain": PLAIN["outlook"],
                 "read": ms.daily_read(db, sym, now), "overview": ms.overview(db, symbols, now),
                 "track": ledger.system_summary(db, sym, now), "read_only": True,
                 "reader_contract": READER_CONTRACT})


@router.get("/ledger/system")
def system_ledger_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """The system's own calls and their scoreboard. Outside analysts' rows are a user's own and are not here."""
    from app.services import analyst_ledger as ledger

    return wire({**ledger.system_ledger(db, utcnow()), "plain": PLAIN["ledger"], "read_only": True,
                 "reader_contract": READER_CONTRACT})


@router.get("/turning-points")
def turning_points_feed(rows: int = 0, db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """The Turning Point test record as `/turning-points` computes it. The stored rows behind each cell are
    left out unless `rows=1` (they are hundreds per cell)."""
    from app.services.turning_point_record import record

    p = record(db, utcnow())
    if not rows:
        for c in p["cells"]:
            for seg in ("search", "holdout"):
                if c.get(seg):
                    c[seg] = {k: v for k, v in c[seg].items() if k != "rows"}
    return wire({**p, "rule": "turning-point-record-v1", "plain": PLAIN["turning_points"], "read_only": True,
                 "reader_contract": READER_CONTRACT})
