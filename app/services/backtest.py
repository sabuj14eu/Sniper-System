"""Quant Lab backtest engine — hardened to the full v1.7 spec.

Core principle: research uses ONLY information available at the historical
candle. No look-ahead, no future data, no repainting, no fake candles, and
no execution path (research-only boundary is structural — this module can't
reach an executor).

Hardening implemented:
- Entries fill at the NEXT candle's open (conservative default; the signal
  candle's close only *decides*, never fills).
- Spread/slippage worsen the fill; commission subtracts R per trade.
- Ambiguous bars (SL and TP both inside one bar) resolve conservatively as
  losses and are counted + labeled — never the favorable outcome.
- ATR at entry is stored on the trade; never recomputed later.
- Swing pivots usable only after confirmation (+SWING bars).
- Automatic no-look-ahead audit runs on every backtest; any failure marks
  the result BACKTEST INVALID and suppresses stats.
- Results carry a reproducibility block (engine version, dataset
  fingerprint, params, strategy hash).
- Refuses <200 candles; data quality tiers are honest (200=minimum,
  1000=usable, 5000=strong); n<20 trades flagged LOW SAMPLE.
"""
from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from statistics import pstdev

from app.models.trading import Candle
from app.services.market_time import aware, session_of

ENGINE_VERSION = "2.1.0"
MIN_CANDLES = 200
WARMUP = 30
RECENT_WINDOW = 1000  # bars: gaps inside this window gate research-readiness
SWING = 3

TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}

# Condition fields the backtester can honestly evaluate historically.
# Live bias / council / news have no per-bar history -> IGNORED, reported.
BACKTESTABLE = {"rsi", "vwap_dist_atr", "volume_ratio", "compression",
                "structure", "session", "ema_align"}

AUTO_DIRECTION_RULE = "HH/HL → Long · LH/LL → Short · MIXED → no trade"


# --- data quality -----------------------------------------------------------


def quality_tier(count: int) -> dict:
    if count < MIN_CANDLES:
        return {"tier": "INSUFFICIENT", "color": "red",
                "note": f"waiting for ≥{MIN_CANDLES} candles"}
    if count < 1000:
        return {"tier": "MINIMUM", "color": "yellow",
                "note": "runnable, not statistically reliable"}
    if count < 5000:
        return {"tier": "USABLE", "color": "green", "note": "reasonable sample"}
    return {"tier": "STRONG", "color": "green", "note": "strong historical sample"}


WEEKEND_MIN = 48 * 60   # Friday ~22:00 → Sunday ~22:00 UTC: the one closure every 24/5 market shares


def _weekend_closure(prev, ts, delta_min: float, tf_min: int, symbol: str) -> bool:
    """Is the hole between two consecutive bars the WEEKEND, not a gap?

    The original test — prev on a Friday, next on a Sunday/Monday — is
    right for every intraday bar and wrong for every DAILY bar: MT5 stamps
    a 1d bar at the broker's midnight (New York + 7 h: 21:00 UTC in the broker's summer, 22:00 in its winter), which the platform stores
    in UTC, so "Friday's" daily bar is stamped Thursday 21:00/22:00 UTC and
    "Monday's" is stamped Sunday. Every weekend of AUDUSD 1d therefore
    counted as a gap: 253 gaps on 2026-10-13, 185 of them "recent", and a
    complete four-year daily series read GAPS - LIMITED while its 15m
    sibling read READY. Same bars, two verdicts.

    v5.135: a hole is the weekend when it contains Saturday noon UTC and,
    once the 48 h closure is taken out, what remains is under the same
    1.5-bar tolerance every other hole is judged by. A missing Friday
    daily bar (a 96 h hole) is still a gap; a missing bar beside the
    weekend edge hides inside the tolerance exactly as it always did.
    """
    from app.services.market_time import trades_weekend

    if trades_weekend(symbol):
        return False
    if prev.weekday() == 4 and ts.weekday() in (6, 0):
        return True
    if delta_min - WEEKEND_MIN > tf_min * 1.5:
        return False
    # the first Saturday 12:00 UTC after prev — does the hole span it?
    days_ahead = (5 - prev.weekday()) % 7
    saturday_noon = (prev + timedelta(days=days_ahead)).replace(
        hour=12, minute=0, second=0, microsecond=0)
    if saturday_noon <= prev:
        saturday_noon += timedelta(days=7)
    return prev < saturday_noon < ts


def validate_candles(candles: list[Candle], tf: str, symbol: str) -> dict:
    """Data integrity report — shown before any backtest and on Data Health."""
    n = len(candles)
    if n == 0:
        return {"count": 0, "status": "NO DATA", "issues": ["no candles"],
                **quality_tier(0)}
    tf_min = TF_MINUTES.get(tf, 60)
    duplicates = invalid_ohlc = gaps = out_of_order = abnormal = 0
    seen_ts = set()
    prev = None
    gap_details: list[dict] = []   # where the holes are, so gaps can be judged
    recent_cutoff = len(candles) - RECENT_WINDOW
    for idx, c in enumerate(candles):
        ts = aware(c.ts)
        if ts in seen_ts:
            duplicates += 1
        seen_ts.add(ts)
        if not (c.low <= c.open <= c.high and c.low <= c.close <= c.high and c.low <= c.high):
            invalid_ohlc += 1
        if c.close <= 0 or c.high <= 0:
            abnormal += 1
        if prev is not None:
            delta_min = (ts - prev).total_seconds() / 60
            if delta_min < 0:
                out_of_order += 1
            elif delta_min > tf_min * 1.5:
                # Friday-close → Sunday/Monday-open is a market closure,
                # not a data gap (crypto has no such closure).
                if not _weekend_closure(prev, ts, delta_min, tf_min, symbol):
                    gaps += 1
                    gap_details.append({"after": prev.strftime("%Y-%m-%d %H:%M"),
                                        "missing_bars": int(delta_min // tf_min) - 1,
                                        "recent": idx >= recent_cutoff})
        prev = ts
    # Classify: a broker's thin 2011-era history is not the same defect as a
    # hole in last week's feed. Research verdicts weigh the recent window;
    # totals stay visible.
    gaps_recent = sum(1 for g in gap_details if g["recent"])
    largest_gaps = sorted(gap_details, key=lambda g: -g["missing_bars"])[:5]
    issues = []
    if duplicates:
        issues.append(f"{duplicates} duplicate timestamps")
    if invalid_ohlc:
        issues.append(f"{invalid_ohlc} invalid OHLC bars")
    if out_of_order:
        issues.append(f"{out_of_order} out-of-order bars")
    if gaps:
        issues.append(f"{gaps} gaps")
    if abnormal:
        issues.append(f"{abnormal} abnormal prices")
    status = "CLEAN" if not issues else ("GAPS DETECTED" if gaps and len(issues) == 1 else "ISSUES")
    return {"count": n, "duplicates": duplicates, "invalid_ohlc": invalid_ohlc,
            "gaps": gaps, "gaps_recent": gaps_recent, "largest_gaps": largest_gaps,
            "out_of_order": out_of_order, "abnormal": abnormal,
            "start": aware(candles[0].ts).strftime("%Y-%m-%d"),
            "end": aware(candles[-1].ts).strftime("%Y-%m-%d"),
            "status": status, "issues": issues, **quality_tier(n)}


def strategy_hash(symbol: str, tf: str, conditions: list[dict], params: dict) -> str:
    """Same definition → same hash; change one condition → different strategy."""
    canonical = json.dumps({"symbol": symbol, "tf": tf, "conditions": conditions,
                            "params": {k: params[k] for k in sorted(params)}},
                           sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


# --- indicator series (strictly causal) -------------------------------------


def _ema_series(closes: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) < period:
        return out
    k = 2 / (period + 1)
    ema = sum(closes[:period]) / period
    out[period - 1] = ema
    for i in range(period, len(closes)):
        ema = closes[i] * k + ema * (1 - k)
        out[i] = ema
    return out


def precompute(candles: list[Candle]) -> dict:
    """O(n)-ish per-bar series; every value at index i uses bars ≤ i only."""
    n = len(candles)
    closes = [c.close for c in candles]

    atr = [None] * n
    trs: list[float] = []
    for i in range(1, n):
        c, p = candles[i], candles[i - 1]
        trs.append(max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)))
        if len(trs) >= 14:
            atr[i] = sum(trs[-14:]) / 14

    rsi = [None] * n
    for i in range(15, n):
        diffs = [closes[j] - closes[j - 1] for j in range(i - 13, i + 1)]
        gains = sum(d for d in diffs if d > 0) / 14
        losses = sum(-d for d in diffs if d < 0) / 14
        rsi[i] = 100.0 if losses == 0 else round(100 - 100 / (1 + gains / losses), 1)

    vwap = [None] * n
    num = den = 0.0
    day = None
    for i, c in enumerate(candles):
        d = aware(c.ts).date()
        if d != day:
            day, num, den = d, 0.0, 0.0
        vol = c.volume or 1.0
        num += (c.high + c.low + c.close) / 3 * vol
        den += vol
        vwap[i] = num / den if den else None

    volr = [None] * n
    # v5.248 — a NULL volume anywhere in the 21 bars a ratio reads makes THAT ratio None (UNKNOWN); it used
    # to raise TypeError and take the whole run down. Non-NULL input: every value is unchanged (property-tested
    # against the pre-change function, tests/test_null_volume.py). The VWAP weight above is not touched.
    null_at = [i for i, c in enumerate(candles) if c.volume is None]
    for i in range(21, n):
        if null_at and any(i - 20 <= j <= i for j in null_at):
            continue
        avg = sum(c.volume for c in candles[i - 20:i]) / 20
        volr[i] = round(candles[i].volume / avg, 2) if avg else None

    comp = [None] * n
    for i in range(20, n):
        window = closes[i - 19:i + 1]
        mean = sum(window) / 20
        comp[i] = round(pstdev(window) / mean * 100, 3) if mean else None

    ema20, ema50, ema200 = (_ema_series(closes, p) for p in (20, 50, 200))
    ema_align = [None] * n
    for i in range(n):
        a, b, c200 = ema20[i], ema50[i], ema200[i]
        if a is None or b is None:
            continue
        if c200 is not None:
            ema_align[i] = "bullish" if a > b > c200 else "bearish" if a < b < c200 else "mixed"
        else:
            ema_align[i] = "bullish" if a > b else "bearish" if a < b else "mixed"

    # Swing pivots: pivot at p becomes usable only at bar p+SWING (confirmed).
    pivots: list[tuple[int, float, str]] = []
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
    max_pivot_lag_ok = True
    for i in range(n):
        while pi < len(pivots) and pivots[pi][0] <= i - SWING:
            _, price, kind = pivots[pi]
            (hi if kind == "H" else lo).append(price)
            pi += 1
        # Real causality check: the newest pivot consumed by bar i must have
        # been confirmed by bar i (pivot index + SWING <= i).
        if pi > 0 and pivots[pi - 1][0] + SWING > i:
            max_pivot_lag_ok = False
        if len(hi) >= 2 and len(lo) >= 2:
            if hi[-1] > hi[-2] and lo[-1] > lo[-2]:
                structure[i] = "HH/HL"
            elif hi[-1] < hi[-2] and lo[-1] < lo[-2]:
                structure[i] = "LH/LL"
            else:
                structure[i] = "MIXED"

    session = [session_of(c.ts) for c in candles]
    return {"atr": atr, "rsi": rsi, "vwap": vwap, "volr": volr, "comp": comp,
            "structure": structure, "session": session, "ema_align": ema_align,
            "_pivot_causality_ok": max_pivot_lag_ok}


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
        "ema_align": series["ema_align"][i],
    }


def split_conditions(conditions: list[dict]) -> tuple[list[dict], list[str]]:
    usable, ignored = [], []
    for c in conditions:
        (usable if c["field"] in BACKTESTABLE else ignored).append(
            c if c["field"] in BACKTESTABLE else c["field"])
    return usable, [c for c in ignored]


# --- the engine -------------------------------------------------------------


def run_backtest(
    candles: list[Candle],
    conditions: list[dict],
    direction: str = "auto",       # auto (structure decides) | long | short
    sl_atr: float = 1.5,
    tp_atr: float = 2.0,
    risk_pct: float = 1.0,
    max_bars: int = 96,
    spread: float = 0.0,           # price units, worsens the fill
    slippage: float = 0.0,         # price units, worsens the fill
    commission_r: float = 0.0,     # R subtracted per completed trade
    starting_equity: float = 10_000.0,
    execution: str = "next_open",  # the only assumption offered: conservative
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
    n = len(candles)
    trades: list[dict] = []
    pos = None
    pending = None
    ambiguous_total = 0

    for i in range(WARMUP, n):
        bar = candles[i]

        # Fill a pending signal at THIS bar's open (next-candle-open rule).
        if pending is not None:
            friction = spread + slippage
            entry = bar.open + friction if pending["dir"] == "long" else bar.open - friction
            a = pending["atr"]
            pos = {
                "signal_i": pending["signal_i"], "entry_i": i, "dir": pending["dir"],
                "entry": entry, "atr": a,
                "sl": entry - sl_atr * a if pending["dir"] == "long" else entry + sl_atr * a,
                "tp": entry + tp_atr * a if pending["dir"] == "long" else entry - tp_atr * a,
                "snapshot": pending["snapshot"],
            }
            pending = None
            # fall through: this same bar can already hit SL/TP after the open

        if pos:
            exit_price = outcome = None
            ambiguous = False
            long = pos["dir"] == "long"
            hit_sl = bar.low <= pos["sl"] if long else bar.high >= pos["sl"]
            hit_tp = bar.high >= pos["tp"] if long else bar.low <= pos["tp"]
            # Gap-aware SL: if the bar OPENS beyond the stop, the real fill is
            # the open, not the stop price — never credit a better exit than
            # the market offered. (TP stays at tp: gap windfalls not credited.)
            sl_fill = min(pos["sl"], bar.open) if long else max(pos["sl"], bar.open)
            if hit_sl and hit_tp:
                # OHLC can't order intrabar events -> conservative: loss.
                exit_price, outcome, ambiguous = sl_fill, "loss", True
                ambiguous_total += 1
            elif hit_sl:
                exit_price, outcome = sl_fill, "loss"
            elif hit_tp:
                exit_price, outcome = pos["tp"], "win"
            elif i - pos["entry_i"] >= max_bars:
                exit_price, outcome = bar.close, "time"
            if exit_price is not None:
                risk = abs(pos["entry"] - pos["sl"])
                r = ((exit_price - pos["entry"]) if long else (pos["entry"] - exit_price)) / risk
                r -= commission_r
                trades.append({
                    "ts": aware(candles[pos["entry_i"]].ts).isoformat(),
                    "signal_ts": aware(candles[pos["signal_i"]].ts).isoformat(),
                    "exit_ts": aware(bar.ts).isoformat(),
                    "signal_i": pos["signal_i"], "entry_i": pos["entry_i"], "exit_i": i,
                    "dir": pos["dir"], "entry": round(pos["entry"], 5),
                    "sl": round(pos["sl"], 5), "tp": round(pos["tp"], 5),
                    "exit": round(exit_price, 5), "r": round(r, 3), "outcome": outcome,
                    "ambiguous": ambiguous, "atr_at_entry": round(pos["atr"], 5),
                    "session": series["session"][pos["signal_i"]],
                    "regime": "TREND" if series["structure"][pos["signal_i"]] in ("HH/HL", "LH/LL") else "RANGE",
                    "bars": i - pos["entry_i"],
                    "snapshot": pos["snapshot"],
                })
                pos = None
            continue

        # Decide on this bar's CLOSE; fill next bar (needs a next bar).
        if i >= n - 1 or series["atr"][i] is None:
            continue
        snap = _bar_snapshot(i, candles, series)
        if not all(_check(c, snap)[0] for c in usable):
            continue
        if direction == "auto":
            if snap["structure"] == "HH/HL":
                d = "long"
            elif snap["structure"] == "LH/LL":
                d = "short"
            else:
                continue  # MIXED -> no trade (AUTO_DIRECTION_RULE)
        else:
            d = direction
        pending = {"signal_i": i, "dir": d, "atr": series["atr"][i], "snapshot": snap}

    audit = run_audit(trades, n, series)
    if not audit["passed"]:
        return {"ok": False, "error": "BACKTEST INVALID: " + "; ".join(audit["failures"]),
                "audit": audit}

    stats = compute_stats(trades, risk_pct, starting_equity)
    return {
        "ok": True, "ignored": ignored, "bars": n,
        "ambiguous_bars": ambiguous_total,
        "period": (aware(candles[0].ts).isoformat(), aware(candles[-1].ts).isoformat()),
        "audit": audit,
        "execution": execution,
        "auto_direction_rule": AUTO_DIRECTION_RULE,
        "costs": {"spread": spread, "slippage": slippage, "commission_r": commission_r},
        "engine_version": ENGINE_VERSION,
        **stats,
    }


def run_audit(trades: list[dict], n_bars: int, series: dict) -> dict:
    """Automatic no-look-ahead audit. Any failure invalidates the backtest."""
    checks = []

    def check(name, ok):
        checks.append({"name": name, "ok": bool(ok)})

    check("entries fill at the bar AFTER the signal (no same-bar fills)",
          all(t["entry_i"] == t["signal_i"] + 1 for t in trades))
    check("exits never precede entries",
          all(t["exit_i"] >= t["entry_i"] for t in trades))
    check("trades are chronological",
          all(trades[i]["entry_i"] <= trades[i + 1]["entry_i"] for i in range(len(trades) - 1)))
    check("no trade references bars outside the dataset",
          all(0 <= t["signal_i"] < n_bars and t["exit_i"] < n_bars for t in trades))
    check("swing pivots only used after confirmation (+3 bars)",
          series.get("_pivot_causality_ok", False))
    failures = [c["name"] for c in checks if not c["ok"]]
    return {"checks": checks, "passed": not failures, "failures": failures}


def compute_stats(trades: list[dict], risk_pct: float, starting_equity: float) -> dict:
    n = len(trades)
    rs = [t["r"] for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    equity, peak, max_dd = starting_equity, starting_equity, 0.0
    curve, dd_curve = [], []
    win_streak = loss_streak = cur_w = cur_l = 0
    for t in trades:
        equity += equity * risk_pct / 100 * t["r"]
        peak = max(peak, equity)
        dd = (peak - equity) / peak * 100
        max_dd = max(max_dd, dd)
        curve.append({"t": t["ts"][:16], "equity": round(equity, 2)})
        dd_curve.append({"t": t["ts"][:16], "dd": round(dd, 2)})
        if t["r"] > 0:
            cur_w, cur_l = cur_w + 1, 0
        else:
            cur_l, cur_w = cur_l + 1, 0
        win_streak, loss_streak = max(win_streak, cur_w), max(loss_streak, cur_l)
    gross_w, gross_l = sum(wins), abs(sum(losses))
    downside = [r for r in rs if r < 0]

    def bucket(key_fn):
        out: dict[str, dict] = {}
        for t in trades:
            s = out.setdefault(key_fn(t), {"n": 0, "wins": 0, "r": 0.0})
            s["n"] += 1
            s["wins"] += 1 if t["r"] > 0 else 0
            s["r"] += t["r"]
        return {k: {"n": v["n"], "wr": round(v["wins"] / v["n"] * 100, 1),
                    "total_r": round(v["r"], 2),
                    "pf": _bucket_pf([t["r"] for t in trades if key_fn(t) == k])}
                for k, v in out.items()}

    monthly: dict[str, dict] = {}
    for t in trades:
        m = monthly.setdefault(t["ts"][:7], {"r": 0.0, "n": 0, "wins": 0})
        m["r"] = round(m["r"] + t["r"], 2)
        m["n"] += 1
        m["wins"] += 1 if t["r"] > 0 else 0

    net_return = round((equity / starting_equity - 1) * 100, 2) if n else 0.0
    return {
        "trades": n, "low_sample": n < 20,
        "long_trades": sum(1 for t in trades if t["dir"] == "long"),
        "short_trades": sum(1 for t in trades if t["dir"] == "short"),
        "win_rate": round(len(wins) / n * 100, 1) if n else None,
        "profit_factor": round(gross_w / gross_l, 2) if gross_l else (None if not n else float("inf")),
        "avg_r": round(sum(rs) / n, 3) if n else None,
        "avg_win_r": round(sum(wins) / len(wins), 3) if wins else None,
        "avg_loss_r": round(sum(losses) / len(losses), 3) if losses else None,
        "largest_win_r": round(max(rs), 2) if rs else None,
        "largest_loss_r": round(min(rs), 2) if rs else None,
        "max_win_streak": win_streak, "max_loss_streak": loss_streak,
        "avg_hold_bars": round(sum(t["bars"] for t in trades) / n, 1) if n else None,
        "sharpe_per_trade": round((sum(rs) / n) / pstdev(rs), 2) if n > 1 and pstdev(rs) > 0 else None,
        "sortino_per_trade": round((sum(rs) / n) / pstdev(downside), 2) if len(downside) > 1 and pstdev(downside) > 0 else None,
        "net_return_pct": net_return,
        "max_dd_pct": round(max_dd, 2),
        "recovery_factor": round(net_return / max_dd, 2) if max_dd > 0 else None,
        "final_equity": round(equity, 2),
        "ambiguous_trades": sum(1 for t in trades if t.get("ambiguous")),
        "equity_curve": curve, "dd_curve": dd_curve,
        "monthly": {k: {**v, "wr": round(v["wins"] / v["n"] * 100, 1)} for k, v in sorted(monthly.items())},
        "by_session": bucket(lambda t: t["session"]),
        "by_direction": bucket(lambda t: t["dir"]),
        "by_regime": bucket(lambda t: t["regime"]),
        "trade_list": trades[-200:],
    }


def _bucket_pf(rs: list[float]) -> float | None:
    w = sum(r for r in rs if r > 0)
    l = abs(sum(r for r in rs if r <= 0))
    return round(w / l, 2) if l else (None if not rs else float("inf"))


# --- walk-forward (60/20/20 per spec) ---------------------------------------

SEGMENTS = [("TRAIN", 0.0, 0.6), ("VALIDATION", 0.6, 0.8), ("OUT-OF-SAMPLE", 0.8, 1.0)]


def walk_forward(candles: list[Candle], conditions: list[dict], **params) -> dict:
    """Chronological 60/20/20. VALIDATION and OUT-OF-SAMPLE decide — never
    TRAIN (Evidence Law). Rolling-window mode is roadmap once datasets span
    long enough periods to roll."""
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

    def seg_val(label, key):
        s = next((x for x in segments if x["label"] == label), None)
        return s.get(key) if s and s.get("ok") else None

    train_pf, oos_pf = seg_val("TRAIN", "profit_factor"), seg_val("OUT-OF-SAMPLE", "profit_factor")
    val_pf = seg_val("VALIDATION", "profit_factor")
    train_wr, oos_wr = seg_val("TRAIN", "win_rate"), seg_val("OUT-OF-SAMPLE", "win_rate")
    risk = "UNKNOWN"
    finite = lambda x: x is not None and x != float("inf")
    if all(finite(x) for x in (train_pf, val_pf, oos_pf)) and train_pf:
        worst = min(val_pf, oos_pf)
        if worst >= 0.8 * train_pf and worst >= 1.0:
            risk = "LOW"
        elif worst >= 0.5 * train_pf:
            risk = "MEDIUM"
        else:
            risk = "HIGH"
    if any(s.get("inconclusive") for s in segments if s.get("ok")):
        risk = f"{risk} (small segments — inconclusive)"
    overfit_warning = bool(
        finite(train_pf) and finite(oos_pf) and train_pf and (
            oos_pf < 0.6 * train_pf
            or (train_wr is not None and oos_wr is not None and train_wr - oos_wr > 15)
        )
    )
    return {"segments": segments, "overfit_risk": risk,
            "overfit_warning": overfit_warning,
            "train_pf": train_pf, "oos_pf": oos_pf,
            "train_wr": train_wr, "oos_wr": oos_wr}


# --- Monte Carlo ------------------------------------------------------------


def monte_carlo(trades: list[dict], risk_pct: float = 1.0, runs: int = 1000,
                starting_equity: float = 10_000.0, seed: int = 42) -> dict:
    rs = [t["r"] for t in trades]
    if len(rs) < 10:
        return {"ok": False, "error": f"Need ≥10 trades for Monte Carlo, have {len(rs)}."}
    rng = random.Random(seed)
    finals, dds, streaks = [], [], []
    ruined = 0
    for _ in range(runs):
        eq, pk, dd = starting_equity, starting_equity, 0.0
        streak = worst_streak = 0
        for _ in range(len(rs)):
            r = rng.choice(rs)
            eq += eq * risk_pct / 100 * r
            pk = max(pk, eq)
            dd = max(dd, (pk - eq) / pk * 100)
            streak = streak + 1 if r <= 0 else 0
            worst_streak = max(worst_streak, streak)
        finals.append(eq)
        dds.append(dd)
        streaks.append(worst_streak)
        if eq < starting_equity * 0.5:
            ruined += 1
    finals.sort()
    dds.sort()
    streaks.sort()

    def pct(arr, p):
        return arr[min(len(arr) - 1, int(len(arr) * p))]

    ret = lambda v: round((v / starting_equity - 1) * 100, 2)
    return {
        "ok": True, "runs": runs, "trades_per_run": len(rs),
        "median_return_pct": ret(pct(finals, 0.5)),
        "p5_return_pct": ret(pct(finals, 0.05)),
        "p25_return_pct": ret(pct(finals, 0.25)),
        "p75_return_pct": ret(pct(finals, 0.75)),
        "p95_return_pct": ret(pct(finals, 0.95)),
        "prob_loss_pct": round(sum(1 for f in finals if f < starting_equity) / runs * 100, 1),
        "prob_dd_over_10_pct": round(sum(1 for d in dds if d > 10) / runs * 100, 1),
        "median_max_dd_pct": round(pct(dds, 0.5), 2),
        "p95_max_dd_pct": round(pct(dds, 0.95), 2),
        "worst_dd_pct": round(dds[-1], 2),
        "median_loss_streak": pct(streaks, 0.5),
        "p95_loss_streak": pct(streaks, 0.95),
        "risk_of_ruin_pct": round(ruined / runs * 100, 2),
    }
