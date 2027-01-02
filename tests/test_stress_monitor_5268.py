"""5.268 — THE GLOBAL STRESS MONITOR: one word per market module, and UNKNOWN when nobody looked.

Shyam's proposal of 8 Dec 2026: six modules, three outputs (Normal /
Elevated / Critical), a small box per asset on the Terminal. This
platform makes the engine; the Terminal draws the box.

What is pinned here: his six modules and his three sentences, word for
word; a module with no measured indicator is UNKNOWN and never NORMAL;
a stale reading, a short history and a failed fetch each give NO word;
the word is the worst MEASURED indicator's and says how many stand
behind it; the route is read-only behind the read secret; and nothing
that decides anything imports the module (it is a display, not a gate).
"""
from __future__ import annotations

import ast
import inspect
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.services import stress_monitor as SM

PATH = "/api/v1/market/stress"
ROOT = Path(__file__).resolve().parents[1]
SERIES = ("VIXCLS", "BAMLH0A0HYM2", "SOFR", "IORB", "DCOILBRENTEU", "DCOILWTICO")
NOW = datetime(2026, 12, 8, 22, 0, tzinfo=timezone.utc)
LAST = date(2026, 12, 7)


def _wipe(db):
    from app.models.platform import SystemSetting
    from app.models.trading import MacroObservation as O

    db.query(O).filter(O.series.in_(SERIES)).delete(synchronize_session=False)
    db.query(SystemSetting).filter_by(key=SM.HEALTH_KEY).delete(synchronize_session=False)
    db.commit()


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    _wipe(s)
    yield s
    s.rollback()
    _wipe(s)
    s.close()


@pytest.fixture()
def named_only(monkeypatch):
    """Only the indicators Shyam's table named — the platform's added price
    readings are tested on their own below (the shared test database holds
    other tests' candles, and a module's word must not depend on them here)."""
    monkeypatch.setattr(SM, "MODULES", {
        k: {**m, "indicators": [i for i in m["indicators"] if not i.get("added")]} for k, m in SM.MODULES.items()})


def _put(db, series: str, values: list[float], last: date = LAST):
    """`values` oldest first, one per calendar day, ending on `last`."""
    from app.models.trading import MacroObservation as O

    n = len(values)
    for i, v in enumerate(values):
        db.add(O(series=series, period=last - timedelta(days=n - 1 - i), value=v, source="TEST",
                 first_seen_at=NOW - timedelta(days=1), last_seen_at=NOW - timedelta(days=1)))
    db.commit()


def _mod(body, key):
    return next(m for m in body["modules"] if m["module"] == key)


def _ind(body, module, key):
    return next(i for i in _mod(body, module)["indicators"] if i["key"] == key)


class TestWhatHeAskedFor:
    def test_his_six_modules_in_his_order(self):
        assert SM.ORDER == ("METALS", "FOREX", "BONDS", "CRYPTO", "OIL", "EQUITIES")
        assert [SM.MODULES[k]["label"] for k in SM.ORDER] == ["Metals", "Forex", "Bonds", "Crypto", "Oil", "Equities"]

    def test_his_three_sentences_word_for_word(self):
        assert SM.TEXT["NORMAL"] == "No unusual stress detected."
        assert SM.TEXT["ELEVATED"] == "Market pressure increasing."
        assert SM.TEXT["CRITICAL"] == "Exceptional market dislocation."

    def test_every_indicator_he_named_is_registered_with_a_source_or_a_reason(self):
        keys = {k: [i["key"] for i in SM.MODULES[k]["indicators"] if not i.get("added")] for k in SM.ORDER}
        assert keys == {"METALS": ["COMEX", "LEASE_RATES"], "FOREX": ["FX_FUNDING"], "BONDS": ["MOVE", "REPO"],
                        "CRYPTO": ["FUNDING", "LIQUIDATIONS"], "OIL": ["INVENTORY", "SPREADS"],
                        "EQUITIES": ["VIX", "CREDIT_SPREADS"]}
        for k in SM.ORDER:
            for ind in SM.MODULES[k]["indicators"]:
                if ind.get("series") is None and not ind.get("candles"):
                    assert len(ind["why"]) > 20, f"{ind['key']} has no source and no reason"
                else:
                    assert ind["fresh_days"] > 0 and ind["side"] in ("high", "both")
                    assert ind["calc"] in ("level", "diff", "return_vol", "change_vol", "ratio")  # ratio: 5.270


class TestTheRule:
    def test_a_new_high_is_100_and_a_new_low_is_0(self):
        hist = [float(x) for x in range(1, 301)]
        assert SM.percentile(999.0, hist) == 100.0
        assert SM.percentile(0.0, hist) == 0.0

    def test_ties_do_not_count_as_below(self):
        assert SM.percentile(5.0, [5.0] * 300) == 0.0

    def test_both_sides_of_a_spread_are_abnormal(self):
        hist = [float(x) for x in range(-150, 151)]            # median 0
        assert SM.percentile(400.0, hist, "both") == SM.percentile(-400.0, hist, "both") == 100.0
        assert SM.percentile(0.0, hist, "both") == 0.0

    def test_the_two_thresholds(self):
        assert (SM.ELEVATED_PCT, SM.CRITICAL_PCT) == (90.0, 99.0)
        assert [SM.word_for(p) for p in (0.0, 89.9, 90.0, 98.9, 99.0, 100.0)] == [
            "NORMAL", "NORMAL", "ELEVATED", "ELEVATED", "CRITICAL", "CRITICAL"]

    def test_no_history_is_refused_not_ranked(self):
        with pytest.raises(ValueError):
            SM.percentile(1.0, [])


@pytest.mark.usefixtures("named_only")
class TestUnknownIsNeverNormal:
    def test_an_empty_store_says_unknown_six_times(self, db):
        body = SM.compute(db, NOW)
        assert [m["word"] for m in body["modules"]] == ["UNKNOWN"] * 6
        assert body["measured"] == 0 and body["indicators_total"] == 11
        for m in body["modules"]:
            assert "not Normal" in m["text"] and m["driver"] is None and m["as_of"] is None
            assert len(m["blind"]) == m["indicators_total"]

    def test_a_module_with_no_source_stays_unknown_whatever_the_others_say(self, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)])
        body = SM.compute(db, NOW)
        for key in ("METALS", "FOREX", "CRYPTO"):
            m = _mod(body, key)
            assert m["word"] == "UNKNOWN" and m["measured"] == 0
            assert all(b["state"] == "NO_SOURCE" and b["why"] for b in m["blind"])

    def test_a_stale_reading_gives_no_word(self, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)])
        late = NOW + timedelta(days=30)
        ind = _ind(SM.compute(db, late), "EQUITIES", "VIX")
        assert ind["state"] == "STALE" and ind["word"] is None and ind["pct"] is None
        assert ind["value"] is not None and ind["age_days"] == 31, "the stale value is still shown, with its age"
        assert _mod(SM.compute(db, late), "EQUITIES")["word"] == "UNKNOWN"

    def test_a_short_history_gives_no_word(self, db):
        _put(db, "VIXCLS", [10.0 + i for i in range(SM.MIN_N)])     # MIN_N - 1 earlier observations
        ind = _ind(SM.compute(db, NOW), "EQUITIES", "VIX")
        assert ind["state"] == "NOT_ENOUGH_HISTORY" and ind["word"] is None and ind["n"] == SM.MIN_N - 1
        _put(db, "VIXCLS", [5.0], last=LAST - timedelta(days=SM.MIN_N))   # one more day of history
        assert _ind(SM.compute(db, NOW), "EQUITIES", "VIX")["state"] == "MEASURED"

    def test_half_a_spread_is_no_data(self, db):
        _put(db, "SOFR", [4.3] * 300)                                # IORB never arrived
        ind = _ind(SM.compute(db, NOW), "BONDS", "REPO")
        assert ind["state"] == "NO_DATA" and ind["word"] is None


@pytest.mark.usefixtures("named_only")
class TestTheWord:
    def test_a_record_high_is_critical_and_says_one_of_two(self, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)])
        m = _mod(SM.compute(db, NOW), "EQUITIES")
        assert m["word"] == "CRITICAL" and m["driver"] == "VIX" and m["text"] == "Exceptional market dislocation."
        assert m["measured"] == 1 and m["indicators_total"] == 2
        assert m["display"] == "CRITICAL (1 of 2 indicators measured)"
        assert [b["key"] for b in m["blind"]] == ["CREDIT_SPREADS"]
        ind = _ind(SM.compute(db, NOW), "EQUITIES", "VIX")
        assert ind["pct"] == 100.0 and ind["n"] == 299 and ind["as_of"] == LAST.isoformat()
        assert ind["source"] == "FRED: VIXCLS" and ind["history_from"] == (LAST - timedelta(days=299)).isoformat()

    def test_an_ordinary_day_is_normal_and_still_says_one_of_two(self, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(299)] + [11.0])
        m = _mod(SM.compute(db, NOW), "EQUITIES")
        assert m["word"] == "NORMAL" and m["display"] == "NORMAL (1 of 2 indicators measured)"

    def test_the_worst_measured_indicator_decides(self, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(299)] + [11.0])            # ordinary
        _put(db, "BAMLH0A0HYM2", [3.0 + i * 0.001 for i in range(299)] + [3.275])     # above 92% of the record
        m = _mod(SM.compute(db, NOW), "EQUITIES")
        assert m["word"] == "ELEVATED" and m["driver"] == "CREDIT_SPREADS"
        assert m["display"] == "ELEVATED (2 of 2 indicators measured)" and m["blind"] == []

    def test_repo_is_sofr_minus_iorb_on_the_days_both_exist(self, db):
        _put(db, "SOFR", [4.30] * 299 + [4.55])
        _put(db, "IORB", [4.40] * 300)
        ind = _ind(SM.compute(db, NOW), "BONDS", "REPO")
        assert ind["state"] == "MEASURED" and ind["value"] == pytest.approx(0.15) and ind["word"] == "CRITICAL"
        assert ind["source"] == "FRED: SOFR minus IORB"
        m = _mod(SM.compute(db, NOW), "BONDS")
        assert m["display"] == "CRITICAL (1 of 2 indicators measured)" and m["blind"][0]["key"] == "MOVE"

    def test_an_oil_spread_far_below_its_median_is_as_abnormal_as_far_above(self, db):
        _put(db, "DCOILBRENTEU", [70.0 + (i % 5) * 0.1 for i in range(299)] + [50.0])
        _put(db, "DCOILWTICO", [66.0] * 300)
        ind = _ind(SM.compute(db, NOW), "OIL", "SPREADS")
        assert ind["value"] == pytest.approx(-16.0) and ind["side"] == "both" and ind["word"] == "CRITICAL"

    def test_a_revised_value_is_the_one_read(self, db):
        from app.services import macro_sources as M

        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)])
        M.store_series(db, "VIXCLS", [(LAST, 10.5)], NOW, keep_years=10)      # the source corrected the last day
        db.commit()
        ind = _ind(SM.compute(db, NOW), "EQUITIES", "VIX")
        assert ind["value"] == 10.5 and ind["n"] == 299 and ind["word"] == "NORMAL"


@pytest.mark.usefixtures("named_only")
class TestThePull:
    def _csv(self, sid, start=LAST - timedelta(days=299), n=300):
        rows = "\n".join(f"{(start + timedelta(days=i)).isoformat()},{10 + i * 0.01:.2f}" for i in range(n))
        return f"observation_date,{sid}\n{rows}\n"

    def test_it_pulls_only_series_nobody_else_pulls(self):
        own = SM.own_series()
        assert own == ["SOFR", "IORB", "DCOILBRENTEU", "VIXCLS", "BAMLH0A0HYM2"]
        assert "DCOILWTICO" not in own, "the macro registry is WTI's one writer"

    def test_a_pull_stores_what_the_source_sent_and_writes_a_receipt(self, db):
        from app.models.platform import WebhookLog
        from app.models.trading import MacroObservation as O

        asked = []

        def get(url, params):
            asked.append(params["id"])
            return 200, self._csv(params["id"])

        out = SM.pull(db, NOW, get=get, sleep=lambda s: None)
        assert sorted(asked) == sorted(SM.own_series())
        assert out["receipt"]["ok"] == 5 and out["receipt"]["failed"] == {} and out["receipt"]["new"] == 1500
        assert db.query(O).filter(O.series == "VIXCLS").count() == 300
        rec = db.query(WebhookLog).filter_by(endpoint=SM.RECEIPT_ENDPOINT).order_by(WebhookLog.id.desc()).first()
        assert rec.status_code == 200 and rec.payload["rule"] == "stress-monitor-v1"
        assert _mod(SM.compute(db, NOW), "EQUITIES")["measured"] == 2
        again = SM.pull(db, NOW, get=get, sleep=lambda s: None)          # the same answer twice adds nothing
        assert again["receipt"]["new"] == 0 and db.query(O).filter(O.series == "VIXCLS").count() == 300
        db.query(WebhookLog).filter_by(endpoint=SM.RECEIPT_ENDPOINT).delete(synchronize_session=False)
        db.commit()

    def test_a_series_the_source_refuses_is_named_and_gives_no_word(self, db):
        from app.models.platform import WebhookLog

        def get(url, params):
            return (404, "not found") if params["id"] == "VIXCLS" else (200, self._csv(params["id"]))

        out = SM.pull(db, NOW, get=get, sleep=lambda s: None)
        assert out["receipt"]["ok"] == 4 and "VIXCLS" in out["receipt"]["failed"]
        ind = _ind(SM.compute(db, NOW), "EQUITIES", "VIX")
        assert ind["state"] == "NO_DATA" and "HTTP 404" in ind["why"] and ind["word"] is None
        m = _mod(SM.compute(db, NOW), "EQUITIES")
        assert m["measured"] == 1 and m["driver"] == "CREDIT_SPREADS" and m["blind"][0]["key"] == "VIX"
        rec = db.query(WebhookLog).filter_by(endpoint=SM.RECEIPT_ENDPOINT).order_by(WebhookLog.id.desc()).first()
        assert rec.status_code == 503
        db.query(WebhookLog).filter_by(endpoint=SM.RECEIPT_ENDPOINT).delete(synchronize_session=False)
        db.commit()

    def test_the_switch(self, monkeypatch):
        from app.config import get_settings

        monkeypatch.setattr(get_settings(), "stress_pull_in_app", False, raising=False)
        assert SM.maybe_pull() == "disabled"
        monkeypatch.setattr(get_settings(), "stress_pull_in_app", True, raising=False)
        monkeypatch.setattr(SM, "_state", {"last_started": None, "last_result": None, "running": False})
        assert SM.maybe_pull(NOW, run=False) == "started"
        assert SM.maybe_pull(NOW + timedelta(minutes=5), run=False) == "skipped"
        assert SM.maybe_pull(NOW + timedelta(hours=7), run=False) == "started"

    def test_the_sweep_schedules_it(self):
        src = (ROOT / "app" / "services" / "sweeper.py").read_text()
        assert 'result["stress_pull"] = _stress_pull()' in src


@pytest.mark.usefixtures("named_only")
class TestTheRoute:
    H = {"X-Brain-Secret": "test-brain-secret"}

    def test_no_key_is_denied(self, user_client):
        assert user_client.get(PATH).status_code == 401

    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
    def test_no_write_verb_is_routed(self, user_client, method):
        assert getattr(user_client, method)(PATH, headers=self.H).status_code in (404, 405)

    def test_it_is_not_a_coroutine(self):
        """5.267's law: a route that queries does not run on the event loop."""
        from app.routers.api_v1 import market_stress

        assert not inspect.iscoroutinefunction(market_stress)

    def test_the_answer_names_its_rule_its_limits_and_its_authority(self, user_client, db):
        body = user_client.get(PATH, headers=self.H).json()
        assert body["rule"] == "stress-monitor-v1" and body["word_rule"] == "stress-rule-v1"
        assert body["read_only"] is True and body["assets"] is None
        assert body["thresholds"] == {"elevated_pct": 90.0, "critical_pct": 99.0, "min_n": 250, "history_years": 10}
        assert "DISPLAY ONLY" in body["authority"] and "never Normal" in body["means"]
        assert [m["module"] for m in body["modules"]] == list(SM.ORDER)
        assert body["coverage"] == "0 of 11 indicators measured"

    def test_each_asked_name_gets_its_modules_word(self, user_client, db):
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)], last=datetime.now(timezone.utc).date())
        r = user_client.get(PATH + "?symbols=XAUUSD,EURUSD,BTCUSD,NAS100,OIL,US10Y,NVDA,NOSUCH", headers=self.H)
        got = {a["asked"]: a for a in r.json()["assets"]}
        assert {k: v["module"] for k, v in got.items()} == {
            "XAUUSD": "METALS", "EURUSD": "FOREX", "BTCUSD": "CRYPTO", "NAS100": "EQUITIES", "OIL": "OIL",
            "US10Y": "BONDS", "NVDA": "EQUITIES", "NOSUCH": None}
        assert got["XAUUSD"]["stored_as"] == "GOLD" and got["NAS100"]["stored_as"] == "US100"
        assert got["NAS100"]["word"] == "CRITICAL" and got["NAS100"]["display"] == "CRITICAL (1 of 2 indicators measured)"
        assert got["XAUUSD"]["word"] == "UNKNOWN" and got["XAUUSD"]["display"] == "UNKNOWN (0 of 2 indicators measured)"
        assert got["NOSUCH"]["word"] == "UNKNOWN" and "never Normal" in got["NOSUCH"]["why"]

    def test_the_currency_list_is_the_forex_modules_own(self):
        """Repeated in the engine because forex-analysis may be read by three files only; pinned equal here."""
        from app.services.forex_analysis import _CURRENCIES

        assert SM._CURRENCIES == _CURRENCIES
        assert SM.module_of("GBPJPY") == "FOREX" and SM.module_of("XAUUSD") is None and SM.module_of("GOLD") == "METALS"

    def test_too_many_names_is_refused(self, user_client):
        names = ",".join(f"S{i}" for i in range(SM.MAX_SYMBOLS + 1))
        assert user_client.get(PATH + "?symbols=" + names, headers=self.H).status_code == 400

    def test_reading_writes_no_observation(self, user_client, db):
        from app.models.trading import MacroObservation as O

        before = db.query(O).count()
        user_client.get(PATH + "?symbols=GOLD", headers=self.H)
        assert db.query(O).count() == before


class TestWhatThePlatformAdded:
    """One reading per module from prices the system already holds — marked
    `added`, never under a proposed indicator's name."""

    def test_one_added_reading_per_module_and_none_wears_a_proposed_name(self):
        named = {"COMEX", "LEASE_RATES", "FX_FUNDING", "MOVE", "REPO", "FUNDING", "LIQUIDATIONS", "INVENTORY",
                 "SPREADS", "VIX", "CREDIT_SPREADS"}
        for k in SM.ORDER:
            added = [i for i in SM.MODULES[k]["indicators"] if i.get("added")]
            # 5.270: Metals carries gold's and silver's own volatility and the descriptive ratio; the rest one each
            assert [i["key"] for i in added] == (["GOLD_VOL", "SILVER_VOL", "GOLD_SILVER_RATIO"] if k == "METALS"
                                                 else [added[0]["key"]]), k
            for i in added:
                assert i["key"] not in named and (i["key"].endswith("_VOL") or i.get("descriptive"))
                assert "ADDED" in i["means"] or "it is not the MOVE index" in i["means"]
        assert sum(len(SM.MODULES[k]["indicators"]) for k in SM.ORDER) == 19
        assert sum(1 for k in SM.ORDER for i in SM.MODULES[k]["indicators"] if not i.get("descriptive")) == 18

    def test_no_added_reading_uses_a_dated_contract(self):
        """A roll day is one large false return; DXY, VIX and US10Y arrive as dated contracts."""
        used = {i["candles"] for k in SM.ORDER for i in SM.MODULES[k]["indicators"] if i.get("candles")}
        assert used == {"GOLD", "SILVER", "EURUSD", "BTC", "US100"}      # SILVER: 5.270, the spot name XAGUSD is stored as

    IND = {"key": "T_VOL", "name": "test", "candles": "STRESSTEST", "calc": "return_vol", "side": "high",
           "unit": "% per day", "fresh_days": 6, "added": True}

    @pytest.fixture()
    def bars(self, client):
        from app.database import SessionLocal
        from app.models.trading import Candle

        db = SessionLocal()
        db.query(Candle).filter(Candle.symbol == "STRESSTEST").delete(synchronize_session=False)
        db.commit()

        def put(closes, last=LAST, source="mt5:test", hour=22, skip=()):
            n = len(closes)
            for i, c in enumerate(closes):
                day = last - timedelta(days=n - 1 - i)
                if day in skip:
                    continue
                ts = datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc)
                db.add(Candle(symbol="STRESSTEST", tf="1d", ts=ts, open=c, high=c, low=c, close=c, volume=1, source=source))
            db.commit()

        yield db, put
        db.rollback()
        db.query(Candle).filter(Candle.symbol == "STRESSTEST").delete(synchronize_session=False)
        db.commit()
        db.close()

    @staticmethod
    def _calm(n, wild_tail=0):
        """Closes moving 0.1 % up and down; the last `wild_tail` move 5 %."""
        out, c = [], 100.0
        for i in range(n):
            step = 0.05 if i >= n - wild_tail else 0.001
            c *= (1 + step) if i % 2 else (1 - step)
            out.append(round(c, 6))
        return out

    def test_a_calm_series_is_normal_and_names_its_source(self, bars):
        db, put = bars
        put(self._calm(400))
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["state"] == "MEASURED" and ind["word"] == "NORMAL" and ind["added"] is True
        assert ind["source"] == "candle table: STRESSTEST 1d, closed bars (mt5:test)"
        assert ind["value"] == pytest.approx(0.1, abs=0.01) and ind["n"] >= SM.MIN_N
        assert ind["detail"]["history_gaps"] == 0 and ind["detail"]["other_source_bars"] == 0

    def test_a_violent_fortnight_is_critical(self, bars):
        db, put = bars
        put(self._calm(400, wild_tail=10))
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["word"] == "CRITICAL" and ind["pct"] == 100.0 and ind["value"] > 3

    def test_a_forming_bar_is_never_read(self, bars):
        db, put = bars
        put(self._calm(400))
        today = NOW.date()
        put([500.0], last=today, hour=21)                    # opened an hour before NOW: still forming
        ind = SM._indicator(db, self.IND, NOW, {})
        # 5.269: the newest CLOSED bar opened on LAST at 22:00 and closed at NOW (8 Dec 22:00): it is dated 8 Dec,
        # the last UTC day it traded in. This line pinned `LAST` (7 Dec, the day it OPENED) until the box showed it.
        assert ind["as_of"] == NOW.date().isoformat() and ind["age_days"] == 0
        assert ind["detail"]["forming_bars"] == 1 and ind["word"] == "NORMAL"

    def test_a_hole_in_the_window_gives_no_word(self, bars):
        db, put = bars
        hole = {LAST - timedelta(days=d) for d in range(3, 11)}
        put(self._calm(400), skip=hole)
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["state"] == "GAP_IN_WINDOW" and ind["word"] is None and "hole of 9 days" in ind["why"]

    def test_an_old_hole_is_counted_not_hidden(self, bars):
        db, put = bars
        hole = {LAST - timedelta(days=d) for d in range(200, 210)}
        put(self._calm(400), skip=hole)
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["state"] == "MEASURED" and ind["detail"]["history_gaps"] == 1

    def test_two_bars_on_one_date_in_the_window_give_no_word(self, bars):
        """One feed, two stamps a day: the wrong-clock parallel series of CLAUDE.md."""
        db, put = bars
        put(self._calm(400))
        put([100.0] * 3, last=LAST - timedelta(days=2), hour=21)             # same feed, another hour
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["state"] == "GAP_IN_WINDOW" and ind["word"] is None and "two bars" in ind["why"]

    def test_old_double_days_are_counted_not_hidden(self, bars):
        db, put = bars
        put(self._calm(400))
        put([100.0] * 3, last=LAST - timedelta(days=200), hour=21)
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["state"] == "MEASURED" and ind["detail"]["double_days"] == 3

    def test_a_second_feed_is_left_out_and_counted(self, bars):
        db, put = bars
        put(self._calm(400))
        put([100.0] * 30, last=LAST - timedelta(days=5), source="mt5:other", hour=0)
        ind = SM._indicator(db, self.IND, NOW, {})
        assert ind["detail"]["candle_source"] == "mt5:test" and ind["detail"]["other_source_bars"] == 30
        assert ind["value"] == pytest.approx(0.1, abs=0.01), "the other feed's bars did not enter the reading"

    def test_stale_bars_give_no_word(self, bars):
        db, put = bars
        put(self._calm(400))
        ind = SM._indicator(db, self.IND, NOW + timedelta(days=20), {})
        assert ind["state"] == "STALE" and ind["word"] is None

    def test_too_few_bars_is_no_data(self, bars):
        db, put = bars
        put(self._calm(15))
        assert SM._indicator(db, self.IND, NOW, {})["state"] == "NO_DATA"

    def test_yield_volatility_is_in_basis_points_and_is_not_called_move(self, db):
        from app.models.trading import MacroObservation as O

        db.query(O).filter(O.series == "STRESSY").delete(synchronize_session=False)
        _put(db, "STRESSY", [4.0 + (0.05 if i % 2 else 0.0) for i in range(400)])
        ind = SM._indicator(db, {"key": "YIELD_VOL", "name": "t", "series": ["STRESSY"], "calc": "change_vol",
                                 "side": "high", "unit": "bp per day", "fresh_days": 7, "added": True}, NOW, {})
        assert ind["state"] == "MEASURED" and ind["value"] == pytest.approx(5.0, abs=0.01)
        db.query(O).filter(O.series == "STRESSY").delete(synchronize_session=False)
        db.commit()
        real = next(i for i in SM.MODULES["BONDS"]["indicators"] if i["key"] == "YIELD_VOL")
        assert "not the MOVE index" in real["means"] and real["series"] == ["DGS10"]


class TestThePage:
    """`/stress`, under EVIDENCE. Rendered with rows so every branch is entered, not grepped."""

    def test_it_is_on_the_evidence_menu(self):
        base = (ROOT / "app" / "templates" / "dash" / "_base.html").read_text()
        evidence = base.split("('EVIDENCE', [")[1].split("]),")[0]
        assert "('stress','/stress'," in evidence

    def test_a_standard_user_is_not_given_it_by_default(self):
        from app.services.access import standard_allows

        assert standard_allows("GET", "/stress") is False, "opening it to standard users is Shyam's decision"

    @pytest.mark.usefixtures("named_only")
    def test_an_empty_store_draws_six_unknowns_and_no_normal(self, admin_client, db):
        html = admin_client.get("/stress").text
        assert html.count('data-word="UNKNOWN"') == 6 and 'data-word="NORMAL"' not in html
        assert "0 of 11 indicators measured" in html and "This is not Normal" in html
        assert html.count("NO SOURCE") >= 7 and "Display only." in html

    def test_measured_rows_draw_their_word_their_numbers_and_their_holes(self, admin_client, db):
        today = datetime.now(timezone.utc).date()
        _put(db, "VIXCLS", [10.0 + i * 0.01 for i in range(300)], last=today)
        _put(db, "SOFR", [4.30] * 300, last=today - timedelta(days=40))          # stale
        _put(db, "IORB", [4.40] * 300, last=today - timedelta(days=40))
        r = admin_client.get("/stress")
        assert r.status_code == 200
        html = r.text
        assert 'data-module="EQUITIES" data-word="CRITICAL"' in html
        assert 'data-key="VIX" data-state="MEASURED"' in html and "FRED: VIXCLS" in html and "299 obs from" in html
        assert 'data-key="REPO" data-state="STALE"' in html and "a stale reading gives no word" in html
        assert 'data-key="COMEX" data-state="NO_SOURCE"' in html
        assert "added by the platform" in html and 'data-key="GOLD_VOL"' in html

    def test_the_page_changes_nothing(self, admin_client, db):
        html = admin_client.get("/stress").text
        body = html.split("🌡️ Global Stress Monitor</h1>")[1].split("</main>")[0]
        for tag in ("<form", "<button", "<input", "<select"):
            assert tag not in body, f"the Stress Monitor page holds a {tag}"

    @pytest.mark.parametrize("method", ["post", "put", "delete"])
    def test_no_write_verb_is_routed(self, admin_client, method):
        assert getattr(admin_client, method)("/stress").status_code in (403, 404, 405)


class TestItIsADisplayNotAGate:
    # v5.325 — ONE more reader, by name: `asset_reading`, the quick view's boxes 7 to 10 and the per-asset
    # reading. Shyam, 2 Jan 2027, naming this page among ten: "all come to Quick view". It prints the word as
    # CONTEXT that gives no point, and what IT may import and who may read IT is pinned in
    # tests/test_asset_reading_5325.py (no plan, gate, lane, engine or order code).
    ALLOWED = {"app/routers/api_v1.py", "app/services/sweeper.py", "app/services/stress_monitor.py",
               "app/routers/stress_page.py", "app/services/asset_reading.py"}

    def test_nothing_that_decides_imports_it(self):
        """Only the read route and the sweeper's scheduler may name the module."""
        users = set()
        for path in list((ROOT / "app").rglob("*.py")) + list((ROOT / "agents").rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            for node in ast.walk(ast.parse(path.read_text())):
                names = []
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""] + [a.name for a in node.names]
                elif isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                if any("stress_monitor" in n for n in names):
                    users.add(rel)
        assert users <= self.ALLOWED, f"stress_monitor is display only; imported by {sorted(users - self.ALLOWED)}"

    def test_the_module_imports_no_sender_and_no_engine(self):
        tree = ast.parse((ROOT / "app" / "services" / "stress_monitor.py").read_text())
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert mods <= {"__future__", "datetime", "sqlalchemy.orm", "sqlalchemy", "statistics",
                        "app.services.market_time", "app.services", "app.models.trading", "app.models.platform",
                        "app.routers.webhooks", "app.services.snapshots", "app.database", "app.config"}
