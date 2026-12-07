"""Regime L variants: B0 (the baseline), Group E (exit / cost / trend), Group B (EMA alignment), and the
baseline DIAGNOSTICS that say WHERE the result comes from (time of day, distance to entry, cost share,
exit kind, agreement with the ledger). Groups A, C and D need the replay engine (R2) and refuse here."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from stockhunter.bars import load_bars, regular_only
from stockhunter.clock import ET, aware, session_bounds
from stockhunter.families import aggregate
from stockhunter.indicators import ema
from stockhunter.research.costs import cost_per_share
from stockhunter.research.ledger import TradeRecord
from stockhunter.research.simulate import SimResult, simulate

L_GROUPS = ("B", "D", "E")      # D: the seven scans as PRE-FILTERS on B0's signals (5.259); D standalone is regime H


@dataclass
class Row:
    rec: TradeRecord
    sim: SimResult | None
    kept: bool
    why_not: str = ""
    cost_r: float | None = None
    net_r: float | None = None


# ── EMA alignment (Group B) ───────────────────────────────────────────────────────────────────────

def _direction(series: list[float], n: int, lookback: int) -> str:
    if len(series) < n + lookback:
        return "UNKNOWN"
    now, then = ema(series, n), ema(series[:-lookback], n)
    if now is None or then is None:
        return "UNKNOWN"
    return "UP" if now > then else "DOWN" if now < then else "FLAT"


def ema_class(closes: list[float], direction: str, fixed: dict) -> tuple[str, dict]:
    """ALIGNED / PARTIAL / AGAINST / UNAVAILABLE for one direction, from completed closes only."""
    f, m, s, lb = int(fixed["ema_fast"]), int(fixed["ema_mid"]), int(fixed["ema_slow"]), int(fixed["direction_lookback_bars"])
    if len(closes) < m + lb:
        return "UNAVAILABLE", {"closes": len(closes), "need": m + lb}
    close = closes[-1]
    e13, e48 = ema(closes, f), ema(closes, m)
    d13, d48 = _direction(closes, f, lb), _direction(closes, m, lb)
    vals = {"close": close, "ema13": round(e13, 4), "ema48": round(e48, 4), "dir13": d13, "dir48": d48, "closes": len(closes)}
    e200 = ema(closes, s) if len(closes) >= s else None
    vals["ema200"] = round(e200, 4) if e200 is not None else None
    buy = direction == "BUY"
    if e200 is not None:
        aligned = (close > e13 > e48 > e200 and d13 == "UP" and d48 == "UP") if buy else (close < e13 < e48 < e200 and d13 == "DOWN" and d48 == "DOWN")
        if aligned:
            return "ALIGNED", vals
    partial = (close > e48 and d48 == "UP") if buy else (close < e48 and d48 == "DOWN")
    if partial:
        return "PARTIAL", {**vals, "ema200_available": e200 is not None}
    return "AGAINST", vals


def closes_for(db: Session, rec: TradeRecord, timeframe: str, need: int) -> list[float]:
    """Completed closes strictly before the signal: daily bars before the session date, or 1-hour aggregates
    (12 closed regular 5m bars, as the production `h1_slope` builds them) before the qualifying bar's end."""
    if timeframe == "1d":
        lo = session_bounds(rec.session_date)[0] - timedelta(days=int(need * 1.6) + 30)
        hi = session_bounds(rec.session_date)[0] - timedelta(seconds=1)
        bars = load_bars(db, rec.symbol, "1d", lo, hi)
        return [b.close for b in bars if aware(b.ts).astimezone(ET).date() < rec.session_date][-need * 2:]
    lo = rec.qualified_at - timedelta(days=int(need / 6.5 * 1.6) + 10)
    bars = regular_only(load_bars(db, rec.symbol, "5m", lo, rec.qualified_at))
    bars = [b for b in bars if aware(b.ts) + timedelta(minutes=5) <= rec.qualified_at]
    hourly = aggregate(bars, 12)                      # dicts: the production 12-bar aggregates
    return [h["close"] for h in hourly][-need * 2:]


# ── the variants ──────────────────────────────────────────────────────────────────────────────────

def evaluate(records: list[TradeRecord], group: str | None, spec: dict | None, cost_pass: dict, reg: dict,
             db: Session | None = None) -> list[Row]:
    """B0 when group is None; else one registered variant of Group E or B. Every record returns a Row —
    kept or not, with the reason — so a filter's "kept %" is a count, not an impression."""
    spread = (reg.get("costs") or {}).get("spread_bps_by_price") or {}
    buffer_r: float | None = 0.1
    if group == "E" and spec.get("kind") == "invalidation_buffer":
        buffer_r = spec.get("buffer_r")
    elif group == "D" and spec.get("use") != "prefilter":
        raise NotImplementedError(f"{spec.get('id')} is a standalone daily plan — run it with --regime H (R2)")
    elif group not in (None, "B", "D", "E"):
        raise NotImplementedError(f"group {group} needs the replay engine over history (regime H) — not built")
    pre = None
    if group == "D":
        if db is None:
            raise ValueError("Group D pre-filters need the database for the daily series")
        from stockhunter.research.daily import PrefilterCache

        pre = PrefilterCache(db, reg)
    fixed_b = ((reg.get("groups") or {}).get("B") or {}).get("fixed") or {}
    out: list[Row] = []
    for rec in records:
        kept, why = True, ""
        if group == "E" and spec.get("kind") == "cost_floor":
            cps = cost_per_share(rec.price_at_qualify, cost_pass, spread)
            k = float(spec["r_over_cost_min"])
            if rec.plan.r_value < k * cps:
                kept, why = False, f"R {rec.plan.r_value:.3f} < {k:g} × cost {cps:.4f}"
        elif group == "E" and spec.get("kind") == "with_trend":
            want = "BULL" if rec.direction == "BUY" else "BEAR"
            if rec.trend_1d != want:
                kept, why = False, f"trend {rec.trend_1d or 'UNKNOWN'} ≠ {want}"
        elif group == "B":
            if db is None:
                raise ValueError("Group B needs the database for the EMA series")
            closes = closes_for(db, rec, spec["timeframe"], int(fixed_b["ema_slow"]))
            cls, vals = ema_class(closes, rec.direction, fixed_b)
            if cls == "UNAVAILABLE":
                kept, why = False, f"UNAVAILABLE — {vals['closes']} closes, need {vals['need']}"
            elif cls != spec["class"] and not (spec["class"] == "PARTIAL" and cls == "ALIGNED"):
                kept, why = False, f"{cls}"
        elif group == "D":
            ok, why_d = pre.passes(rec.symbol, rec.session_date, int(spec["scan"]))
            if not ok:
                kept, why = False, why_d
        sim = simulate(rec.plan, rec.bars, rec.session_over, buffer_r=buffer_r) if kept else None
        row = Row(rec=rec, sim=sim, kept=kept, why_not=why)
        if sim is not None and sim.resolved and sim.gross_r is not None:
            base_price = sim.fill or rec.price_at_qualify
            row.cost_r = round(cost_per_share(base_price, cost_pass, spread) / rec.plan.r_value, 4) if rec.plan.r_value else None
            row.net_r = round(sim.gross_r - row.cost_r, 3) if row.cost_r is not None else None
        out.append(row)
    return out


# ── diagnostics of the baseline: where the result comes from ──────────────────────────────────────

def _bucket_time(rec: TradeRecord) -> str:
    local = rec.qualified_at.astimezone(ET)
    m = local.hour * 60 + local.minute
    return "09:30-10:30" if m < 630 else "10:30-12:00" if m < 720 else "12:00-14:00" if m < 840 else "14:00-16:00"


def _bucket_distance(rec: TradeRecord) -> str:
    d = rec.distance_atr5m
    return "unknown" if d is None else "<0.10" if d < 0.1 else "0.10-0.25" if d < 0.25 else "0.25-0.50" if d < 0.5 else ">=0.50"


def _bucket_entry_bars(rec: TradeRecord, sim: SimResult) -> str:
    if not sim.entered or sim.triggered_ts is None:
        return "not entered"
    bars = int((aware(sim.triggered_ts) - rec.qualified_at).total_seconds() // 300)
    return "next bar" if bars <= 0 else "1-2 bars" if bars <= 2 else "3-6 bars" if bars <= 6 else ">6 bars"


def diagnostics(rows: list[Row], cfg: dict) -> dict:
    """Descriptive cuts of B0's resolved trades (net R), each with its n — never a verdict."""
    from stockhunter.research.stats import cell

    resolved = [r for r in rows if r.sim is not None and r.sim.resolved and r.net_r is not None]

    def cut(keyfn) -> dict:
        groups: dict[str, list[Row]] = {}
        for r in resolved:
            groups.setdefault(keyfn(r), []).append(r)
        return {k: cell([x.net_r for x in v], [x.rec.session_date for x in v], cfg, [x.sim.exit_kind for x in v])
                for k, v in sorted(groups.items())}

    agree = sum(1 for r in rows if r.sim is not None and _agrees(r))
    judged = sum(1 for r in rows if r.sim is not None and r.rec.status != "ACTIVE")
    costs = [r.cost_r for r in resolved if r.cost_r is not None]
    gross = [r.sim.gross_r for r in resolved]
    return {"resolved_n": len(resolved),
            "cost_share": {"mean_cost_r": round(sum(costs) / len(costs), 4) if costs else None,
                           "mean_gross_r": round(sum(gross) / len(gross), 3) if gross else None,
                           "mean_net_r": round(sum(r.net_r for r in resolved) / len(resolved), 3) if resolved else None},
            "by_time_of_day": cut(lambda r: _bucket_time(r.rec)),
            "by_distance_to_entry_atr5m": cut(lambda r: _bucket_distance(r.rec)),
            "by_bars_to_entry": cut(lambda r: _bucket_entry_bars(r.rec, r.sim)),
            "by_family_direction": cut(lambda r: f"{r.rec.family} {r.rec.direction}"),
            "by_order_kind": cut(lambda r: r.rec.order_kind),
            "by_exit_kind": cut(lambda r: r.sim.exit_kind),
            "ledger_agreement": {"judged": judged, "agree": agree,
                                 "note": "replay vs the ledger's own entry state and exit; disagreements come from bars stored after the scan"}}


def _agrees(r: Row) -> bool:
    rec, sim = r.rec, r.sim
    if rec.status == "ACTIVE":
        return True
    entered_ledger = rec.entry_state == "TRIGGERED"
    if entered_ledger != sim.entered:
        return False
    if not entered_ledger:
        return True
    if rec.result_r_ledger is None:
        return sim.exit_kind in ("AMBIGUOUS", "OPEN")
    return sim.gross_r_ledger is not None and abs(sim.gross_r_ledger - rec.result_r_ledger) < 0.02
