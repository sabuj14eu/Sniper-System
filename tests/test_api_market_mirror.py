"""The market mirror: four read-only GETs, and what they must never do.

These endpoints exist because AI Helper could not read one candle — the
chart routes authenticate with a browser session and the API-key surface
had no market data on it at all. They add a door and nothing else.

What is tested here is mostly what they must NOT do: not write, not
compute a second truth, not invent a quote, and not return an empty
success where the honest answer is "there is no data".
"""
from __future__ import annotations

import pytest

from app.models.trading import Candle
from app.models.user import utcnow
from datetime import timedelta


@pytest.fixture(scope="module")
def api(user_client):
    """A read-only API key — no write permission at all."""
    r = user_client.post("/api-access/keys/new",
                         data={"label": "market-mirror-test", "permissions": ""},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    assert key.startswith("bb_")
    return {"Authorization": f"Bearer {key}"}


@pytest.fixture(scope="module")
def write_api(user_client):
    r = user_client.post("/api-access/keys/new",
                         data={"label": "market-mirror-write", "permissions": "write"},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


MARKET_PATHS = [
    "/api/v1/market/candles?symbol=GOLD&tf=15m",
    "/api/v1/market/snapshot?symbol=GOLD",
    "/api/v1/market/desk?symbol=GOLD",
    "/api/v1/outlook?symbol=GOLD",
]


class TestAuthentication:
    """Verification 1: each endpoint requires the intended authentication."""

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_no_key_is_denied(self, user_client, path):
        assert user_client.get(path).status_code == 401

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_a_bad_key_is_denied(self, user_client, path):
        r = user_client.get(path, headers={"Authorization": "Bearer bb_not_a_real_key"})
        assert r.status_code == 401

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_a_read_only_key_is_enough(self, user_client, api, path):
        """Least privilege: these need no write scope, and must not demand one.

        `api_user` is the read dependency; `api_user_write` is the one that
        requires the write permission. A key with NO permissions reads the
        market mirror, which is the whole point.
        """
        assert user_client.get(path, headers=api).status_code == 200


class TestReadOnly:
    """Verification 2: GET, and nothing else."""

    @pytest.mark.parametrize("path", [p.split("?")[0] for p in MARKET_PATHS])
    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
    def test_no_write_verb_is_routed(self, user_client, write_api, path, method):
        """Asked with a WRITE key on purpose: if a verb were ever added, a
        read-only key would hide it behind a 403 and this would still pass."""
        r = getattr(user_client, method)(path, headers=write_api)
        assert r.status_code in (404, 405), f"{method.upper()} {path} is routed"

    def test_the_mirror_writes_nothing_to_the_candle_table(self, user_client, api):
        from app.database import SessionLocal

        db = SessionLocal()
        before = db.query(Candle).count()
        db.close()
        for path in MARKET_PATHS:
            user_client.get(path, headers=api)
        db = SessionLocal()
        after = db.query(Candle).count()
        db.close()
        assert before == after


@pytest.fixture(scope="module")
def seeded_candles():
    """Real rows, written directly — this is the fixture, not the endpoint.

    15m bars ending at the most recent closed boundary, so the freshness
    assertions below are about the clock rule rather than about the clock.
    """
    from app.database import SessionLocal

    db = SessionLocal()
    now = utcnow().replace(second=0, microsecond=0)
    base = now - timedelta(minutes=now.minute % 15)
    made = []
    for i in range(80, 0, -1):
        ts = base - timedelta(minutes=15 * i)
        price = 4200.0 + (i % 7) * 3.0
        db.add(Candle(symbol="MIRRORTEST", tf="15m", ts=ts, open=price,
                      high=price + 4, low=price - 4, close=price + 1,
                      volume=100 + i, spread=12.0, source="mt5:test"))
        made.append(ts)
    db.commit()
    db.close()
    yield made
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "MIRRORTEST").delete()
    db.commit()
    db.close()


class TestCandlesAreRealRows:
    """Verifications 3, 4, 5: real rows, correct timestamps, correct mapping."""

    def test_real_rows_come_back(self, user_client, api, seeded_candles):
        r = user_client.get("/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=50",
                            headers=api)
        assert r.status_code == 200
        body = r.json()
        assert body["count"] > 0
        assert len(body["candles"]) == body["count"]

    def test_candles_are_oldest_first_and_carry_every_stored_field(
        self, user_client, api, seeded_candles
    ):
        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=20", headers=api).json()
        stamps = [c["ts"] for c in body["candles"]]
        assert stamps == sorted(stamps), "a consumer computing structure needs time order"
        first = body["candles"][0]
        assert {"ts", "open", "high", "low", "close", "tick_volume",
                "spread", "source"} <= set(first)
        assert first["source"] == "mt5:test"

    def test_volume_is_named_tick_volume(self, user_client, api, seeded_candles):
        """MT5 gives tick volume, not traded size. The name has to say so or
        a consumer will reason about liquidity from it."""
        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=5", headers=api).json()
        assert "tick_volume" in body["candles"][0]
        assert "volume" not in body["candles"][0]

    def test_freshness_is_reported_with_its_rule_and_its_limit(
        self, user_client, api, seeded_candles
    ):
        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m", headers=api).json()
        fresh = body["freshness"]
        assert fresh["state"] in ("LIVE", "STALE")
        assert fresh["limit_min"] == 45, "15m × STALE_BARS(3)"
        assert fresh["rule"] and fresh["basis"]
        assert fresh["age_min"] is not None

    def test_every_timestamp_carries_its_utc_offset(self, user_client, api,
                                                    seeded_candles):
        """Caught by this file before it shipped.

        The column is timezone-aware in PostgreSQL, but SQLite hands back a
        naive datetime — and an ISO string with no offset is read as LOCAL
        time by every consumer that parses it. A whole series silently
        shifted by the reader's timezone is the clock incident again: not
        degraded data, a second parallel series.
        """
        from datetime import datetime

        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=5", headers=api).json()
        for candle in body["candles"]:
            parsed = datetime.fromisoformat(candle["ts"])
            assert parsed.tzinfo is not None, f"naive timestamp: {candle['ts']}"
            assert parsed.utcoffset().total_seconds() == 0

    def test_a_forming_bar_is_never_returned(self, user_client, api, seeded_candles):
        """`closed_only` is what every engine here reads. A consumer given
        the forming bar would compute a different structure from the same
        request a minute later."""
        from datetime import datetime

        from app.services.market_time import TF_MINUTES

        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m", headers=api).json()
        newest = datetime.fromisoformat(body["candles"][-1]["ts"])
        closes_at = newest + timedelta(minutes=TF_MINUTES["15m"])
        assert closes_at <= utcnow(), "the newest bar returned has not closed yet"

    def test_the_limit_is_capped(self, user_client, api, seeded_candles):
        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=99999", headers=api).json()
        assert body["count"] <= 1000

    def test_an_unknown_timeframe_is_refused_not_answered_empty(self, user_client, api):
        """An empty list would be indistinguishable from 'this symbol has no
        history', and those have completely different fixes."""
        r = user_client.get("/api/v1/market/candles?symbol=GOLD&tf=7m", headers=api)
        assert r.status_code == 400
        assert "7m" in r.json()["detail"]

    def test_every_known_timeframe_is_accepted(self, user_client, api):
        for tf in ("1m", "5m", "15m", "30m", "1h", "4h", "1d"):
            r = user_client.get(f"/api/v1/market/candles?symbol=GOLD&tf={tf}", headers=api)
            assert r.status_code == 200, tf


class TestMissingDataIsExplicit:
    """Verification 6: absence is stated, never an empty success."""

    def test_a_symbol_with_no_candles_says_so(self, user_client, api):
        body = user_client.get(
            "/api/v1/market/candles?symbol=NOSUCHSYMBOL&tf=15m", headers=api).json()
        assert body["count"] == 0
        assert body["freshness"]["state"] == "UNKNOWN"
        assert "no closed" in body["freshness"]["note"]
        assert body["freshness"]["age_min"] is None, (
            "an age of 0 would read as 'fresh'; there is no bar to be fresh"
        )

    def test_a_missing_symbol_argument_is_refused(self, user_client, api):
        assert user_client.get("/api/v1/market/candles?tf=15m",
                               headers=api).status_code == 422
        assert user_client.get("/api/v1/market/snapshot", headers=api).status_code == 422


class TestNoQuoteIsEverInvented:
    """Verification 7: no bid/ask is fabricated."""

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_every_response_says_the_quote_is_unavailable(self, user_client, api, path):
        quote = user_client.get(path, headers=api).json()["quote"]
        assert quote["state"] == "UNAVAILABLE"
        assert quote["bid"] is None and quote["ask"] is None
        assert "no bid/ask/tick exists" in quote["note"]

    def test_the_keys_are_present_rather_than_omitted(self, user_client, api):
        """Omitting them would let a consumer read the absence as 'not
        reported this time'. UNAVAILABLE says it is never reported, which is
        a different and more useful fact."""
        quote = user_client.get(MARKET_PATHS[0], headers=api).json()["quote"]
        assert "bid" in quote and "ask" in quote

    def test_spread_is_the_only_quote_side_number_and_it_is_per_bar(
        self, user_client, api, seeded_candles
    ):
        body = user_client.get(
            "/api/v1/market/candles?symbol=MIRRORTEST&tf=15m&n=3", headers=api).json()
        assert body["candles"][0]["spread"] == 12.0


class TestMethodologyDifferencesStayExplicit:
    """Verification 8: Pine vs platform differences are never silent."""

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_the_price_source_is_named_on_every_response(self, user_client, api, path):
        body = user_client.get(path, headers=api).json()
        assert "MT5" in body["price_source"], (
            "a consumer mirroring Pine's METHOD on this platform's DATA has "
            "to be able to tell which feed it holds"
        )

    def test_the_snapshot_labels_its_swing_and_atr_as_the_platforms(
        self, user_client, api
    ):
        m = user_client.get("/api/v1/market/snapshot?symbol=GOLD",
                            headers=api).json()["methodology"]
        assert "swing=3" in m["swing"] and "5" in m["swing"]
        assert "SIMPLE" in m["atr"] and "Wilder" in m["atr"]
        assert "must not relabel" in m["note"]

    def test_us10y_is_declared_a_futures_price_not_a_yield(self, user_client, api):
        """Pine's TVC:US10Y is a yield percentage; this platform's US10Y is a
        dated futures contract. They move oppositely and share a name."""
        body = user_client.get("/api/v1/market/snapshot?symbol=US10Y", headers=api).json()
        assert body["instrument"]["kind"] == "futures_price"
        assert "never label this a yield" in body["instrument"]["note"]

    def test_an_ordinary_symbol_is_just_a_price(self, user_client, api):
        body = user_client.get("/api/v1/market/snapshot?symbol=GOLD", headers=api).json()
        assert body["instrument"]["kind"] == "price"

    def test_sessions_declare_the_fixed_utc_convention(self, user_client, api):
        session = user_client.get(MARKET_PATHS[0], headers=api).json()["session"]
        assert "no DST" in session["convention"]
        assert {w["name"] for w in session["windows"]} == {"ASIA", "LONDON", "NEW YORK"}


class TestTheMirrorAddsNoAuthority:
    def test_the_desk_lanes_stay_labelled_paper_research(self, user_client, api):
        body = user_client.get("/api/v1/market/desk?symbol=GOLD", headers=api).json()
        assert "PAPER RESEARCH" in body["authority"]["lanes"]
        assert "never sent to an executor" in body["authority"]["lanes"]
        assert "may not act" in body["authority"]["consumer_note"]

    @pytest.mark.parametrize("path", MARKET_PATHS)
    def test_every_response_declares_itself_read_only(self, user_client, api, path):
        assert user_client.get(path, headers=api).json()["read_only"] is True

    def test_the_snapshot_is_the_one_shared_read_not_a_second_one(
        self, user_client, api
    ):
        """It hands out `build_decision_snapshot` unchanged. Recomputing here
        would create exactly the second truth that object exists to prevent."""
        body = user_client.get("/api/v1/market/snapshot?symbol=GOLD", headers=api).json()
        ds = body["snapshot"]
        assert {"meta", "freshness", "market", "news", "macro"} <= set(ds)
        assert ds["meta"]["symbol"] == "GOLD"

    def test_the_outlook_board_comes_back_for_aih_6(self, user_client, api):
        body = user_client.get("/api/v1/outlook?symbol=GOLD", headers=api).json()
        assert body["outlook"]["symbol"] == "GOLD"
        assert body["outlook"]["rule"] == "outlook-v1"
