"""📰 CURRENT NEWS STATE — what is happening now, apart from what is proven (v5.78).

Shyam's correction (2026-09-22): the desk's UNKNOWN answered "has
SignalMesh PROVEN a directional edge from this news?" and that answer
was being read as "SignalMesh knows nothing about the news". Two
questions, two layers, never one word:

  CURRENT NEWS STATE      available now, from collected evidence: which
                          categories are active, which assets, which
                          transmission channels, how fresh, how well
                          corroborated, how persistent
  VALIDATED NEWS DIRECTION  BULLISH/BEARISH only after the out-of-sample
                          requirement (news_facts.VALIDATED_DIRECTIONS);
                          UNKNOWN until then, and UNKNOWN means "not
                          proven", never "not known"

DETERMINISTIC AND COMPOSED. This module classifies nothing: it reads
`news_facts.board` (one classifier, `geo_news.classify`) and the calendar
reading (`news_state`), and adds two disclosed tables — category per
event type and transmission channels per event type. No LLM, no vote,
no direction invented; the planner stays the only decision authority.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware

RULE = "news-now-v1"
GEO, POLICY, MACRO = "GEO", "POLICY", "MACRO"
ACTIVE, QUIET, UNKNOWN = "ACTIVE", "QUIET", "UNKNOWN"

# event_type → category (GEO | POLICY | MACRO). A type not listed reads
# UNCLASSIFIED and is shown, never folded into a category.
CATEGORY_OF = {
    "CONFLICT": GEO, "TERROR": GEO, "DISASTER": GEO, "ENERGY": GEO, "SANCTIONS": POLICY,
    "MONETARY": MACRO, "CENTRAL_BANK": MACRO, "MACRO_RELEASE": MACRO, "MACRO_CALENDAR": MACRO,
    "ELECTION": POLICY, "POLICY": POLICY, "REGULATION": POLICY, "TRADE": POLICY, "TARIFF": POLICY,
    "CRYPTO_REGULATION": POLICY, "CRYPTO_ETF": POLICY, "CRYPTO_HACK": GEO, "CRYPTO_ADOPTION": POLICY,
}
# event_type → transmission channels. A channel names HOW an event reaches
# a price (the policy chain: EVENT → TRANSMISSION → EXPOSURE → PRESSURE);
# it never names a direction.
TRANSMISSION_OF = {
    "CONFLICT": ["RISK", "OIL", "USD"], "TERROR": ["RISK"], "DISASTER": ["RISK", "OIL"],
    "ENERGY": ["OIL", "INFLATION"], "SANCTIONS": ["OIL", "USD", "TRADE"],
    "MONETARY": ["RATES", "USD"], "CENTRAL_BANK": ["RATES", "USD"], "MACRO_RELEASE": ["RATES", "USD"],
    "MACRO_CALENDAR": ["RATES", "USD"], "ELECTION": ["POLICY", "USD"], "POLICY": ["POLICY"],
    "REGULATION": ["POLICY"], "TRADE": ["TRADE", "USD", "INFLATION"], "TARIFF": ["TRADE", "INFLATION"],
    "CRYPTO_REGULATION": ["CRYPTO", "RISK"], "CRYPTO_ETF": ["CRYPTO"], "CRYPTO_HACK": ["CRYPTO", "RISK"],
    "CRYPTO_ADOPTION": ["CRYPTO"],
}
_IMPACT_RANK = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
AUTHORITY = ("what is happening, from collected evidence — never a direction, never an order; "
             "the validated layer beside it says whether any of this has ever predicted a move")


def _facts(full: dict) -> list[dict]:
    for key in ("facts", "events", "rows", "items"):
        v = full.get(key)
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]
    return []


def current_news_state(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """Never raises; same keys in every branch."""
    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    out = {"rule": RULE, "symbol": symbol, "as_of": now, "state": UNKNOWN, "highest_impact": UNKNOWN,
           "geo": UNKNOWN, "policy": UNKNOWN, "macro": UNKNOWN, "affected": [], "transmission": [],
           "freshness_min": None, "corroborated": UNKNOWN, "persistence": UNKNOWN,
           "current_events": 0, "recent_events": 0, "events": [], "unclassified": [],
           "directional_validation": "NOT PROVEN", "validated_n": 0,
           "feed_state": UNKNOWN, "fault": "", "authority": AUTHORITY,
           "line": ""}
    try:
        from app.services.news_facts import board
        from app.services.news_state import BLOCK, news_state

        full = board(db, symbol, now)
        out["feed_state"] = str((full.get("feed") or {}).get("state") or UNKNOWN)
        facts = _facts(full)
        live = [f for f in facts if (f.get("freshness") or {}).get("state") in ("CURRENT", "RECENT")
                and not f.get("sentiment_only")]
        out["current_events"] = sum(1 for f in live if (f.get("freshness") or {}).get("state") == "CURRENT")
        out["recent_events"] = sum(1 for f in live if (f.get("freshness") or {}).get("state") == "RECENT")
        cats, assets, chans, ages, types, ver_counts = set(), set(), set(), [], [], []
        for f in live:
            et = str(f.get("event_type") or "").upper()
            types.append(et)
            cat = CATEGORY_OF.get(et)
            if cat:
                cats.add(cat)
            elif et:
                out["unclassified"].append(et)
            chans.update(TRANSMISSION_OF.get(et, []))
            for a in f.get("affected_assets") or []:
                sym = a.get("symbol") if isinstance(a, dict) else a
                if sym:
                    assets.add(str(sym).upper())
            age = (f.get("freshness") or {}).get("age_min")
            if isinstance(age, (int, float)):
                ages.append(age)
            ver_counts.append(int(f.get("verified_source_count") or f.get("source_count") or 0))
        # macro: the calendar's own reading for this symbol
        ns = news_state(db, symbol, now)
        macro_active = ns["state"] == BLOCK or bool(ns.get("next_high") and (ns["next_high"].get("minutes_to") or 9999) <= 240)
        cal = ns.get("calendar") or {}
        if ns["state"] == UNKNOWN:
            # the calendar READING is UNKNOWN (post older than its limit, or
            # never logged) — say so with the age, because the fact pack's
            # "calendar LIVE" uses the events' clock and this uses the post's
            age = cal.get("age_min")
            out["macro"] = (f"UNKNOWN (calendar post {age} min old, limit {cal.get('max_age_min')})"
                            if age is not None else "UNKNOWN (no calendar post logged)")
        else:
            out["macro"] = ACTIVE if macro_active else QUIET
        if macro_active:
            cats.add(MACRO)
            chans.update(TRANSMISSION_OF["MACRO_CALENDAR"])
        feed_dead = out["feed_state"] in ("DEAD", "UNKNOWN", "EMPTY") and not live
        out["geo"] = UNKNOWN if feed_dead else (ACTIVE if GEO in cats else QUIET)
        out["policy"] = UNKNOWN if feed_dead else (ACTIVE if POLICY in cats else QUIET)
        best = max((_IMPACT_RANK.get(str(f.get("impact_class") or "").upper(), 0) for f in live), default=0)
        if macro_active:
            best = max(best, 3)
        out["highest_impact"] = {4: "CRITICAL", 3: "HIGH", 2: "MEDIUM", 1: "LOW"}.get(best, "NONE")
        out["state"] = (UNKNOWN if feed_dead else
                        f"{out['highest_impact']} IMPACT" if best else "QUIET")
        out["affected"] = sorted(assets)
        out["transmission"] = sorted(chans)
        out["freshness_min"] = int(min(ages)) if ages else None
        # nothing current is "—" (nothing to corroborate), never UNKNOWN:
        # UNKNOWN is reserved for a feed that cannot say
        out["corroborated"] = ("YES" if any(v >= 2 for v in ver_counts) else
                               "NO" if live else (UNKNOWN if feed_dead else "—"))
        out["persistence"] = ("ONGOING" if any(types.count(t) >= 2 for t in set(types)) else
                              "ONE-OFF" if live else (UNKNOWN if feed_dead else "—"))
        out["events"] = [{"event_type": f.get("event_type"), "impact": f.get("impact_class"),
                          "headline": str(f.get("headline") or "")[:90],
                          "age_min": (f.get("freshness") or {}).get("age_min"),
                          "sources": f.get("verified_source_count") or f.get("source_count") or 0}
                         for f in sorted(live, key=lambda f: -_IMPACT_RANK.get(str(f.get("impact_class") or "").upper(), 0))[:3]]
        # the OTHER layer, read from the same table the news card reads
        from app.services.news_facts import VALIDATED_DIRECTIONS

        found = None
        for et in types:
            found = VALIDATED_DIRECTIONS.get((et, symbol)) or found
        if found and int(found.get("n", 0)) >= 20 and found.get("direction") in ("BULLISH", "BEARISH"):
            out["directional_validation"] = f"PROVEN {found['direction']} (n={found['n']})"
            out["validated_n"] = int(found["n"])
        fresh_txt = f"{out['freshness_min']}m" if out["freshness_min"] is not None else "—"
        out["line"] = (f"NEWS STATE: {out['state']} · GEO: {out['geo']} · POLICY: {out['policy']} · "
                       f"MACRO: {out['macro']} · AFFECTED: {' / '.join(out['affected'][:6]) or '—'} · "
                       f"TRANSMISSION: {' / '.join(out['transmission']) or '—'} · "
                       f"FRESHNESS: {fresh_txt} · "
                       f"CORROBORATED: {out['corroborated']} · DIRECTIONAL VALIDATION: {out['directional_validation']}")
        return out
    except Exception as exc:                     # noqa: BLE001 — a state, never a crash
        out["fault"] = f"{type(exc).__name__}: {str(exc)[:140]}"
        out["line"] = "NEWS STATE: UNKNOWN — the news service did not answer"
        return out
