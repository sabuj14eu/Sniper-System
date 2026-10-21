"""Gate F — EVENT RISK: news, official filings, earnings (5.179; release B of the quality-gate plan).

Runs BEFORE a candidate is QUALIFIED, on every row that reached the level stage. Three sources,
three words each, never a guess:
  news     NEWS VERIFIED · NO VERIFIED CATALYST · NEWS UNAVAILABLE        (Alpaca News, free)
  filings  FILING VERIFIED · NO RELEVANT FILING · FILINGS UNAVAILABLE      (SEC EDGAR, free, needs the User-Agent)
  earnings upcoming: EARNINGS DATA UNAVAILABLE (no approved calendar source — Finnhub not approved);
           released: the 8-K Item 2.02 inside the window, a FACT with the regulator's timestamp
A provider error is UNAVAILABLE, never "no news". Every article and filing is stored verbatim in
sh_catalysts; the candidate row carries the checks, their results, the class (A/B/C/D) and the decision
(ALLOW / FLAG / BLOCK) with its reason. A headline's tone is an INTERPRETATION: it can only FLAG a
conflict (CONFLICT_REVIEW), never reverse a direction. Nothing here places an order.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from stockhunter.clock import aware
from stockhunter.models import ShCatalyst
from stockhunter.provider.base import ProviderError

NEWS_VERIFIED, NO_CATALYST, NEWS_UNAVAILABLE = "NEWS VERIFIED", "NO VERIFIED CATALYST", "NEWS UNAVAILABLE"
FILING_VERIFIED, NO_FILING, FILINGS_UNAVAILABLE = "FILING VERIFIED", "NO RELEVANT FILING", "FILINGS UNAVAILABLE"
EARNINGS_UNAVAILABLE = "EARNINGS DATA UNAVAILABLE"
ALLOW, FLAG, BLOCK = "ALLOW", "FLAG", "BLOCK"
NEGATIVE = re.compile(r"\b(misses|missed|cuts? guidance|lowers? guidance|guidance cut|downgrade[sd]?|investigation|recall|lawsuit|"
                      r"halt(ed)?|bankrupt|delist|fraud|probe|plunge[sd]?|slump[sd]?|disappoint)", re.I)
POSITIVE = re.compile(r"\b(beats?|tops? estimates|raises? guidance|record revenue|upgrade[sd]?|acquire[sd]?|acquisition|merger|"
                      r"buyout|surge[sd]?|soars?|jumps?|rallies|wins? contract|approval)", re.I)
# 5.181 — RELEVANCE, separate from fact and from tone. A market roundup naming forty tickers is a FACT about the
# market, not a catalyst for one company; an analyst note is about the company but proves no event.
ANALYST = re.compile(r"\b(maintains?|reiterates?|initiates?|price target|rating|overweight|underweight|outperform|"
                     r"market perform|neutral on|buy on|sell on|hold on)\b", re.I)
ROUNDUP = re.compile(r"\b(stocks? moving|stock market today|market summary|movers?|whale alerts?|top \d+|\d+ stocks|"
                     r"biggest (gainers|losers)|premarket|after.?hours|midday|nasdaq (gains|falls|rises|drops)|dow (jones )?(gains|falls|rises|drops)|"
                     r"s&p 500 (gains|falls|rises|drops))\b", re.I)
EARNINGS_WORDS = re.compile(r"\b(earnings|results|quarter|q[1-4]\b|eps|revenue|guidance|outlook)", re.I)
SUFFIX = re.compile(r"\b(inc|incorporated|corp|corporation|ltd|limited|plc|co|company|holdings?|group|class [a-z]|common stock|"
                    r"ordinary shares|american depositary shares|n\.?v|s\.?a|ag|se|llc|l\.?p)\b\.?", re.I)


def name_tokens(name: str) -> list[str]:
    """Words a headline would use for the company: the first two words of the name without its suffixes,
    joined and unjoined ('Super Micro Computer' → 'super micro', 'supermicro')."""
    base = SUFFIX.sub(" ", name or "")
    words = [w for w in re.split(r"[^a-z0-9&]+", base.lower()) if w and w not in ("the", "of", "and")]
    if not words:
        return []
    out = {words[0]} if len(words[0]) >= 4 else set()
    if len(words) >= 2:
        out.add(" ".join(words[:2]))
        out.add("".join(words[:2]))
    return sorted(out)


def relevance(article: dict, symbol: str, name: str, max_symbols: int) -> tuple[str, str]:
    """(RELEVANT | ANALYST | IRRELEVANT, why) — company-specific, or an analyst note, or a roundup/list."""
    head = (article.get("headline") or "")
    syms = article.get("symbols") or []
    toks = name_tokens(name)
    named = any(t in head.lower() for t in toks) or f"${symbol.upper()}" in head.upper() or re.search(rf"\b{re.escape(symbol.upper())}\b", head.upper()) is not None
    if ROUNDUP.search(head) and not named:
        return "IRRELEVANT", f"market roundup / list naming {len(syms)} tickers; the company is not in the headline"
    if len(syms) > max_symbols and not named:
        return "IRRELEVANT", f"article tags {len(syms)} tickers and the headline does not name the company"
    if ANALYST.search(head):
        return "ANALYST", "analyst rating / price-target note — about the company, proves no event"
    if named:
        return "RELEVANT", "the headline names the company"
    if len(syms) <= max_symbols:
        return "RELEVANT", f"tagged to {len(syms)} ticker(s) only"
    return "IRRELEVANT", "not company-specific"


def _tone(text: str) -> str:
    neg, pos = bool(NEGATIVE.search(text or "")), bool(POSITIVE.search(text or ""))
    return "mixed" if neg and pos else "negative" if neg else "positive" if pos else "neutral"


def _store(db: Session, kind: str, source: str, ext_id: str, symbol: str, title: str, url: str, published, payload: dict,
           now: datetime) -> None:
    """Insert-ignore at the DATABASE (5.180: the box's first live gate died on `uq_sh_catalyst` — one article,
    three symbols, one key). A row already there, from this cycle or another process, is a no-op."""
    row = {"kind": kind, "source": source[:32], "external_id": str(ext_id)[:80], "symbol": symbol[:16], "title": (title or "")[:300],
           "url": (url or "")[:400], "published_at": published, "fetched_at": aware(now), "evidence_kind": "FACT", "payload": payload}
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as _insert

        stmt = _insert(ShCatalyst).values(**row).on_conflict_do_nothing(constraint="uq_sh_catalyst")
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as _insert

        stmt = _insert(ShCatalyst).values(**row).on_conflict_do_nothing(index_elements=["kind", "source", "external_id", "symbol"])
    else:  # pragma: no cover
        if db.query(ShCatalyst.id).filter_by(kind=kind, source=source, external_id=str(ext_id)[:80], symbol=symbol[:16]).first():
            return
        from sqlalchemy import insert as _insert

        stmt = _insert(ShCatalyst).values(**row)
    db.connection().execute(stmt)


def check_symbols(db: Session, provider, edgar, symbols: list[str], now: datetime, ccfg: dict, record=None,
                  names: dict | None = None) -> dict[str, dict]:
    """One batched news call for all symbols, one EDGAR call per symbol; returns per-symbol FACTS, each
    article tagged with its relevance to THAT symbol (5.181)."""
    now = aware(now)
    window_h = float(ccfg.get("news_window_h", 24))
    f_days = float(ccfg.get("filing_window_days", 3))
    max_syms = int(ccfg.get("relevance_max_symbols", 3))
    names = names or {}
    out: dict[str, dict] = {s: {"news": [], "news_error": None, "filings": [], "filings_error": None, "news_stale": 0, "news_dup": 0}
                            for s in symbols}
    if not symbols:
        return out
    # news — one call for the batch
    if hasattr(provider, "news"):
        try:
            arts = provider.news(symbols, now - timedelta(hours=window_h), now)
            for a in arts:
                syms = [str(x).upper() for x in (a.get("symbols") or [])]
                pub = a.get("created_at")
                try:
                    pub_dt = datetime.fromisoformat(str(pub).replace("Z", "+00:00")) if pub else None
                except ValueError:
                    pub_dt = None
                for s in symbols:
                    if s.upper() in syms:
                        if pub_dt is None or pub_dt < now - timedelta(hours=window_h):
                            out[s]["news_stale"] += 1          # outside the window by the source's own clock: ignored, counted
                            continue
                        key = re.sub(r"[^a-z0-9]+", " ", (a.get("headline") or "").lower()).strip()
                        if any(re.sub(r"[^a-z0-9]+", " ", x["headline"].lower()).strip() == key for x in out[s]["news"]):
                            out[s]["news_dup"] += 1            # the same headline from another source: counted once
                            continue
                        rel, why = relevance(a, s, names.get(s, ""), max_syms)
                        item = {"headline": a.get("headline", ""), "source": a.get("source", "") or "alpaca-news", "url": a.get("url", ""),
                                "published_at": pub_dt.isoformat() if pub_dt else None, "updated_at": a.get("updated_at"),
                                "symbols": syms, "n_symbols": len(syms), "ticker_match": True, "evidence_kind": "FACT",
                                "relevance": rel, "relevance_why": why, "relevance_kind": "CATALYST RELEVANCE",
                                "earnings_like": bool(EARNINGS_WORDS.search(a.get("headline") or "")),
                                "tone": _tone(f"{a.get('headline', '')} {a.get('summary', '')}"), "tone_kind": "DIRECTIONAL INTERPRETATION"}
                        out[s]["news"].append(item)
                        _store(db, "NEWS", item["source"], str(a.get("id", "")) or item["url"], s, item["headline"], item["url"], pub_dt,
                               {k: a.get(k) for k in ("id", "headline", "summary", "author", "source", "url", "symbols", "created_at", "updated_at")}, now)
        except ProviderError as exc:
            for s in symbols:
                out[s]["news_error"] = f"{exc.kind}: {exc.detail[:140]}"
            if record:
                record(exc.kind, exc.endpoint or "news", exc.detail, exc.http_status)
    else:
        for s in symbols:
            out[s]["news_error"] = f"provider {getattr(provider, 'name', '?')} has no news endpoint"
    # filings — one call per symbol
    for s in symbols:
        if edgar is None:
            out[s]["filings_error"] = "SEC EDGAR NOT CONFIGURED (BB_STOCKHUNTER_SEC_USER_AGENT empty)"
            continue
        try:
            fl = edgar.recent_filings(s, now - timedelta(days=f_days))
            out[s]["filings"] = fl
            for f in fl:
                _store(db, "FILING", "sec-edgar", f["accession"], s, f"{f['form']} {' '.join(f['items'])}".strip(), f["url"],
                       datetime.fromisoformat(f["accepted_at"]) if f.get("accepted_at") else None, f, now)
        except ProviderError as exc:
            out[s]["filings_error"] = f"{exc.kind}: {exc.detail[:140]}"
            if record:
                record(exc.kind, "edgar", exc.detail, exc.http_status)
    db.flush()
    return out


def judge(symbol: str, direction: str, facts: dict, now: datetime, ccfg: dict, name: str = "") -> dict:
    """The gate's verdict for one candidate from the facts gathered: statuses, class, conflict, decision.
    Three judgements kept apart (5.181): VERIFIED FACT (the article/filing exists, with source and time),
    CATALYST RELEVANCE (is it about THIS company), DIRECTIONAL INTERPRETATION (tone — only ever flags)."""
    now = aware(now)
    found, nerr = facts.get("news") or [], facts.get("news_error")
    fil, ferr = facts.get("filings") or [], facts.get("filings_error")
    relevant = [a for a in found if a.get("relevance") == "RELEVANT"]
    analyst = [a for a in found if a.get("relevance") == "ANALYST"]
    irrelevant = [a for a in found if a.get("relevance") == "IRRELEVANT"]
    news = relevant                                   # only company-specific articles count as a catalyst
    n_status = NEWS_UNAVAILABLE if nerr else (NEWS_VERIFIED if relevant else NO_CATALYST)
    f_status = FILINGS_UNAVAILABLE if ferr else (FILING_VERIFIED if fil else NO_FILING)
    released = next((f for f in fil if "2.02" in (f.get("items") or [])), None)
    earnings = {"upcoming": EARNINGS_UNAVAILABLE + " — no approved earnings-calendar source (Finnhub not approved)",
                "released": (f"8-K Item 2.02 accepted {released['accepted_at'] or released['filed']} (FACT) — {released['url']}"
                             if released else None),
                "status": "EARNINGS RELEASED (official 8-K 2.02 inside the window)" if released else
                          (FILINGS_UNAVAILABLE if ferr else EARNINGS_UNAVAILABLE),
                "checked_at": now.isoformat()}
    judged = relevant + analyst                       # tone of roundups is ignored: it is the market's tone, not the company's
    tones = [a["tone"] for a in judged]
    against = [a for a in judged if (direction == "BUY" and a["tone"] == "negative") or (direction == "SELL" and a["tone"] == "positive")]
    conflict = None
    if against and not any(t in ("positive" if direction == "BUY" else "negative", "mixed") for t in tones):
        conflict = (f"{len(against)} verified headline(s) read against the {direction} direction (INTERPRETATION of tone, not a fact): "
                    + " | ".join(a["headline"][:80] for a in against[:2]))
    # class
    if released:
        klass, why = "C", "setup with a VERIFIED earnings catalyst (official 8-K 2.02)"
    elif relevant:
        klass, why = "B", (f"setup with {len(relevant)} company-specific verified news item(s) inside {ccfg.get('news_window_h', 24)} h"
                           + (" — an earnings-like headline is NOT proof of an earnings event without the filing"
                              if any(a.get("earnings_like") for a in relevant) else ""))
    else:
        klass, why = "A", ("price/volume setup only" + (f" — {len(found)} article(s) found, none company-specific "
                                                        f"({len(irrelevant)} roundup/list, {len(analyst)} analyst note)" if found else ""))
    # decision, in order of severity; configured, never silent
    decision, reason = ALLOW, why
    on_news = str(ccfg.get("on_news_unavailable", FLAG)).upper()
    on_fil = str(ccfg.get("on_filings_unavailable", FLAG)).upper()
    on_conf = str(ccfg.get("on_conflict", FLAG)).upper()
    if nerr and on_news in (FLAG, BLOCK):
        decision, reason, klass = on_news, f"news check failed ({nerr}) — a provider error is not 'no news'; insufficient evidence", "D"
    elif ferr and on_fil in (FLAG, BLOCK):
        decision, reason, klass = on_fil, f"filings check failed ({ferr}) — insufficient evidence", "D"
    elif conflict and on_conf in (FLAG, BLOCK):
        decision, reason, klass = on_conf, conflict, "D"
    return {"symbol": symbol, "direction": direction, "checked_at": now.isoformat(),
            "news": {"status": n_status, "window_h": ccfg.get("news_window_h", 24), "n": len(relevant), "found": len(found),
                     "relevant": len(relevant), "analyst": len(analyst), "irrelevant": len(irrelevant),
                     "stale_ignored": facts.get("news_stale", 0), "duplicates_ignored": facts.get("news_dup", 0),
                     "error": nerr, "items": (relevant + analyst + irrelevant)[:8]},
            "filings": {"status": f_status, "window_days": ccfg.get("filing_window_days", 3), "n": len(fil), "error": ferr, "items": fil[:6]},
            "earnings": earnings, "class": klass, "class_reason": reason if klass == "D" else why, "conflict": conflict,
            "decision": decision, "decision_reason": reason, "rule": "event-risk-gate-v1"}


def summary(j: dict) -> str:
    """The one line the screener column and the alert carry."""
    e = j["earnings"]
    return (f"class {j['class']} · {j['news']['status']} ({j['news']['n']} relevant of {j['news'].get('found', j['news']['n'])}) · "
            f"{j['filings']['status']} ({j['filings']['n']}) · "
            f"{'EARNINGS RELEASED' if e.get('released') else 'EARNINGS DATA UNAVAILABLE'} · {j['decision']}")[:160]
