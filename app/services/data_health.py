"""🩺 DATA HEALTH — the candle-dataset table as a snapshot, its clock read live (v5.225).

WHY THIS EXISTS. `/admin/data` answered 504 Gateway Time-out on 2026-11-24.
It was 23 s on 10 Oct ("unprofiled", OPEN_ITEMS) and the candle table has
since gained nine instruments and several deep back-fills. On EVERY request
the page did, for each of some 250 datasets: a DISTINCT over the whole table
to find them, a COUNT over each one (the whole table again), a DISTINCT of
`source` over each one (again), and loaded the newest 5,000 bars of each as
full ORM objects to validate them — about 1.25 million objects per page view.
Its small cache was keyed by the newest bar, so every 1m and 5m dataset
missed it on every view, and it lived in one of four worker processes.

WHAT IS HERE. The law of 5.130: a heavy read model is a SNAPSHOT, never a
request (`services/snapshots.py`).

- `compute` — off the request path: ONE grouped pass for the datasets, their
  row counts and sources; then the same validator the backtester runs
  (`backtest.validate_candles`, unchanged — never a second, softer check)
  over the newest SCAN_CAP bars of each, read as five plain columns.
- `live_rows` — on the request: only what must be true NOW. The newest bar
  of each dataset (one indexed lookup each) and the schedule verdict from
  the feed clock. A ten-minute-old "ON SCHEDULE" on a 1m feed would be stale
  data wearing a present-tense word (Freshness Law), so that part is never
  snapshotted.

The snapshot is computed on first ask and when a reader finds it older than
twice its TTL, not by the sweeper every ten minutes: the pass over the candle
table is the expensive thing on a box shared with v7 and the brain, and this
is an admin page read a few times a day. The page prints how old the
integrity columns are, and says COMPUTING or FAILED rather than a blank.

NOT A GATE. Nothing here is read by an engine, a lane or the Strategy Lab —
they call `validate_candles` themselves, on their own bars.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services import snapshots as S

RULE = "data-health-v2"
SCAN_CAP = 5000
TTL_S = 600
TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}


def _verdict(rep: dict, count: int) -> dict:
    """Research-readiness for one dataset — the words and thresholds the page
    has used since v3; moved here unchanged."""
    from app.services.backtest import MIN_CANDLES

    gaps_recent = rep.get("gaps_recent", rep.get("gaps", 0))
    gaps_old = (rep.get("gaps") or 0) - gaps_recent
    largest = rep.get("largest_gaps") or []
    gap_note = (" · largest: " + ", ".join(
        f"{g['missing_bars']} bars after {g['after']}" for g in largest[:2])) if largest else ""
    if count < MIN_CANDLES:
        ready, color = "NOT READY", "red"
        why = f"only {count} candles (≥{MIN_CANDLES} required)"
    elif rep.get("invalid_ohlc") or rep.get("out_of_order") or rep.get("duplicates") or rep.get("abnormal"):
        ready, color = "NOT READY", "red"
        why = "; ".join(rep.get("issues", [])) or "integrity issues"
    elif gaps_recent:
        ready, color = "GAPS - LIMITED", "yellow"
        why = f"{gaps_recent} gaps inside the recent 1000 bars{gap_note}"
    elif count < 1000:
        ready, color = "LIMITED", "yellow"
        why = f"{count} candles — runnable, small sample"
    elif gaps_old:
        ready, color = "READY", "green"
        why = (f"recent 1000 bars clean; {gaps_old} historical gaps in older data"
               f" (thin early broker history){gap_note}")
    else:
        ready, color = "READY", "green"
        why = "clean, sufficient sample"
    return {"ready": ready, "ready_color": color, "ready_why": why}


def compute(db: Session) -> dict:
    """The heavy half: every dataset with its count, sources and integrity
    report. One pass over the table, then a bounded read per dataset."""
    from app.models.trading import Candle
    from app.services.backtest import validate_candles

    grouped = (db.query(Candle.symbol, Candle.tf, Candle.source, func.count(Candle.id))
               .group_by(Candle.symbol, Candle.tf, Candle.source).all())
    series: dict[tuple, dict] = {}
    for symbol, tf, source, n in grouped:
        info = series.setdefault((symbol, tf), {"count": 0, "sources": []})
        info["count"] += n
        info["sources"].append(source or "unknown")
    out = []
    for (symbol, tf), info in sorted(series.items(), key=lambda kv: (kv[0][0], TF_MINUTES.get(kv[0][1], 999))):
        bars = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                .filter(Candle.symbol == symbol, Candle.tf == tf)
                .order_by(Candle.ts.desc()).limit(SCAN_CAP).all())
        bars.reverse()
        rep = validate_candles(bars, tf, symbol)
        out.append({"symbol": symbol, "tf": tf, "count": info["count"],
                    "integrity": {**rep, **_verdict(rep, info["count"]),
                                  "sources": sorted(set(info["sources"])), "scanned": len(bars)}})
    return {"rule": RULE, "series": out, "datasets": len(out), "rows": sum(s["count"] for s in out)}


SNAP = S.register(S.Snapshot("data-health", compute, ttl_s=TTL_S, warm_in_sweep=False))


def _aware(ts: datetime | None) -> datetime | None:
    return ts if ts is None or ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def live_rows(db: Session, series: list[dict], now: datetime) -> list[dict]:
    """The live half, per request: the newest bar of each dataset the snapshot
    names and its schedule verdict NOW. One indexed lookup per dataset."""
    from app.models.trading import Candle
    from app.services.feed_clock import open_age_minutes
    from app.services.market_time import TF_SECONDS, WEEKEND_247

    feeds = []
    for s in series:
        symbol, tf = s["symbol"], s["tf"]
        last_ts = _aware(db.query(func.max(Candle.ts)).filter(Candle.symbol == symbol, Candle.tf == tf).scalar())
        age = None if last_ts is None else int((now - last_ts).total_seconds() // 60)
        tf_min, tf_sec = TF_MINUTES.get(tf, 60), TF_SECONDS.get(tf, 3600)
        # Expected vs actual: candle age alone misleads (a 4h bar being 2h
        # old is normal). Compare against the market clock and show when the
        # next bar is due.
        market_open = symbol in WEEKEND_247 or now.weekday() < 5
        # v5.135 — the same feed clock the engineering check reads: silence
        # is aged over the symbol's OPEN hour-of-week slots (learned from
        # its own bars). Under two weeks of bars → calendar clock.
        fclock, eff_age = "calendar", None
        if last_ts is not None:
            eff_age, fclock = open_age_minutes(db, symbol, last_ts, now)
            eff_age = int(eff_age)
        clock_word = "feed clock" if fclock == "learned" else "market clock"
        next_close_in = (tf_sec // 60 - int(now.timestamp() // 60) % (tf_sec // 60)) if market_open else None
        if age is None:
            sched, color, why = "NO DATA", "red", "no candles ingested"
        elif eff_age <= tf_min * 2:
            sched, color, why = "ON SCHEDULE", "green", f"last close within 2 bars ({clock_word})"
        elif eff_age <= tf_min * 6:
            sched, color = "DELAYED", "yellow"
            why = f"last close {eff_age}m of open time ago vs {tf_min}m bar ({clock_word})"
        else:
            sched, color = "STALE", "red"
            why = f"no closed bar for {eff_age}m of open time on the {clock_word}"
        feeds.append({"symbol": symbol, "tf": tf, "count": s["count"], "age": age,
                      "next_close_in": next_close_in, "market_open": market_open,
                      "sched": sched, "sched_color": color, "sched_why": why,
                      "integrity": s["integrity"]})
    return feeds
