"""v5.119 — EXIT REPLAY C as terminal text (regime-flip close + time stop,
counterfactual, per arm / route / symbol). Prints; changes nothing.

Linux box:
  cd /srv/brotherbot && docker compose exec -T app python -m scripts.exit_replay
  cd /srv/brotherbot && docker compose exec -T app python -m scripts.exit_replay --days 90 --tf 15m
"""
from __future__ import annotations

import argparse
import sys

from app.database import SessionLocal
from app.services.exit_replay import as_text, report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--tf", default="15m", help="candle timeframe to replay on (15m default; 5m if the store has it)")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    db = SessionLocal()
    try:
        print(as_text(report(db, days=a.days, tf=a.tf)))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
