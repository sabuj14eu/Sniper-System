"""v5.141 — the platform side of the v7 `news_evidence` flow, read from the
stored rows: for one symbol, the newest v7 decision rows, which of the
organ's fields each carries, and what the desk's reader concludes. Prints;
changes nothing. The WRITER is v7 (bot box); this shows what arrived.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.news_evidence_check GOLD
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.models.trading import DecisionEvent
from app.services.alignment import _news_evidence_scan


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    symbol = (argv[0] if argv else "GOLD").upper()
    db = SessionLocal()
    try:
        rows = (db.query(DecisionEvent).filter(DecisionEvent.symbol == symbol, DecisionEvent.system == "v7")
                .order_by(DecisionEvent.id.desc()).limit(15).all())
        print(f"{symbol}: newest {len(rows)} v7 decision rows (raw_payload keys of the news-evidence organ)")
        for r in rows:
            p = r.raw_payload or {}
            keys = [k for k in ("route", "sensor_system", "news_evidence", "decision_id", "bot_version") if p.get(k)]
            ne = p.get("news_evidence")
            tail = ""
            if isinstance(ne, dict):
                tail = (f" → news_evidence: direction {ne.get('direction')} counts_for_alignment "
                        f"{ne.get('counts_for_alignment')} engine {ne.get('engine')} as_of {ne.get('as_of')}")
            when = r.event_time or getattr(r, "created_at", None) or "— (no event_time)"
            print(f"  {when} {r.status:9s} {(r.reason or '')[:44]:44s} {keys}{tail}")
        scan = _news_evidence_scan(db, symbol)
        print(f"\nreader: scanned {scan['scanned']} · rows with route/sensor_system {scan['siblings']} · "
              f"row with news_evidence: {'FOUND' if scan['row'] else 'NONE'}")
        if scan["row"]:
            print(f"  direction {scan['row'].get('direction')} · counts_for_alignment {scan['row'].get('counts_for_alignment')}")
        else:
            print("  the flow is NOT demonstrated until a v7 decision reaches the news-evidence line "
                  "(bot.py attaches it after the news gate); a decision that passes the source gate, grade and "
                  "v4_rr on this symbol will carry it. Re-run this after such a decision.")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
