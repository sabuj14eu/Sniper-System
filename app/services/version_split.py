"""🧭 VERSION SPLIT (v5.293) — the fault of 19 to 22 Dec 2026, watched from now on.

WHAT HAPPENED. On 19 Dec an update restarted `app` only: the app ran 5.291, the sweeper stayed on 5.290. A snapshot
row written by another code version is never served (`snapshots.Snapshot.load`, since 5.144), so the web workers
could not read one row the sweeper refreshed. Each worker computed its own copy when it passed twice the TTL, and
the desk said "refreshed about every 10 minutes" over cells 14 to 20 minutes old. Nothing was red for three days:
no check compared the two versions, and no check asked who wrote a row.

TWO GATES, both from REPORTED facts (Iron Rule 5), neither from "the endpoint answered":

1. `check_snapshot_writers` — a watcher on the engineering board (`snapshot_writers`). For every snapshot the
   sweeper has PROMISED to refresh (`warm_in_sweep`, the list in `sweeper.register_warmed_snapshots`) it reads who
   wrote the stored row and when. RED when a row was written by another version while this process had long been
   running: two versions are alive. AMBER when a row is older than its promise or was never replaced after a
   restart. Its detail begins with who ran it — `sweeper 5.293 · …` — and that is the sweeper's version REPORT.
2. `sweeper_version` — read by the admin "Server status" panel and the Service Map (`sweeper.process_status`):
   the version in the sweeper's newest report against the version of the app that draws the page.

WHAT IT DOES NOT DO. It restarts nothing, repairs nothing, deletes nothing, opens no incident, and writes only what
every watcher writes: its own row on the board. What to do is one sentence in the detail; doing it is Shyam's.

THE TWO KINDS OF SNAPSHOT. A sweep-warmed snapshot has a promise (the sweeper refreshes it about every TTL) and is
judged. An on-demand snapshot (`instruments`, `data-health`, `plan-compare-lanes-v1`: computed when a page asks) has
none: its row keeps whatever version last computed it, for days, and that is normal. Those are LISTED, never judged.

NO FALSE ALARM AFTER A RESTART. The rows of the previous version are still there until the first compute lands, and
for a few seconds two versions really do run. A row is tolerated while this container is younger than the
snapshot's TTL plus `RESTART_OVERLAP_S`, and while this process is computing it; a row of another version counts
as a split only when it was written more than `RESTART_OVERLAP_S` after this container started.
"""
from __future__ import annotations

import os
import re
import sys
import time
from datetime import datetime, timezone

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

NAME = "snapshot_writers"
RESTART_OVERLAP_S = 300        # one update restarts both services within this; another version's row or report
                               # from inside this window is the restart itself, not a split
PROMISE_X = 2.0                # twice the TTL: where `Snapshot.cached` itself stops waiting for the sweeper
HOLD_X = 3.0                   # a witnessed split is counted as present for this many TTLs after the other
                               # version's last write (the sweeper overwrites that row within one TTL)
WHAT_TO_DO = ("WHAT TO DO: restart app and sweeper together — one update command that builds and starts BOTH "
              "services, also when the code of only one of them changed.")
_HEAD = re.compile(r'^\{"at": ([-+0-9.eE]+)')
_TAIL = re.compile(r'"version": "([^"]*)"\}\s*$')
_WHO = re.compile(r"^(sweeper|app) (\S+) · ")
_IMPORTED_AT = time.time()
_witness: dict = {}            # snapshot name -> the newest write by another version seen by THIS process


def container_started_at() -> float | None:
    """When this container's first process started (epoch seconds), read from /proc — the same for every process
    in the container, so a respawned web worker or a `docker compose exec` does not look like a fresh start.
    None where it cannot be read (not Linux)."""
    try:
        with open("/proc/1/stat", encoding="ascii") as f:
            ticks = int(f.read().rsplit(")", 1)[1].split()[19])
        with open("/proc/stat", encoding="ascii") as f:
            boot = next(int(line.split()[1]) for line in f if line.startswith("btime "))
        return boot + ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration, AttributeError):
        return None


def process() -> dict:
    """{role, started_at} of THIS process. The role is a fact of how it was started (`python -m app.sweeper_proc`),
    not a setting."""
    spec = getattr(sys.modules.get("__main__"), "__spec__", None)
    return {"role": "sweeper" if getattr(spec, "name", "") == "app.sweeper_proc" else "app",
            "started_at": container_started_at() or _IMPORTED_AT}


def _dur(s: float) -> str:
    s = max(0.0, float(s))
    return f"{s:.0f} s" if s < 120 else f"{s / 60:.0f} min" if s < 7200 else f"{s / 3600:.0f} h" if s < 172800 else f"{s / 86400:.0f} d"


def writer_rows(db: Session, keys=()) -> dict:
    """{row key: (written at, writer's version)} for every snapshot row. Read from the first and the last
    characters of the stored text: the rows are megabytes of JSON and this runs every sweep, so the JSON is
    neither shipped to this process nor parsed. A row whose ends do not read is (None, None)."""
    from app.models.platform import SystemSetting as T
    from app.services.snapshots import KEY_PREFIX

    tail_from = case((func.length(T.value) > 64, func.length(T.value) - 63), else_=1)
    q = (db.query(T.key, func.substr(T.value, 1, 64), func.substr(T.value, tail_from))
         .filter(or_(T.key.like(KEY_PREFIX + "%"), T.key.in_(list(keys)))))
    out = {}
    for key, head, tail in q.all():
        h, t = _HEAD.match(head or ""), _TAIL.search(tail or "")
        out[key] = (float(h.group(1)) if h else None, t.group(1) if t else None)
    return out


def check_snapshot_writers(db: Session, now: float | None = None, proc: dict | None = None,
                           version: str | None = None) -> tuple[str, str, list]:
    """Who wrote each sweep-warmed snapshot row, and is it inside its promise. See the module's header."""
    from app.services import snapshots, sweeper
    from app.version import VERSION

    now = time.time() if now is None else now
    proc = proc or process()
    me, role, t0 = version or VERSION, proc["role"], proc["started_at"]
    up_s = now - t0
    sweeper.register_warmed_snapshots()
    warmed = sorted((s for s in snapshots.registered() if s.warm_in_sweep), key=lambda s: s.name)
    rows = writer_rows(db, [s.key for s in warmed])
    fine, behind = [], []
    for s in warmed:
        at, ver = rows.get(s.key, (None, None))
        with s.lock:
            running, started, took = s.state["running"], s.state.get("started_at"), s.state.get("took_s")
        computing = bool(running and started)
        settling = computing or up_s <= s.ttl_s + RESTART_OVERLAP_S
        doing = f" · this process has been computing it for {_dur(now - started)}" if computing else ""
        if at is None:
            (fine if settling else behind).append(
                f"{s.name} has no readable row" + (" yet" if settling else f", {_dur(up_s)} after this container started") + doing)
        elif ver != me:
            if at > t0 + RESTART_OVERLAP_S:
                if s.name not in _witness or at > _witness[s.name]["at"]:
                    _witness[s.name] = {"at": at, "version": ver, "ttl": s.ttl_s}
            elif settling:
                fine.append(f"{s.name} still the row of {ver or 'no version'} from before the restart ({_dur(now - at)} old), being replaced" + doing)
            else:
                behind.append(f"{s.name} is still the row of {ver or 'no version'}, written {_dur(now - at)} ago, before this "
                              f"container started, and not replaced in the {_dur(up_s)} since")
        elif now - at > PROMISE_X * s.ttl_s + (took or 0) and not computing:
            behind.append(f"{s.name} is {_dur(now - at)} old (its promise: refreshed about every {_dur(s.ttl_s)}; "
                          f"a web worker stops waiting at {_dur(PROMISE_X * s.ttl_s)})")
        else:
            fine.append(f"{s.name} {_dur(now - at)}" + doing)
    for name in [n for n, w in _witness.items() if w["at"] <= t0 + RESTART_OVERLAP_S or now - w["at"] > HOLD_X * w["ttl"]]:
        del _witness[name]
    judged = {s.key for s in warmed}
    on_demand = ", ".join(f"{k.split(':', 1)[-1]} {v or 'no version'} {_dur(now - a) if a else 'age not read'}"
                          for k, (a, v) in sorted(rows.items()) if k not in judged)
    tail = (f" · on demand, listed and NOT judged (computed when a page asks; an older version there is normal): {on_demand}"
            if on_demand else "")
    who = f"{role} {me} · "
    if _witness:
        seen = "; ".join(f"`{n}` was written by version {w['version'] or '(none)'} at "
                         f"{datetime.fromtimestamp(w['at'], timezone.utc):%H:%M:%S} UTC, {_dur(now - w['at'])} ago"
                         for n, w in sorted(_witness.items()))
        return "RED", (f"{who}TWO VERSIONS ARE RUNNING. {seen} — and this container ({role}, version {me}) has been up for "
                       f"{_dur(up_s)}. A row of another version is never served: each web worker computes its own copy and "
                       f"the pages show numbers older than they say. {WHAT_TO_DO}"
                       + (f" · also not refreshed as promised: {'; '.join(behind)}" if behind else "") + tail), []
    if behind:
        return "AMBER", (f"{who}NOT REFRESHED AS PROMISED: {'; '.join(behind)}. Read `sweep_cadence` (is the sweeper "
                         f"sweeping?) and `snapshot_cadence` (how long does the compute take?). If app and sweeper were "
                         f"not restarted together: {WHAT_TO_DO}" + (f" · inside their promise: {', '.join(fine)}" if fine else "")
                         + tail), []
    return "GREEN", (f"{who}every sweep-warmed row was written by version {me} or is being replaced, and is inside its "
                     f"promise: {', '.join(fine) or 'none registered'}" + tail), []


CHECKS = {NAME: check_snapshot_writers}


def reported(db: Session) -> dict | None:
    """Who wrote the newest `snapshot_writers` row on the board, and when: {role, version, at}. None when the check
    has never run. role and version are None when the row does not begin with its writer (never the case for a
    row this module wrote)."""
    from app.models.platform import EngineeringCheck

    row = db.query(EngineeringCheck).filter_by(name=NAME).first()
    if row is None or row.last_run_at is None:
        return None
    m = _WHO.match(row.detail or "")
    at = row.last_run_at if row.last_run_at.tzinfo else row.last_run_at.replace(tzinfo=timezone.utc)
    return {"role": m.group(1) if m else None, "version": m.group(2) if m else None, "at": at}


def sweeper_version(db: Session, now: datetime | None = None, proc: dict | None = None,
                    version: str | None = None) -> tuple[str, str]:
    """(SPLIT | SAME | WAIT | NOT_REPORTED, sentence): the version in the sweeper's newest report against the
    version of the process that asks (the app drawing the page). Called only while the sweeper's sweep report is
    fresh — a silent sweeper is STALE before it is anything else."""
    from app.services.sweeper import SWEEP_STALE_MIN
    from app.version import VERSION

    now = now or datetime.now(timezone.utc)
    proc = proc or process()
    me = version or VERSION
    up_s = now.timestamp() - proc["started_at"]
    rep = reported(db)
    age_s = None if rep is None else (now - rep["at"]).total_seconds()
    if rep is None or age_s > SWEEP_STALE_MIN * 60:
        if up_s <= SWEEP_STALE_MIN * 60:
            return "WAIT", f"its version is not reported yet (this app's container started {_dur(up_s)} ago)"
        return "NOT_REPORTED", (f"its version is NOT REPORTED: the check `{NAME}` "
                                + ("has never run" if rep is None else f"last ran {_dur(age_s)} ago")
                                + f", and a sweeper older than 5.293 does not have it. This app runs {me}. If `app` was "
                                  f"restarted alone: {WHAT_TO_DO}")
    if rep["role"] != "sweeper":
        return "WAIT", (f"the newest `{NAME}` row was written from a web worker {_dur(age_s)} ago; the sweeper's "
                        f"version is in its next report")
    if rep["version"] == me:
        return "SAME", f"version {me}, the same as this app (reported {_dur(age_s)} ago)"
    if rep["at"].timestamp() <= proc["started_at"] + RESTART_OVERLAP_S:
        return "WAIT", (f"it reported version {rep['version']} {_dur(age_s)} ago, before or just after this app's "
                        f"container started ({_dur(up_s)} ago): judged at its next report")
    # the action first: the Server status panel prints the first 170 characters of this sentence
    return "SPLIT", (f"Restart app and sweeper together: the sweeper reports version {rep['version']} ({_dur(age_s)} ago) "
                     f"and this app runs {me}. A row written by another version is never served, so the pages show old "
                     f"numbers. One update command that builds and starts BOTH services, also when only one changed.")
