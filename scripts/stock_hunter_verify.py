"""STOCK HUNTER — the real-data verification (5.167, Shyam's checklist of
2026-10-20 evening). Runs ON THE BOX, inside the stockhunter container,
against the configured provider, and prints a PASS / FAIL / NOT RUNNABLE
table with the evidence behind every row: request time, provider
timestamp, symbol, timeframe, HTTP status, freshness arithmetic.

    docker compose exec -T stockhunter python -m scripts.stock_hunter_verify
    docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --telegram-test
    docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan

Verdict words are the engineering vocabulary: PASS · FAIL · NOT RUNNABLE
· UNKNOWN. UNKNOWN is never PASS. A Telegram 200 is recorded as "API
accepted, message_id N" — never as "a human read it". Nothing here
places, routes or instructs an order; synthetic data is named synthetic.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

PASS, FAIL, NR, UNK = "PASS", "FAIL", "NOT RUNNABLE", "UNKNOWN"


def _iso(dt):
    return dt.isoformat() if dt else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--telegram-test", action="store_true", help="send ONE labelled TEST message to the operator channel")
    ap.add_argument("--scan", action="store_true", help="run one controlled scan cycle now and record it")
    ap.add_argument("--pytest", action="store_true", help="run the lifecycle / gating / dedup tests (sqlite test db, never production rows)")
    a = ap.parse_args(argv)

    from app.database import SessionLocal, init_db
    from stockhunter import WITNESSES
    from stockhunter.clock import calendar_state, two_witnesses
    from stockhunter.config import load_thresholds, load_universe_rule
    from stockhunter.models import ShAlert, ShCandidate, ShHeartbeat, ShProviderEvent, ShScanRun, ShSignal, ShUniverse
    from stockhunter.provider import make_provider
    from stockhunter.provider.base import ProviderError
    from stockhunter.settings import get_sh_settings

    init_db()
    db = SessionLocal()
    s = get_sh_settings()
    now = datetime.now(timezone.utc)
    report: dict = {"as_of": _iso(now), "provider_setting": s.provider, "feed": getattr(s, "alpaca_feed", None), "rows": {}}
    ev: dict = {}

    def row(name, verdict, detail):
        report["rows"][name] = {"verdict": verdict, "detail": detail}
        print(f"{verdict:12} {name:28} {detail}")

    print(f"STOCK HUNTER VERIFY · {now:%Y-%m-%d %H:%M:%S}Z · provider setting={s.provider} feed={getattr(s, 'alpaca_feed', '')}")
    print("-" * 100)

    # 1. connection + auth
    try:
        provider = make_provider(s)
    except ProviderError as exc:
        row("real market-data connection", FAIL, f"provider NOT CONFIGURED: {exc.detail}")
        provider = None
    if provider is not None and provider.name == "synthetic":
        row("real market-data connection", FAIL, "provider is SYNTHETIC — fabricated prices; not a market connection")
    elif provider is not None:
        t0 = datetime.now(timezone.utc)
        ms = provider.market_status()
        t1 = datetime.now(timezone.utc)
        if ms.market is None:
            row("real market-data connection", FAIL, f"clock endpoint unavailable ({provider.name}); auth or network")
        else:
            skew = (ms.server_time - t1).total_seconds() if ms.server_time else None
            row("real market-data connection", PASS,
                f"{provider.name} clock HTTP 200 at {t0:%H:%M:%S}Z (rtt {(t1 - t0).total_seconds():.2f}s) market={ms.market} "
                f"server_time={_iso(ms.server_time)} skew_vs_box={skew if skew is None else round(skew, 1)}s")
        ev["clock"] = {"request_at": _iso(t0), "market": ms.market, "server_time": _iso(ms.server_time)}

    # 2. feed entitlement + freshness arithmetic on the witnesses
    cal = calendar_state(now)
    if provider is not None and provider.name != "synthetic":
        try:
            t0 = datetime.now(timezone.utc)
            snaps = {x.symbol: x for x in provider.snapshot_all(list(WITNESSES))}
            t1 = datetime.now(timezone.utc)
            cfg = load_thresholds()
            grace = float((cfg.get("freshness") or {}).get("witness_grace_min", 3))
            limit = provider.delay_min + 5 + grace
            lines, ok = [], True
            for sym in WITNESSES:
                sn = snaps.get(sym)
                if sn is None or sn.price_ts is None:
                    lines.append(f"{sym}: no snapshot")
                    ok = False
                    continue
                age = (t1 - sn.price_ts).total_seconds() / 60
                st = "LIVE" if age <= limit else "STALE"
                lines.append(f"{sym} price={sn.price} provider_ts={_iso(sn.price_ts)} request_at={_iso(t0)} age={age:.1f}min limit={limit} -> {st}")
                ev[f"snapshot_{sym}"] = {"request_at": _iso(t0), "provider_ts": _iso(sn.price_ts), "price": sn.price, "age_min": round(age, 1), "limit_min": limit, "state": st}
            # the newest closed 5m bar
            bars = provider.aggregates_many(["SPY"], "5m", t1 - timedelta(hours=6), t1).get("SPY", [])
            if bars:
                last = bars[-1]
                bar_age = (t1 - (last.ts + timedelta(minutes=5))).total_seconds() / 60
                lines.append(f"SPY 5m bars={len(bars)} last_bar_start={_iso(last.ts)} close={last.close} vol={last.volume} age_of_bar_end={bar_age:.1f}min")
                ev["bars_SPY_5m"] = {"n": len(bars), "last_ts": _iso(last.ts), "age_min": round(bar_age, 1)}
            else:
                lines.append("SPY 5m bars: NONE in the last 6h")
            verdict = PASS if ok and (cal.state == "CLOSED" or any(v.get("state") == "LIVE" for k, v in ev.items() if k.startswith("snapshot_"))) else (UNK if cal.state == "CLOSED" else FAIL)
            if cal.state == "CLOSED":
                verdict = PASS if ok else FAIL
                lines.append(f"calendar={cal.state} ({cal.reason}): an old timestamp is CORRECT while closed; freshness judged in-session only")
            row("data freshness", verdict, " | ".join(lines))
            row("feed entitlement", PASS, f"feed={getattr(provider, 'feed', 'n/a')} accepted (HTTP 200 on snapshots and bars)")
        except ProviderError as exc:
            row("data freshness", FAIL, f"{exc.kind}: {exc.detail}")
            row("feed entitlement", FAIL, f"{exc.kind}: {exc.detail} (if AUTH on data host: feed not on plan or wrong credentials)")
    else:
        row("data freshness", NR, "no real provider")
        row("feed entitlement", NR, "no real provider")

    # 3. universe coverage
    latest = db.query(func.max(ShUniverse.session_date)).scalar()
    rule = load_universe_rule()
    hb = db.query(ShHeartbeat).filter_by(job="universe").order_by(ShHeartbeat.started_at.desc()).first()
    if latest is None:
        row("universe coverage", FAIL, f"sh_universe is EMPTY; last universe job: {hb.status if hb else 'never'} {hb.note if hb else ''}")
    else:
        rows_ = db.query(ShUniverse.rule, ShUniverse.admitted, func.count(ShUniverse.id)).filter(ShUniverse.session_date == latest) \
            .group_by(ShUniverse.rule, ShUniverse.admitted).all()
        by = {f"{r}|{'admitted' if adm else 'excluded'}": n for r, adm, n in rows_}
        reasons = db.query(ShUniverse.reason, func.count(ShUniverse.id)).filter(ShUniverse.session_date == latest, ShUniverse.admitted.is_(False)) \
            .group_by(ShUniverse.reason).order_by(func.count(ShUniverse.id).desc()).limit(6).all()
        admitted = sum(n for (r, adm, n) in rows_ if adm)
        built_by = {r for (r, adm, n) in rows_}
        real = all("@synthetic" not in r for r in built_by)
        verdict = PASS if (real and admitted >= 200) else FAIL
        row("universe coverage", verdict,
            f"session={latest} built_by={sorted(built_by)} counts={by} rule: exchanges={rule.get('exchanges')} types={rule.get('types')} "
            f"min_price={rule.get('min_price')} min_$vol={rule.get('min_avg_dollar_volume_20d')} cap={rule.get('max_symbols')} | "
            f"top exclusions: {[(r[:50], n) for r, n in reasons]} | last job: {hb.status if hb else 'never'} {hb.note if hb else ''}")

    # 3b. the provider's own ledger and the universe job's counts — the "why" behind an empty list
    evs = db.query(ShProviderEvent).order_by(ShProviderEvent.ts.desc()).limit(8).all()
    if evs:
        row("provider events (last 8)", UNK, " | ".join(f"{_iso(e.ts)[11:19]} {e.kind} {e.endpoint} {e.detail[:90]}" for e in evs))
    else:
        row("provider events (last 8)", PASS, "none recorded — no refusal, rate limit, timeout or witness fault on the ledger")
    if hb is not None:
        row("universe job counts", UNK if hb.status != "COMPLETE" else PASS,
            f"{hb.status} started={_iso(hb.started_at)} finished={_iso(hb.finished_at)} counts={json.dumps(hb.counts, default=str)[:600]} note={hb.note}")

    # 4. the last scan, explained
    last_run = db.query(ShScanRun).filter_by(job="scan").order_by(ShScanRun.started_at.desc()).first()
    if last_run is None:
        row("scanner operation", FAIL, "no scan run recorded")
    else:
        st = db.query(ShCandidate.status, func.count(ShCandidate.id)).filter(ShCandidate.run_id == last_run.run_id).group_by(ShCandidate.status).all()
        why = db.query(ShCandidate.reject_reason, func.count(ShCandidate.id)).filter(ShCandidate.run_id == last_run.run_id, ShCandidate.status != "QUALIFIED") \
            .group_by(ShCandidate.reject_reason).order_by(func.count(ShCandidate.id).desc()).limit(5).all()
        src = (last_run.provider or {}).get("name")
        row("scanner operation", PASS if last_run.status == "COMPLETE" else FAIL,
            f"last run {last_run.run_id} status={last_run.status} tier={last_run.tier} provider={src} counts={last_run.counts} "
            f"statuses={dict(st)} reasons={[(r[:70], n) for r, n in why]} witness={last_run.witness.get('feed')}")

    # controlled scan now
    if a.scan and provider is not None:
        from stockhunter.readmodel import run_dict
        from stockhunter.scanner import run_scan

        t0 = datetime.now(timezone.utc)
        run = run_scan(db, provider, t0, s)
        d = run_dict(run)
        cands = db.query(ShCandidate).filter_by(run_id=run.run_id).order_by(ShCandidate.score.desc().nulls_last()).limit(8).all()
        sample = [{"symbol": c.symbol, "family": c.family, "status": c.status, "data_ts": _iso(c.data_ts), "age_min": c.age_min,
                   "freshness": c.freshness, "price": c.price, "rvol": c.rvol, "reason": (c.reject_reason or "")[:60]} for c in cands]
        ev["controlled_scan"] = {"request_at": _iso(t0), "run": d, "sample": sample}
        row("controlled scan (now)", PASS if run.status == "COMPLETE" else (UNK if run.status == "SKIPPED" else FAIL),
            f"run={run.run_id} status={run.status} reason={run.reason} tier={run.tier} provider={d['provider']} data_ts={d['data_ts']} "
            f"witness={d['witness'].get('feed')} counts={d['counts']} sample={sample}")

    # 5. telegram
    if a.telegram_test:
        if not (s.telegram_bot_token and s.telegram_chat_id):
            row("telegram delivery", FAIL, "operator channel NOT CONFIGURED (BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN / _CHAT_ID)")
        else:
            import httpx

            text = ("🔎 <b>STOCK HUNTER — TEST MESSAGE</b>\nThis is a connectivity test from scripts/stock_hunter_verify, "
                    "not an alert and not a signal. Stock Hunter alerts are RESEARCH / NON-EXECUTABLE.\n"
                    f"sent {now:%Y-%m-%d %H:%M:%S}Z")
            t0 = datetime.now(timezone.utc)
            try:
                r = httpx.post(f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage",
                               json={"chat_id": s.telegram_chat_id, "text": text, "parse_mode": "HTML"}, timeout=10)
                j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                ok = r.status_code == 200 and j.get("ok") is True
                mid = (j.get("result") or {}).get("message_id")
                mdate = (j.get("result") or {}).get("date")
                db.add(ShProviderEvent(provider="telegram", endpoint="sendMessage", kind="TELEGRAM_TEST",
                                       http_status=r.status_code, detail=f"ok={ok} message_id={mid} date={mdate} chat=operator"))
                db.commit()
                row("telegram delivery", PASS if ok else FAIL,
                    f"API HTTP {r.status_code} ok={ok} message_id={mid} telegram_date={mdate} request_at={_iso(t0)} "
                    f"— API accepted; this is NOT proof a human read it" if ok else f"API HTTP {r.status_code} body={str(j)[:160]}")
            except httpx.HTTPError as exc:
                row("telegram delivery", FAIL, f"{type(exc).__name__}: {str(exc)[:120]}")
    else:
        row("telegram delivery", NR, "run with --telegram-test to send ONE labelled TEST message")

    # 6. gating + duplicates (from the live tables)
    by_status = dict(db.query(ShAlert.status, func.count(ShAlert.id)).group_by(ShAlert.status).all())
    synth_alerts = db.query(ShAlert).join(ShSignal, ShSignal.signal_id == ShAlert.signal_id) \
        .filter(ShSignal.data_source == "synthetic", ShAlert.status == "SENT").count()
    nonreg = db.query(ShAlert).join(ShSignal, ShSignal.signal_id == ShAlert.signal_id) \
        .filter(ShSignal.session_tier != "REGULAR", ShAlert.status == "SENT").count()
    dups = db.query(ShAlert.signal_id, ShAlert.event_seq, ShAlert.recipient, func.count(ShAlert.id)) \
        .group_by(ShAlert.signal_id, ShAlert.event_seq, ShAlert.recipient).having(func.count(ShAlert.id) > 1).count()
    row("alert gating", PASS if synth_alerts == 0 and nonreg == 0 else FAIL,
        f"SENT alerts from synthetic signals={synth_alerts} (must be 0), SENT outside REGULAR={nonreg} (must be 0), outbox={by_status}, "
        f"cap={s.daily_cap}/day/subscriber (operator exempt), regular_session_only={s.alerts_regular_session_only}, alert_on_synthetic={s.alert_on_synthetic}")
    row("duplicate suppression", PASS if dups == 0 else FAIL,
        f"duplicate (signal_id, event_seq, recipient) rows={dups} — the unique key uq_sh_alert forbids them")

    # 7. lifecycle + gating tests, in the sqlite TEST database, never production rows
    if a.pytest:
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_stock_hunter_5162.py",
               "-k", "lifecycle or duplicate or cap or crash or extended or stale_witness or synthetic_prices or outcomes"]
        pr = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        lines = pr.stdout.strip().splitlines() or [""]
        tail = lines[-1]
        failed = [ln for ln in lines if ln.startswith("FAILED") or ln.startswith("ERROR")]
        why = ""
        if failed:
            # the assertion line of the first failure, so the next run says WHICH and WHY
            asserts = [ln.strip() for ln in lines if ln.strip().startswith("E ")][:3]
            why = " || " + " | ".join(failed[:3]) + (" :: " + " / ".join(asserts) if asserts else "")
        row("signal lifecycle", PASS if pr.returncode == 0 else FAIL, f"pytest (sqlite test db, SH-TEST-* ids): {tail}{why}")
    else:
        row("signal lifecycle", NR, "run with --pytest (tests use the sqlite test database and SH-TEST-* ids, never production rows)")

    # 8. harness
    resolved = db.query(ShSignal).filter(ShSignal.result_r.isnot(None), ShSignal.data_source != "synthetic").count()
    row("performance harness", NR,
        f"the backtest harness (plan §9) is NOT BUILT — blocker: no stored history beyond the nightly backfill yet, and the "
        f"holdout ledger needs ≥ 6 months of 5m bars; resolved REAL signals so far={resolved} (Evidence Law: <20 is luck). No edge is claimed.")

    print("-" * 100)
    print(json.dumps({"evidence": ev}, indent=1, default=str)[:6000])
    db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
