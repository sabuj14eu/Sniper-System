"""🧭 CONTROL CHECKS (v5.257) — five facts window P had to dig out by hand on 6 Dec 2026, now on /admin/engineering.

Every one of them was true on the box for days or weeks while the board was green, because no watcher looked:

  shared_signal_ids   one sender's id naming two signals (58 ids; 43 rows printing a symbol they were not born with)
  trade_links         a trade joined to a signal of another instrument (3 trades)
  snapshot_cadence    a read model that takes longer to compute than it is allowed to live (hits-14: 79 min of 10)
  sweeper_memory      the sweeping process against its memory limit (2.3-2.6 GB of 3 GB)
  signal_arms         who is posting, how much, and when last (NQ-EA: 8,131 of 8,446 signals in 14 days)

Same contract as `services/engineering.py`: each returns (status, detail, specs); arithmetic over stored rows or
over this process's own state; no AI. They REPORT. None opens an incident (`specs` is always empty), deletes,
moves or repairs a row: what to do about each is Shyam's decision.

Also here: `window_record` — the top of docs/OPEN_ITEMS.md as shipped in this build, so the page shows what the
last window wrote down without anyone opening a file.
"""
from __future__ import annotations

import os
import re
import time
from collections import Counter
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.trading import Signal, SignalEvent, Trade
from app.models.user import utcnow

SNAP_SLOW_X = 1.0              # a compute longer than the snapshot's own life: stale the moment it lands -> AMBER
SNAP_DEAD_X = 3.0              # ... three lives long: the page has not been fresh for most of the day -> RED
MEM_AMBER_PCT, MEM_RED_PCT = 70.0, 85.0
KNOWN_ARMS = ("v18", "v7", "mt5", "NQ-EA")     # arms a page of this platform knows how to name (brain_view.sender_name)
ARM_WINDOW_H = 24
SHARED_WINDOW_D = 7
HISTORY_CACHE_S = 6 * 3600     # the overwritten-row count reads every birth event; rows before 5.257 do not change
_history: dict = {}


def _ago(ts, now) -> str:
    from app.services.market_time import aware

    m = int((aware(now) - aware(ts)).total_seconds() // 60)
    return f"{m} min ago" if m < 120 else f"{m // 60} h ago"


def overwritten_rows(db: Session) -> dict:
    """Rows whose symbol today is not the symbol of their own birth event (`alert_received`, payload verbatim):
    the trace an id shared before 5.257 left. {arm: n}. One pass over the birth events; cached per process."""
    from app.services.signal_identity import _arm, _sym
    from app.services.snapshots import _under_pytest

    now = time.time()
    if not _under_pytest() and _history.get("at") and now - _history["at"] < HISTORY_CACHE_S:
        return _history["value"]
    born: dict[int, str] = {}
    q = (db.query(SignalEvent.signal_id, SignalEvent.payload["symbol"].as_string())
         .filter(SignalEvent.stage == "alert_received").order_by(SignalEvent.id.desc()).yield_per(5000))
    for rid, sym in q:
        born[rid] = sym                          # descending: the last written here is the OLDEST event of the row
    out: Counter = Counter()
    for rid, system, sym in db.query(Signal.id, Signal.system, Signal.symbol).yield_per(5000):
        b, n = _sym(born.get(rid)), _sym(sym)
        if b and n and b != n:
            out[_arm(system)] += 1
    value = dict(out)
    _history.update(at=now, value=value)
    return value


def check_shared_signal_ids(db: Session) -> tuple[str, str, list]:
    """An id that names two signals is the sender's (a Pine id and an EA id hold no symbol: audit PINE-01, BS5-03).
    Since 5.257 each gets its own row and says so (`shared_id`). AMBER while rows overwritten BEFORE that still
    print another symbol: that history is not rebuilt by any release, and rebuilding it needs Shyam's word."""
    from app.services.signal_identity import RULE

    since = utcnow() - timedelta(days=SHARED_WINDOW_D)
    ids = {str((p or {}).get("sent_signal_id") or "") for (p,) in
           db.query(SignalEvent.payload).filter(SignalEvent.stage == "shared_id", SignalEvent.created_at >= since)}
    ids.discard("")
    old = overwritten_rows(db)
    n_old = sum(old.values())
    detail = (f"last {SHARED_WINDOW_D} days: {len(ids)} sender id(s) named more than one signal, each kept as its own "
              f"row ({RULE}: one signal = arm + id + symbol)")
    if ids:
        detail += " · e.g. " + ", ".join(sorted(ids)[-3:])
    if n_old:
        by = ", ".join(f"{k} {v}" for k, v in sorted(old.items()))
        return "AMBER", (detail + f" · BEFORE 5.257: {n_old} row(s) print a symbol they were not born with ({by}) — "
                         "overwritten in place and NOT rebuilt; the door log holds every post since 31 Jul 2026 and "
                         "a rebuild needs Shyam's word"), []
    return "GREEN", detail + " · no row prints a symbol it was not born with", []


def check_trade_links(db: Session) -> tuple[str, str, list]:
    """A trade joined to a signal of ANOTHER instrument reads that signal's levels as its own. The 3 Dec guard
    refuses new ones; this counts the ones that exist. RED while any does: every win rate that reads the link is
    wrong by that row. Nothing is moved here — re-pointing a trade needs Shyam's word."""
    from app.services.link_guard import same_instrument

    linked = (db.query(Trade.ticket, Trade.symbol, Signal.signal_id, Signal.symbol)
              .join(Signal, Signal.id == Trade.signal_id).all())
    wrong = [(tk, ts, sid, ss) for tk, ts, sid, ss in linked if not same_instrument(ts, ss)]
    since = utcnow() - timedelta(days=SHARED_WINDOW_D)
    refused = (db.query(func.count(SignalEvent.id))
               .filter(SignalEvent.stage == "attribution_refused", SignalEvent.created_at >= since).scalar() or 0)
    tail = f" · links refused by the symbol guard in the last {SHARED_WINDOW_D} days: {refused}"
    if wrong:
        named = "; ".join(f"ticket {tk or '(blank)'} {ts} is on the {ss} row {sid}" for tk, ts, sid, ss in wrong[:6])
        return "RED", (f"{len(wrong)} of {len(linked)} linked trade(s) are joined to a signal of ANOTHER instrument: "
                       f"{named}{' …' if len(wrong) > 6 else ''} — not moved by any release; re-pointing needs "
                       f"Shyam's word (v5.258: `scripts.repair_trade_links` reads out the plan and corrects exactly "
                       f"that plan when told){tail}"), []
    return "GREEN", f"{len(linked)} trade(s) linked, each to a signal of its own instrument{tail}", []


def check_snapshot_cadence(db: Session) -> tuple[str, str, list]:
    """How long each sweep-warmed read model took to compute, against how long it is allowed to live. A compute
    longer than the life means the page is stale the moment it lands, and the thread holds its memory for the
    whole time. Read from THIS process (the sweeper computes them); a web worker has computed none and says so."""
    from app.services import snapshots

    now = time.time()
    rows, worst, seen = [], 0.0, False
    for s in sorted(snapshots.registered(), key=lambda s: s.name):
        if not s.warm_in_sweep:
            continue
        with s.lock:
            took, running, started = s.state.get("took_s"), s.state["running"], s.state.get("started_at")
            error = s.state.get("error") or ""
        word = []
        if took is not None:
            seen = True
            worst = max(worst, took / s.ttl_s)
            word.append(f"took {took:.0f} s")
        if running and started:
            seen = True
            worst = max(worst, (now - started) / s.ttl_s)
            word.append(f"computing for {now - started:.0f} s")
        if error:
            word.append(f"last compute FAILED ({error[:60]})")
        if word:
            rows.append((max(took or 0, (now - started) if running and started else 0) / s.ttl_s,
                         f"{s.name} {' · '.join(word)} of a {s.ttl_s} s life"))
    if not seen:
        return "UNKNOWN", (f"no sweep-warmed snapshot has been computed in this process (pid {os.getpid()}) — the "
                           "sweeper computes them; a web worker only reads the stored rows"), []
    detail = "; ".join(t for _, t in sorted(rows, reverse=True))
    if worst > SNAP_DEAD_X:
        return "RED", detail + f" · over {SNAP_DEAD_X:.0f} lives: that page is stale most of the time it is shown", []
    if worst > SNAP_SLOW_X:
        return "AMBER", detail + " · longer than its own life: stale the moment it lands", []
    return "GREEN", detail, []


def memory_limit_mb(root: str = "/sys/fs/cgroup") -> float | None:
    """This container's memory limit in MB (cgroup v2, then v1); None when there is none or it cannot be read."""
    for name in ("memory.max", "memory/memory.limit_in_bytes"):
        try:
            raw = Path(root, name).read_text(encoding="ascii").strip()
        except OSError:
            continue
        if raw.isdigit() and int(raw) < 1 << 60:           # v1 says "no limit" with a number near 2**63
            return int(raw) / 1048576
        return None
    return None


def check_sweeper_memory(db: Session, limit_mb: float | None = None, rss: float | None = None) -> tuple[str, str, list]:
    """The process that runs this check (the sweeper, when the sweep runs it) against its container's limit. On
    6 Dec it sat at 2.3-2.6 GB of 3 GB and restarted with no proof of why: the kernel log was not readable. This
    is the reading before the restart, not the proof of one."""
    from app.services import sweeper

    rss = sweeper.rss_mb() if rss is None else rss
    limit_mb = memory_limit_mb() if limit_mb is None else limit_mb
    if rss is None:
        return "UNKNOWN", "this process's memory cannot be read here (/proc)", []
    if not limit_mb:
        return "UNKNOWN", f"this process (pid {os.getpid()}) holds {rss:.0f} MB; no memory limit is readable for it", []
    pct = 100.0 * rss / limit_mb
    detail = f"this process (pid {os.getpid()}) holds {rss:.0f} MB of its {limit_mb:.0f} MB limit ({pct:.0f} %)"
    last = dict(sweeper.LAST_SWEEP)
    if last.get("grew"):
        detail += " · gained in the previous sweep: " + ", ".join(f"{k} +{v} MB" for k, v in last["grew"])
    if pct >= MEM_RED_PCT:
        return "RED", detail + f" · at or over {MEM_RED_PCT:.0f} %: the limit ends the process when it is reached", []
    if pct >= MEM_AMBER_PCT:
        return "AMBER", detail + f" · at or over {MEM_AMBER_PCT:.0f} %", []
    return "GREEN", detail, []


def check_signal_arms(db: Session) -> tuple[str, str, list]:
    """Who posted signals in the last 24 h, how many, and when last. AMBER only for an arm NAME no page of this
    platform knows (it is stored and counted everywhere, and named nowhere). A quiet arm has no colour here:
    markets close, and silence is not a fault this check can tell from a weekend."""
    now = utcnow()
    rows = (db.query(Signal.system, func.count(Signal.id), func.max(Signal.created_at))
            .filter(Signal.created_at >= now - timedelta(hours=ARM_WINDOW_H)).group_by(Signal.system).all())
    if not rows:
        return "UNKNOWN", f"no signal from any arm in the last {ARM_WINDOW_H} h — silence, not health", []
    rows.sort(key=lambda r: -r[1])
    total = sum(n for _, n, _ in rows)
    detail = f"last {ARM_WINDOW_H} h, {total} signal(s): " + " · ".join(
        f"{arm or '(blank)'} {n} ({100 * n // total} %, last {_ago(last, now)})" for arm, n, last in rows)
    unknown = sorted(str(arm or "(blank)") for arm, _, _ in rows if arm not in KNOWN_ARMS)
    if unknown:
        return "AMBER", detail + f" · arm name(s) no page knows: {', '.join(unknown)}", []
    return "GREEN", detail + " · a quiet arm has no colour here", []


CHECKS = {
    "shared_signal_ids": check_shared_signal_ids,
    "trade_links": check_trade_links,
    "snapshot_cadence": check_snapshot_cadence,
    "sweeper_memory": check_sweeper_memory,
    "signal_arms": check_signal_arms,
}


# ── what the last window wrote down ───────────────────────────────────
DOCS = Path(__file__).resolve().parents[2] / "docs"
RECORD_ITEMS = 8
_HEAD = re.compile(r"^## +(.+?)\s*$")


def window_record(docs: Path | None = None, items: int = RECORD_ITEMS) -> dict:
    """The newest headings of docs/OPEN_ITEMS.md and the newest release heading of docs/CHANGELOG.md, AS SHIPPED
    IN THIS BUILD. It is the record at build time: a note written after the build is not in it, and the page says
    which build it reads. A missing file is said, never an empty list passed off as "nothing open"."""
    from app.version import VERSION

    docs = docs or DOCS
    out = {"version": VERSION, "items": [], "release": "", "missing": []}
    for name, key, take in (("OPEN_ITEMS.md", "items", items), ("CHANGELOG.md", "release", 1)):
        try:
            heads = []
            with open(docs / name, encoding="utf-8") as f:
                for line in f:
                    m = _HEAD.match(line)
                    if m:
                        heads.append(m.group(1)[:400])
                        if len(heads) >= take:
                            break
        except OSError:
            out["missing"].append(name)
            continue
        out[key] = heads if key == "items" else (heads[0] if heads else "")
    return out
