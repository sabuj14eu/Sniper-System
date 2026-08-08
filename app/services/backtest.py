"""Backtest engine (v1.7) + walk-forward and Monte Carlo (v1.8).

Answers "did this combination actually make money historically?" from REAL
ingested candles only — never synthetic data, never "it looks good".

Honesty rules:
- Refuses to run below MIN_CANDLES bars ("insufficient data", not a guess).
- No lookahead: swing pivots only count once confirmed (pivot at p is usable
  from bar p+SWING onward); indicators use data up to the current bar only.
- Conditions the platform has no historical record for (live bias, council,
  news) are reported as IGNORED, not silently dropped.
- Results below n=20 trades are flagged LOW SAMPLE (Evidence Law) and walk-
  forward segments below n=10 are marked inconclusive.
- Strategies here are research artifacts. Deployment to execution is NOT a
  platform feature — the brain/harness remains the only path to a live bot.
"""
from __future__ import annotations

import random
from datetime import datetime, timezone
from statistics import pstdev

from app.models.trading import Candle

MIN_CANDLES = 200
WARMUP = 30
SWING = 3

# Condition fields the backtester can honestly evaluate historically.
BACKTESTABLE = {"rsi", "vwap_dist_atr", "volume_ratio", "compression", "structure", "session"}


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _session_of(ts: datetime) -> str:
    ts = _aware(ts)
    if ts.weekday() >= 5:
        return "WEEKEND"
    h = ts.hour
    if h < 7:
        return "ASIA"
    if h < 13:
        return "LONDON"
    if h < 21:
        return "NEW YORK"
    return "ASIA"


def precompute(candles: list[Candle]) -> dict:
    """O(n) per-bar series with no lookahead."""
    n = len(candles)
    closes = [c.close for c in candles]

    # ATR(14)
    atr = [None] * n
    trs = []
    for i in range(1, n):
        c, p = candles[i], candles[i - 1]
        trs.append(max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)))
        if len(trs) >= 14:
            atr[i] = sum(trs[-14:]) / 14

    # RSI(14) simple
    rsi = [None] * n
    for i in range(15, n):
        diffs = [closes[j] - closes[j - 1] for j in range(i - 13, i + 1)]
        gains = sum(d for d in diffs if d > 0) / 14
        losses = sum(-d for d in diffs if d < 0) / 14
        rsi[i] = 100.0 if losses == 0 else round(100 - 100 / (1 + gains / losses), 1)

    # Day-anchored VWAP
    vwap = [None] * n
    num = den = 0.0
    day = None
    for i, c in enumerate(candles):
        d = _aware(c.ts).date()
        if d != day:
            day, num, den = d, 0.0, 0.0
        vol = c.volume or 1.0
        num += (c.high + c.low + c.close) / 3 * vol
        den += vol
        vwap[i] = num / den if den else None

    # Volume ratio vs prior 20 bars
    volr = [None] * n
    for i in range(21, n):
        avg = sum(c.volume for c in candles[i - 20:i]) / 20
        volr[i] = round(candles[i].volume / avg, 2) if avg else None

    # Compression: stdev(20 closes)/mean
    comp = [None] * n
    for i in range(20, n):
        window = closes[i - 19:i + 1]
        mean = sum(window) / 20
        comp[i] = round(pstdev(window) / mean * 100, 3) if mean else None

    # Swing pivots, confirmed SWING bars later (no lookahead at read time).
    pivots: list[tuple[int, float, str]] = []  # (pivot index, price, H|L)
    for p in range(SWING, n - SWING):
        window = candles[p - SWING:p + SWING + 1]
        if candles[p].high == max(c.high for c in window):
            pivots.append((p, candles[p].high, "H"))
        if candles[p].low == min(c.low for c in window):
            pivots.append((p, candles[p].low, "L"))

    structure = [None] * n
    hi: list[float] = []
    lo: list[float] = []
    pi = 0
    for i in range(n):
        while pi < len(pivots) and pivots[pi][0] <= i - SWING:  # confirmed by bar i
            _, price, kind = pivots[pi]
            (hi if kind == "H" else lo).append(price)
            pi += 1
        if len(hi) >= 2 and len(lo) >= 2:
            if hi[-1] > hi[-2] and lo[-1] > lo[-2]:
                structure[i] = "HH/HL"
            elif hi[-1] < hi[-2] and lo[-1] < lo[-2]:
                structure[i] = "LH/LL"
            else:
                structure[i] = "MIXED"

    session = [_session_of(c.ts) for c in candles]
    return {"atr": atr, "rsi": rsi, "vwap": vwap, "volr": volr, "comp": comp,
            "structure": structure, "session": session}


def _bar_snapshot(i: int, candles: list[Candle], series: dict) -> dict:
    close = candles[i].close
    a, v = series["atr"][i], series["vwap"][i]
    return {
        "rsi": series["rsi"][i],
        "vwap_dist_atr": round(abs(close - v) / a, 2) if a and v and a > 0 else None,
        "volume_ratio": series["volr"][i],
        "compression": series["comp"][i],
        "structure": series["structure"][i],
        "session": series["session"][i],
    }


def split_conditions(conditions: list[dict]) -> tuple[list[dict], list[str]]:
    usable, ignored = [], []
    for c in conditions:
        if c["field"] in BACKTESTABLE:
            usable.append(c)
        else:
            ignored.append(c["field"])
    return usable, ignored


def run_backtest(
    candles: list[Candle],
    conditions: list[dict],
    direction: str = "auto",      # auto (structure decides) | long | short
    sl_atr: float = 1.5,
    tp_atr: float = 2.0,
    risk_pct: float = 1.0,
    max_bars: int = 96,
    starting_equity: float = 10_000.0,
) -> dict:
    from app.services.scanner import _check

    if len(candles) < MIN_CANDLES:
        return {"ok": False,
                "error": f"Insufficient data: need ≥{MIN_CANDLES} candles, have {len(candles)}."}
    usable, ignored = split_conditions(conditions)
    if not usable:
        return {"ok": False,
                "error": "No backtestable conditions — bias/council/news have no per-bar history."}

    series = precompute(candles)
    trades: list[dict] = []
    pos = None
    for i in range(WARMUP, len(candles)):
        bar = candles[i]
        if pos:
            exit_price = outcome = None
            if pos["dir"] == "long":
                if bar.low <= pos["sl"]:            # conservative: SL first
                    exit_price, outcome = pos["sl"], "loss"
                elif bar.high >= pos["tp"]:
                    exit_price, outcome = pos["tp"], "win"
            else:
                if bar.high >= pos["sl"]:
                    exit_price, outcome = pos["sl"], "loss"
                elif bar.low <= pos["tp"]:
                    exit_price, outcome = pos["tp"], "win"
            if exit_price is None and i - pos["i"] >= max_bars:
                exit_price, outcome = bar.close, "time"
            if exit_price is not None:
                risk = abs(pos["entry"] - pos["sl"])
                r = (exit_price - pos["entry"]) / risk if pos["dir"] == "long" else (pos["entry"] - exit_price) / risk
                trades.append({
                    "ts": _aware(candles[pos["i"]].ts).isoformat(),
                    "dir": pos["dir"], "entry": pos["entry"], "exit": exit_price,
                    "r": round(r, 3), "outcome": outcome,
                    "session": series["session"][pos["i"]],
                    "bars": i - pos["i"],
                })
                pos = None
            continue

        snap = _bar_snapshot(i, candles, series)
        if any(snap.get(f) is None for f in ("rsi",)) or series["atr"][i] is None:
            continue
        if not all(_check(c, snap)[0] for c in usable):
            continue
        if direction == "auto":
            if snap["structure"] == "HH/HL":
                d = "long"
            elif snap["structure"] == "LH/LL":
                d = "short"
            else:
                continue
        else:
            d = direction
        a = series["atr"][i]
        entry = bar.close
        sl = entry - sl_atr * a if d == "long" else entry + sl_atr * a
        tp = entry + tp_atr * a if d == "long" else entry - tp_atr * a
        pos = {"i": i, "dir": d, "entry": entry, "sl": sl, "tp": tp}

    return {"ok": True, "ignored": ignored, "bars": len(candles),
            "period": (_aware(candles[0].ts).isoformat(), _aware(candles[-1].ts).isoformat()),
            **compute_stats(trades, risk_pct, starting_equity)}


def compute_stats(trades: list[dict], risk_pct: float, starting_equity: float) -> dict:
    n = len(trades)
    rs = [t["r"] for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    equity = starting_equity
    peak = equity
    max_dd = 0.0
    curve = []
    for t in trades:
        equity += equity * risk_pct / 100 * t["r"]
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak * 100)
        curve.append({"t": t["ts"][:16], "equity": round(equity, 2)})
    gross_w, gross_l = sum(wins), abs(sum(losses))
    by_session: dict[str, dict] = {}
    for t in trades:
        s = by_session.setdefault(t["session"], {"n": 0, "wins": 0, "r": 0.0})
        s["n"] += 1
        s["wins"] += 1 if t["r"] > 0 else 0
        s["r"] += t["r"]
    monthly: dict[str, float] = {}
    for t in trades:
        monthly[t["ts"][:7]] = round(monthly.get(t["ts"][:7], 0.0) + t["r"], 2)
    return {
        "trades": n,
        "low_sample": n < 20,
        "win_rate": round(len(wins) / n * 100, 1) if n else None,
        "profit_factor": round(gross_w / gross_l, 2) if gross_l else (None if not n else float("inf")),
        "avg_r": round(sum(rs) / n, 3) if n else None,
        "expectancy_r": round(sum(rs) / n, 3) if n else None,
        "sharpe_per_trade": round((sum(rs) / n) / pstdev(rs), 2) if n > 1 and pstdev(rs) > 0 else None,
        "net_return_pct": round((equity / starting_equity - 1) * 100, 2) if n else 0.0,
        "max_dd_pct": round(max_dd, 2),
        "final_equity": round(equity, 2),
        "equity_curve": curve,
        "monthly_r": dict(sorted(monthly.items())),
        "by_session": {k: {"n": v["n"], "wr": round(v["wins"] / v["n"] * 100, 1),
                           "total_r": round(v["r"], 2)} for k, v in by_session.items()},
        "trade_list": trades[-200:],
    }


# --- walk-forward (v1.8) ----------------------------------------------------

SEGMENTS = [("TRAIN", 0.0, 0.5), ("VALIDATE", 0.5, 0.75), ("FORWARD", 0.75, 1.0)]


def walk_forward(candles: list[Candle], conditions: list[dict], **params) -> dict:
    """Chronological segment stability. Rule-based strategies aren't 'fitted',
    but a rule that only worked in one period is still a rule to distrust —
    the VALIDATE and FORWARD columns decide, never TRAIN."""
    n = len(candles)
    segments = []
    for label, a, b in SEGMENTS:
        seg = candles[int(n * a):int(n * b)]
        if len(seg) < MIN_CANDLES // 2:
            segments.append({"label": label, "ok": False, "error": "segment too small"})
            continue
        res = run_backtest(seg, conditions, **params)
        segments.append({"label": label, "ok": res.get("ok", False),
                         "trades": res.get("trades"), "win_rate": res.get("win_rate"),
                         "profit_factor": res.get("profit_factor"),
                         "avg_r": res.get("avg_r"),
                         "inconclusive": (res.get("trades") or 0) < 10})

    def pf(label):
        seg = next((s for s in segments if s["label"] == label), None)
        return seg.get("profit_factor") if seg and seg.get("ok") else None

    train_pf, val_pf, fwd_pf = pf("TRAIN"), pf("VALIDATE"), pf("FORWARD")
    risk = "UNKNOWN"
    if all(x is not None and x != float("inf") for x in (train_pf, val_pf, fwd_pf)) and train_pf:
        worst = min(val_pf, fwd_pf)
        if worst >= 0.8 * train_pf and worst >= 1.0:
            risk = "LOW"
        elif worst >= 0.5 * train_pf:
            risk = "MEDIUM"
        else:
            risk = "HIGH"
    if any(s.get("inconclusive") for s in segments if s.get("ok")):
        risk = f"{risk} (small segments — inconclusive)"
    return {"segments": segments, "overfit_risk": risk}


# --- Monte Carlo (v1.8) -----------------------------------------------------


def monte_carlo(trades: list[dict], risk_pct: float = 1.0, runs: int = 1000,
                starting_equity: float = 10_000.0, seed: int = 42) -> dict:
    """Resample the observed trade sequence (with replacement) to see the
    distribution of outcomes the same edge could have produced."""
    rs = [t["r"] for t in trades]
    if len(rs) < 10:
        return {"ok": False, "error": f"Need ≥10 trades for Monte Carlo, have {len(rs)}."}
    rng = random.Random(seed)
    finals, dds, ruined = [], [], 0
    for _ in range(runs):
        eq, pk, dd = starting_equity, starting_equity, 0.0
        for _ in range(len(rs)):
            eq += eq * risk_pct / 100 * rng.choice(rs)
            pk = max(pk, eq)
            dd = max(dd, (pk - eq) / pk * 100)
        finals.append(eq)
        dds.append(dd)
        if eq < starting_equity * 0.5:
            ruined += 1
    finals.sort()
    dds.sort()

    def pct(arr, p):
        return round(arr[min(len(arr) - 1, int(len(arr) * p))], 2)

    ret = lambda v: round((v / starting_equity - 1) * 100, 2)
    return {
        "ok": True, "runs": runs, "trades_per_run": len(rs),
        "expected_return_pct": ret(pct(finals, 0.5)),
        "worst_case_pct": ret(pct(finals, 0.05)),
        "best_case_pct": ret(pct(finals, 0.95)),
        "prob_loss_pct": round(sum(1 for f in finals if f < starting_equity) / runs * 100, 1),
        "prob_dd_over_10_pct": round(sum(1 for d in dds if d > 10) / runs * 100, 1),
        "expected_max_dd_pct": pct(dds, 0.5),
        "p95_max_dd_pct": pct(dds, 0.95),
        "risk_of_ruin_pct": round(ruined / runs * 100, 2),
    }
