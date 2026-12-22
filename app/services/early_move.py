"""🛰️ ASSET RADAR — which market is getting ready to move, before the move is obvious (v5.289).

WHY (Shyam, 17 Dec 2026). "Maybe I only see the silver chart but DOT moves 10 %." A reader watching one chart
cannot see the other twenty-eight. A normal scanner says which asset IS moving; this one first says which asset
shows EVIDENCE that a move may be developing, and it also names the asset that is already moving so that one is
not missed either. It is shown on every page and may ring Telegram.

THE RULE (`early-move-v1`). Per asset, on CLOSED 15m candles only, six kinds of evidence. Each is ON, OFF or
NOT MEASURED (None) — never guessed:
  compression   range4 ≤ p20 and realised vol ≤ p30 of the asset's own baseline, ATR14 < ATR100
                (market-state-v1 measures, behaviour-v1's COMPRESSION thresholds: one fact, read twice)
  proximity     the last close is within PROX_ATR of an UNTAKEN liquidity level: prior-day high / low (the last
                closed 1d candle) or the last completed Asia-session high / low (session-clock-v2 "ASIA")
  buildup       equal highs or equal lows: two or more confirmed swing points within EQ_ATR of each other in the
                last EQ_WINDOW bars, not yet traded through, within EQ_REACH_ATR of price
  momentum      tick volume of the last 4 bars ≥ VOL_RATIO × the 20 before, or ≥ 3 of the last 4 bars closing one
                way with the close in the outer third of the 20-bar range
  structure     structure-v1 on the last 60 bars is HH/HL or LH/LL (the nearest unfilled 3-bar gap is a note)
  cross-asset   a related market (same group, or its driver) is MOVING while this one is not
States, v1 constants:
  MOVING           displacement over 8 bars ≥ p90, or over 20 bars ≥ p95, of the asset's own baseline. The move is
                   UNDERWAY — this is not early, and the word says so.
  BREAKOUT WATCH   compression AND proximity (a coil at a level)
  PREPARING        three or more ON, at least one of compression / proximity / buildup
  EARLY WATCH      two ON, at least one of compression / proximity / buildup
  QUIET            anything less
  UNKNOWN          fewer than 200 closed bars, or the bars are stale on the market clock. UNKNOWN is never QUIET
                   and never attention (Freshness Law).
                   A CLOSED MARKET IS UNKNOWN TOO (v5.292): from Friday 22:00 to Sunday 22:00 UTC a 24/5 market
                   is not read at all — the market clock freezes at the close, so Friday's last stage would
                   otherwise be shown as now for two days. It is listed as "market closed" with the time it
                   reopens, counted apart from "not measured", and its alert memory waits for the reopen.
Direction is stated only when structure is directional and momentum does not contradict it; otherwise it is
"unconfirmed". For MOVING it is the measured sign of the move.

AUTHORITY. An attention tool. It emits no signal, places nothing, gates nothing, and no engine, lane or
executor reads it (Iron Rule 1). Every threshold above is a v1 constant chosen by hand and NOT validated: no
evidence yet says a flagged asset moves more often than an unflagged one. The transition feed keeps the price
at each change so that question can be measured later.

TELEGRAM. One sender, the sweeper (`sweep`). A message goes out when an asset ENTERS PREPARING, BREAKOUT WATCH
or MOVING from a lower measured state; the same asset rings again inside COOLDOWN_MIN only on an escalation;
at most MAX_ALERTS_PER_DAY alerts per UTC day. The first pass after a deploy, and an asset coming back from
UNKNOWN, are recorded silently — a restart must not ring for everything at once. Memory is one
`system_settings` row (`early_move:memory`); a page render never writes it and never sends.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.services import snapshots as _S
from app.services.market_time import aware

log = logging.getLogger("brotherbot.early_move")

RULE = "early-move-v1"
TF = "15m"
QUIET, EARLY, PREPARING, BREAKOUT, MOVING, UNKNOWN = ("QUIET", "EARLY WATCH", "PREPARING", "BREAKOUT WATCH",
                                                      "MOVING", "UNKNOWN")
RANK = {UNKNOWN: -1, QUIET: 0, EARLY: 1, PREPARING: 2, BREAKOUT: 3, MOVING: 4}
ATTENTION_RANK = 1          # shown on the strip
# v5.290 — the ORDER the radar is read in. RANK stays the alert ladder (MOVING highest) and is untouched; this is
# only which row comes first. An early-move radar lists what is BEFORE a move first: on 17 Dec twelve MOVING rows
# filled the ten places of the strip and the three early ones sat behind "+3 more".
SHOW_ORDER = {BREAKOUT: 0, PREPARING: 1, EARLY: 2, MOVING: 3, QUIET: 4}
ALERT_RANK = 2              # Telegram on entry

PROX_ATR = 0.5              # a level this close to the last close is "nearby"
EQ_ATR = 0.15               # swing points this close to each other are "equal"
EQ_WINDOW = 96              # 24 trading hours of 15m bars
EQ_REACH_ATR = 3.0
EQ_MIN_GAP = 4              # bars between two swings counted as two
SWING = 3
VOL_RATIO = 1.3
MOVE_D8_PCT, MOVE_D20_PCT = 90.0, 95.0
CHANGE_BARS = 96
ASIA_MIN_BARS = 8
DAY_MAX_AGE_D = 4           # a prior-day candle older than this is not "the prior day"
FVG_WINDOW, FVG_REACH_ATR = 48, 1.5
PRE_MOVE = ("compression", "proximity", "buildup")

COOLDOWN_MIN = 180
MAX_ALERTS_PER_DAY = 30
FEED_KEPT = 200
SNAP_TTL_S = 120
MEM_KEY = "early_move:memory"

# Measured as WITNESSES for the cross-asset evidence, never listed as an asset to watch.
DRIVER_SYMBOLS = ("DXY", "VIX")
NOT_LISTED = ("DXY", "VIX", "US10Y", "US30Y")
INDICES = ("US100", "US30", "US500", "USA500", "NAS100", "GER40", "UK100", "JP225")
ENERGY = ("OIL", "USOIL", "UKOIL", "BRENT", "NGAS")
GROUP_DRIVERS = {"METALS": ("DXY",), "FX": ("DXY",), "CRYPTO": ("DXY",), "INDICES": ("VIX",), "STOCKS": ("US100",)}

AUTHORITY = ("attention only — not a signal, not an order, read by no engine; early-move-v1 thresholds are "
             "hand-set constants and are not validated")
EVIDENCE_LABEL = {"compression": "Volatility compression", "proximity": "Liquidity nearby",
                  "buildup": "Liquidity buildup", "momentum": "Momentum preparation",
                  "structure": "Market structure", "cross": "Cross-asset activity"}
EVIDENCE_ORDER = ("compression", "proximity", "buildup", "momentum", "structure", "cross")


def group_of(symbol: str) -> str:
    from app.services.market_time import is_single_stock, trades_weekend

    s = (symbol or "").upper()
    if s in ("GOLD", "SILVER") or s.startswith(("XAU", "XAG")):
        return "METALS"
    if s in INDICES:
        return "INDICES"
    if s in ENERGY:
        return "ENERGY"
    if s in NOT_LISTED:
        return "MACRO"
    if trades_weekend(s):
        return "CRYPTO"
    if is_single_stock(s):
        return "STOCKS"
    if len(s) == 6 and s.isalpha():
        return "FX"
    return "OTHER"


def _iso(ts) -> str | None:
    return aware(ts).isoformat() if ts is not None else None


def _ev(key: str, on, text: str, **extra) -> dict:
    return {"key": key, "label": EVIDENCE_LABEL[key], "on": on, "text": text, **extra}


def _fmt(v: float, symbol: str | None = None) -> str:
    """A price in the symbol's own decimals (services/precision), so a level reads as it does on every other page."""
    from app.services.precision import px

    return px(v, symbol)


# ── the six measurements (pure; closed bars, oldest first) ──────────────────────────────────────────────────

def _compression(m: dict) -> dict:
    from app.services.market_behaviour import COMP_R4_PCT, COMP_RVOL_PCT

    r4, rv, ratio = m.get("range4_pct"), m.get("rvol_pct"), m.get("atr_ratio")
    if r4 is None or rv is None or ratio is None:
        return _ev("compression", None, "not measured: the baseline has no range or volatility percentile")
    on = bool(r4 <= COMP_R4_PCT and rv <= COMP_RVOL_PCT and ratio < 1.0)
    return _ev("compression", on, f"range4 p{r4:.0f} · realised vol p{rv:.0f} · ATR14/ATR100 {ratio:.2f}"
               + ("" if on else f" (needs ≤ p{COMP_R4_PCT:.0f}, ≤ p{COMP_RVOL_PCT:.0f}, < 1.00)"))


def asia_range(bars: list) -> dict | None:
    """High / low of the last COMPLETED run of ASIA-labelled bars, and the index of the first bar after it."""
    from app.services.market_time import session_of

    tail = bars[-192:]
    off = len(bars) - len(tail)
    labels = [session_of(aware(b.ts)) for b in tail]
    end = None
    for i in range(len(tail) - 1, 0, -1):
        if labels[i] != "ASIA" and labels[i - 1] == "ASIA":
            end = i                                   # tail[end] is the first bar after the run
            break
    if end is None:
        return None
    start = end
    while start > 0 and labels[start - 1] == "ASIA":
        start -= 1
    run = tail[start:end]
    if len(run) < ASIA_MIN_BARS:
        return None
    if aware(tail[-1].ts) - aware(run[-1].ts) > timedelta(hours=20):
        return None                                   # yesterday's range is not "overnight" any more
    return {"hi": max(float(b.high) for b in run), "lo": min(float(b.low) for b in run), "after": off + end}


def _proximity(bars: list, atr: float, day: dict | None, symbol: str | None = None) -> dict:
    close = float(bars[-1].close)
    levels: list[tuple[str, float, str, int]] = []    # name, price, side, index of the first bar after it formed
    if day:
        edge = aware(day["ts"]) + timedelta(days=1)
        after = next((i for i, b in enumerate(bars) if aware(b.ts) >= edge), len(bars))
        levels += [("prior-day high", float(day["hi"]), "hi", after), ("prior-day low", float(day["lo"]), "lo", after)]
    asia = asia_range(bars)
    if asia:
        levels += [("Asia high", asia["hi"], "hi", asia["after"]), ("Asia low", asia["lo"], "lo", asia["after"])]
    if not levels:
        return _ev("proximity", None, "not measured: no prior-day candle and no completed Asia range stored")
    untaken = []
    for name, price, side, after in levels:
        later = bars[after:]
        taken = any((float(b.high) >= price) if side == "hi" else (float(b.low) <= price) for b in later)
        if not taken:
            untaken.append((abs(price - close) / atr, name, price))
    if not untaken:
        return _ev("proximity", False, "every prior-day and Asia level has already been traded through")
    d, name, price = min(untaken)
    where = "above" if price > close else "below"
    return _ev("proximity", bool(d <= PROX_ATR), f"{name} {_fmt(price, symbol)} is {d:.2f} ATR {where}"
               + ("" if d <= PROX_ATR else f" (nearby is ≤ {PROX_ATR} ATR)"),
               level=price, level_name=name, dist_atr=round(d, 2), side=where)


def _swings(win: list) -> tuple[list, list]:
    """Confirmed swing points, STRICT: the bar's high is above every other high of the 7-bar window. A tie is
    not a swing — on a flat market every bar ties with its neighbours and all of them would be "equal highs"."""
    highs, lows = [], []
    for i in range(SWING, len(win) - SWING):
        others = win[i - SWING:i] + win[i + 1:i + SWING + 1]
        if float(win[i].high) > max(float(c.high) for c in others):
            highs.append((i, float(win[i].high)))
        if float(win[i].low) < min(float(c.low) for c in others):
            lows.append((i, float(win[i].low)))
    return highs, lows


def _equal(points: list, win: list, tol: float, high: bool) -> tuple[float, int] | None:
    """The newest untaken cluster of ≥ 2 swing points within `tol`: (level, how many)."""
    best = None
    for a in range(len(points)):
        for b in range(a + 1, len(points)):
            (ia, pa), (ib, pb) = points[a], points[b]
            if ib - ia < EQ_MIN_GAP or abs(pa - pb) > tol:
                continue
            level = max(pa, pb) if high else min(pa, pb)
            span = win[ia:]
            if high and max(float(c.high) for c in span) > level:
                continue                              # traded through between or after them: no longer resting
            if not high and min(float(c.low) for c in span) < level:
                continue
            count = sum(1 for _, p in points if abs(p - level) <= tol)
            if best is None or ib > best[2]:
                best = (level, count, ib)
    return (best[0], best[1]) if best else None


def _buildup(bars: list, atr: float, symbol: str | None = None) -> dict:
    win = bars[-EQ_WINDOW:]
    close = float(win[-1].close)
    highs, lows = _swings(win)
    tol = EQ_ATR * atr
    found = []
    for high, pts, word in ((True, highs, "equal highs"), (False, lows, "equal lows")):
        got = _equal(pts, win, tol, high)
        if got and abs(got[0] - close) / atr <= EQ_REACH_ATR:
            found.append((abs(got[0] - close) / atr, word, got[0], got[1]))
    if not found:
        return _ev("buildup", False, f"no untaken equal highs or lows within {EQ_REACH_ATR:.0f} ATR "
                                     f"in the last {len(win)} bars")
    d, word, level, count = min(found)
    side = "above (buy-side)" if level > close else "below (sell-side)"
    return _ev("buildup", True, f"{word} ×{count} at {_fmt(level, symbol)}, {d:.2f} ATR {side}",
               level=level, dist_atr=round(d, 2))


def _momentum(bars: list, m: dict) -> dict:
    last4, prev20 = bars[-4:], bars[-24:-4]
    vols = [float(getattr(b, "volume", 0) or 0) for b in bars[-24:]]
    vr = None
    if len(prev20) == 20 and sum(vols[:20]) > 0:
        vr = (sum(vols[20:]) / 4) / (sum(vols[:20]) / 20)
    ups = sum(1 for b in last4 if float(b.close) > float(b.open))
    downs = sum(1 for b in last4 if float(b.close) < float(b.open))
    pos = m.get("close_pos_20")
    lean = None
    if pos is not None:
        lean = "UP" if (ups >= 3 and pos >= 0.67) else "DOWN" if (downs >= 3 and pos <= 0.33) else None
    vol_on = vr is not None and vr >= VOL_RATIO
    parts = [("tick volume not stored" if vr is None else f"tick volume {vr:.2f}× the prior 20 bars")]
    if lean:
        parts.append(f"{max(ups, downs)}/4 bars closing {lean.lower()}, close at {pos:.2f} of the 20-bar range")
    return _ev("momentum", bool(vol_on or lean), " · ".join(parts), lean=lean,
               vol_ratio=None if vr is None else round(vr, 2))


def _fvg_note(bars: list, atr: float, symbol: str | None = None) -> str:
    n = len(bars)
    close = float(bars[-1].close)
    best = None
    for i in range(max(1, n - FVG_WINDOW), n - 1):
        a, c = bars[i - 1], bars[i + 1]
        later = bars[i + 2:]
        if float(a.high) < float(c.low):              # gap up: unfilled while no later low reaches a.high
            lo, hi, kind = float(a.high), float(c.low), "bullish"
            if later and min(float(b.low) for b in later) <= lo:
                continue
        elif float(a.low) > float(c.high):
            lo, hi, kind = float(c.high), float(a.low), "bearish"
            if later and max(float(b.high) for b in later) >= hi:
                continue
        else:
            continue
        d = 0.0 if lo <= close <= hi else min(abs(close - lo), abs(close - hi)) / atr
        if d <= FVG_REACH_ATR and (best is None or d < best[0]):
            best = (d, kind, lo, hi)
    if not best:
        return ""
    return f" · unfilled {best[1]} gap {_fmt(best[2], symbol)}–{_fmt(best[3], symbol)}, {best[0]:.2f} ATR away"


def _structure(bars: list, atr: float, symbol: str | None = None) -> dict:
    from app.services import structure as _st

    st = _st.classify(bars[-60:])
    state = st["state"]
    lean = "UP" if state == _st.HH_HL else "DOWN" if state == _st.LH_LL else None
    if state == _st.UNKNOWN:
        return _ev("structure", None, f"not measured: {st.get('reason') or 'too few swings'}", lean=None, state=state)
    return _ev("structure", bool(lean), f"15m {state}" + _fvg_note(bars, atr, symbol), lean=lean, state=state)


def _unknown(symbol: str, reason: str, bars: int = 0, bar_ts=None, closed: bool = False) -> dict:
    return {"symbol": symbol, "group": group_of(symbol), "state": UNKNOWN, "rank": RANK[UNKNOWN], "closed": closed,
            "reason": reason, "bars": bars, "bar_ts": _iso(bar_ts), "moving": False, "direction": None,
            "direction_note": "", "evidence": [], "n_on": 0, "price": None, "price_text": "", "change_pct": None, "atr": None,
            "summary": reason}


def measure(symbol: str, bars: list, day: dict | None = None, now: datetime | None = None,
            fresh: bool | None = True) -> dict:
    """One asset from its own closed 15m bars. Pure; never raises. The cross-asset evidence and the final
    state are added by `decide`, which needs the other assets."""
    from app.services import market_state as _ms

    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    n = len(bars)
    try:
        ms = _ms.compute(bars, now, TF, fresh)
        if ms["state"] == _ms.UNKNOWN:
            return _unknown(symbol, ms.get("reason") or "not measured", n, bars[-1].ts if n else None)
        m = ms["measures"]
        atr = m.get("atr14")
        if not atr or atr <= 0:
            return _unknown(symbol, "ATR is zero — the bars do not move", n, bars[-1].ts)
        c = float(bars[-1].close)
        d8p, d20p = m.get("disp8_pct"), m.get("disp20_pct")
        c8, c20 = float(bars[-9].close), float(bars[-21].close)
        moving, move_dir, move_why = False, None, ""
        if d8p is not None and d8p >= MOVE_D8_PCT:
            moving, move_dir = True, ("UP" if c > c8 else "DOWN")
            move_why = f"{m['disp8']:.1f} ATR in 8 bars (p{d8p:.0f} of its own baseline)"
        elif d20p is not None and d20p >= MOVE_D20_PCT:
            moving, move_dir = True, ("UP" if c > c20 else "DOWN")
            move_why = f"{m['disp20']:.1f} ATR in 20 bars (p{d20p:.0f} of its own baseline)"
        change = None
        if n > CHANGE_BARS and float(bars[-1 - CHANGE_BARS].close) > 0:
            change = round((c / float(bars[-1 - CHANGE_BARS].close) - 1.0) * 100.0, 2)
        ev = [_compression(m), _proximity(bars, atr, day, symbol), _buildup(bars, atr, symbol), _momentum(bars, m),
              _structure(bars, atr, symbol)]
        return {"symbol": symbol, "group": group_of(symbol), "state": QUIET, "rank": 0, "reason": "",
                "bars": n, "bar_ts": _iso(bars[-1].ts), "moving": moving, "move_dir": move_dir,
                "move_why": move_why, "volatility": ms["state"], "direction": None, "direction_note": "",
                "evidence": ev, "n_on": 0, "price": c, "price_text": _fmt(c, symbol), "change_pct": change,
                "atr": atr, "summary": ""}
    except Exception as exc:                          # noqa: BLE001 — a state, never a crash
        return _unknown(symbol, f"fault: {type(exc).__name__}: {str(exc)[:100]}", n)


def related(symbol: str, universe: list[str]) -> list[str]:
    g = group_of(symbol)
    same = [s for s in universe if s != symbol and group_of(s) == g and g not in ("OTHER", "MACRO")]
    return same + [d for d in GROUP_DRIVERS.get(g, ()) if d in universe and d != symbol]


def decide(asset: dict, movers: list[dict]) -> dict:
    """Add the cross-asset evidence and settle the state. `movers`: related assets that are MOVING."""
    if asset["state"] == UNKNOWN:
        return asset
    a = dict(asset)
    ev = [e for e in a["evidence"] if e["key"] != "cross"]
    if a["moving"]:
        cross = _ev("cross", False, "this asset is itself moving")
    elif movers:
        cross = _ev("cross", True, " · ".join(f"{x['symbol']} moving {(x.get('move_dir') or '').lower()}"
                                             for x in movers[:3]))
    else:
        cross = _ev("cross", False, "no related market is moving")
    ev.append(cross)
    by = {e["key"]: e for e in ev}
    on = [k for k in EVIDENCE_ORDER if by[k]["on"] is True]
    pre = [k for k in on if k in PRE_MOVE]
    if a["moving"]:
        state = MOVING
    elif by["compression"]["on"] and by["proximity"]["on"]:
        state = BREAKOUT
    elif len(on) >= 3 and pre:
        state = PREPARING
    elif len(on) == 2 and pre:
        state = EARLY
    else:
        state = QUIET
    s_lean, m_lean = by["structure"].get("lean"), by["momentum"].get("lean")
    if state == MOVING:
        direction, note = a["move_dir"], "measured: the sign of the move"
    elif s_lean and m_lean and s_lean != m_lean:
        direction, note = None, "unconfirmed: structure and momentum disagree"
    elif s_lean:
        direction, note = s_lean, ("structure and momentum agree" if m_lean else "structure only")
    else:
        direction, note = None, "unconfirmed: structure is not directional"
    if state == MOVING:
        summary = f"already moving {direction.lower()} · {a['move_why']}"
    elif on:
        summary = " · ".join(EVIDENCE_LABEL[k].lower() for k in on)
    else:
        summary = "no evidence on"
    a.update(evidence=ev, n_on=len(on), state=state, rank=RANK[state], direction=direction,
             direction_note=note, summary=summary)
    return a


def board(measured: dict[str, dict], now: datetime | None = None) -> dict:
    """Pure: every measured symbol → the radar. Drivers are witnesses and are not listed."""
    now = aware(now) if now else datetime.now(timezone.utc)
    universe = list(measured)
    assets, unknown = [], []
    for sym in sorted(universe):
        if sym in NOT_LISTED:
            continue
        movers = [measured[r] for r in related(sym, universe) if measured[r].get("moving")]
        a = decide(measured[sym], movers)
        (unknown if a["state"] == UNKNOWN else assets).append(a)
    assets.sort(key=lambda a: (SHOW_ORDER.get(a["state"], 9), -a["n_on"], -abs(a["change_pct"] or 0.0), a["symbol"]))
    return {"rule": RULE, "tf": TF, "as_of": now.isoformat(), "assets": assets,
            "unknown": [{"symbol": u["symbol"], "reason": u["reason"], "bar_ts": u["bar_ts"],
                         "closed": bool(u.get("closed"))} for u in unknown],
            "closed": sum(1 for u in unknown if u.get("closed")),
            "attention": [a["symbol"] for a in assets if a["rank"] >= ATTENTION_RANK],
            "measured": len(assets), "authority": AUTHORITY,
            "thresholds": {"prox_atr": PROX_ATR, "eq_atr": EQ_ATR, "eq_window": EQ_WINDOW, "vol_ratio": VOL_RATIO,
                           "move_d8_pct": MOVE_D8_PCT, "move_d20_pct": MOVE_D20_PCT,
                           "cooldown_min": COOLDOWN_MIN, "max_alerts_per_day": MAX_ALERTS_PER_DAY}}


# ── the database side ──────────────────────────────────────────────────────────────────────────────────────

_MEASURE_CACHE: dict = {}       # symbol → (key, asset): a closed bar does not change, so neither does its reading


def _prior_day(db: Session, symbol: str, now: datetime, ref: datetime) -> dict | None:
    from app.models.trading import Candle
    from app.services.market_time import closed_only

    rows = (db.query(Candle.ts, Candle.high, Candle.low).filter(Candle.symbol == symbol, Candle.tf == "1d")
            .order_by(Candle.ts.desc()).limit(3).all())
    rows.reverse()
    rows = closed_only(rows, "1d", now)
    if not rows:
        return None
    d = rows[-1]
    if ref - (aware(d.ts) + timedelta(days=1)) > timedelta(days=DAY_MAX_AGE_D):
        return None                                   # a stale level is not the prior day's level
    return {"hi": float(d.high), "lo": float(d.low), "ts": aware(d.ts)}


def measure_symbol(db: Session, symbol: str, now: datetime | None = None) -> dict:
    from app.models.trading import Candle
    from app.services.bar_clock import bar_age
    from app.services.market_state import BASELINE_BARS
    from app.services.market_time import closed_only, market_reference_time, market_status
    from app.services.scanner import STALE_BARS

    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    cols = (Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close, Candle.volume)
    head = (db.query(Candle.ts).filter(Candle.symbol == symbol, Candle.tf == TF)
            .order_by(Candle.ts.desc()).limit(3).all())
    head = closed_only(list(reversed(head)), TF, now)
    if not head:
        return _unknown(symbol, "no closed 15m candle stored")
    newest = aware(head[-1].ts)
    mkt = market_status(symbol, now)
    if not mkt["open"]:
        # v5.292 — Shyam, 22 Dec 2026: "Asset radar do not understand weekend or market closed". The market clock
        # below FREEZES at Friday's close, so Friday's last bar stayed "fresh" and its stage was shown, as now, until
        # Sunday night. A closed market cannot be early, preparing or moving: it is not measured, and it says why.
        return _unknown(symbol, f"market closed — weekend; reopens in about {mkt['reopens_in']} (approximate). The newest "
                                f"closed 15m bar opened {newest:%d %b %H:%M} UTC: a reading at the close is not a reading now",
                        bar_ts=newest, closed=True)
    ref = market_reference_time(symbol, now)
    clock = bar_age(newest, TF, ref, stale_bars=STALE_BARS)
    if not clock["fresh"]:
        return _unknown(symbol, "bars are stale on the market clock — "
                                f"the newest closed 15m bar opened {newest:%d %b %H:%M} UTC", bar_ts=newest)
    day = _prior_day(db, symbol, now, ref)
    key = (newest, day["ts"] if day else None)
    hit = _MEASURE_CACHE.get(symbol)
    if hit and hit[0] == key:
        return hit[1]
    rows = (db.query(*cols).filter(Candle.symbol == symbol, Candle.tf == TF)
            .order_by(Candle.ts.desc()).limit(BASELINE_BARS + 2).all())
    rows.reverse()
    rows = closed_only(rows, TF, now)
    asset = measure(symbol, rows, day, now, True)
    _MEASURE_CACHE[symbol] = (key, asset)
    return asset


def build(db: Session, now: datetime | None = None) -> dict:
    """The radar from stored candles: every symbol the platform holds 15m candles for."""
    from app.services.desk import tracked_symbols

    now = aware(now) if now else datetime.now(timezone.utc)
    measured = {}
    for sym in tracked_symbols(db):
        try:
            measured[sym] = measure_symbol(db, sym, now)
        except Exception as exc:                      # noqa: BLE001 — one symbol never takes the radar down
            db.rollback()
            measured[sym] = _unknown(sym, f"fault: {type(exc).__name__}: {str(exc)[:100]}")
    return board(measured, now)


SNAP = _S.register(_S.Snapshot("early-move", lambda db: build(db), ttl_s=SNAP_TTL_S, warm_in_sweep=True))


# ── memory, the transition rule and Telegram (sweeper only) ─────────────────────────────────────────────────

def _mem_load(db: Session) -> dict:
    from app.models.platform import SystemSetting

    row = db.query(SystemSetting).filter_by(key=MEM_KEY).first()
    try:
        mem = json.loads(row.value) if row and row.value else {}
    except Exception:                                 # noqa: BLE001 — an unreadable row is an empty memory
        mem = {}
    mem.setdefault("symbols", {})
    mem.setdefault("feed", [])
    mem.setdefault("seeded", False)
    mem.setdefault("day", "")
    mem.setdefault("sent_today", 0)
    mem.setdefault("last_as_of", "")
    return mem


def _mem_store(db: Session, mem: dict) -> None:
    from app.models.platform import SystemSetting

    payload = json.dumps(mem, default=str)
    row = db.query(SystemSetting).filter_by(key=MEM_KEY).first()
    if row is None:
        db.add(SystemSetting(key=MEM_KEY, value=payload))
    else:
        row.value = payload


def format_alert(a: dict) -> tuple[str, str]:
    icon = {MOVING: "🚀", BREAKOUT: "🎯", PREPARING: "🟡"}.get(a["state"], "📡")
    title = f"{icon} SIGNALMESH RADAR — {a['symbol']} · {a['state']}"
    on = [e for e in a["evidence"] if e["on"] is True]
    lines = []
    if a["state"] == MOVING:
        lines.append(f"Already moving {(a['direction'] or '').lower()}: {a['move_why']}. This is not early.")
    lines.append(f"Evidence {a['n_on']}/6" + (":" if on else ""))
    lines += [f"• {e['label']}: {e['text']}" for e in on]
    lines.append("Direction: " + (f"{a['direction']} ({a['direction_note']})" if a["direction"]
                                  else a["direction_note"]))
    chg = "" if a["change_pct"] is None else f" · last {CHANGE_BARS} bars {a['change_pct']:+.2f}%"
    lines.append(f"Price {_fmt(a['price'], a['symbol'])}{chg} · 15m bar {str(a['bar_ts'])[:16].replace('T', ' ')} UTC")
    lines.append("ATTENTION ONLY — not a signal, not an order. early-move-v1, thresholds not validated.")
    return title, "\n".join(lines)


def _fan_out(db: Session, title: str, body: str) -> int:
    from app.models.user import User
    from app.services.notify import notify_user

    n = 0
    for u in db.query(User).filter_by(is_banned=False, is_suspended=False, approval_status="APPROVED").all():
        notify_user(db, u.id, "early_move", title, body, telegram_event="early_move", commit=False)
        n += 1
    return n


def reconcile(db: Session, b: dict, now: datetime | None = None) -> dict:
    """Apply the transition rule to one radar. The ONLY writer of the memory row and the ONLY sender."""
    now = aware(now) if now else datetime.now(timezone.utc)
    mem = _mem_load(db)
    out = {"changes": 0, "alerts": 0, "capped": 0, "seeded": False}
    today = now.strftime("%Y-%m-%d")
    if mem["day"] != today:
        mem["day"], mem["sent_today"] = today, 0
    first = not mem["seeded"]
    current = {a["symbol"]: a for a in b.get("assets", [])}
    for u in b.get("unknown", []):
        if u.get("closed"):
            continue                                  # v5.292 — a closed market is not a transition: its memory waits for the reopen,
                                                      # so a market that opens already moving still rings, and one that reopens as it closed does not
        current[u["symbol"]] = {"symbol": u["symbol"], "state": UNKNOWN, "rank": RANK[UNKNOWN]}
    for sym, a in current.items():
        prev = mem["symbols"].get(sym)
        state, rank = a["state"], a["rank"]
        if prev is None:
            mem["symbols"][sym] = {"state": state, "since": now.isoformat(), "last_alert_rank": -1,
                                   "last_alert_at": None}
            continue
        if state == prev["state"]:
            continue
        prev_state = prev["state"]
        prev.update(state=state, since=now.isoformat())
        if state == UNKNOWN or prev_state == UNKNOWN or first:
            continue                                  # recorded silently: nothing measured on one side
        prev_rank = RANK.get(prev_state, 0)
        alerted, capped = False, False
        if rank >= ALERT_RANK and rank > prev_rank:
            last_at = prev.get("last_alert_at")
            cooled = (not last_at or rank > int(prev.get("last_alert_rank", -1))
                      or now - aware(datetime.fromisoformat(last_at)) > timedelta(minutes=COOLDOWN_MIN))
            if cooled and mem["sent_today"] >= MAX_ALERTS_PER_DAY:
                capped = True
                out["capped"] += 1
            elif cooled:
                title, body = format_alert(a)
                _fan_out(db, title, body)
                prev.update(last_alert_rank=rank, last_alert_at=now.isoformat())
                mem["sent_today"] += 1
                alerted = True
                out["alerts"] += 1
        if max(rank, prev_rank) >= ATTENTION_RANK:
            mem["feed"].append({"ts": now.isoformat(), "symbol": sym, "from": prev_state, "to": state,
                                "price": a.get("price"), "price_text": a.get("price_text", ""), "n_on": a.get("n_on"), "direction": a.get("direction"),
                                "summary": a.get("summary", ""), "telegram": alerted, "capped": capped})
            out["changes"] += 1
    mem["feed"] = mem["feed"][-FEED_KEPT:]
    if first:
        mem["seeded"], out["seeded"] = True, True
    mem["last_as_of"] = b.get("as_of", "")
    _mem_store(db, mem)
    db.commit()
    return out


def sweep(db: Session) -> dict:
    """One sweeper pass: reconcile the newest radar once. Failures stay inside this stage."""
    try:
        b = SNAP.cached(db)
        if b is None:
            return {"state": "no radar yet"}
        if b.get("snap_age_s", 0) > 2 * SNAP_TTL_S:
            return {"state": "radar stale — nothing reconciled"}      # a stale radar never rings
        if _mem_load(db)["last_as_of"] == b.get("as_of"):
            return {"state": "already reconciled"}
        return reconcile(db, b)
    except Exception as exc:                          # noqa: BLE001 — a stage, never the sweeper down
        db.rollback()
        log.exception("early-move sweep failed")
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}


# ── read models for the strip, the page and the API (read-only) ─────────────────────────────────────────────

def view(db: Session, feed_n: int = 40) -> dict:
    """The radar as a reader gets it: the snapshot with its age, the state each asset has held since, and the
    transition feed. A radar older than twice its TTL lists NO attention (Freshness Law)."""
    b = SNAP.cached(db)
    if b is None:
        st = SNAP.status()
        return {"rule": RULE, "radar_state": st["state"], "error": st.get("error", ""), "assets": [],
                "unknown": [], "closed": 0, "attention": [], "measured": 0, "feed": [], "authority": AUTHORITY,
                "snap_age_s": None, "as_of": None}
    mem = _mem_load(db)
    stale = b.get("snap_age_s", 0) > 2 * SNAP_TTL_S
    out = dict(b)
    out["assets"] = [{**a, "since": (mem["symbols"].get(a["symbol"]) or {}).get("since")}
                     for a in b.get("assets", [])]
    out["radar_state"] = "STALE" if stale else "LIVE"
    if stale:
        out["attention"] = []
    out["feed"] = list(reversed(mem["feed"][-feed_n:]))
    out["alerts_today"] = mem["sent_today"] if mem["day"] == datetime.now(timezone.utc).strftime("%Y-%m-%d") else 0
    return out


def strip(db: Session) -> dict:
    """The small payload every page polls."""
    v = view(db, feed_n=8)
    rows = [{"symbol": a["symbol"], "state": a["state"], "rank": a["rank"], "direction": a["direction"],
             "n_on": a["n_on"], "summary": a["summary"], "change_pct": a["change_pct"], "since": a.get("since")}
            for a in v["assets"] if a["symbol"] in set(v["attention"])]
    return {"rule": RULE, "radar_state": v["radar_state"], "as_of": v["as_of"], "snap_age_s": v["snap_age_s"],
            "attention": rows, "watching": len(rows), "measured": v["measured"], "unknown": len(v["unknown"]),
            "closed": sum(1 for u in v["unknown"] if u.get("closed")),
            "feed": v["feed"], "authority": AUTHORITY}
