"""5.270 — STRESS MONITOR: MORE IS MEASURED, NOTHING DECIDES MORE.

Shyam, 9 Dec 2026: silver gets its own volatility, gold and silver stay
apart, silver never inherits gold's word, the gold/silver ratio is shown
as a description, COMEX stocks are investigated (not invented), every
classification carries its coverage, UNKNOWN stays UNKNOWN, the monitor
stays DISPLAY ONLY and is lightweight (history is loaded once, not per
answer). And: tests that the trading side is untouched.

What is pinned here:
  * SILVER_VOL is computed from SILVER's closed daily bars alone;
  * GOLD's word and SILVER's word are each the Metals module's shared
    indicators plus their OWN — neither reads the other's (asset-own-v1);
    a metal with no reading of its own is UNKNOWN, never gold's word;
  * GOLD_SILVER_RATIO is ranked, dated, DESCRIPTIVE: no word, in no
    coverage, behind no module's or asset's word;
  * COMEX is still NO_SOURCE with its reason; no number is made up;
  * the limits of 5.268 (percentiles, MIN_N, per-reading freshness
    limits) are the same numbers; `freshness` only NAMES the age;
  * measured and not-measured are listed apart, with a completeness;
  * the data cache: a second answer loads no row; a new bar, a repaired
    close, a re-timed bar and a bar that closes reload exactly what moved;
  * answering writes nothing, says no trade word, and no file that
    decides, sizes, gates or sends anything names the module or its route.
"""
from __future__ import annotations

import ast
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.services import stress_monitor as SM

ROOT = Path(__file__).resolve().parents[1]
PATH = "/api/v1/market/stress"
NOW = datetime(2026, 12, 8, 22, 0, tzinfo=timezone.utc)      # the bar opened 7 Dec 22:00 has just closed
LAST = date(2026, 12, 7)                                     # ... and it is the newest closed bar's open day
NAMES = ("GOLD", "SILVER", "PLATINUM")


def _calm(n: int, wild_tail: int = 0, start: float = 100.0) -> list[float]:
    """Closes moving 0.1 % up and down; the last `wild_tail` move 5 %."""
    out, c = [], start
    for i in range(n):
        step = 0.05 if i >= n - wild_tail else 0.001
        c *= (1 + step) if i % 2 else (1 - step)
        out.append(round(c, 6))
    return out


@pytest.fixture()
def metals(client, monkeypatch):
    """A clean GOLD / SILVER daily record, the Metals module alone, and an empty data cache."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()

    def wipe():
        db.query(Candle).filter(Candle.symbol.in_(NAMES), Candle.tf == "1d").delete(synchronize_session=False)
        db.commit()

    def put(symbol, closes, last=LAST, source="mt5:test", hour=22):
        n = len(closes)
        for i, c in enumerate(closes):
            day = last - timedelta(days=n - 1 - i)
            db.add(Candle(symbol=symbol, tf="1d", ts=datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc),
                          open=c, high=c, low=c, close=c, volume=1, source=source))
        db.commit()

    wipe()
    SM.clear_data_cache()
    yield db, put
    db.rollback()
    wipe()
    SM.clear_data_cache()
    db.close()


def _metals(db, now=NOW) -> dict:
    return next(m for m in SM.compute(db, now)["modules"] if m["module"] == "METALS")


def _ind(m: dict, key: str) -> dict:
    return next(i for i in m["indicators"] if i["key"] == key)


class TestSilverHasItsOwnReading:
    def test_it_is_registered_beside_gold_not_instead_of_it(self):
        inds = {i["key"]: i for i in SM.MODULES["METALS"]["indicators"]}
        assert inds["GOLD_VOL"]["candles"] == "GOLD" and inds["SILVER_VOL"]["candles"] == "SILVER"
        assert inds["GOLD_VOL"]["assets"] == ("GOLD",) and inds["SILVER_VOL"]["assets"] == ("SILVER",)
        for k in ("calc", "side", "unit", "fresh_days"):
            assert inds["SILVER_VOL"][k] == inds["GOLD_VOL"][k], k      # one method, two instruments
        assert inds["SILVER_VOL"]["calc"] == "return_vol" and SM.VOL_WINDOW == 20

    def test_xagusd_is_read_under_the_name_it_is_stored_as(self):
        from app.routers.webhooks import canonical_symbol

        assert canonical_symbol("XAGUSD") == "SILVER" and SM.module_of("SILVER") == "METALS"

    def test_silver_is_measured_from_silvers_bars_alone(self, metals):
        db, put = metals
        put("SILVER", _calm(300))
        m = _metals(db)
        s, g = _ind(m, "SILVER_VOL"), _ind(m, "GOLD_VOL")
        assert s["state"] == "MEASURED" and s["word"] == "NORMAL" and s["n"] >= SM.MIN_N
        assert s["source"].startswith("candle table: SILVER 1d, closed bars")
        assert g["state"] == "NO_DATA" and g["word"] is None           # gold has no bars: silver is still measured
        assert m["measured_keys"] == ["SILVER_VOL"]

    def test_golds_bars_do_not_move_silvers_number(self, metals):
        db, put = metals
        put("SILVER", _calm(300))
        before = _ind(_metals(db), "SILVER_VOL")
        put("GOLD", _calm(300, wild_tail=10))
        after = _ind(_metals(db), "SILVER_VOL")
        assert (after["value"], after["pct"], after["n"], after["as_of"]) == (
            before["value"], before["pct"], before["n"], before["as_of"])

    def test_the_same_closes_give_the_same_number_under_either_name(self, metals):
        db, put = metals
        closes = _calm(300, wild_tail=3)
        put("GOLD", closes)
        put("SILVER", closes)
        m = _metals(db)
        g, s = _ind(m, "GOLD_VOL"), _ind(m, "SILVER_VOL")
        assert (g["value"], g["pct"], g["n"]) == (s["value"], s["pct"], s["n"])


class TestSilverDoesNotInheritGold:
    def _answer(self, db):
        body = SM.answer(db, ["XAUUSD", "XAGUSD", "GOLD", "SILVER", "PLATINUM"], now=NOW)
        return body, {a["asked"]: a for a in body["assets"]}

    def test_gold_stressed_silver_calm(self, metals):
        db, put = metals
        put("GOLD", _calm(300, wild_tail=10))
        put("SILVER", _calm(300))
        body, a = self._answer(db)
        assert body["asset_rule"] == "asset-own-v1"
        assert a["XAUUSD"]["word"] == "CRITICAL" and a["XAUUSD"]["driver"] == "GOLD_VOL"
        assert a["XAGUSD"]["word"] == "NORMAL" and a["XAGUSD"]["driver"] == "SILVER_VOL"
        assert a["XAGUSD"]["measured_keys"] == ["SILVER_VOL"] and "GOLD_VOL" not in (
            a["XAGUSD"]["measured_keys"] + a["XAGUSD"]["missing_keys"])
        assert a["XAGUSD"]["display"] == "NORMAL (1 of 3 indicators measured)"
        assert a["XAUUSD"]["display"] == "CRITICAL (1 of 3 indicators measured)"

    def test_silver_stressed_gold_calm(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        put("SILVER", _calm(300, wild_tail=10))
        _, a = self._answer(db)
        assert a["GOLD"]["word"] == "NORMAL" and a["SILVER"]["word"] == "CRITICAL"
        assert "SILVER_VOL" not in a["GOLD"]["measured_keys"] + a["GOLD"]["missing_keys"]

    def test_silver_without_bars_is_unknown_while_gold_is_measured(self, metals):
        db, put = metals
        put("GOLD", _calm(300, wild_tail=10))
        _, a = self._answer(db)
        assert a["XAUUSD"]["word"] == "CRITICAL"
        assert a["XAGUSD"]["word"] == "UNKNOWN" and a["XAGUSD"]["display"] == "UNKNOWN (0 of 3 indicators measured)"
        assert a["XAGUSD"]["basis"] == "own" and a["XAGUSD"]["as_of"] is None

    def test_a_metal_with_no_reading_of_its_own_is_unknown_not_golds_word(self, metals):
        """Before 5.270 PLATINUM answered with gold's volatility word."""
        db, put = metals
        put("GOLD", _calm(300, wild_tail=10))
        put("SILVER", _calm(300, wild_tail=10))
        _, a = self._answer(db)
        assert a["PLATINUM"]["module"] == "METALS" and a["PLATINUM"]["basis"] == "shared"
        assert a["PLATINUM"]["word"] == "UNKNOWN" and a["PLATINUM"]["display"] == "UNKNOWN (0 of 2 indicators measured)"
        assert a["PLATINUM"]["missing_keys"] == ["COMEX", "LEASE_RATES"]

    def test_the_module_word_is_still_the_worst_of_everything_measured_in_it(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        put("SILVER", _calm(300, wild_tail=10))
        m = _metals(db)
        assert m["word"] == "CRITICAL" and m["driver"] == "SILVER_VOL"
        assert m["display"] == "CRITICAL (2 of 4 indicators measured)"
        assert m["by_asset"]["GOLD"]["word"] == "NORMAL" and m["by_asset"]["SILVER"]["word"] == "CRITICAL"
        assert m["shared"]["word"] == "UNKNOWN"

    def test_modules_without_named_readings_answer_as_before(self, metals):
        db, _ = metals
        body = SM.answer(db, ["EURUSD", "GBPUSD", "BTC", "ETH", "US100", "NVDA", "OIL", "US10Y"], now=NOW)
        by = {m["module"]: m for m in body["modules"]}
        for a in body["assets"]:
            m = by[a["module"]]
            assert m["by_asset"] is None and a["basis"] == "module"
            assert (a["word"], a["display"], a["driver"], a["as_of"]) == (m["word"], m["display"], m["driver"], m["as_of"])


class TestTheRatioDescribesAndDecidesNothing:
    def test_it_is_ranked_dated_and_wordless(self, metals):
        db, put = metals
        put("GOLD", [2000.0 + i for i in range(300)])
        put("SILVER", [25.0] * 300)
        m = _metals(db)
        r = _ind(m, "GOLD_SILVER_RATIO")
        assert r["state"] == "DESCRIPTIVE" and r["descriptive"] is True and r["word"] is None
        assert r["value"] == round(2299.0 / 25.0, 6) and r["pct"] == 100.0 and r["n"] == 299
        assert r["as_of"] == "2026-12-08" and r["age_days"] == 0 and r["freshness"] == "FRESH"
        assert r["source"].startswith("candle table: GOLD over SILVER 1d, closed bars")

    def test_it_is_in_no_coverage_and_behind_no_word(self, metals):
        db, put = metals
        put("GOLD", [2000.0 + i * 20 for i in range(300)])
        put("SILVER", [25.0] * 300)
        m = _metals(db)
        assert m["descriptive"] == ["GOLD_SILVER_RATIO"]
        assert m["indicators_total"] == 4 and "GOLD_SILVER_RATIO" not in m["measured_keys"] + m["missing_keys"]
        assert all(b["key"] != "GOLD_SILVER_RATIO" for b in m["blind"])
        assert m["driver"] != "GOLD_SILVER_RATIO"
        for c in list(m["by_asset"].values()) + [m["shared"]]:
            assert "GOLD_SILVER_RATIO" not in c["measured_keys"] + c["missing_keys"] and c["driver"] != "GOLD_SILVER_RATIO"

    def test_a_record_ratio_changes_no_word(self, metals):
        """Both metals quieter today than in their record, the ratio at its highest ever: every word stays NORMAL."""
        db, put = metals
        silver, c = [], 25.0
        for i in range(300):
            step = 0.01 if i < 250 else 0.001                        # a loud past, a quiet present
            c *= (1 + step) if i % 2 else (1 - step)
            silver.append(c)
        put("SILVER", silver)
        put("GOLD", [80.0 * s * 1.0005 ** i for i, s in enumerate(silver)])      # the ratio climbs every single day
        m = _metals(db)
        r = _ind(m, "GOLD_SILVER_RATIO")
        assert r["state"] == "DESCRIPTIVE" and r["pct"] == 100.0 and r["word"] is None
        assert (m["word"], m["by_asset"]["GOLD"]["word"], m["by_asset"]["SILVER"]["word"]) == ("NORMAL",) * 3
        assert m["driver"] in ("GOLD_VOL", "SILVER_VOL")

    def test_only_days_both_metals_have_a_bar_are_used(self, metals):
        db, put = metals
        put("GOLD", [2000.0] * 300)
        put("SILVER", [25.0] * 290, last=LAST - timedelta(days=5))      # silver's newest five days are missing
        r = _ind(_metals(db), "GOLD_SILVER_RATIO")
        assert r["as_of"] == (LAST - timedelta(days=4)).isoformat()      # the newest day BOTH have (dated by its close)
        assert r["detail"]["one_sided_days"] == 10 and r["n"] == 289

    def test_no_common_day_is_no_data(self, metals):
        db, put = metals
        put("GOLD", [2000.0] * 30)
        r = _ind(_metals(db), "GOLD_SILVER_RATIO")
        assert r["state"] == "NO_DATA" and r["value"] is None and "both GOLD and SILVER" in r["why"]

    def test_two_feeds_give_no_ratio(self, metals):
        db, put = metals
        put("GOLD", [2000.0] * 300, source="mt5:one")
        put("SILVER", [25.0] * 300, source="mt5:two")
        r = _ind(_metals(db), "GOLD_SILVER_RATIO")
        assert r["state"] == "NO_DATA" and r["value"] is None and "different feeds" in r["why"]
        assert r["detail"]["mixed_feeds"] is True

    def test_a_stale_or_short_ratio_says_so(self, metals):
        db, put = metals
        put("GOLD", [2000.0] * 100)
        put("SILVER", [25.0] * 100)
        assert _ind(_metals(db), "GOLD_SILVER_RATIO")["state"] == "NOT_ENOUGH_HISTORY"
        late = _ind(_metals(db, NOW + timedelta(days=30)), "GOLD_SILVER_RATIO")
        assert late["state"] == "STALE" and late["freshness"] == "STALE" and late["pct"] is None

    def test_one_descriptive_reading_exists_and_it_is_this_one(self):
        descr = [i["key"] for k in SM.ORDER for i in SM.MODULES[k]["indicators"] if i.get("descriptive")]
        assert descr == ["GOLD_SILVER_RATIO"]


class TestComexIsInvestigatedNotInvented:
    def test_it_is_still_no_source_with_its_reason(self, metals):
        db, _ = metals
        c = _ind(_metals(db), "COMEX")
        assert c["state"] == "NO_SOURCE" and c["value"] is None and c["pct"] is None and c["word"] is None
        assert "registered / eligible" in c["name"] and "NOT WITNESSED" in c["why"] and str(SM.MIN_N) in c["why"]

    def test_no_code_fetches_cme(self):
        src = (ROOT / "app" / "services" / "stress_monitor.py").read_text()
        assert "cmegroup" not in src.lower() and "Silver_stocks" not in src


class TestTheOldRulesAreTheSameNumbers:
    def test_thresholds_and_limits(self):
        assert (SM.ELEVATED_PCT, SM.CRITICAL_PCT, SM.MIN_N, SM.HISTORY_YEARS, SM.VOL_WINDOW, SM.GAP_DAYS) == (
            90.0, 99.0, 250, 10, 20, 5)
        assert SM.RULE == "stress-monitor-v1" and SM.WORD_RULE == "stress-rule-v1"
        limits = {i["key"]: i["fresh_days"] for k in SM.ORDER for i in SM.MODULES[k]["indicators"] if i.get("fresh_days")}
        assert limits == {"GOLD_VOL": 6, "SILVER_VOL": 6, "GOLD_SILVER_RATIO": 6, "EURUSD_VOL": 6, "REPO": 7,
                          "YIELD_VOL": 7, "BTC_VOL": 3, "SPREADS": 12, "WTI_VOL": 12, "VIX": 7, "CREDIT_SPREADS": 7,
                          "US100_VOL": 6}

    @pytest.mark.parametrize("age,fresh,state", [(0, "FRESH", "MEASURED"), (1, "FRESH", "MEASURED"),
                                                  (2, "AGING", "MEASURED"), (6, "AGING", "MEASURED"),
                                                  (7, "STALE", "STALE")])
    def test_freshness_names_the_age_and_moves_no_limit(self, metals, age, fresh, state):
        db, put = metals
        put("SILVER", _calm(300))
        s = _ind(_metals(db, NOW + timedelta(days=age)), "SILVER_VOL")
        assert (s["age_days"], s["freshness"], s["state"]) == (age, fresh, state)
        assert (s["word"] is None) == (state == "STALE")

    def test_a_stale_reading_is_missing_not_measured(self, metals):
        db, put = metals
        put("SILVER", _calm(300, wild_tail=10))
        m = _metals(db, NOW + timedelta(days=7))
        assert m["word"] == "UNKNOWN" and "SILVER_VOL" in m["missing_keys"] and m["measured_keys"] == []
        assert m["by_asset"]["SILVER"]["word"] == "UNKNOWN"


class TestCoverageStandsBesideEveryWord:
    def test_modules_assets_and_shared_all_carry_it(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        body = SM.answer(db, ["GOLD", "SILVER", "PLATINUM", "EURUSD", "NOSUCH"], now=NOW)
        pat = re.compile(r"^(NORMAL|ELEVATED|CRITICAL|UNKNOWN) \(\d+ of \d+ indicators measured\)$")
        for m in body["modules"]:
            assert pat.match(m["display"]), m["display"]
            for c in list((m["by_asset"] or {}).values()) + ([m["shared"]] if m["shared"] else []):
                assert pat.match(c["display"]), c["display"]
            assert sorted(m["measured_keys"] + m["missing_keys"]) == sorted(
                i["key"] for i in m["indicators"] if not i["descriptive"])
            c = m["completeness"]
            assert c["measured"] == m["measured"] == len(m["measured_keys"]) and c["of"] == m["indicators_total"]
            assert c["fresh"] + c["aging"] == c["measured"] and c["pct"] == round(100.0 * c["measured"] / c["of"], 1)
        for a in body["assets"]:
            if a["module"]:
                assert pat.match(a["display"]), a["display"]
                assert a["completeness"]["of"] == len(a["measured_keys"]) + len(a["missing_keys"])
            else:
                assert a["word"] == "UNKNOWN" and a["completeness"] is None

    def test_nothing_measured_is_unknown_never_normal(self, metals):
        db, _ = metals
        m = _metals(db)
        assert m["word"] == "UNKNOWN" and m["measured"] == 0 and m["completeness"]["pct"] == 0.0
        assert m["display"] == "UNKNOWN (0 of 4 indicators measured)"
        assert all(c["word"] == "UNKNOWN" for c in list(m["by_asset"].values()) + [m["shared"]])

    def test_no_field_of_5269_is_gone(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        body = SM.answer(db, ["GOLD"], now=NOW)
        assert {"rule", "word_rule", "words", "thresholds", "means", "authority", "computed_at", "cache_s", "modules",
                "measured", "indicators_total", "coverage", "assets"} <= set(body)
        assert {"module", "label", "word", "text", "display", "driver", "measured", "indicators_total", "coverage",
                "as_of", "blind", "indicators"} <= set(body["modules"][0])
        assert {"key", "name", "state", "word", "source", "series", "why", "value", "unit", "as_of", "age_days",
                "fresh_days", "pct", "n", "history_from", "side", "calc", "means", "fetch", "added",
                "detail"} <= set(body["modules"][0]["indicators"][0])
        assert {"asked", "stored_as", "module", "word", "text", "display", "coverage", "driver", "as_of",
                "why"} <= set(body["assets"][0])


class TestHistoryIsLoadedOnceNotPerAnswer:
    def _run(self, db, now=NOW):
        before = dict(SM.stats)
        m = _metals(db, now)
        return m, {k: SM.stats[k] - before[k] for k in SM.stats}

    def test_a_second_answer_loads_no_row(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        put("SILVER", _calm(300))
        first, cold = self._run(db)
        second, warm = self._run(db)
        assert cold["rows_loaded"] >= 600 and cold["candle_loads"] >= 2
        assert warm["rows_loaded"] == 0 and warm["candle_loads"] == 0 and warm["series_loads"] == 0
        assert warm["values_built"] == 0 and warm["probes"] > 0
        assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)

    def test_gold_is_read_once_though_two_readings_use_it(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        put("SILVER", _calm(300))
        _, cold = self._run(db)
        assert cold["candle_loads"] == 2 + 3     # GOLD and SILVER once each (vol + ratio share them); EURUSD, BTC, US100

    def test_a_new_bar_reloads_that_name_only(self, metals):
        db, put = metals
        put("GOLD", _calm(300))
        put("SILVER", _calm(299), last=LAST - timedelta(days=1))
        self._run(db)
        put("SILVER", [101.0])                                     # silver's bar of 7 Dec 22:00 arrives, already closed
        m, d = self._run(db)
        assert d["candle_loads"] == 1 and d["rows_loaded"] == 300 and d["values_built"] == 2    # SILVER_VOL and the ratio
        assert _ind(m, "SILVER_VOL")["as_of"] == "2026-12-08"
        _, d = self._run(db)
        assert d["rows_loaded"] == 0

    def test_a_new_utc_date_reloads_once_then_is_quiet_again(self, metals):
        """The ten-year window is counted from today's date, so the first answer of a UTC day loads again. Named,
        not hidden: it is once a day per worker, the same day the new daily bar arrives."""
        db, put = metals
        put("GOLD", _calm(300))
        self._run(db)
        _, first = self._run(db, NOW + timedelta(hours=3))         # 9 Dec 01:00
        _, second = self._run(db, NOW + timedelta(hours=4))
        assert first["candle_loads"] == 5 and second["rows_loaded"] == 0

    def test_a_repaired_close_is_seen(self, metals):
        from app.models.trading import Candle

        db, put = metals
        put("SILVER", _calm(300))
        a = _ind(self._run(db)[0], "SILVER_VOL")
        row = db.query(Candle).filter(Candle.symbol == "SILVER", Candle.tf == "1d").order_by(Candle.ts.desc()).first()
        row.close = row.close * 1.2
        db.commit()
        m, d = self._run(db)
        assert d["candle_loads"] == 1 and _ind(m, "SILVER_VOL")["value"] != a["value"]

    def test_a_re_timed_bar_is_seen(self, metals):
        """A shifted clock moves a bar and leaves every close and the row count as they were."""
        from app.models.trading import Candle

        db, put = metals
        put("SILVER", _calm(300))
        self._run(db)
        row = (db.query(Candle).filter(Candle.symbol == "SILVER", Candle.tf == "1d").order_by(Candle.ts.asc()).first())
        row.ts = row.ts - timedelta(days=40)
        db.commit()
        _, d = self._run(db)
        assert d["candle_loads"] == 1

    def test_a_forming_bar_that_closes_is_seen_without_any_row_changing(self, metals):
        db, put = metals
        put("SILVER", _calm(300))
        put("SILVER", [150.0], last=LAST + timedelta(days=1))      # opened 8 Dec 22:00, closes 9 Dec 22:00
        before = datetime(2026, 12, 9, 21, 59, tzinfo=timezone.utc)
        m, _ = self._run(db, before)
        assert _ind(m, "SILVER_VOL")["as_of"] == "2026-12-08" and _ind(m, "SILVER_VOL")["detail"]["forming_bars"] == 1
        m, d = self._run(db, before + timedelta(minutes=1))        # the same UTC date, one minute later: it has closed
        assert d["candle_loads"] == 1 and _ind(m, "SILVER_VOL")["as_of"] == "2026-12-09"
        assert _ind(m, "SILVER_VOL")["detail"]["forming_bars"] == 0

    def test_a_cached_copy_is_never_handed_out_to_be_changed(self, metals):
        db, put = metals
        put("SILVER", _calm(300))
        m, _ = self._run(db)
        _ind(m, "SILVER_VOL")["detail"]["forming_bars"] = 99
        m2, _ = self._run(db)
        assert _ind(m2, "SILVER_VOL")["detail"]["forming_bars"] == 0


class TestTheTradingSideIsUntouched:
    """The monitor reads; nothing that decides, sizes, gates or sends reads the monitor."""

    # v5.325 — ONE more reader, by name: `asset_reading`, the quick view's boxes 7 to 10 and the per-asset
    # reading. Shyam, 2 Jan 2027, naming this page among ten: "all come to Quick view". It prints the word as
    # CONTEXT that gives no point, and what IT may import and who may read IT is pinned in
    # tests/test_asset_reading_5325.py (no plan, gate, lane, engine or order code).
    ALLOWED = {"app/routers/api_v1.py", "app/services/sweeper.py", "app/services/stress_monitor.py",
               "app/routers/stress_page.py", "app/services/asset_reading.py"}
    WORDS = re.compile(r"stress_monitor|market/stress|GOLD_SILVER_RATIO|SILVER_VOL|asset-own-v1|stress-monitor-v1")

    def test_no_other_source_file_names_the_module_its_route_or_its_readings(self):
        """Text, not imports: a string, a getattr or a URL would be found too."""
        hits = []
        for top in ("app", "agents", "stockhunter", "cryptohunter", "scripts"):
            base = ROOT / top
            if not base.exists():
                continue
            for path in base.rglob("*.py"):
                rel = path.relative_to(ROOT).as_posix()
                if rel not in self.ALLOWED and self.WORDS.search(path.read_text(errors="replace")):
                    hits.append(rel)
        assert hits == [], f"the Stress Monitor is display only; named in {hits}"

    def test_the_only_templates_that_show_it_are_the_page_and_the_menu(self):
        hits = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app" / "templates").rglob("*.html")
                      if re.search(r"stress_monitor|market/stress|stress-module|p\.asset_rule", p.read_text()))
        assert hits == ["app/templates/dash/stress.html"]

    def test_the_module_imports_no_engine_no_desk_no_sender(self):
        tree = ast.parse((ROOT / "app" / "services" / "stress_monitor.py").read_text())
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        for word in ("desk", "lane", "engine", "risk", "executor", "dispatch", "notify", "order", "signal", "strategy"):
            assert not any(word in m.lower() for m in mods), (word, mods)
            assert not any(word in n.lower() for n in names), (word, names)

    def test_answering_writes_nothing(self, metals):
        from sqlalchemy import event

        from app.database import engine

        db, put = metals
        put("GOLD", _calm(300, wild_tail=10))
        put("SILVER", _calm(300))
        seen: list[str] = []

        def spy(conn, cursor, statement, parameters, context, executemany):
            seen.append(statement.lstrip().split(None, 1)[0].upper())

        event.listen(engine, "before_cursor_execute", spy)
        try:
            SM.answer(db, ["XAUUSD", "XAGUSD", "BTC", "US100"], now=NOW)
            assert not db.new and not db.dirty and not db.deleted
        finally:
            event.remove(engine, "before_cursor_execute", spy)
        assert seen and set(seen) <= {"SELECT"}, set(seen)

    def test_the_answer_says_no_trade_word(self, metals):
        db, put = metals
        put("GOLD", _calm(300, wild_tail=10))
        put("SILVER", _calm(300))
        body = SM.answer(db, ["XAUUSD", "XAGUSD", "PLATINUM"], now=NOW)
        text = json.dumps({k: v for k, v in body.items() if k not in ("authority",)})
        for word in ("BUY", "SELL", "LONG", "SHORT", "ENTRY", "ENTER", "EXIT", "LOT", "SIZE", "BLOCK", "ALLOW", "GATE"):
            assert not re.search(rf"\b{word}\b", text), word
        for a in body["assets"]:
            assert set(a) == {"asked", "stored_as", "module", "word", "text", "display", "coverage", "driver", "as_of",
                              "why", "basis", "measured_keys", "missing_keys", "completeness"}
        assert "DISPLAY ONLY" in body["authority"] and "not a signal" in body["authority"]

    def test_the_route_is_get_only_and_still_read_only(self, user_client):
        h = {"X-Brain-Secret": "test-brain-secret"}       # conftest's test value
        r = user_client.get(PATH + "?symbols=XAUUSD,XAGUSD", headers=h)
        assert r.status_code == 200 and r.json()["read_only"] is True and r.json()["asset_rule"] == "asset-own-v1"
        for verb in ("post", "put", "delete", "patch"):
            assert getattr(user_client, verb)(PATH, headers=h).status_code == 405


class TestThePageShowsThemApart:
    def test_measured_missing_and_descriptive_are_three_groups(self, admin_client, metals):
        db, put = metals
        put("GOLD", [2000.0 + i for i in range(300)], last=datetime.now(timezone.utc).date() - timedelta(days=2))
        put("SILVER", _calm(300, start=25.0), last=datetime.now(timezone.utc).date() - timedelta(days=2))
        html = admin_client.get("/stress").text
        assert html.count('data-group="measured"') == 6 and html.count('data-group="missing"') == 6
        assert html.count('data-group="descriptive"') == 1
        metals_part = html.split('<h2 class="mt-6 text-sm font-black text-white">Metals')[1].split("<h2")[0]
        g = {k: metals_part.index(f'data-group="{k}"') for k in ("measured", "missing", "descriptive")}
        at = {k: metals_part.index(f'data-key="{k}"') for k in ("SILVER_VOL", "GOLD_VOL", "COMEX", "GOLD_SILVER_RATIO")}
        assert g["measured"] < at["GOLD_VOL"] < g["missing"] and g["measured"] < at["SILVER_VOL"] < g["missing"]
        assert g["missing"] < at["COMEX"] < g["descriptive"] < at["GOLD_SILVER_RATIO"]
        assert 'data-key="GOLD_SILVER_RATIO" data-state="DESCRIPTIVE"' in html and "descriptive — no word" in html
        assert 'data-asset="GOLD"' in html and 'data-asset="SILVER"' in html and 'data-asset="*"' in html
        assert "about SILVER only" in html and "stress-complete" in html and 'data-fresh="' in html
        assert "asset-own-v1" in html

    def test_the_page_still_holds_no_control(self, admin_client, metals):
        html = admin_client.get("/stress").text
        body = html.split("🌡️ Global Stress Monitor</h1>")[1].split("</main>")[0]
        for tag in ("<form", "<button", "<input", "<select"):
            assert tag not in body
