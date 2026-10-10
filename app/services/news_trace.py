"""📰 NEWS PIPELINE TRACE (v5.84, Shyam 2026-09-22, rule `news-trace-v1`).

"News ingestion is not the same as understanding news." A pull that
reports batch 250 / stored 5 proves the PIPE. This traces ONE real
headline through every deterministic step the platform claims, and says
at which step, if any, the claim stops:

    FETCH → STORE → DEDUP → PUBLISHER → EVENT CLASS → GEOGRAPHY →
    ASSET MAP → EVENT IDENTITY → CORROBORATION → FRESHNESS → IMPACT →
    DIRECTION → VALIDATED

and separates the five claims that are five different things:
    1. this headline EXISTS               (STORE)
    2. it is RELEVANT to the asset        (ASSET MAP, DIRECT/CONTEXT + mechanism)
    3. it is the SAME EVENT as another    (EVENT IDENTITY, event_key)
    4. independent sources CORROBORATE it (≥2 evidence-carrying publishers on one key)
    5. history VALIDATES a direction      (news_facts.VALIDATED_DIRECTIONS — empty today)

The verdict is SPLIT (v5.85, Shyam): NEWS PIPELINE VERIFIED only when
every MECHANICAL step holds; NEWS RELEVANCE from the asset map; NEWS
DIRECTION UNKNOWN unless validated, whatever words the headline contains;
DIRECTION VALIDATION with n under the Evidence Law. "Understanding" is
never claimed. NOT VERIFIED names the step.
Nothing here classifies anything new — it reads what the stored row and
the existing pure functions already say, so it cannot disagree with them.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.platform import WebhookLog
from app.models.trading import GeoEvent
from app.services.market_time import aware

RULE = "news-trace-v1"
LOOKBACK_H = 72
STEPS = ["FETCH", "STORE", "DEDUP", "PUBLISHER", "EVENT CLASS", "GEOGRAPHY", "ASSET MAP",
         "EVENT IDENTITY", "CORROBORATION", "FRESHNESS", "IMPACT", "DIRECTION", "VALIDATED"]
# a step whose status is one of these stops the mechanical chain
STOP = {"NO", "NOT VERIFIED"}
MECHANICAL = ("FETCH", "STORE", "DEDUP", "PUBLISHER", "EVENT CLASS", "ASSET MAP",
              "EVENT IDENTITY", "FRESHNESS", "IMPACT")


def _step(name, status, detail):
    return {"step": name, "status": status, "detail": detail}


def pick_headline(db: Session, symbol: str, now: datetime) -> GeoEvent | None:
    """The newest stored headline mapped to the asset within LOOKBACK_H —
    the JSON list is filtered in Python (portable across sqlite/postgres)."""
    rows = (db.query(GeoEvent).filter(GeoEvent.published_at >= now - timedelta(hours=LOOKBACK_H))
            .order_by(GeoEvent.published_at.desc()).limit(400).all())
    return next((r for r in rows if symbol in (r.affected_symbols or [])), None)


def trace(db: Session, symbol: str, now: datetime | None = None, row: GeoEvent | None = None) -> dict:
    from app.services import crypto_sources, geo_news, news_facts

    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    steps: list[dict] = []
    out = {"rule": RULE, "symbol": symbol, "as_of": now, "steps": steps, "headline": None,
           "claims": {}, "verdict": "", "verified": False, "stopped_at": None}

    # FETCH — the pipe itself: the newest pull/post on the geonews endpoint
    last_pull = (db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/geonews")
                 .order_by(WebhookLog.created_at.desc()).first())
    if last_pull is None:
        steps.append(_step("FETCH", "NOT VERIFIED", "NO PULL YET — no geonews pull or post logged"))
    else:
        age = int((now - aware(last_pull.created_at)).total_seconds() // 60)
        p = last_pull.payload or {}
        steps.append(_step("FETCH", "OK" if age <= 30 else "STALE",
                           f"{last_pull.source} · {age} min ago · batch {p.get('batch', '?')} · "
                           f"stored {p.get('stored', '?')} · duplicate {p.get('duplicate', '?')} · failed {p.get('failed', '?')}"))

    row = row or pick_headline(db, symbol, now)
    if row is None:
        any_row = db.query(GeoEvent).order_by(GeoEvent.published_at.desc()).first()
        if any_row is None:
            steps.append(_step("STORE", "NOT VERIFIED", "NO PULL YET — no headline stored at all"))
        else:
            steps.append(_step("STORE", "OK", "headlines are stored (newest "
                               f"{int((now - aware(any_row.published_at)).total_seconds() // 3600)}h old)"))
            steps.append(_step("ASSET MAP", "NO", f"no stored headline maps to {symbol} in the last {LOOKBACK_H}h "
                               "— headlines exist; none is relevant to this asset"))
        return _finish(out)

    out["headline"] = {"id": row.id, "text": row.headline, "source": row.source, "url": row.url,
                       "published_at": aware(row.published_at), "fetched_at": aware(row.fetched_at) if row.fetched_at else None}
    steps.append(_step("STORE", "OK", f"geo_events #{row.id} · published {aware(row.published_at):%d %b %H:%M} UTC · "
                       f"fetched {aware(row.fetched_at):%H:%M} UTC" if row.fetched_at else f"geo_events #{row.id}"))

    # DEDUP — one publisher re-posting (url) and the same event across publishers (event_key)
    same_url = db.query(GeoEvent).filter(GeoEvent.url == row.url).count()
    siblings = (db.query(GeoEvent).filter(GeoEvent.event_key == row.event_key).all()
                if row.event_key else [row])
    steps.append(_step("DEDUP", "OK" if same_url == 1 else "NO",
                       f"url stored once ({same_url} row{'s' if same_url != 1 else ''}) · "
                       f"{len(siblings)} row(s) share the event key"))

    # PUBLISHER — who said it, and may it carry evidence at all
    tier = row.source_tier if row.source_tier is not None else crypto_sources.tier_for(row.source or "", row.url or "")
    carries = crypto_sources.may_carry_evidence(tier)
    steps.append(_step("PUBLISHER", "OK" if carries else "SENTIMENT-ONLY",
                       f"{row.source} · {crypto_sources.label_for(tier)}"
                       + ("" if carries else " — cannot carry evidence, cannot corroborate")))

    # EVENT CLASS — did something happen, of what kind (keyword: a CANDIDATE event, never a direction)
    etype = news_facts.event_type_of(row)
    c = geo_news.classify(row.headline)
    if etype in ("", "OTHER"):
        steps.append(_step("EVENT CLASS", "NO", "OTHER — no rule matched; attaches to no market"))
    else:
        steps.append(_step("EVENT CLASS", "OK", f"{etype} · matched {', '.join(sorted(set(c.get('matched') or []))[:4]) or '—'} · "
                           f"status {row.status or 'UNKNOWN'} · a keyword names a candidate event, not a direction"))

    geo = list(row.geography or [])
    steps.append(_step("GEOGRAPHY", "OK" if geo else "UNKNOWN",
                       " / ".join(geo) if geo else "no place named — not a stop, geography is not required for every class"))

    # ASSET MAP — relevance to THIS asset, with the mechanism
    amap = next((a for a in (row.asset_map or []) if a.get("symbol") == symbol), None)
    if amap is None:
        steps.append(_step("ASSET MAP", "NO", f"{symbol} is not in this headline's asset map "
                           f"(mapped: {', '.join(row.affected_symbols or []) or 'none'})"))
    else:
        steps.append(_step("ASSET MAP", "OK", f"{symbol} {amap.get('relevance', '?')}"
                           + (f" via {amap['mechanism']}" if amap.get("mechanism") else "")
                           + (f" — {amap.get('reason')}" if amap.get("reason") else "")))
    transmission = sorted({(a.get("mechanism") or "").upper() for a in (row.asset_map or []) if a.get("mechanism")})
    out["affected"] = list(row.affected_symbols or [])
    out["transmission"] = transmission

    steps.append(_step("EVENT IDENTITY", "OK" if row.event_key else "NO",
                       f"event_key {row.event_key[:12]}… · {len(siblings)} headline(s) keyed as this one event"
                       if row.event_key else "no event key"))

    # CORROBORATION — independent evidence-carrying publishers on the same key
    pubs = sorted({s.source for s in siblings if crypto_sources.may_carry_evidence(
        s.source_tier if s.source_tier is not None else crypto_sources.tier_for(s.source or "", s.url or ""))})
    steps.append(_step("CORROBORATION", "YES" if len(pubs) >= 2 else "NO",
                       f"{len(pubs)} independent evidence-carrying publisher(s): {', '.join(pubs) or '—'}"
                       + ("" if len(pubs) >= 2 else " — one report is a note, not a pattern")))

    fr = news_facts.freshness(row.published_at, now)
    steps.append(_step("FRESHNESS", fr["state"], f"{fr['age_min']} min since publication — {fr['note']}"
                       if fr.get("age_min") is not None else fr["note"]))

    steps.append(_step("IMPACT", "OK", f"severity {row.severity or 'LOW'} · event confidence {row.confidence or 'UNKNOWN'} · "
                       f"risk polarity {row.direction or 'UNCLEAR'} (the event's polarity, never the asset's move)"))

    d = news_facts.market_direction(etype, symbol)
    steps.append(_step("DIRECTION", d["direction"], d["direction_why"]))
    steps.append(_step("VALIDATED", "YES" if d["validated"] else "NO",
                       f"n={d['evidence_n']} — " + ("validated out-of-sample" if d["validated"]
                                                   else "no validated relationship between this event class and "
                                                        f"{symbol}; direction stays UNKNOWN whatever the words say")))
    out["claims"] = {
        "exists": True,
        "relevant": amap is not None,
        "same_event": len(siblings) >= 2,
        "corroborated": len(pubs) >= 2,
        "validated_direction": bool(d["validated"]),
    }
    return _finish(out)


def _finish(out: dict) -> dict:
    """v5.85 (Shyam's wording correction): the verdict is SPLIT so the
    mechanical pipeline can be VERIFIED while the direction stays
    UNKNOWN. "Understanding" is never claimed: the asset-map convention
    is a stated convention, not predictive intelligence."""
    by = {s["step"]: s for s in out["steps"]}
    stop = next((n for n in MECHANICAL if n in by and by[n]["status"] in STOP), None)
    missing = next((n for n in MECHANICAL if n not in by), None)
    sym = out["symbol"]
    if stop:
        out["stopped_at"] = stop
        pipeline = f"NOT VERIFIED — chain stops at {stop}: {by[stop]['detail']}"
    elif missing:
        out["stopped_at"] = missing
        pipeline = f"NOT VERIFIED — {missing} not reached"
    else:
        out["verified"] = True
        pipeline = "VERIFIED — mechanical processing of this headline is verified"
    amap = by.get("ASSET MAP")
    relevance = ("VERIFIED — mapped as " + amap["detail"].split(" — ")[0]
                 if amap and amap["status"] == "OK" else
                 ("NOT MAPPED — " + amap["detail"] if amap else "NOT REACHED"))
    corr = by.get("CORROBORATION")
    corr_txt = (f"{corr['status']} · {corr['detail'].split(' independent')[0]} publisher(s)"
                if corr else "NOT REACHED")
    imp = by.get("IMPACT")
    imp_txt = imp["detail"].split(" · risk polarity")[0].replace("severity ", "").replace(" · event confidence ", " / ") + " confidence" if imp else "NOT REACHED"
    val = by.get("VALIDATED")
    n = 0
    if val:
        try:
            n = int(val["detail"].split("n=")[1].split(" ")[0])
        except (IndexError, ValueError):
            n = 0
    validated = bool(val and val["status"] == "YES")
    law = ("n<20 insufficient to believe, ~100 to judge; until validated, direction remains UNKNOWN")
    out["status"] = [
        ("NEWS PIPELINE", "VERIFIED" if out["verified"] else "NOT VERIFIED", pipeline),
        ("NEWS RELEVANCE", "VERIFIED" if amap and amap["status"] == "OK" else "NOT VERIFIED", relevance),
        ("NEWS DIRECTION", by.get("DIRECTION", {}).get("status", "UNKNOWN"),
         f"no validated evidence currently supports a directional {sym} conclusion from this event"
         if not validated else by["DIRECTION"]["detail"]),
        ("DIRECTION VALIDATION", f"{'YES' if validated else 'NO'} · n={n}", law),
        ("CORROBORATION", corr["status"] if corr else "NOT REACHED", corr_txt),
        ("IMPACT", imp_txt, "the event's size and the classifier's confidence — never the asset's move"),
        ("ASSET EFFECT", "UNKNOWN" if not validated else by["DIRECTION"]["status"],
         "a stated convention in the asset map is context, not predictive intelligence"),
    ]
    out["verdict"] = (f"NEWS PIPELINE: {out['status'][0][1]}"
                      + ("" if out["verified"] else f" ({pipeline})")
                      + f" · NEWS DIRECTION: {out['status'][2][1]} · DIRECTION VALIDATION: {out['status'][3][1]}")
    if out["verified"]:
        etype = (by.get("EVENT CLASS", {}).get("detail", "").split(" · ")[0]) or "event"
        out["plain"] = (f"I know what happened ({etype}) and which assets may be relevant "
                        f"({sym} is mapped), but I do not yet have evidence proving the market-direction effect.")
    else:
        out["plain"] = f"The mechanical chain is not complete for this headline ({out['stopped_at']}); nothing beyond it is claimed."
    return out


def as_text(t: dict) -> str:
    lines = [f"NEWS PIPELINE — {t['symbol']} · {t['rule']} · {t['as_of']:%d %b %H:%M} UTC"]
    if t.get("headline"):
        h = t["headline"]
        lines.append(f"headline: {h['text']}")
        lines.append(f"  {h['source']} · published {h['published_at']:%d %b %H:%M} UTC · geo_events #{h['id']}")
    for s in t["steps"]:
        lines.append(f"{s['step']:<15} {s['status']:<14} {s['detail']}")
    if t.get("claims"):
        c = t["claims"]
        lines.append("five claims, five answers: "
                     f"exists {c['exists']} · relevant to {t['symbol']} {c['relevant']} · same event as another {c['same_event']} · "
                     f"corroborated {c['corroborated']} · validated direction {c['validated_direction']}")
    for name, val, why in t.get("status") or []:
        lines.append(f"{name} — {val}   ({why})")
    lines.append(t["verdict"])
    if t.get("plain"):
        lines.append(t["plain"])
    return "\n".join(lines)
