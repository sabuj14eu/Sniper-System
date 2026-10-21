"""v5.179 — GATE F (event risk) runs BEFORE a row can be QUALIFIED (release B of the quality-gate plan).
Shyam's six cases, each with its verdict: earnings released (official 8-K 2.02) · verified news catalyst ·
no relevant news · the news service fails · earnings/filings unavailable · a relevant official filing;
plus the conflict case and the scanner order. Nothing here reaches an executor.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from tests.test_stock_hunter_5162 import _db, _day, _now, _settings

NOW = datetime(2026, 10, 21, 15, 0, tzinfo=timezone.utc)


def _edgar(filings_by_cik: dict, fail: int | None = None):
    from stockhunter.provider.edgar import EdgarClient

    def handler(req: httpx.Request) -> httpx.Response:
        assert "@" in req.headers.get("user-agent", "")          # the fair-access header travels on every call
        if fail:
            return httpx.Response(fail)
        if req.url.path.endswith("company_tickers.json"):
            return httpx.Response(200, json={"0": {"cik_str": 1, "ticker": "ERN", "title": "Earnings Corp"},
                                             "1": {"cik_str": 2, "ticker": "FIL", "title": "Filing Corp"},
                                             "2": {"cik_str": 3, "ticker": "QUIET", "title": "Quiet Corp"},
                                             "3": {"cik_str": 4, "ticker": "NEWSY", "title": "Newsy Corp"},
                                             "4": {"cik_str": 5, "ticker": "BADN", "title": "Bad News Corp"}})
        cik = int(req.url.path.split("CIK")[1].split(".")[0])
        rows = filings_by_cik.get(cik, [])
        rec = {k: [r[k] for r in rows] for k in ("accessionNumber", "filingDate", "acceptanceDateTime", "form", "items", "primaryDocument")}
        return httpx.Response(200, json={"filings": {"recent": rec}})

    return EdgarClient("Brother Bot test@example.com", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s_: None)


def _alpaca(news: list[dict] | None, status: int = 200):
    from stockhunter.provider.alpaca import AlpacaProvider

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v1beta1/news":
            if status != 200:
                return httpx.Response(status, json={"message": "news service down"})
            return httpx.Response(200, json={"news": news or [], "next_page_token": None})
        return httpx.Response(404)

    return AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s_: None)


def _art(sym, headline, hours_ago=2.0, source="benzinga", id_=None):
    t = (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": id_ or abs(hash((sym, headline))) % 10**8, "headline": headline, "summary": "", "author": "x", "source": source,
            "url": f"https://example.test/{sym}", "symbols": [sym], "created_at": t, "updated_at": t}


def _filing(acc, form, items, days_ago=0.5, doc="doc.htm"):
    t = NOW - timedelta(days=days_ago)
    return {"accessionNumber": acc, "filingDate": t.strftime("%Y-%m-%d"), "acceptanceDateTime": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "form": form, "items": items, "primaryDocument": doc}


def test_gate_f_six_cases_with_their_verdicts(client, capsys):
    from stockhunter.catalysts import check_symbols, judge, summary
    from stockhunter.config import load_thresholds
    from stockhunter.models import ShCatalyst

    ccfg = load_thresholds()["catalysts"]
    db = _db()
    edgar = _edgar({1: [_filing("0000000001-26-000001", "8-K", "2.02,9.01")],            # ERN: earnings released today
                    2: [_filing("0000000002-26-000002", "8-K", "8.01")],                  # FIL: other official filing
                    3: [], 4: [], 5: []})
    news = [_art("NEWSY", "Newsy Corp wins contract, raises guidance"),
            _art("BADN", "Bad News Corp misses estimates, cuts guidance"),
            _art("ERN", "Earnings Corp reports Q3 results")]
    p = _alpaca(news)
    syms = ["ERN", "NEWSY", "QUIET", "BADN", "FIL"]
    facts = check_symbols(db, p, edgar, syms, NOW, ccfg)
    db.commit()
    v = {s: judge(s, "BUY", facts[s], NOW, ccfg) for s in syms}
    # 1. verified earnings (released): class C, ALLOW, the 8-K 2.02 as a FACT with its link
    assert v["ERN"]["class"] == "C" and v["ERN"]["decision"] == "ALLOW" and "8-K Item 2.02" in v["ERN"]["earnings"]["released"]
    assert v["ERN"]["earnings"]["released"].endswith("/doc.htm") and "FACT" in v["ERN"]["earnings"]["released"]
    assert v["ERN"]["earnings"]["upcoming"].startswith("EARNINGS DATA UNAVAILABLE")          # no approved calendar source — said, not hidden
    # 2. verified news catalyst, tone with the direction: class B, ALLOW, NEWS VERIFIED with source + timestamp + ticker match
    n = v["NEWSY"]["news"]
    assert v["NEWSY"]["class"] == "B" and v["NEWSY"]["decision"] == "ALLOW" and n["status"] == "NEWS VERIFIED"
    assert n["items"][0]["source"] == "benzinga" and n["items"][0]["published_at"].startswith("2026-10-21T13:00") and n["items"][0]["ticker_match"]
    assert n["items"][0]["tone"] == "positive" and n["items"][0]["tone_kind"] == "INTERPRETATION"
    # 3. no relevant news, no filing: class A, ALLOW, NO VERIFIED CATALYST / NO RELEVANT FILING
    assert v["QUIET"]["class"] == "A" and v["QUIET"]["decision"] == "ALLOW"
    assert v["QUIET"]["news"]["status"] == "NO VERIFIED CATALYST" and v["QUIET"]["filings"]["status"] == "NO RELEVANT FILING"
    # 6. a relevant official filing (8-K 8.01): FILING VERIFIED as a FACT, not an earnings release → class A
    f = v["FIL"]["filings"]
    assert f["status"] == "FILING VERIFIED" and f["items"][0]["form"] == "8-K" and f["items"][0]["items"] == ["8.01"]
    assert f["items"][0]["url"].startswith("https://www.sec.gov/Archives/edgar/data/2/") and v["FIL"]["earnings"]["released"] is None
    # the conflict case: BUY against a negative headline → class D, FLAG, direction untouched
    assert v["BADN"]["class"] == "D" and v["BADN"]["decision"] == "FLAG" and "INTERPRETATION" in v["BADN"]["conflict"]
    assert v["BADN"]["direction"] == "BUY"
    # the FACT ledger holds every article and filing once, with the source's timestamp
    assert db.query(ShCatalyst).filter_by(kind="NEWS").count() == 3 and db.query(ShCatalyst).filter_by(kind="FILING").count() == 2
    check_symbols(db, p, edgar, syms, NOW, ccfg)
    assert db.query(ShCatalyst).count() == 5
    # 4. the news service fails: NEWS UNAVAILABLE, never "no news"; class D, FLAG
    facts = check_symbols(db, _alpaca(None, status=503), edgar, ["QUIET"], NOW, ccfg)
    v4 = judge("QUIET", "BUY", facts["QUIET"], NOW, ccfg)
    assert v4["news"]["status"] == "NEWS UNAVAILABLE" and v4["news"]["error"] and v4["decision"] == "FLAG" and v4["class"] == "D"
    # 5. earnings/filings unavailable (EDGAR not configured): FILINGS UNAVAILABLE + EARNINGS DATA UNAVAILABLE, FLAG by config
    facts = check_symbols(db, p, None, ["QUIET"], NOW, ccfg)
    v5 = judge("QUIET", "BUY", facts["QUIET"], NOW, ccfg)
    assert v5["filings"]["status"] == "FILINGS UNAVAILABLE" and "NOT CONFIGURED" in v5["filings"]["error"]
    assert v5["earnings"]["status"] == "FILINGS UNAVAILABLE" and v5["decision"] == "FLAG"
    assert judge("QUIET", "BUY", facts["QUIET"], NOW, {**ccfg, "on_filings_unavailable": "ALLOW"})["decision"] == "ALLOW"
    # EDGAR refusing (403: bad User-Agent) is UNAVAILABLE too
    facts = check_symbols(db, p, _edgar({}, fail=403), ["QUIET"], NOW, ccfg)
    assert judge("QUIET", "BUY", facts["QUIET"], NOW, ccfg)["filings"]["status"] == "FILINGS UNAVAILABLE"
    line = summary(v["ERN"])
    assert line.startswith("class C") and "EARNINGS RELEASED" in line and line.endswith("ALLOW")
    print("\nGATE F VERDICTS")
    for s_ in syms + ["QUIET(news down)", "QUIET(no edgar)"]:
        j = v.get(s_) or (v4 if "news down" in s_ else v5)
        print(f"  {s_:16} class {j['class']} {j['decision']:5} news={j['news']['status']} filings={j['filings']['status']} "
              f"earnings={j['earnings']['status'][:40]} :: {j['decision_reason'][:70]}")
    db.close()


def test_the_gate_runs_before_qualified_and_flagged_rows_never_alert(client):
    """Scanner order: levels → gate F → QUALIFIED → signals/alerts. With EDGAR unconfigured every row is FLAGGED
    (CONFLICT_REVIEW) and nothing qualifies or alerts; with filings allowed and no news, rows qualify as class A."""
    from stockhunter.config import load_thresholds
    from stockhunter.models import ShAlert, ShCandidate, ShSignal
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.scanner import run_scan

    class P(SyntheticProvider):
        name = "fixture-pretend"          # a REAL-looking provider: the gate applies (it skips the synthetic market by name)
        news_calls = 0

        def news(self, symbols, start, end, limit=50, pages=3):
            P.news_calls += 1
            return []

    db = _db()
    cfg = load_thresholds()
    cfg["catalysts"] = {**cfg["catalysts"], "on_filings_unavailable": "ALLOW"}
    s = _settings(sec_user_agent="")          # EDGAR NOT CONFIGURED
    # a synthetic day on which at least one row qualifies under the 5.175 "no chasing" rule (days differ)
    for k in range(26, 45):
        now = _now(k)
        run_a = run_scan(db, P(now=now), now, s, cfg=cfg)
        assert run_a.status == "COMPLETE", run_a.reason
        if run_a.counts["qualified"] >= 1:
            break
    assert run_a.counts["qualified"] >= 1 and run_a.counts["event_gate"]["allow"] >= 1
    q = db.query(ShCandidate).filter_by(run_id=run_a.run_id, status="QUALIFIED").first()
    assert q.evidence["catalysts"]["class"] == "A" and q.evidence["catalysts"]["news"]["status"] == "NO VERIFIED CATALYST"
    assert q.evidence["catalysts"]["filings"]["status"] == "FILINGS UNAVAILABLE"      # said on the row even when allowed
    sig = db.query(ShSignal).filter_by(signal_id=q.signal_id).one()
    assert sig.evidence["catalysts"]["decision"] == "ALLOW"
    # the same market five minutes later under the DEFAULT config: filings unavailable → every row FLAGGED,
    # nothing QUALIFIED, no new signal, no alert — the gate runs before qualification and refuses to pass silently
    P.news_calls = 0
    now2 = now                                 # the same instant: the same rows reach the gate, now under the default config
    run = run_scan(db, P(now=now2), now2, s)
    assert run.status == "COMPLETE", run.reason
    g = run.counts["event_gate"]
    assert g["checked"] >= 1 and g["flag"] == g["checked"] and run.counts["qualified"] == 0 and run.counts["conflict_review"] >= 1
    rows = db.query(ShCandidate).filter_by(run_id=run.run_id, status="CONFLICT_REVIEW").all()
    assert rows and all(r.reject_reason.startswith("gate F:") and r.evidence["catalysts"]["filings"]["status"] == "FILINGS UNAVAILABLE" for r in rows)
    assert all(r.catalyst.startswith("class D") for r in rows) and all(r.signal_id is None for r in rows)
    assert db.query(ShSignal).filter(ShSignal.first_run_id == run.run_id).count() == 0
    assert db.query(ShAlert).join(ShSignal, ShSignal.signal_id == ShAlert.signal_id).filter(ShSignal.first_run_id == run.run_id).count() == 0
    assert P.news_calls == 1                                     # one batched news call for the whole gate
    # these runs would become the screener's "latest run" for later tests (a non-synthetic provider): remove them
    from stockhunter.models import ShScanRun
    db.query(ShScanRun).filter(ShScanRun.provider["name"].as_string() == "fixture-pretend").delete(synchronize_session=False)
    db.commit()
    db.close()


def test_one_article_with_several_symbols_is_stored_per_symbol_without_a_fault(client):
    """5.180 — the box's first live gate: one Benzinga article named SMCI, SPCX and AAPL and the store
    collided on (kind, source, id). Now the key carries the symbol and the insert is ignore-on-conflict."""
    from stockhunter.catalysts import check_symbols
    from stockhunter.config import load_thresholds
    from stockhunter.models import ShCatalyst

    ccfg = load_thresholds()["catalysts"]
    db = _db()
    art = _art("MULTI1", "SpaceX Jumps 10%, Nasdaq 100 Rises", id_=62504696)
    art["symbols"] = ["MULTI1", "MULTI2", "MULTI3"]
    p = _alpaca([art])
    facts = check_symbols(db, p, None, ["MULTI1", "MULTI2", "MULTI3"], NOW, ccfg)
    db.commit()
    assert all(facts[s_]["news"] and facts[s_]["news"][0]["ticker_match"] for s_ in ("MULTI1", "MULTI2", "MULTI3"))
    assert db.query(ShCatalyst).filter_by(kind="NEWS", external_id="62504696").count() == 3
    check_symbols(db, p, None, ["MULTI1", "MULTI2", "MULTI3"], NOW, ccfg)      # again: no fault, no duplicates
    db.commit()
    assert db.query(ShCatalyst).filter_by(kind="NEWS", external_id="62504696").count() == 3
    db.close()


def test_a_gate_fault_flags_every_row_and_never_ends_the_cycle(client):
    from stockhunter.models import ShCandidate, ShProviderEvent
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.scanner import run_scan

    class P(SyntheticProvider):
        name = "fixture-pretend"

        def news(self, symbols, start, end, limit=50, pages=3):
            raise RuntimeError("boom in the collector")      # not a ProviderError: the kind of fault that killed the box's cycle

    db = _db()
    for k in range(46, 60):
        now = _now(k)
        run = run_scan(db, P(now=now), now, _settings(sec_user_agent=""))
        if run.status == "STALE":            # an early-close day: 15:35 is after the bell; try the next day
            continue
        assert run.status == "COMPLETE", run.reason
        if run.counts.get("event_gate", {}).get("checked"):
            break
    g = run.counts["event_gate"]
    assert g["checked"] >= 1 and g["flag"] == g["checked"] and run.counts["qualified"] == 0
    rows = db.query(ShCandidate).filter_by(run_id=run.run_id, status="CONFLICT_REVIEW").all()
    assert all("gate fault" in (r.evidence["catalysts"]["news"]["error"] or "") for r in rows) if rows else True
    assert db.query(ShProviderEvent).filter_by(run_id=run.run_id, kind="GATE_FAULT").count() == 1
    from stockhunter.models import ShScanRun
    db.query(ShScanRun).filter(ShScanRun.provider["name"].as_string() == "fixture-pretend").delete(synchronize_session=False)
    db.commit()
    db.close()
