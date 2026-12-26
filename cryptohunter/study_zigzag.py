"""ZigZag study, live engine `zigzag-live-v1` — CALCULATIONS ONLY (no database, no network, no clock).

RESEARCH — NON-EXECUTABLE. Shyam's ZigZag roadmap of 25 Dec 2026 (P2 pivots after every closed 15m candle, stored and never
repainted → P3 HH / HL / LH / LL / BOS / CHoCH on confirmed pivots → P4 pullback plan, entry zone, SL / TP, no automatic
trading), built on his word of 26 Dec 2026 ("go and finish rest job sir"). Nothing here can reach an exchange or an executor.

WHAT IS PORTED, AND FROM WHERE. The pivot rule, the labels and the pullback plan are the research study `zigzag`, version
`p1-v1` (`research/crypto_p1/p1/detectors.py`: `zz_candidates`, `zz_walk`, `zigzag_plans`; ATR = `bars.atr_sma_segment`;
itself a port of the SignalMesh Terminal's zigzag-v2, commit ae89d33), number for number:

  pivot    a high is a pivot when it is above the 10 bars before it and price then falls `reversal` x ATR below it before
           trading above it (a low: the mirror). ATR = the plain 14-bar mean of true range. The bar where that fall happens
           CONFIRMS the pivot; the search for it stops after 300 bars. Inside one bar the break is checked before the fall.
  line     pivots alternate; a more extreme pivot of the same kind replaces the newest one ON THE LINE. Every pivot that was
           ever confirmed stays in the append-only LOG: that log is what the platform stores, so nothing is repainted.
  labels   HH / LH against the previous high on the line, HL / LL against the previous low; the first of a kind is H / L.
  plan     after a confirmed HH whose leg started at a HL: BUY LIMIT at the NEAR edge (50 %) of the 50–61.8 % zone back from
           the HH; SL = that HL − 0.5 ATR; TP1 = the HH; TP2 = HL + 1.272 x leg. Mirror after a LL from a LH. Not made when
           the confirming bar already closed beyond the far edge of the zone; not recorded in the first 150 bars of a
           continuous run or before 4 pivots.
  life     (`research/crypto_p1/p1/fills.py`, `simulate`) LIMIT fills only when a bar trades THROUGH it, at the limit. Before
           the fill a 15m CLOSE beyond the stop ends the plan INVALIDATED (entry is checked first inside a bar). The bar that
           fills and also reaches the stop is AMBIGUOUS. After the fill: stop and TP2, or stop and a not-yet-reached TP1, in
           one bar = AMBIGUOUS; stop = −|fill − SL| / R; TP2 = +|TP2 − fill| / R; TP1 is a marker only. Horizon 60 bars of
           15m from the confirming bar for entry and result together: not filled = UNFILLED, filled and open = EXPIRED,
           marked to the last close. A missing bar before the plan is decided = BREAK (no result).

WHAT IS NOT THE RESEARCH RULE (each is said on the screen):
  - the research judges a plan's life on 1-minute bars; the platform stores no 1m bars, so the life is judged on the stored
    CLOSED 5-MINUTE bars. The rules are the same, the grain is five times rougher: more plans end AMBIGUOUS.
  - the reversal size per pair is the variant P1 chose on TRAIN for that pair on M15 SPOT (`VARIANTS`); nothing was re-tuned.
  - BOS / CHoCH below are NOT in the research study. They are a MEASUREMENT added for the roadmap's P3, UNTESTED:
    at a bar's close, after the pivots that bar confirmed, a CLOSE above the newest confirmed high on the line that has not
    been broken yet is an UP break; a CLOSE below the newest confirmed low is a DOWN break. A break in the direction of the
    last break of the same continuous run is BOS, against it CHoCH; the first break of a run is BOS. One swing breaks once,
    and one bar writes at most one break (the high is read first; the other side is read again at the next close).
"""
from __future__ import annotations

from datetime import datetime, timedelta

STUDY = "zigzag"
ENGINE = "zigzag-live-v1"
METHOD = "p1-v1 (research/crypto_p1 zigzag; the Terminal's zigzag-v2, commit ae89d33)"
TF = "15m"
TF_MIN = 15
JUDGE_TF = "5m"
JUDGE_MIN = 5

ZZ_LOOKBACK = 10
ZZ_MAX_SCAN = 300
ZZ_ZONE = (0.5, 0.618)
ZZ_SL_ATR = 0.5
ZZ_TP2_EXT = 1.272
ZZ_HORIZON = 60
ZZ_WARMUP = 150
ZZ_MIN_PIVOTS_BEFORE = 4
ATR_N = 14

# The variant P1 selected on TRAIN (2020-09..2023-08) for each pair on M15 SPOT, and what VALIDATE (2023-09..2025-08) said of
# it: research/crypto_p1/reports/zigzag.json, read 2026-12-26. [mean, lower, upper] are 95 % intervals. Constants on purpose:
# the platform image does not carry the research folder, and a verdict must not change under a running engine.
VARIANTS = {"BTCUSDT": 3.0, "ETHUSDT": 1.5, "SOLUSDT": 2.5}
RESEARCH = {
    "BTCUSDT": {"verdict": "NOT ROBUST", "reversal_atr": 3.0, "n": 686, "gross_r": [-0.052, -0.125, 0.024], "net_r": [-0.327, -0.407, -0.245],
                "real_minus_random_r": [-0.029, -0.112, 0.047], "mean_cost_r": 0.275},
    "ETHUSDT": {"verdict": "NOT ROBUST", "reversal_atr": 1.5, "n": 1724, "gross_r": [-0.042, -0.099, 0.018], "net_r": [-0.292, -0.353, -0.227],
                "real_minus_random_r": [-0.022, -0.084, 0.040], "mean_cost_r": 0.251},
    "SOLUSDT": {"verdict": "NOT ROBUST", "reversal_atr": 2.5, "n": 947, "gross_r": [-0.070, -0.135, -0.003], "net_r": [-0.207, -0.270, -0.141],
                "real_minus_random_r": [-0.055, -0.123, 0.011], "mean_cost_r": 0.137},
}
RESEARCH_SCOPE = "P1 zigzag p1-v1 · M15 · Binance SPOT · VALIDATE 2023-09..2025-08 · judged on 1m bars · final holdout NOT read"

UNFILLED, INVALIDATED, AMBIGUOUS, SL, TP2, EXPIRED, BREAK, OPEN = "UNFILLED", "INVALIDATED", "AMBIGUOUS", "SL", "TP2", "EXPIRED", "BREAK", "OPEN"


def research_verdict(symbol: str) -> str:
    r = RESEARCH.get(symbol)
    if r is None:
        return "P1: NOT TESTED on this pair"
    return (f"P1: {r['verdict']} (VALIDATE 2023-09..2025-08, M15 SPOT, reversal {r['reversal_atr']} ATR, n = {r['n']}, "
            f"net {r['net_r'][0]:+.3f} R [{r['net_r'][1]:+.3f} .. {r['net_r'][2]:+.3f}] after a mean cost of {r['mean_cost_r']:.3f} R)")


def research_short(symbol: str) -> str:
    """The same verdict in one short line for a narrow screen; the full sentence stays beside it."""
    r = RESEARCH.get(symbol)
    if r is None:
        return "P1: NOT TESTED on this pair"
    return f"P1: {r['verdict']} · n {r['n']} · net {r['net_r'][0]:+.3f} R [{r['net_r'][1]:+.3f} .. {r['net_r'][2]:+.3f}] · VALIDATE 2023-09..2025-08"


# ── the pivot rule ───────────────────────────────────────────────────────────────────────────────────────────────────
def atr_sma(h: list, l: list, c: list, n: int = ATR_N) -> list:
    """Plain n-bar mean of true range at i (bars i-n+1 .. i); None for i < n. TR of the first bar has no previous close and
    is never part of a value (the first value, at i = n, reads TR 1 .. n)."""
    m = len(h)
    out: list = [None] * m
    if m <= n:
        return out
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, m)]
    for i in range(n, m):
        out[i] = sum(tr[i - n + 1:i + 1]) / n
    return out


def candidates(h: list, l: list, atr: list, zz: float) -> list[tuple]:
    """Every pivot decided by the bars around it only. Returns [(ci, i, kind, price, atr_at_ci)] sorted by (ci, i, kind),
    kind 0 = L, 1 = H. A candidate at (ci, i) reads bars i-10 .. ci and nothing else, so it never changes once bar ci is closed."""
    n = len(h)
    out = []
    for i in range(ZZ_LOOKBACK, n):
        for kind in (0, 1):
            x = h[i] if kind else l[i]
            if kind:
                if not h[i] > max(h[i - ZZ_LOOKBACK:i]):
                    continue
            elif not l[i] < min(l[i - ZZ_LOOKBACK:i]):
                continue
            for j in range(i + 1, min(n, i + 1 + ZZ_MAX_SCAN)):
                a = atr[j]
                if kind:
                    if h[j] > x:
                        break                         # price went beyond it first (the break is checked before the fall in a bar)
                    if a is not None and (x - l[j]) >= zz * a:
                        out.append((j, i, kind, float(x), float(a)))
                        break
                else:
                    if l[j] < x:
                        break
                    if a is not None and (h[j] - x) >= zz * a:
                        out.append((j, i, kind, float(x), float(a)))
                        break
    out.sort(key=lambda p: (p[0], p[1], p[2]))
    return out


class Walk:
    """The research `zz_walk`, one candidate at a time. `i` and `ci` may be bar indices or bar open times: only their order
    is read.

    What the walk remembers is small, and all of it is in the LOG it wrote: an accepted pivot is always later than the one
    before it, so the log is in time order; a logged pivot left the line exactly when the NEXT logged pivot is of the same
    kind; and the walk only ever reads the newest pivot on the line, the newest on the line of each kind, the one of the
    same kind before the newest, and how many were logged. `from_log` rebuilds that from the stored rows — that is how
    the recorder continues after a restart without recomputing, and so without repainting, the past."""

    def __init__(self) -> None:
        self.piv: list[dict] = []
        self.n_log = 0
        self.last: dict = {1: None, 0: None}

    @classmethod
    def from_log(cls, tail: list[dict], n_log: int) -> "Walk":
        """`tail` = the newest logged pivots of one continuous run, oldest first (dicts with kind, i, price, ci, atr, label);
        `n_log` = how many that run has logged in all. Exact when `tail` is the whole log or leaves at least three pivots on
        the line (`enough`)."""
        w = cls()
        for r in tail:
            if w.piv and w.piv[-1]["kind"] == r["kind"]:
                w.piv.pop()
            p = dict(r)
            p["start"] = w.piv[-1] if w.piv else None
            w.piv.append(p)
        w.n_log = n_log
        for kind in (0, 1):
            w.last[kind] = next((p for p in reversed(w.piv) if p["kind"] == kind), None)
        return w

    def enough(self, tail_len: int) -> bool:
        return tail_len >= self.n_log or len(self.piv) >= 3

    def feed(self, ci, i, kind: int, price: float, atr: float | None) -> dict | None:
        piv = self.piv
        if piv and piv[-1]["kind"] == kind:
            more = price > piv[-1]["price"] if kind else price < piv[-1]["price"]
            if not more or i <= piv[-1]["i"]:
                return None
            piv.pop()
            self.last[kind] = next((p for p in reversed(piv) if p["kind"] == kind), None)
        elif piv and i <= piv[-1]["i"]:
            return None
        prev = self.last[kind]
        label = ("H" if kind else "L") if prev is None else (("HH" if price > prev["price"] else "LH") if kind else ("HL" if price > prev["price"] else "LL"))
        p = {"kind": kind, "i": i, "price": price, "ci": ci, "atr": atr, "label": label, "start": piv[-1] if piv else None, "n_before": self.n_log}
        piv.append(p)
        self.n_log += 1
        self.last[kind] = p
        return p

    def newest(self, kind: int) -> dict | None:
        return self.last[kind]


def walk_all(h: list, l: list, c: list, zz: float) -> tuple[list[dict], list[dict]]:
    """The whole of one continuous run from its first bar: (line, log). The plain form of the research `zz_walk`."""
    w = Walk()
    log = []
    for (ci, i, kind, price, a) in candidates(h, l, atr_sma(h, l, c), zz):
        p = w.feed(ci, i, kind, price, a)
        if p is not None:
            log.append(p)
    return w.piv, log


def plan_of(p: dict, close_at_confirm: float, bar_index: int) -> dict | None:
    """The research pullback plan for one LOG pivot, or None when that pivot makes none. `bar_index` = position of the
    confirming bar in its continuous run (0 = the run's first bar)."""
    start = p["start"]
    if start is None or p["label"] not in ("HH", "LL"):
        return None
    long = p["label"] == "HH"
    if start["label"] != ("HL" if long else "LH"):
        return None
    a = p["atr"]
    leg = abs(p["price"] - start["price"])
    if a is None or not (a > 0) or leg <= 0:
        return None
    if long:
        lo, hi = p["price"] - ZZ_ZONE[1] * leg, p["price"] - ZZ_ZONE[0] * leg
        sl, tp1, tp2 = start["price"] - ZZ_SL_ATR * a, p["price"], start["price"] + ZZ_TP2_EXT * leg
        passed = close_at_confirm < lo
        entry = hi
    else:
        lo, hi = p["price"] + ZZ_ZONE[0] * leg, p["price"] + ZZ_ZONE[1] * leg
        sl, tp1, tp2 = start["price"] + ZZ_SL_ATR * a, p["price"], start["price"] - ZZ_TP2_EXT * leg
        passed = close_at_confirm > hi
        entry = lo
    return {"dir": 1 if long else -1, "etype": "LIMIT", "entry": float(entry), "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2),
            "inval": float(sl), "horizon": ZZ_HORIZON, "zone_low": float(lo), "zone_high": float(hi), "after": p["label"],
            "skip": bool(passed), "recordable": (not passed) and bar_index >= ZZ_WARMUP and p["n_before"] >= ZZ_MIN_PIVOTS_BEFORE}


# ── structure: a MEASUREMENT, untested, not part of the research study ───────────────────────────────────────────────
class Structure:
    """BOS / CHoCH on confirmed pivots (the rule is in the module's docstring). State: the direction of the last break of
    this continuous run and the swings already broken; both are rebuilt from the stored break rows."""

    def __init__(self, trend: str | None = None, broken: set | None = None) -> None:
        self.trend = trend
        self.broken = set(broken or ())

    def on_close(self, walk: Walk, close: float) -> list[dict]:
        out = []
        for kind, direction in ((1, "UP"), (0, "DOWN")):
            p = walk.newest(kind)
            if p is None or (kind, p["i"]) in self.broken:
                continue
            if (close > p["price"]) if kind else (close < p["price"]):
                event = "BOS" if self.trend in (None, direction) else "CHoCH"
                self.trend = direction
                self.broken.add((kind, p["i"]))
                out.append({"event": event, "direction": direction, "price": p["price"], "ref_i": p["i"], "ref_kind": kind})
                break                                 # at most one break is written for a bar; the other side is read at the next close
        return out


# ── the plan's life, on closed bars of the judging timeframe ─────────────────────────────────────────────────────────
def judge(direction: int, entry: float, sl: float, tp1: float, tp2: float, inval: float, bars: list, known: datetime,
          horizon_min: int = ZZ_HORIZON * TF_MIN, tf_min: int = TF_MIN, step_min: int = JUDGE_MIN, data_through: datetime | None = None) -> dict:
    """The research fill rules (`fills.simulate`, LIMIT entry) on the CLOSED bars of `step_min` minutes that open at or
    after `known` (the close of the confirming bar). `bars` need `open_time, open, high, low, close`. The answer is the same
    however often it is asked: a bar that is not stored yet leaves the plan OPEN, a bar that is missing with a later bar
    stored is a BREAK, and nothing is decided on a bar that is not there. `data_through` = open time of the newest stored bar
    of that timeframe when it is later than the bars given (a hole in the horizon's last bars is then still seen).
    Every time in the answer is the CLOSE of the bar that showed it: the moment it was known on closed bars."""
    risk = abs(entry - sl)
    if not (risk > 0):
        raise ValueError("plan without risk")
    long = direction > 0
    by = {b.open_time: b for b in bars}
    newest = max(by) if by else None
    if data_through is not None and (newest is None or data_through > newest):
        newest = data_through
    n = horizon_min // step_min
    out = {"status": OPEN, "filled": False, "fill": None, "entry_ts": None, "tp1": False, "tp1_ts": None, "exit_ts": None, "exit": None,
           "gross_r": None, "amb": None, "bars_read": 0}
    last = None
    for k in range(n):
        t0 = known + timedelta(minutes=k * step_min)
        t = t0 + timedelta(minutes=step_min)                             # the bar's close: when what it shows is known
        b = by.get(t0)
        if b is None:
            if newest is not None and newest > t0:
                out.update(status=BREAK, exit="BREAK", exit_ts=t)        # a hole before the plan was decided: no result
            return out
        out["bars_read"] = k + 1
        last = b
        if not out["filled"]:
            if (b.low < entry) if long else (b.high > entry):
                out.update(filled=True, fill=float(entry), entry_ts=t)
                if (b.low <= sl) if long else (b.high >= sl):
                    # a limit that is traded through and reaches the stop in one bar: filled first, so a certain loss, but
                    # the research counts no result for it and neither does this
                    out.update(status=AMBIGUOUS, exit="ENTRY_BAR", exit_ts=t, amb="CERTAIN_LOSS")
                    return out
                continue                                                 # targets are not judged in the bar that fills
            ends_tf_bar = int(t.timestamp() // 60) % tf_min == 0
            if ends_tf_bar and ((b.close < inval) if long else (b.close > inval)):
                out.update(status=INVALIDATED, exit="INVALIDATED", exit_ts=t)
                return out
            continue
        hit_sl = (b.low <= sl) if long else (b.high >= sl)
        hit_t1 = (b.high >= tp1) if long else (b.low <= tp1)
        hit_t2 = (b.high >= tp2) if long else (b.low <= tp2)
        if hit_sl and (hit_t2 or (hit_t1 and not out["tp1"])):
            out.update(status=AMBIGUOUS, exit="STOP_AND_TARGET", exit_ts=t, amb="UNORDERED" if hit_t2 else "CERTAIN_LOSS")
            return out
        if hit_sl:
            out.update(status=SL, exit="SL", exit_ts=t, gross_r=-abs(out["fill"] - sl) / risk)
            return out
        if hit_t1 and not out["tp1"]:
            out.update(tp1=True, tp1_ts=t)
        if hit_t2:
            out.update(status=TP2, exit="TP2", exit_ts=t, gross_r=abs(tp2 - out["fill"]) / risk, tp1=True, tp1_ts=out["tp1_ts"] or t)
            return out
    if not out["filled"]:
        out.update(status=UNFILLED, exit="UNFILLED", exit_ts=known + timedelta(minutes=horizon_min))
        return out
    out.update(status=EXPIRED, exit="EXPIRED_MTM", exit_ts=known + timedelta(minutes=horizon_min), gross_r=direction * (last.close - out["fill"]) / risk)
    return out
