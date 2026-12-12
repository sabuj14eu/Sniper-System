"""P1 — the OFFLINE SKILL TEST (spec §6). Before any card: does the sampler beat the base
rate at the fixed question on OUR instruments?

Per symbol × tf, over the stored CLOSED candles: the first 80% is the SEARCH segment (read
as often as needed); the newest 20% is the HOLDOUT, spent ONCE per (symbol, tf, config hash,
model revision) — a second holdout run is refused, never re-armed. Every as-of point stores
a tp_calls row (kind=skill) with its outcome, so the report can always be recomputed from
rows and never from memory. "NO ROBUST EDGE" is a success.
"""
from __future__ import annotations

import sys
import time
from datetime import datetime, timezone

from app.models.trading import Candle
from app.services.market_time import aware, closed_only
from turning_point.config import FROZEN_HASH, QUESTION
from turning_point.models import TpCall, TpConfig
from turning_point.question import (BOTTOM, DOWN, NONE, TOP, UP, atr, brier, evidence_label, first_touch, hit,
                                    probabilities, word)

SEARCH, HOLDOUT = "search", "holdout"


def ensure_config(db) -> str:
    if db.get(TpConfig, FROZEN_HASH) is None:
        db.add(TpConfig(hash=FROZEN_HASH, question=dict(QUESTION)))
        db.flush()
    return FROZEN_HASH


def as_of_indexes(n_bars: int, segment: str, step: int, max_points: int,
                  lookback: int = QUESTION["lookback_bars"], horizon: int = QUESTION["horizon_bars"],
                  share: float = QUESTION["holdout_share"], anchor: int | None = None) -> list[int]:
    """The grid of as-of points (newest closed bar of each call), ANCHORED TO THE DATA.

    5.190's grid hung off the newest bar, so two bars arriving between two runs of the same cell
    shifted every point by two hours: run 2 computed near-duplicates of run 1 (22 of 24 outcome bars
    shared) and the report would have counted them twice. Now the grid starts at the oldest usable
    bar — or, when the cell already has rows, on the residue of its oldest stored point (`anchor`,
    an index), so every later run lands exactly on the stored points and skips them — and steps
    `step` bars. A cap keeps every ceil(len/max)-th grid point from the origin, so 30 points are a
    subset of 60 (nested), never a shifted set.
    Search: context and outcome inside the first 80%. Holdout: outcome inside the last 20% (the
    context may reach back into the search bars; that is history, not leakage)."""
    split = int(n_bars * (1 - share))
    if segment == SEARCH:
        start, end = lookback - 1, split - 1 - horizon
    else:
        start, end = max(lookback - 1, split), n_bars - 1 - horizon
    step = max(1, step)
    origin = start if anchor is None else start + ((anchor - start) % step)
    if end < origin:
        return []
    grid = list(range(origin, end + 1, step))
    if max_points > 0 and len(grid) > max_points:
        grid = grid[::-(-len(grid) // max_points)]
    return grid


def independent_rows(rows, tf: str, horizon: int = QUESTION["horizon_bars"]) -> list:
    """A SPLIT SAMPLE IS A SMALLER SAMPLE, and an overlapping one is too: two points whose outcome
    windows share bars are one piece of evidence, not two. Keep rows whose as_of is at least H bars
    (H bar-lengths of clock time; a weekend gap only makes this stricter) after the last kept row."""
    from datetime import timedelta
    from app.services.market_time import TF_SECONDS

    gap = timedelta(seconds=TF_SECONDS.get(tf, 0) * horizon)
    out, last = [], None
    for r in sorted(rows, key=lambda r: aware(r.as_of)):
        if last is None or aware(r.as_of) - last >= gap:
            out.append(r)
            last = aware(r.as_of)
    return out


def holdout_spent(db, symbol: str, tf: str, revision: str) -> bool:
    return db.query(TpCall.id).filter(TpCall.kind == "skill", TpCall.segment == HOLDOUT, TpCall.symbol == symbol,
                                      TpCall.tf == tf, TpCall.config_hash == FROZEN_HASH,
                                      TpCall.model_revision == revision).first() is not None


def run_cell(db, sampler, symbol: str, tf: str, segment: str = SEARCH, step: int = 24, max_points: int = 60,
             now: datetime | None = None) -> dict:
    """One symbol × tf × segment. Stores rows, returns the cell report."""
    now = aware(now) if now else datetime.now(timezone.utc)
    H, L = QUESTION["horizon_bars"], QUESTION["lookback_bars"]
    candles = db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf).order_by(Candle.ts.asc()).all()
    bars = closed_only(candles, tf, now)
    base = {"symbol": symbol, "tf": tf, "segment": segment, "config_hash": FROZEN_HASH,
            "sampler": sampler.name, "model_repo": sampler.repo, "model_revision": sampler.revision,
            "closed_bars": len(bars)}
    from turning_point.sampler import draw, history_needed

    need = history_needed(sampler)        # 5.204: a library sampler starts where its library is deep enough
    if len(bars) < max(QUESTION["min_bars"], need) + H:
        return {**base, "state": "TOO_FEW",
                "reason": f"{len(bars)} closed bars; need {max(QUESTION['min_bars'], need) + H}", "points": 0}
    if segment == HOLDOUT and holdout_spent(db, symbol, tf, sampler.revision):
        return {**base, "state": "HOLDOUT_SPENT",
                "reason": "the holdout for this (symbol, tf, config, revision) was spent once already; it never re-arms",
                "points": 0}
    ensure_config(db)
    # Anchor the grid to the cell's oldest stored point (any segment) so reruns land on stored points.
    pos = {aware(b.ts): i for i, b in enumerate(bars)}
    oldest = db.query(TpCall.as_of).filter(TpCall.kind == "skill", TpCall.symbol == symbol, TpCall.tf == tf,
                                           TpCall.config_hash == FROZEN_HASH,
                                           TpCall.model_revision == sampler.revision) \
               .order_by(TpCall.as_of.asc()).first()
    anchor = pos.get(aware(oldest[0])) if oldest else None
    idx = as_of_indexes(len(bars), segment, step, max_points, lookback=max(L, need), anchor=anchor)
    if not idx:
        return {**base, "state": "TOO_FEW", "reason": "no as-of point fits lookback + horizon in this segment",
                "points": 0}
    # Restart-safe: a point already stored for this cell (same segment, config, revision) is skipped,
    # so an interrupted SEARCH run resumes where it stopped. Every row is committed as it is made and
    # a progress line goes to stderr — a run of hours must not be silent, and a crash at hour two must
    # not lose hour one. (A holdout never resumes: any holdout row refuses the run, above.)
    stored = {aware(r.as_of) for r in db.query(TpCall).filter(
        TpCall.kind == "skill", TpCall.segment == segment, TpCall.symbol == symbol, TpCall.tf == tf,
        TpCall.config_hash == FROZEN_HASH, TpCall.model_revision == sampler.revision).all()}
    new_rows, skipped = 0, 0
    for k, i in enumerate(idx, 1):
        window = bars[i - L + 1:i + 1] if i - L + 1 >= 0 else bars[:i + 1]
        as_of = aware(window[-1].ts)
        if as_of in stored:
            skipped += 1
            continue
        a = atr(window)
        if not a or a <= 0:
            continue
        now_close = window[-1].close
        t0 = time.monotonic()
        paths = draw(sampler, window, tf, QUESTION["paths"], H, history=bars[:i + 1])
        secs = time.monotonic() - t0
        pr = probabilities(paths, now_close, a)
        w = word(pr["p_up"], pr["p_down"])
        distinct = len({tuple(round(x, 6) for x in path) for path in paths})
        future = [b.close for b in bars[i + 1:i + 1 + H]]
        oc = first_touch(future, now_close, a)
        db.add(TpCall(note=f"distinct_paths={distinct}",kind="skill", segment=segment, symbol=symbol, tf=tf, as_of=as_of,
                      sampler=sampler.name, model_repo=sampler.repo, model_revision=sampler.revision,
                      config_hash=FROZEN_HASH, n_paths=pr["n"], horizon=H, atr=a, now_close=now_close,
                      p_up=pr["p_up"], p_down=pr["p_down"], p_range=pr["p_range"], word=w, seconds=round(secs, 3),
                      outcome=oc, outcome_at=aware(bars[i + H].ts), outcome_filled_at=now))
        db.commit()
        new_rows += 1
        print(f"[{k}/{len(idx)}] {symbol} {tf} {segment} as_of {as_of:%Y-%m-%d %H:%M}Z p_up {pr['p_up']:.2f} "
              f"p_down {pr['p_down']:.2f} {w} → {oc} · distinct {distinct}/{pr['n']} · {secs:.0f}s",
              file=sys.stderr, flush=True)
    rows = cell_rows(db, symbol, tf, segment, sampler.revision)     # the report is recomputed from ROWS
    return {**base, "state": "DONE", "points": len(rows), "new_rows": new_rows, "skipped_stored": skipped,
            **cell_report(rows, tf)}


def cell_rows(db, symbol: str, tf: str, segment: str, revision: str) -> list:
    return db.query(TpCall).filter(TpCall.kind == "skill", TpCall.segment == segment, TpCall.symbol == symbol,
                                   TpCall.tf == tf, TpCall.config_hash == FROZEN_HASH,
                                   TpCall.model_revision == revision).order_by(TpCall.as_of.asc()).all()


def cell_report(rows, tf: str = "1h") -> dict:
    """Base rate vs hit rate per word, Brier per side, Evidence-Law labels — over the INDEPENDENT rows
    (non-overlapping outcome windows); `independent` says how many of `rows` that is. Pure."""
    rows = independent_rows(rows, tf)
    n = len(rows)
    if n == 0:
        return {"independent": 0, "base": {}, "words": {}, "brier_down": None, "brier_up": None,
                "seconds_per_point": None}
    base = {k: sum(1 for r in rows if r.outcome == k) / n for k in (DOWN, UP, NONE)}
    words = {}
    for w, side in ((TOP, DOWN), (BOTTOM, UP)):
        sub = [r for r in rows if r.word == w]
        hits = sum(1 for r in sub if hit(w, r.outcome))
        m = len(sub)
        hr = hits / m if m else None
        words[w] = {"n": m, "hits": hits, "hit_rate": hr, "base_rate": base[side],
                    "lift": (hr - base[side]) if hr is not None else None, "lift_needed": lift_needed(m, base[side]),
                    "label": evidence_label(m), "verdict": verdict(m, hr, base[side])}
    return {"independent": n, "base": base, "words": words,
            "brier_down": sum(brier(r.p_down, r.outcome == DOWN) for r in rows) / n,
            "brier_up": sum(brier(r.p_up, r.outcome == UP) for r in rows) / n,
            "seconds_per_point": sum((r.seconds or 0) for r in rows) / n}


def lift_needed(n: int, base_rate: float, z: float = 1.645) -> float:
    """How far above the base rate a hit rate must sit before it is more than sampling noise:
    z standard errors of a binomial at the base rate (one-sided 95%). n=22, base 0.53 → +0.175."""
    if n <= 0:
        return 1.0
    return z * (base_rate * (1 - base_rate) / n) ** 0.5


def verdict(n: int, hit_rate: float | None, base_rate: float) -> str:
    """5.192: SILVER 1h printed EDGE CANDIDATE for 12 hits in 22 against 11.7 expected — a hit rate a
    hair above the base rate is noise, not a candidate. The word now needs the lift to clear the noise."""
    if n < 20 or hit_rate is None:
        return "UNPROVEN (n<20 is luck)"
    need = lift_needed(n, base_rate)
    lift = hit_rate - base_rate
    if lift <= 0:
        return "NO ROBUST EDGE (hit rate not above the base rate) — a valid end"
    if lift <= need:
        return (f"NO ROBUST EDGE (lift +{lift:.2f} is within sampling noise; +{need:.2f} needed at n={n}) "
                f"— a valid end")
    return (f"EDGE CANDIDATE (lift +{lift:.2f} clears the +{need:.2f} noise floor) — {evidence_label(n)}; "
            f"two independent populations must agree before it is a rule")


def report_text(cells: list[dict]) -> str:
    """Words for Shyam, selection bias disclosed."""
    out = [f"TURNING POINT — P1 skill test · config {FROZEN_HASH} · cells examined: {len(cells)} "
           f"(best-of-{len(cells)} selection bias applies to any 'best' cell)"]
    for c in cells:
        head = f"{c['symbol']} {c['tf']} [{c['segment']}] {c['sampler']}@{c['model_revision'][:12]}"
        if c["state"] != "DONE":
            out.append(f"- {head}: {c['state']} — {c.get('reason', '')}")
            continue
        b = c["base"]
        out.append(f"- {head}: {c['points']} points, {c['independent']} independent · base down {b[DOWN]:.2f} up {b[UP]:.2f} none {b[NONE]:.2f} "
                   f"· Brier down {c['brier_down']:.3f} up {c['brier_up']:.3f} · {c['seconds_per_point']:.1f}s/point")
        for w, d in c["words"].items():
            hr = f"{d['hit_rate']:.2f}" if d["hit_rate"] is not None else "—"
            out.append(f"    {w}: n={d['n']} hit {hr} vs base {d['base_rate']:.2f} → {d['verdict']}")
    return "\n".join(out)
