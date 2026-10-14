"""v5.154 — Pine V18 versus the MT5 EA, per symbol/timeframe/bar, over the
rows both sensors posted. Prints the verdict per symbol, the mismatch log
with its A–F class, and the unpaired rows (a MISSING Pine alert is a line,
never a manufactured signal). Nothing is changed by running it.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.source_parity [--days=60] [--all]
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.services.source_parity import audit, unexplained


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    days, show_all = 60, False
    for a in argv:
        if a.startswith("--days="):
            days = int(a.split("=", 1)[1])
        if a == "--all":
            show_all = True
    from datetime import datetime, timedelta, timezone

    db = SessionLocal()
    try:
        rep = audit(db, since=datetime.now(timezone.utc) - timedelta(days=days))
        print(f"source parity v1 · last {days} days · {len(rep['pairs'])} paired bars · {len(rep['log'])} field mismatches")
        for sym, v in rep["verdicts"].items():
            print(f"  {sym:7s} {v['word']:15s} pine {v['pine']:3d} · mt5 {v['mt5']:3d} · paired {v['paired']:3d} · "
                  f"pine-only {v['pine_only']:3d} · mt5-only {v['mt5_only']:3d} · classes {v['classes']} — {v['why']}")
            print(f"          EA posts by event word: {v.get('mt5_events') or 'none in the window'}")
        rows = rep["log"] if show_all else unexplained(rep)
        print(f"\n{'all' if show_all else 'unexplained (A/C/F)'} mismatch log: {len(rows)} line(s)")
        for x in rows[:200]:
            print(f"  {x['class']} {x['symbol']} tf{x['tf']} {x['bar']} {x['field']:9s} pine={x['pine']} mt5={x['mt5']} "
                  f"[{x['pine_version'] or '?'} vs {x['mt5_version'] or '?'}; {x['pine_feed']} vs {x['mt5_feed']}] — {x['why']}")
        print(f"\nPine without MT5 row: {len(rep['unpaired_pine'])} · MT5 without Pine alert: {len(rep['unpaired_mt5'])}")
        for u in rep["unpaired_mt5"][:20]:
            print(f"  MT5-only {u['symbol']} tf{u['tf']} bar {u['bar']} {u['signal_id']} — {u['why']}")
        for u in rep["unpaired_pine"][:20]:
            print(f"  PINE-only {u['symbol']} tf{u['tf']} bar {u['bar']} {u['signal_id']} — {u['why']}")
        print(f"\n{rep['limits']}\n{rep['note']}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
