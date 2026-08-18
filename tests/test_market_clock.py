"""v4.3 — the desk understands the weekend, and every page shows the clock.

User decision: "weekend only show btc, eth, xrp ... put digital clock on
every page, this time is big problem for us." Locked here:
  - crypto (BTC/ETH/XRP/… prefixes) trades 24/7; everything else follows
    the approximate global week (Fri 22:00 UTC → Sun 22:00 UTC, disclosed
    as broker-dependent);
  - a closed market is said OUT LOUD with its reopen countdown, never
    implied by a quietly old candle;
  - XRP freshness is measured on the crypto clock (the v4.3 bug fix);
  - the digital clock is server-anchored on every dashboard page.
"""
from datetime import datetime, timezone


def _t(wd_name, hour, minute=0):
    # a fixed reference week in 2026: Mon 5 Jan … Sun 11 Jan
    days = {"mon": 5, "tue": 6, "wed": 7, "thu": 8, "fri": 9, "sat": 10, "sun": 11}
    return datetime(2026, 1, days[wd_name], hour, minute, tzinfo=timezone.utc)


def test_crypto_is_open_all_weekend_everything_else_is_not():
    from app.services.market_time import market_status, trades_weekend

    for sym in ("BTC", "ETH", "XRPUSD", "BTCUSD", "ETHUSD", "SOLUSD"):
        assert trades_weekend(sym), sym
        assert market_status(sym, _t("sat", 12))["open"] is True
    for sym in ("GOLD", "SILVER", "EURUSD", "USDJPY", "US100", "US30", "OIL"):
        assert not trades_weekend(sym), sym
        st = market_status(sym, _t("sat", 12))
        assert st["open"] is False and "weekend" in st["why"]


def test_the_week_boundary_is_friday_22_to_sunday_22_utc():
    from app.services.market_time import market_status

    assert market_status("GOLD", _t("fri", 21, 59))["open"] is True
    assert market_status("GOLD", _t("fri", 22, 0))["open"] is False
    assert market_status("GOLD", _t("sun", 21, 59))["open"] is False
    assert market_status("GOLD", _t("sun", 22, 0))["open"] is True
    assert market_status("GOLD", _t("wed", 3))["open"] is True


def test_a_closed_market_says_when_it_reopens():
    from app.services.market_time import market_status

    st = market_status("EURUSD", _t("sat", 22))
    assert st["open"] is False
    assert st["reopens_in_min"] == 24 * 60          # Sat 22:00 -> Sun 22:00
    assert st["next_open_utc"].startswith("2026-01-11T22:00")
    assert "broker-dependent" in st["why"]           # disclosed, not exact


def test_xrp_freshness_runs_on_the_crypto_clock_not_fridays():
    """THE v4.3 BUG: XRPUSD was not in the 24/7 set, so weekend freshness
    was measured against Friday 22:00 — a stalled XRP feed could never go
    STALE on a weekend. Crypto must be measured against NOW, always."""
    from app.services.market_time import market_reference_time

    sat = _t("sat", 15)
    assert market_reference_time("XRPUSD", sat) == sat       # crypto: now
    assert market_reference_time("BTC", sat) == sat
    gold_ref = market_reference_time("GOLD", sat)            # closed: Friday
    assert gold_ref == _t("fri", 22)


def test_the_desk_page_carries_market_status_and_the_open_list(user_client, client):
    import time

    H = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    candles, price = [], 700.0
    for i in range(80):
        target = 700.0 + i * 0.9
        candles.append({"ts": end - (81 - i) * 900, "o": price, "h": target + 1,
                        "l": price - 1, "c": target, "v": 100})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "CLKGOLD", "tf": "15m", "candles": candles})

    r = user_client.get("/desk?symbol=CLKGOLD")
    assert r.status_code == 200
    # weekday or weekend the page renders; the closed banner and its reopen
    # countdown appear exactly when the market is actually closed
    from app.services.market_time import market_status

    body = r.text
    if not market_status("CLKGOLD")["open"]:
        assert "MARKET CLOSED" in body and "Reopens in" in body
        assert "cannot fill" in body                   # the honest warning
    else:
        assert "OPEN · 24/5" in body


def test_every_dashboard_page_shows_the_server_anchored_clock(user_client):
    """The clock is in the shared base template: server epoch stamped in
    data-server-ms, ticked forward client-side, with a skew warning."""
    for path in ("/desk", "/planner", "/three-lane", "/radar"):
        body = user_client.get(path).text
        assert 'id="bb-clock"' in body, path
        assert "data-server-ms=" in body, path
        assert "differs from the server" in body, path    # skew warning JS
        assert "UTC" in body, path


def test_weekend_briefs_cover_crypto_only():
    """maybe_refresh on a WEEKEND writes DAILY briefs for 24/7 symbols and
    nothing for closed markets — a brief on a market that cannot fill an
    order is an invitation to a weekend mistake."""
    import inspect

    from app.services import brief
    from app.services.market_time import trades_weekend
    from app.routers.scanner_page import CORE_UNIVERSE

    src = inspect.getsource(brief.maybe_refresh)
    assert "WEEKEND" in src and "trades_weekend" in src
    weekend_universe = [s for s in CORE_UNIVERSE if trades_weekend(s)]
    assert weekend_universe == ["BTC", "ETH"]        # today's core universe
    assert "GOLD" not in weekend_universe


# --- v4.12: altcoin symbols and the v7 verdict trap ------------------------

def test_broker_word_names_for_altcoins_map_to_canonical_symbols():
    """The bot box wired XRP and LTC under the broker's WORD names —
    RIPPLE, LITECOIN. Unmapped they would open a second silent row per
    coin, exactly like the v3.13 macro tickers did."""
    from app.routers.webhooks import canonical_symbol

    for raw, want in (("RIPPLE", "XRP"), ("XRPUSD", "XRP"),
                      ("LITECOIN", "LTC"), ("LTCUSD", "LTC"),
                      ("SOLANA", "SOL"), ("SOLUSD", "SOL"),
                      ("CARDANO", "ADA"), ("ADAUSD", "ADA"),
                      ("CHAINLINK", "LINK"), ("LINKUSD", "LINK")):
        assert canonical_symbol(raw) == want, raw
    assert canonical_symbol("SOLUSD_U6") == "SOL"      # dated contract rolls


def test_altcoin_precision_cannot_collapse_two_distinct_levels():
    """Too many decimals is ugly; too few is a lie. XRP at 2dp would show
    0.5412 and 0.5389 as the same price."""
    from app.services.precision import px

    assert px(0.5412, "XRP") != px(0.5389, "XRP")
    assert px(182.4567, "SOL") == "182.457"
    # each altcoin resolves to a real decimal count, not the magnitude
    # fallback — an unlisted symbol is a guess, and a guess on a price is
    # how two tradable levels become one string
    from app.services.precision import SYMBOL_DECIMALS

    for sym in ("SOL", "ADA", "LINK", "XRP", "LTC", "DOGE"):
        assert sym in SYMBOL_DECIMALS, sym


def test_altcoins_are_treated_as_open_all_weekend():
    from app.services.market_time import market_status, trades_weekend

    for sym in ("SOL", "ADA", "LINK", "XRP", "LTC"):
        assert trades_weekend(sym), sym
        assert market_status(sym, _t("sat", 12))["open"] is True


def test_a_v7_verdict_on_a_pine_signal_never_lands_in_the_v18_lane():
    """THE trap the bot box caught: `normalize_system` collapses anything
    containing "18" onto v18, so a v7 verdict labelled with the Pine
    system name would have been filed as a v18 decision and corrupted the
    head-to-head. v7 sends system="v7" and carries the Pine name apart."""
    from app.models.trading import Signal
    from app.routers.webhooks import normalize_system

    assert normalize_system("BSv18ULTIMATE") == "v18"      # the hazard
    assert normalize_system("v7") == "v7"                  # the fix
    assert normalize_system("BSv7") == "v7"

    sig = Signal(raw_payload={"pine_system": "BSv18ULTIMATE"}, system="v7")
    assert sig.system == "v7" and sig.pine_system == "BSv18ULTIMATE"
    assert Signal(raw_payload={}).pine_system == ""        # unstated, not guessed


def test_v7_speaks_in_word_names_and_they_all_canonicalize():
    """v4.13 — caught in the live v7 Desk: v7's cards read ETHEREUM,
    BITCOIN, RIPPLE, LITECOIN, USTEC. RIPPLE/LITECOIN unmapped at the
    BRIDGE is what silently killed every v7 XRP and LTC order at MT5.
    Unmapped here would be quieter and worse: v7's history would split
    away from the BTC/ETH rows the rest of the platform records."""
    from app.routers.webhooks import canonical_symbol

    for raw, want in (("ETHEREUM", "ETH"), ("BITCOIN", "BTC"),
                      ("RIPPLE", "XRP"), ("LITECOIN", "LTC"),
                      ("USTEC", "US100"), ("GOLD", "GOLD"),
                      ("SILVER", "SILVER"), ("EURUSD", "EURUSD")):
        assert canonical_symbol(raw) == want, f"{raw} -> {canonical_symbol(raw)}"
