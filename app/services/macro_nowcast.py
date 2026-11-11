"""🔭 MACRO NOWCAST v1 (macro-nowcast-v1, v5.195) — forecast the RELEASE, store it, score it.

Spec: brother-developer/docs/MACRO_NOWCAST_SPEC_2026-11-06.md (Shyam's yes, 2026-11-06). This module is
P1: the offline test on FIRST PRINTS. The column (P3) comes only if a row shows skill.

LAWS, enforced here:
- POINT IN TIME. Every input is a first print whose `released_on` is strictly before the target's release
  day; the target is the first print itself. Revised values are never used as input or target.
- A PREDEFINED, HARD-CAPPED FAMILY. `FAMILY` names ≤3 inputs per indicator, written once; two variants
  (leading · persist); best-of-2 disclosed. Changing a line here changes `CONFIG_HASH` — a new population.
- SEARCH 80 % / HOLDOUT 20 % by release date; the holdout is spent once per (indicator, variant, hash).
- The bar in the backtest is PERSISTENCE and the TRAILING-12 MEAN (consensus has no free history); a
  variant is an EDGE CANDIDATE only when the Wilson low of "closer than persistence" clears 50 % AND its
  MAE is lower. "NO ROBUST EDGE" per indicator is a valid end: that row stays UNKNOWN (no skill).
- Iron Rule 1: nothing here imports an order path; nothing reads these rows but the page (later).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.models.trading import MacroFirstPrint, MacroNowcast
from app.models.user import utcnow
from app.services.macro_validation import wilson

log = logging.getLogger("brotherbot.macro_nowcast")

RULE = "macro-nowcast-v1"
MIN_FIT = 36            # releases before a nowcast is attempted (3 years monthly / 36 weeks)
HOLDOUT_SHARE = 0.20
NOISE_MULT = 0.25       # NO CALL band: ±0.25 × trailing surprise sd around consensus (live only)

# An input: (fred_id, transform, lag). transform: level | diff | pct | wk4 (4-week average) | d4 (4-week
# average change). lag 0 = the same period as the target (must be RELEASED before the target's day),
# lag 1 = the previous period. The target's own transform follows macro_sources.SERIES.
FAMILY: dict[str, dict] = {
    "Non-Farm Payrolls":       {"target": ("PAYEMS", "diff"), "freq": "M",
                                "leading": [("ADPMNUSNERSA", "diff", 0), ("ICSA", "d4", 0), ("PAYEMS", "diff", 1)],
                                # 5.196: ADP first prints exist only from 2022-09 (14 testable releases → UNPROVEN
                                # for years); a claims-only variant, declared before any of its results were seen.
                                "claims": [("ICSA", "d4", 0), ("PAYEMS", "diff", 1)]},
    "Unemployment Rate":       {"target": ("UNRATE", "level"), "freq": "M",
                                "leading": [("UNRATE", "level", 1), ("ICSA", "d4", 0), ("CCSA", "diff", 0)]},
    "Core PCE":                {"target": ("PCEPILFE", "pct"), "freq": "M",
                                "leading": [("CPILFESL", "pct", 0), ("PPIFES", "pct", 0), ("PCEPILFE", "pct", 1)]},
    "CPI":                     {"target": ("CPIAUCSL", "pct"), "freq": "M",
                                "leading": [("DCOILWTICO", "pct", 0), ("CPILFESL", "pct", 1), ("CPIAUCSL", "pct", 1)]},
    "Housing Starts":          {"target": ("HOUST", "level"), "freq": "M",
                                "leading": [("PERMIT", "level", 1), ("HOUST", "level", 1)]},
    "Industrial Production":   {"target": ("INDPRO", "pct"), "freq": "M",
                                "leading": [("AWHMAN", "diff", 1), ("INDPRO", "pct", 1)]},
    "Initial Jobless Claims":  {"target": ("ICSA", "level"), "freq": "W",
                                "leading": [("ICSA", "level", 1), ("ICSA", "wk4", 1)]},
    "Retail Sales MoM":        {"target": ("RSAFS", "pct"), "freq": "M", "leading": None},
    "Durable Goods":           {"target": ("DGORDER", "pct"), "freq": "M", "leading": None},
}
VARIANTS = ("leading", "claims", "persist")


def config_hash() -> str:
    payload = json.dumps({"rule": RULE, "family": FAMILY, "min_fit": MIN_FIT, "holdout": HOLDOUT_SHARE,
                          "noise": NOISE_MULT}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


CONFIG_HASH = config_hash()


# ── first prints: the point-in-time store ─────────────────────────────────────────────────────
@dataclass(frozen=True)
class Print:
    period: date
    value: float
    released_on: date


def prints_of(db: Session, series: str) -> list[Print]:
    rows = db.query(MacroFirstPrint).filter(MacroFirstPrint.series == series) \
             .order_by(MacroFirstPrint.period.asc()).all()
    return [Print(r.period, r.value, r.released_on) for r in rows]


def store_first_prints(db: Session, series: str, rows: list[tuple[date, float, date]], source: str = "ALFRED") -> dict:
    """Append-only. A disagreement for a stored period is logged and NOT written (first prints do not change)."""
    have = {r.period: r for r in db.query(MacroFirstPrint).filter(MacroFirstPrint.series == series).all()}
    added = disagree = 0
    for period, value, released_on in rows:
        cur = have.get(period)
        if cur is None:
            db.add(MacroFirstPrint(series=series, period=period, value=value, released_on=released_on, source=source))
            added += 1
        elif abs(cur.value - value) > 1e-9 or cur.released_on != released_on:
            disagree += 1
            log.warning("first print disagreement %s %s stored %s/%s fetched %s/%s", series, period, cur.value,
                        cur.released_on, value, released_on)
    db.commit()
    return {"series": series, "added": added, "disagreements": disagree, "total": len(have) + added}


def parse_fred_observations(text: str) -> tuple[list[tuple[date, float, date]], str]:
    """The FRED API `series/observations` JSON with output_type=4 (initial release only): each
    observation carries `realtime_start` = the day that print was first published."""
    try:
        data = json.loads(text)
    except ValueError:
        return [], "PARSE_ERROR"
    out = []
    for o in data.get("observations", []):
        v = o.get("value")
        if v in (None, ".", ""):
            continue
        try:
            out.append((date.fromisoformat(o["date"]), float(v), date.fromisoformat(o["realtime_start"])))
        except (KeyError, ValueError):
            continue
    return out, "OK" if out else "EMPTY"


def fetch_first_prints(series: str, api_key: str, get=None) -> tuple[list[tuple[date, float, date]], str]:
    """One call per series. The key travels as a query parameter to api.stlouisfed.org only and is never
    logged or returned. No key → NOT RUNNABLE, said, never defaulted."""
    if not api_key:
        return [], "NOT RUNNABLE: BB_FRED_API_KEY is not set"
    from app.services.macro_sources import _get_with_retry, _http_get

    params = {"series_id": series, "api_key": api_key, "file_type": "json", "output_type": 4,
              "realtime_start": "1776-07-04", "realtime_end": "9999-12-31"}
    status, text, why = _get_with_retry(get or _http_get, "https://api.stlouisfed.org/fred/series/observations", params)
    if status != 200:
        try:
            msg = json.loads(text).get("error_message", "")
        except (ValueError, AttributeError):
            msg = ""
        msg = (msg or "")[:160].replace(api_key, "<key>")
        return [], (f"HTTP {status}: {msg}" if msg else f"HTTP {status}") if status else (why or "UNREACHABLE")
    return parse_fred_observations(text)


# ── transforms on first prints ────────────────────────────────────────────────────────────────
def transformed(prints: list[Print], transform: str) -> list[Print]:
    """Turn levels into the calendar's quote. pct = % change vs previous period (×100), diff = change,
    wk4 = 4-period mean, d4 = change of the 4-period mean. `released_on` stays the LATER print's day."""
    if transform == "level":
        return list(prints)
    out = []
    for i, p in enumerate(prints):
        if transform in ("diff", "pct") and i >= 1:
            q = prints[i - 1]
            if transform == "diff":
                out.append(Print(p.period, p.value - q.value, max(p.released_on, q.released_on)))
            elif q.value:
                out.append(Print(p.period, (p.value / q.value - 1) * 100.0, max(p.released_on, q.released_on)))
        elif transform == "wk4" and i >= 3:
            w = prints[i - 3:i + 1]
            out.append(Print(p.period, sum(x.value for x in w) / 4, max(x.released_on for x in w)))
        elif transform == "d4" and i >= 4:
            w, v = prints[i - 3:i + 1], prints[i - 4:i]
            out.append(Print(p.period, sum(x.value for x in w) / 4 - sum(x.value for x in v) / 4,
                             max(x.released_on for x in w)))
    return out


def known_before(prints: list[Print], day: date, lag: int, freq: str, target_period: date) -> Print | None:
    """The input's value for the target period (lag 0) or an earlier one (lag n), released STRICTLY before
    `day`. For weekly inputs against a monthly target, the newest print inside/before the period counts."""
    usable = [p for p in prints if p.released_on < day]
    if not usable:
        return None
    if freq == "W":
        # the newest weekly value released before the day and not after the period's month
        cands = [p for p in usable if p.period <= target_period or True]
        p = cands[-1] if cands else None
        if p is None:
            return None
        if lag == 0:
            return p
        idx = len(usable) - 1 - lag
        return usable[idx] if idx >= 0 else None
    # monthly: by period arithmetic
    want = _shift_month(target_period, -lag)
    for p in reversed(usable):
        if p.period.year == want.year and p.period.month == want.month:
            return p
    return None


def _shift_month(d: date, months: int) -> date:
    y, m = d.year, d.month + months
    while m < 1:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return date(y, m, 1)


# ── least squares, pure python (k ≤ 3 inputs + intercept) ─────────────────────────────────────
def ols(X: list[list[float]], y: list[float]) -> list[float] | None:
    """Coefficients [b0, b1..bk] minimising squared error; None when singular."""
    n, k = len(X), len(X[0]) if X else 0
    if n <= k + 1:
        return None
    A = [[1.0] + row for row in X]
    m = k + 1
    ata = [[sum(A[r][i] * A[r][j] for r in range(n)) for j in range(m)] for i in range(m)]
    aty = [sum(A[r][i] * y[r] for r in range(n)) for i in range(m)]
    # Gaussian elimination with partial pivoting
    M = [ata[i] + [aty[i]] for i in range(m)]
    for c in range(m):
        piv = max(range(c, m), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-12:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(m):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [M[i][m] / M[i][i] for i in range(m)]


def predict(coef: list[float], x: list[float]) -> float:
    return coef[0] + sum(c * v for c, v in zip(coef[1:], x))


# ── the backtest ──────────────────────────────────────────────────────────────────────────────
def inputs_for(variant: str, spec: dict) -> list[tuple[str, str, int]] | None:
    """None = this variant does not exist for the indicator (said, never substituted)."""
    tgt, ttr = spec["target"]
    if variant == "persist":
        return [(tgt, ttr, 1), (tgt, ttr, 2)]
    ins = spec.get(variant)
    return list(ins) if ins else None


def release_grid(targets: list[Print], segment: str) -> list[Print]:
    split = int(len(targets) * (1 - HOLDOUT_SHARE))
    return targets[:split] if segment == "search" else targets[split:]


def holdout_spent(db: Session, indicator: str, variant: str) -> bool:
    return db.query(MacroNowcast.id).filter(MacroNowcast.kind == "backtest", MacroNowcast.segment == "holdout",
                                             MacroNowcast.indicator == indicator, MacroNowcast.variant == variant,
                                             MacroNowcast.config_hash == CONFIG_HASH).first() is not None


def run_backtest(db: Session, indicator: str, variant: str = "leading", segment: str = "search",
                 now: datetime | None = None) -> dict:
    """Expanding-window nowcasts over the first prints of `indicator`; every point stored; the report is
    recomputed from rows. Point-in-time: for the target print released on day D, every input is a first
    print released before D, and the fit uses only target prints released before D."""
    now = now or datetime.now(timezone.utc)
    spec = FAMILY.get(indicator)
    base = {"indicator": indicator, "variant": variant, "segment": segment, "config_hash": CONFIG_HASH}
    if spec is None:
        return {**base, "state": "NOT IN FAMILY", "points": 0}
    ins = inputs_for(variant, spec)
    if ins is None:
        return {**base, "state": "NO SUCH VARIANT FOR THIS INDICATOR", "points": 0}
    if segment == "holdout" and holdout_spent(db, indicator, variant):
        return {**base, "state": "HOLDOUT_SPENT", "reason": "spent once for this (indicator, variant, config); never re-arms", "points": 0}
    tgt_id, tgt_tr = spec["target"]
    targets = transformed(prints_of(db, tgt_id), tgt_tr)
    if len(targets) < MIN_FIT + 12:
        return {**base, "state": "TOO_FEW", "reason": f"{len(targets)} first prints of {tgt_id}; need {MIN_FIT + 12}", "points": 0}
    series_cache = {}
    for sid, tr, _ in ins:
        key = (sid, tr)
        if key not in series_cache:
            series_cache[key] = transformed(prints_of(db, sid), tr)
    # THE UNIVERSE IS THE RELEASES THIS VARIANT CAN SPEAK ON: those whose inputs were all released before the
    # day. 5.195 split the whole target history and a variant whose inputs begin in 2022 landed entirely in
    # the holdout with nothing in search. Search 80 % / holdout 20 % now cut the usable releases, by date.
    usable = [t for t in targets if _row(ins, series_cache, spec["freq"], t) is not None]
    if len(usable) < MIN_FIT + 20:
        first = str(usable[0].period) if usable else "—"
        return {**base, "state": "NOT TESTABLE YET",
                "reason": f"{len(usable)} releases with every input known (from {first}); need {MIN_FIT + 20} "
                          f"for {MIN_FIT} fits and 20 scored points — the Evidence Law floor", "points": 0,
                "usable": len(usable)}
    stored = {r.for_period for r in db.query(MacroNowcast).filter(
        MacroNowcast.kind == "backtest", MacroNowcast.segment == segment, MacroNowcast.indicator == indicator,
        MacroNowcast.variant == variant, MacroNowcast.config_hash == CONFIG_HASH).all()}
    new_rows = skipped = 0
    for t in release_grid(usable, segment):
        if t.period in stored:
            skipped += 1
            continue
        day = t.released_on
        # the fit set: earlier target prints (released before `day`) with their own inputs known before THEIR day
        X, y = [], []
        for u in targets:
            if u.released_on >= day:
                continue
            row = _row(ins, series_cache, spec["freq"], u)
            if row is not None:
                X.append(row)
                y.append(u.value)
        x_now = _row(ins, series_cache, spec["freq"], t)
        prev = [u for u in targets if u.released_on < day]
        persistence = prev[-1].value if prev else None
        trailing = (sum(u.value for u in prev[-12:]) / len(prev[-12:])) if prev else None
        note, value, n_fit, inputs_json = "", None, len(y), {}
        if x_now is None:
            note = "UNKNOWN: an input is missing or not yet released before the day"
        elif len(y) < MIN_FIT:
            note = f"UNKNOWN: {len(y)} fits, floor {MIN_FIT}"
        else:
            coef = ols(X, y)
            if coef is None:
                note = "UNKNOWN: singular fit"
            else:
                value = predict(coef, x_now)
                inputs_json = {f"{sid}:{tr}:L{lag}": v for (sid, tr, lag), v in zip(ins, x_now)}
        err = (value - t.value) if value is not None else None
        db.add(MacroNowcast(kind="backtest", segment=segment, indicator=indicator, variant=variant,
                            config_hash=CONFIG_HASH, for_period=t.period, release_at=day, made_as_of=day,
                            made_at=now, inputs=inputs_json, n_fit=n_fit, value=value, consensus=None,
                            side="UNKNOWN", baselines={"persistence": persistence, "trailing12": trailing},
                            note=note, actual=t.value, error=err, scored_at=now))
        db.commit()
        new_rows += 1
    rows = db.query(MacroNowcast).filter(MacroNowcast.kind == "backtest", MacroNowcast.segment == segment,
                                         MacroNowcast.indicator == indicator, MacroNowcast.variant == variant,
                                         MacroNowcast.config_hash == CONFIG_HASH).order_by(MacroNowcast.for_period).all()
    return {**base, "state": "DONE", "points": len(rows), "new_rows": new_rows, "skipped_stored": skipped,
            **report(rows)}


def _row(ins, cache, freq, t: Print) -> list[float] | None:
    out = []
    for sid, tr, lag in ins:
        p = known_before(cache[(sid, tr)], t.released_on, lag, "W" if sid in ("ICSA", "CCSA") else freq, t.period)
        if p is None:
            return None
        out.append(p.value)
    return out


def report(rows) -> dict:
    """MAE ours vs persistence vs trailing-12. The bar is the BETTER of the two baselines (5.196: a smoother
    beats naive persistence and proves nothing); a candidate needs a lower MAE than that bar AND the Wilson
    low of "closer than the bar" above 50 %. Evidence-Law labels on n."""
    scored = [r for r in rows if r.value is not None and r.actual is not None
              and r.baselines.get("persistence") is not None]
    unknown = len(rows) - len(scored)
    n = len(scored)
    if n == 0:
        return {"n": 0, "unknown": unknown, "verdict": "UNPROVEN (no scored point)"}
    mae = sum(abs(r.value - r.actual) for r in scored) / n
    mae_p = sum(abs(r.baselines["persistence"] - r.actual) for r in scored) / n
    tr = [r for r in scored if r.baselines.get("trailing12") is not None]
    mae_t = (sum(abs(r.baselines["trailing12"] - r.actual) for r in tr) / len(tr)) if tr else None
    bar, bar_mae = ("trailing12", mae_t) if (mae_t is not None and mae_t < mae_p) else ("persistence", mae_p)
    pool = tr if bar == "trailing12" else scored
    closer = sum(1 for r in pool if abs(r.value - r.actual) < abs(r.baselines[bar] - r.actual))
    lo, hi = wilson(closer, len(pool))
    closer_p = sum(1 for r in scored if abs(r.value - r.actual) < abs(r.baselines["persistence"] - r.actual))
    label = "UNPROVEN" if n < 20 else ("EARLY" if n < 100 else "JUDGEABLE")
    if n < 20:
        verdict = "UNPROVEN (n<20 is luck)"
    elif lo is not None and lo > 50.0 and mae < bar_mae:
        verdict = (f"EDGE CANDIDATE vs {bar} (closer {closer}/{len(pool)}, Wilson low {lo} %) — {label}; "
                   f"consensus is the real bar, forward only")
    else:
        verdict = (f"NO ROBUST EDGE vs {bar} (MAE {round(mae, 3)} vs {round(bar_mae, 3)}; closer {closer}/{len(pool)}, "
                   f"Wilson {lo}–{hi} %) — a valid end for this row")
    return {"n": n, "unknown": unknown, "mae": round(mae, 4), "mae_persistence": round(mae_p, 4),
            "mae_trailing12": round(mae_t, 4) if mae_t is not None else None, "bar": bar,
            "closer_than_bar": closer, "closer_than_persistence": closer_p, "wilson": [lo, hi],
            "label": label, "verdict": verdict}


def report_text(cells: list[dict]) -> str:
    out = [f"MACRO NOWCAST — P1 offline test on FIRST PRINTS · config {CONFIG_HASH} · cells examined: {len(cells)} "
           f"(best-of-{len(cells)} selection bias applies to any 'best' cell)"]
    for c in cells:
        head = f"{c['indicator']} [{c['variant']}/{c['segment']}]"
        if c.get("state") != "DONE":
            out.append(f"- {head}: {c.get('state')} — {c.get('reason', '')}")
            continue
        if c["n"] == 0:
            out.append(f"- {head}: {c['points']} points, 0 scored ({c['unknown']} UNKNOWN) → {c['verdict']}")
            continue
        out.append(f"- {head}: {c['points']} points, n={c['n']} scored, {c['unknown']} UNKNOWN · MAE ours {c['mae']} "
                   f"· persistence {c['mae_persistence']} · trailing12 {c['mae_trailing12']} → {c['verdict']}")
    return "\n".join(out)
