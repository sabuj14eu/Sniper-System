"""The service loop — `python -m stockhunter.run`.

Its own process (the `stockhunter` compose service). The platform app
never starts it and never calls it; they share a database and a .env.

  --once --job scan|universe|deliver|outcomes|all   one pass, print JSON
  --provider synthetic|fixture|massive              override the setting
  --now 2026-10-20T19:35:00+00:00                   fixed clock (synthetic/fixture)

Cadences: scan every 5 min in the regular session and every 15 in the
extended tiers, only when a NEW closed bar is available (the delay is
honoured); deliver every 30 s; outcomes every 15 min; universe +
profiles once per trading day; 5m bars pruned daily. One loop per box
through a flock, like the platform's sweeper.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone

from stockhunter.clock import CLOSED, ET, REGULAR, aware, calendar_state, is_trading_day
from stockhunter.provider.base import ProviderError
from stockhunter.settings import get_sh_settings

log = logging.getLogger("stockhunter")


def _db():
    from app.database import SessionLocal, init_db

    init_db()
    return SessionLocal()


def job_universe(db, provider, now, s) -> dict:
    from stockhunter.config import load_universe_rule
    from stockhunter.health import heartbeat_finish, heartbeat_start
    from stockhunter.scanner import recorder
    from stockhunter.universe import admitted_symbols, backfill_5m, build_profiles, build_universe

    hb = heartbeat_start(db, "universe", now)
    rec = recorder(db, provider.name, f"universe-{aware(now):%Y%m%d}")
    cal = calendar_state(now)
    sd = cal.session_date if is_trading_day(aware(now).astimezone(ET).date()) else cal.session_date
    try:
        info = build_universe(db, provider, sd, load_universe_rule(s.universe_path), rec)
        syms = [u.symbol for u in admitted_symbols(db, sd)]
        bf = backfill_5m(db, provider, syms, sd, 20, now, limit=300, record=rec)
        pf = build_profiles(db, syms, sd, 20)
        out = {"universe": info, "backfill": bf, "profiles": pf}
        heartbeat_finish(db, hb, now, "COMPLETE", out)
        return out
    except ProviderError as exc:
        # A provider refusal is a sentence, not a traceback: the kind
        # (AUTH, RATE_LIMIT, HTTP_ERROR…) and what to do about it.
        db.rollback()
        log.error("universe job: provider %s — %s", exc.kind, exc.detail)
        heartbeat_finish(db, hb, now, "FAILED", {}, f"provider {exc.kind}: {exc.detail[:200]}")
        return {"fault": f"provider {exc.kind}: {exc.detail}"}
    except Exception as exc:  # noqa: BLE001
        log.exception("universe job fault")
        db.rollback()
        heartbeat_finish(db, hb, now, "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def job_scan(db, provider, now, s) -> dict:
    from stockhunter.readmodel import run_dict
    from stockhunter.scanner import run_scan

    return run_dict(run_scan(db, provider, now, s))


def job_deliver(db, now, s) -> dict:
    from stockhunter.alerts import deliver
    from stockhunter.health import heartbeat_finish, heartbeat_start

    hb = heartbeat_start(db, "deliver", now)
    try:
        out = deliver(db, now, s)
        heartbeat_finish(db, hb, now, "COMPLETE", out)
        return out
    except Exception as exc:  # noqa: BLE001
        log.exception("deliver fault")
        db.rollback()
        heartbeat_finish(db, hb, now, "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def job_retention(db, now, s) -> dict:
    """v5.302 — the keeping rules (stockhunter/retention.py): old candidate rows that never became a signal, old
    heartbeats. Once a day after 21:00 New York, after the 5m bars. Its heartbeat says what was deleted."""
    from stockhunter.health import heartbeat_finish, heartbeat_start
    from stockhunter.retention import run_retention

    hb = heartbeat_start(db, "retention", now)
    try:
        out = run_retention(db, now, s)
        bad = [k for k, v in out.items() if "fault" in v]
        heartbeat_finish(db, hb, now, "FAILED" if bad else "COMPLETE", out, ("fault in: " + ", ".join(bad)) if bad else "")
        log.info("retention: %s", out)
        return out
    except Exception as exc:  # noqa: BLE001
        log.exception("retention fault")
        db.rollback()
        heartbeat_finish(db, hb, now, "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def job_outcomes(db, provider, now, s) -> dict:
    from stockhunter.health import heartbeat_finish, heartbeat_start
    from stockhunter.outcomes import compute_outcomes, ensure_bars_for_outcomes
    from stockhunter.scanner import recorder

    hb = heartbeat_start(db, "outcomes", now)
    try:
        fetched = ensure_bars_for_outcomes(db, provider, now, record=recorder(db, provider.name, "outcomes"))
        out = {"bars": fetched, **compute_outcomes(db, now)}
        heartbeat_finish(db, hb, now, "COMPLETE", out)
        return out
    except Exception as exc:  # noqa: BLE001
        log.exception("outcomes fault")
        db.rollback()
        heartbeat_finish(db, hb, now, "FAILED", {}, f"{type(exc).__name__}: {str(exc)[:160]}")
        return {"fault": str(exc)}


def _available_bar_end(now: datetime, delay_min: int) -> datetime:
    t = aware(now) - timedelta(minutes=delay_min)
    return t.replace(second=0, microsecond=0, minute=(t.minute // 5) * 5)


def loop(provider, s) -> None:
    import fcntl

    lock = open("/tmp/brotherbot-stockhunter.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another stockhunter loop holds the lock — exiting")
        return
    from stockhunter.bars import prune_5m

    last_scan_at: datetime | None = None
    last_scan_bar: datetime | None = None
    last_outcomes: datetime | None = None
    last_universe_day = None
    last_prune_day = None
    log.info("stockhunter loop up: provider=%s delay=%s min enabled=%s", provider.name, provider.delay_min, s.enabled)
    while True:
        now = datetime.now(timezone.utc)
        db = _db()
        try:
            cal = calendar_state(now)
            local = now.astimezone(ET)
            # universe + profiles: once per trading day, from 06:00 New York
            if is_trading_day(local.date()) and local.hour >= 6 and last_universe_day != local.date():
                job_universe(db, provider, now, s)
                last_universe_day = local.date()
                # 5.184: the universe job takes minutes. On 2026-10-21 a restart at 15:58 New York rebuilt the list
                # and then scanned with the clock read BEFORE the rebuild: the calendar (stale clock) said REGULAR,
                # the provider (real clock) said closed, and the two-witness rule rightly SKIPPED the run. The
                # refusal was correct; the stale clock was the fault. Every job reads the clock when it starts.
                now = datetime.now(timezone.utc)
                cal = calendar_state(now)
                local = now.astimezone(ET)
            # scan: on a new closed bar, at the tier's cadence
            if cal.state != CLOSED:
                every = s.scan_every_min_regular if cal.state == REGULAR else s.scan_every_min_extended
                bar_end = _available_bar_end(now, provider.delay_min)
                due = last_scan_at is None or (now - last_scan_at) >= timedelta(minutes=every)
                if due and bar_end != last_scan_bar:
                    job_scan(db, provider, now, s)
                    last_scan_at, last_scan_bar = now, bar_end
            elif last_scan_at is None or (now - last_scan_at) >= timedelta(minutes=30):
                # the closed market still gets a (cheap, SKIPPED) heartbeat so the page can say IDLE
                job_scan(db, provider, now, s)
                last_scan_at = now
            now = datetime.now(timezone.utc)          # 5.184: a scan can take a minute; deliver and outcomes read their own clock
            job_deliver(db, now, s)
            if last_outcomes is None or (now - last_outcomes) >= timedelta(minutes=s.outcomes_every_min):
                job_outcomes(db, provider, now, s)
                last_outcomes = now
            if last_prune_day != local.date() and local.hour >= 21:
                last_prune_day = local.date()          # set first: a fault below is said once and tried again tomorrow, not every 30 seconds
                prune_5m(db, s.bars_5m_retention_days, now)
                job_retention(db, now, s)
        except Exception:  # noqa: BLE001 — never let the loop die
            log.exception("stockhunter loop fault")
        finally:
            db.close()
        time.sleep(s.deliver_every_s)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    # httpx logs every request URL at INFO. A URL can carry a credential;
    # this one no longer does (the key is a header), and the line is
    # still noise. Secrets are never printed (Iron Rule 4).
    logging.getLogger("httpx").setLevel(logging.WARNING)
    p = argparse.ArgumentParser(prog="stockhunter")
    p.add_argument("--once", action="store_true")
    p.add_argument("--job", default="all", choices=["all", "scan", "universe", "deliver", "outcomes"])
    p.add_argument("--provider", default=None, choices=[None, "synthetic", "fixture", "massive"])
    p.add_argument("--now", default=None)
    a = p.parse_args(argv)
    s = get_sh_settings()
    from stockhunter.provider import make_provider

    kw = {}
    now = datetime.now(timezone.utc)
    if a.now:
        now = aware(datetime.fromisoformat(a.now))
    kind = a.provider or s.provider
    if kind == "synthetic":
        kw["now"] = now
    try:
        provider = make_provider(s, kind=kind, **kw)
    except ProviderError as exc:
        # A missing key is NOT CONFIGURED, said once, clearly — not a
        # traceback every restart. The container sleeps so docker's
        # restart policy does not spin; the page shows the same words.
        log.error("provider %s NOT CONFIGURED: %s — set the BB_STOCKHUNTER_* values in .env and "
                  "`docker compose up -d stockhunter`", kind, exc.detail)
        if not a.once:
            time.sleep(300)
        return 2
    if a.once:
        db = _db()
        try:
            out = {}
            if a.job in ("all", "universe"):
                out["universe"] = job_universe(db, provider, now, s)
            if a.job in ("all", "scan"):
                out["scan"] = job_scan(db, provider, now, s)
            if a.job in ("all", "deliver"):
                out["deliver"] = job_deliver(db, now, s)
            if a.job in ("all", "outcomes"):
                out["outcomes"] = job_outcomes(db, provider, now, s)
            print(json.dumps(out, indent=2, default=str))
        finally:
            db.close()
        return 0
    if not s.enabled:
        log.warning("BB_STOCKHUNTER_ENABLED is false — loop not started (set it true in .env to run)")
        return 0
    loop(provider, s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
