"""v4.65 — Adaptive Decision card (approved spec), display-only.

Proofs:
- cell logic mirrors the bot's conditional_profile: n<20 is UNKNOWN
  always; hierarchical backoff drops dims in the fixed order and names
  what it dropped; Shyam's GOLD example answers per-cell, not pooled;
- the SHADOW decision maps deterministically (ALLOW/CAUTION/WAIT/BLOCK)
  and setup-not-ready always WAITs;
- the card renders on /chart labelled SHADOW, with UNKNOWN rendered as
  UNKNOWN with its n — never coloured as a verdict;
- the radar separates dead feeds (NO DATA / 11d+ stale) into their own
  strip and carries the shadow chip per living row.
"""
from datetime import timedelta

from app.models.user import utcnow


def _obs(symbol="ADPT", side="BUY", bias="bullish", session="NEW YORK",
         dist=0.4, news="low", r=1.0, minutes=[0]):
    from app.models.trading import LaneObservation

    minutes[0] += 15
    return LaneObservation(
        symbol=symbol, engine="auto-v1", tf="15m", lookback=81,
        bar_ts=utcnow() - timedelta(minutes=minutes[0]), created_at=utcnow(),
        decision=side, bias=bias, session=session, news=news,
        entry=100.0, sl=90.0, tp1=115.0, last_close=100 + dist * 10,
        atr=10.0, entry_dist_atr=dist,
        outcome="TP1" if r > 0 else "SL", outcome_r=r, evaluated_at=utcnow())


def test_shyams_gold_example_cells_beat_the_pooled_label(client):
    from app.services.adaptive_profile import (cell_stats, context_of,
                                               profile_verdict)

    good = [_obs(r=0.8) for _ in range(25)]           # NY aligned near, +
    bad = [_obs(side="SELL", bias="bullish", session="ASIA", dist=4.0,
                r=-1.0) for _ in range(30)]           # counter-trend far, −
    rows = good + bad
    assert cell_stats(rows)["expectancy_r"] < 0       # pooled says "bad"
    ctx_good = context_of({"decision": "BUY", "bias": "bullish",
                           "session": "NEW YORK", "entry_dist_atr": 0.4,
                           "news": "low"})
    v = profile_verdict(rows, ctx_good)
    assert v["cell"] == "POSITIVE CELL" and v["n"] == 25
    assert "session=NEW YORK" in v["condition"]
    ctx_bad = context_of({"decision": "SELL", "bias": "bullish",
                          "session": "ASIA", "entry_dist_atr": 4.0,
                          "news": "low"})
    v2 = profile_verdict(rows, ctx_bad)
    assert v2["cell"] == "NEGATIVE CELL"


def test_floor_and_backoff_are_honest(client):
    from app.services.adaptive_profile import context_of, profile_verdict

    rows = [_obs(r=1.0) for _ in range(21)]
    # news dim mismatches (rows are low, ctx high) → backoff must DROP
    # news, name it, and still answer from the remaining dims
    ctx = context_of({"decision": "BUY", "bias": "bullish",
                      "session": "NEW YORK", "entry_dist_atr": 0.4,
                      "news": "high"})
    v = profile_verdict(rows, ctx)
    assert v["cell"] == "POSITIVE CELL" and "news" in v["dropped"]
    # under the floor everywhere → UNKNOWN, never pretended
    v2 = profile_verdict(rows[:5], ctx)
    assert v2["cell"] == "UNKNOWN" and v2["confidence"] == "UNKNOWN"


def test_shadow_decision_mapping(client):
    from app.services.adaptive_profile import adaptive_decision

    pos_big = {"cell": "POSITIVE CELL", "expectancy_r": 0.5, "n": 60}
    neg_big = {"cell": "NEGATIVE CELL", "expectancy_r": -0.4, "n": 60}
    neg_thin = {"cell": "NEGATIVE CELL", "expectancy_r": -0.4, "n": 25}
    unk = {"cell": "UNKNOWN", "expectancy_r": None, "n": 3}
    assert adaptive_decision(pos_big, True)["state"] == "ALLOW"
    assert adaptive_decision(neg_big, True)["state"] == "BLOCK"
    assert adaptive_decision(neg_thin, True)["state"] == "CAUTION"
    assert adaptive_decision(unk, True)["state"] == "WAIT"
    assert adaptive_decision(pos_big, False)["state"] == "WAIT"  # no setup


def test_chart_renders_the_card_shadow_labelled(client, user_client):
    import time
    H = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    bars = [{"ts": end - (41 - i) * 900, "o": 100, "h": 101, "l": 99,
             "c": 100, "v": 5} for i in range(40)]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "ADPTCH", "tf": "15m",
                             "candles": bars}).status_code == 200
    page = user_client.get("/chart?symbol=ADPTCH").text
    assert "Adaptive decision" in page
    assert "SHADOW — explains, gates nothing" in page
    assert "overall asset profile" in page
    assert "news regime" in page
    assert "UNKNOWN" in page                       # honest empty cells


def test_radar_separates_dead_feeds_and_carries_the_chip(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle, MarketBias

    db = SessionLocal()
    try:
        db.query(MarketBias).filter(
            MarketBias.symbol.in_(("RDLIVE", "RDDEAD"))).delete(
            synchronize_session=False)
        db.add(MarketBias(symbol="RDLIVE", trend="bullish",
                          updated_at=utcnow()))
        db.add(MarketBias(symbol="RDDEAD", trend="bullish",
                          updated_at=utcnow() - timedelta(days=14)))
        now = utcnow()
        for i in range(30):
            db.add(Candle(symbol="RDLIVE", tf="15m",
                          ts=now - timedelta(minutes=15 * (31 - i)),
                          open=100, high=101, low=99, close=100))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/radar").text
    assert "dead feeds" in page and "RDDEAD" in page
    assert "limbo is not a state" in page
    assert "Cell" in page                          # v4.70: a cell, not a verdict
    assert "gates nothing" in page
    # ALLOW/BLOCK are ENTRY verdicts and need a setup; a radar row has
    # none. Assert the DATA CONTRACT rather than scraping markup (the
    # Zone column legitimately prints WAIT): the radar carries a cell
    # and no entry decision at all.
    from app.database import SessionLocal
    from app.routers.workspace import radar_rows

    db2 = SessionLocal()
    try:
        rr = radar_rows(db2, ["RDLIVE"])
    finally:
        db2.close()
    assert rr and "adaptive" in rr[0]
    assert "decision" not in rr[0]["adaptive"], \
        "the radar must not carry an entry verdict — it has no setup"
    assert rr[0]["adaptive"]["verdict"]["cell"] in (
        "POSITIVE CELL", "NEGATIVE CELL", "UNKNOWN")
    # and the two streams are explained ON the page, not in a tooltip
    assert "Two independent sources per row" in page
    assert "the brain stopped speaking about that symbol, the market did not" in page


def test_mfe_mae_report_counts_the_two_management_populations(client):
    """v4.66 §11 seed — counts only: SL rows that reached >=1R MFE first
    (a breakeven rule's rows) and TP1 rows that survived <=-0.5R MAE (a
    tighter stop's victims). No counterfactual expectancy anywhere."""
    from datetime import timedelta
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.evidence_integrity import mfe_mae_report

    db = SessionLocal()
    try:
        db.query(LaneObservation).filter_by(lookback=82).delete()
        now = utcnow()

        def row(outcome, r, mae, mfe, i=[0]):
            i[0] += 15
            return LaneObservation(
                symbol="MGMTEV", engine="auto-v1", tf="15m", lookback=82,
                bar_ts=now - timedelta(minutes=i[0]), created_at=now,
                decision="BUY", bias="bullish", entry=100.0, sl=90.0,
                tp1=115.0, last_close=101.0, atr=10.0, entry_dist_atr=0.1,
                outcome=outcome, outcome_r=r, mae_r=mae, mfe_r=mfe,
                evaluated_at=now)
        db.add(row("SL", -1.0, -1.0, 1.4))      # died with profit on table
        db.add(row("SL", -1.0, -1.0, 0.3))      # died without
        db.add(row("TP1", 1.5, -0.8, 1.5))      # survived deep drawdown
        db.add(row("TP1", 1.5, -0.1, 1.5))      # comfortable winner
        db.commit()
        out = mfe_mae_report(db)
    finally:
        db.close()
    assert "fault" not in out
    assert out["died_with_profit"] >= 1
    assert out["survived_drawdown"] >= 1
    assert "harness" in out["note"].lower()     # no casual expectancy
    assert out["by_outcome"]["SL"]["avg_mfe_r"] is not None


def test_chart_shows_management_journal_and_desk_shows_seed(client, user_client):
    from datetime import timedelta as _td
    from app.database import SessionLocal
    from app.models.trading import Candle, DeskMessage

    db = SessionLocal()
    try:
        now = utcnow()
        for i in range(20):
            db.add(Candle(symbol="MGJRN", tf="15m",
                          ts=now - _td(minutes=15 * (21 - i)),
                          open=10, high=10.1, low=9.9, close=10))
        db.add(DeskMessage(ticket="777", symbol="MGJRN", origin="V7",
                           state="IN_PROFIT", action="PROTECT",
                           why=["price 1R beyond entry"],
                           invalidation={"hard": 9.5},
                           changed={"sl_suggestion": "9.5 -> 9.9"},
                           valid_until=now + _td(minutes=30)))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/chart?symbol=MGJRN").text
    assert "Management journal" in page
    assert "SUGGESTIONS — no path to MT5, ever" in page
    assert "PROTECT" in page and "sl_suggestion" in page
    # v5.11: the MAE/MFE seed moved to the Evidence Lab with the rest of
    # the research. Same numbers, same floors — a different page.
    desk = user_client.get("/evidence").text
    assert "Management evidence seed" in desk
    assert "died with profit on the table" in desk
    assert "a harness question" in desk or "harness" in desk


def test_unknown_side_is_unknown_alignment_never_against_bias(client):
    """v4.67 — caught on the live USDJPY card, which reported a cell
    keyed `aligned=AGAINST-BIAS` for a context whose side was never
    known: "not BUY" is not the same claim as "SELL"."""
    from app.services.adaptive_profile import context_of
    from app.services.desk import _alignment

    for side in (None, "", "UNKNOWN", "WAIT"):
        assert _alignment(side, "bullish") == "UNKNOWN"
    assert _alignment("BUY", "bullish") == "WITH-TREND"
    assert _alignment("SELL", "bullish") == "AGAINST-BIAS"
    # and the live context inherits the honesty
    ctx = context_of({"decision": None, "bias": "bullish"})
    assert ctx["side"] == "UNKNOWN" and ctx["aligned"] == "UNKNOWN"


def test_entry_verdict_is_not_applicable_while_a_position_is_open(client):
    """v4.67 — the card rendered a green ALLOW directly above its own
    sentence 'entry conditions no longer do [apply]'. ALLOW/CAUTION/
    BLOCK are ENTRY verdicts; an open position closes that question."""
    from app.services.adaptive_profile import adaptive_decision

    pos = {"cell": "POSITIVE CELL", "expectancy_r": 0.3, "n": 68}
    d = adaptive_decision(pos, True, position_open=True)
    assert d["state"] == "N/A"
    assert "entry question is closed" in d["why"]
    # unchanged when no position exists
    assert adaptive_decision(pos, True)["state"] == "ALLOW"


def test_tp1_latches_and_the_journal_stops_flapping(client):
    """v4.67 — 'TP1 has traded' is a claim about HISTORY. Testing the
    CURRENT price made the state oscillate TP1 → IN_PROFIT → TP1 every
    time price crossed back, re-announcing one event ten times (live
    USDJPY #1852904759). Once latched, it stays latched."""
    from datetime import timedelta as _td
    from app.database import SessionLocal
    from app.models.trading import Candle, Trade
    from app.models.user import User
    from app.services.mgmt import assess_position

    db = SessionLocal()
    try:
        now = utcnow()
        opened = now - _td(hours=3)
        uid = db.query(User).first().id
        # bars: price runs THROUGH tp1 (110), then falls back below it
        for i in range(12):
            px = 100.0 + (10.0 if i == 4 else 0.0)     # one bar tags 110
            db.add(Candle(symbol="LATCH", tf="15m",
                          ts=opened + _td(minutes=15 * i),
                          open=px, high=px + 0.5, low=px - 0.5, close=px))
        t = Trade(user_id=uid, symbol="LATCH", direction="BUY",
                  status="open", ticket="LATCH1", entry_price=100.0,
                  sl=95.0, tp=110.0, open_time=opened)
        db.add(t)
        db.commit()
        msg = assess_position(db, t, now=now)
        # leave no open position behind: the journal emitter walks EVERY
        # open trade, so a test fixture left open silently changes another
        # test's message count.
        db.delete(t)
        db.query(Candle).filter_by(symbol="LATCH").delete()
        db.commit()
    finally:
        db.close()
    # price is back at 100 — pre-v4.67 this returned ENTRY/IN_PROFIT and
    # would flip back to TP1 on the next cross. The LATCH claim is that
    # the state can never regress to a pre-TP1 state; since v4.87 a
    # proven runner (TP1 + >=2R) classifies onward into the TREND_*
    # family, which is still post-TP1 — the latch holds either way.
    assert msg["state"] in ("TP1", "TREND_CONTINUING", "TREND_WEAKENING",
                            "TREND_REVERSAL")
    assert msg["state"] not in ("ENTRY", "IN_PROFIT")
    # the LATCHED wording belongs to the static TP1 card; a runner's why
    # carries the fixed runner explanation instead — either proves the
    # latch held (nothing regressed to a pre-TP1 state).
    joined = " ".join(msg["why"])
    assert "LATCHED" in joined or msg["state"].startswith("TREND_")
    assert msg["levels"].get("price") is not None     # delta is computable


def _eth_case(db, retrace_to=2470.0):
    """Shyam's ETH shape: entry, a big excursion THROUGH TP1, then a
    retracement back below it while the position stays open."""
    from datetime import timedelta as _td
    from app.models.trading import Candle, Trade
    from app.models.user import User

    uid = db.query(User).first().id
    now = utcnow()
    opened = now - _td(hours=6)
    entry, sl, tp1 = 2428.37, 2417.63, 2505.40
    prices = [2430.0, 2460.0, 2510.0, 2495.0, retrace_to]   # bar 2 tags TP1
    for i, px in enumerate(prices):
        db.add(Candle(symbol="ETHCASE", tf="15m",
                      ts=opened + _td(minutes=15 * i),
                      open=px, high=px + 1.0, low=px - 1.0, close=px))
    t = Trade(user_id=uid, symbol="ETHCASE", direction="BUY", status="open",
              ticket="ETH1", entry_price=entry, sl=sl, tp=tp1,
              open_time=opened)
    db.add(t)
    db.commit()
    return t, now


def test_eth_case_tp1_persists_and_next_is_never_an_achieved_level(client):
    """v4.68 §1/§6 — TP1 traded, then price retraced below it. TP1 must
    stay ACHIEVED and must never be advertised as the NEXT target."""
    from app.database import SessionLocal
    from app.models.trading import Candle, Trade
    from app.models.user import User
    from app.services.mgmt import assess_position, position_events

    db = SessionLocal()
    try:
        t, now = _eth_case(db)
        msg = assess_position(db, t, now=now)
        ev = position_events(db, t, "BUY", t.entry_price, t.sl, t.tp, None,
                             now, 2470.0)
        db.delete(t)
        db.query(Candle).filter_by(symbol="ETHCASE").delete()
        db.commit()
    finally:
        db.close()
    assert ev["TP1_REACHED"] is not None          # persistent, not live
    assert "TP1" in ev["achieved"]
    assert msg["state"] == "TP1"                  # survives the retrace
    nxt = msg.get("next_level") or {}
    assert nxt.get("label") != "TP1", "an achieved level is never NEXT"


def test_lifecycle_never_regresses_to_entry_after_profit(client):
    """v4.68 §3 — IN_PROFIT → ENTRY → IN_PROFIT is invalid for one
    continuously open position. The stage reads the best excursion since
    open (a persistent fact), so it cannot walk backwards."""
    from app.database import SessionLocal
    from app.models.trading import Candle, Trade
    from app.models.user import User
    from app.services.mgmt import assess_position

    db = SessionLocal()
    try:
        # excursion to +0.9R (never reaches TP1), then back to entry
        t, now = _eth_case(db, retrace_to=2428.5)
        db.query(Candle).filter_by(symbol="ETHCASE").delete()
        from datetime import timedelta as _td
        opened = t.open_time
        for i, px in enumerate([2430.0, 2436.0, 2428.5]):   # +0.9R then flat
            db.add(Candle(symbol="ETHCASE", tf="15m",
                          ts=opened + _td(minutes=15 * i),
                          open=px, high=px + 0.2, low=px - 0.2, close=px))
        db.commit()
        msg = assess_position(db, t, now=now)
        db.delete(t)
        db.query(Candle).filter_by(symbol="ETHCASE").delete()
        db.commit()
    finally:
        db.close()
    assert msg["state"] == "IN_PROFIT"    # not ENTRY: it HAS been in profit
    assert any("best excursion" in w for w in msg["why"])


def test_shadow_action_is_concrete_and_never_widens_risk(client):
    """v4.68 §4/§5 — PROTECT must carry the hypothetical it means, and
    the never-widen law is checked before the candidate is even shown."""
    from app.services.mgmt import shadow_sl_candidate

    ev = {"BREAKEVEN_ELIGIBLE": utcnow(), "max_r": 1.2}
    sh = shadow_sl_candidate("BUY", 2428.37, 2417.63, ev)
    assert sh["rule"] == "BREAKEVEN_AFTER_1R"
    assert sh["old_sl"] == 2417.63 and sh["candidate_sl"] == 2428.37
    assert sh["candidate_sl"] > sh["old_sl"]          # tightened, never wider
    assert "NOT SENT TO BROKER" in sh["status"]
    # a stop already at/beyond breakeven produces no candidate
    assert shadow_sl_candidate("BUY", 2428.37, 2430.0, ev) is None
    # and no eligibility, no candidate
    assert shadow_sl_candidate("BUY", 2428.37, 2417.63,
                               {"BREAKEVEN_ELIGIBLE": None}) is None


def test_absent_outlook_card_names_the_command_that_fills_it(client, user_client):
    from datetime import timedelta as _td
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        now = utcnow()
        for i in range(20):
            db.add(Candle(symbol="OLCMD", tf="15m",
                          ts=now - _td(minutes=15 * (21 - i)),
                          open=10, high=10.1, low=9.9, close=10))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/desk/context?symbol=OLCMD").text
    assert "post_outlook --symbol OLCMD --horizon weekly" in page
    assert "post_outlook --symbol OLCMD --horizon monthly" in page
