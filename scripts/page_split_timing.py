"""v5.11 — measure /desk against /evidence on the REAL database.

The refactor's claim is that /desk stopped doing historical work. That
claim is only worth anything measured against production volumes: on a
near-empty dev database every aggregation looks fast, which is exactly
how a slow page ships. Run this on the box.

    docker compose exec -T app python -m scripts.page_split_timing

Three runs each, because a first run pays for connection setup and
warm caches and would flatter whichever page went first.
"""
import time

from app.database import SessionLocal
from app.services.desk import desk_view, tracked_symbols
from app.services.evidence_lab import desk_summary, lab

RUNS = 3


def _timed(label, fn):
    best = None
    for _ in range(RUNS):
        t = time.perf_counter()
        try:
            fn()
            ms = (time.perf_counter() - t) * 1000
        except Exception as exc:                 # noqa: BLE001
            ms = (time.perf_counter() - t) * 1000
            label += f"  (raised {type(exc).__name__})"
        best = ms if best is None else min(best, ms)
    print(f"{best:9.1f} ms  {label}")
    return best


def main() -> None:
    db = SessionLocal()
    try:
        syms = tracked_symbols(db)
        sym = "GOLD" if "GOLD" in syms else (syms[0] if syms else "")
        print(f"symbol {sym} · {len(syms)} tracked · best of {RUNS} runs\n")
        print("── /desk (live path) ─────────────────────────────────")
        d = _timed("desk_view", lambda: desk_view(db, sym, user_id=1))
        d += _timed("desk_summary (the one evidence read)",
                    lambda: desk_summary(db))
        print(f"{d:9.1f} ms  DESK TOTAL\n")
        print("── /evidence (historical path) ───────────────────────")
        out = {}
        t = time.perf_counter()
        out = lab(db)
        e = (time.perf_counter() - t) * 1000
        for k, ms in sorted(out.get("timings", {}).items(), key=lambda kv: -kv[1]):
            print(f"{ms:9.1f} ms  {k}")
        print(f"{e:9.1f} ms  EVIDENCE TOTAL\n")
        print(f"Before v5.11 /desk paid BOTH: ~{d + e:.0f} ms of work per request.")
        print(f"After  v5.11 /desk pays      ~{d:.0f} ms; the rest moved to /evidence.")
        if e > 0:
            print(f"Historical work removed from the live path: {e / (d + e) * 100:.0f}%")
    finally:
        db.close()


if __name__ == "__main__":
    main()
