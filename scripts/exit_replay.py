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
from app.services.exit_replay import (agreement, agreement_as_text, as_text, journal_as_text,
                                      journal_report, report)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--tf", default="15m", help="candle timeframe to replay on (15m default; 5m if the store has it)")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    db = SessionLocal()
    try:
        rep = report(db, days=a.days, tf=a.tf)
        jr = journal_report(db, days=a.days, tf=a.tf)
        print(as_text(rep))
        print()
        print(journal_as_text(jr))
        print()
        print(agreement_as_text(agreement(rep, jr)))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
