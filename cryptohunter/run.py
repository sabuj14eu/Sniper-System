"""The service loop — `python -m cryptohunter.run`.

Its own process (the `cryptohunter` compose service). The platform app
never starts it and never calls it; they share a database and a .env.

  --once --job scan|universe|deliver|outcomes|history|health|report|replay|all   one pass, print JSON
  --provider synthetic|fixture|binance        override the setting
  --now 2026-10-21T12:00:00+00:00             fixed clock (synthetic/fixture)
  --symbols BTCUSDT,ETHUSDT --tfs 5m,15m --days 30   (history / replay)

Cadences: scan on every NEW closed 5m candle (15 s after its close);
deliver every 30 s; outcomes every 15 min; universe at most every 6 h
(inside the scan); daily history for the universe once per UTC day;
retention pruning once per UTC day. One loop per box through a flock.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone

from cryptohunter.clock import aware, last_closed_open
from cryptohunter.provider.base import ProviderError
from cryptohunter.settings import get_ch_settings

log = logging.getLogger("cryptohunter")


def _db():
    from app.database import SessionLocal, init_db

    init_db()
    return SessionLocal()


def _guard(db, job: str, now, fn) -> dict:
    """Every job records its start, finish, status and the reason for a failure."""
    from cryptohunter.health import heartbeat_finish, heartbeat_start

    hb = heartbeat_start(db, job, now)
    try:
        out = fn()
        heartbeat_finish(db, hb, datetime.now(timezone.utc), "COMPLETE", {k: v for k, v in out.items() if not isinstance(v, (dict, list))} if isinstance(out, dict) else {})
        return out
    except ProviderError as exc:
        db.rollback()
        log.error("%s job: provider %s — %s", job, exc.kind, exc.detail)
        heartbeat_finish(db, hb, datetime.now(timezone.utc), "FAILED", {}, f"provider {exc.kind}: {exc.detail[:200]}")
        return {"fault": f"provider {exc.kind}: {exc.detail}"}
    except Exception as exc:  # noqa: BLE001
        log.exception("%s job fault", job)
        db.rollback()
        heartbeat_finish(db, hb, datetime.now(timezone.utc), "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def job_universe(db, provider, now, s, force: bool = False) -> dict:
    from cryptohunter.config import load_universe_rule
    from cryptohunter.scanner import recorder
    from cryptohunter.universe import build_universe

    return _guard(db, "universe", now, lambda: build_universe(db, provider, now, load_universe_rule(s.universe_path),
                                                              recorder(db, provider.name, f"universe-{aware(now):%Y%m%d%H%M}"), force=force,
                                                              max_age_h=float(s.universe_every_h)))


def job_scan(db, provider, now, s) -> dict:
    from cryptohunter.readmodel import run_dict
    from cryptohunter.scanner import run_scan

    return run_dict(run_scan(db, provider, now, s))


def job_deliver(db, now, s) -> dict:
    from cryptohunter.alerts import deliver

    return _guard(db, "deliver", now, lambda: deliver(db, now, s))


def job_outcomes(db, now, s) -> dict:
    from cryptohunter.outcomes import compute_outcomes

    return _guard(db, "outcomes", now, lambda: compute_outcomes(db, now))


def job_studies(db, now, s) -> dict:
    """v5.301 — the study recorder (ZigZag pivots, structure, paper plans). PAPER ONLY: it writes its own three tables and
    nothing else. Guarded like every job: a fault here is a FAILED heartbeat of `studies`, never a failed or skipped scan."""
    def run():
        from cryptohunter.study_recorder import run_studies

        return run_studies(db, now, s)
    return _guard(db, "studies", now, run)


def job_history(db, provider, now, s, symbols: list[str] | None, tfs: list[str], days: int) -> dict:
    from cryptohunter.history import fetch_history
    from cryptohunter.scanner import recorder
    from cryptohunter.universe import admitted_symbols, latest_snapshot

    def run():
        syms = symbols
        if not syms:
            sid, _, _ = latest_snapshot(db)
            syms = [u.symbol for u in admitted_symbols(db, sid)] if sid else list(__import__("cryptohunter").WITNESSES)
        return fetch_history(db, provider, syms, tfs, days, now, recorder(db, provider.name, f"history-{aware(now):%Y%m%d%H%M}"))
    return _guard(db, "history", now, run)


def job_health(db, now, s) -> dict:
    from cryptohunter.config import ConfigError, load_thresholds
    from cryptohunter.health import service_health

    try:
        cfg = load_thresholds(s.config_path)
    except ConfigError as exc:
        cfg = {"version": f"UNREADABLE: {exc}"}
    return service_health(db, now, s, cfg)


def job_report(db, now, s, as_of: str | None = None) -> dict:
    from cryptohunter.readmodel import performance_7d, report_as_of

    return performance_7d(db, report_as_of(as_of) if as_of else now)


def job_replay(db, now, s, symbols, start, end, spend_holdout: bool) -> dict:
    from cryptohunter.config import load_thresholds, load_universe_rule
    from cryptohunter.replay import replay

    run = replay(db, symbols, start, end, load_thresholds(s.config_path), load_universe_rule(s.universe_path), now, spend_holdout=spend_holdout)
    return {"run_id": run.run_id, "status": run.status, "reason": run.reason, "split": run.split, "results": run.results, "assumptions": run.assumptions}



def job_retention(db, now, s) -> dict:
    """v5.303 — the keeping rules (cryptohunter/retention.py): old candidate rows that never became a signal, old
    heartbeats. Once a day, after the candles. Its heartbeat says what was deleted."""
    from cryptohunter.health import heartbeat_finish, heartbeat_start
    from cryptohunter.retention import run_retention

    hb = heartbeat_start(db, "retention", now)
    try:
        out = run_retention(db, now, s)
        bad = [k for k, v in out.items() if "fault" in v]
        heartbeat_finish(db, hb, datetime.now(timezone.utc), "FAILED" if bad else "COMPLETE", out, ("fault in: " + ", ".join(bad)) if bad else "")
        log.info("retention: %s", out)
        return out
    except Exception as exc:  # noqa: BLE001 — a keeping rule must never stop the scanner
        log.exception("retention fault")
        db.rollback()
        heartbeat_finish(db, hb, datetime.now(timezone.utc), "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def loop(provider, s) -> None:
    import fcntl

    from cryptohunter.candles import prune

    lock = open("/tmp/brotherbot-cryptohunter.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another cryptohunter loop holds the lock — exiting")
        return
    last_scan_candle = None
    last_studies_candle = None
    last_outcomes = None
    last_history_day = None
    last_prune_day = None
    log.info("cryptohunter loop up: provider=%s enabled=%s alerts=%s", provider.name, s.enabled, s.alerts_enabled)
    while True:
        now = datetime.now(timezone.utc)
        db = _db()
        try:
            candle = last_closed_open(now, "5m")
            # a new closed 5m candle, 15 s after its close so the exchange has finalised it
            if candle != last_scan_candle and now >= candle + timedelta(minutes=5, seconds=15):
                job_scan(db, provider, now, s)
                last_scan_candle = candle
            now = datetime.now(timezone.utc)
            job_deliver(db, now, s)
            if last_outcomes is None or (now - last_outcomes) >= timedelta(minutes=s.outcomes_every_min):
                job_outcomes(db, now, s)
                last_outcomes = now
            # v5.301: the study recorder, once per closed 5m candle, AFTER the scan, the delivery and the outcomes of this turn
            if last_studies_candle != last_scan_candle and last_scan_candle is not None:
                job_studies(db, datetime.now(timezone.utc), s)
                last_studies_candle = last_scan_candle
            if last_history_day != now.date() and now.hour >= 1:
                job_history(db, provider, now, s, None, ["1d"], 1000)
                last_history_day = now.date()
            if last_prune_day != now.date() and now.hour >= 2:
                prune(db, "5m", s.candles_5m_retention_days, now)
                prune(db, "15m", s.candles_15m_retention_days, now)
                last_prune_day = now.date()
                job_retention(db, now, s)              # v5.303: after the day is marked — a fault is said once, tried again tomorrow
        except Exception:  # noqa: BLE001 — never let the loop die
            log.exception("cryptohunter loop fault")
        finally:
            db.close()
        time.sleep(s.deliver_every_s)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    p = argparse.ArgumentParser(prog="cryptohunter")
    p.add_argument("--once", action="store_true")
    p.add_argument("--job", default="all", choices=["all", "scan", "universe", "deliver", "outcomes", "history", "health", "report", "replay"])
    p.add_argument("--provider", default=None, choices=[None, "synthetic", "fixture", "binance"])
    p.add_argument("--now", default=None)
    p.add_argument("--symbols", default="")
    p.add_argument("--tfs", default="5m,15m,1h,4h,1d")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--from", dest="start", default=None)
    p.add_argument("--to", dest="end", default=None)
    p.add_argument("--as-of", dest="as_of", default=None)
    p.add_argument("--spend-holdout", action="store_true")
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    s = get_ch_settings()
    from cryptohunter.provider import make_provider

    now = aware(datetime.fromisoformat(a.now)) if a.now else datetime.now(timezone.utc)
    kind = a.provider or s.provider
    kw = {"now": now} if kind in ("synthetic", "fixture") else {}
    try:
        provider = make_provider(s, kind=kind, **kw)
    except ProviderError as exc:
        log.error("provider %s NOT CONFIGURED: %s — set the BB_CRYPTOHUNTER_* values in .env", kind, exc.detail)
        if not a.once:
            time.sleep(300)
        return 2
    symbols = [x.strip().upper() for x in a.symbols.split(",") if x.strip()]
    if a.once:
        db = _db()
        try:
            out = {}
            if a.job in ("all", "universe"):
                out["universe"] = job_universe(db, provider, now, s, force=a.force)
            if a.job in ("all", "scan"):
                out["scan"] = job_scan(db, provider, now, s)
            if a.job in ("all", "deliver"):
                out["deliver"] = job_deliver(db, now, s)
            if a.job in ("all", "outcomes"):
                out["outcomes"] = job_outcomes(db, now, s)
            if a.job == "history":
                out["history"] = job_history(db, provider, now, s, symbols, [t.strip() for t in a.tfs.split(",") if t.strip()], a.days)
            if a.job in ("all", "health"):
                out["health"] = job_health(db, now, s)
            if a.job == "report":
                out["report"] = job_report(db, now, s, a.as_of)
            if a.job == "replay":
                if not (a.start and a.end):
                    p.error("--replay needs --from and --to")
                out["replay"] = job_replay(db, now, s, symbols, aware(datetime.fromisoformat(a.start)), aware(datetime.fromisoformat(a.end)), a.spend_holdout)
            print(json.dumps(out, indent=2, default=str))
        finally:
            db.close()
        return 0
    if not s.enabled:
        log.warning("BB_CRYPTOHUNTER_ENABLED is false — loop not started (set it true in .env to run)")
        return 0
    loop(provider, s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
