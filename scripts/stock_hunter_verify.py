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


def stages(status: str, c: dict) -> tuple[str, str]:
    """The funnel, stage by stage, and WHICH stage emptied it when nothing was evaluated."""
    uni, snap, coarse, surv, ev = (c.get("universe"), c.get("snapshot"), c.get("coarse_pass"), c.get("survivors"),
                                   c.get("evaluated"))
    line = (f"universe={uni} → snapshot={snap} → coarse_pass={coarse} → survivors={surv} (cap) → evaluated={ev} → "
            f"qualified={c.get('qualified')} missed={c.get('missed')} candidates={c.get('candidates')} "
            f"rejected={c.get('rejected')} by={c.get('rejected_by')} stale={c.get('stale')} duplicates={c.get('duplicates')}")
    if status != "COMPLETE":
        return FAIL if status in ("INCOMPLETE", "FAILED") else UNK, f"run {status}: {line}"
    if not uni:
        return FAIL, f"EMPTY AT: universe (no admitted symbols for the session) — {line}"
    if not snap:
        return FAIL, f"EMPTY AT: snapshot (the provider returned no prices) — {line}"
    if not coarse:
        cc = c.get("coarse") or {}
        if cc:
            priced = (uni or 0) - sum(cc.get(k, 0) for k in ("no_snapshot", "no_price", "no_prev_close", "no_volume"))
            why = (f"no symbol had a PRICE for today ({cc.get('no_price')} without a daily bar in this tier, "
                   f"{cc.get('no_snapshot')} without a snapshot)" if priced <= 0 else
                   f"{priced} symbols priced; the largest move was {cc.get('max_abs_pct')}% (needs {cc.get('min_abs_pct_change')}) "
                   f"and the largest RVOL {cc.get('max_rvol')} (needs {cc.get('min_rvol')})")
            return (FAIL if priced <= 0 else UNK), f"EMPTY AT: coarse filter — {why} | coarse={cc} — {line}"
        return UNK, f"EMPTY AT: coarse filter (no symbol moved ≥ min_abs_pct_change or traded ≥ min_rvol) — {line}"
    if not ev:
        return FAIL, f"EMPTY AT: evaluation (survivors but no candidate rows) — {line}"
    return PASS, line


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--telegram-test", action="store_true", help="send ONE labelled TEST message to the operator channel")
    ap.add_argument("--scan", action="store_true", help="run one controlled scan cycle now and record it")
    ap.add_argument("--pytest", action="store_true", help="run the lifecycle / gating / dedup tests (sqlite test db, never production rows)")
    ap.add_argument("--rebuild-universe", action="store_true",
                    help="rebuild today's list NOW with the current rule and filter (minutes; replaces the list only when ready)")
    ap.add_argument("--catalyst-check", default="", help="run gate F now for these symbols (comma-separated): the live news / filings / earnings checks")
    ap.add_argument("--report-7d", action="store_true", help="print the seven-day performance report (resolved apart from unfilled/ambiguous)")
    ap.add_argument("--as-of", default="", help="with --report-7d: the LAST session date of the window (YYYY-MM-DD); default today")
    ap.add_argument("--catalyst-probe", action="store_true",
                    help="measure what the provider serves for news / corporate actions / earnings (read-only, no purchase)")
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
            # 2b. the feed AUDIT (5.171): every bars/snapshot request of the Alpaca adapter goes through ONE
            # method (aggregates_many: snapshot_all and aggregates call it), which sends feed=<setting> and
            # clips `end`; the probe below sends one UNCLIPPED request so the plan itself says what it serves.
            if hasattr(provider, "entitlement_probe"):
                import inspect

                from stockhunter.provider import alpaca as _alp

                src = inspect.getsource(_alp)
                sites = src.count('"feed": self.feed')
                cls = ""
                try:
                    pr_ = provider.entitlement_probe()
                    ev["feed_probe"] = pr_
                    cls = pr_.get("classification", "")
                    row("feed audit", PASS if cls.startswith(("DELAYED", "REAL-TIME")) else UNK,
                        f"feed={pr_['feed']} (allowed: sip|iex; no 'delayed_sip' exists) request sites sending feed=setting: {sites} "
                        f"(aggregates_many; snapshot_all and aggregates route through it) | clipped end=now−{pr_['clip_min']}min on every "
                        f"scanner request | UNCLIPPED probe at {pr_['request_at']}: HTTP {pr_.get('http_status')} "
                        f"{pr_.get('kind', '')} {pr_.get('detail', '')[:120]} bars={pr_.get('bars', 0)} newest_age={pr_.get('newest_bar_age_min')}min "
                        f"| CLASSIFICATION: {cls}")
                except Exception as exc:  # noqa: BLE001
                    row("feed audit", UNK, f"probe failed: {type(exc).__name__}: {str(exc)[:120]}")
        except ProviderError as exc:
            row("data freshness", FAIL, f"{exc.kind}: {exc.detail}")
            row("feed entitlement", FAIL, f"{exc.kind}: {exc.detail} (if AUTH on data host: feed not on plan or wrong credentials)")
    else:
        row("data freshness", NR, "no real provider")
        row("feed entitlement", NR, "no real provider")

    # 3. universe coverage
    if a.rebuild_universe and provider is not None and provider.name != "synthetic":
        from stockhunter.clock import calendar_state as _cs
        from stockhunter.scanner import recorder
        from stockhunter.universe import build_universe

        t0 = datetime.now(timezone.utc)
        try:
            info = build_universe(db, provider, _cs(t0).session_date, load_universe_rule(),
                                  recorder(db, provider.name, f"verify-rebuild-{t0:%Y%m%d%H%M}"), force=True)
            row("universe rebuild (now)", PASS if info.get("admitted") else FAIL,
                f"forced rebuild for {info.get('session_date')} in {(datetime.now(timezone.utc) - t0).total_seconds():.0f}s: "
                f"rows={info.get('rows')} admitted={info.get('admitted')} history={info.get('history')} filled={info.get('filled_per_symbol')}")
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            row("universe rebuild (now)", FAIL, f"{type(exc).__name__}: {str(exc)[:200]}")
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

    # 3a. the admission REPORT (5.171, Shyam's audit): totals, exclusions by reason, a sample of the
    # admitted with their bars, evidence for the excluded, the fund filter's matched words, and the
    # history diagnosis (which window dates are missing for the refused symbols — an off-by-one shows
    # as ONE date missing everywhere; provider gaps show as scattered dates).
    if latest is not None:
        import re as _re
        from collections import Counter

        from stockhunter.clock import session_bounds, trading_days_back
        from stockhunter.models import ShBar

        allrows = db.query(ShUniverse).filter(ShUniverse.session_date == latest).all()
        total = len(allrows)
        by_type = Counter((r.type or "?") for r in allrows)
        listed_cs = [r for r in allrows if r.type == "CS" and r.exchange in set(rule.get("exchanges") or []) and not r.witness]
        admitted_rows = sorted([r for r in allrows if r.admitted], key=lambda r: r.symbol)
        need = int(rule.get("min_bars_in_window", rule.get("min_days", 20)))
        days = trading_days_back(latest, int(rule.get("min_days", 20)))
        lo, hi = session_bounds(days[0])[0], session_bounds(days[-1])[0]

        def category(reason: str) -> str:
            return _re.sub(r"\(.*?\)|[\d.,]+[KMB]?", "", reason or "").replace("  ", " ").strip()[:60]

        cats = Counter(category(r.reason) for r in allrows if not r.admitted)
        hist_adm = Counter(r.n_days for r in admitted_rows)
        row("universe admission report", PASS if admitted_rows else FAIL,
            f"session={latest} assets discovered={total} by type={dict(by_type.most_common())} | listed common stocks "
            f"(type CS on {rule.get('exchanges')}, not witness)={len(listed_cs)} | admitted={len(admitted_rows)} (cap {rule.get('max_symbols')}) "
            f"| history among admitted: n_days histogram={dict(sorted(hist_adm.items()))} (need {need} of {len(days)}: "
            f"{days[0]}..{days[-1]}) | exclusions by reason: {cats.most_common(14)}")
        # a sample of 20 admitted, evenly through the alphabet, each with its newest stored daily bar
        sample_rows = []
        if admitted_rows:
            step = max(1, len(admitted_rows) // 20)
            for r in admitted_rows[::step][:20]:
                last_bar = db.query(ShBar.ts).filter(ShBar.symbol == r.symbol, ShBar.tf == "1d").order_by(ShBar.ts.desc()).first()
                sample_rows.append(f"{r.symbol}:{r.type}/{r.exchange} last_1d={last_bar[0].strftime('%Y-%m-%d') if last_bar else None} "
                                   f"n={r.n_days} close={r.last_close} $vol={(r.avg_dollar_volume_20d or 0) / 1e6:.0f}M")
        row("admitted sample (20)", PASS if sample_rows else FAIL, " | ".join(sample_rows) or "nothing admitted")
        # evidence that the excluded are ineligible: three rows per top reason, with the numbers that refused them
        evid = []
        for cat, n in cats.most_common(6):
            ex = [r for r in allrows if not r.admitted and category(r.reason) == cat][:3]
            evid.append(f"[{cat} ×{n}] " + "; ".join(
                f"{r.symbol} '{(r.name or '')[:28]}' {r.type}/{r.exchange} close={r.last_close} "
                f"$vol={((r.avg_dollar_volume_20d or 0) / 1e6):.2f}M n={r.n_days}" for r in ex))
        row("excluded evidence", PASS if evid else UNK, " || ".join(evid))
        # the fund filter, audited: which word refused each name, and the rows a company suffix would have rescued
        fund = [r for r in allrows if r.type == "ETF?"]
        words = Counter((_re.search(r"says '([^']+)'", r.reason or "") or [None, "(unrecorded — list built before 5.171)"])[1] for r in fund)
        # The CURRENT classifier re-judges every stored name: a stored "fund" it now calls CS is a false
        # exclusion the next rebuild will admit (5.173: "Fund, Inc." is a closed-end fund, not a company —
        # the 5.171 suffix test called 166 of them false and was wrong).
        try:
            from stockhunter.provider.alpaca import classify_name
        except Exception:  # noqa: BLE001
            classify_name = None
        reclass = Counter()
        now_cs = []
        if classify_name:
            for r in allrows:
                k, _n = classify_name(r.symbol, r.name or "")
                if k != (r.type or ""):
                    reclass[f"{r.type}→{k}"] += 1
                    if r.type == "ETF?" and k == "CS":
                        now_cs.append(r)
        fsample = [f"{r.symbol} '{(r.name or '')[:40]}' {r.exchange}" for r in fund[::max(1, len(fund) // 20)][:20]]
        other_types = Counter(r.type for r in allrows if r.type not in ("CS", "ETF?"))
        row("fund filter audit", PASS if classify_name and not now_cs else UNK,
            f"fund-name exclusions={len(fund)} by matched word={words.most_common(12)} | stored 'fund' rows the current "
            f"classifier calls CS (false exclusions, must be 0)={len(now_cs)} {[r.symbol + ' ' + (r.name or '')[:30] for r in now_cs[:8]]} "
            f"| what the current classifier changes on this list (stored→now)={dict(reclass.most_common(10))} "
            f"| other non-CS types stored={dict(other_types)} | sample: {fsample}")
        # history diagnosis: for the listed common stocks below the requirement, WHICH window dates are missing
        short = [r for r in listed_cs if r.n_days < need]
        hist_short = Counter(r.n_days for r in short)
        # Each short symbol's gap PATTERN decides (5.174: 32 new listings all miss the window's first days,
        # which the 5.173 "one date ≥ 90 %" rule misread as an off-by-one):
        #   edge     — exactly the first or the last day missing → a request / fill-check off-by-one (a fault)
        #   prefix   — the missing days are the first k of the window → history begins later (a new listing,
        #              correctly refused as unmeasured)
        #   none     — no bar at all in the window → never traded / relisted under this symbol
        #   scattered — holes inside the window → provider gaps or halts
        pattern: Counter = Counter()
        scattered_syms: list[str] = []
        probe_n = 0
        for r in short[:80]:
            have = {t[0].astimezone(timezone.utc).date() if t[0].tzinfo else t[0].date() for t in
                    db.query(ShBar.ts).filter(ShBar.symbol == r.symbol, ShBar.tf == "1d", ShBar.ts >= lo, ShBar.ts <= hi).all()}
            probe_n += 1
            missing = [d for d in days if d not in have]
            if not missing:
                pattern["complete"] += 1
            elif len(missing) == len(days):
                pattern["none"] += 1
            elif missing == [days[0]] or missing == [days[-1]]:
                pattern["edge"] += 1
            elif missing == days[:len(missing)]:
                pattern["prefix"] += 1
            else:
                pattern["scattered"] += 1
                scattered_syms.append(f"{r.symbol}:{[d.isoformat()[5:] for d in missing][:4]}")
        if short:
            edge_share = pattern["edge"] / probe_n if probe_n else 0.0
            if edge_share >= 0.5:
                verdict, diag = FAIL, f"OFF-BY-ONE at the window edge for {edge_share:.0%} of probed symbols — a request or fill-check fault"
            elif pattern["scattered"]:
                verdict, diag = UNK, f"holes inside the window for {pattern['scattered']} symbols — provider gaps or halts: {scattered_syms[:6]}"
            else:
                verdict, diag = PASS, ("every short symbol's history simply begins after the window start (new or relisted) — "
                                       "unmeasured, correctly refused; no query fault")
            row("history diagnosis", verdict,
                f"listed common stocks below {need} bars={len(short)} of {len(listed_cs)} n_days histogram={dict(sorted(hist_short.items()))} "
                f"| window {days[0]}..{days[-1]} | gap pattern among {probe_n} probed: {dict(pattern)} → {diag}")
        else:
            row("history diagnosis", PASS, f"every listed common stock with history has all {need} bars in {days[0]}..{days[-1]} "
                                          f"(the 5.170 off-by-one — a daily request starting at 09:30 missed the first 04:00-stamped bar — is gone)")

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
        if last_run.status == "RUNNING":
            age_s = (datetime.now(timezone.utc) - last_run.started_at.replace(tzinfo=last_run.started_at.tzinfo or timezone.utc)).total_seconds()
            row("scanner operation", UNK if age_s < 600 else FAIL,
                f"last run {last_run.run_id} is RUNNING ({age_s:.0f}s since start) — not a fault; a scan with the event gate takes "
                f"~30–90 s (one news call + one EDGAR call per symbol). {'ABANDONED?' if age_s >= 600 else 'See the last COMPLETE run below.'}")
            last_run = (db.query(ShScanRun).filter(ShScanRun.job == "scan", ShScanRun.status != "RUNNING")
                        .order_by(ShScanRun.started_at.desc()).first()) or last_run
            st = db.query(ShCandidate.status, func.count(ShCandidate.id)).filter(ShCandidate.run_id == last_run.run_id).group_by(ShCandidate.status).all()
            why = db.query(ShCandidate.reject_reason, func.count(ShCandidate.id)).filter(ShCandidate.run_id == last_run.run_id, ShCandidate.status != "QUALIFIED") \
                .group_by(ShCandidate.reject_reason).order_by(func.count(ShCandidate.id).desc()).limit(5).all()
        row("scanner operation (last finished)" if last_run.status != "RUNNING" else "scanner operation", PASS if last_run.status == "COMPLETE" else FAIL,
            f"last run {last_run.run_id} status={last_run.status} reason={last_run.reason!r} tier={last_run.tier} provider={src} counts={last_run.counts} "
            f"statuses={dict(st)} reasons={[(r[:70], n) for r, n in why]} witness={(last_run.witness or {}).get('feed')}")
        row("scanner stages (last run)", *stages(last_run.status, last_run.counts or {}))
        # agreement (5.181): the cards page, the run row and the signal ledger must name the same run and counts
        try:
            from stockhunter.readmodel import session_cards
            pg = session_cards(db, datetime.now(timezone.utc))
            pr = pg.get("run") or {}
            n_new_sigs = db.query(ShSignal).filter(ShSignal.first_run_id == last_run.run_id).count()
            n_touched = db.query(ShSignal).filter(ShSignal.last_run_id == last_run.run_id).count()
            q = (last_run.counts or {}).get("qualified")
            agree = (pr.get("run_id") == last_run.run_id)
            row("run / cards / ledger agree", PASS if (agree and q is not None and n_new_sigs <= q) else UNK,
                f"run row {last_run.run_id} {last_run.status} qualified={q} | cards page reads run {pr.get('run_id')} ({pr.get('status')}, ok={pr.get('ok')}) "
                f"| ledger: signals first created by this run={n_new_sigs}, signals touched by it={n_touched} (qualified rows re-seen keep their signal) "
                f"| session: {pg['counts']}")
        except Exception as exc:  # noqa: BLE001
            row("run / cards / ledger agree", UNK, f"{type(exc).__name__}: {str(exc)[:120]}")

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
            f"witness={(d['witness'] or {}).get('feed')} counts={d['counts']} sample={sample}")
        row("scanner stages (now)", *stages(run.status, run.counts or {}))
        # what the provider returns for TODAY, symbol by symbol, in this tier (5.174)
        try:
            from stockhunter.universe import admitted_symbols as _adm

            uni_now = _adm(db, run.session_date) if run.session_date else []
            probe_syms = [u.symbol for u in uni_now[::max(1, len(uni_now) // 5)][:5]]
            if probe_syms and hasattr(provider, "snapshot_all"):
                t1 = datetime.now(timezone.utc)
                sn_ = provider.snapshot_all(probe_syms) if getattr(provider, "prefers_many", False) else \
                    [x for x in provider.snapshot_all() if x.symbol in probe_syms]
                row("snapshot probe (5 admitted)", PASS if any(x.price is not None for x in sn_) else FAIL,
                    f"tier={run.tier} request_at={_iso(t1)} " + " | ".join(
                        f"{x.symbol} price={x.price} price_ts={_iso(x.price_ts)} day_vol={x.day_volume} prev_close={x.prev_close}" for x in sn_)
                    + " — price=None means the provider has no daily bar for today yet in this tier")
        except Exception as exc:  # noqa: BLE001
            row("snapshot probe (5 admitted)", UNK, f"{type(exc).__name__}: {str(exc)[:120]}")
        why2 = db.query(ShCandidate.status, ShCandidate.reject_reason, func.count(ShCandidate.id)) \
            .filter(ShCandidate.run_id == run.run_id).group_by(ShCandidate.status, ShCandidate.reject_reason) \
            .order_by(func.count(ShCandidate.id).desc()).limit(12).all()
        row("rejection reasons (now)", PASS if why2 else UNK, " | ".join(f"{st_} ×{n}: {(r or '')[:70]}" for st_, r, n in why2) or "no candidate rows")

    # 4b. the catalyst audit (docs/STOCK_HUNTER_CATALYSTS_AUDIT.md §6): measured, never assumed
    if a.catalyst_probe:
        if provider is None or not hasattr(provider, "catalyst_probe"):
            row("catalyst sources", NR, "no real provider with a probe (alpaca only)")
        else:
            try:
                cp = provider.catalyst_probe()
                ev["catalyst_probe"] = cp
                nv = cp.get("news", {})
                ca = cp.get("corporate_actions", {})
                row("news source", PASS if nv.get("articles") else (FAIL if nv.get("kind") == "AUTH" else UNK),
                    f"Alpaca News (Benzinga) HTTP {nv.get('http_status')} {nv.get('kind', '')} {nv.get('detail', '')} articles={nv.get('articles')} "
                    f"sources={nv.get('sources')} newest_created_at={nv.get('newest_created_at')} age={nv.get('newest_age_min')}min "
                    f"fields={nv.get('fields')} paged={nv.get('next_page_token')} → {nv.get('verdict')}")
                row("corporate actions source", PASS if ca.get("types_seen") else (FAIL if ca.get("kind") == "AUTH" else UNK),
                    f"HTTP {ca.get('http_status')} {ca.get('kind', '')} {ca.get('detail', '')} types_seen={ca.get('types_seen')} → {ca.get('verdict')} "
                    f"(dividends/splits/mergers only — not an earnings source)")
                row("earnings source", NR, cp.get("earnings", ""))
            except Exception as exc:  # noqa: BLE001
                row("catalyst sources", UNK, f"probe failed: {type(exc).__name__}: {str(exc)[:120]}")

    # 4c. gate F, live (5.179): the checks a candidate goes through BEFORE it can be QUALIFIED
    if a.catalyst_check and provider is not None:
        from stockhunter.catalysts import check_symbols, judge
        from stockhunter.scanner import make_edgar, recorder

        syms = [x.strip().upper() for x in a.catalyst_check.split(",") if x.strip()]
        ccfg = load_thresholds().get("catalysts") or {}
        edgar = make_edgar(s)
        row("edgar configured", PASS if edgar else FAIL,
            "User-Agent present (name + e-mail)" if edgar else "BB_STOCKHUNTER_SEC_USER_AGENT empty — filings read UNAVAILABLE and the gate FLAGS")
        t0 = datetime.now(timezone.utc)
        facts = check_symbols(db, provider, edgar, syms, t0, ccfg, recorder(db, provider.name, f"verify-gate-{t0:%H%M%S}"))
        db.commit()
        for sym in syms:
            j = judge(sym, "BUY", facts.get(sym) or {}, t0, ccfg)
            n, f, e = j["news"], j["filings"], j["earnings"]
            row(f"gate F {sym}", PASS if j["decision"] == "ALLOW" else UNK,
                f"class {j['class']} decision={j['decision']} ({j['decision_reason'][:90]}) | news: {n['status']} n={n['n']} "
                f"{('err=' + n['error']) if n['error'] else ''} newest={(n['items'][0]['published_at'] if n['items'] else None)} "
                f"src={(n['items'][0]['source'] if n['items'] else None)} '{(n['items'][0]['headline'][:60] if n['items'] else '')}' | "
                f"filings: {f['status']} n={f['n']} {('err=' + f['error']) if f['error'] else ''} "
                f"{[(x['form'], x['items'], x['filed']) for x in f['items'][:3]]} | earnings: {e['status']} | checked {j['checked_at'][11:19]}Z")
        ev["gate_f"] = {sym: judge(sym, "BUY", facts.get(sym) or {}, t0, ccfg) for sym in syms}

    # 4d. the seven-day report (5.183)
    if a.report_7d:
        from datetime import date as _date

        from stockhunter.readmodel import performance_7d, report_as_of

        r7 = performance_7d(db, report_as_of(_date.fromisoformat(a.as_of)) if a.as_of else datetime.now(timezone.utc))
        ev["report_7d"] = r7
        q = r7["resolved"]
        row("seven-day report", UNK if q["n"] < 20 else PASS,
            f"{r7['from']}→{r7['to']} {r7['label']} | scans={r7['candidates']['runs']} candidates={r7['candidates']['by_status']} "
            f"| signals={r7['signals']} | resolved n={q['n']} W/L/BE={q['wins']}/{q['losses']}/{q['breakeven']} win_rate={q['win_rate_pct']}% "
            f"of {q['win_rate_denominator']} mean={q['mean_r']} median={q['median_r']} expectancy_net={q['expectancy_net_r']} (n_cost={q['n_with_cost_model']}) "
            f"PF={q['profit_factor']} maxDD={q['max_drawdown_r']} hits={q['hits']} by_exit={q['by_exit']} stop_target_only={q['stop_target_only']} "
            f"t_entry={q['avg_time_to_entry_min']} t_out={q['avg_time_to_outcome_min']} "
            f"| rejections_by_gate={r7['candidates']['rejections_by_gate']} | data_quality={r7['data_quality']} | by_family={ {k: (c['resolved'], c['signals']) for k, c in r7['by']['family'].items()} }")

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
        f"cap={s.new_per_day_scanner} NEW setups/day scanner-wide (operator INCLUDED; subscribers ≤ min({s.daily_cap}, {s.new_per_day_scanner})), "
        f"regular_session_only={s.alerts_regular_session_only}, alert_on_synthetic={s.alert_on_synthetic}")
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
    try:
        from stockhunter.models import ShDataManifest, ShResearchHoldoutSpend, ShResearchRun
        from stockhunter.research.registry import load_registry

        reg = load_registry()
        runs = db.query(ShResearchRun).count()
        spends = db.query(ShResearchHoldoutSpend).count()
        last_run = db.query(ShResearchRun).order_by(ShResearchRun.written_at.desc()).first()
        manifests = db.query(ShDataManifest).order_by(ShDataManifest.started_at.desc()).limit(3).all()
        row("performance harness", UNK if runs == 0 else PASS,
            f"research-v1 BUILT (5.186, regime L: B0 + groups E, B; A/C/D wait for the backfill, R2) registry hash={reg['hash']} variants=40 | "
            f"research runs={runs} holdout spends={spends} last={last_run.run_id + ' ' + last_run.variant + ' ' + str((last_run.result or {}).get('verdict', {}).get('ALL', {}).get('word', '')) if last_run else 'none'} | "
            f"manifests={[(m.manifest_id, m.status, (m.received or {}).get('symbols'), (m.received or {}).get('bars_inserted')) for m in manifests] or 'none — run scripts.stock_hunter_backfill_daily'} | "
            f"resolved REAL signals={resolved}. UNKNOWN until a run is recorded; no edge is claimed by any row here.")
    except Exception as exc:  # noqa: BLE001
        row("performance harness", NR, f"research package not loadable: {type(exc).__name__}: {str(exc)[:160]}")
    # 9. bars storage (the research ledger lives here; retention 400 days since 5.186)
    try:
        from stockhunter.models import ShBar

        n5, lo5 = db.query(func.count(ShBar.id), func.min(ShBar.ts)).filter(ShBar.tf == "5m").one()
        n1, lo1 = db.query(func.count(ShBar.id), func.min(ShBar.ts)).filter(ShBar.tf == "1d").one()
        size = None
        if db.get_bind().dialect.name == "postgresql":
            from sqlalchemy import text

            size = db.execute(text("select pg_size_pretty(pg_total_relation_size('sh_bars'))")).scalar()
        first_prune = (lo5 + timedelta(days=int(s.bars_5m_retention_days))).date().isoformat() if lo5 else None
        row("bars storage", PASS, f"5m bars={n5} oldest={lo5} · 1d bars={n1} oldest={lo1} · sh_bars size={size or 'n/a (not postgres)'} · "
                                  f"retention={s.bars_5m_retention_days} days → the oldest 5m bar is pruned on {first_prune}")
    except Exception as exc:  # noqa: BLE001
        row("bars storage", NR, f"{type(exc).__name__}: {str(exc)[:160]}")

    print("-" * 100)
    print(json.dumps({"evidence": ev}, indent=1, default=str)[:6000])
    db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
