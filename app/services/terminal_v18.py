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

import os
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
# The status of the last copy, shared by every worker (only the worker holding the sweeper lock pulls; every
# worker renders the page). A file beside the sweeper's own lock file. Its age is shown: a status is a heartbeat.
# v5.236 — the sweep now runs in its own container; the page that reads this file runs in another. Both are given
# the same path on the shared `feedstate` volume by docker-compose (BB_TERMINAL_STATUS_PATH). Unset = as before.
STATUS_PATH = os.environ.get("BB_TERMINAL_STATUS_PATH") or "/tmp/brotherbot-terminal-v18.json"
STATUS_STALE_S = 300


def _save_status(out: dict) -> None:
    import json
    import os
    try:
        tmp = STATUS_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(out, f)
        os.replace(tmp, STATUS_PATH)
    except OSError:
        log.warning("terminal v18 status not written")


def last_pull() -> dict:
    """The last copy's status with its age; STALE when no copy ran for STATUS_STALE_S (the sweeper stopped,
    or the status file is from another life of the container)."""
    import json
    try:
        with open(STATUS_PATH) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {"state": "NO COPY HAS RUN YET", "age_s": None}
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(d["at"])).total_seconds()
    except (KeyError, ValueError, TypeError):
        age = None
    d["age_s"] = int(age) if age is not None else None
    if age is None or age > STATUS_STALE_S:
        d["state"] = f"STALE — last copy {int(age // 60) if age is not None else '?'} min ago (was {d.get('state')})"
    return d


def fetch(since: int, get=None) -> dict:
    """GET the terminal's stored fires with bar time >= `since` (epoch), newest first, at most 5000.
    The header is the terminal's COLLECT key: it opens GET /api/terminal/v18/signals and no other route.
    `get(url, headers)` is injectable for tests."""
    s = get_settings()
    url = f"{s.terminal_url.rstrip('/')}/api/terminal/v18/signals?since={int(since)}&limit=5000"
    headers = {"X-Terminal-Collect-Key": s.terminal_key, "Accept": "application/json"}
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


def _store(db: Session, rows: list[dict], out: dict) -> None:
    ids = [str(r.get("id"))[:160] for r in rows if r.get("id")]
    held: set = set()
    for k in range(0, len(ids), 500):                       # IN lists in slices (old SQLite caps at 999 parameters)
        held |= {t for (t,) in db.query(TerminalV18Signal.terminal_id).filter(TerminalV18Signal.terminal_id.in_(ids[k:k + 500])).all()}
    for r in rows:
        try:
            row = row_from(r)
        except (KeyError, TypeError, ValueError, OverflowError):
            row = None
        if row is None:
            out["skipped"] += 1                              # a malformed row is counted, never fatal, never retried forever
            continue
        if row.terminal_id in held:
            continue
        db.add(row)
        held.add(row.terminal_id)
        out["added"] += 1


def pull(db: Session, get=None) -> dict:
    """One pass; returns what happened. A PUSH IS NOT DELIVERED UNTIL THE RECEIVER SAYS WHAT IT STORED: the
    terminal's own total is compared with the rows held here; when this side holds fewer (a new instrument's
    backfill older than the incremental window, a first copy), the whole record is re-read once."""
    s = get_settings()
    out = {"at": datetime.now(timezone.utc).isoformat(), "state": "OK", "received": 0, "added": 0, "skipped": 0,
           "terminal_total": None, "held": None, "error": ""}
    try:
        if not s.terminal_key or not s.terminal_url:
            out["state"] = "NOT_CONFIGURED"
            return out
        newest = db.query(TerminalV18Signal.bar_time).order_by(TerminalV18Signal.bar_time.desc()).first()
        since = int((_aware(newest[0]) - timedelta(days=1)).timestamp()) if newest else 0
        try:
            data = fetch(since, get)
        except Exception as exc:  # noqa: BLE001
            out.update(state="TERMINAL UNREACHABLE", error=f"{type(exc).__name__}: {exc}"[:200])   # shown to admins only
            return out
        if data.get("state") != "OK":
            out.update(state=f"TERMINAL {data.get('state', 'UNKNOWN')}")
            return out
        rows = data.get("rows") or []
        out["received"] = len(rows)
        _store(db, rows, out)
        db.commit()
        total = sum(int(v) for v in (data.get("counts") or {}).values())
        held = db.query(TerminalV18Signal).count()
        if since and total > held:                           # something older was never collected: re-read all once
            full = fetch(0, get)
            if full.get("state") == "OK":
                _store(db, full.get("rows") or [], out)
                db.commit()
                held = db.query(TerminalV18Signal).count()
        out["terminal_total"], out["held"] = total, held
        if total > held:
            out["state"] = f"INCOMPLETE COPY — terminal holds {total}, platform {held}"
        return out
    except Exception as exc:  # noqa: BLE001 — the sweeper must survive anything here
        db.rollback()
        out.update(state="COPY FAILED", error=f"{type(exc).__name__}: {exc}"[:200])
        log.exception("terminal v18 copy failed")
        return out
    finally:
        _save_status(out)


# ------------------------------------------------------------------ score
def _gap_ok(prev_t: int, t: int, step: int) -> bool:
    """A step between two stored bars that a market really has: the next bar, a daily maintenance break (<= 2 h), or
    the weekend (a gap that contains a Saturday, <= 3 days). Anything else is a HOLE in the stored series."""
    gap = t - prev_t
    if gap <= 3 * step or gap <= 7200:
        return True
    if gap <= 3 * 86400:
        d = datetime.fromtimestamp(prev_t, timezone.utc)
        return any((d + timedelta(days=k)).weekday() == 5 for k in range(0, 4) if prev_t + k * 86400 <= t)
    return False


def score(sig: dict, bars: list[dict], step: int = 900) -> dict:
    """sig: kind, direction, entry, sl, tp1, tp2, bar_time (epoch). bars: CLOSED stored bars after the fire, ascending,
    [{t, h, l, c}] — the horizon is counted in STORED bars, as the terminal's score-v1 counts them.
    A hole in the stored series stops the walk: the fire reads DATA HOLE and is not counted as finished
    (Freshness Law: a missing stretch of prices never becomes a result)."""
    long = sig["direction"] == "BUY"
    e, sl, tp1, tp2 = sig["entry"], sig["sl"], sig["tp1"], sig["tp2"]
    base = {"events": [], "bars_read": 0, "r": None, "finished": False, "entered": False, "win": None}
    if None in (e, sl, tp1, tp2):
        return {**base, "result": "NOT SCORABLE"}
    if not ((sl < e < tp1 <= tp2) if long else (sl > e > tp1 >= tp2)):
        return {**base, "result": "NOT SCORABLE"}           # levels on the wrong side of the entry
    entered = sig["kind"] == "SMART_SCALP"
    events: list[str] = ["ENTRY"] if entered else []
    got1, n, prev, hole = False, 0, sig["bar_time"], False
    for b in bars:
        if b["t"] <= sig["bar_time"]:
            continue
        if not _gap_ok(prev, b["t"], step):
            hole = True
            break
        prev = b["t"]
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
    rr1, rr2 = abs(tp1 - e) / risk, abs(tp2 - e) / risk
    s = set(events)
    finished = bool(s & set(FINAL))
    if hole and not finished:
        result = "DATA HOLE — not scored"
    else:
        result = ("TP2" if "TP2" in s else "SL AFTER TP1" if {"TP1", "SL"} <= s else "SL" if "SL" in s else
                  "INVALIDATED" if "INVALIDATED" in s else "TP1 → EXPIRED" if {"TP1", "EXPIRED"} <= s else
                  "EXPIRED" if "EXPIRED" in s else "TP1 (open)" if "TP1" in s else "OPEN" if "ENTRY" in s else "WAITING FOR ENTRY")
    r = rr2 if "TP2" in s else rr1 if "TP1" in s else -1.0 if "SL" in s else None
    return {"result": result, "events": events, "bars_read": n, "r": r, "finished": finished, "entered": "ENTRY" in s,
            "win": ("TP1" in s) if finished and "ENTRY" in s else None, "hole": hole}


def sample_word(n: int) -> str:
    if n == 0:
        return "NO FINISHED TRADE"
    return f"LUCK — n={n}, under {LUCK_BELOW}" if n < LUCK_BELOW else (
        f"SMALL SAMPLE — n={n}" if n < JUDGE_FROM else f"JUDGEABLE — n={n}")


def _series(db: Session, symbol: str, tf: str, start: datetime) -> list[dict]:
    """Every stored CLOSED bar of (symbol, tf) after `start`, ascending — ONE query per series, not per fire."""
    rows = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
            .filter(Candle.symbol == symbol, Candle.tf == tf, Candle.ts > start).order_by(Candle.ts).all())
    now = datetime.now(timezone.utc)
    step = TF_SECONDS.get(tf, 900)
    return [{"t": int(_aware(ts).timestamp()), "h": h, "l": l, "c": c} for ts, h, l, c in rows
            if _aware(ts) + timedelta(seconds=step) <= now]


def board(db: Session, days: int = 30, symbol: str = "", kind: str = "", limit: int = 300) -> dict:
    import bisect

    days = max(1, min(int(days or 30), 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    q = db.query(TerminalV18Signal).filter(TerminalV18Signal.bar_time >= since)
    if symbol:
        q = q.filter(TerminalV18Signal.symbol == symbol.upper())
    if kind in ("PULLBACK", "SMART_SCALP"):
        q = q.filter(TerminalV18Signal.kind == kind)
    sigs = q.order_by(TerminalV18Signal.bar_time.desc()).limit(5000).all()
    first: dict = {}
    for s in sigs:
        key, bt = (s.symbol, s.tf), _aware(s.bar_time)
        first[key] = min(first.get(key, bt), bt)
    series = {key: _series(db, key[0], key[1], start) for key, start in first.items()}
    rows, groups = [], {}
    for s in sigs:
        step = TF_SECONDS.get(s.tf, 900)
        bt = int(_aware(s.bar_time).timestamp())
        ser = series[(s.symbol, s.tf)]
        k = bisect.bisect_right([b["t"] for b in ser], bt) if ser else 0
        sc = score({"kind": s.kind, "direction": s.direction, "entry": s.entry, "sl": s.sl, "tp1": s.tp1, "tp2": s.tp2,
                    "bar_time": bt}, ser[k:k + HORIZON_BARS + 1], step)
        rows.append({"s": s, **sc})
        for gk in ((s.kind, s.mode, "ALL"), (s.kind, s.mode, s.symbol)):
            g = groups.setdefault(gk, {"kind": gk[0], "mode": gk[1], "symbol": gk[2], "fires": 0, "finished": 0, "wins": 0,
                                       "losses": 0, "r_sum": 0.0, "r_n": 0, "open": 0, "never_entered": 0, "holes": 0})
            g["fires"] += 1
            if sc.get("hole") and not sc.get("finished"):
                g["holes"] += 1
            elif sc.get("finished") and sc.get("entered"):
                g["finished"] += 1
                g["wins" if sc["win"] else "losses"] += 1
                if sc.get("r") is not None:
                    g["r_sum"] += sc["r"]
                    g["r_n"] += 1
            elif sc.get("finished"):
                g["never_entered"] += 1
            else:
                g["open"] += 1
    stats = []
    for g in groups.values():
        g["win_rate"] = round(100.0 * g["wins"] / g["finished"], 1) if g["finished"] else None
        g["avg_r"] = round(g["r_sum"] / g["r_n"], 2) if g["r_n"] else None
        g["sample"] = sample_word(g["finished"])
        stats.append(g)
    stats.sort(key=lambda g: (g["kind"], g["mode"] != "LIVE", g["symbol"] != "ALL", g["symbol"]))
    return {"rows": rows[:limit], "stats": stats, "count": len(sigs), "days": days, "pull": last_pull(),
            "configured": bool(get_settings().terminal_key)}
