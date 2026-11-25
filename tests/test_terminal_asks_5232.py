"""v5.232 — two things the Terminal window found by reading our source and our routes (its note of 25 Nov).

  1. No `/api/v1` route said a symbol is RETIRED. The Terminal saw US10Y as a stale series beside live ones and
     guessed "MARKET QUIET"; on a weekend it would have printed a reopen time for it. The market routes now carry
     `retired` — null, or the record's own date and words — append-only.
  2. The desk's "Validated bias" check said "bias neutral/unavailable" for a bias with no word: one phrase, two
     facts. A bias with no word is NOT VALID, and that is not neutral.
"""
SECRET = {"X-Brain-Secret": "test-brain-secret"}


def test_every_market_answer_says_whether_its_symbol_is_retired(client):
    from app.services.engineering import RETIRED_SYMBOLS

    r = client.get("/api/v1/market/desk?symbol=US10Y", headers=SECRET)
    assert r.status_code == 200, r.text[:200]
    retired = r.json()["retired"]
    assert retired == {"since": RETIRED_SYMBOLS["US10Y"][0], "reason": RETIRED_SYMBOLS["US10Y"][1]}
    assert retired["since"].startswith("2026-08-27")
    live = client.get("/api/v1/market/desk?symbol=BTC", headers=SECRET).json()
    assert "retired" in live and live["retired"] is None                 # the key is always there; null is "not retired"
    # append-only: what the answer carried before is all still there
    for key in ("symbol", "as_of", "market_status", "price_source", "instrument", "quote", "session", "read_only"):
        assert key in live, key


def test_a_retirement_record_that_is_incomplete_retires_nothing(monkeypatch):
    from app.routers import api_v1
    from app.services import engineering

    monkeypatch.setitem(engineering.RETIRED_SYMBOLS, "RTTEST", ("2026-01-01 00:00 UTC", ""))      # no reason: fails closed
    assert api_v1._retired_block("RTTEST") is None
    monkeypatch.setitem(engineering.RETIRED_SYMBOLS, "RTTEST", ("2026-01-01 00:00 UTC", "no writer, by decision"))
    assert api_v1._retired_block("rttest") == {"since": "2026-01-01 00:00 UTC", "reason": "no writer, by decision"}


def test_a_bias_with_no_word_is_not_called_neutral_on_the_desk():
    from app.services.desk import validity

    cand = {"decision": "BUY", "structure": "HH/HL", "rr1": 2.0, "distance": {}}

    def bias_line(bias):
        return next(c for c in validity(cand, news="LOW", bias=bias)["checks"] if c["label"] == "Validated bias")

    empty = bias_line("")
    assert "neutral/unavailable" not in empty["detail"] and "NOT VALID, which is not neutral" in empty["detail"]
    assert empty["ok"] is True                                            # the check's verdict did not move
    assert bias_line("neutral")["detail"].startswith("bias neutral —")
    assert bias_line("bearish")["ok"] is False and "CONFLICTS" in bias_line("bearish")["detail"]
    assert all(c["label"] != "Validated bias" for c in validity(cand, news="LOW", bias=None)["checks"])   # as before
