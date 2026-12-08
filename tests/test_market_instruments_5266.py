"""5.266 — THE NAMES THIS PLATFORM HOLDS A SERIES FOR, as one read route.

Asked by the Terminal window on 8 Dec 2026 (its note of 17:47 UTC): it
lists NAS100, DOGE, LINK and US30Y as instruments and found no 1m or 15m
bar for any of them, and it showed US10Y's 103-day-old 15m series beside
`market_status.open = true`. The platform had no route that says which
names it holds bars for, so a reader could not tell "this name has no
series here" from "this market is quiet" — it had to infer from silence.

What is pinned here: the list is the candle table's own rows (never a
configured wish-list), a name absent from it is said to be absent, an
alias is answered with the name it is stored under, a retired name
carries its record, and the route writes nothing.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.models.trading import Candle
from app.models.user import utcnow

PATH = "/api/v1/market/instruments"


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new",
                         data={"label": "instruments-test", "permissions": ""},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


@pytest.fixture(scope="module")
def rows():
    """INSTRTEST: 15m and 1m from the reporter; US100: one 15m bar; US10Y: an
    old reporter 15m bar and a 1d bar from the par-yield poster."""
    from app.database import SessionLocal

    db = SessionLocal()
    now = utcnow().replace(second=0, microsecond=0)
    base = now - timedelta(minutes=now.minute % 15)
    made = []

    def add(symbol, tf, ts, source, close=100.0):
        c = Candle(symbol=symbol, tf=tf, ts=ts, open=close, high=close + 1, low=close - 1,
                   close=close, volume=1, spread=1.0, source=source)
        db.add(c)
        made.append(c)

    for i in range(1, 4):
        add("INSTRTEST", "15m", base - timedelta(minutes=15 * i), "mt5:test")
    add("INSTRTEST", "1m", now - timedelta(minutes=2), "mt5:test")
    add("US100", "15m", base - timedelta(minutes=15), "mt5:test", close=25000.0)
    add("US10Y", "15m", base - timedelta(days=103), "mt5:test", close=108.0)
    add("US10Y", "1d", base.replace(hour=0, minute=0) - timedelta(days=4),
        "us-treasury-par-yield-v1", close=4.1)
    db.commit()
    ids = [c.id for c in made]
    newest_15m = base - timedelta(minutes=15)
    db.close()
    yield {"newest_15m": newest_15m}
    db = SessionLocal()
    db.query(Candle).filter(Candle.id.in_(ids)).delete(synchronize_session=False)
    db.commit()
    db.close()


def _by_symbol(body):
    return {i["symbol"]: i for i in body["instruments"]}


class TestDoor:
    def test_no_key_is_denied(self, user_client):
        assert user_client.get(PATH).status_code == 401

    def test_a_read_only_key_is_enough(self, user_client, api):
        assert user_client.get(PATH, headers=api).status_code == 200

    def test_the_bots_read_secret_is_enough(self, user_client):
        from app.config import get_settings

        secret = get_settings().brain_webhook_secret
        if not secret:
            pytest.skip("no brain secret configured in this test run")
        assert user_client.get(PATH, headers={"X-Brain-Secret": secret}).status_code == 200

    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
    def test_no_write_verb_is_routed(self, user_client, api, method):
        assert getattr(user_client, method)(PATH, headers=api).status_code in (404, 405)

    def test_it_writes_no_candle(self, user_client, api, rows):
        from app.database import SessionLocal

        db = SessionLocal()
        before = db.query(Candle).count()
        db.close()
        user_client.get(PATH + "?names=NAS100,DOGE", headers=api)
        db = SessionLocal()
        after = db.query(Candle).count()
        db.close()
        assert before == after


class TestTheListIsTheTable:
    def test_a_symbol_with_bars_is_listed_with_its_series(self, user_client, api, rows):
        body = user_client.get(PATH, headers=api).json()
        assert body["state"] == "OK" and body["read_only"] is True
        it = _by_symbol(body)["INSTRTEST"]
        assert it["timeframes"] == ["1m", "15m"]          # shortest first, by bar length
        s15 = next(s for s in it["series"] if s["tf"] == "15m")
        assert s15["bars"] == 3
        assert s15["newest"].startswith(rows["newest_15m"].strftime("%Y-%m-%dT%H:%M"))
        assert s15["sources"] == [{"source": "mt5:test", "bars": 3, "newest": s15["newest"]}]
        assert body["count"] == len(body["instruments"])

    def test_a_name_with_no_bar_is_not_listed(self, user_client, api, rows):
        symbols = _by_symbol(user_client.get(PATH, headers=api).json())
        assert "NAS100" not in symbols and "INSTRNOSUCH" not in symbols

    def test_every_instrument_carries_the_market_blocks(self, user_client, api, rows):
        it = _by_symbol(user_client.get(PATH, headers=api).json())["INSTRTEST"]
        assert set(it["market_status"]) >= {"open", "kind", "why"}
        assert it["retired"] is None
        assert it["instrument"]["kind"] == "price"

    def test_a_retired_name_carries_its_record_beside_its_old_series(self, user_client, api, rows):
        it = _by_symbol(user_client.get(PATH, headers=api).json())["US10Y"]
        assert it["retired"]["since"] == "2026-08-27 20:58 UTC"
        s = {x["tf"]: x for x in it["series"]}
        assert [x["source"] for x in s["1d"]["sources"]] == ["us-treasury-par-yield-v1"]
        assert [x["source"] for x in s["15m"]["sources"]] == ["mt5:test"]
        # one name, two instruments: the list says what the name means and that sources decide
        assert "yield" in it["name_means"].lower()
        assert "series-identity-v1" in it["identity_note"]

    def test_an_ordinary_name_has_no_identity_note(self, user_client, api, rows):
        it = _by_symbol(user_client.get(PATH, headers=api).json())["INSTRTEST"]
        assert "name_means" not in it and "identity_note" not in it

    def test_the_answer_says_when_it_was_counted(self, user_client, api, rows):
        body = user_client.get(PATH, headers=api).json()
        assert body["computed_at"] and body["age_s"] == 0 and body["snap_state"] == "FRESH"
        assert body["ttl_s"] == 300


class TestAliases:
    def test_the_alias_map_is_the_ingest_map(self, user_client, api, rows):
        from app.routers.webhooks import SYMBOL_ALIASES

        body = user_client.get(PATH, headers=api).json()
        assert body["aliases"]["map"] == SYMBOL_ALIASES
        assert body["aliases"]["map"]["NAS100"] == "US100"

    def test_an_instrument_names_what_is_folded_into_it(self, user_client, api, rows):
        it = _by_symbol(user_client.get(PATH, headers=api).json())["US100"]
        assert it["stored_for"] == ["NAS100", "USTEC"]


class TestLookup:
    """`names=` answers the reader's own list, name by name — never by silence."""

    def test_an_alias_is_answered_with_the_stored_name(self, user_client, api, rows):
        body = user_client.get(PATH + "?names=nas100,INSTRTEST,INSTRNOSUCH,UST30Y_Z6", headers=api).json()
        look = {x["asked"]: x for x in body["lookup"]}
        assert look["NAS100"] == {"asked": "NAS100", "stored_as": "US100", "held": True, "is_alias": True,
                                  "timeframes": ["15m"], "retired": None}
        assert look["INSTRTEST"]["held"] is True and look["INSTRTEST"]["is_alias"] is False
        assert look["INSTRTEST"]["timeframes"] == ["1m", "15m"]
        assert look["INSTRNOSUCH"] == {"asked": "INSTRNOSUCH", "stored_as": "INSTRNOSUCH", "held": False,
                                       "is_alias": False, "timeframes": [], "retired": None}
        # the dated contract suffix is stripped by the same rule the ingest uses
        assert look["UST30Y_Z6"]["stored_as"] == "US30Y" and look["UST30Y_Z6"]["is_alias"] is True

    def test_a_retired_name_says_so_in_the_lookup(self, user_client, api, rows):
        body = user_client.get(PATH + "?names=US10Y", headers=api).json()
        assert body["lookup"][0]["held"] is True
        assert body["lookup"][0]["retired"]["since"] == "2026-08-27 20:58 UTC"

    def test_no_names_means_no_lookup_block(self, user_client, api, rows):
        assert user_client.get(PATH, headers=api).json()["lookup"] is None

    def test_too_many_names_is_refused(self, user_client, api):
        names = ",".join(f"N{i}" for i in range(201))
        assert user_client.get(PATH + "?names=" + names, headers=api).status_code == 400


class TestColdIsSaidNotFaked:
    def test_no_snapshot_yet_is_computing_with_a_null_list(self, user_client, api, monkeypatch):
        """An empty list would read as "the platform holds nothing"."""
        from app.services import instruments

        monkeypatch.setattr(instruments.SNAP, "cached", lambda db, max_age_s=None: None)
        body = user_client.get(PATH + "?names=GOLD", headers=api).json()
        assert body["state"] in ("COMPUTING", "COLD", "FAILED")
        assert body["instruments"] is None and body["count"] is None
        assert body["lookup"][0]["held"] is None          # not False: nothing was read
