"""Snapshots — a heavy read model computed OFF the request path and SHARED
through one database row (v5.128, generalised from the Evidence Lab's
v5.125–5.127 lessons).

Why this exists. /evidence and /hits each ran thousands of queries on every
request; the gateway cuts a request at 60 s and the page read 504. The
numbers change at most once per sweep, so each is now a SNAPSHOT:

- computed in a background thread, never on a request;
- written to one `system_settings` row (a cache, not a setting; the admin
  table hides `snapshot:*`), so four uvicorn workers serve one compute and
  a restart serves the previous snapshot with its age printed;
- ONE SHAPE wherever it is read from: the in-process copy is round-tripped
  through JSON exactly like the row, so a template never meets a datetime
  on one path and a string on the other (format labels in the service);
- who computes: the sweeper, every sweep past the TTL. A request computes
  only when there is no snapshot anywhere or the shared one is older than
  twice the TTL (the sweeper is evidently not warming it). Between TTL
  and twice TTL a request serves the row as STALE and waits.
- a compute that threw is said (FAILED, with its error), never COMPUTING
  forever; under pytest everything computes inline and no thread starts
  (a scanning thread on the shared sqlite test file locks the next test).

Freshness Law: every served snapshot carries `snap_as_of`, `snap_age_s`,
`snap_state` — a number here is at most as old as it says. Nothing here is
a gate; no engine reads a snapshot.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Callable

from sqlalchemy.orm import Session

log = logging.getLogger("brotherbot.snapshots")

DEFAULT_TTL_S = 600
DB_CHECK_S = 15          # how often a stale worker re-reads the shared row
FAIL_BACKOFF_S = 180     # after a failed compute a REQUEST does not restart one for this long
                         # (so the page can say FAILED; the sweeper retries on its own minute)
KEY_PREFIX = "snapshot:"


def _under_pytest() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ


def one_shape(value: dict) -> dict:
    """The JSON the row holds, as a dict (tuples become lists; nothing else
    changes — tested on the lab)."""
    return json.loads(json.dumps(value, default=str))


class Snapshot:
    def __init__(self, name: str, compute: Callable[[Session], dict], ttl_s: int = DEFAULT_TTL_S,
                 key: str | None = None, warm_in_sweep: bool = True):
        self.name = name
        self.compute = compute
        self.ttl_s = ttl_s
        self.key = key or f"{KEY_PREFIX}{name}"
        self.warm_in_sweep = warm_in_sweep
        self.state: dict = {"at": None, "value": None, "running": False, "error": "", "db_checked": 0.0}
        self.lock = threading.Lock()

    # ---- the shared row ------------------------------------------------
    def store(self, db: Session, value: dict, at: float) -> None:
        from app.models.platform import SystemSetting

        from app.version import VERSION

        # v5.144 — the row carries the code version that computed it. After a
        # deploy, a row from the old code is COLD, never served through the
        # new template (2026-10-14: the /macro page showed 5.143's template
        # over a 13:58 snapshot from 5.142, blank counts and a stale verdict).
        payload = json.dumps({"at": at, "value": value, "version": VERSION}, default=str)
        row = db.query(SystemSetting).filter_by(key=self.key).first()
        if row is None:
            db.add(SystemSetting(key=self.key, value=payload))
        else:
            row.value = payload
        db.commit()

    def load(self, db: Session) -> tuple[float, dict] | None:
        from app.models.platform import SystemSetting

        row = db.query(SystemSetting).filter_by(key=self.key).first()
        if row is None or not row.value:
            return None
        try:
            d = json.loads(row.value)
            from app.version import VERSION

            if d.get("version") != VERSION:
                log.info("snapshot %s row is from version %s, running %s: cold", self.name, d.get("version"), VERSION)
                return None
            return float(d["at"]), dict(d["value"])
        except Exception:                        # noqa: BLE001 — a bad row is a cold read, never a crash
            log.warning("snapshot %s row unreadable; treating as absent", self.name)
            return None

    def adopt_from_db(self, db: Session, now: float, force: bool = False) -> None:
        with self.lock:
            if not force and now - self.state["db_checked"] < DB_CHECK_S:
                return
            self.state["db_checked"] = now
        got = self.load(db)
        if got is None:
            return
        at, value = got
        with self.lock:
            if self.state["at"] is None or at > self.state["at"]:
                self.state["value"], self.state["at"], self.state["error"] = value, at, ""

    # ---- the compute ---------------------------------------------------
    def _compute_in_thread(self) -> None:
        from app.database import SessionLocal

        db = SessionLocal()
        t0 = time.perf_counter()
        with self.lock:
            self.state["started_at"] = time.time()   # v5.257 — for the watcher `snapshot_cadence`
        try:
            value = one_shape(self.compute(db))
            at = time.time()
            with self.lock:
                self.state["value"], self.state["at"], self.state["error"] = value, at, ""
                self.state["took_s"] = round(time.perf_counter() - t0, 1)
            log.info("snapshot %s computed in %.1fs", self.name, time.perf_counter() - t0)
            try:
                self.store(db, value, at)
            except Exception:                    # noqa: BLE001 — this worker still serves; the others wait a sweep
                db.rollback()
                log.exception("snapshot %s computed but not stored; other workers will not see it", self.name)
        except Exception as exc:                 # noqa: BLE001
            with self.lock:
                self.state["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
                self.state["failed_at"] = time.time()
            log.exception("snapshot %s compute failed after %.1fs", self.name, time.perf_counter() - t0)
        finally:
            db.close()
            with self.lock:
                self.state["running"] = False

    def _start_thread(self) -> None:
        threading.Thread(target=self._compute_in_thread, name=self.name, daemon=True).start()

    # ---- the readers ---------------------------------------------------
    def status(self) -> dict:
        """FRESH / COMPUTING (a thread runs) / FAILED (the last compute threw,
        no earlier snapshot) / COLD — for the page that has nothing to show."""
        with self.lock:
            running, error, at = self.state["running"], self.state["error"], self.state["at"]
            failed_at = self.state.get("failed_at")
        if at is not None:
            return {"state": "FRESH", "error": ""}
        if error and not running:
            return {"state": "FAILED", "error": error,
                    "failed_ago_s": int(time.time() - failed_at) if failed_at else None}
        return {"state": "COMPUTING" if running else "COLD", "error": ""}

    def cached(self, db: Session, max_age_s: int | None = None) -> dict | None:
        """The snapshot with its age; None when there is none anywhere."""
        max_age_s = self.ttl_s if max_age_s is None else max_age_s
        if _under_pytest():
            value = one_shape(self.compute(db))
            return {**value, "snap_as_of": time.time(), "snap_age_s": 0, "snap_state": "FRESH"}
        now = time.time()
        with self.lock:
            at = self.state["at"]
        if at is None or now - at > max_age_s:
            self.adopt_from_db(db, now)
        with self.lock:
            at, value, running = self.state["at"], self.state["value"], self.state["running"]
            age = (now - at) if at else None
            stale = age is None or age > max_age_s
            just_failed = self.state.get("failed_at") is not None and now - self.state["failed_at"] < FAIL_BACKOFF_S
            if stale and not running and not just_failed and (value is None or age > 2 * max_age_s):
                self.state["running"] = True
                self._start_thread()
                running = True
        if value is None:
            return None
        return {**value, "snap_as_of": at, "snap_age_s": int(age),
                "snap_state": ("FRESH" if not stale else ("RECOMPUTING" if running else "STALE"))}

    def warm(self, db: Session | None = None) -> str:
        """Sweeper entry: a word for the sweep record; never blocks the sweep."""
        if _under_pytest():
            return "inline"
        now = time.time()
        with self.lock:
            at, running = self.state["at"], self.state["running"]
        if running:
            return "running"
        if at and now - at < self.ttl_s:
            return "fresh"
        own = db is None
        if own:
            from app.database import SessionLocal

            db = SessionLocal()
        try:
            self.adopt_from_db(db, now, force=True)   # the sweeper always asks the row
        finally:
            if own:
                db.close()
        with self.lock:
            at, running = self.state["at"], self.state["running"]
            if running:
                return "running"
            if at and now - at < self.ttl_s:
                return "adopted"
            self.state["running"] = True
        self._start_thread()
        return "started"

    def reset(self) -> None:                     # tests only
        with self.lock:
            self.state.update({"at": None, "value": None, "running": False, "error": "", "db_checked": 0.0})
            for k in ("failed_at", "started_at", "took_s"):
                self.state.pop(k, None)


# ---- registry ------------------------------------------------------------
_REGISTRY: dict[str, Snapshot] = {}
_REG_LOCK = threading.Lock()


def register(snap: Snapshot) -> Snapshot:
    with _REG_LOCK:
        _REGISTRY[snap.name] = snap
    return snap


def get(name: str) -> Snapshot | None:
    with _REG_LOCK:
        return _REGISTRY.get(name)


def get_or_create(name: str, compute: Callable[[Session], dict], ttl_s: int = DEFAULT_TTL_S,
                  warm_in_sweep: bool = False) -> Snapshot:
    """A snapshot keyed by its parameters (e.g. hits-30) made on first ask;
    the sweeper warms only those registered with warm_in_sweep."""
    with _REG_LOCK:
        snap = _REGISTRY.get(name)
        if snap is None:
            snap = _REGISTRY[name] = Snapshot(name, compute, ttl_s, warm_in_sweep=warm_in_sweep)
        return snap


def registered() -> list[Snapshot]:
    with _REG_LOCK:
        return list(_REGISTRY.values())


def warm_all(db: Session | None = None) -> dict[str, str]:
    """Sweeper: one word per sweep-warmed snapshot; a failure in one never
    stops the next."""
    out: dict[str, str] = {}
    for snap in registered():
        if not snap.warm_in_sweep:
            continue
        try:
            out[snap.name] = snap.warm(db)
        except Exception as exc:                 # noqa: BLE001
            out[snap.name] = f"fault: {type(exc).__name__}"
            log.exception("snapshot %s warm failed", snap.name)
    return out


def page_context(snap: dict | None, status: dict, ttl_s: int) -> dict:
    """What a template needs to say COMPUTING / FAILED / the age line, with
    one vocabulary for every snapshot page."""
    if snap is None:
        return {"snap_state": "FAILED" if status["state"] == "FAILED" else "COMPUTING",
                "snap_error": status.get("error", ""), "snap_failed_ago_s": status.get("failed_ago_s"),
                "snap_ttl_s": ttl_s, "snap_ready": False}
    return {**snap, "snap_ttl_s": ttl_s, "snap_ready": True, "snap_error": ""}
