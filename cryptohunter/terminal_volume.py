"""CRYPTO HUNTER TERMINAL — Volume Profile and Anchored VWAP (v5.300). A read model and nothing else.

Plan `docs/CRYPTO_STUDIES_PLAN.md`, studies 5.3 and 5.4: both are MEASUREMENTS. They say where volume traded and what
the average traded price since a moment is. They are levels, not setups: no entry, no stop, no target, no verdict,
and no rule of the scanner reads them. Computed when asked from stored CLOSED Binance candles; stored nowhere.

WHAT IS EXACT AND WHAT IS NOT — printed on the screen, not only here:
- ANCHORED VWAP: the line is EXACT at every bar close. Each stored candle carries the exchange's own traded quote
  volume (USDT) and base volume, so VWAP since the anchor = sum of quote volume / sum of base volume. The BANDS are
  not exact: the spread is measured between the bars' own average prices (each bar's quote volume / base volume),
  volume-weighted. Trades inside one bar are not seen, so the bands are NARROWER than trade-level bands.
- VOLUME PROFILE: an APPROXIMATION. A candle says how much traded, not at which prices: each bar's quote volume is
  spread evenly over that bar's low-to-high range. The profile is built from the FINEST stored bars that cover the
  whole window (5m at best; 1m candles are not stored). The P1 research measured this method for 1m bars only (a
  median 96.6 % of volume in the right row against trade data on 30 pair-days); for the bars used here the error is
  NOT MEASURED, and the screen says which bars were used.

REFUSED RATHER THAN GUESSED: an anchor that is not the opening time of a stored bar of the timeframe, an anchor
older than the stored bars, a hole in the bars after the anchor (a sum across a hole is not a sum), a bar without a
stored volume. Each gives NOT AVAILABLE with its reason and no line — never a shorter VWAP under the same name.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from cryptohunter.clock import TF_MINUTES, aware, candle_close
from cryptohunter.models import ChCandle
from cryptohunter.terminal import DEFAULT_BARS, MAX_BARS, TIMEFRAMES, clean_symbol

RULE = "crypto_hunter-terminal-volume-v1"
ROWS = 40                         # plan 5.4 start value
VALUE_AREA = 0.70                 # plan 5.4 start value
MAX_READ = 12000                  # the most bars one profile or one anchored line reads
MAX_ANCHORS = 4
PROFILES = ("visible", "day", "week")
CALENDAR = ("day", "week", "month")
ANCHOR_LABEL = {"day": "UTC day", "week": "UTC week (Monday)", "month": "UTC month", "bar": "the bar you chose"}
PROFILE_LABEL = {"visible": "the bars on the chart", "day": "UTC day", "week": "UTC week (Monday)"}
VP_NOTE = ("APPROXIMATE: each bar's traded quote volume is spread evenly over that bar's low-to-high range. Measured in P1 for 1m bars only; "
           "for the bars used here the error is NOT MEASURED. A level, not a setup: no entry. UNTESTED.")
AVWAP_NOTE = ("The line is exact at each bar close (exchange quote volume / base volume since the anchor). The bands are volume-weighted deviations "
              "between the bars' own average prices: narrower than trade-level bands. A level, not a setup: no entry. UNTESTED.")


# ── the arithmetic (pure) ───────────────────────────────────────────────

def calendar_start(kind: str, now: datetime) -> datetime:
    """00:00 UTC of this day, of this week's Monday, or of the first of this month."""
    now = aware(now).astimezone(timezone.utc)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if kind == "day":
        return day
    if kind == "week":
        return day - timedelta(days=day.weekday())
    if kind == "month":
        return day.replace(day=1)
    raise ValueError(kind)


def profile(candles: list, rows: int = ROWS, value_area: float = VALUE_AREA) -> dict | None:
    """Quote volume by price: `rows` equal price rows between the lowest low and the highest high; each bar's quote
    volume shared among the rows its own range overlaps, in proportion to the overlap (a bar with no range goes whole
    into its row). Point of control = the row with the most volume (the LOWER one on a tie). Value area: from the point
    of control outward, each step takes the neighbouring row with more volume (the UPPER one on a tie) until at least
    `value_area` of all volume is inside. None when no bar has a volume or the prices have no range."""
    use = [c for c in candles if c.quote_volume is not None and c.quote_volume > 0 and c.high is not None and c.low is not None]
    if not use or rows < 1:
        return None
    lo, hi = min(c.low for c in use), max(c.high for c in use)
    if not hi > lo:
        return None
    step = (hi - lo) / rows
    vols = [0.0] * rows
    for c in use:
        if c.high <= c.low:
            vols[min(rows - 1, max(0, int((c.low - lo) / step)))] += c.quote_volume
            continue
        a, b = max(0, int((c.low - lo) / step)), min(rows - 1, int((c.high - lo) / step))
        span = c.high - c.low
        for i in range(a, b + 1):
            overlap = min(c.high, lo + (i + 1) * step) - max(c.low, lo + i * step)
            if overlap > 0:
                vols[i] += c.quote_volume * overlap / span
    total = sum(vols)
    if total <= 0:
        return None
    poc = max(range(rows), key=lambda i: (vols[i], -i))
    a = b = poc
    inside = vols[poc]
    while inside < value_area * total and (a > 0 or b < rows - 1):
        up = vols[b + 1] if b < rows - 1 else -1.0
        down = vols[a - 1] if a > 0 else -1.0
        if up >= down:
            b += 1
            inside += up
        else:
            a -= 1
            inside += down
    return {"low": lo, "high": hi, "step": step, "rows": [round(v, 2) for v in vols], "total": total, "poc_row": poc,
            "poc": lo + (poc + 0.5) * step, "val": lo + a * step, "vah": lo + (b + 1) * step, "va_rows": [a, b], "va_share": inside / total}


def anchored_vwap(candles: list) -> list[dict]:
    """One point per bar, from the first bar on: VWAP = sum(quote volume) / sum(base volume); sd = the volume-weighted
    standard deviation of the bars' own average prices about it. Raises ValueError on a bar without a traded volume
    figure (None): the caller refuses the line. A bar in which nothing traded (volume 0) adds nothing and keeps the value."""
    out, sq, sb, sp2 = [], 0.0, 0.0, 0.0
    for c in candles:
        if c.quote_volume is None or c.volume is None:
            raise ValueError("a bar without a stored volume")
        if c.volume > 0:
            p = c.quote_volume / c.volume
            sq += c.quote_volume
            sb += c.volume
            sp2 += c.volume * p * p
        if sb <= 0:
            out.append({"vwap": None, "sd": None})
            continue
        v = sq / sb
        out.append({"vwap": v, "sd": max(0.0, sp2 / sb - v * v) ** 0.5})
    return out


# ── the request ─────────────────────────────────────────────────────────

def parse_anchors(text: str | None) -> list[dict]:
    """"day,week,t:1798200000" -> anchors. Bounded, never corrected: an item that cannot be read is an error."""
    out, seen = [], set()
    for raw in (text or "").split(","):
        key = raw.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        if len(out) >= MAX_ANCHORS:
            break
        if key in CALENDAR:
            out.append({"key": key, "kind": key})
        elif key.startswith("t:") and key[2:].isdigit() and len(key) <= 14:
            out.append({"key": key, "kind": "bar", "t": int(key[2:])})
        else:
            out.append({"key": key[:24], "kind": None, "error": "unknown anchor"})
    return out


# ── the reader ──────────────────────────────────────────────────────────

def _closed(db: Session, symbol: str, tf: str, start: datetime, now: datetime, limit: int) -> list:
    step = timedelta(minutes=TF_MINUTES[tf])
    rows = (db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time >= start, ChCandle.open_time <= now - step)
            .order_by(ChCandle.open_time.asc()).limit(limit + 1).all())
    return [r for r in rows if candle_close(r.open_time, tf) <= now]


def _holes(rows: list, tf: str) -> int:
    step = timedelta(minutes=TF_MINUTES[tf])
    return sum(1 for i in range(1, len(rows)) if aware(rows[i].open_time) - aware(rows[i - 1].open_time) != step)


def _iso(dt: datetime) -> str:
    return aware(dt).astimezone(timezone.utc).isoformat()


def _profile(db: Session, symbol: str, tf: str, kind: str, shown: list, now: datetime) -> dict:
    base = {"kind": kind, "label": PROFILE_LABEL[kind], "rows_n": ROWS, "value_area_pct": VALUE_AREA * 100, "unit": "USDT (traded quote volume)", "note": VP_NOTE}
    if kind == "visible":
        if not shown:
            return {**base, "error": "no stored candles"}
        start, end = aware(shown[0].open_time), candle_close(shown[-1].open_time, tf)
    else:
        start, end = calendar_start(kind, now), aware(now)
    base.update({"from": _iso(start), "to": _iso(end)})
    used, src, why = None, None, []
    for cand in TIMEFRAMES[:TIMEFRAMES.index(tf) + 1]:        # the finest stored bars that cover the whole window; never rougher than the chart's own
        if (end - start) / timedelta(minutes=TF_MINUTES[cand]) > MAX_READ:
            why.append("%s: more than %d bars" % (cand, MAX_READ))
            continue
        rows = [r for r in _closed(db, symbol, cand, start, now, MAX_READ) if candle_close(r.open_time, cand) <= end]
        if not rows:
            why.append("%s: no stored bar in the window" % cand)
            continue
        if aware(rows[0].open_time) != start:
            why.append("%s: no stored bar opens at the start of the window (first %sZ)" % (cand, _iso(rows[0].open_time)[:16]))
            continue
        used, src = rows, cand
        break
    if used is None:
        return {**base, "error": "NOT AVAILABLE — " + ("; ".join(why) or "no stored bars")}
    p = profile(used)
    if p is None:
        return {**base, "error": "NOT AVAILABLE — the bars in the window carry no traded volume or no price range"}
    holes = _holes(used, src)
    sources = sorted({(r.source or "") for r in used})
    return {**base, **p, "built_from": src, "bars": len(used), "holes": holes, "first_bar": _iso(used[0].open_time), "last_close": _iso(candle_close(used[-1].open_time, src)),
            "source": ", ".join(s for s in sources if s) or "NONE", "test_data": "synthetic" in sources,
            "skipped": why, "partial": ("%d hole%s in the %s bars: the volume of the missing bars is NOT in this profile" % (holes, "" if holes == 1 else "s", src)) if holes else ""}


def _anchor(db: Session, symbol: str, tf: str, a: dict, shown: list, now: datetime) -> dict:
    if a.get("error"):
        return {"key": a["key"], "kind": a.get("kind"), "error": a["error"], "points": []}
    start = calendar_start(a["kind"], now) if a["kind"] in CALENDAR else datetime.fromtimestamp(a["t"], tz=timezone.utc)
    base = {"key": a["key"], "kind": a["kind"], "label": "AVWAP " + ANCHOR_LABEL[a["kind"]], "anchor": _iso(start), "note": AVWAP_NOTE, "points": []}
    if start > aware(now):
        return {**base, "error": "NOT AVAILABLE — the anchor is in the future"}
    if (aware(now) - start) / timedelta(minutes=TF_MINUTES[tf]) > MAX_READ:
        return {**base, "error": "NOT AVAILABLE on %s — more than %d bars since the anchor; choose a higher timeframe" % (tf, MAX_READ)}
    rows = _closed(db, symbol, tf, start, now, MAX_READ)
    if not rows:
        return {**base, "error": "NOT AVAILABLE — no closed %s bar since the anchor yet" % tf}
    if aware(rows[0].open_time) != start:
        older = db.query(ChCandle.id).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time < start).first() is not None
        return {**base, "error": ("NOT AVAILABLE — no stored %s bar opens at the anchor (not a bar of this timeframe, or a hole there)" % tf) if older else
                                 ("NOT AVAILABLE — the stored %s bars begin %sZ, after the anchor" % (tf, _iso(rows[0].open_time)[:16].replace("T", " ")))}
    if _holes(rows, tf):
        return {**base, "error": "NOT AVAILABLE — a hole in the stored %s bars after the anchor (a sum across a hole is not a sum)" % tf}
    try:
        pts = anchored_vwap(rows)
    except ValueError as e:
        return {**base, "error": "NOT AVAILABLE — " + str(e)}
    first = int(aware(shown[0].open_time).timestamp()) if shown else 0
    out = [{"time": int(aware(r.open_time).timestamp()), "vwap": p["vwap"], "sd": p["sd"]} for r, p in zip(rows, pts)
           if p["vwap"] is not None and int(aware(r.open_time).timestamp()) >= first]
    return {**base, "bars": len(rows), "points": out, "last": out[-1] if out else None, "test_data": any((r.source or "") == "synthetic" for r in rows)}


def volume(db: Session, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS, profile_kind: str = "", anchors: str = "") -> dict:
    """The Volume Profile and the anchored VWAPs asked for, for one pair on one timeframe. Read-only; kept nowhere."""
    symbol = clean_symbol(symbol)
    now = aware(now)
    bars = max(1, min(int(bars or DEFAULT_BARS), MAX_BARS))
    out = {"rule": RULE, "symbol": symbol, "tf": tf, "as_of": now.isoformat(), "executable": False, "tested": False, "profile": None, "anchors": []}
    if tf not in TIMEFRAMES or not symbol:
        return {**out, "error": "unknown timeframe" if symbol else "no such pair"}
    step = timedelta(minutes=TF_MINUTES[tf])
    shown = (db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - step)
             .order_by(ChCandle.open_time.desc()).limit(bars).all())            # the bars the chart draws: same reader, same cut
    shown.reverse()
    shown = [r for r in shown if candle_close(r.open_time, tf) <= now]
    kind = (profile_kind or "").strip().lower()
    if kind:
        out["profile"] = _profile(db, symbol, tf, kind, shown, now) if kind in PROFILES else {"kind": kind[:16], "error": "unknown profile"}
    out["anchors"] = [_anchor(db, symbol, tf, a, shown, now) for a in parse_anchors(anchors)]
    return out
