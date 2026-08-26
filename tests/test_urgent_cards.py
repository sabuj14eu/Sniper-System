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
    cards = side_cards(None, "GOLD", _bot(stage="ACTIVE"), {"scenarios": []})
    assert cards["BUY"]["state"] == cards["SELL"]["state"] == "POSITION OPEN"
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
