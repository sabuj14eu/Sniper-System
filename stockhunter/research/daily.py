"""R2 — regime H, the replay over the backfilled DAILY history (5.259, research-v1). RESEARCH ONLY.

Why this exists. The R1 reading (docs/research/2026-11-05_R1_regimeL_baseline_groupE.md) says the
intraday loss is TIMING and COSTS: a 5-minute setup judged on bars that are 15 minutes old enters after
the move (entries 0.25-0.50 ATR away: -0.15 R, interval below 0; fills one or two bars late: -0.25 R) and
pays 0.12-0.21 R per trade in costs against +0.06 R gross. Design §11.3 point 3 names the structural
alternative: a DAILY plan, entered on the next session, with a daily-range stop and a five-session hold,
where a 15-minute delay is irrelevant and costs are a few percent of R. This module is that test, for the
seven Group D scans exactly as registered (registry v2, `groups.D.fixed`) — no threshold search.

What it does, and nothing else:
- reads COMPLETED daily bars from `sh_bars` (tf 1d) — one symbol at a time, so memory stays flat;
- rebuilds the universe PER DAY by the frozen rule (`config/stock_universe.yaml`: price, 20-day average
  dollar volume and shares, every one of the 20 sessions present) over today's admitted list — so the
  result carries SURVIVORSHIP BIAS (delisted names are absent), and every report says so;
- evaluates each scan at the close of scan day d from bars <= d only (causal, closed candles);
- replays the registered standalone plan: BUY STOP at the scan day's high, stop at its low, TP1 = 1 R
  (recorded), target = 2 R (the exit), fill ONLY on the next session (gap -> fill at the open), a
  five-session time stop marked to the close (EXPIRED_MTM), one plan per symbol at a time;
- a CONTROL population (H0): the same plan on EVERY admitted name-day, no scan — so "the scan helps"
  is measured against "any name, same plan", not against zero;
- the same splits, embargo, block bootstrap, Holm over the whole registry, verdict rules and the
  once-only FINAL HOLDOUT as R1 (`stats`, `ShResearchHoldoutSpend`).

Daily-bar convention (differs from the intraday AMBIGUOUS rule, disclosed): a daily bar cannot say which
of stop and target came first. Dropping such bars would drop mostly LOSING days and flatter the result, so
the STOP is taken first inside a bar (design §4) and the count of such bars is reported. A gap through
the stop exits at the open (worse than the stop); a gap through the target exits at the open.

Nothing here writes a signal, an alert, a plan card or a production row; nothing reads a quote; there is
no path to an executor. It writes `sh_research_runs` rows and, on an explicit spend, one holdout row.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from stockhunter.clock import is_trading_day, to_et
from stockhunter.models import ShBar, ShResearchHoldoutSpend, ShResearchRun, ShUniverse
from stockhunter.research.costs import cost_per_share
from stockhunter.research.registry import ROOT, find_variant
from stockhunter.research.stats import cell, holm, verdict

UNIVERSE_RULE_PATH = ROOT / "config" / "stock_universe.yaml"
SCAN_NAMES = {1: "UPTREND", 2: "KNOCKING", 3: "QUIET", 4: "TIGHTEST", 5: "RS", 6: "ALARM", 7: "SURFERS"}
DIRECTIONS = ("ALL", "BUY", "SELL")
# 23/5: Nasdaq and NYSE Arca opened an overnight session (21:00-04:00 New York) on Sunday 2026-12-06. What a provider's
# DAILY bar means after that (which hours it spans, which date it is stamped with) is NOT witnessed here. A series
# whose definition changes inside it is two series, so regime H stops at the last session before the change unless
# the run says otherwise AFTER the box has shown the new bars (`allow_after_23x5`). Unwitnessed is never "unchanged".
LAST_SESSION_BEFORE_23X5 = date(2026, 12, 4)
FIRST_SESSION_AFTER_23X5 = date(2026, 12, 7)
CONTROL_SAMPLE_ONE_IN = 10
# 5.260: the box has 11 GB, ~7 GB in normal use and no swap; on 2026-12-07 a 3 GB research job got the kernel to
# kill it AND a live service. A run checks its own memory and stops itself (NOT RUNNABLE) before that point.
MAX_RSS_MB_DEFAULT = 1200


class MemoryCeiling(NotImplementedError):
    """Raised when the run would hold more memory than its ceiling — reported as NOT RUNNABLE, never a result."""


def rss_mb() -> int | None:
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        return None
    return None      # H0 is a deterministic 1-in-10 sample of admitted name-days (sha1 of symbol|date)
SURVIVORSHIP = "universe from today's admitted list, filtered per day by the frozen rule; delistings absent (survivorship bias)"


@dataclass(slots=True)
class DBar:
    d: date
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(slots=True)
class DTrade:
    symbol: str
    scan_date: date
    session_date: date            # the fill session (the next trading day after the scan)
    entry: float
    sl: float
    tp1: float
    tp2: float
    r_value: float
    entered: bool = False
    fill: float | None = None
    gap: bool = False
    exit_kind: str = "UNFILLED"   # UNFILLED | OPEN | SL | TP2 | EXPIRED_MTM
    exit_date: date | None = None
    exit_price: float | None = None
    gross_r: float | None = None
    tp1_reached: bool = False
    stop_and_target_same_bar: bool = False
    hold_end: date | None = None   # the time-stop session; an OPEN plan occupies the symbol until then, not forever
    regime: str = ""
    net_r: float | None = None
    cost_r: float | None = None

    @property
    def resolved(self) -> bool:
        return self.exit_kind in ("SL", "TP2", "EXPIRED_MTM")


# ── data ────────────────────────────────────────────────────────────────────────────────────────────

def load_daily(db: Session, symbol: str, upto: date | None = None, now: datetime | None = None) -> list[DBar]:
    """Completed daily bars of one symbol, oldest first, one per session date (the first stored bar of a
    date wins; a duplicate is never averaged). Only trading days; `upto` inclusive. A bar whose session has
    not CLOSED yet (today's partial bar, which the live hunter may store) is never read."""
    from stockhunter.clock import session_bounds

    now = now or datetime.now(timezone.utc)
    rows = db.execute(select(ShBar.ts, ShBar.open, ShBar.high, ShBar.low, ShBar.close, ShBar.volume)
                      .where(ShBar.symbol == symbol, ShBar.tf == "1d").order_by(ShBar.ts, ShBar.id)).all()
    out: list[DBar] = []
    seen: set[date] = set()
    for ts, o, h, lo, c, v in rows:
        d = to_et(ts).date()
        if d in seen or not is_trading_day(d) or (upto is not None and d > upto):
            continue
        if session_bounds(d)[1] > now:
            continue
        if None in (o, h, lo, c) or h < lo or c <= 0:
            continue
        seen.add(d)
        out.append(DBar(d, float(o), float(h), float(lo), float(c), float(v or 0.0)))
    return out


def universe_rule() -> dict:
    return yaml.safe_load(Path(UNIVERSE_RULE_PATH).read_text()) or {}


def today_list(db: Session) -> tuple[date | None, list[str]]:
    latest = db.query(func.max(ShUniverse.session_date)).scalar()
    if not latest:
        return None, []
    syms = [u.symbol for u in db.query(ShUniverse.symbol).filter(ShUniverse.session_date == latest, ShUniverse.admitted.is_(True))
            .order_by(ShUniverse.symbol).all()]
    return latest, syms


# ── indicators (causal: the value at i reads bars <= i) ──────────────────────────────────────────────

def _sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _ema(vals: list[float], n: int) -> list[float | None]:
    """The production `indicators.ema` (seeded with the SMA of the first n), as a series."""
    out: list[float | None] = [None] * len(vals)
    if len(vals) < n:
        return out
    k = 2.0 / (n + 1)
    e = sum(vals[:n]) / n
    out[n - 1] = e
    for i in range(n, len(vals)):
        e = vals[i] * k + e * (1 - k)
        out[i] = e
    return out


def _prior_avg(vals: list[float], n: int) -> list[float | None]:
    """Mean of the n values BEFORE i (the scan day's own volume is compared with its past, not itself)."""
    out: list[float | None] = [None] * len(vals)
    s = 0.0
    for i in range(len(vals)):
        if i >= n:
            out[i] = s / n
        s += vals[i]
        if i >= n:
            s -= vals[i - n]
    return out


@dataclass
class Series:
    bars: list[DBar]
    idx: dict[date, int] = field(default_factory=dict)
    sma50: list = field(default_factory=list)
    sma150: list = field(default_factory=list)
    sma200: list = field(default_factory=list)
    ema10: list = field(default_factory=list)
    ema20: list = field(default_factory=list)
    vavg20: list = field(default_factory=list)
    vavg50: list = field(default_factory=list)
    hi52: list = field(default_factory=list)
    lo52: list = field(default_factory=list)
    cum_dv: list = field(default_factory=list)       # prefix sums: cum[i] = sum over bars[0..i-1]
    cum_v: list = field(default_factory=list)


def _rolling_ext(vals: list[float], n: int, want_max: bool) -> list[float]:
    """Max (or min) of the last n values ending at i, inclusive — a monotonic deque, O(len)."""
    from collections import deque

    q: deque = deque()
    out = [0.0] * len(vals)
    for i, v in enumerate(vals):
        while q and ((vals[q[-1]] <= v) if want_max else (vals[q[-1]] >= v)):
            q.pop()
        q.append(i)
        if q[0] <= i - n:
            q.popleft()
        out[i] = vals[q[0]]
    return out


def build_series(bars: list[DBar], fixed: dict) -> Series:
    closes = [b.close for b in bars]
    vols = [b.volume for b in bars]
    up, sf = fixed["uptrend"], fixed["surfers"]
    cdv, cv = [0.0], [0.0]
    for b in bars:
        cdv.append(cdv[-1] + b.close * b.volume)
        cv.append(cv[-1] + b.volume)
    return Series(bars=bars, idx={b.d: i for i, b in enumerate(bars)},
                  hi52=_rolling_ext([b.high for b in bars], 252, True), lo52=_rolling_ext([b.low for b in bars], 252, False),
                  cum_dv=cdv, cum_v=cv,
                  sma50=_sma(closes, int(up["sma_fast"])), sma150=_sma(closes, int(up["sma_mid"])), sma200=_sma(closes, int(up["sma_slow"])),
                  ema10=_ema(closes, int(sf["ema_fast"])), ema20=_ema(closes, int(sf["ema_mid"])),
                  vavg20=_prior_avg(vols, int(fixed["knocking"]["volume_above_avg_days"])),
                  vavg50=_prior_avg(vols, int(fixed["quiet"]["volume_avg_days"])))


def scans_at(s: Series, i: int, fixed: dict, spy: Series | None) -> dict[int, bool]:
    """The seven registered scans at the close of bar i (registry v2 wording). A scan that cannot be
    evaluated (missing history or benchmark) is False — UNKNOWN is never a pass (Freshness Law)."""
    b = s.bars[i]
    up, kn, qu, ti, rs, al, sf = (fixed[k] for k in ("uptrend", "knocking", "quiet", "tightest", "relative_strength", "breakout_alarm", "surfers"))
    hi52, lo52 = s.hi52[i], s.lo52[i]          # 52 weeks = 252 sessions ending at the scan day, highs and lows
    out = {k: False for k in SCAN_NAMES}
    lb = int(up["slow_rising_lookback_days"])
    if None not in (s.sma50[i], s.sma150[i], s.sma200[i]) and i >= lb and s.sma200[i - lb] is not None:
        out[1] = (b.close > s.sma50[i] > s.sma150[i] > s.sma200[i] and s.sma200[i] > s.sma200[i - lb]
                  and b.close >= lo52 * (1 + float(up["min_pct_above_52w_low"]) / 100)
                  and b.close >= hi52 * (1 - float(up["max_pct_below_52w_high"]) / 100))
    if s.vavg20[i] is not None:
        out[2] = b.close >= hi52 * (1 - float(kn["within_pct_of_52w_high"]) / 100) and b.volume > s.vavg20[i]
    if s.vavg50[i] is not None:
        out[3] = b.close >= hi52 * (1 - float(qu["within_pct_of_52w_high"]) / 100) and b.volume < float(qu["volume_below_fraction_of_avg"]) * s.vavg50[i]
    n7 = int(ti["range_smallest_of_last_days"])
    if i >= n7 - 1:
        rng = b.high - b.low
        tight = all(rng < (x.high - x.low) for x in s.bars[i - n7 + 1:i])
        out[4] = tight and out[1] and out[2] and out[3]          # "an intersection": scans 1, 2 AND 3 the same day
    rd = int(rs["return_days"])
    if spy is not None and i >= rd:
        j = spy.idx.get(b.d)
        d0 = s.bars[i - rd].d
        j0 = spy.idx.get(d0)
        if j is not None and j0 is not None and spy.bars[j0].close > 0:
            out[5] = (b.close / s.bars[i - rd].close - 1) > (spy.bars[j].close / spy.bars[j0].close - 1)
    nh = int(al["close_at_n_day_high"])
    if i >= nh and s.vavg50[i] is not None:
        out[6] = b.close >= max(x.high for x in s.bars[i - nh:i]) and b.volume >= float(al["volume_min_multiple_of_avg"]) * s.vavg50[i]
    lbs = int(sf["both_rising_lookback_days"])
    if i >= lbs and None not in (s.ema10[i], s.ema20[i], s.ema10[i - lbs], s.ema20[i - lbs]):
        out[7] = b.close > s.ema10[i] > s.ema20[i] and s.ema10[i] > s.ema10[i - lbs] and s.ema20[i] > s.ema20[i - lbs]
    return out


def admitted_at(s: Series, i: int, rule: dict, calendar_idx: dict[date, int], calendar: list[date],
                holes: frozenset = frozenset()) -> bool:
    """The frozen universe rule on the 20 sessions ending at bar i: every session present, last close >= min
    price, average dollar volume and shares over the window above the rule."""
    n = int(rule.get("min_bars_in_window", rule.get("min_days", 20)))
    if i < n - 1:
        return False
    k = calendar_idx.get(s.bars[i].d)
    if k is None or k < n - 1:
        return False
    if s.bars[i - n + 1].d != calendar[k - n + 1]:          # a missing session inside the window: not admitted
        return False
    # the calendar is the benchmark's sessions. An exchange day the benchmark has no bar for (`holes`) inside the
    # window means the window cannot be checked against the exchange: UNKNOWN is never admitted.
    if holes and any(calendar[k - n + 1] < h < calendar[k] for h in holes):
        return False
    if s.bars[i].close < float(rule.get("min_price", 5.0)):
        return False
    if (s.cum_dv[i + 1] - s.cum_dv[i + 1 - n]) / n < float(rule.get("min_avg_dollar_volume_20d", 0)):
        return False
    return (s.cum_v[i + 1] - s.cum_v[i + 1 - n]) / n >= float(rule.get("min_avg_shares_20d", 0))


# ── the standalone plan, replayed on daily bars ──────────────────────────────────────────────────────

def replay(symbol: str, s: Series, i: int, plan_fixed: dict, calendar_idx: dict[date, int], calendar: list[date]) -> DTrade | None:
    """BUY STOP above the scan day's high, stop at its low, TP1 1 R (recorded), target 2 R; fill only on the
    NEXT session; time stop after `time_stop_sessions` sessions counted from the fill session (inclusive)."""
    b = s.bars[i]
    r = b.high - b.low
    if r <= 0:
        return None
    k = calendar_idx.get(b.d)
    if k is None or k + 1 >= len(calendar):
        return None                                          # no next session in the data yet
    targets = [float(x) for x in plan_fixed.get("targets_r", [1.0, 2.0])]
    t = DTrade(symbol=symbol, scan_date=b.d, session_date=calendar[k + 1], entry=b.high, sl=b.low,
               tp1=b.high + targets[0] * r, tp2=b.high + targets[-1] * r, r_value=r)
    hold = int(plan_fixed.get("time_stop_sessions", 5))
    if i + 1 >= len(s.bars) or s.bars[i + 1].d != t.session_date:
        t.exit_kind, t.exit_date = "UNFILLED", t.session_date   # no bar on the fill session (halt / missing): never filled
        return t
    e = s.bars[i + 1]
    if e.high < t.entry:
        t.exit_kind, t.exit_date = "UNFILLED", e.d
        return t
    t.entered = True
    t.gap = e.open > t.entry
    t.fill = e.open if t.gap else t.entry
    last_session = calendar[min(k + hold, len(calendar) - 1)]
    t.hold_end = last_session
    complete = k + hold < len(calendar)

    def close_at(kind: str, d: date, price: float) -> DTrade:
        t.exit_kind, t.exit_date, t.exit_price = kind, d, price
        t.gross_r = round((price - t.fill) / r, 3)
        return t

    # the fill session: the stop first (the order inside the bar is unknown); a target above the fill counts
    if e.low <= t.sl:
        t.stop_and_target_same_bar = e.high >= t.tp2
        return close_at("SL", e.d, t.sl)
    if e.high >= t.tp1:
        t.tp1_reached = True
    if e.high >= t.tp2:
        return close_at("TP2", e.d, max(t.tp2, t.fill))
    last_bar = e
    for x in s.bars[i + 2:]:
        if x.d > last_session:
            break
        last_bar = x
        if x.open <= t.sl:
            return close_at("SL", x.d, x.open)               # gapped through the stop: the open, worse than the stop
        if x.open >= t.tp2:
            return close_at("TP2", x.d, x.open)
        hit_sl, hit_tp = x.low <= t.sl, x.high >= t.tp2
        if x.high >= t.tp1:
            t.tp1_reached = True
        if hit_sl:
            t.stop_and_target_same_bar = hit_tp
            return close_at("SL", x.d, t.sl)
        if hit_tp:
            return close_at("TP2", x.d, t.tp2)
    if not complete or last_bar.d != last_session:
        # the calendar has not reached the time stop, OR this symbol has no bar on the time-stop session (its data
        # ends early, or it was halted that day): marking it to an EARLIER close would invent an exit — excluded
        t.exit_kind = "OPEN"
        return t
    return close_at("EXPIRED_MTM", last_bar.d, last_bar.close)


# ── market regime tag (recorded, never searched — design §6) ─────────────────────────────────────────

def regime_tags(spy: Series) -> dict[date, str]:
    closes = [b.close for b in spy.bars]
    e20 = _ema(closes, 20)
    out = {}
    for i, b in enumerate(spy.bars):
        if i < 1 or e20[i] is None or e20[i - 1] is None:
            out[b.d] = "UNKNOWN"
            continue
        if b.close > e20[i] and e20[i] > e20[i - 1]:
            out[b.d] = "TREND-UP"
        elif b.close < e20[i] and e20[i] < e20[i - 1]:
            out[b.d] = "TREND-DOWN"
        else:
            out[b.d] = "RANGE"
    return out


# ── splits by the trading calendar of the sample ─────────────────────────────────────────────────────

def split_calendar(sessions: list[date], splits: dict) -> dict:
    n = len(sessions)
    emb = int(splits.get("embargo_sessions", 1))
    n_train = int(n * float(splits.get("train", 0.6)))
    n_val = int(n * float(splits.get("validation", 0.2)))
    train = sessions[:n_train]
    val = sessions[n_train + emb:n_train + emb + n_val]
    hold = sessions[n_train + emb + n_val + emb:]

    def b(x):
        return (x[0].isoformat(), x[-1].isoformat()) if x else None
    return {"train": train, "validation": val, "holdout": hold, "embargo_sessions": emb, "sessions": n,
            "boundaries": {"train": b(train), "validation": b(val), "holdout": b(hold)}}


def in_slice(t: DTrade, sl: list[date]) -> bool:
    """A trade belongs to a slice when it is filled AND closed inside it — a trade that opens in one slice
    and closes in the embargo or the next belongs to neither (design §2.4)."""
    if not sl or t.session_date < sl[0] or t.session_date > sl[-1]:
        return False
    return t.exit_date is None or t.exit_date <= sl[-1]


# ── the run ──────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Collected:
    trades: dict[str, list[DTrade]]          # variant id -> trades (every plan, filled or not)
    blocked: dict[str, int]
    control: list[DTrade]
    calendar: list[date]
    symbols_read: int
    symbols_with_history: int
    eligible_name_days: int
    capped_at_23x5: bool = False
    d_to: date | None = None
    calendar_holes: list = field(default_factory=list)   # exchange days the benchmark has no bar for (disclosed)


def collect(db: Session, reg: dict, variant_ids: list[str], d_from: date | None = None, d_to: date | None = None,
            symbols: list[str] | None = None, with_control: bool = True, allow_after_23x5: bool = False,
            max_rss_mb: int = MAX_RSS_MB_DEFAULT) -> Collected:
    """One pass over the symbols: series -> per-day universe -> scans -> plans -> replay. Variants share the
    pass; the control (H0) is the same plan on every admitted name-day after the warm-up."""
    fixed = reg["groups"]["D"]["fixed"]
    warm = int(fixed["evaluation"]["history_days_needed"])
    plan_fixed = fixed["standalone_plan"]
    rule = universe_rule()
    capped = False
    if not allow_after_23x5 and (d_to is None or d_to > LAST_SESSION_BEFORE_23X5):
        d_to, capped = LAST_SESSION_BEFORE_23X5, True
    specs = {vid: find_variant(reg, vid)[1] for vid in variant_ids}
    for vid, sp in specs.items():
        if sp.get("use") != "standalone":
            raise ValueError(f"{vid} is a pre-filter on B0's intraday signals — regime L, not H")
    bench = (fixed["relative_strength"].get("benchmark") or "SPY").upper()
    spy_bars = load_daily(db, bench, d_to)
    if not spy_bars:
        raise NotImplementedError(f"no {bench} daily bars — run the daily backfill first; nothing is run on data that does not exist")
    spy = build_series(spy_bars, fixed)
    calendar = [b.d for b in spy_bars]                      # the benchmark's sessions ARE the calendar
    cal_idx = {d: k for k, d in enumerate(calendar)}
    tags = regime_tags(spy)
    span = [calendar[0] + timedelta(days=x) for x in range((calendar[-1] - calendar[0]).days + 1)]
    holes = frozenset(x for x in span if is_trading_day(x) and x not in cal_idx)
    if symbols is None:
        _, symbols = today_list(db)
    trades: dict[str, list[DTrade]] = {vid: [] for vid in variant_ids}
    blocked = {vid: 0 for vid in variant_ids}
    control: list[DTrade] = []
    with_hist = eligible = 0
    for n_sym, sym in enumerate(symbols):
        if sym == bench:
            continue
        if n_sym % 50 == 0:
            rss = rss_mb()
            if rss is not None and rss > max_rss_mb:
                raise MemoryCeiling(f"process memory {rss} MB above the ceiling {max_rss_mb} MB after {n_sym} of {len(symbols)} symbols "
                                    "— stopped before the kernel would kill it or a live service; nothing was written")
        bars = load_daily(db, sym, d_to)
        if len(bars) < warm + 1:
            continue
        with_hist += 1
        s = build_series(bars, fixed)
        busy = {vid: None for vid in variant_ids}
        busy_c: date | None = None
        for i in range(warm - 1, len(bars)):
            d = bars[i].d
            if d_from and d < d_from:
                continue
            if not admitted_at(s, i, rule, cal_idx, calendar, holes):
                continue
            eligible += 1
            hits = scans_at(s, i, fixed, spy) if specs else {}
            for vid, sp in specs.items():
                if not hits.get(int(sp["scan"])):
                    continue
                t = replay(sym, s, i, plan_fixed, cal_idx, calendar)
                if t is None:
                    continue
                if busy[vid] is not None and t.session_date <= busy[vid]:
                    blocked[vid] += 1                    # BLOCKED-OVERLAP: one plan per symbol at a time
                    continue
                t.regime = tags.get(d, "UNKNOWN")
                trades[vid].append(t)
                busy[vid] = t.exit_date or t.hold_end or calendar[-1]
            if with_control and _in_control_sample(sym, d):
                if busy_c is not None and cal_idx.get(d, -1) + 1 < len(calendar) and calendar[cal_idx[d] + 1] <= busy_c:
                    continue
                t = replay(sym, s, i, plan_fixed, cal_idx, calendar)
                if t is None:
                    continue
                t.regime = tags.get(d, "UNKNOWN")
                control.append(_slim(t))
                busy_c = t.exit_date or t.hold_end or calendar[-1]
    return Collected(trades=trades, blocked=blocked, control=control, calendar=calendar,
                     symbols_read=len(symbols), symbols_with_history=with_hist, eligible_name_days=eligible,
                     capped_at_23x5=capped, d_to=d_to, calendar_holes=[x.isoformat() for x in sorted(holes)])


def _slim(t: DTrade) -> DTrade:
    return t


def _in_control_sample(symbol: str, d: date) -> bool:
    """Deterministic, independent of any outcome: the same name-days on every run and every machine."""
    return int(hashlib.sha1(f"{symbol}|{d.isoformat()}".encode()).hexdigest()[:8], 16) % CONTROL_SAMPLE_ONE_IN == 0


def price_costs(trades: list[DTrade], cost_pass: dict, spread: dict) -> None:
    for t in trades:
        if t.resolved and t.gross_r is not None and t.fill:
            t.cost_r = round(cost_per_share(t.fill, cost_pass, spread) / t.r_value, 4)
            t.net_r = round(t.gross_r - t.cost_r, 3)
        else:
            t.cost_r = t.net_r = None


def slice_cells(trades: list[DTrade], sl: list[date], cfg: dict) -> dict:
    out = {}
    for dname in DIRECTIONS:
        if dname == "BUY":                       # the standalone plan is long-only: BUY is ALL (computed once)
            out["BUY"] = dict(out["ALL"])
            continue
        rs = [t for t in trades if in_slice(t, sl)] if dname == "ALL" else []
        res = [t for t in rs if t.resolved and t.net_r is not None]
        c = cell([t.net_r for t in res], [t.session_date for t in res], cfg, [t.exit_kind for t in res])
        c.update({"plans": len(rs), "filled": sum(1 for t in rs if t.entered),
                  "unfilled": sum(1 for t in rs if not t.entered), "open": sum(1 for t in rs if t.exit_kind == "OPEN"),
                  "stop_and_target_same_bar": sum(1 for t in res if t.stop_and_target_same_bar),
                  "gap_fills": sum(1 for t in res if t.gap),
                  "mean_cost_r": round(sum(t.cost_r for t in res) / len(res), 4) if res else None})
        out[dname] = c
    return out


def by_regime(trades: list[DTrade], sl: list[date], cfg: dict) -> dict:
    groups: dict[str, list[DTrade]] = {}
    for t in trades:
        if in_slice(t, sl) and t.resolved and t.net_r is not None:
            groups.setdefault(t.regime or "UNKNOWN", []).append(t)
    return {k: cell([t.net_r for t in v], [t.session_date for t in v], cfg, [t.exit_kind for t in v]) for k, v in sorted(groups.items())}


def fingerprint_h(db: Session, col: Collected) -> dict:
    n, lo, hi = db.query(func.count(ShBar.id), func.min(ShBar.ts), func.max(ShBar.ts)).filter(ShBar.tf == "1d").one()
    out = {"bars_1d": {"n": int(n or 0), "min_ts": lo.isoformat() if lo else None, "max_ts": hi.isoformat() if hi else None},
           "calendar": {"sessions": len(col.calendar), "from": col.calendar[0].isoformat() if col.calendar else None,
                        "to": col.calendar[-1].isoformat() if col.calendar else None},
           "symbols_read": col.symbols_read, "symbols_with_history": col.symbols_with_history,
           "eligible_name_days": col.eligible_name_days, "last_session_read": col.d_to.isoformat() if col.d_to else None,
           "capped_before_23x5": col.capped_at_23x5, "calendar_holes": col.calendar_holes[:20], "calendar_holes_n": len(col.calendar_holes)}
    out["hash"] = hashlib.sha1(repr(sorted(out.items())).encode()).hexdigest()[:12]
    return out


def run_h(db: Session, reg: dict, variant_ids: list[str], cost_pass_name: str, d_from: date | None = None,
          d_to: date | None = None, spend_holdout: bool = False, note: str = "", collected: Collected | None = None,
          symbols: list[str] | None = None, allow_after_23x5: bool = False) -> dict:
    """Regime H, Group D standalone. One `sh_research_runs` row per variant (and one for the control)."""
    from stockhunter.config import load_thresholds
    from stockhunter.research import RULE
    from stockhunter.research.costs import pass_by_name
    from stockhunter.research.harness import experiment_id, git_commit

    cfg = reg.get("verdict") or {}
    cost_pass = pass_by_name(reg, cost_pass_name)
    spread = (reg.get("costs") or {}).get("spread_bps_by_price") or {}
    col = collected or collect(db, reg, variant_ids, d_from=d_from, d_to=d_to, symbols=symbols, allow_after_23x5=allow_after_23x5)
    warm = int(reg["groups"]["D"]["fixed"]["evaluation"]["history_days_needed"])
    sample = sorted({t.session_date for ts in list(col.trades.values()) + [col.control] for t in ts})
    splits = split_calendar(sample, reg.get("splits") or {})
    sets = {k: splits[k] for k in ("train", "validation", "holdout")}
    fp = fingerprint_h(db, col)
    commit = git_commit()
    cfg_version = load_thresholds()["version"]
    stamp = datetime.now(timezone.utc)
    run_id = f"rh-{stamp:%Y%m%d-%H%M%S}-{hashlib.sha1((reg['hash'] + cost_pass_name + ','.join(variant_ids)).encode()).hexdigest()[:6]}"

    price_costs(col.control, cost_pass, spread)
    h0 = {k: slice_cells(col.control, sets[k], cfg) for k in ("train", "validation")}
    result = {"rule": RULE, "run_id": run_id, "regime": "H", "cost_pass": cost_pass_name, "git_commit": commit,
              "config_version": cfg_version, "registry_hash": reg["hash"], "registry_total": 40, "data_fingerprint": fp,
              "splits": splits["boundaries"], "sessions": splits["sessions"], "embargo_sessions": splits["embargo_sessions"],
              "warmup_sessions": warm, "survivorship": SURVIVORSHIP, "H0": h0,
              "H0_by_regime": {k: by_regime(col.control, sets[k], cfg) for k in ("train", "validation")},
              "variants": {}, "holdout_spent": []}

    pvals: dict[str, float | None] = {}
    cells_by: dict[str, dict] = {}
    for vid in variant_ids:
        price_costs(col.trades[vid], cost_pass, spread)
        cells_by[vid] = {k: slice_cells(col.trades[vid], sets[k], cfg) for k in ("train", "validation")}
        for dname in DIRECTIONS:
            pvals[f"{vid}|{dname}"] = cells_by[vid]["validation"][dname].get("p_one_sided")
    adj = holm(pvals, m_total=40 * len(DIRECTIONS))
    for vid in variant_ids:
        cells = cells_by[vid]
        # NO drawdown comparison here: there is no B0 in regime H, and a drawdown in R grows with n and with how many
        # plans overlap, so H0's (a sample of every name) is not comparable. The criterion is NOT applied; the report
        # says so and prints the drawdown. In its place a CANDIDATE must clear H0's mean (below).
        verdicts = {dname: verdict(cells["train"][dname], cells["validation"][dname], None, adj.get(f"{vid}|{dname}"), cfg) for dname in DIRECTIONS}
        vs_h0 = {k: {dname: _vs(cells[k][dname], h0[k][dname]) for dname in DIRECTIONS} for k in ("train", "validation")}
        entry = {"group": "D", "spec": find_variant(reg, vid)[1], "cells": cells, "vs_H0": vs_h0,
                 "by_regime": {k: by_regime(col.trades[vid], sets[k], cfg) for k in ("train", "validation")},
                 "blocked_overlap": col.blocked.get(vid, 0),
                 "holm_adjusted_p": {dname: adj.get(f"{vid}|{dname}") for dname in DIRECTIONS},
                 "verdict": {dname: {"word": verdicts[dname][0], "why": verdicts[dname][1]} for dname in DIRECTIONS},
                 "experiment_id": experiment_id(vid, "H", cost_pass_name)}
        # beating zero is not enough: a scan that does no better than any admitted name with the same plan is not an edge
        if entry["verdict"]["ALL"]["word"] == "CANDIDATE" and not _beats_control(cells["validation"]["ALL"], h0["validation"]["ALL"]):
            entry["verdict"]["ALL"] = {"word": "NO EDGE", "why": "validation interval does not clear the control H0's mean (same plan, every admitted name)"}
        if spend_holdout:
            entry["holdout"] = _spend(db, vid, entry, col.trades[vid], col.control, sets["holdout"], cfg, run_id)
            if entry["holdout"].get("spent"):
                result["holdout_spent"].append(vid)
        result["variants"][vid] = entry
        db.add(ShResearchRun(run_id=f"{run_id}-{vid}"[:64], experiment_id=entry["experiment_id"], group="D", variant=vid, regime="H",
                             population="resolved", cost_pass=cost_pass_name, git_commit=commit, config_version=cfg_version,
                             registry_hash=reg["hash"], data_fingerprint=fp, splits=splits["boundaries"], status="COMPLETE",
                             result={k: entry[k] for k in ("cells", "vs_H0", "by_regime", "blocked_overlap", "holm_adjusted_p", "verdict", "holdout") if k in entry},
                             note=note[:240], written_at=stamp))
    db.add(ShResearchRun(run_id=f"{run_id}-H0"[:64], experiment_id=experiment_id("H0", "H", cost_pass_name), group="D", variant="H0", regime="H",
                         population="resolved", cost_pass=cost_pass_name, git_commit=commit, config_version=cfg_version,
                         registry_hash=reg["hash"], data_fingerprint=fp, splits=splits["boundaries"], status="COMPLETE",
                         result={"H0": h0, "H0_by_regime": result["H0_by_regime"]}, note=note[:240], written_at=stamp))
    db.commit()
    return result


def _vs(c: dict, h: dict) -> dict:
    def d(k):
        return round(c[k] - h[k], 3) if (c.get(k) is not None and h.get(k) is not None) else None
    return {"mean_r": d("mean_r"), "win_rate_pct": d("win_rate_pct")}


def _beats_control(c: dict, h: dict) -> bool:
    return c.get("ci_lo") is not None and h.get("mean_r") is not None and c["ci_lo"] > h["mean_r"]


def _spend(db: Session, vid: str, entry: dict, trades: list[DTrade], control: list[DTrade], hold: list[date], cfg: dict, run_id: str) -> dict:
    """The FINAL HOLDOUT: once per experiment id, only for a CANDIDATE, refused by the database the second time."""
    exp = entry["experiment_id"]
    word = entry["verdict"]["ALL"]["word"]
    if word != "CANDIDATE":
        return {"spent": False, "refused": f"validation verdict is {word}, not CANDIDATE — the holdout stays sealed"}
    if not hold:
        return {"spent": False, "refused": "no holdout sessions yet"}
    try:
        db.add(ShResearchHoldoutSpend(experiment_id=exp, run_id=run_id, spent_at=datetime.now(timezone.utc)))
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"spent": False, "refused": f"holdout already spent for {exp} — a second spend is refused by the database"}
    cells = slice_cells(trades, hold, cfg)
    h0 = slice_cells(control, hold, cfg)
    n = cells["ALL"]["n"]
    pf = cells["ALL"].get("profit_factor")
    ok = (cells["ALL"].get("ci_lo") is not None and cells["ALL"]["ci_lo"] > 0 and pf is not None and pf > float(cfg.get("pf_min", 1.3))
          and _beats_control(cells["ALL"], h0["ALL"]))
    w = ("ROBUST" if n >= int(cfg.get("judge_n", 100)) else "PROMISING") if ok else "NO EDGE"
    return {"spent": True, "cells": cells, "H0": h0, "verdict": w,
            "why": f"holdout n={n}, interval [{cells['ALL'].get('ci_lo')}, {cells['ALL'].get('ci_hi')}], PF {pf}, H0 mean {h0['ALL'].get('mean_r')}"}


# ── Group D as a PRE-FILTER on B0's intraday signals (regime L) ──────────────────────────────────────

class PrefilterCache:
    """Daily series per symbol, loaded once per run; the scan is read at the last completed day BEFORE the
    signal's session (point in time: today's partial session never enters a daily rule)."""

    def __init__(self, db: Session, reg: dict, allow_after_23x5: bool = False):
        self.db = db
        self.allow_after_23x5 = allow_after_23x5
        self.fixed = reg["groups"]["D"]["fixed"]
        self._s: dict[str, Series | None] = {}
        bench = (self.fixed["relative_strength"].get("benchmark") or "SPY").upper()
        sb = load_daily(db, bench)
        self.spy = build_series(sb, self.fixed) if sb else None

    def series(self, symbol: str) -> Series | None:
        if symbol not in self._s:
            bars = load_daily(self.db, symbol)
            self._s[symbol] = build_series(bars, self.fixed) if bars else None
        return self._s[symbol]

    def passes(self, symbol: str, session_date: date, scan: int) -> tuple[bool, str]:
        if session_date > FIRST_SESSION_AFTER_23X5 and not self.allow_after_23x5:
            return False, "UNAVAILABLE — the daily bar it needs is after the 23/5 start, not yet witnessed"
        s = self.series(symbol)
        if s is None:
            return False, "UNAVAILABLE — no daily bars"
        i = None
        for k in range(len(s.bars) - 1, -1, -1):
            if s.bars[k].d < session_date:
                i = k
                break
        warm = int(self.fixed["evaluation"]["history_days_needed"])
        if i is None or i + 1 < warm:
            return False, f"UNAVAILABLE — {0 if i is None else i + 1} completed days, need {warm}"
        ok = scans_at(s, i, self.fixed, self.spy)[scan]
        return ok, "" if ok else f"scan {scan} {SCAN_NAMES[scan]} not passed"
