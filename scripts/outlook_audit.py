"""Outlook identity audit (v4.59).

For each requested symbol, print every stored outlook row (id, symbol,
horizon, created/valid timestamps, source, thesis head) and then the
EXACT row each desk page would use for weekly and monthly — with the
identity assertion applied, so a mismatch prints as a refusal, never as
another asset's outlook.

Usage (inside the app container):
    python -m scripts.outlook_audit GOLD SILVER US100 ETH DXY
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.models.trading import Outlook
from app.services.outlook import HORIZONS, _latest


def main(symbols: list[str]) -> int:
    db = SessionLocal()
    try:
        for raw in symbols:
            sym = raw.upper().strip()
            rows = (db.query(Outlook).filter(Outlook.symbol == sym)
                    .order_by(Outlook.created_at.desc()).all())
            print(f"\n=== {sym} — {len(rows)} stored outlook row(s) ===")
            for r in rows:
                print(f"  id={r.id}  symbol={r.symbol}  type={r.horizon}"
                      f"  created={r.created_at}  valid_until={r.valid_until}"
                      f"  source={r.source!r}  thesis={r.thesis[:60]!r}")
            for horizon in HORIZONS:
                row = _latest(db, sym, horizon)
                if row is None:
                    print(f"  desk {horizon:8s}: ABSENT — no row; the desk "
                          f"never invents one and DXY is never a fallback")
                elif row.symbol != sym:
                    print(f"  desk {horizon:8s}: 🚨 OUTLOOK IDENTITY MISMATCH "
                          f"— asked {sym}, storage returned {row.symbol} "
                          f"(id {row.id}); the page refuses to render it")
                else:
                    print(f"  desk {horizon:8s}: uses id={row.id} "
                          f"symbol={row.symbol} type={row.horizon} "
                          f"created={row.created_at}")
        # Cross-check: any symbol whose stored thesis mentions DXY while
        # the row is not DXY's — the "wrong weekly context" fingerprint
        # when the poster reused a macro thesis across assets.
        sus = (db.query(Outlook)
               .filter(Outlook.symbol != "DXY",
                       Outlook.thesis.contains("DXY")).all())
        if sus:
            print(f"\n⚠ {len(sus)} non-DXY outlook row(s) whose THESIS "
                  f"mentions DXY — stored under the right symbol but "
                  f"carrying macro text; that is a poster-content issue, "
                  f"not a lookup bug:")
            for r in sus:
                print(f"  id={r.id} symbol={r.symbol} type={r.horizon} "
                      f"source={r.source!r} thesis={r.thesis[:70]!r}")
        else:
            print("\nno non-DXY rows mention DXY in their thesis")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    args = sys.argv[1:] or ["GOLD", "SILVER", "US100", "ETH", "DXY"]
    raise SystemExit(main(args))
