"""v5.25 — THE LEGEND AUDIT: render every documented desk state once.

The desk's "How to read this desk" block documented a vocabulary the
code could almost never produce (v4.36 → v5.17, thirteen versions), and
three more screen-vs-legend disagreements followed in four days. These
tests turn the legend into a rendered spec:

  1. every registered state is REACHABLE — pure read models are called
     with synthetic inputs inside the registry itself; DB-backed ones
     (feed diagnosis, trend context, spread, outlook board) are driven
     through fixtures here;
  2. every registered state RENDERS on /desk/legend through the same
     macros the live desk uses (rendered, not grepped — the v5.14 law);
  3. every ALL-CAPS literal the desk templates branch on is registered
     or explicitly listed as a non-state with its reason;
  4. retired literals (PASSED) appear nowhere under app/ — templates and
     JavaScript included (the v5.20 lesson).

Weekend-safe by construction: fixtures use 24/7 symbols or pass an
explicit `now`, so the market clock never turns a fixture into a
different state on a Saturday.
"""
import re
import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
WED = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc)


def _post_15m(client, symbol, bars, newest_open, base=100.0):
    rows = [{"ts": int((newest_open - timedelta(minutes=15 * (bars - 1 - i))).timestamp()),
             "o": base, "h": base * 1.001, "l": base * 0.999,
             "c": base + (i % 3) * 0.01, "v": 100} for i in range(bars)]
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": rows})
    assert r.status_code == 200, r.text


# ── 1. reachability ──────────────────────────────────────────────────

def test_every_pure_specimen_carries_the_state_it_documents():
    """The registry builds pure specimens by CALLING the read model. If a
    documented state were unreachable, its specimen would carry a
    different state and this would fail — the v4.36 case."""
    from app.services.legend import registry

    groups = {g["key"]: g for g in registry()}
    assert not [g["key"] for g in groups.values() if g["fault"]]

    for st in groups["distance"]["states"]:
        assert st["specimen"]["state"] == st["value"]
    for st in groups["side"]["states"]:
        assert st["specimen"]["side"] == st["value"]
    for st in groups["verdict"]["states"]:
        assert st["specimen"]["verdict"] == st["value"]
    for st in groups["outlook"]["states"]:
        assert st["specimen"]["state"] == st["state"]
        if st["condition"]:
            assert st["specimen"]["condition"] == st["condition"]
    for st in groups["leg"]["states"]:
        assert st["specimen"]["verdict"] == st["value"]
    for st in groups["freshness"]["states"]:
        assert st["specimen"]["state"] == st["value"]
    for st in groups["position"]["states"]:
        sp = st["specimen"]
        if st["value"] == "NONE":
            assert sp is None
        else:
            assert sp["state"] == st["value"].replace(" ×n", "")
    fs = {st["value"]: st["specimen"] for st in groups["fail_soft"]["states"]}
    assert fs["TRADED WITHOUT COUNCIL"]["used"] and fs["TRADED WITHOUT COUNCIL"]["label"]
    assert not fs["(not used)"]["used"]
    bc = {st["value"]: st["specimen"] for st in groups["bar_clock"]["states"]}
    assert bc["fresh"]["fresh"] is True and bc["stale"]["fresh"] is False
    assert bc["no bar"]["phrase"] == "no bar"
    br = {st["value"]: st["specimen"]["age"] for st in groups["brief"]["states"]}
    assert br["LIVE"]["historical"] is False and br["HISTORICAL"]["historical"] is True
    mk = {st["value"]: st["specimen"] for st in groups["market"]["states"]}
    assert mk["CLOSED"]["open"] is False and mk["OPEN · 24/7"]["open"] is True


def test_the_inflated_rr_warning_is_reachable():
    """The legend says a big R:R from a distant entry is flagged as
    inflated. Prove the sentence exists on the WATCH ONLY specimen."""
    from app.services.legend import registry

    g = {g["key"]: g for g in registry()}["verdict"]
    watch = next(s for s in g["states"] if s["value"].startswith("WATCH ONLY"))
    assert any("INFLATED BY DISTANCE" in w for w in watch["specimen"]["warnings"])


def test_lane_reason_vocabulary_matches_the_code():
    """Every reason literal a lane can WAIT on, in both engines, is
    documented — and nothing documented is a reason no engine emits."""
    from pathlib import Path

    from app.services.legend import LANE_REASONS

    src = Path("app/services")
    text = (src / "desk.py").read_text() + (src / "autonomous.py").read_text()
    from app.services.structure import REASON_MIXED, REASON_UNKNOWN

    emitted = set(re.findall(r'reasons\.append\("([A-Z_]+)"\)', text))
    emitted |= set(re.findall(r'"WAIT", "reasons": \["([A-Z_]+)"', text))
    # v5.32 — the box window routes structure reasons through
    # structure.reason_for, so its two codes are read from the module.
    emitted |= {REASON_MIXED, REASON_UNKNOWN}
    assert emitted == set(LANE_REASONS), (emitted ^ set(LANE_REASONS))


def test_mgmt_vocabularies_match_the_code():
    from app.services.legend import registry
    from app.services.mgmt import MGMT_ACTIONS, NY_STATES, POSITION_STATES

    g = {g["key"]: g for g in registry()}
    assert [s["value"] for s in g["ny"]["states"]] == list(NY_STATES)
    assert [s["value"] for s in g["position_lifecycle"]["states"]] == list(POSITION_STATES)
    assert [s["value"] for s in g["action"]["states"]] == list(MGMT_ACTIONS)


def test_feed_states_are_reachable_through_fixtures(client, monkeypatch):
    """The DB-backed vocabulary, driven to each state with an explicit
    `now` so the weekend never decides the result."""
    from app.database import SessionLocal
    from app.services import feed_diag
    from app.services.feed_diag import feed_diagnosis
    from app.services.legend import registry

    documented = {s["value"] for s in
                  {g["key"]: g for g in registry()}["feed"]["states"]}
    now = WED
    # a cohort of current 24/7 peers
    for i in range(4):
        _post_15m(client, f"LGPEER{i}USD", 40, now - timedelta(minutes=17))
    _post_15m(client, "LGLIVEUSD", 40, now - timedelta(minutes=17))
    _post_15m(client, "LGALONEUSD", 40, now - timedelta(hours=6))
    _post_15m(client, "LGGOLD", 40, now - timedelta(hours=6))      # not 24/7
    db = SessionLocal()
    try:
        seen = {
            feed_diagnosis(db, "LGLIVEUSD", now=now)["state"],
            feed_diagnosis(db, "LGALONEUSD", now=now)["state"],
            feed_diagnosis(db, "LGNEVERUSD", now=now)["state"],
            # a Saturday for a 24/5 symbol
            feed_diagnosis(db, "LGGOLD", now=datetime(2026, 9, 5, 12, tzinfo=timezone.utc))["state"],
        }
        # FEED_WIDE: every peer behind together. The cohort is the whole
        # candle table, which in a full run holds every other test's
        # current symbols, and the ingest rightly refuses future-dated
        # bars — so the cohort READ is controlled here (as it is for
        # FAULT below) and the decision logic runs for real.
        behind = now - timedelta(hours=6)
        monkeypatch.setattr(feed_diag, "_coverage", lambda db, tf: {
            "LGWIDEALONEUSD": behind, "LGWIDE0USD": behind, "LGWIDE1USD": behind,
            "LGWIDE2USD": behind, "LGWIDE3USD": behind})
        seen.add(feed_diagnosis(db, "LGWIDEALONEUSD", now=now)["state"])
        # CANNOT_SEPARATE: too few comparable peers, same controlled read
        monkeypatch.setattr(feed_diag, "_coverage", lambda db, tf: {
            "LGCSUSD": behind, "LGCS1USD": now - timedelta(minutes=17)})
        seen.add(feed_diagnosis(db, "LGCSUSD", now=now)["state"])
        # FAULT: the coverage read itself dies
        monkeypatch.setattr(feed_diag, "_coverage",
                            lambda db, tf: (_ for _ in ()).throw(RuntimeError("boom")))
        seen.add(feed_diagnosis(db, "LGALONEUSD", now=now)["state"])
    finally:
        db.close()
    assert seen == documented, (seen ^ documented)


def test_trend_label_states_are_reachable_through_fixtures(client):
    from app.database import SessionLocal
    from app.services.legend import registry
    from app.services.trend_context import ema200_context

    documented = {s["value"] for s in
                  {g["key"]: g for g in registry()}["trend"]["states"]}
    now = datetime.now(timezone.utc)
    _post_15m(client, "LGTHINUSD", 30, now - timedelta(minutes=17))
    _post_15m(client, "LGOLDUSD", 260, now - timedelta(days=3))
    _post_15m(client, "LGTRENDUSD", 260, now - timedelta(minutes=17))
    db = SessionLocal()
    try:
        seen = {ema200_context(db, s, "15m")["label_state"]
                for s in ("LGTHINUSD", "LGOLDUSD", "LGTRENDUSD")}
    finally:
        db.close()
    assert seen == documented, (seen ^ documented)


def test_spread_states_are_reachable_through_fixtures(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.services.collector import current_spread
    from app.services.legend import registry

    documented = {s["value"] for s in
                  {g["key"]: g for g in registry()}["spread"]["states"]}
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        db.add(MarketBias(symbol="LGSPLIVE", trend="neutral", spread=0.2,
                          spread_points=20, spread_source="test",
                          spread_at=now - timedelta(minutes=1)))
        db.add(MarketBias(symbol="LGSPSTALE", trend="neutral", spread=0.2,
                          spread_points=20, spread_source="test",
                          spread_at=now - timedelta(hours=2)))
        db.commit()
        seen = {current_spread(db, s)["state"]
                for s in ("LGSPLIVE", "LGSPSTALE", "LGSPNONE")}
    finally:
        db.close()
    assert seen == documented, (seen ^ documented)


# ── 2. render ────────────────────────────────────────────────────────

def test_every_registered_state_renders_on_the_legend_page(user_client):
    """Rendered, not grepped: the page is built through the same macros
    the live desk uses, and every registered state must be on it."""
    from app.services.legend import registry

    r = user_client.get("/desk/legend")
    assert r.status_code == 200, r.text[:300]
    body = r.text
    assert "LEGEND AUDIT PASS" in body
    rendered = set(re.findall(r'data-legend-state="([^"]+)"', body))
    for g in registry():
        for st in g["states"]:
            assert st["value"] in rendered, (g["key"], st["value"])
    # the chips themselves, not only the row labels
    for token in ("🔌 FEED SYMBOL_ONLY", "🔌 FEED FEED_WIDE", "FEED MARKET_CLOSED",
                  "no EMA200", "WITHHELD", "outlook ACTIVE · levels INTACT",
                  "LEG TRIGGERED", "outlook EXPIRED — GAP", "outlook ABSENT",
                  "outlook MISMATCH", "· limit AWAITING", "· limit THROUGH",
                  "WHY: PLAUSIBLE", "WHY: CONDITIONS NOT MET", "INFLATED BY DISTANCE",
                  "blocked by: STRUCTURE_MIXED", "⛔ DECISION BLOCKED",
                  "STOP_THROUGH", "TRADED WITHOUT COUNCIL", "🕰 HISTORICAL BRIEF",
                  "POSITION OPEN — SIDE UNKNOWN", "ENTRY CLOSED",
                  "NOT TRIGGERED", "21m since open · 6m since close"):
        assert token in body, token


def test_the_desk_links_to_the_legend_and_still_renders(user_client):
    r = user_client.get("/desk")
    assert r.status_code == 200
    assert "/desk/legend" in r.text
    assert "AT ZONE" in r.text and "APPROACHING" in r.text     # the prose legend stays


# ── 3. completeness ──────────────────────────────────────────────────

def test_every_literal_the_desk_compares_against_is_documented():
    from app.services.legend import audit

    a = audit()
    assert a["unregistered"] == [], a["unregistered"]
    assert a["chart_distance_ok"], a["chart_distance"]
    assert a["ok"]


def test_non_states_are_listed_with_a_reason_and_are_actually_present():
    """The allow-list must not rot: every entry carries a reason, and an
    entry the templates no longer carry is stale and must go."""
    from app.services.legend import NOT_STATES, template_literals

    compared = set().union(*template_literals().values())
    for word, why in NOT_STATES.items():
        assert why.strip(), word
        assert word in compared, f"{word} is no longer in the desk templates — drop it"


# ── 4. retired ───────────────────────────────────────────────────────

def test_retired_literals_appear_nowhere_under_app():
    from app.services.legend import audit

    assert audit()["retired_hits"] == []
