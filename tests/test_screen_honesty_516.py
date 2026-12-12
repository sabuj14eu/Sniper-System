"""v5.16 — four screen faults Shyam read off a live SILVER desk.

Each one was the same species: a screen printing a TRUE value under a
label that answered a DIFFERENT question, with the question invisible.

  1. "latest closed 15m bar 20:30 UTC (61m since close)" at 21:46, and
     "DATA STALE" as the whole diagnosis.
  2. "15m EMA200 65.136 · flat · UNKNOWN STALE" — UNKNOWN meaning "no
     EMA200" printed beside an EMA200.
  3. "news LOW" in the chip row beside "news risk is HIGH" in the Brief.
  4. A 13:00 brief wearing an emerald "data LIVE" chip at 21:46.

None of these were SILVER-specific: all four live in code every asset
renders. The tests prove the fix by ASSET-INDEPENDENT means — service
behaviour and rendered markup — not by one symbol's stored rows.
"""
import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "ZFEED"          # synthetic: never touch a seeded symbol's rows


def _utc(offset_min=0):
    return datetime.now(timezone.utc) + timedelta(minutes=offset_min)


def _post_15m(client, symbol, bars, last_close_min_ago, base=100.0):
    """Store `bars` closed 15m candles ending `last_close_min_ago` ago."""
    end = int(time.time()) - last_close_min_ago * 60
    candles = [{"ts": end - (bars - i) * 900, "o": base, "h": base * 1.002,
                "l": base * 0.998, "c": base, "v": 100} for i in range(bars)]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": "15m",
                             "candles": candles}).status_code == 200


# ── 1. THE STALE FEED NOW CARRIES A DIAGNOSIS ────────────────────────

def test_a_stale_feed_is_diagnosed_against_its_peers_not_left_as_stale(client):
    """STALE named a symptom. The question "is this symbol behind ALONE"
    is decidable from the cohort already in the candle table, and the
    answer changes what a human should do: a wide stop is an incident,
    one symbol behind is not."""
    from app.database import SessionLocal
    from app.services.feed_diag import feed_diagnosis

    _post_15m(client, SYM, bars=40, last_close_min_ago=600)   # 10h behind
    db = SessionLocal()
    try:
        d = feed_diagnosis(db, SYM)
        assert d["state"] != "LIVE"
        assert d["state"] in ("MARKET_CLOSED", "CANNOT_SEPARATE",
                              "SYMBOL_ONLY", "FEED_WIDE")
        assert d["detail"], "a diagnosis with no detail is still just STALE"
        assert d["note"], "every diagnosis says what it does and does not claim"
        # It names the cohort it judged against — the evidence, not a
        # bare verdict — and the counts must add up.
        assert d["peers_behind"] + d["peers_current"] == d["peers_total"]
        assert d["age_min"] is not None and d["age_min"] > d["behind_after_min"]
    finally:
        db.close()


def test_a_current_feed_is_live_and_says_what_behind_would_mean(client):
    from app.database import SessionLocal
    from app.services.feed_diag import feed_diagnosis

    _post_15m(client, "ZFRESH", bars=40, last_close_min_ago=1)
    db = SessionLocal()
    try:
        d = feed_diagnosis(db, "ZFRESH")
        assert d["state"] == "LIVE"
        assert d["behind_after_min"] == 30      # 2 × 15m, stated on screen
    finally:
        db.close()


def test_silence_never_becomes_retired_or_not_expected(client):
    """The refusal that matters most. A symbol that has been quiet for
    months must NOT be reasoned into "nothing was due" — that is how a
    real outage suppresses its own alarm."""
    from app.database import SessionLocal
    from app.services.feed_diag import feed_diagnosis

    _post_15m(client, "ZDEAD", bars=30, last_close_min_ago=60 * 24 * 90)
    db = SessionLocal()
    try:
        d = feed_diagnosis(db, "ZDEAD")
        assert d["state"] in ("SYMBOL_ONLY", "FEED_WIDE", "CANNOT_SEPARATE",
                              "MARKET_CLOSED")
        blob = f"{d['state']} {d['detail']} {d['note']}".upper()
        for banned in ("RETIRED", "NOT EXPECTED", "DELISTED", "NO LONGER"):
            assert banned not in blob, f"inferred {banned!r} from silence"
    finally:
        db.close()


def test_a_symbol_with_no_candles_is_never_posted_not_stale(client):
    from app.database import SessionLocal
    from app.services.feed_diag import feed_diagnosis

    db = SessionLocal()
    try:
        d = feed_diagnosis(db, "ZNOTHING")
        assert d["state"] == "NEVER_POSTED"
        assert d["age_min"] is None      # nothing to be an age OF
    finally:
        db.close()


def test_the_bar_is_named_by_its_span_so_the_age_stops_looking_wrong(client):
    """20:30 is the bar's OPEN; it closed at 20:45; 61m is measured from
    the close. Every number was right and only one timestamp was shown."""
    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    _post_15m(client, SYM, bars=40, last_close_min_ago=61)
    db = SessionLocal()
    try:
        ny = ny_state(db, SYM)
        o, c = ny["last_closed_bar_ts"], ny["last_closed_bar_close_ts"]
        assert o is not None and c is not None
        assert (c - o) == timedelta(minutes=15)
        # The published age is measured from the CLOSE, and now says so.
        assert ny["last_closed_bar_age_min"] == int(
            (ny["as_of"] - c).total_seconds() // 60)
    finally:
        db.close()


# ── 2. EMA STATUS IS NOT THE EMA VALUE ───────────────────────────────

def test_no_ema200_and_withheld_trend_are_different_states(client):
    """One word, two opposite facts: "no number exists" versus "a real
    number exists and only its LABEL is held back"."""
    from app.database import SessionLocal
    from app.services.trend_context import ema200_context

    _post_15m(client, "ZTHIN", bars=30, last_close_min_ago=1)      # < 200
    # TEN DAYS, NOT THIRTY HOURS, AND THE REASON IS THE POINT OF THIS FILE.
    #
    # `ZOLD` is not a 24/7 symbol, so `_market_age_s` excludes weekend
    # seconds — a Friday bar must not read STALE on Monday morning for
    # hours the market could not have printed in. Thirty wall-hours back
    # from a Sunday lands on SATURDAY, so the entire interval is weekend,
    # the market age is 0.0h, and the bar is correctly NOT stale.
    #
    # The production code was right every time; the test hardcoded a
    # wall-clock offset and assumed the market clock would agree with it,
    # so it failed every weekend and passed every weekday. Ten days
    # cannot be swallowed by one weekend on any day of the week.
    _post_15m(client, "ZOLD", bars=260, last_close_min_ago=60 * 24 * 10)
    db = SessionLocal()
    try:
        thin = ema200_context(db, "ZTHIN", "15m")
        assert thin["label_state"] == "NO_DATA"
        assert thin["ema200"] is None, "NO_DATA must not print a number"

        old = ema200_context(db, "ZOLD", "15m")
        assert old["state"] == "STALE"
        assert old["label_state"] == "WITHHELD"
        assert old["ema200"] is not None, (
            "WITHHELD is the case where the number DOES exist — that is "
            "the whole distinction")
        assert old["label"] == "UNKNOWN"   # append-only: consumers unchanged
        assert old["label_reason"]
    finally:
        db.close()


def test_the_desk_legend_explains_both_causes_not_only_the_first(user_client):
    r = user_client.get("/desk/context")
    assert r.status_code == 200
    body = r.text
    assert "no EMA200" in body and "WITHHELD" in body
    # The old legend explained ONLY the insufficient-bars cause, which is
    # what made the stale case unreadable.
    assert "only the trend LABEL is held back" in body


# ── 3. NEWS IS THREE QUESTIONS ───────────────────────────────────────

def test_news_lens_answers_three_named_questions(client):
    from app.database import SessionLocal
    from app.services.news_lens import news_lens

    db = SessionLocal()
    try:
        lens = news_lens(db, "GOLD")
        assert not lens["fault"], lens["fault"]
        dims = {d["dim"]: d for d in lens["dims"]}
        assert set(dims) == {"calendar_risk", "symbol_news", "event_window"}
        for d in dims.values():
            assert d["question"].endswith("?"), "a dimension without its question"
            assert d["scope"], "a value without a scope is the original bug"
    finally:
        db.close()


def test_the_gate_input_is_unchanged_by_the_renaming(client):
    """A naming layer must not move a threshold. `symbol_news` has to
    carry exactly what the planner's NEWS gate has always gated on."""
    from app.database import SessionLocal
    from app.services.news_lens import news_lens
    from app.services.scanner import build_snapshot

    db = SessionLocal()
    try:
        assert news_lens(db, "GOLD")["symbol_news"] == build_snapshot(db, "GOLD")["news"]
    finally:
        db.close()


def test_an_empty_calendar_is_unknown_on_every_dimension(client, monkeypatch):
    """Freshness Law: no rows proves nothing about the world, so no
    dimension may read LOW off a dead feed."""
    from app.database import SessionLocal
    from app.services import news_lens as nl

    db = SessionLocal()
    try:
        monkeypatch.setattr("app.routers.workspace.news_risk",
                            lambda _db: ("UNKNOWN", None))
        lens = nl.news_lens(db, "GOLD")
        assert lens["calendar_risk"] == "UNKNOWN"
        assert lens["symbol_news"] == "UNKNOWN"
        assert lens["event_window"] == "UNKNOWN"
    finally:
        db.close()


def test_the_desk_prints_each_news_dimension_with_its_question(user_client):
    body = user_client.get("/desk").text
    for dim in ("calendar risk", "symbol news", "event window"):
        assert dim in body, f"{dim} not on the screen"
    assert "three questions, not three opinions" in body
    assert "Does that next HIGH-impact event affect THIS symbol" in body


# ── 4. A BRIEF IS A FROZEN SNAPSHOT ──────────────────────────────────

def test_brief_age_is_computed_server_side_against_the_candle_law(client):
    """Computed in the router, not the template: `generated_at` comes
    back naive and an aware/naive subtraction in Jinja is a 500 — v5.14
    shipped exactly that shape. The threshold is the platform's own
    candle-freshness window, not a new invented number."""
    from app.routers.intel import _brief_age
    from app.services.market_time import TF_MINUTES
    from app.services.scanner import STALE_BARS

    limit = TF_MINUTES["15m"] * STALE_BARS

    class _Naive:
        generated_at = datetime.utcnow() - timedelta(hours=8, minutes=46)

    class _Fresh:
        generated_at = datetime.utcnow() - timedelta(minutes=1)

    old = _brief_age(_Naive())
    assert old["historical"] is True
    assert 520 <= old["age_min"] <= 530
    assert old["limit_min"] == limit

    assert _brief_age(_Fresh())["historical"] is False
    assert _brief_age(None)["age_min"] is None      # renders the absence


# ── THE BRANCHES ARE RENDERED, NOT JUST WRITTEN ──────────────────────
#
# v5.14 shipped a 500 on /chart?symbol=NVDA because a renamed variable
# survived inside a block that only renders for single stocks, and every
# test rendered GOLD. Grepping the template source proves the words were
# typed; only a render proves the branch executes. Both new blocks below
# are conditional, so both get rendered on purpose.

def test_the_feed_diagnosis_box_actually_renders(client, user_client, monkeypatch):
    """A conditional block no test enters is an untested block.

    v5.25.4: this test is about the SYMBOL_ONLY/FEED_WIDE box, but on a
    weekend the diagnosis is honestly MARKET_CLOSED (a different, plainer
    line) and the box is not entered — it failed at Fri 22:37 UTC after
    passing all day. The market clock is pinned open here so the test
    asserts the branch it names, whatever day it runs on."""
    from app.services import feed_diag

    monkeypatch.setattr(feed_diag, "market_status",
                        lambda symbol, now=None: {"open": True, "kind": "24/5",
                                                  "why": "pinned open for this test"})
    _post_15m(client, "ZRENDER", bars=40, last_close_min_ago=600)
    r = user_client.get("/desk?symbol=ZRENDER")
    assert r.status_code == 200, r.text[:400]
    assert "🔌 FEED" in r.text
    assert "feed-diag-v1" in r.text
    assert "peer feeds current" in r.text
    # The span fix renders too. v5.17 moved this phrasing into the
    # shared bar clock so the session panel and every lane say it the
    # same way; the fact it protects — both anchors named, never one
    # bare number — is unchanged.
    assert "since open" in r.text and "since close" in r.text


def test_a_historical_brief_never_wears_a_present_tense_live_chip(client, user_client):
    """The chip said "data LIVE" for the eight hours after writing. LIVE
    was true AT WRITING; the present tense was the lie. Rendered with a
    real stored brief, backdated — the exact 13:00-read-at-21:46 case."""
    from app.database import SessionLocal
    from app.models.trading import MarketBrief

    _post_15m(client, "ZBRIEF", bars=40, last_close_min_ago=1)
    db = SessionLocal()
    try:
        db.add(MarketBrief(
            symbol="ZBRIEF", kind="NEWYORK", session="NEW YORK",
            generated_at=datetime.utcnow() - timedelta(hours=8, minutes=46),
            snapshot_fingerprint="1f9492b9deadbeef", data_state="LIVE",
            ai_model="", prompt_version="brief-v1", narrative_source="TEMPLATE",
            price=64.322, facts={}, scenarios={}, news=[],
            current_scenario="RANGE", narrative="",
            grounding={}, template_narrative="frozen at writing"))
        db.commit()
    finally:
        db.close()

    body = user_client.get("/desk/context?symbol=ZBRIEF").text
    assert "🕰 HISTORICAL BRIEF" in body
    assert "8h 46m" in body
    # LIVE survives, but only ever in the past tense.
    assert "LIVE AT WRITING" in body
    assert "the difference is the market moving" in body


def test_the_brief_facts_carry_the_three_dimensions_by_name(client):
    """The narrator can no longer write "news risk is HIGH" with no
    dimension, because the facts it receives are named."""
    from app.database import SessionLocal
    from app.services.brief import PROMPT_RULES, _news_dimensions

    db = SessionLocal()
    try:
        dims = _news_dimensions(db, "GOLD")
        assert [d["dim"] for d in dims] == ["calendar_risk", "symbol_news",
                                            "event_window"]
        assert all(d.get("question") for d in dims)
    finally:
        db.close()
    assert "NEWS HAS THREE DIMENSIONS" in PROMPT_RULES


# ── the fault was never one asset's ──────────────────────────────────

def test_all_four_fixes_are_asset_independent(client):
    """Shyam asked whether this was SILVER's problem. It was not: every
    fix lives in a code path shared by every tracked asset. Proven by
    running the two per-symbol read models over several unrelated
    symbols and requiring a complete, same-shaped answer for each."""
    from app.database import SessionLocal
    from app.services.feed_diag import feed_diagnosis
    from app.services.news_lens import news_lens

    db = SessionLocal()
    try:
        for sym in ("GOLD", "SILVER", "US100", "EURUSD", SYM):
            d = feed_diagnosis(db, sym)
            assert d["state"] and d["rule"] == "feed-diag-v1"
            lens = news_lens(db, sym)
            assert len(lens["dims"]) == 3, f"{sym} lost a news dimension"
    finally:
        db.close()
