"""STOCK HUNTER — one-time daily-bar backfill for research (5.192; approved by Shyam 2026-11-05, decision 1).

    docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --dry-run
    docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --days 300 --extra SPY,QQQ,IWM

Pulls COMPLETED daily bars (split-adjusted, the plan's own history — nothing is purchased) for today's
admitted universe plus the benchmarks, in batches, and INSERTS the bars the store lacks. A bar already
stored is never updated (the database's own ON CONFLICT DO NOTHING); a day the provider did not return is
recorded as a GAP in `sh_data_manifests`, never filled in, never interpolated, never substituted. The
manifest names the source, the feed, the request window, every symbol's gap count and a fingerprint the
research runs cite. `--dry-run` makes no provider call and writes nothing.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import secrets
import sys
from datetime import date, datetime, timezone


def _fetch(provider, symbols: list[str], start, end, cap: int) -> dict:
    """The provider call with the impossible-count guard where the provider offers it (Alpaca, 5.260)."""
    import inspect

    if "max_bars" in inspect.signature(provider.aggregates_many).parameters:
        return provider.aggregates_many(symbols, "1d", start, end, max_bars=cap)
    return provider.aggregates_many(symbols, "1d", start, end)


def _rss_mb() -> int | None:
    """This process's resident memory in MB, from /proc (Linux); None where /proc is absent."""
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        return None
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=300, help="completed trading days to request, strictly before today")
    ap.add_argument("--extra", default="SPY,QQQ,IWM", help="benchmarks / witnesses to include (comma-separated)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N universe symbols (a rehearsal)")
    ap.add_argument("--batch", type=int, default=200, help="symbols per provider call (Alpaca allows 200)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no provider call, no write")
    ap.add_argument("--chunk-days", type=int, default=120,
                    help="5.260: trading days per provider call; each slice is stored and released before the next")
    ap.add_argument("--max-rss-mb", type=int, default=1200,
                    help="5.260: stop cleanly (manifest INCOMPLETE) before this process holds more memory than this — "
                         "on 2026-12-07 the old whole-batch loop reached 3.0 GB and the kernel killed it AND a live uvicorn")
    a = ap.parse_args(argv)

    from sqlalchemy import func

    from app.database import SessionLocal, init_db
    from stockhunter.bars import upsert_bars
    from stockhunter.clock import ET, is_trading_day, session_bounds, to_et, trading_days_back
    from stockhunter.models import ShDataManifest, ShUniverse
    from stockhunter.provider import make_provider
    from stockhunter.provider.base import ProviderError
    from stockhunter.research.harness import git_commit
    from stockhunter.settings import get_sh_settings

    init_db()
    db = SessionLocal()
    s = get_sh_settings()
    now = datetime.now(timezone.utc)
    today = now.astimezone(ET).date()
    latest = db.query(func.max(ShUniverse.session_date)).scalar()
    syms = [u.symbol for u in db.query(ShUniverse).filter(ShUniverse.session_date == latest, ShUniverse.admitted.is_(True)).order_by(ShUniverse.symbol).all()] if latest else []
    if a.limit:
        syms = syms[:a.limit]
    extras = [x.strip().upper() for x in a.extra.split(",") if x.strip()]
    symbols = sorted(set(syms) | set(extras))
    days = trading_days_back(today, a.days)                      # strictly before today: completed days only
    if not days:
        print("no trading days in the window", file=sys.stderr)
        return 2
    start = datetime(days[0].year, days[0].month, days[0].day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
    end = session_bounds(days[-1])[1]
    batches = (len(symbols) + a.batch - 1) // a.batch
    chunks = [days[k:k + max(1, a.chunk_days)] for k in range(0, len(days), max(1, a.chunk_days))]
    plan = {"kind": "daily_backfill", "provider": s.provider, "feed": getattr(s, "alpaca_feed", ""), "universe_session": latest.isoformat() if latest else None,
            "symbols": len(symbols), "extras": extras, "days_requested": len(days), "from": days[0].isoformat(), "to": days[-1].isoformat(),
            "batches": batches, "date_slices_per_batch": len(chunks), "max_rss_mb": a.max_rss_mb, "estimated_calls": f"≥ {batches} (one per 200 symbols; more when a page overflows 10,000 bars)"}
    print("PLAN " + json.dumps(plan))
    if a.dry_run:
        print("dry run: no provider call, nothing written.")
        db.close()
        return 0

    provider = make_provider(s)
    manifest = ShDataManifest(manifest_id=f"bf1d-{now:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}", kind="daily_backfill", source=provider.name, feed=getattr(provider, "feed", ""),
                              requested=plan, git_commit=git_commit(), status="RUNNING", started_at=now)
    db.add(manifest)
    db.commit()
    expected = set(days)
    received: dict[str, dict] = {}
    inserted_total, problems_total, failed_batches = 0, 0, []
    stopped_for_memory = None
    anomalies: list[dict] = []
    for i in range(0, len(symbols), a.batch):
        batch = symbols[i:i + a.batch]
        seen: dict[str, set[int]] = {sym: set() for sym in batch}       # ordinals of the dates received, this batch only
        n_batch = bars_batch = 0
        batch_failed = False
        for ch in chunks:
            c_start = datetime(ch[0].year, ch[0].month, ch[0].day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
            c_end = session_bounds(ch[-1])[1]
            c_days = set(ch)
            cap = int(len(batch) * len(ch) * 1.10) + 50          # more bars than this cannot be honest
            try:
                got = _fetch(provider, batch, c_start, c_end, cap)
            except ProviderError as exc:
                if exc.kind in ("TOO_MANY_BARS", "PAGE_LOOP"):
                    # find the symbol(s): one call per symbol for this slice, each with its own small cap
                    print(f"batch {i // a.batch + 1} slice {ch[0]}: {exc.kind} — {exc.detail}; asking symbol by symbol", file=sys.stderr, flush=True)
                    got = {}
                    for sym in batch:
                        try:
                            got.update(_fetch(provider, [sym], c_start, c_end, int(len(ch) * 1.10) + 5))
                        except ProviderError as e1:
                            anomalies.append({"symbol": sym, "slice_from": ch[0].isoformat(), "kind": e1.kind, "detail": str(e1.detail)[:200]})
                            print(f"  {sym}: {e1.kind} — {str(e1.detail)[:160]} (skipped, recorded)", file=sys.stderr, flush=True)
                    exc = None
                if exc is not None:
                    failed_batches.append({"batch": i // a.batch, "slice_from": ch[0].isoformat(), "kind": exc.kind, "detail": str(exc.detail)[:160]})
                    print(f"batch {i // a.batch} slice {ch[0]}: provider {exc.kind} — {str(exc.detail)[:120]}", file=sys.stderr)
                    batch_failed = True
                    continue
            bars = [b for rows in got.values() for b in rows if to_et(b.ts).date() in c_days]
            for b in bars:
                if b.symbol in seen:
                    seen[b.symbol].add(to_et(b.ts).date().toordinal())
            n, problems = upsert_bars(db, bars, provider.name)
            db.commit()
            inserted_total += n
            problems_total += len(problems)
            n_batch += n
            bars_batch += len(bars)
            del got, bars                                             # the slice is stored: let it go before the next one
            gc.collect()
            rss = _rss_mb()
            if rss is not None and rss > a.max_rss_mb:
                stopped_for_memory = f"process memory {rss} MB above the ceiling {a.max_rss_mb} MB after batch {i // a.batch + 1} slice {ch[0]}"
                break
        for sym in batch:
            dates = sorted(date.fromordinal(o) for o in seen[sym])
            missing = sorted(expected - set(dates))
            first = dates[0] if dates else None
            prefix = [d for d in missing if first is not None and d < first]
            holes = [d for d in missing if first is not None and d > first]
            received[sym] = {"n": len(dates), "first": first.isoformat() if first else None, "last": dates[-1].isoformat() if dates else None,
                             "missing": len(missing), "prefix_missing": len(prefix), "holes": len(holes),
                             "holes_sample": [d.isoformat() for d in holes[:10]], "incomplete_fetch": batch_failed or bool(stopped_for_memory)}
        del seen
        print(f"batch {i // a.batch + 1}/{batches}: {len(batch)} symbols, {bars_batch} bars in window, {n_batch} inserted (rest already stored), "
              f"{problems_total} rejected by check_bar so far, process memory {_rss_mb()} MB", flush=True)
        if stopped_for_memory:
            print(f"STOPPED: {stopped_for_memory} — what was stored stays stored; re-run with a smaller --chunk-days or --batch", file=sys.stderr, flush=True)
            failed_batches.append({"batch": i // a.batch, "kind": "MEMORY_CEILING", "detail": stopped_for_memory})
            break
    fp = hashlib.sha1(json.dumps({k: (v["n"], v["first"], v["last"]) for k, v in sorted(received.items())}, sort_keys=True).encode()).hexdigest()[:12]
    summary = {"symbols": len(received), "bars_inserted": inserted_total, "bars_rejected": problems_total,
               "symbols_complete": sum(1 for v in received.values() if v["missing"] == 0),
               "symbols_prefix_only": sum(1 for v in received.values() if v["missing"] and v["holes"] == 0),
               "symbols_with_holes": sum(1 for v in received.values() if v["holes"]),
               "symbols_empty": sum(1 for v in received.values() if v["n"] == 0), "failed_batches": failed_batches,
               "anomalous_symbols": anomalies,
               "per_symbol": received}
    manifest.received = summary
    manifest.fingerprint = fp
    manifest.status = "COMPLETE" if not failed_batches and not anomalies else "INCOMPLETE"
    manifest.finished_at = datetime.now(timezone.utc)
    manifest.note = "gaps are recorded, never filled; a bar already stored was never touched"
    db.commit()
    print("MANIFEST " + json.dumps({k: v for k, v in summary.items() if k != "per_symbol"} | {"manifest_id": manifest.manifest_id, "fingerprint": fp, "status": manifest.status}))
    db.close()
    return 0 if not failed_batches and not anomalies else 1


if __name__ == "__main__":
    sys.exit(main())
