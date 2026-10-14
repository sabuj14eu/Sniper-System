"""v5.139 — VERIFY the macro data pipeline with two witnesses: for every
registered series, the newest stored observation (period, value, source, age,
freshness) and, where the calendar has a row for the same indicator, the
calendar's own `previous` beside the official series' prior value — they
should agree in the calendar's unit; a difference is a revision or a unit
mistake, named either way. Prints; changes nothing.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_verify
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.database import SessionLocal
from app.services import macro_sources as src
from app.services.macro_engine import derived_series, prior_period, reference_period
from app.services.macro_scorecard import CATEGORIES, _match, parse_number
from app.models.trading import EconomicEvent


def main() -> int:
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        audit = src.alignment_audit(db, now, store=True)
        st = src.series_status(db, now)
        c = st["counts"]
        print(f"FIVE STATUSES over {st['total']} series — source reachable {c['source']} · retrieval OK {c['retrieval']} · "
              f"observation FRESH {c['observation']} · release CURRENT {c['release']} · data VALID {c['validity']}")
        print(f"{'series':14s} {'label':24s} {'src':11s} {'retrieval':10s} {'newest':11s} {'age':>5s} {'obs':6s} {'release':21s} validity")
        for r in st["rows"]:
            print(f"{r['series']:14s} {r['label'][:24]:24s} {r['source']:11s} {r['retrieval'][:10]:10s} "
                  f"{(r['newest_period'] or '—'):11s} {str(r['obs_age_d'] if r['obs_age_d'] is not None else '—'):>4s}d "
                  f"{r['observation']:6s} {r['release']:21s} {r['validity']}")
        stale_rel = [r for r in st["rows"] if r["release"] == "NEWER RELEASE EXISTS"]
        if stale_rel:
            print("\nNEWER RELEASE EXISTS — the calendar shows a release the source has not published to us:")
            for r in stale_rel:
                print(f"  {r['series']:14s} {r['release_note']}")
        print("\nALIGNMENT AUDIT — the calendar's originally published previous vs the official series, exact prior period, "
              "cause named by rule (never 'revision' by default)")
        for label, a in sorted(audit.items(), key=lambda kv: (kv[1]['valid'], kv[0])):
            flag = "" if a["valid"] else "  ✗ EXCLUDED from surprises"
            print(f"  {label:26s} {a['cause']:34s} calendar {str(a['calendar_previous']):>8s} · series "
                  f"{str(a['series_value']) if a['series_value'] is not None else '—':>9s}{a['unit']} for {a['series_period'] or '—'}{flag}")
            if a["evidence"]:
                print(f"  {'':26s} {a['evidence'][:150]}")
        n_valid = sum(1 for a in audit.values() if a["valid"])
        print(f"\n{n_valid} valid · {len(audit) - n_valid} excluded of {len(audit)} audited")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
