"""THE SWEEP IN ITS OWN PROCESS (v5.236) — `python -m app.sweeper_proc`, the compose service `sweeper`.

WHY. Until 1 Dec 2026 the minute sweep ran as a thread inside ONE of the four web workers (whichever won a file
lock). Witnessed on the box that day (runbook blocks X1, X2): that worker ran at 100 % CPU and held 2.3 GB after
26 minutes; uvicorn's supervisor pings every worker and KILLS one that does not answer within 5 s
(`--timeout-worker-healthcheck`); the log showed its own two lines for that — "Waiting for child process", "Child
process died" — about eight times in six hours, 85 times in sixty. Every kill dropped every request that worker
held (the 504s, a reporter push with no answer, a lost mirror post), stopped the sweep half-way, and handed the
lock to the fresh worker, which grew and was killed in its turn.

WHAT THIS IS. The same `sweeper.run_sweep`, the same 60 s pause, the same timing — in a process that serves no
request and has no supervisor to kill it for a pause. The web workers run with `BB_SWEEPER_ENABLED=false` and do
nothing but answer. Nothing the sweep DOES is changed by this file.

WHAT IT DOES NOT FIX. Why a sweep needs that much memory is not known yet. `sweeper.timed` now notes memory with
time, and the watcher `sweep_cadence` prints which step gained it. Until that is read, the compose service has a
memory limit: if the process outgrows it, the kernel stops THIS container only and compose starts it again — the
box, the database and the web workers are not touched.

It writes what the sweep always wrote. It dispatches nothing (Iron Rule 1).
"""
from __future__ import annotations

import fcntl
import logging
import signal
import sys
import threading

log = logging.getLogger("brotherbot.sweeper")
PAUSE_S = 60
LOCK_PATH = "/tmp/brotherbot-sweeper.lock"


def run_once() -> None:
    from app.database import SessionLocal
    from app.services import sweeper

    db = SessionLocal()
    try:
        with sweeper.timed():
            sweeper.run_sweep(db)
    finally:
        db.close()
    last = dict(sweeper.LAST_SWEEP)              # v5.237 — one line a sweep: how long, and the memory before and after
    if last.get("rss_end_mb") is not None:
        log.info("SWEEP MEMORY %.0f s · %.0f MB -> %.0f MB · gained: %s", last.get("seconds") or 0,
                 last.get("rss_start_mb") or 0, last["rss_end_mb"],
                 ", ".join(f"{k} +{v} MB" for k, v in (last.get("grew") or [])) or "nothing over 1 MB")


def loop(stop: threading.Event, pause_s: float = PAUSE_S, once=run_once) -> int:
    """Sweep, pause, sweep — until `stop` is set. One failed sweep never ends the loop. Returns the sweeps run."""
    n = 0
    while not stop.wait(pause_s):
        try:
            once()
        except Exception:                        # noqa: BLE001 — never let the watchdog die
            log.exception("sweep failed")
        n += 1
    return n


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    from app.config import get_settings

    if not get_settings().sweeper_enabled:
        log.warning("BB_SWEEPER_ENABLED is false for this process — nothing to do; exiting")
        return 0
    lock_file = open(LOCK_PATH, "a+")            # one sweeper per container, as before
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another process in this container holds the sweeper lock — exiting")
        return 1
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    import app                                    # the version, for the log line

    log.info("sweeper process started — platform %s — one sweep every %s s plus its own length", app.__version__, PAUSE_S)
    n = loop(stop)
    log.info("sweeper process stopping after %d sweep(s)", n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
