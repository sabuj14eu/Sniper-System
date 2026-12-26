"""CRYPTO HUNTER TERMINAL — studies a person adds and sets himself (v5.299).

A SCREEN, not an engine. Shyam's word of 26 Dec 2026: "make terminal more informatic as tradingview ... Need more
flexibility". Until now a line on the chart had ONE fixed setting (EMA 20, RSI 14, Bollinger 20 / 2). Here a person
names a study and its numbers, and this module computes it on the STORED CLOSED bars the chart already draws.

Laws this module carries (the terminal's own, restated):
- CLOSED candles only, the same rows `terminal.chart` reads, with the same warm-up before the window. No second
  price source, no forming bar, nothing fetched.
- DISPLAY. Nothing here is stored, and no gate, score, plan, status or alert reads an answer. No engine module may
  import this file (a test holds that).
- A number that does not exist is None, never a guess: no value before a study has the bars it needs.
- The request is BOUNDED: at most MAX_ITEMS studies, each period inside its declared range. An item that cannot be
  read is answered with its own error and is not drawn; it is never silently dropped or "corrected".
- These are the textbook formulas, each written out below and held by a test against a second, plain computation.
  None of them was tested on crypto history here: every answer says UNTESTED. They are measurements to look at, not
  a setup; the scanner's plan is the only plan on the screen.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter.clock import TF_MINUTES, aware, candle_close
from cryptohunter.models import ChCandle

from .terminal import (MAX_BARS, DEFAULT_BARS, TIMEFRAMES, WARMUP, atr_series, bollinger_series, clean_symbol, ema_series, macd_series, rsi_series,
                       sma_series)

RULE = "crypto_hunter-terminal-studies-v1"
MAX_ITEMS = 12
NOTE = ("UNTESTED — display only. Textbook formulas on the stored closed bars; no test of any of them was run on crypto history here, "
        "nothing is stored, and no rule reads a line.")
PALETTE = ("#38bdf8", "#f472b6", "#fb923c", "#a78bfa", "#eab308", "#34d399", "#f87171", "#94a3b8", "#22d3ee", "#c084fc", "#fbbf24", "#4ade80")
UP, DOWN = "#26a69a", "#ef5350"

# kind -> (label, where it is drawn, parameters). A parameter: (name, kind of number, default, lowest, highest).
# The order of the parameters is the order in the request ("ma:ema:34", "bb:20:2", "ichimoku:9:26:52").
KINDS = {
    "ma": ("Moving average", "price", (("type", "choice", "ema", ("sma", "ema", "wma"), None), ("n", "int", 34, 2, 500))),
    "bb": ("Bollinger Bands", "price", (("n", "int", 20, 5, 200), ("k", "float", 2.0, 0.5, 5.0))),
    "donchian": ("Donchian channel", "price", (("n", "int", 20, 5, 200),)),
    "keltner": ("Keltner channel", "price", (("n", "int", 20, 5, 200), ("k", "float", 2.0, 0.5, 5.0))),
    "supertrend": ("Supertrend", "price", (("n", "int", 10, 5, 50), ("k", "float", 3.0, 1.0, 6.0))),
    "ichimoku": ("Ichimoku", "price", (("tenkan", "int", 9, 5, 60), ("kijun", "int", 26, 10, 120), ("senkou", "int", 52, 20, 240))),
    "rsi": ("RSI", "pane", (("n", "int", 14, 2, 100),)),
    "stochrsi": ("Stochastic RSI", "pane", (("n", "int", 14, 2, 100), ("stoch", "int", 14, 2, 100), ("k", "int", 3, 1, 20), ("d", "int", 3, 1, 20))),
    "macd": ("MACD", "pane", (("fast", "int", 12, 2, 100), ("slow", "int", 26, 3, 200), ("signal", "int", 9, 2, 50))),
    "atr": ("ATR", "pane", (("n", "int", 14, 2, 100),)),
    "adx": ("ADX / DMI", "pane", (("n", "int", 14, 5, 100),)),
    "obv": ("On-balance volume", "pane", ()),
}


def catalogue() -> list[dict]:
    """What the page may offer: every kind, where it is drawn and its parameters with their bounds. One list, read by
    the page and by the request reader below, so the screen cannot offer a number the server refuses."""
    out = []
    for kind, (label, where, params) in KINDS.items():
        out.append({"kind": kind, "label": label, "where": where,
                    "params": [{"name": p[0], "type": p[1], "default": p[2], "choices": list(p[3]) if p[1] == "choice" else None,
                                "min": None if p[1] == "choice" else p[3], "max": None if p[1] == "choice" else p[4]} for p in params]})
    return out


def parse_spec(spec: str) -> list[dict]:
    """`"ma:ema:34;bb:20:2;rsi:7"` -> a list of {key, kind, params} or {key, error}. Never more than MAX_ITEMS items
    are read; a repeated item is answered once. Nothing is clamped: a number outside its range is an error with the
    range in it, so the screen can never show "EMA 500" for a request of 5000."""
    out, seen = [], set()
    for raw in [x.strip() for x in (spec or "").split(";") if x.strip()][:MAX_ITEMS]:
        key = raw.lower()[:64]
        if key in seen:
            continue
        seen.add(key)
        parts = key.split(":")
        kind = parts[0]
        if kind not in KINDS:
            out.append({"key": key, "error": "unknown study"})
            continue
        spec_params = KINDS[kind][2]
        if len(parts) - 1 > len(spec_params):
            out.append({"key": key, "kind": kind, "error": "too many numbers for %s" % KINDS[kind][0]})
            continue
        params, err = {}, ""
        for i, (name, typ, default, lo, hi) in enumerate(spec_params):
            text = parts[i + 1] if i + 1 < len(parts) and parts[i + 1] != "" else None
            if text is None:
                params[name] = default
            elif typ == "choice":
                if text not in lo:
                    err = "%s must be one of %s" % (name, " / ".join(lo))
                    break
                params[name] = text
            else:
                try:
                    v = int(text) if typ == "int" else float(text)
                except ValueError:
                    err = "%s is not a %s" % (name, "whole number" if typ == "int" else "number")
                    break
                if v != v or not (lo <= v <= hi):
                    err = "%s must be between %s and %s" % (name, lo, hi)
                    break
                params[name] = v
        if not err and kind == "macd" and params["fast"] >= params["slow"]:
            err = "fast must be below slow"
        if not err and kind == "ichimoku" and not (params["tenkan"] < params["kijun"] < params["senkou"]):
            err = "tenkan < kijun < senkou"
        out.append({"key": key, "kind": kind, "error": err} if err else {"key": key, "kind": kind, "params": params})
    return out


# ── the arithmetic (pure; lists in, lists out; None where a value does not exist) ───────────────────────────────

def wma_series(values: list[float], n: int) -> list[float | None]:
    """Linearly weighted mean of the last n values: the newest weighs n, the oldest 1. None until n values exist."""
    out: list[float | None] = [None] * len(values)
    if n <= 0 or len(values) < n:
        return out
    den = n * (n + 1) / 2.0
    for i in range(n - 1, len(values)):
        out[i] = sum(values[i - n + 1 + j] * (j + 1) for j in range(n)) / den
    return out


def _rolling(values: list[float], n: int, fn) -> list[float | None]:
    return [fn(values[i - n + 1:i + 1]) if i + 1 >= n else None for i in range(len(values))]


def donchian_series(candles: list, n: int) -> tuple[list, list, list]:
    """(upper, lower, middle): the highest high and the lowest low of the last n bars, THIS bar included, and their mean."""
    up = _rolling([c.high for c in candles], n, max)
    lo = _rolling([c.low for c in candles], n, min)
    return up, lo, [(a + b) / 2.0 if a is not None and b is not None else None for a, b in zip(up, lo)]


def keltner_series(candles: list, n: int, k: float) -> tuple[list, list, list]:
    """(middle, upper, lower): the EMA n of the close and k Wilder ATR n above and below it. None until both exist."""
    mid, atr = ema_series([c.close for c in candles], n), atr_series(candles, n)
    up = [m + k * a if m is not None and a is not None else None for m, a in zip(mid, atr)]
    lo = [m - k * a if m is not None and a is not None else None for m, a in zip(mid, atr)]
    return [m if u is not None else None for m, u in zip(mid, up)], up, lo


def supertrend_series(candles: list, n: int, k: float) -> tuple[list, list]:
    """(line, direction): direction +1 while the close is above the trailing band, -1 below it.

    hl2 = (high + low) / 2; the basic bands are hl2 ± k × Wilder ATR n. The upper band only ever comes DOWN while the
    close stays under it, the lower band only ever goes UP while the close stays over it. The trend turns up on a close
    above the upper band of the bar before, down on a close below the lower band of the bar before. The line is the
    lower band in an up trend and the upper band in a down trend. The first bar that has an ATR starts DOWN when its
    close is below hl2 and UP otherwise: the first few bars depend on that start, which is why the reader gives the
    study warm-up bars before the window."""
    atr = atr_series(candles, n)
    line: list[float | None] = [None] * len(candles)
    dirs: list[int | None] = [None] * len(candles)
    ub = lb = None
    d = 0
    for i, c in enumerate(candles):
        a = atr[i]
        if a is None:
            continue
        hl2 = (c.high + c.low) / 2.0
        bu, bl = hl2 + k * a, hl2 - k * a
        if ub is None:
            ub, lb, d = bu, bl, (-1 if c.close < hl2 else 1)
        else:
            prev_close, prev_ub, prev_lb = candles[i - 1].close, ub, lb
            ub = bu if (bu < prev_ub or prev_close > prev_ub) else prev_ub
            lb = bl if (bl > prev_lb or prev_close < prev_lb) else prev_lb
            if c.close > prev_ub:
                d = 1
            elif c.close < prev_lb:
                d = -1
        line[i], dirs[i] = (lb if d > 0 else ub), d
    return line, dirs


def ichimoku_series(candles: list, tenkan: int, kijun: int, senkou: int) -> dict:
    """Tenkan = middle of the last `tenkan` bars' range, Kijun = of the last `kijun`, span A = their mean, span B =
    the middle of the last `senkou` bars' range. Every value is AT THE BAR IT WAS COMPUTED ON; the page draws the two
    spans `kijun` bars AHEAD and the lagging close `kijun` bars BACK, as the study is defined, and says so."""
    def mid(n):
        hi, lo = _rolling([c.high for c in candles], n, max), _rolling([c.low for c in candles], n, min)
        return [(a + b) / 2.0 if a is not None and b is not None else None for a, b in zip(hi, lo)]
    t, k, b = mid(tenkan), mid(kijun), mid(senkou)
    return {"tenkan": t, "kijun": k, "span_a": [(x + y) / 2.0 if x is not None and y is not None else None for x, y in zip(t, k)], "span_b": b,
            "chikou": [c.close for c in candles]}


def stoch_rsi_series(values: list[float], n: int, stoch: int, k: int, d: int) -> tuple[list, list]:
    """(%K, %D) of the RSI: where the RSI n stands inside its own range of the last `stoch` bars (0 to 100), averaged
    over k bars; %D is the average of %K over d bars. None where the RSI did not move at all in that window."""
    rsi = rsi_series(values, n)
    raw: list[float | None] = [None] * len(values)
    for i in range(len(values)):
        w = rsi[i - stoch + 1:i + 1] if i + 1 >= stoch else []
        if len(w) == stoch and all(x is not None for x in w) and max(w) > min(w):
            raw[i] = (rsi[i] - min(w)) / (max(w) - min(w)) * 100.0
    def mean_of(vals, m):
        return [sum(vals[i - m + 1:i + 1]) / m if i + 1 >= m and all(x is not None for x in vals[i - m + 1:i + 1]) else None for i in range(len(vals))]
    kk = mean_of(raw, k)
    return kk, mean_of(kk, d)


def adx_series(candles: list, n: int) -> tuple[list, list, list]:
    """(ADX, +DI, -DI), Wilder's. +DM = the rise of the high when it is larger than the fall of the low and above 0
    (else 0); -DM the mirror. True range, +DM and -DM are smoothed as Wilder does (first value the SUM of the first n,
    then previous - previous / n + this). DI = 100 × smoothed DM / smoothed TR. DX = 100 × |+DI - -DI| / (+DI + -DI).
    ADX = the mean of the first n DX, then (previous × (n - 1) + DX) / n."""
    m = len(candles)
    adx: list[float | None] = [None] * m
    pdi: list[float | None] = [None] * m
    mdi: list[float | None] = [None] * m
    if n <= 0 or m < n + 1:
        return adx, pdi, mdi
    tr, pdm, mdm = [], [], []
    for i in range(1, m):
        c, p = candles[i], candles[i - 1]
        up, dn = c.high - p.high, p.low - c.low
        pdm.append(up if (up > dn and up > 0) else 0.0)
        mdm.append(dn if (dn > up and dn > 0) else 0.0)
        tr.append(max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)))
    s_tr, s_p, s_m = sum(tr[:n]), sum(pdm[:n]), sum(mdm[:n])
    dxs: list[float] = []
    run = None
    for j in range(n - 1, len(tr)):                 # j indexes tr; the bar is j + 1
        if j >= n:
            s_tr, s_p, s_m = s_tr - s_tr / n + tr[j], s_p - s_p / n + pdm[j], s_m - s_m / n + mdm[j]
        if s_tr <= 0:
            continue                                # a market that did not move has no direction
        p_, m_ = 100.0 * s_p / s_tr, 100.0 * s_m / s_tr
        pdi[j + 1], mdi[j + 1] = p_, m_
        dx = 100.0 * abs(p_ - m_) / (p_ + m_) if (p_ + m_) > 0 else 0.0
        dxs.append(dx)
        if len(dxs) == n:
            run = sum(dxs) / n
        elif len(dxs) > n:
            run = (run * (n - 1) + dx) / n
        if run is not None:
            adx[j + 1] = run
    return adx, pdi, mdi


def obv_series(candles: list, tf: str) -> tuple[list, int]:
    """On-balance volume in the BASE asset, from the exchange's own traded volume: + the bar's volume when it closed
    above the bar before, - when below, unchanged when equal. Like the CVD it starts again at 0 after a hole in the
    series or a bar without a stored volume, and says how often: a sum across a hole is not a sum."""
    step = timedelta(minutes=TF_MINUTES[tf])
    out: list[float | None] = []
    run, restarts, prev, broken = 0.0, 0, None, False
    for c in candles:
        hole = prev is not None and aware(c.open_time) - aware(prev.open_time) != step
        if c.volume is None or c.volume < 0:
            out.append(None)
            broken, prev = True, c
            continue
        if prev is None or hole or broken:
            if any(v is not None for v in out):
                restarts += 1
            run, broken = 0.0, False
        else:
            run += c.volume if c.close > prev.close else -c.volume if c.close < prev.close else 0.0
        out.append(run)
        prev = c
    return out, restarts


# ── shaping one study for the page ──────────────────────────────────────

def _g(x) -> str:
    return ("%g" % x) if isinstance(x, float) else str(x)


def compute(item: dict, rows: list, tf: str, colour: str) -> dict:
    """One parsed item on `rows` (oldest first, warm-up included) -> {label, where, plots, ...} with every series as
    long as `rows`. A plot: name, label, type line | hist, colour, dash, shift (bars ahead, negative = back), values."""
    kind, p = item["kind"], item["params"]
    closes = [r.close for r in rows]
    where = KINDS[kind][1]
    out = {"key": item["key"], "kind": kind, "params": p, "where": where, "levels": [], "range": None, "note": "", "plots": []}

    def plot(name, label, values, colour_, type_="line", dash=False, shift=0, width=1, colours=None):
        out["plots"].append({"name": name, "label": label, "type": type_, "color": colour_, "dash": dash, "shift": shift, "width": width, "values": values,
                             "colors": colours})

    if kind == "ma":
        fn = {"sma": sma_series, "ema": ema_series, "wma": wma_series}[p["type"]]
        out["label"] = "%s %d" % (p["type"].upper(), p["n"])
        plot("ma", out["label"], fn(closes, p["n"]), colour, width=2 if p["n"] >= 100 else 1)
    elif kind == "bb":
        mid, up, lo = bollinger_series(closes, p["n"], p["k"])
        out["label"] = "BB %d, %s" % (p["n"], _g(p["k"]))
        plot("upper", "upper", up, colour), plot("mid", "middle", mid, colour, dash=True), plot("lower", "lower", lo, colour)
    elif kind == "donchian":
        up, lo, mid = donchian_series(rows, p["n"])
        out["label"] = "Donchian %d" % p["n"]
        plot("upper", "high of %d" % p["n"], up, colour), plot("mid", "middle", mid, colour, dash=True), plot("lower", "low of %d" % p["n"], lo, colour)
    elif kind == "keltner":
        mid, up, lo = keltner_series(rows, p["n"], p["k"])
        out["label"] = "Keltner %d, %s" % (p["n"], _g(p["k"]))
        plot("upper", "upper", up, colour), plot("mid", "EMA %d" % p["n"], mid, colour, dash=True), plot("lower", "lower", lo, colour)
    elif kind == "supertrend":
        line, dirs = supertrend_series(rows, p["n"], p["k"])
        out["label"] = "Supertrend %d, %s" % (p["n"], _g(p["k"]))
        plot("up", "below price (up)", [v if d == 1 else None for v, d in zip(line, dirs)], UP, width=2)
        plot("down", "above price (down)", [v if d == -1 else None for v, d in zip(line, dirs)], DOWN, width=2)
        out["note"] = "the line trails the close by %s ATR %d; it turns on a CLOSE through it" % (_g(p["k"]), p["n"])
    elif kind == "ichimoku":
        s = ichimoku_series(rows, p["tenkan"], p["kijun"], p["senkou"])
        out["label"] = "Ichimoku %d / %d / %d" % (p["tenkan"], p["kijun"], p["senkou"])
        plot("tenkan", "Tenkan", s["tenkan"], "#38bdf8"), plot("kijun", "Kijun", s["kijun"], "#f472b6")
        plot("span_a", "Span A (drawn %d bars ahead)" % p["kijun"], s["span_a"], "#34d399", shift=p["kijun"])
        plot("span_b", "Span B (drawn %d bars ahead)" % p["kijun"], s["span_b"], "#f87171", shift=p["kijun"])
        plot("chikou", "Lagging close (drawn %d bars back)" % p["kijun"], s["chikou"], "#a78bfa", dash=True, shift=-p["kijun"])
        out["cloud"] = ["span_a", "span_b"]
        out["note"] = "the two spans are drawn %d bars AHEAD of the bar they were computed on, the lagging close %d bars back" % (p["kijun"], p["kijun"])
    elif kind == "rsi":
        out["label"] = "RSI %d" % p["n"]
        plot("rsi", out["label"], rsi_series(closes, p["n"]), colour)
        out["levels"], out["range"] = [70, 30], [0, 100]
    elif kind == "stochrsi":
        kk, dd = stoch_rsi_series(closes, p["n"], p["stoch"], p["k"], p["d"])
        out["label"] = "Stoch RSI %d, %d, %d, %d" % (p["n"], p["stoch"], p["k"], p["d"])
        plot("k", "%K", kk, "#38bdf8"), plot("d", "%D", dd, "#fb923c")
        out["levels"], out["range"] = [80, 20], [0, 100]
    elif kind == "macd":
        macd, sig, hist = macd_series(closes, p["fast"], p["slow"], p["signal"])
        out["label"] = "MACD %d / %d / %d" % (p["fast"], p["slow"], p["signal"])
        plot("hist", "histogram", hist, "#94a3b8", type_="hist", colours=[None if v is None else (UP if v >= 0 else DOWN) for v in hist])
        plot("macd", "MACD", macd, "#38bdf8"), plot("signal", "signal", sig, "#fb923c")
        out["levels"] = [0]
    elif kind == "atr":
        out["label"] = "ATR %d" % p["n"]
        plot("atr", out["label"], atr_series(rows, p["n"]), colour)
    elif kind == "adx":
        adx, pdi, mdi = adx_series(rows, p["n"])
        out["label"] = "ADX %d" % p["n"]
        plot("adx", "ADX", adx, "#e2e8f0", width=2), plot("pdi", "+DI", pdi, UP), plot("mdi", "-DI", mdi, DOWN)
        out["levels"], out["range"] = [25], [0, 100]
    elif kind == "obv":
        obv, restarts = obv_series(rows, tf)
        out["label"] = "OBV"
        plot("obv", "OBV (base asset)", obv, colour)
        out["format"] = "volume"
        out["note"] = "exchange volume in the base asset; summed from the first bar read" + (", started again %d× after a hole" % restarts if restarts else "")
    return out


def studies(db: Session, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS, spec: str = "") -> dict:
    """The studies named in `spec` for one pair on one timeframe, on exactly the stored CLOSED bars `terminal.chart`
    draws (same reader, same warm-up, same cut). Read-only; computed when asked and kept nowhere."""
    symbol = clean_symbol(symbol)
    now = aware(now)
    bars = max(1, min(int(bars or DEFAULT_BARS), MAX_BARS))
    items = parse_spec(spec)
    base = {"rule": RULE, "symbol": symbol, "tf": tf, "as_of": now.isoformat(), "executable": False, "tested": False, "note": NOTE, "items": [], "n": 0,
            "gaps": 0, "times": [], "test_data": False, "step": None}
    if tf not in TIMEFRAMES or not symbol:
        return {**base, "error": "unknown timeframe" if symbol else "no such pair"}
    step = timedelta(minutes=TF_MINUTES[tf])
    rows = (db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - step)
            .order_by(ChCandle.open_time.desc()).limit(bars + WARMUP).all())
    rows.reverse()
    rows = [r for r in rows if candle_close(r.open_time, tf) <= now]
    cut = max(0, len(rows) - bars)
    shown = rows[cut:]
    out_items = []
    for i, it in enumerate(items):
        if it.get("error"):
            out_items.append({"key": it["key"], "kind": it.get("kind"), "error": it["error"], "plots": []})
            continue
        if not rows:
            out_items.append({"key": it["key"], "kind": it["kind"], "error": "no stored candles", "plots": []})
            continue
        one = compute(it, rows, tf, PALETTE[i % len(PALETTE)])
        for pl in one["plots"]:
            pl["values"] = pl["values"][cut:]
            if pl.get("colors"):
                pl["colors"] = pl["colors"][cut:]
        one["empty"] = not any(v is not None for pl in one["plots"] for v in pl["values"])
        if one["empty"]:
            one["note"] = "NOT ENOUGH STORED BARS for this setting — nothing is drawn"
        out_items.append(one)
    return {**base, "items": out_items, "n": len(shown), "times": [int(aware(r.open_time).timestamp()) for r in shown], "step": TF_MINUTES[tf] * 60,
            "gaps": sum(1 for i in range(1, len(shown)) if aware(shown[i].open_time) - aware(shown[i - 1].open_time) != step),
            "test_data": any((r.source or "") == "synthetic" for r in shown)}
