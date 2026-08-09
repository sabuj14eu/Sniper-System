"""Brother Automated Research Engine (v2.1) — the nightly discovery loop.

Every night: data-quality gate -> bounded predefined experiments through the
full honest pipeline (engine v2, walk-forward, Monte Carlo, robustness
gates) -> one morning brief. Constitutional limits:
- BOUNDED search (families x symbols hard-capped) — no infinite dredging;
- candidates are RESEARCH CANDIDATES; the one-shot holdout stays MANUAL;
- nothing here promotes, executes, or modifies v18/v7 — ever;
- NO NEW ROBUST STRATEGY is the expected verdict and is reported proudly.
"""
from __future__ import annotations

import logging
import threading

from sqlalchemy import func

from app.models.trading import Candle, Experiment, ResearchBrief
from app.models.user import User, utcnow
from app.services import factory
from app.services.market_time import closed_only

log = logging.getLogger("brotherbot.research")

MAX_SYMBOLS_PER_NIGHT = 3
FAMILIES = ("sessions", "exits")          # predefined, never grown at runtime
RUN_AFTER_UTC_HOUR = 2
_running = threading.Event()

BASE_CONDITIONS = [{"field": "rsi", "op": "gte", "value": 0}]
BASE_PARAMS = {"direction": "auto", "sl_atr": 1.5, "tp_atr": 2.0, "risk_pct": 1.0,
               "spread": 0.0, "slippage": 0.0, "commission_r": 0.02}


def _ready_symbols(db) -> list[str]:
    rows = (db.query(Candle.symbol, func.count()).filter(Candle.tf == "15m")
            .group_by(Candle.symbol)
            .having(func.count() >= factory.MIN_EXPERIMENT_CANDLES)
            .order_by(func.count().desc()).all())
    return [s for s, _ in rows[:MAX_SYMBOLS_PER_NIGHT]]


def run_research(db) -> ResearchBrief:
    """One full bounded research pass; writes and returns the brief."""
    admin = (db.query(User).filter(User.role.in_(("admin", "superadmin")))
             .order_by(User.id).first())
    symbols = _ready_symbols(db)
    experiments, variants = [], 0
    rejected_reasons: dict[str, int] = {}
    candidates = []
    for symbol in symbols:
        for family in FAMILIES:
            exp = factory.run_experiment(
                db, admin.id, f"nightly {symbol} {family}", family, symbol, "15m",
                list(BASE_CONDITIONS), dict(BASE_PARAMS))
            experiments.append(exp.id)
            for v in exp.variants:
                variants += 1
                for r in (v.get("robustness") or {}).get("reasons", []):
                    key = r.split("(")[0].split(" below")[0].strip()[:60]
                    rejected_reasons[key] = rejected_reasons.get(key, 0) + 1
            if exp.champion:
                candidates.append({
                    "experiment_id": exp.id, "symbol": symbol, "family": family,
                    "label": exp.champion["label"], "score": exp.champion["score"],
                    "oos_pf": (exp.champion.get("summary") or {}).get("oos_pf"),
                    "status": "RESEARCH CANDIDATE — holdout NOT spent (manual one-shot)",
                })
    top_reasons = sorted(rejected_reasons.items(), key=lambda kv: -kv[1])[:5]
    brief = ResearchBrief(
        run_date=utcnow().strftime("%Y-%m-%d"),
        summary={
            "symbols": symbols, "experiments": experiments,
            "variants_tested": variants,
            "variants_rejected": variants - len(candidates),
            "candidates": candidates,
            "top_rejection_reasons": [{"reason": r, "n": n} for r, n in top_reasons],
            "verdict": (f"{len(candidates)} RESEARCH CANDIDATE(S) — review + spend holdout manually"
                        if candidates else "NO NEW ROBUST STRATEGY"),
            "note": "bounded predefined search; holdout manual; nothing auto-promotes",
        })
    db.add(brief)
    db.commit()
    log.info("research brief %s: %s", brief.run_date, brief.summary["verdict"])
    return brief


def _thread_body():
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        run_research(db)
    except Exception:
        log.exception("nightly research failed")
    finally:
        db.close()
        _running.clear()


def maybe_run_nightly(db) -> bool:
    """Called by the sweeper every minute — cheap check, heavy work in a
    daemon thread so the app never blocks."""
    from app.config import get_settings

    if not get_settings().sweeper_enabled:
        return False  # tests / maintenance: never spawn the research thread
    now = utcnow()
    if now.hour < RUN_AFTER_UTC_HOUR or _running.is_set():
        return False
    today = now.strftime("%Y-%m-%d")
    if db.query(ResearchBrief).filter_by(run_date=today).first() is not None:
        return False
    _running.set()
    threading.Thread(target=_thread_body, daemon=True, name="research-nightly").start()
    return True
