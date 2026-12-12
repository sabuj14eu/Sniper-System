"""P2 read-models: one stored call per closed bar (shadow), outcomes filled once from
stored closed candles by the same rule, calibration per cell. No loop here yet: the loop
is armed only after P1 reports skill (spec §6), by a later release.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.models.trading import Candle
from app.services.market_time import aware, closed_only
from turning_point.config import FROZEN_HASH, QUESTION
from turning_point.freshness import OK, candle_state
from turning_point.models import TpCall
from turning_point.question import BOTTOM, DOWN, TOP, UNKNOWN, UP, atr, brier, evidence_label, first_touch, hit, probabilities, word
from turning_point.skill_test import ensure_config


def make_call(db, sampler, symbol: str, tf: str, now: datetime | None = None, kind: str = "shadow") -> dict:
    """Freshness first: stale or thin candles → UNKNOWN with the reason, nothing stored."""
    now = aware(now) if now else datetime.now(timezone.utc)
    H, L = QUESTION["horizon_bars"], QUESTION["lookback_bars"]
    candles = db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf).order_by(Candle.ts.asc()).all()
    st = candle_state(candles, tf, now)
    if st["state"] != OK:
        return {"symbol": symbol, "tf": tf, "word": UNKNOWN, "state": st["state"], "reason": st["reason"],
                "closed": st["closed"], "newest_age_min": st["newest_age_min"], "stored": False}
    from turning_point.sampler import draw, history_needed

    # 5.204: a library sampler with too little history behind it is UNKNOWN, like thin candles — never a word.
    if len(st["bars"]) < history_needed(sampler):
        return {"symbol": symbol, "tf": tf, "word": UNKNOWN, "state": "TOO_FEW",
                "reason": f"{len(st['bars'])} closed bars; the {sampler.name} library needs {history_needed(sampler)}",
                "stored": False}
    window = st["bars"][-L:]
    as_of = aware(window[-1].ts)
    existing = db.query(TpCall).filter(TpCall.kind == kind, TpCall.symbol == symbol, TpCall.tf == tf,
                                       TpCall.as_of == as_of, TpCall.config_hash == FROZEN_HASH,
                                       TpCall.model_revision == sampler.revision).first()
    if existing:
        return {**_row(existing), "stored": False, "reason": "already called at this bar"}
    a = atr(window)
    if not a or a <= 0:
        return {"symbol": symbol, "tf": tf, "word": UNKNOWN, "state": "NO_ATR", "reason": "ATR is zero", "stored": False}
    ensure_config(db)
    paths = draw(sampler, window, tf, QUESTION["paths"], H, history=st["bars"])
    pr = probabilities(paths, window[-1].close, a)
    row = TpCall(kind=kind, segment="", symbol=symbol, tf=tf, as_of=as_of, sampler=sampler.name,
                 model_repo=sampler.repo, model_revision=sampler.revision, config_hash=FROZEN_HASH,
                 n_paths=pr["n"], horizon=H, atr=a, now_close=window[-1].close, p_up=pr["p_up"],
                 p_down=pr["p_down"], p_range=pr["p_range"], word=word(pr["p_up"], pr["p_down"]))
    db.add(row)
    db.commit()
    return {**_row(row), "stored": True, "state": OK, "newest_age_min": st["newest_age_min"]}


def fill_outcomes(db, now: datetime | None = None) -> int:
    """Outcome = first_touch over the H CLOSED candles after as_of. Filled once, never edited."""
    now = aware(now) if now else datetime.now(timezone.utc)
    filled = 0
    for r in db.query(TpCall).filter(TpCall.outcome.is_(None)).all():
        after = db.query(Candle).filter(Candle.symbol == r.symbol, Candle.tf == r.tf, Candle.ts > r.as_of) \
                  .order_by(Candle.ts.asc()).limit(r.horizon + 2).all()
        bars = closed_only(after, r.tf, now)[:r.horizon]
        if len(bars) < r.horizon:
            continue
        r.outcome = first_touch([b.close for b in bars], r.now_close, r.atr, horizon=r.horizon)
        r.outcome_at = aware(bars[-1].ts)
        r.outcome_filled_at = now
        filled += 1
    db.commit()
    return filled


def calibration(db, symbol: str | None = None, tf: str | None = None, kinds=("shadow", "live")) -> list[dict]:
    """Per cell (symbol × tf × word): n, hits, hit rate, Brier, label. Never pooled across cells."""
    q = db.query(TpCall).filter(TpCall.outcome.isnot(None), TpCall.kind.in_(list(kinds)),
                                TpCall.config_hash == FROZEN_HASH)
    if symbol:
        q = q.filter(TpCall.symbol == symbol)
    if tf:
        q = q.filter(TpCall.tf == tf)
    cells: dict[tuple, list] = {}
    for r in q.all():
        cells.setdefault((r.symbol, r.tf, r.word, r.model_revision), []).append(r)
    out = []
    for (sym, tf_, w, rev), rows in sorted(cells.items()):
        n = len(rows)
        hits = sum(1 for r in rows if hit(w, r.outcome))
        side = DOWN if w == TOP else UP if w == BOTTOM else None
        b = (sum(brier(r.p_down if side == DOWN else r.p_up, r.outcome == side) for r in rows) / n) if side else None
        out.append({"symbol": sym, "tf": tf_, "word": w, "model_revision": rev, "n": n, "hits": hits,
                    "hit_rate": (hits / n) if side else None, "brier": b, "label": evidence_label(n)})
    return out


def _row(r: TpCall) -> dict:
    return {"id": r.id, "symbol": r.symbol, "tf": r.tf, "as_of": r.as_of.isoformat() if r.as_of else None,
            "word": r.word, "p_up": r.p_up, "p_down": r.p_down, "p_range": r.p_range, "atr": r.atr,
            "now_close": r.now_close, "n_paths": r.n_paths, "horizon": r.horizon, "sampler": r.sampler,
            "model_repo": r.model_repo, "model_revision": r.model_revision, "config_hash": r.config_hash,
            "outcome": r.outcome}
