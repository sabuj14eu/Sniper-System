"""Record or list witnessed instrument specifications (v5.98).

A contract size typed from memory is how SILVER became 5000 instead of
the broker's 1000. This script records what a HUMAN RELAYED from a
terminal probe, with the source spelled out, so the row carries its
witness. The reporter (v1.9.0+) records the same rows automatically from
`symbol_info` on every account heartbeat and will overwrite these with
the terminal's own reading.

    python -m scripts.instrument_specs list
    python -m scripts.instrument_specs record --server ICMarketsEU-Demo \
        --source "probe relayed by the bot session 2026-09-23" \
        GOLD=100:0.01:0.01:USD SILVER=1000:0.01:0.01:USD US30=1:0.1:0.1:USD

Each item is SYMBOL=contract[:min[:step[:quote_ccy[:broker_symbol]]]].
"""
from __future__ import annotations

import argparse
import sys

from app.database import SessionLocal
from app.models.trading import InstrumentSpec
from app.services.instrument_specs import upsert


def parse_item(item: str) -> dict:
    sym, _, rest = item.partition("=")
    if not sym or not rest:
        raise SystemExit(f"bad item {item!r}: SYMBOL=contract[:min[:step[:quote[:broker_symbol]]]]")
    parts = rest.split(":")
    d = {"symbol": sym.upper(), "contract_size": float(parts[0])}
    if len(parts) > 1 and parts[1]:
        d["volume_min"] = float(parts[1])
    if len(parts) > 2 and parts[2]:
        d["volume_step"] = float(parts[2])
    if len(parts) > 3 and parts[3]:
        d["quote_ccy"] = parts[3].upper()
    if len(parts) > 4 and parts[4]:
        d["broker_symbol"] = parts[4].upper()
    return d


def record(db, server: str, source: str, items: list[str]) -> list[InstrumentSpec]:
    rows = []
    for it in items:
        d = parse_item(it)
        rows.append(upsert(db, d.pop("symbol"), d.pop("contract_size"), server=server, source=source, **d))
    db.commit()
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("record")
    r.add_argument("--server", required=True)
    r.add_argument("--source", required=True, help="who witnessed these numbers, and when")
    r.add_argument("items", nargs="+")
    a = ap.parse_args(argv)
    db = SessionLocal()
    try:
        if a.cmd == "record":
            rows = record(db, a.server, a.source, a.items)
            for x in rows:
                print(f"recorded {x.symbol:8s} contract {x.contract_size:g} min {x.volume_min} step {x.volume_step} "
                      f"{x.quote_ccy} on {x.server} — {x.source}")
            return 0
        rows = db.query(InstrumentSpec).order_by(InstrumentSpec.server, InstrumentSpec.symbol).all()
        if not rows:
            print("no instrument specs on record — Lots (real) is blank everywhere")
        for x in rows:
            print(f"{x.server:20s} {x.symbol:8s} ({x.broker_symbol or '-':8s}) contract {x.contract_size:g} "
                  f"min {x.volume_min} step {x.volume_step} {x.quote_ccy} witnessed {x.witnessed_at:%Y-%m-%d %H:%M} — {x.source}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
