"""v5.84 — trace one real headline through the news pipeline, on the box:

    docker compose exec app python -m scripts.news_trace GOLD

Prints every step and the verdict (NEWS UNDERSTANDING: VERIFIED / NOT
VERIFIED). Read-only."""
from __future__ import annotations

import sys


def main(argv: list[str]) -> int:
    from app.database import SessionLocal
    from app.services.news_trace import as_text, trace

    symbols = [a.upper() for a in argv[1:]] or ["GOLD", "SILVER"]
    db = SessionLocal()
    try:
        for sym in symbols:
            print(as_text(trace(db, sym)))
            print()
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
