"""CRYPTO HUNTER — the box verification (v5.185). Run INSIDE the cryptohunter container:

    docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify [--scan] [--report-7d] [--as-of YYYY-MM-DD]

Every row is PASS / FAIL / NOT RUNNABLE / UNKNOWN with the evidence beside it (timestamps from BOTH clocks, the
exchange's and the box's). A connection is not a scan; a scan is not a setup; a setup is not a fill; nothing here
places an order. The output is the paste that proves a deployment — nothing is reported verified without it.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone

PASS, FAIL, NR, UNK = "PASS", "FAIL", "NOT RUNNABLE", "UNKNOWN"


def _iso(dt):
    return dt.isoformat() if dt else None


def probe_symbols(provider, urule: dict) -> tuple[str, str]:
    """Evidence for a -1100: every candidate symbol vs Binance's pattern; then the batched ticker call at 2 / 20 / 50 / 100
    entries of the real list; on a refusal, bisect the failing chunk to the smallest refused set. Weight: ≤ ~10 calls."""
    from cryptohunter.provider.base import ProviderError
    from cryptohunter.provider.binance import invalid_symbols, sanitized_request
    from cryptohunter.universe import is_leveraged_token

    infos = provider.exchange_info()
    quotes = set(urule.get("quote_assets") or ["USDT"])
    cand = [s.symbol for s in infos if s.quote in quotes and s.status == "TRADING" and s.spot_allowed is not False and not is_leveraged_token(s.base)]
    bad = invalid_symbols(cand)
    lines = [f"exchangeInfo {len(infos)} symbols · {len(cand)} USDT/TRADING/spot candidates · pattern offenders: {bad[:10] or 'none'}"]
    if bad:
        return FAIL, " | ".join(lines)

    def ask(chunk):
        try:
            provider.tickers_24h(chunk)
            return None
        except ProviderError as exc:
            return exc

    for n in (2, 20, 50, 100):
        chunk = cand[:n]
        exc = ask(chunk)
        lines.append(f"n={n}: {'OK' if exc is None else exc.kind + ' ' + exc.detail[:160]}")
        if exc is not None and exc.http_status == 400:
            lo = chunk
            while len(lo) > 1:
                half = len(lo) // 2
                a_, b_ = lo[:half], lo[half:]
                if ask(a_) is not None:
                    lo = a_
                elif ask(b_) is not None:
                    lo = b_
                else:
                    lines.append(f"both halves of {len(lo)} pass alone — the refusal depends on the COMBINATION/length, not one entry")
                    break
            lines.append(f"smallest refused set: {lo if len(lo) <= 8 else sanitized_request('/api/v3/ticker/24hr', lo)}")
            return FAIL, " | ".join(lines)
    return PASS, " | ".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--scan", action="store_true", help="run one scan cycle now (writes rows; alerts obey the cap and the switches)")
    p.add_argument("--report-7d", action="store_true")
    p.add_argument("--as-of", default=None)
    p.add_argument("--json", action="store_true")
    p.add_argument("--probe-symbols", action="store_true", help="bisect the exchange's answer to the batched `symbols` ticker call down to the offending entry")
    a = p.parse_args(argv)

    from app.database import SessionLocal, init_db
    from cryptohunter import WITNESSES
    from cryptohunter.clock import candle_close, last_closed_open, two_clock_witnesses
    from cryptohunter.config import ConfigError, load_thresholds, load_universe_rule
    from cryptohunter.provider import make_provider
    from cryptohunter.provider.base import ProviderError
    from cryptohunter.settings import get_ch_settings

    init_db()
    db = SessionLocal()
    s = get_ch_settings()
    now = datetime.now(timezone.utc)
    report: dict = {"as_of": _iso(now), "provider_setting": s.provider, "rows": {}}

    def row(name, verdict, detail):
        report["rows"][name] = {"verdict": verdict, "detail": detail}
        print(f"{verdict:12} {name:30} {detail}")

    print(f"CRYPTO HUNTER VERIFY · {now:%Y-%m-%d %H:%M:%S}Z · provider setting={s.provider} enabled={s.enabled} alerts={s.alerts_enabled}")
    print("-" * 110)
    # 0. config
    try:
        cfg = load_thresholds(s.config_path)
        urule = load_universe_rule(s.universe_path)
        row("config", PASS, f"thresholds version {cfg['version']} (validated={cfg.get('validated')}), universe rule version {urule['version']}")
    except ConfigError as exc:
        row("config", FAIL, str(exc))
        return 2
    # 1. provider + clock witnesses
    try:
        provider = make_provider(s)
    except ProviderError as exc:
        row("provider", FAIL, f"NOT CONFIGURED: {exc.detail}")
        provider = None
    if provider is None:
        pass
    elif provider.name == "synthetic":
        row("real market-data connection", FAIL, "provider is SYNTHETIC — fabricated prices; TEST DATA, never alerted; not a market connection")
    else:
        t0 = datetime.now(timezone.utc)
        try:
            provider.ping()
            st = provider.server_time()
            t1 = datetime.now(timezone.utc)
            cw = two_clock_witnesses(t1, st.server_time, float((cfg.get("freshness") or {}).get("clock_skew_limit_s", 5)))
            row("real market-data connection", PASS if st.server_time else FAIL,
                f"{provider.name} {s.binance_base_url} ping+time HTTP 200 at {t0:%H:%M:%S}Z rtt {(t1 - t0).total_seconds():.2f}s · serverTime={_iso(st.server_time)} · "
                f"used weight {provider.weight_used()}")
            row("two clock witnesses", PASS if cw.state == "OK" else FAIL, f"{cw.state} skew {cw.skew_s}s (limit {cw.limit_s}) {cw.reason}")
        except ProviderError as exc:
            row("real market-data connection", FAIL, f"{exc.kind}: {exc.detail}")
            row("two clock witnesses", NR, "no connection")
    # 2. freshness on the witnesses: 24h ticker, book ticker, newest CLOSED 5m candle vs the forming one
    if provider is not None and provider.name != "synthetic":
        try:
            t0 = datetime.now(timezone.utc)
            tick = {t.symbol: t for t in provider.tickers_24h(list(WITNESSES))}
            books = {b.symbol: b for b in provider.book_tickers(list(WITNESSES))}
            t1 = datetime.now(timezone.utc)
            lines, ok = [], True
            for w in WITNESSES:
                tk, bk = tick.get(w), books.get(w)
                if tk is None or bk is None:
                    lines.append(f"{w}: ticker {'ok' if tk else 'MISSING'} book {'ok' if bk else 'MISSING'}")
                    ok = False
                    continue
                lines.append(f"{w} last={tk.last_price} qv24h={tk.quote_volume:,.0f} ticker_close={_iso(tk.close_time)} bid/ask={bk.bid}/{bk.ask} spread={bk.spread_bps}bps request_at={_iso(t0)}")
            row("ticker + book freshness", PASS if ok else FAIL, " | ".join(lines))
            kl = provider.klines("BTCUSDT", "5m", None, None, 3)
            t2 = datetime.now(timezone.utc)
            closed = [c for c in kl if c.close_time <= t2]
            forming = [c for c in kl if c.close_time > t2]
            exp = last_closed_open(t2, "5m")
            if closed:
                age = (t2 - closed[-1].close_time).total_seconds() / 60
                st_ = PASS if (closed[-1].open_time == exp and age <= 5 + 3) else FAIL
                row("closed-candle freshness", st_, f"BTCUSDT newest CLOSED 5m open={_iso(closed[-1].open_time)} (expected {_iso(exp)}) age_of_close={age:.1f}min · "
                                                   f"forming candle served={len(forming)} (dropped by the caller) · request_at={_iso(t2)}")
            else:
                row("closed-candle freshness", FAIL, "no closed 5m candle served")
            d = provider.depth("BTCUSDT", 20)
            from cryptohunter.book import analyse

            an = analyse(d, 0.5)
            row("order-book snapshot", PASS if an.get("status") == "OK" else FAIL, f"BTCUSDT lastUpdateId={d.last_update_id} bid {an.get('best_bid')} ask {an.get('best_ask')} "
                                                                                   f"spread {an.get('spread_bps')}bps depth±0.5% bid {an.get('bid_depth_quote')} ask {an.get('ask_depth_quote')} fetched={_iso(d.received_at)}")
            row("rate limit headroom", PASS if provider.weight_used() < s.weight_budget_per_min else FAIL,
                f"X-MBX-USED-WEIGHT-1M={provider.weight_used()} budget={s.weight_budget_per_min} hard limit 6000 · calls this run {provider.calls_made()}")
        except ProviderError as exc:
            row("ticker + book freshness", FAIL, f"{exc.kind}: {exc.detail}")
    else:
        for name in ("ticker + book freshness", "closed-candle freshness", "order-book snapshot", "rate limit headroom"):
            row(name, NR, "no real provider")
    # 2b. the symbols probe: the SAME list the universe builds, checked against Binance's pattern, then asked for in chunks,
    #     bisected on a refusal so the paste names the exact request, the exact answer and the exact offender
    if a.probe_symbols and provider is not None and provider.name != "synthetic":
        row("symbols probe", *probe_symbols(provider, urule))
    # 3. service health from the ledger
    from cryptohunter.health import service_health

    h = service_health(db, now, s, cfg)
    # 3a. schema: the exchange's lastUpdateId exceeds 32 bits; the stored column must be BIGINT (postgres refuses otherwise)
    try:
        from sqlalchemy import inspect as sa_inspect

        bind = db.get_bind()
        col = next(c for c in sa_inspect(bind).get_columns("ch_book_snapshots") if c["name"] == "last_update_id")
        typ = str(col["type"]).upper()
        if bind.dialect.name == "postgresql":
            row("schema ch_book_snapshots.last_update_id", PASS if "BIGINT" in typ else FAIL,
                f"{typ} on postgresql" + ("" if "BIGINT" in typ else " — run: ALTER TABLE ch_book_snapshots ALTER COLUMN last_update_id TYPE BIGINT;"))
        else:
            row("schema ch_book_snapshots.last_update_id", PASS, f"{typ} on {bind.dialect.name} (64-bit integers)")
    except Exception as exc:  # noqa: BLE001
        row("schema ch_book_snapshots.last_update_id", UNK, f"could not inspect: {exc}")
    row("service health (heartbeats)", PASS if h["service"]["state"] in ("LIVE",) else UNK if h["service"]["state"] == "UNKNOWN" else FAIL,
        f"state={h['service']['state']} enabled={h['service']['enabled']} scan={h['jobs']['scan']['state']} deliver={h['jobs']['deliver']['state']} "
        f"outcomes={h['jobs']['outcomes']['state']} controls={h['controls']}")
    ls = h["last_scan"]
    row("last scan status", PASS if (ls and ls["status"] == "COMPLETE") else UNK if ls is None else FAIL,
        "no scan yet" if ls is None else f"{ls['run_id']} {ls['status']} {ls['reason'][:80]} started={ls['started_at']} data_ts={ls['data_ts']} counts={json.dumps(ls['counts'])[:300]}")
    row("market-data freshness (stored)", PASS if h["market_data"]["state"] == "LIVE" else UNK if h["market_data"]["state"] == "UNKNOWN" else FAIL,
        json.dumps(h["market_data"]["witnesses"])[:300])
    row("order-book freshness (stored)", PASS if h["order_book"]["state"] == "LIVE" else UNK, json.dumps(h["order_book"]))
    row("latest signal time", UNK if h["latest_signal"]["real"] is None else PASS, json.dumps(h["latest_signal"]))
    row("last completed candle", PASS if h["last_completed_candle"] else UNK, str(h["last_completed_candle"]))
    row("configuration version", PASS, f"{h['config_version']} alerts_enabled={h['alerts_enabled']} operator_channel={h['operator_channel']}{' (' + h['operator_channel_source'] + ')' if h.get('operator_channel_source') else ''} universe rule {urule['version']}")
    from cryptohunter.readmodel import universe_snapshots, universe_summary

    snaps = universe_snapshots(db, 1)
    if snaps:
        us = universe_summary(db, snaps[0]["snapshot_id"])
        row("universe summary", PASS if us["admitted"] else FAIL,
            f"{snaps[0]['snapshot_id']} built {us['built_at']} · {us['admitted']} admitted of {us['total']} · excluded by: " +
            " · ".join(f"{k} {n}" for k, n in sorted(us["excluded_by"].items(), key=lambda kv: -kv[1])))
    else:
        row("universe summary", UNK, "no snapshot yet")
    # 4. an optional scan now
    if a.scan and provider is not None:
        from cryptohunter.readmodel import run_dict
        from cryptohunter.scanner import run_scan

        r = run_dict(run_scan(db, provider, datetime.now(timezone.utc), s))
        row("scan now", PASS if r["status"] == "COMPLETE" else FAIL, f"{r['run_id']} {r['status']} {r['reason'][:100]} counts={json.dumps(r['counts'])[:400]} calls={r['provider'].get('calls')}")
    # 5. the seven-day report
    if a.report_7d:
        from cryptohunter.readmodel import performance_7d, report_as_of

        rep = performance_7d(db, report_as_of(a.as_of) if a.as_of else now)
        row("report 7d", PASS, f"{rep['from']}→{rep['to']} {rep['label']} signals={json.dumps(rep['signals'])} resolved={json.dumps({k: rep['resolved'][k] for k in ('n', 'wins', 'losses', 'gross_r', 'net_r', 'by_exit')})}")
        report["report_7d"] = rep
    if a.json:
        print(json.dumps(report, indent=2, default=str))
    db.close()
    return 0 if all(r["verdict"] != FAIL for r in report["rows"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
