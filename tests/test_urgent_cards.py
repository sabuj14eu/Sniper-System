"""v4.77 — the URGENT VIEW: one BUY card, one SELL card, always on top
of /chart, always derived fresh.

Shyam's ask, verbatim: "when have time then all study and when need
urgent then i will see this 2 card but this 2 card always fresh so no
make confuse." Proofs:
- both cards ALWAYS exist — they change state, they never disappear;
- VALID NOW carries the engine's own levels big; FORMING carries them
  with the remaining conditions; BECOMES VALID IF carries the measured
  path and NO levels (levels only from the engine, never invented);
- a bias conflict is named on the blocked side in plain words;
- an open position closes the entry question on BOTH cards;
- stale data makes the card refuse, never guess.
"""
from app.services.market_map import side_cards


def _bot(**kw):
    base = {"bias": "bullish", "structure": "MIXED", "news": "LOW",
            "candidate": {}, "confirmation": {}, "freshness": {},
            "blocked": False, "stage": "NO SETUP"}
    base.update(kw)
    return base


def test_both_cards_always_exist_and_carry_the_measured_path():
    cards = side_cards(None, "GOLD", _bot(), {"scenarios": []})
    assert set(cards) == {"BUY", "SELL"}
    assert cards["BUY"]["state"] == "BECOMES VALID IF"
    assert cards["SELL"]["state"] == "BECOMES VALID IF"
    # the SELL side names the bias conflict in plain words
    sell_bias = next(c for c in cards["SELL"]["conditions"]
                     if "bias" in c["text"])
    assert not sell_bias["met"] and "CONFLICT" in sell_bias["text"]
    # the BUY side's bias condition is met (bias bullish)
    buy_bias = next(c for c in cards["BUY"]["conditions"] if "bias" in c["text"])
    assert buy_bias["met"]
    # no invented levels anywhere on a path card
    assert "levels" not in cards["BUY"] and "levels" not in cards["SELL"]
    assert "never invented" in cards["BUY"]["then"]


def test_candidate_states_valid_now_and_forming():
    cand = {"decision": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 102.0}
    bot = _bot(candidate=cand, structure="HH/HL",
               confirmation={"status": "CONFIRMED", "text": "at the zone"})
    cards = side_cards(None, "GOLD", bot, {"scenarios": []})
    assert cards["BUY"]["state"] == "VALID NOW"
    assert cards["BUY"]["levels"]["entry"] == 100.0
    assert cards["SELL"]["state"] == "BECOMES VALID IF"

    bot = _bot(candidate=cand, structure="HH/HL",
               confirmation={"status": "WAITING", "text": "return to entry"})
    cards = side_cards(None, "GOLD", bot, {"scenarios": []})
    assert cards["BUY"]["state"] == "FORMING"
    assert any(not c["met"] for c in cards["BUY"]["conditions"])


def test_position_open_and_stale_close_or_refuse_both_cards():
    # v5.19 REVISION. This used to assert BOTH cards == "POSITION OPEN"
    # for a bot that said only stage="ACTIVE" — a boolean with no side.
    # That assertion WAS the bug Shyam found on the GOLD page (one real
    # SELL, two open cards). The protection this test exists for — a
    # position closes the entry question on both sides — still holds:
    # a side-blind caller now gets SIDE UNKNOWN on both, named, never a
    # guessed side; a sided caller opens exactly one card.
    from app.services.position_state import position_state

    cards = side_cards(None, "GOLD", _bot(stage="ACTIVE"), {"scenarios": []})
    assert cards["BUY"]["state"] == cards["SELL"]["state"] == "POSITION OPEN — SIDE UNKNOWN"
    sided = _bot(stage="ACTIVE")
    sided["position_state"] = position_state([{"position": {"side": "SELL"}}])
    cards = side_cards(None, "GOLD", sided, {"scenarios": []})
    assert cards["SELL"]["state"] == "POSITION OPEN"
    assert cards["BUY"]["state"] == "ENTRY CLOSED"      # never POSITION OPEN
    cards = side_cards(None, "GOLD",
                       _bot(freshness={"candles": "STALE"}), {"scenarios": []})
    assert cards["BUY"]["state"] == cards["SELL"]["state"] == "DATA STALE"
    assert "refuses" in cards["BUY"]["note"]
    # plan staleness alone does NOT trip the cards (v4.74 law)
    cards = side_cards(None, "GOLD",
                       _bot(freshness={"plan": "STALE", "candles": "LIVE"}),
                       {"scenarios": []})
    assert cards["BUY"]["state"] == "BECOMES VALID IF"


def test_event_scenario_rides_onto_the_matching_card():
    scen = {"scenarios": [{"side": "SELL", "source": "event playbook",
                           "condition": "retest of 99 fails on a closed "
                                        "15m candle → continuation"}]}
    cards = side_cards(None, "GOLD", _bot(), scen)
    assert any("retest of 99" in c["text"]
               for c in cards["SELL"]["conditions"])
    assert not any("retest of 99" in c["text"]
                   for c in cards["BUY"]["conditions"])


def test_chart_page_renders_the_two_cards(user_client):
    r = user_client.get("/chart?symbol=GOLD")
    assert r.status_code == 200
    assert "never a stored opinion" in r.text
    for state_word in ("BUY", "SELL"):
        assert state_word in r.text


def test_v480_stale_bias_is_a_named_condition_not_a_blanket_refusal():
    """US100 live page: cards said DATA STALE while candles were LIVE —
    the 7-day-silent bias tripped the blanket check and named nothing."""
    bot = _bot(bias="UNKNOWN",
               freshness={"candles": "LIVE", "bias": "STALE", "news": "LIVE"})
    cards = side_cards(None, "US100", bot, {"scenarios": []})
    # candles live -> the card does NOT refuse
    assert cards["BUY"]["state"] == "BECOMES VALID IF"
    cond = next(c for c in cards["BUY"]["conditions"] if "bias" in c["text"])
    assert not cond["met"]
    assert "brain silent" in cond["text"]
    # candles stale -> full refusal, and the note names the feed
    bot = _bot(freshness={"candles": "STALE"})
    cards = side_cards(None, "US100", bot, {"scenarios": []})
    assert cards["BUY"]["state"] == "DATA STALE"
    assert "candles STALE" in cards["BUY"]["note"]


def test_v480_ny_next_names_every_exit():
    from app.services.mgmt import _ny_next

    nxt = _ny_next("WATCH", 4601.15, 4580.50, 1, "GOLD")
    assert len(nxt) == 3
    assert any("above 4601.15" in b["if"] for b in nxt)
    assert any("below 4580.50" in b["if"] for b in nxt)
    assert any("range continues" in b["then"] for b in nxt)
    nxt = _ny_next("BREAKOUT_CONFIRMED", 4601.15, 4580.50, -1, "GOLD")
    assert any("RETEST" in b["then"] for b in nxt)
    assert any("REVERSAL" in b["then"] for b in nxt)
    # a down-break's edge is the LOW
    assert any("4580.50" in b["if"] and "0.5 ATR" in b["if"] for b in nxt)
    # no state without a range invents branches
    assert _ny_next("WATCH", None, None, 1, "GOLD") == []


def test_v481_every_ny_state_carries_a_plain_meaning(client, user_client):
    from app.services.mgmt import NY_MEANING, _ny_next, ny_state
    from app.database import SessionLocal

    # every state the machine can enter has a taught meaning
    states = ("WATCH", "BREAKOUT_DEVELOPING", "BREAKOUT_CONFIRMED", "RETEST",
              "CONTINUATION", "FAILED_BREAKOUT", "REVERSAL",
              "HIGH_NEWS_RISK", "WAIT", "NO_TRADE")
    for st in states:
        assert st in NY_MEANING and len(NY_MEANING[st]) > 40
    # RETEST answers Shyam's exact question: what does the touch MEAN
    assert "exam" in NY_MEANING["RETEST"] and "trap" in NY_MEANING["RETEST"]
    # the live read model attaches it
    db = SessionLocal()
    try:
        res = ny_state(db, "GOLD")
        assert res.get("meaning") == NY_MEANING.get(res["state"])
    finally:
        db.close()
    # and both pages render the quarter-hour reload
    for path in ("/chart?symbol=GOLD", "/desk?symbol=GOLD"):
        page = user_client.get(path).text
        assert "nextQuarter" in page


def test_v496_position_open_card_carries_fresh_brain_plan_as_context(client):
    """Shyam on the live BTC page: 'sell active … this card not shown.'
    Entry stays closed over a position — but a fresh approved brain plan
    on that side is a fact worth one labelled CONTEXT line."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    try:
        db.query(Signal).filter_by(signal_id="UC-SELL-1").delete()
        db.add(Signal(signal_id="UC-SELL-1", system="v18", symbol="BTC",
                      direction="SELL", status="approved",
                      entry=78308.0, sl=78453.4, tp1=78184.7))
        db.commit()
        # v5.19 — the position now carries its side; a SELL position
        # with a fresh SELL brain plan is the case v4.96 described.
        from app.services.position_state import position_state

        sided = _bot(stage="ACTIVE")
        sided["position_state"] = position_state([{"position": {"side": "SELL"}}])
        cards = side_cards(db, "BTC", sided, {"scenarios": []})
        assert cards["SELL"]["state"] == "POSITION OPEN"
        assert "APPROVED SELL plan" in cards["SELL"].get("brain_plan", "")
        assert "context, not an entry" in cards["SELL"]["brain_plan"]
        # the BUY side has no fresh BUY plan -> no invented note
        assert "brain_plan" not in cards["BUY"]
    finally:
        db.query(Signal).filter_by(signal_id="UC-SELL-1").delete()
        db.commit()
        db.close()


def test_v496_map_closes_entry_question_and_names_drift_honestly():
    from app.services.market_map import _requirements, market_map

    # drift (blocked) with LIVE feeds must say DRIFT, not "stale data"
    bot = _bot(blocked=True,
               freshness={"candles": "LIVE", "bias": "LIVE", "news": "LIVE"})
    reqs = _requirements(bot, {"phase": "NORMAL_EVALUATION"}, {})
    fresh = next(r for r in reqs if r["name"] == "DATA FRESH")
    assert not fresh["ok"] and "reference drift" in fresh["why"]
    assert "stale data" not in fresh["why"]

    # position open: no entry blocker beside a management action
    from app.database import SessionLocal

    bot = _bot(stage="ACTIVE", structure="UNKNOWN", action="TRAIL_STRUCTURE",
               blocked=True, freshness={"candles": "LIVE"})
    db = SessionLocal()
    try:
        m = market_map(db, "BTC", bot, {})
    finally:
        db.close()
    assert m["blocking"] is None
    assert "entry question is" in (m["decision"]["note"] or "")
