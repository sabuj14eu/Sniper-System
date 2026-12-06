"""📡 GROUP S ON THE BOX — a read-only check of the signal-sender cards (v5.231).

    docker compose exec -T app python -m scripts.senders_check

WHY THIS EXISTS. `/sources` gained GROUP S (Pine v18, the MT5 EA sensor, the NRTR EAs) in 5.230. Two things about it
could not be verified where it was written: its grouped reads take words out of a JSON column, and the tests run
on SQLite while the box runs PostgreSQL; and the page's look. This answers the first and prints what the cards
hold, so the first look at the page has numbers to be laid beside.

WHAT IT PRINTS. For each of the three systems: whether the GROUPED read worked (how many groups, how long) or the
error it raised — in which case the page falls back to reading row by row, and this says so; then every card as
the page will draw it: its name, what was sent, how many have an outcome, and each line of each table.

It SELECTs and prints. It writes nothing, changes no setting, calls no engine and sends nothing.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")


def _rate(r: dict) -> str:
    if r.get("win_rate") is None:
        return "win rate UNKNOWN"
    ci = r.get("ci") or [None, None]
    be = r.get("planned_be")
    return (f"win rate {r['win_rate']:.1f} % ({ci[0]:.1f}–{ci[1]:.1f}) · planned break-even "
            + (f"{be:.1f} %" if be is not None else "UNKNOWN"))


def main(argv=None) -> int:
    import app as app_pkg
    from app.database import SessionLocal
    from app.services import signal_senders as SS

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    print(f"SENDER CARDS CHECK — version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC · read-only")
    try:
        print("\n== 1 · the grouped reads on this database")
        readers = (("Pine v18", lambda: SS._grouped_rows(db, SS.SYSTEM_PINE)),
                   ("MT5 EA sensor", lambda: SS._grouped_rows(db, SS.SYSTEM_MT5)),
                   ("NRTR EAs (NQ-EA)", lambda: SS._ea_grouped_rows(db)))
        for name, read in readers:
            t0 = time.monotonic()
            try:
                rows = read()
                print(f"  OK    {name}: {len(rows)} groups, {sum(int(r[-5] or 0) for r in rows)} signals, "
                      f"{time.monotonic() - t0:.2f} s")
            except Exception as exc:                    # noqa: BLE001 — the answer this check exists to give
                db.rollback()
                print(f"  FALLS BACK  {name}: the grouped read raised {type(exc).__name__}: {str(exc)[:160]} — the "
                      f"page reads this sender row by row instead")
        print("\n== 2 · the cards as the page will draw them")
        t0 = time.monotonic()
        out = SS.compute(db)
        print(f"  computed in {time.monotonic() - t0:.2f} s · rule {out.get('rule')} · fault: {out.get('fault') or 'none'}")
        for card in out.get("cards") or []:
            c = SS.complete(card)
            print(f"\n  {c['id']} · {c['name']} · {c['state']}")
            print(f"     sent {c['sent']} on {c['days']} day(s) · with an outcome {c['with_outcome']} · without "
                  f"{c['without_outcome']} · first {str(c['first'])[:10]} · last {str(c['last'])[:16]}")
            if c["statuses"]:
                print("     status words: " + " · ".join(f"{w} {n}" for w, n in c["statuses"][:8]))
            if c.get("id") in ("S1", "S2"):          # v5.256 — witnesses sit inside "rejected"; said apart
                sh = c.get("shadow")
                print("     shadow witnesses inside these rows (not refusals on merit): "
                      + ("NOT COUNTED" if sh is None else str(sh)))
            for t in c["tables"]:
                print(f"     -- {t['title']}")
                for r in t["rows"][:14]:
                    extra = (f" · filled {r['filled']} · no fill {r['no_fill']} · running {r['running']}"
                             if t["kind"] == "ea" else "")
                    print(f"        {r['label']:<26} sent {r['sent']:>6}{extra} · outcome n {r['n']:>5} · wins {r['wins']:>5} · "
                          f"losses {r['losses']:>5} · {_rate(r)} · avg planned R:R "
                          f"{'UNKNOWN' if r['avg_rr'] is None else format(r['avg_rr'], '.2f')} · {r['evidence']}")
                if len(t["rows"]) > 14:
                    print(f"        … {len(t['rows']) - 14} more line(s) on the page")
    finally:
        db.rollback()
        db.close()
    print(f"\nNothing was written. (version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
