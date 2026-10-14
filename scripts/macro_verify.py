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
        health = src.source_health(db, now)
        print(f"SOURCE HEALTH {health['word']} · {health['ok']}/{health['total']} fresh")
        print(f"{'series':14s} {'label':26s} {'newest period':13s} {'value':>12s} {'src':8s} {'age':>7s} state")
        for r in health["rows"]:
            hist = src.series_history(db, r["series"], limit=3)
            if hist:
                o = hist[-1]
                age = (now.date() - o.period).days
                print(f"{r['series']:14s} {r['label'][:26]:26s} {o.period.isoformat():13s} {o.value:>12g} "
                      f"{o.source:8s} {age:>5d}d  {r['state']} {r['error'][:40] if r['error'] else ''}")
            else:
                print(f"{r['series']:14s} {r['label'][:26]:26s} {'—':13s} {'—':>12s} {'—':8s} {'—':>7s} {r['state']} {r['error'][:40]}")
        print("\nTWO WITNESSES — the calendar's `previous` vs the official series' prior value, in the calendar's unit")
        rows = (db.query(EconomicEvent).filter(EconomicEvent.currency == "USD", EconomicEvent.event_time <= now)
                .order_by(EconomicEvent.event_time.desc()).limit(400).all())
        seen = set()
        agree = differ = 0
        for e in rows:
            label = None
            for _cat, patterns in CATEGORIES:
                hit = _match(e.title, patterns)
                if hit:
                    label = hit[0]
                    break
            spec = src.SERIES.get(label or "") or {}
            if not label or not spec.get("fred") or label in seen or e.previous in (None, ""):
                continue
            seen.add(label)
            hist = src.series_history(db, spec["fred"], limit=60)
            series = derived_series([(o.period, o.value) for o in hist],
                                    src.transform_for(e.title, spec), spec.get("scale", 1.0))
            ref = reference_period(spec.get("freq", "M"), e.event_time.date())
            usable = [(d, v) for d, v in series if d <= ref]
            cal_prev = parse_number(e.previous)
            if not usable or cal_prev is None:
                print(f"  {label:26s} {e.title[:30]:30s} calendar previous {e.previous:>8s} · series: no period ≤ {ref}")
                continue
            if label == "GDP":
                print(f"  {label:26s} {e.title[:30]:30s} calendar previous {e.previous:>8s} · not comparable: ForexFactory's "
                      "previous for GDP is the PRIOR ESTIMATE of the same quarter, which the current vintage no longer holds")
                continue
            # the calendar's previous names the period BEFORE the one this row released
            want = prior_period(spec.get("freq", "M"), usable[-1][0])
            hit = [(d, v) for d, v in usable if d == want]
            if not hit:
                print(f"  {label:26s} {e.title[:30]:30s} calendar previous {e.previous:>8s} · series lacks {want} "
                      f"(newest {usable[-1][0]}: the source lags the calendar) · NOT COMPARABLE")
                continue
            d, v = hit[0]
            tol = max(abs(cal_prev) * 0.02, 0.05)
            word = "AGREES" if abs(v - cal_prev) <= tol else "DIFFERS (revision or unit?)"
            agree += word == "AGREES"
            differ += word != "AGREES"
            print(f"  {label:26s} {e.title[:30]:30s} calendar previous {e.previous:>8s} · series {v:>9.3g}{spec.get('unit', '')} for {d} · {word}")
        print(f"\n{agree} agree · {differ} differ — a DIFFERS row is a revision (the series moved after the calendar "
              "printed) or a unit/transform mistake; read the two numbers before believing either")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
