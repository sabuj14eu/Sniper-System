"""INVESTMENT PLAN — the FULL daily history of named crypto pairs from Binance (5.321; Shyam's word of
2027-01-01: "approved for you all", design §5.4).

    docker compose exec -T cryptohunter python -m scripts.investplan_fetch_daily --symbols BTCUSDT,ETHUSDT
    docker compose exec -T cryptohunter python -m scripts.investplan_fetch_daily --symbols BTCUSDT,ETHUSDT --write

WHY. The service keeps the newest 1000 daily candles of a pair (about 2.7 years). The Investment Plan grades
under 3 years THIN, and a one-month holding time has about 33 independent windows on 1000 days against 114 on
the pair's whole life. The evidence is in the exchange's own history; this fetches it.

WHAT IT DOES, and nothing else:
- asks Binance's public market-data host for 1d candles from --from (default 2017-01-01) to now;
- WITHOUT --write: counts what is served, what is stored and what WOULD be added. Nothing is written.
- WITH --write: INSERTS the closed days that are not stored (`cryptohunter.candles.upsert_candles`: the
  database's own ON CONFLICT DO NOTHING). A stored candle is never updated and never deleted; the forming
  day is never stored; a day the exchange did not serve is not invented. It then re-reads the pair's
  coverage row (`validate_coverage`: a count of what is stored, not a candle) and prints what the store
  holds now, so "inserted" is compared with "would add" (a push is not delivered until the receiver says
  what it stored).

It sends no order, reads no key (public market data), and touches no table but `ch_candles` and the pair's
own `ch_coverage` row.

TWO EFFECTS OUTSIDE THE INVESTMENT PLAN (docs/INVESTMENT_PLAN.md, section 5): `/crypto-hunter/investment` reads
every stored daily candle, so its numbers move with the deeper history; and the pair's daily coverage row can
turn GAPPED (Binance's own candle of 2018-02-08 is refused by the integrity check: one missing day).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone

UTC = timezone.utc
DEFAULT_START = datetime(2017, 1, 1, tzinfo=UTC)
_SYMBOL = re.compile(r"^[A-Z0-9]{2,24}$")


def _now() -> datetime:
    return datetime.now(UTC)


def _provider():
    from cryptohunter.provider.binance import BinanceProvider

    return BinanceProvider()


def run(db, provider, symbols: list[str], now: datetime, write: bool, start: datetime = DEFAULT_START) -> dict:
    from cryptohunter.candles import upsert_candles, validate_coverage
    from cryptohunter.clock import aware
    from cryptohunter.history import page_klines
    from cryptohunter.models import ChCandle
    from cryptohunter.provider.base import ProviderError

    out = {"write": write, "ok": True, "symbols": {}}
    for sym in symbols:
        try:
            got = page_klines(provider, sym, "1d", start, now)
        except ProviderError as exc:
            db.rollback()
            out["symbols"][sym] = {"failed": f"{exc.kind}: {exc.detail[:120]}"}
            out["ok"] = False
            continue
        closed = [c for c in got if aware(c.close_time) <= aware(now)]
        have = {aware(r[0]) for r in db.query(ChCandle.open_time).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").all()}
        r = {"served": len(got), "served_closed": len(closed), "forming_dropped": len(got) - len(closed), "stored_before": len(have),
             "would_add": sum(1 for c in closed if aware(c.open_time) not in have),
             "first_day": closed[0].open_time.strftime("%Y-%m-%d") if closed else None, "last_day": closed[-1].open_time.strftime("%Y-%m-%d") if closed else None}
        if write:
            rep = upsert_candles(db, closed, provider.name, now)
            db.commit()
            cov = validate_coverage(db, sym, "1d", provider.name, now)
            db.commit()
            r.update({"inserted": rep["inserted"], "refused": rep["refused"], "problems": rep["problems"],
                      "stored_after": db.query(ChCandle).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").count(),
                      "coverage": f"{cov.status} n={cov.n_candles} gaps={cov.n_gaps}"})
            r["matches"] = r["inserted"] == r["would_add"] - r["refused"] and r["stored_after"] == r["stored_before"] + r["inserted"]
            out["ok"] = out["ok"] and r["matches"]
        out["symbols"][sym] = r
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Full daily history of named crypto pairs from Binance. A dry run unless --write is given.")
    ap.add_argument("--symbols", required=True, help="comma-separated pairs, e.g. BTCUSDT,ETHUSDT")
    ap.add_argument("--from", dest="start", default="2017-01-01", help="first day asked for (UTC), default 2017-01-01")
    ap.add_argument("--write", action="store_true", help="insert the missing closed days; without it nothing is written")
    a = ap.parse_args(argv)
    symbols = [s.strip().upper() for s in a.symbols.split(",") if s.strip()]
    if not symbols or not all(_SYMBOL.match(s) for s in symbols):
        print("not a list of pair names (letters and digits only, e.g. BTCUSDT,ETHUSDT)", file=sys.stderr)
        return 2
    try:
        start = datetime.strptime(a.start, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        print("--from must be a day like 2017-01-01", file=sys.stderr)
        return 2
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        now = _now()
        rep = run(db, _provider(), symbols, now, write=a.write, start=start)
    finally:
        db.close()
    print(f"== Investment Plan: daily history from Binance · {'WRITE' if a.write else 'DRY RUN'} · asked from {a.start} · read {now:%Y-%m-%d %H:%M} UTC ==")
    for sym, r in rep["symbols"].items():
        if "failed" in r:
            print(f"{sym}: FAILED — {r['failed']} (nothing written for this pair)")
            continue
        line = (f"{sym}: served {r['served_closed']} closed days {r['first_day']} .. {r['last_day']} (forming day dropped: {r['forming_dropped']}) · "
                f"stored before {r['stored_before']} · would add {r['would_add']}")
        if a.write:
            line += (f" · inserted {r['inserted']} · refused {r['refused']} · stored now {r['stored_after']} · coverage {r['coverage']} · "
                     f"{'MATCHES' if r['matches'] else 'DOES NOT MATCH — read this line'}")
            if r["problems"]:
                line += f" · first refusals: {r['problems']}"
        print(line)
    if not a.write:
        print("DRY RUN — nothing written")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
