"""v5.235 — TERMINAL v18 SIGNALS: the SignalMesh Terminal's recalculated Pine v18.12, recorded on the platform.

WHY (Shyam, 2026-11-28): "this should automatically send signal to signalmesh and signalmesh record that … after
a week we can check performance … main future plan no more pine signal if this work, because cost minimise". The
terminal (sabuj14eu/DESKTOPINTERFACE, docs/V18.md) runs the Pine's rules on the platform's own closed candles for
every instrument whose candles are live. This module copies its fires here and measures them.

WHAT IT IS:
  pull(db)   — once a minute, from the sweeper: GET {BB_TERMINAL_URL}/api/terminal/v18/signals?since=… with the
               operator header, and INSERT each fire not yet held (append-only, the alert string verbatim).
  score(...) — what this platform's own stored CLOSED candles did to a fire after its bar (pure function).
  board(db)  — the performance view: per engine (PULLBACK / SMART_SCALP), per symbol, LIVE and BACKFILL apart,
               with the Evidence Law word on every rate.

WHAT IT IS NOT (Iron Rule 1): a signal source for anything. Rows land in their OWN table, never in `signals`, never
in a lane, desk, gate, council, executor or Telegram path. The platform does not compute a single level here — every
entry / SL / TP is the terminal's; only the outcome is measured, from candles the platform already stores.

SCORING RULE (the terminal's score-v1, restated so the two sides are two witnesses of the same rule):
  * SMART_SCALP is entered at its fire bar's close. PULLBACK is a limit at `entry`, entered by the first LATER bar
    whose range touches it; before entry, a CLOSE beyond the stop ends it as INVALIDATED (never entered).
  * After entry, a bar that touches the stop is SL even if it also touched a target (order inside a bar unknown —
    the worse case). On the entry bar of a limit, a target does not count; the stop does.
  * TP2 implies TP1. Horizon 48 bars of the signal's timeframe (12 h on 15m = the platform's signal lifetime); a
    fire with no final result after that is EXPIRED. Outcome R (the terminal's r-v1): TP2 = rr to TP2; TP1 reached = rr to TP1
    even if the stop came later (the first target counts as banked); SL before any target = -1.
  * A fire whose later bars are not stored yet is OPEN. A gap in the stored series is not skipped over silently:
    the walk counts stored bars only, and the page shows how many bars were read.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.trading import Candle, TerminalV18Signal

log = logging.getLogger("brotherbot.terminal_v18")
TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}
HORIZON_BARS = 48
LUCK_BELOW, JUDGE_FROM = 20, 100
FINAL = ("TP2", "SL", "INVALIDATED", "EXPIRED")


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _ts(epoch) -> datetime:
    return datetime.fromtimestamp(int(epoch), timezone.utc)


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ pull
def fetch(since: int, get=None) -> dict:
    """GET the terminal's stored fires newer than `since` (bar epoch). `get(url, headers)` is injectable for tests."""
    s = get_settings()
    url = f"{s.terminal_url.rstrip('/')}/api/terminal/v18/signals?since={int(since)}&limit=5000"
    headers = {"X-Terminal-Key": s.terminal_key, "Accept": "application/json"}
    if get is None:
        import httpx

        r = httpx.get(url, headers=headers, timeout=15.0)
        r.raise_for_status()
        return r.json()
    return get(url, headers)


def row_from(r: dict) -> TerminalV18Signal | None:
    p = r.get("payload") if isinstance(r.get("payload"), dict) else {}
    if not r.get("id") or r.get("type") not in ("PULLBACK", "SMART_SCALP") or r.get("direction") not in ("BUY", "SELL"):
        return None
    return TerminalV18Signal(
        terminal_id=str(r["id"])[:160], signal_id=str(r.get("signal_id") or p.get("signal_id") or "")[:64],
        symbol=str(r.get("symbol") or "").upper()[:32], tf=str(r.get("tf") or "")[:8], kind=r["type"], direction=r["direction"],
        bar_time=_ts(r["bar_time"]), bar_close=_ts(r["bar_close"]), mode=str(r.get("mode") or "")[:10],
        engine=str(r.get("engine") or "")[:40], entry=_num(p.get("entry")), sl=_num(p.get("sl")), tp1=_num(p.get("tp1")),
        tp2=_num(p.get("tp2")), rr=_num(p.get("rr")), grade=str(p.get("grade") or "")[:8],
        alert=str(r.get("alert") or ""), payload=p)


_last: dict = {}


def pull(db: Session, get=None) -> dict:
    """One pass. Never raises (the sweeper must survive the terminal being down); the result says what happened."""
    s = get_settings()
    out = {"at": datetime.now(timezone.utc).isoformat(), "state": "OK", "received": 0, "added": 0, "error": ""}
    if not s.terminal_key or not s.terminal_url:
        out["state"] = "NOT_CONFIGURED"
        _last.update(out)
        return out
    newest = db.query(TerminalV18Signal.bar_time).order_by(TerminalV18Signal.bar_time.desc()).first()
    # re-read the last day: a fire the terminal recorded late (BACKFILL) for an older bar is still collected
    since = int((_aware(newest[0]) - timedelta(days=1)).timestamp()) if newest else 0
    try:
        data = fetch(since, get)
    except Exception as exc:  # noqa: BLE001
        out.update(state="TERMINAL UNREACHABLE", error=f"{type(exc).__name__}: {exc}"[:300])
        _last.update(out)
        return out
    if data.get("state") != "OK":
        out.update(state=f"TERMINAL {data.get('state', 'UNKNOWN')}", error=str(data.get("note") or "")[:300])
        _last.update(out)
        return out
    rows = data.get("rows") or []
    out["received"] = len(rows)
    held = {t for (t,) in db.query(TerminalV18Signal.terminal_id).filter(
        TerminalV18Signal.terminal_id.in_([str(r.get("id")) for r in rows if r.get("id")])).all()} if rows else set()
    for r in rows:
        if str(r.get("id")) in held:
            continue
        row = row_from(r)
        if row is not None:
            db.add(row)
            held.add(row.terminal_id)
            out["added"] += 1
    db.commit()
    _last.update(out)
    return out


def last_pull() -> dict:
    return dict(_last)


# ------------------------------------------------------------------ score
def score(sig: dict, bars: list[dict]) -> dict:
    """sig: kind, direction, entry, sl, tp1, tp2, bar_time (epoch). bars: CLOSED bars after the fire, ascending,
    [{t, h, l, c}]. Returns {result, events, bars_read, r}."""
    long = sig["direction"] == "BUY"
    e, sl, tp1, tp2 = sig["entry"], sig["sl"], sig["tp1"], sig["tp2"]
    if None in (e, sl, tp1, tp2):
        return {"result": "NOT SCORABLE", "events": [], "bars_read": 0, "r": None}
    entered = sig["kind"] == "SMART_SCALP"
    events: list[str] = ["ENTRY"] if entered else []
    got1, n = False, 0
    for b in bars:
        if b["t"] <= sig["bar_time"]:
            continue
        n += 1
        if n > HORIZON_BARS:
            break
        entry_bar = False
        if not entered:
            if b["l"] <= e <= b["h"]:
                entered = entry_bar = True
                events.append("ENTRY")
            elif (b["c"] < sl) if long else (b["c"] > sl):
                events.append("INVALIDATED")
                break
        if entered:
            if (b["l"] <= sl) if long else (b["h"] >= sl):
                events.append("SL")
                break
            if not entry_bar:
                if (b["h"] >= tp2) if long else (b["l"] <= tp2):
                    if not got1:
                        events.append("TP1")
                    events.append("TP2")
                    break
                if not got1 and ((b["h"] >= tp1) if long else (b["l"] <= tp1)):
                    got1 = True
                    events.append("TP1")
        if n == HORIZON_BARS:
            events.append("EXPIRED")
            break
    risk = abs(e - sl)
    rr1 = abs(tp1 - e) / risk if risk > 0 else None
    rr2 = abs(tp2 - e) / risk if risk > 0 else None
    s = set(events)
    result = ("TP2" if "TP2" in s else "SL AFTER TP1" if {"TP1", "SL"} <= s else "SL" if "SL" in s else
              "INVALIDATED" if "INVALIDATED" in s else "EXPIRED" if "EXPIRED" in s else
              "TP1 (open)" if "TP1" in s else "OPEN" if "ENTRY" in s else "WAITING FOR ENTRY")
    r = rr2 if "TP2" in s else rr1 if "TP1" in s else -1.0 if "SL" in s else None
    finished = bool(s & set(FINAL))
    return {"result": result, "events": events, "bars_read": n, "r": r, "finished": finished, "entered": "ENTRY" in s,
            "win": ("TP1" in s) if finished and "ENTRY" in s else None}


def sample_word(n: int) -> str:
    if n == 0:
        return "NO FINISHED TRADE"
    return f"LUCK — n={n}, under {LUCK_BELOW}" if n < LUCK_BELOW else (
        f"SMALL SAMPLE — n={n}" if n < JUDGE_FROM else f"JUDGEABLE — n={n}")


def _bars(db: Session, symbol: str, tf: str, start: datetime, end: datetime) -> list[dict]:
    rows = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
            .filter(Candle.symbol == symbol, Candle.tf == tf, Candle.ts > start, Candle.ts <= end)
            .order_by(Candle.ts).all())
    now = datetime.now(timezone.utc)
    step = TF_SECONDS.get(tf, 900)
    return [{"t": int(_aware(ts).timestamp()), "h": h, "l": l, "c": c} for ts, h, l, c in rows
            if _aware(ts) + timedelta(seconds=step) <= now]     # CLOSED bars only


def board(db: Session, days: int = 30, symbol: str = "", kind: str = "", limit: int = 300) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 365)))
    q = db.query(TerminalV18Signal).filter(TerminalV18Signal.bar_time >= since)
    if symbol:
        q = q.filter(TerminalV18Signal.symbol == symbol.upper())
    if kind in ("PULLBACK", "SMART_SCALP"):
        q = q.filter(TerminalV18Signal.kind == kind)
    sigs = q.order_by(TerminalV18Signal.bar_time.desc()).limit(5000).all()
    rows, groups = [], {}
    for s in sigs:
        step = TF_SECONDS.get(s.tf, 900)
        bt = _aware(s.bar_time)
        bars = _bars(db, s.symbol, s.tf, bt, bt + timedelta(seconds=step * (HORIZON_BARS + 1)))
        sc = score({"kind": s.kind, "direction": s.direction, "entry": s.entry, "sl": s.sl, "tp1": s.tp1, "tp2": s.tp2,
                    "bar_time": int(bt.timestamp())}, bars)
        rows.append({"s": s, **sc})
        for key in ((s.kind, s.mode, "ALL"), (s.kind, s.mode, s.symbol)):
            g = groups.setdefault(key, {"kind": key[0], "mode": key[1], "symbol": key[2], "fires": 0, "finished": 0,
                                        "wins": 0, "losses": 0, "r_sum": 0.0, "r_n": 0, "open": 0, "never_entered": 0})
            g["fires"] += 1
            if sc.get("finished") and sc.get("entered"):
                g["finished"] += 1
                g["wins" if sc["win"] else "losses"] += 1
            elif sc.get("finished"):
                g["never_entered"] += 1
            else:
                g["open"] += 1
            if sc.get("r") is not None and sc.get("finished"):
                g["r_sum"] += sc["r"]
                g["r_n"] += 1
    stats = []
    for g in groups.values():
        g["win_rate"] = round(100.0 * g["wins"] / g["finished"], 1) if g["finished"] else None
        g["avg_r"] = round(g["r_sum"] / g["r_n"], 2) if g["r_n"] else None
        g["sample"] = sample_word(g["finished"])
        stats.append(g)
    stats.sort(key=lambda g: (g["kind"], g["mode"] != "LIVE", g["symbol"] != "ALL", g["symbol"]))
    return {"rows": rows[:limit], "stats": stats, "count": len(sigs), "days": days, "pull": last_pull(),
            "configured": bool(get_settings().terminal_key)}
