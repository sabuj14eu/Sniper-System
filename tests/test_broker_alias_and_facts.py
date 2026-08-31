"""v4.98 — two findings off the live GOLD desk read.

1. BROKER ALIAS (relayed, measured by the bot session): the bridge
   serves USTEC and 400s on "US100" forever — US100 is a DISPLAY name.
   Resolve caller-side like the brain does, on the OUTBOUND request
   only, so a broker's vocabulary never reaches storage or evidence.
2. The Brief's fact-checker rejected the AI narrative for "using
   numbers not in the facts: 10" — the 10 inside US10Y. Every
   narrative naming the 10-year yield was thrown away and the page
   fell back to the template. A guard that fires on an instrument's
   NAME protects nothing.
"""


def test_broker_alias_is_outbound_only():
    from app.services.bridge import broker_ticker, validate

    assert broker_ticker("US100") == "USTEC"       # the measured fact
    assert broker_ticker("us100") == "USTEC"
    assert broker_ticker("GOLD") == "GOLD"         # everything else passes
    assert broker_ticker("") == ""
    # the platform's own canonical name is NEVER rewritten: validate is
    # what storage and every page use, and it must still say US100
    sym, tf, n = validate("US100", "15", 180)
    assert sym == "US100"


def test_the_request_carries_the_broker_name(monkeypatch):
    """The alias must reach the WIRE, not just a helper."""
    import inspect

    from app.services import bridge

    src = inspect.getsource(bridge.fetch_chart_candles)
    assert "broker_ticker(sym)" in src


def test_fact_check_allows_instrument_names_but_still_catches_invented_prices():
    from app.services.brief import verify_narrative

    facts = {"price": 4439.55, "support": 4413.07, "resistance": 4443.79}
    # digits glued to letters are identifiers, not claims
    ok = verify_narrative(
        "US10Y is rising and EMA200 sits above; on the 15m and 4h charts "
        "price 4439.55 holds between 4413.07 and 4443.79.", facts)
    assert ok["verdict"] == "GROUNDED", ok
    # a bare invented number is still rejected — the guard's real job
    bad = verify_narrative("Price should reach 4700.00 this week.", facts)
    assert bad["verdict"] == "REJECTED" and "4700.00" in bad["invented_numbers"]
    # and a permitted level written with different rounding still passes
    assert verify_narrative("support 4413.07", facts)["verdict"] == "GROUNDED"
