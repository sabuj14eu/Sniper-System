"""Evidence statistics — P1 items 6+7 (v2.5).

One place computes every historical-performance number the UI may show,
with sample protection built in: WR is never shown alone as "edge", every
metric carries n, small samples carry a Wilson confidence interval wide
enough to say so, and the verdict field makes the honest label
(INSUFFICIENT DATA / LOW SAMPLE) impossible to omit.

Evidence Law (locked): n<20 is luck, ~100 to judge — labels say so.
"""
from __future__ import annotations

import math

LOW_SAMPLE_N = 20
JUDGE_N = 100


def wilson_ci(wins: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for a win rate, in percent. Deterministic,
    never claims more certainty than n supports. None when n == 0."""
    if n <= 0:
        return None
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0.0, centre - margin) * 100, 1),
            round(min(1.0, centre + margin) * 100, 1))


def sample_verdict(n: int) -> str:
    if n == 0:
        return "INSUFFICIENT DATA"
    if n < LOW_SAMPLE_N:
        return "LOW SAMPLE"
    if n < JUDGE_N:
        return "MODERATE SAMPLE"
    return ""


def trade_stats(trades: list) -> dict:
    """Full honest stat block from closed Trade rows (net = profit +
    commission + swap). Never returns WR without PF/expectancy/n beside it."""
    closed = [t for t in trades if t.status == "closed"]
    n = len(closed)
    out = {"n": n, "verdict": sample_verdict(n), "wr": None, "wr_ci": None,
           "pf": None, "expectancy": None, "avg_win": None, "avg_loss": None,
           "wins": 0, "losses": 0, "net": None, "max_dd": None}
    if n == 0:
        return out
    pnl = [round((t.profit or 0) + (t.commission or 0) + (t.swap or 0), 2) for t in closed]
    win_amts = [p for p in pnl if p > 0]
    loss_amts = [p for p in pnl if p < 0]
    out["wins"], out["losses"] = len(win_amts), len(loss_amts)
    out["wr"] = round(len(win_amts) / n * 100, 1)
    out["wr_ci"] = wilson_ci(len(win_amts), n)
    gross_win, gross_loss = sum(win_amts), -sum(loss_amts)
    out["pf"] = (round(gross_win / gross_loss, 2) if gross_loss > 0
                 else (math.inf if gross_win > 0 else None))
    out["expectancy"] = round(sum(pnl) / n, 2)
    out["avg_win"] = round(gross_win / len(win_amts), 2) if win_amts else None
    out["avg_loss"] = round(-gross_loss / len(loss_amts), 2) if loss_amts else None
    out["net"] = round(sum(pnl), 2)
    # Max drawdown over the equity path in close-time order.
    ordered = sorted(closed, key=lambda t: (t.close_time or t.open_time))
    equity = peak = dd = 0.0
    for t in ordered:
        equity += (t.profit or 0) + (t.commission or 0) + (t.swap or 0)
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    out["max_dd"] = round(dd, 2)
    return out


def evidence_status(n: int, expectancy, wr_ci, pf) -> str:
    """The evidence ladder (v3.1, locked): the UI may NEVER declare a
    winner outside these deterministic rungs — not even at n=100."""
    if n < 100:
        return "EARLY EVIDENCE — insufficient sample"
    if expectancy is None or expectancy <= 0:
        return "NO EDGE DEMONSTRATED"
    width = (wr_ci[1] - wr_ci[0]) if wr_ci else 100
    if width > 20:
        return "REQUIRES CONFIRMATION — positive but CI wide"
    if pf is not None and pf != float("inf") and pf >= 1.15:
        return "ROBUST EDGE — predefined criteria met"
    return "PROMISING — monitor"


def fmt_edge(s: dict) -> str:
    """The one honest edge sentence: '70% WR · PF 1.32 · exp +2.1 · n=23 ·
    LOW SAMPLE' — the Evidence-Law display format."""
    if s["n"] == 0:
        return "no closed trades — INSUFFICIENT DATA"
    pf = "∞" if s["pf"] == math.inf else s["pf"]
    parts = [f"{s['wr']}% WR", f"PF {pf}", f"exp {s['expectancy']:+}", f"n={s['n']}"]
    if s["wr_ci"]:
        parts.append(f"CI {s['wr_ci'][0]}–{s['wr_ci'][1]}%")
    if s["verdict"]:
        parts.append(s["verdict"])
    return " · ".join(parts)
