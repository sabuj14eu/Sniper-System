"""v5.273 — the Evidence Board's QUICK VIEW (Shyam, 2026-12-10: "make evidence board like this 6 box
with clear understand … like JPM market intel in advance, macro and news all combine … quick view
before macro news come so easy for positioning").

Two things, both DISPLAY ONLY and both built from read models that already exist:

1. SIX BOXES in the Stress Monitor's shape: the five scorecard categories and the news feed, each with
   one word, one plain sentence, how many indicators stand behind the word, and what is missing.
2. BEFORE THE NEXT RELEASE: per upcoming USD release, when, forecast vs previous, both sides of the
   forecast by the fixed convention (macro-reactions-v2), and what each asset DID after past prints of
   that family — with n and the Evidence-Law label. No probability and no call: the nowcast P1 verdict
   (2026-11-06) closed that, and the board is an evidence dashboard, not a predictor.
"""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal

UTC = timezone.utc
H = {"X-Brain-Secret": "test-brain-secret"}

# Years away from every other test's calendar rows.
NOW = datetime(2034, 3, 6, 12, 0, tzinfo=UTC)
JOLTS_AT = datetime(2034, 3, 7, 15, 0, tzinfo=UTC)
FOMC_AT = datetime(2034, 3, 8, 19, 0, tzinfo=UTC)


def _ev(title, when, prev, exp, impact="high", ccy="USD"):
    return {"title": title, "impact": impact, "currency": ccy, "affected_symbols": ["GOLD"],
            "event_time": when.isoformat(), "actual": "", "previous": prev, "forecast": exp}


def _cat(name, verdict, bull, bear, rows, superseded=0, missing=()):
    return {"name": name, "verdict": verdict, "n": bull + bear, "bullish": bull, "bearish": bear, "rows": rows,
            "superseded": superseded, "unverified": 0, "missing": list(missing),
            "states": {"RELEASED": sum(1 for r in rows if r.get("released")), "SCHEDULED": 0, "NO_FIGURE": 0,
                       "NOT_IN_WINDOW": len(missing)}}


def _row(label, vs_prev, released=True, validated=True, superseded=False, period=None, next_at=None, **kw):
    return {"label": label, "vs_previous": vs_prev, "released": released, "validated": validated,
            "superseded": superseded, "period": period, "next_at": next_at, "state": "RELEASED" if released else
            "NOT_IN_WINDOW", **kw}


def test_the_evidence_law_label_follows_n():
    from app.services.market_intel import evidence_label

    assert evidence_label(0) == "no history"
    assert "too few" in evidence_label(4)
    assert "luck" in evidence_label(19)                # n<20 is luck — the Evidence Law's own word
    assert "not yet judgeable" in evidence_label(60)
    assert evidence_label(100) == "judgeable sample"


def test_six_boxes_five_categories_and_the_news_feed_each_with_its_word_and_what_stands_behind_it():
    from app.services.market_intel import boxes

    t = datetime(2034, 2, 13, 13, 30, tzinfo=UTC)
    rows = [_row("CPI Core MoM", "USD Bearish", period=t), _row("CPI MoM", "USD Bearish", period=t),
            _row("PPI MoM", "USD Bearish", period=t), _row("PPI Core MoM", "USD Bearish", period=t),
            _row("Core PCE MoM", "USD Bullish", period=t - timedelta(days=9), next_at=JOLTS_AT,
                 next_expected="0.3%", next_previous="0.2%", next_implies="USD Bullish"),
            _row("CPI YoY", "USD Neutral", period=t),
            _row("CPI Core YoY", "USD Bullish", superseded=True, period=t - timedelta(days=30)),
            _row("PCE MoM", "UNKNOWN", released=False)]
    sc = {"categories": [
        _cat("Health of the consumer", "UNKNOWN", 0, 0, [_row("Retail Sales MoM", "UNKNOWN", released=False)],
             missing=["Retail Sales MoM"]),
        _cat("Labor market", "USD Bullish", 2, 1, [_row("Non-Farm Payrolls", "USD Bullish", period=t)] * 3),
        _cat("Inflation", "USD Bearish", 1, 4, rows, superseded=1, missing=["PCE MoM"]),
        _cat("Housing market", "USD Neutral", 1, 1, [_row("Housing Starts", "USD Bullish", period=t)] * 2),
        _cat("Manufacturing & services", "UNKNOWN", 0, 0, []),
    ]}
    news = {"counts": {"events": 4, "current": 2, "recent": 1, "stale": 1},
            "feed": {"state": "LIVE", "age_min": 12, "note": ""},
            "events": [{"headline": "Strait closed to tankers", "impact_class": "HIGH",
                        "freshness": {"state": "CURRENT"}}]}
    bx = boxes(sc, news, NOW)

    assert [b["label"] for b in bx] == ["Health of the consumer", "Labor market", "Inflation", "Housing market",
                                        "Manufacturing & services", "News & geopolitics"]
    infl = bx[2]
    assert infl["word"] == "USD BEARISH" and infl["tone"] == "bear"
    assert "1 USD-positive" in infl["text"] and "4 USD-negative" in infl["text"]
    assert infl["coverage"] == "5 of 8 indicators counted"
    assert infl["not_counted"] == ["1 not the latest release", "1 unchanged", "1 not in the calendar window"]
    assert infl["newest"] == t
    assert infl["next"] == {"label": "Core PCE MoM", "at": JOLTS_AT, "in_h": 27.0, "consensus": "0.3%",
                            "previous": "0.2%", "implies": "USD Bullish"}
    # UNKNOWN is the absence of a reading, never Neutral — and the sentence says which it is
    assert bx[0]["word"] == "UNKNOWN" and "not Neutral" in bx[0]["text"]
    assert bx[3]["word"] == "NEUTRAL" and "1 USD-positive" in bx[3]["text"]
    assert bx[1]["word"] == "USD BULLISH" and bx[1]["tone"] == "bull"
    # the news box counts events; a headline never gives a direction
    nb = bx[5]
    assert nb["word"] == "ACTIVE" and nb["coverage"] == "2 current · 1 recent · 4 events"
    assert "UNKNOWN" in nb["text"] and "Strait closed to tankers" in nb["lead"]


def test_a_silent_news_feed_is_unknown_not_quiet():
    from app.services.market_intel import boxes

    quiet = {"counts": {"events": 0, "current": 0, "recent": 0}, "feed": {"state": "LIVE", "age_min": 5}, "events": []}
    stale = {"counts": {"events": 0, "current": 0, "recent": 0},
             "feed": {"state": "STALE", "age_min": 900, "note": "the geopolitical feed last posted 900 min ago"},
             "events": []}
    assert boxes({"categories": []}, quiet, NOW)[-1]["word"] == "QUIET"
    b = boxes({"categories": []}, stale, NOW)[-1]
    assert b["word"] == "UNKNOWN" and "900 min" in b["text"]
    never = {"counts": {}, "events": [], "feed": {"state": "UNKNOWN", "age_min": None, "note":
             "no geopolitical headline has ever been posted — the feed has never run. Silence here is not a quiet world"}}
    assert boxes({"categories": []}, never, NOW)[-1]["text"].lower().count("silence") == 1   # said once


def test_a_move_is_printed_with_its_sign_and_zero_has_none():
    from app.services.market_intel import pct_text

    assert pct_text(0.274) == "+0.27%" and pct_text(-0.4) == "-0.40%"
    assert pct_text(-0.001) == "0.00%" and pct_text(None) == ""


def _seed_calendar(client):
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        _ev("JOLTS Job Openings", JOLTS_AT, "7.10M", "7.30M"),
        _ev("Federal Funds Rate", FOMC_AT, "4.00%", "4.00%"),
        _ev("FOMC Member Smith Speaks", FOMC_AT + timedelta(hours=3), "", "", impact="medium"),
        _ev("ECB Main Refinancing Rate", FOMC_AT + timedelta(hours=18), "2.15%", "2.15%", ccy="EUR"),
    ]})
    assert r.status_code == 200, r.text


def test_the_briefing_gives_when_the_forecast_and_both_sides_of_it(client):
    from app.services.market_intel import briefing

    _seed_calendar(client)
    with SessionLocal() as db:
        b = briefing(db, NOW)
    assert b["rule"] == "market-intel-v1"
    assert [r["at"] for r in b["releases"]] == [JOLTS_AT, FOMC_AT]
    j = b["releases"][0]
    assert j["in_min"] == 27 * 60 and j["in_words"] == "in 1 d 3 h"
    assert j["rows"] == [{"title": "JOLTS Job Openings", "family": "JOLTS", "impact": "high", "forecast": "7.30M",
                          "previous": "7.10M", "if_forecast_holds": "USD Bullish"}]
    # the platform's own news gate around a HIGH USD event: 45 minutes either side
    assert j["gate"] == {"from": JOLTS_AT - timedelta(minutes=45), "to": JOLTS_AT + timedelta(minutes=45), "min": 45}
    s = j["scenarios"][0]
    assert s["family"] == "JOLTS" and s["convention"] is True
    assert s["above"]["label"] == "ABOVE 7.30M" and s["below"]["label"] == "BELOW 7.30M"
    assert {a: c["expected"] for a, c in s["above"]["assets"].items()} == {
        "DXY": 1, "US10Y": 1, "GOLD": -1, "SILVER": -1, "US100": -1}
    assert {a: c["expected"] for a, c in s["below"]["assets"].items()} == {
        "DXY": -1, "US10Y": -1, "GOLD": 1, "SILVER": 1, "US100": 1}
    # the other HIGH rows of the week are a schedule, not a scenario; a medium-impact speech is in neither
    assert [x["title"] for x in b["schedule"]] == ["ECB Main Refinancing Rate"]
    assert "not a forecast" in b["authority"] and "not a probability" in b["authority"]


def test_a_rate_decision_has_no_direction_rule_and_the_card_says_so(client):
    from app.services.market_intel import briefing

    _seed_calendar(client)
    with SessionLocal() as db:
        f = briefing(db, NOW)["releases"][1]
    s = f["scenarios"][0]
    assert s["family"] == "FOMC" and s["convention"] is False
    assert "no fixed direction rule" in s["why"]
    assert all(c["expected"] == 0 for c in s["any"]["assets"].values())
    assert f["rows"][0]["if_forecast_holds"] == "UNKNOWN"


def test_the_history_beside_each_arrow_is_the_reaction_tables_own_count_and_never_called_reliable_early(client):
    from app.models.trading import EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr
    from app.services.market_intel import briefing

    _seed_calendar(client)
    with SessionLocal() as db:
        # six past JOLTS releases that printed ABOVE forecast; gold fell after five of them
        for i in range(6):
            at = datetime(2033, 3 + i, 4, 15, 0, tzinfo=UTC)
            e = EconomicEvent(title="JOLTS Job Openings", impact="high", currency="USD", affected_symbols=["GOLD"],
                              expected="7.0M", previous="6.9M", actual="7.2M", event_time=at)
            db.add(e)
            db.commit()
            ret = 0.2 if i == 0 else -0.4
            db.add(MacroReaction(ruleset=mr.RULE, event_id=e.id, event_title=e.title, family="JOLTS", release_at=at,
                                 asset="GOLD", tf_used="1m", base_price=4000.0, validated=True, surprise=0.2,
                                 surprise_sign="HIGHER", ret_5=ret / 4, ret_15=ret / 2, ret_30=ret, ret_60=ret,
                                 ret_240=ret, max_up_240=0.3, max_down_240=-0.5, atr_pre_pct=0.1, spread_pre=20.0,
                                 bars_in_window=250, coverage="FULL", overlap_n=0))
            db.commit()
        cell = briefing(db, NOW)["releases"][0]["scenarios"][0]["above"]["assets"]["GOLD"]
        fam = next(f for f in mr.analysis(db, "GOLD", NOW)["families"] if f["family"] == "JOLTS")
        want = next(b for b in fam["buckets"] if b["sign"] == "HIGHER")
    assert cell["n"] == want["all"]["n"] >= 1
    assert (cell["hit"], cell["hit_n"]) == (want["all"]["hit_60"], want["all"]["hit_60_n"])
    assert cell["median_60"] == want["all"]["median_60"]
    assert cell["median_text"].endswith("%")
    assert cell["status"] == want["status"]
    assert cell["status"] not in ("VALIDATED", "TRADING-USEFUL") and cell["reliable"] is False
    assert cell["label"]                                   # the Evidence-Law words, never blank
    # an asset with no stored reaction is "no history", never a silent zero that reads as a result
    dxy = briefing(SessionLocal(), NOW)["releases"][0]["scenarios"][0]["below"]["assets"]["DXY"]
    assert dxy["n"] == 0 and dxy["label"] == "no history" and dxy["hit"] is None


def test_nothing_ahead_is_said_and_a_stale_calendar_is_named():
    from app.services.market_intel import briefing

    far = datetime(2041, 1, 1, tzinfo=UTC)
    with SessionLocal() as db:
        b = briefing(db, far, calendar={"age_min": 5000, "max_age_min": 180, "last_post_at": far - timedelta(minutes=5000)})
    assert b["releases"] == [] and "no USD release" in b["empty_why"]
    assert b["calendar_stale"] is True and "5000 min" in b["calendar_note"]


def test_the_panel_the_page_and_the_feed_carry_the_quick_view(client, user_client):
    from app.services.evidence_board import panel

    _seed_calendar(client)
    with SessionLocal() as db:
        p = panel(db, NOW)
    intel = p["intel"]
    assert intel["rule"] == "market-intel-v1" and len(intel["boxes"]) == 6
    assert intel["briefing"]["releases"][0]["rows"][0]["title"] == "JOLTS Job Openings"
    # the Stress Monitor is fenced (5.268 / 5.270: only its own route and page may read it) — the card
    # links to its page and reads none of its words
    assert "stress" not in intel

    html = user_client.get("/evidence-board").text
    assert html.count('class="intel-box') == 6
    assert "Quick view" in html and "Before the next release" in html
    assert "not a probability, not a call" in html and 'href="/stress"' in html

    body = client.get("/api/v1/evidence/board", headers=H).json()
    assert body["intel"]["rule"] == "market-intel-v1" and len(body["intel"]["boxes"]) == 6
    assert body["read_only"] is True


def test_a_fault_in_the_quick_view_is_said_and_the_board_still_answers(client, user_client, monkeypatch):
    from app.services import market_intel
    from app.services.evidence_board import panel

    def boom(*a, **k):
        raise RuntimeError("reaction table offline")

    monkeypatch.setattr(market_intel, "intel", boom)
    with SessionLocal() as db:
        p = panel(db, NOW)
    assert p["intel"]["boxes"] == [] and "reaction table offline" in p["intel"]["fault"]
    assert p["summary"]["word"]                              # everything the board had is still there
    html = user_client.get("/evidence-board")
    assert html.status_code == 200 and "quick view unavailable" in html.text
    assert client.get("/api/v1/evidence/board", headers=H).status_code == 200


# ── v5.274 — two faults of the quick view, read on the box on 2026-12-10 ───────────────────────
def test_the_news_box_names_the_headline_of_the_real_news_board(client):
    """The box read `title`; a news fact carries `headline`. The first test above handed the box a dict
    with the key the box wanted, so it passed while the page printed "HIGH" and nothing after it. This
    one builds the box from the real board."""
    from datetime import timedelta

    from app.models.trading import GeoEvent
    from app.models.user import utcnow
    from app.services.market_intel import boxes
    from app.services.news_facts import board as news_board

    now = utcnow()
    with SessionLocal() as db:
        db.query(GeoEvent).filter(GeoEvent.source == "t5274").delete(synchronize_session=False)
        db.add(GeoEvent(headline="Pipeline shut after blast, exports suspended", source="t5274",
                        url="https://t5274.example/1", published_at=now - timedelta(minutes=5), fetched_at=now,
                        category="CONFLICT", severity="HIGH", affected_symbols=["OIL", "GOLD"], mapping_note=""))
        db.commit()
        try:
            nb = boxes({"categories": []}, news_board(db, "", now), now)[-1]
        finally:
            # the test database is shared: a headline left here becomes the newest event of every news test after it
            db.query(GeoEvent).filter(GeoEvent.source == "t5274").delete(synchronize_session=False)
            db.commit()
    assert nb["word"] == "ACTIVE"
    lead = nb["lead"]
    assert " · " in lead and len(lead.split(" · ", 1)[1]) > 10        # a severity AND a headline, never a bare word
    assert not lead.endswith("·")


def test_every_indicator_is_named_once_counted_or_not():
    """Labor on the box: `6 of 7 indicators counted · not counted: 1 not the latest release · 1 unverified
    figure` — one row (ADP Weekly) named twice, so the line added up to 8 of 7."""
    from app.services.market_intel import boxes

    t = datetime(2034, 2, 13, 13, 30, tzinfo=UTC)
    rows = [_row("ISM Manufacturing", "USD Bullish", validated=False, superseded=True, period=t),      # both at once
            _row("ISM Services", "USD Bearish", validated=False, superseded=True, period=t),
            _row("UMich", "USD Bearish", validated=False, period=t),                                # unverified only
            _row("GDP", "USD Bullish", period=t), _row("Durable Goods", "USD Bearish", period=t),
            _row("Industrial Production", "USD Bearish", period=t),
            _row("Trade Balance", "UNKNOWN", released=False)]
    cat = _cat("Manufacturing & services", "USD Bearish", 1, 2, rows, superseded=2, missing=["Trade Balance"])
    cat["unverified"] = 3
    b = boxes({"categories": [cat]}, {"counts": {}, "feed": {"state": "LIVE"}, "events": []}, NOW)[0]
    assert b["coverage"] == "3 of 7 indicators counted"
    assert b["not_counted"] == ["2 not the latest release", "1 unverified figure", "1 not in the calendar window"]
    assert 3 + sum(int(x.split(" ", 1)[0]) for x in b["not_counted"]) == len(rows)
