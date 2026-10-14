"""🔬 SOURCE PARITY — Pine V18 versus the MT5 EA, per symbol, timeframe and
bar, over the rows BOTH sensors posted (source-parity-v1, Shyam's
architecture order of 2026-10-14, §3).

What this can and cannot do, said plainly:
- It compares what each sensor SENT: direction, family, entry, SL, TP1,
  TP2, R:R, grade, score, fire time, version, feed symbol. That is the
  only record of either sensor the platform holds. It cannot see Pine's
  bars, inputs or intermediate values (TradingView exposes none of them
  outside the alert payload) and it cannot read the EA's source (it is
  not in any repository this platform owns). A full-ladder audit (feed →
  bars → formulas) needs per-bar exports from both sides, which §3 of
  docs/ARCHITECTURE_DECISION_LAYERS_2026-10-14.md specifies.
- A Pine alert that never arrived (the 2026-10-02 expiry, the 20-alert
  cap) is a MISSING row, not a mismatch: the audit counts it on its own
  line and never manufactures a Pine signal from an EA one.

PAIRING. A Pine row (arm v18/v7 by the ingest, `pine_ver` present, not the
session caller) and an MT5 row (arm `mt5`) pair when they share the
canonical symbol and timeframe and their BAR keys agree. Pine's bar key is
the bar OPEN in its signal_id (`SS-BUY-yyyyMMddHHmmss`, `PB-…`); the EA's
is `bar_ts` when it sends one, else the bar that had just CLOSED at
`fired_at` (the EA stamps TimeCurrent, UTC+3, so a whole-hour skew is
tried and recorded as class B when it is what pairs them).

CLASSES (one per mismatched field; a pair may carry several):
  A  data/feed       the feed symbols differ (OANDA:XAUUSD vs the broker's
                     XAUUSD) and a price level differs — the bars are not
                     the same bars; cannot be separated from C without OHLC
  B  timing          paired only through a bar shift or the +3 h skew
  C  formula         same feed prefix, same version, a level differs beyond
                     the pairing tolerance — formula or implementation
  D  configuration   versions differ (Pine 18.13 live vs EA "18.12")
  E  expected        a field one platform never emits (score, vetoes, event)
  F  unexplained     same bar, same feed, same version, direction or family
                     differ — a defect until explained
Read-only. Nothing here changes either implementation (§3: "do not change
either implementation until we can identify the cause").
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import Signal
from app.services.market_time import aware

RULE = "source-parity-v1"
SYMBOLS = ("GOLD", "SILVER", "US100")
PRICE_TOL_FRAC = 0.0005          # 5 bp of price: inside it two levels are "the same level"
VERIFIED_N = 20                  # Evidence Law floor for a VERIFIED word
SKEW_HOURS = (0, 3, 2, -3, -2)   # EA TimeCurrent is UTC+3 (UTC+2 in winter)
FEED_PREFIXES = ("OANDA:", "TVC:", "FX:", "FOREXCOM:", "PEPPERSTONE:", "ICMARKETS:", "CAPITALCOM:", "FXCM:")
_TS_RE = re.compile(r"(\d{14})$")


def _tf_min(tf) -> int | None:
    s = str(tf or "").strip().lower()
    if not s:
        return None
    if s.endswith("m"):
        s = s[:-1]
    if s.endswith("h"):
        return int(float(s[:-1]) * 60)
    if s in ("d", "1d"):
        return 1440
    try:
        return int(float(s))
    except ValueError:
        return None


def _bar_from_signal_id(sid: str | None) -> datetime | None:
    m = _TS_RE.search(str(sid or ""))
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _floor(ts: datetime, tf_min: int) -> datetime:
    ts = aware(ts)
    secs = tf_min * 60
    epoch = int(ts.timestamp())
    return datetime.fromtimestamp(epoch - epoch % secs, tz=timezone.utc)


def _closed_bar(fired: datetime, tf_min: int) -> datetime:
    """The OPEN time of the bar that had just closed when the sensor fired.
    Both sensors fire at or just after a bar close: a fire on the grid or
    inside the first half of the next bar belongs to the bar before it;
    a fire late inside a bar (intrabar) belongs to that bar."""
    f = _floor(fired, tf_min)
    offset = (aware(fired) - f).total_seconds()
    return f - timedelta(minutes=tf_min) if offset < tf_min * 30 else f


def _epoch_dt(v) -> datetime | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x > 1e12:
        x /= 1000.0
    return datetime.fromtimestamp(x, tz=timezone.utc)


def _f(v):
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


def _family(rp: dict) -> str:
    t = str(rp.get("type") or "").upper()
    s = str(rp.get("signal") or "").upper()
    if t in ("PULLBACK", "SMART_SCALP", "MANUAL_GATE"):
        return t
    if s in ("PULLBACK", "SMART_SCALP"):
        return s
    return t or s or "UNKNOWN"


def _is_pine(sig: Signal) -> bool:
    from app.services.routes import _is_pine as pine

    return pine(sig.raw_payload or {}, sig.system or "")


def _row(sig: Signal, side: str) -> dict:
    rp = sig.raw_payload or {}
    tfm = _tf_min(sig.tf or rp.get("tf"))
    fired = _epoch_dt(rp.get("fired_at")) or aware(sig.fired_at) if sig.fired_at else _epoch_dt(rp.get("fired_at"))
    if side == "pine":
        bar = _bar_from_signal_id(rp.get("pine_signal_id") or sig.signal_id) or (_closed_bar(fired, tfm) if fired and tfm else None)
    else:
        bts = _epoch_dt(rp.get("bar_ts"))
        bar = bts or (_closed_bar(fired, tfm) if fired and tfm else None)
    feed = str(rp.get("symbol") or sig.symbol or "")
    return {"id": sig.id, "signal_id": sig.signal_id, "symbol": sig.symbol, "tf": tfm, "bar": bar, "fired": fired,
            "feed_symbol": feed, "feed_prefix": next((p for p in FEED_PREFIXES if feed.upper().startswith(p)), ""),
            "direction": (sig.direction or rp.get("direction") or "").upper(), "family": _family(rp),
            "entry": _f(sig.entry if sig.entry is not None else rp.get("entry")), "sl": _f(sig.sl if sig.sl is not None else rp.get("sl")),
            "tp1": _f(sig.tp1 if sig.tp1 is not None else rp.get("tp1", rp.get("tp"))), "tp2": _f(sig.tp2 if sig.tp2 is not None else rp.get("tp2")),
            "rr": _f(sig.rr if sig.rr is not None else rp.get("rr")), "grade": str(sig.grade or rp.get("grade") or ""),
            "score": _f(rp.get("score")), "version": str(rp.get("pine_ver") or ""), "event": rp.get("event"),
            "created_at": aware(sig.created_at) if sig.created_at else None}


def _price_same(a, b, ref) -> bool | None:
    if a is None or b is None:
        return None
    return abs(a - b) <= max(abs(ref or a or 1.0) * PRICE_TOL_FRAC, 1e-9)


def compare_pair(p: dict, m: dict, skew_h: int) -> list[dict]:
    """The field-by-field mismatch log for one paired bar, classified."""
    log = []
    same_feed = (not p["feed_prefix"]) or (p["feed_prefix"] in ("ICMARKETS:", "PEPPERSTONE:"))
    same_version = bool(p["version"] and m["version"] and p["version"] == m["version"])
    head = {"symbol": p["symbol"], "tf": p["tf"], "bar": p["bar"].isoformat() if p["bar"] else None,
            "pine_id": p["signal_id"], "mt5_id": m["signal_id"], "pine_version": p["version"], "mt5_version": m["version"],
            "pine_feed": p["feed_symbol"], "mt5_feed": m["feed_symbol"]}

    def add(field, pv, mv, cls, why):
        log.append({**head, "field": field, "pine": pv, "mt5": mv, "class": cls, "why": why})

    if skew_h:
        add("bar", p["bar"].isoformat() if p["bar"] else None, m["bar"].isoformat() if m["bar"] else None, "B",
            f"paired only through a {skew_h:+d} h clock skew (EA stamps TimeCurrent, not GMT)")
    if not same_version:
        add("version", p["version"] or "?", m["version"] or "?", "D",
            "the sensors do not run the same version string — the EA reports Pine's number, not its own")
    if p["direction"] != m["direction"]:
        add("direction", p["direction"], m["direction"], "F" if same_feed and same_version else ("A" if not same_feed else "D"),
            "opposite or missing direction on the same bar")
    if p["family"] != m["family"]:
        add("family", p["family"], m["family"], "F" if same_feed and same_version else "D", "different setup family on the same bar")
    for field in ("entry", "sl", "tp1", "tp2"):
        same = _price_same(p[field], m[field], p["entry"])
        if same is None:
            if p[field] is None and m[field] is not None or p[field] is not None and m[field] is None:
                add(field, p[field], m[field], "E", "one platform did not send this level")
            continue
        if not same:
            cls = "A" if not same_feed else ("D" if not same_version else "C")
            add(field, p[field], m[field], cls,
                ("feed symbols differ — not the same bars (needs OHLC from both to separate from a formula difference)" if cls == "A"
                 else "versions differ — configuration before formula" if cls == "D"
                 else "same feed prefix and version, level differs beyond 5 bp — formula or implementation"))
    if p["rr"] is not None and m["rr"] is not None and abs(p["rr"] - m["rr"]) > 0.11:
        add("rr", p["rr"], m["rr"], "C" if same_feed and same_version else "A", "R:R differs beyond rounding")
    if p["grade"] and m["grade"] and p["grade"] != m["grade"]:
        add("grade", p["grade"], m["grade"], "F" if same_feed and same_version else "D", "grade differs on the same bar")
    if (p["score"] is None) != (m["score"] is None):
        add("score", p["score"], m["score"], "E", "score is emitted by one platform only (expected)")
    elif p["score"] is not None and m["score"] is not None and abs(p["score"] - m["score"]) > 0.01:
        add("score", p["score"], m["score"], "F" if same_feed and same_version else "D", "score differs on the same bar")
    return log


def audit(db: Session, symbols=SYMBOLS, since: datetime | None = None, now: datetime | None = None, limit: int = 6000) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    since = aware(since) if since else now - timedelta(days=60)
    rows = (db.query(Signal).filter(Signal.created_at >= since).order_by(Signal.created_at.asc()).limit(limit).all())
    pine, ea_rows = defaultdict(list), defaultdict(list)
    ea_events: dict[str, Counter] = {sym: Counter() for sym in symbols}
    seen_pine: set = set()
    seen_ea: set = set()
    for s in rows:
        if s.symbol not in symbols:
            continue
        rp = s.raw_payload or {}
        if str(rp.get("origin") or "").lower() == "session_caller":
            continue
        if (s.system or "") == "mt5":
            # v5.155 — the EA is a witness of a bar WHATEVER event word it posts (the first run on
            # the box showed the EA posting placement events, never "fired"): one row per
            # signal_id (its first post), and the event words are counted so the run says what
            # the EA actually sends.
            r = _row(s, "mt5")
            ea_events[s.symbol][str(r["event"] or "(none)")] += 1
            if s.signal_id in seen_ea:
                continue
            seen_ea.add(s.signal_id)
            ea_rows[(s.symbol, r["tf"])].append(r)
        elif _is_pine(s):
            # v5.155 — one Pine alert arrives on TWO arms (the brain mirror and the v7 mirror,
            # `v7-<id>`): one alert per (symbol, tf, bar), never two
            r = _row(s, "pine")
            key = (s.symbol, r["tf"], r["bar"])
            if r["bar"] is not None and key in seen_pine:
                continue
            seen_pine.add(key)
            pine[(s.symbol, r["tf"])].append(r)
    pairs, log, unpaired_pine, unpaired_ea = [], [], [], []
    per_symbol = {sym: {"pine": 0, "mt5": 0, "paired": 0, "pine_only": 0, "mt5_only": 0, "classes": Counter()} for sym in symbols}
    keys = set(pine) | set(ea_rows)
    for key in sorted(keys, key=lambda k: (k[0], k[1] or 0)):
        sym, tf = key
        ps, ms = pine.get(key, []), ea_rows.get(key, [])
        per_symbol[sym]["pine"] += len(ps)
        per_symbol[sym]["mt5"] += len(ms)
        by_bar = defaultdict(list)
        for m in ms:
            if m["bar"]:
                by_bar[m["bar"]].append(m)
        used = set()
        for p in ps:
            if not p["bar"]:
                unpaired_pine.append({**p, "why": "no bar key in the Pine id or fire time"})
                per_symbol[sym]["pine_only"] += 1
                continue
            hit, skew = None, 0
            for h in SKEW_HOURS:
                cands = [m for m in by_bar.get(p["bar"] + timedelta(hours=h), []) if m["id"] not in used]
                if cands:
                    hit, skew = cands[0], h
                    break
            if hit is None:
                unpaired_pine.append({**p, "why": "no MT5 row on this bar (EA silent, not posting, or a different bar)"})
                per_symbol[sym]["pine_only"] += 1
                continue
            used.add(hit["id"])
            fields = compare_pair(p, hit, skew)
            classes = Counter(x["class"] for x in fields)
            per_symbol[sym]["classes"].update(classes)
            per_symbol[sym]["paired"] += 1
            pairs.append({"symbol": sym, "tf": tf, "bar": p["bar"].isoformat(), "skew_h": skew, "pine_id": p["signal_id"],
                          "mt5_id": hit["signal_id"], "mismatches": len(fields), "classes": dict(classes),
                          "agree": not any(x["class"] in ("A", "C", "F") for x in fields)})
            log.extend(fields)
        for m in ms:
            if m["id"] not in used:
                unpaired_ea.append({**m, "why": "no Pine alert on this bar (alert missing/expired/capped, or Pine did not fire)"})
                per_symbol[sym]["mt5_only"] += 1
    verdicts = {}
    for sym, c in per_symbol.items():
        hard = c["classes"]["C"] + c["classes"]["F"]
        feed = c["classes"]["A"]
        if c["paired"] == 0:
            word = "NOT COMPARABLE" if (c["pine"] or c["mt5"]) else "NO DATA"
            why = (f"Pine {c['pine']} rows, MT5 {c['mt5']} rows, none on the same bar" if word == "NOT COMPARABLE"
                   else "neither sensor has posted for this symbol in the window")
        elif hard or feed:
            word = "DIVERGENT"
            why = f"{c['paired']} paired bars; class A {feed}, C {c['classes']['C']}, F {c['classes']['F']} — do not treat the EA as Pine"
        elif c["paired"] < VERIFIED_N:
            word = "UNVERIFIED"
            why = f"{c['paired']} paired bars agree, under the {VERIFIED_N} floor — luck, not parity"
        else:
            word = "VERIFIED"
            why = f"{c['paired']} paired bars agree on direction, family and every level (class B/D/E only)"
        verdicts[sym] = {"word": word, "why": why, "mt5_events": dict(ea_events[sym]),
                         **{k: (dict(v) if isinstance(v, Counter) else v) for k, v in c.items()}}
    return {"rule": RULE, "as_of": now, "since": since, "symbols": list(symbols), "pairs": pairs, "log": log,
            "unpaired_pine": [{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in u.items()} for u in unpaired_pine],
            "unpaired_mt5": [{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in u.items()} for u in unpaired_ea],
            "verdicts": verdicts,
            "classes": {"A": "data/feed", "B": "timing/alignment", "C": "formula/implementation", "D": "configuration",
                        "E": "expected platform-specific", "F": "unexplained defect"},
            "limits": ("compares only what each sensor POSTED; Pine's bars, inputs and intermediate values and the EA's "
                       "source are not visible here; class A cannot be separated from C without OHLC from both sides"),
            "note": "no implementation is changed by this audit; a MISSING Pine alert is counted, never manufactured"}


def unexplained(report: dict) -> list[dict]:
    """The list §9.3 asks for: every class C and F line, plus A lines (feed
    differences that may hide a formula difference), oldest first."""
    return sorted((x for x in report["log"] if x["class"] in ("C", "F", "A")), key=lambda x: (x["bar"] or "", x["field"]))
