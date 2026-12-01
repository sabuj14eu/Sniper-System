"""v5.162 — STOCK HUNTER, Phase 1: a separate, non-executable research
scanner for US stocks (docs/STOCK_HUNTER_PLAN.md).

What is tested is mostly what it must NOT do: reach an executor, alert
on stale data, alert twice, alert outside the regular session, exceed
the cap, resend an unsure delivery, or claim a threshold is validated.
Every scan here runs the deterministic synthetic market (no network).
"""
from __future__ import annotations

import ast
import pathlib
import re
from datetime import date, datetime, timedelta, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG = ROOT / "stockhunter"


def _day(k: int = 0) -> date:
    """The k-th TRADING day after Tue 2026-10-20 (weekends and holidays skipped)."""
    from stockhunter.clock import is_trading_day

    d = date(2026, 10, 20)
    while k > 0:
        d += timedelta(days=1)
        if is_trading_day(d):
            k -= 1
    return d


def _now(day_offset: int = 0, hour_et: int = 15, minute: int = 35) -> datetime:
    """A regular-session instant on a trading day."""
    from stockhunter.clock import ET

    d = _day(day_offset)
    return datetime(d.year, d.month, d.day, hour_et, minute, tzinfo=ET).astimezone(timezone.utc)


def _settings(**kw):
    from stockhunter.settings import StockHunterSettings

    base = dict(telegram_bot_token="operator-token", telegram_chat_id="100", provider="synthetic", daily_cap=15,
                alert_on_synthetic=True)   # the tests exercise the outbox on the synthetic market
    base.update(kw)
    return StockHunterSettings(**base)


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _scan(db, provider, now, settings=None):
    from stockhunter.scanner import run_scan

    return run_scan(db, provider, now, settings or _settings())


# ── laws ────────────────────────────────────────────────────────────────

def test_the_package_cannot_reach_an_executor():
    """AST walk: no import of the bridge, the webhooks, the reporters; no
    network client outside the provider adapter; no order vocabulary."""
    banned_imports = ("app.services.bridge", "app.routers.webhooks", "app.routers", "agents", "tools")
    banned_text = ("dispatch(", "place_order", "executor_client", "mt5.", ":5001", ":8080", "/webhook", "FeatureFlag")
    for py in PKG.rglob("*.py"):
        src = py.read_text()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for n in names:
                for b in banned_imports:
                    assert not (n == b or n.startswith(b + ".")), (py.name, n)
                if n.startswith("httpx"):
                    assert py.name in ("massive.py", "alpaca.py", "edgar.py"), (py.name, "httpx only in a vendor adapter")
        for b in banned_text:
            assert b not in src, (py.name, b)
    # no model column for an order
    from stockhunter import models

    for cls in (models.ShSignal, models.ShCandidate, models.ShAlert):
        cols = {c.name for c in cls.__table__.columns}
        for bad in ("lots", "volume_lots", "order_id", "ticket", "account_id", "dispatch"):
            assert bad not in cols, (cls.__name__, bad)
    assert models.ShSignal.__table__.columns["executable"].default.arg is False


def _flat_routes(app):
    """This FastAPI wraps an included router as _IncludedRouter; walk into it."""
    out = []
    for r in app.routes:
        inner = getattr(r, "original_router", None)
        out.extend(getattr(inner, "routes", []) if inner is not None else [r])
    return out


def test_api_is_get_only_and_pages_have_no_executor_controls(client):
    from app.main import app

    seen = 0
    for route in _flat_routes(app):
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", set()) or set()
        if path.startswith("/api/v1/stocks"):
            seen += 1
            assert methods <= {"GET", "HEAD"}, (path, methods)
        if path.startswith("/stocks") or path.startswith("/admin/stocks"):
            for bad in ("reset", "unlock", "restart", "execute", "order", "dispatch"):
                assert bad not in path, path
    assert seen >= 10


def test_dockerfile_ships_the_package_and_its_config():
    text = (ROOT / "Dockerfile").read_text()
    assert re.search(r"^\s*COPY\s+stockhunter\s", text, re.M)
    assert re.search(r"^\s*COPY\s+config\s", text, re.M)
    assert (ROOT / "config" / "stock_hunter.yaml").exists()
    assert (ROOT / "config" / "stock_universe.yaml").exists()


def test_config_is_untested_and_a_hand_flipped_flag_is_refused(tmp_path):
    from stockhunter.config import ConfigError, load_thresholds

    cfg = load_thresholds()
    assert cfg["validated"] is False
    assert all(f["validated"] is False for f in cfg["families"].values())
    bad = tmp_path / "x.yaml"
    bad.write_text("rule: x\nvalidated: true\nfamilies: {}\n")
    with pytest.raises(ConfigError):
        load_thresholds(str(bad))


def test_synthetic_prices_are_never_alerted_by_default(client):
    """Fabricated prices are shown, labelled, and never sent (5.163)."""
    from stockhunter.models import ShAlert, ShSignal
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    now = _now(9)
    run = _scan(db, SyntheticProvider(now=now), now, _settings(alert_on_synthetic=False))
    assert run.status == "COMPLETE" and run.counts["qualified"] >= 1
    sigs = db.query(ShSignal).filter(ShSignal.session_date == _day(9)).all()
    assert sigs and all(not s_.alert_eligible and "synthetic" in s_.alert_block_reason for s_ in sigs)
    assert db.query(ShAlert).filter(ShAlert.cap_day == _day(9)).count() == 0
    db.close()


def test_massive_adapter_keeps_the_key_out_of_the_url_and_names_a_rejected_key():
    import httpx

    from stockhunter.provider.base import ProviderError
    from stockhunter.provider.massive import MassiveProvider

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.startswith("/v3/reference/tickers"):
            return httpx.Response(401, json={"status": "ERROR"})
        return httpx.Response(200, json={"market": "open", "serverTime": "2026-10-20T15:35:00-04:00"})

    p = MassiveProvider("sekrit-key", client=httpx.Client(transport=httpx.MockTransport(handler)))
    p.market_status()
    with pytest.raises(ProviderError) as exc:
        p.tickers()
    assert exc.value.kind == "AUTH" and "rejected" in exc.value.detail
    for req in seen:
        assert "sekrit-key" not in str(req.url)
        assert req.headers["authorization"] == "Bearer sekrit-key"
    with pytest.raises(ProviderError):
        MassiveProvider("")


def test_alpaca_adapter_free_feed_batches_pages_and_keeps_secrets_in_headers():
    """5.165 — the FREE provider. Mock transport: no network."""
    import json

    import httpx

    from stockhunter.clock import calendar_state, two_witnesses
    from stockhunter.provider.alpaca import AlpacaProvider
    from stockhunter.provider.base import ProviderError

    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        path, q = req.url.path, dict(req.url.params)
        if path == "/v2/clock":
            return httpx.Response(200, json={"is_open": False, "timestamp": "2026-10-20T17:05:00-04:00"})
        if path == "/v2/assets":
            return httpx.Response(200, json=[
                {"symbol": "NVDA", "name": "NVIDIA Corporation Common Stock", "exchange": "NASDAQ", "tradable": True},
                {"symbol": "ARKK", "name": "ARK Innovation ETF", "exchange": "ARCA", "tradable": True},
                {"symbol": "SPY", "name": "SPDR S&P 500 ETF Trust", "exchange": "ARCA", "tradable": True},
                {"symbol": "DEAD", "name": "Delisted Co", "exchange": "NYSE", "tradable": False},
            ])
        if path == "/v2/stocks/bars":
            assert q["timeframe"] in ("5Min", "1Day") and q["feed"] == "sip" and q["adjustment"] == "split"
            # the Basic plan withholds the last 15 minutes: every request must end at least 16 min ago
            end = datetime.fromisoformat(q["end"].replace("Z", "+00:00"))
            assert end <= datetime.now(timezone.utc) - timedelta(minutes=16), q["end"]
            syms = q["symbols"].split(",")
            assert len(syms) <= 200
            if q["timeframe"] == "1Day":
                # a daily request must start at midnight New York of its first day (Alpaca stamps 04:00 NY)
                st = datetime.fromisoformat(q["start"].replace("Z", "+00:00"))
                from stockhunter.clock import to_et
                assert (to_et(st).hour, to_et(st).minute) == (0, 0), q["start"]
            if q["timeframe"] == "1Day" and len(syms) > 2:
                from stockhunter.clock import to_et

                # the provider's "today" is the New York date of its clipped end (5.173: this mock used the
                # UTC date and failed between 20:00 and 24:00 New York)
                from stockhunter.clock import ET

                today_et = to_et(datetime.now(timezone.utc) - timedelta(minutes=16))
                today = today_et.strftime("%Y-%m-%d")
                # a daily bar is stamped at midnight NEW YORK, which is 04:00Z in summer and 05:00Z in winter — never a fixed hour
                today_bar = today_et.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                return httpx.Response(200, json={"bars": {s_: [
                    {"t": "2026-10-19T04:00:00Z", "o": 9, "h": 10, "l": 9, "c": 10.0, "v": 900},
                    {"t": today_bar, "o": 10, "h": 11, "l": 9.5, "c": 10.5 + i, "v": 1000}] for i, s_ in enumerate(syms)},
                    "next_page_token": None})
            if q.get("page_token") == "p2":
                return httpx.Response(200, json={"bars": {"B": [{"t": "2026-10-20T13:35:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 7}]},
                                                 "next_page_token": None})
            return httpx.Response(200, json={"bars": {"A": [{"t": "2026-10-20T13:30:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 5, "vw": 1.4, "n": 3}]},
                                             "next_page_token": "p2"})
        return httpx.Response(404)

    p = AlpacaProvider("key-id", "sekrit", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s_: None)
    assert p.delay_min == 15 and p.clip_min == 16 and p.prefers_many and p.feed == "sip"
    ms = p.market_status()
    assert ms.market == "closed-or-extended"
    cal = calendar_state(_now(0, hour_et=17, minute=5))
    assert two_witnesses(cal, ms.market)["state"] == "AFTER_MARKET"       # confirms "not regular"; the calendar names the tier
    assert two_witnesses(calendar_state(_now(0)), ms.market)["state"] == "UNKNOWN"   # contradicts REGULAR
    refs = {t.symbol: t for t in p.tickers()}
    assert refs["NVDA"].type == "CS" and refs["NVDA"].exchange == "XNAS"
    assert refs["ARKK"].type == "ETF?" and refs["SPY"].type == "ETF?" and "DEAD" not in refs
    snaps = p.snapshot_all([f"S{i}" for i in range(230)])
    assert len(snaps) == 230 and snaps[3].price == 13.5 and snaps[3].prev_close == 10.0 and snaps[3].day_volume == 1000
    assert snaps[3].price_ts is None            # no latest-trade on the Basic plan: freshness comes from the survivor's own 5m bars
    bars = p.aggregates_many(["A", "B"], "5m", datetime.now(timezone.utc) - timedelta(hours=8), datetime.now(timezone.utc))
    assert len(bars["A"]) == 1 and len(bars["B"]) == 1 and bars["A"][0].vwap == 1.4
    for req in seen:
        assert "sekrit" not in str(req.url) and "key-id" not in str(req.url)
        assert req.headers["apca-api-secret-key"] == "sekrit" and req.headers["apca-api-key-id"] == "key-id"
    with pytest.raises(ProviderError):
        AlpacaProvider("", "")
    with pytest.raises(ProviderError):
        AlpacaProvider("k", "s", feed="nope")
    # a rejected credential is AUTH, named
    bad = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403))), sleep=lambda s_: None)
    with pytest.raises(ProviderError) as exc:
        bad.tickers()
    assert exc.value.kind == "AUTH"


def test_universe_is_rebuilt_when_the_provider_changes(client):
    """5.166 — the day's list remembers who built it."""
    from stockhunter.config import load_universe_rule
    from stockhunter.models import ShUniverse
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.universe import build_universe

    db = _db()
    d = _day(11)
    a = SyntheticProvider(now=_now(11))
    info = build_universe(db, a, d, load_universe_rule())
    assert info["existing"] is False and info["built_by"].endswith("@synthetic")
    assert build_universe(db, a, d, load_universe_rule())["existing"] is True
    b = SyntheticProvider(now=_now(11))
    b.name = "alpaca-pretend"
    info = build_universe(db, b, d, load_universe_rule())
    assert info["existing"] is False and info["replaced_rows_of_another_provider"] > 0
    assert {r.rule for r in db.query(ShUniverse).filter_by(session_date=d).all()} == {"universe-v1@alpaca-pretend"}
    # a list with zero admitted symbols is a failed build and is rebuilt (5.169)
    db.query(ShUniverse).filter_by(session_date=d).update({"admitted": False}, synchronize_session=False)
    db.commit()
    info = build_universe(db, b, d, load_universe_rule())
    assert info["existing"] is False and info["admitted"] > 0
    db.close()


def test_synthetic_rows_are_labelled_test_data(user_client, client):
    r = user_client.get("/stocks")
    assert "TEST DATA" in r.text


# ── the clock ───────────────────────────────────────────────────────────

def test_calendar_rules_2026_and_dst():
    from stockhunter.clock import (calendar_state, is_early_close, is_trading_day, nyse_holidays, session_bounds,
                                   two_witnesses)

    h = nyse_holidays(2026)
    for d in (date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
              date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)):
        assert d in h, d
    assert is_early_close(date(2026, 11, 27))
    assert not is_trading_day(date(2026, 10, 17))        # Saturday
    assert is_trading_day(date(2026, 10, 20))
    # 09:30 New York is 13:30 UTC in summer and 14:30 UTC in winter — never a fixed pair
    assert session_bounds(date(2026, 7, 14))[0].hour == 13
    assert session_bounds(date(2026, 1, 14))[0].hour == 14
    cal = calendar_state(_now())
    assert cal.state == "REGULAR" and cal.session_date == date(2026, 10, 20)
    assert calendar_state(_now(hour_et=8, minute=30)).state == "PRE_MARKET"
    assert calendar_state(_now(hour_et=17)).state == "AFTER_MARKET"
    assert calendar_state(_now(hour_et=22)).state == "CLOSED"
    assert two_witnesses(cal, "open")["agree"] is True
    w = two_witnesses(cal, "closed")
    assert w["state"] == "UNKNOWN" and "disagree" in w["reason"]
    assert two_witnesses(cal, None)["state"] == "UNKNOWN"


# ── one cycle ───────────────────────────────────────────────────────────

def test_a_cycle_ranks_candidates_with_evidence_and_refuses_bad_data(client):
    from stockhunter.models import ShCandidate, ShSignal, ShUniverse
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    now = _now(0)
    run = _scan(db, SyntheticProvider(now=now), now)
    assert run.status == "COMPLETE", run.reason
    assert run.tier == "REGULAR" and run.witness["agree"] is True
    assert run.witness["feed"]["SPY"]["state"] == "LIVE"
    assert run.counts["qualified"] >= 2
    rows = {(c.symbol, c.family): c for c in db.query(ShCandidate).filter_by(run_id=run.run_id).all()}
    for c in rows.values():
        assert c.data_ts is not None and c.freshness in ("LIVE", "STALE", "UNKNOWN")
        assert c.evidence.get("rule") == "stock_hunter-v1"
        assert c.evidence["bars"]["source"] == "synthetic"
        if c.status == "QUALIFIED":
            fam = c.evidence["family"]
            assert fam["passed"] and all(k["passed"] for k in fam["conditions"])
            assert all("value" in k and "threshold" in k for k in fam["conditions"])
            assert c.entry and c.sl and c.tp1 and c.tp2 and c.rr >= 1.5
            assert c.evidence["levels"]["from_bars"]["trigger_bar_ts"]
            assert c.signal_id and c.signal_id.startswith("SH-20261020-")
    stale = [c for c in rows.values() if c.symbol == "STALE"]
    assert stale and stale[0].status == "STALE_DATA" and "min old" in stale[0].reject_reason
    broke = [c for c in rows.values() if c.symbol == "BROKE"]
    assert broke and broke[0].status == "REJECTED" and "bar integrity" in broke[0].reject_reason
    # one setup per symbol and direction
    q = [c for c in rows.values() if c.status == "QUALIFIED"]
    assert len({(c.symbol, c.direction) for c in q}) == len(q)
    # the universe excluded what the rule says, with the reason
    uni = {u.symbol: u for u in db.query(ShUniverse).filter_by(session_date=date(2026, 10, 20)).all()}
    assert uni["ETFXX"].admitted is False and "common stocks only" in uni["ETFXX"].reason
    assert uni["THINN"].admitted is False and "dollar volume" in uni["THINN"].reason
    assert uni["CHEAP"].admitted is False and "min price" in uni["CHEAP"].reason
    assert uni["SPY"].witness is True and uni["SPY"].admitted is False
    assert uni["ALPHA"].admitted is True
    sig = db.query(ShSignal).filter(ShSignal.session_date == date(2026, 10, 20)).first()
    assert sig.executable is False and sig.system == "stockhunter" and sig.provider_delay_min == 15
    assert sig.alert_eligible is True
    db.close()


def test_a_stale_witness_qualifies_nothing(client):
    from stockhunter.models import ShAlert, ShCandidate, ShProviderEvent
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    now = _now(1)
    run = _scan(db, SyntheticProvider(now=now, stale_witness=True), now)
    assert run.status == "STALE" and "witness" in run.reason
    assert db.query(ShCandidate).filter_by(run_id=run.run_id).count() == 0
    assert db.query(ShAlert).filter(ShAlert.cap_day == _day(1)).count() == 0
    assert db.query(ShProviderEvent).filter_by(run_id=run.run_id, kind="WITNESS_STALE").count() == 1
    db.close()


def test_disagreeing_clocks_skip_the_cycle(client):
    from stockhunter.models import ShCandidate, ShProviderEvent
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    now = _now(2)
    run = _scan(db, SyntheticProvider(now=now, market_override="closed"), now)
    assert run.status == "SKIPPED" and "disagree" in run.reason
    assert db.query(ShCandidate).filter_by(run_id=run.run_id).count() == 0
    assert db.query(ShProviderEvent).filter_by(run_id=run.run_id, kind="WITNESS_DISAGREE").count() == 1
    run2 = _scan(db, SyntheticProvider(now=now, market_override="unavailable"), now)
    assert run2.status == "SKIPPED" and "unavailable" in run2.reason
    db.close()


def test_extended_hours_scan_and_display_but_never_alert(client):
    from stockhunter.alerts import enqueue
    from stockhunter.models import ShAlert, ShSignal, ShSignalEvent
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    now = _now(3, hour_et=17, minute=5)            # AFTER_MARKET
    run = _scan(db, SyntheticProvider(now=now), now)
    assert run.tier == "AFTER_MARKET" and run.status in ("COMPLETE", "STALE")
    assert run.counts.get("alerts", {}).get("pending", 0) == 0
    # a signal that is display-only writes no outbox row even when asked
    sig = ShSignal(signal_id="SH-TEST-DISPLAY-ONLY", symbol="X", family="BREAKOUT_RVOL", direction="BUY",
                   session_date=_day(3), session_tier="PRE_MARKET", qualified_at=now, trigger_level=1,
                   entry=1, sl=0.9, tp1=1.1, tp2=1.2, rr=2, r_value=0.1, price_at_qualify=1, alert_eligible=False,
                   alert_block_reason="extended hours — display only (decision 3)", evidence={})
    db.add(sig)
    db.flush()
    ev = ShSignalEvent(signal_id=sig.signal_id, seq=1, kind="NEW")
    db.add(ev)
    db.flush()
    out = enqueue(db, sig, ev, now, _settings())
    assert out["skipped"] == 1 and out["pending"] == 0
    assert db.query(ShAlert).filter_by(signal_id=sig.signal_id).count() == 0
    db.close()


# ── the outbox ──────────────────────────────────────────────────────────

def test_three_cycles_never_duplicate_an_alert(client):
    from stockhunter.models import ShAlert, ShSignal
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    s = _settings()
    p = SyntheticProvider(now=_now(5))
    for i in range(3):
        now = _now(5) + timedelta(minutes=5 * i)
        p.now = now
        run = _scan(db, p, now, s)
        assert run.status == "COMPLETE", run.reason
    sigs = db.query(ShSignal).filter(ShSignal.session_date == _day(5)).all()
    assert sigs, "the synthetic market must qualify at least one setup"
    for sg in sigs:
        new_rows = db.query(ShAlert).filter_by(signal_id=sg.signal_id, kind="NEW", recipient="operator").all()
        assert len(new_rows) == 1, sg.signal_id
    # the same (signal, seq, recipient) can never be inserted twice
    from sqlalchemy.exc import IntegrityError

    a = db.query(ShAlert).first()
    db.add(ShAlert(signal_id=a.signal_id, event_seq=a.event_seq, kind=a.kind, recipient=a.recipient, text="dup"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()
    db.close()


def test_delivery_sends_once_records_and_backs_off(client):
    from stockhunter.alerts import deliver
    from stockhunter.models import ShAlert

    db = _db()
    s = _settings()
    now = _now(5) + timedelta(minutes=20)
    # only the rows DUE at this instant: another test's alerts, created on a later day, wait their turn (5.175)
    pending = db.query(ShAlert).filter(ShAlert.status == "PENDING", ShAlert.next_attempt_at <= now).count()
    assert pending >= 1
    sent = []

    def ok_send(token, chat, text):
        sent.append((token, chat, text))
        return True

    out = deliver(db, now, s, send=ok_send)
    assert out["sent"] == pending
    for token, chat, text in sent:
        assert token == "operator-token" and chat == "100"
        assert "NON-EXECUTABLE" in text and "Signal SH-" in text and "SL" in text and "TP2" in text
        assert ("Entry" in text) or ("entry" in text)          # NEW says Entry; a follow-up repeats the levels
        assert "thresholds UNTESTED" in text
    assert deliver(db, now, s, send=ok_send)["sent"] == 0          # nothing left, nothing resent
    # a failing send backs off three times, then is FAILED for good
    row = ShAlert(signal_id="SH-TEST-BACKOFF", event_seq=1, kind="NEW", recipient="operator", text="x",
                  status="PENDING", next_attempt_at=now, cap_day=_day(5))
    db.add(row)
    db.commit()
    calls = []
    for i in range(4):
        deliver(db, now + timedelta(hours=i), s, send=lambda *a: calls.append(a) or False)
    db.refresh(row)
    assert row.status == "FAILED" and row.attempts == 4 and len(calls) == 4   # one send + three retries
    db.close()


def test_a_crash_between_send_and_commit_is_unknown_never_resent(client):
    from stockhunter.alerts import deliver
    from stockhunter.models import ShAlert

    db = _db()
    now = _now(6)
    row = ShAlert(signal_id="SH-TEST-STUCK", event_seq=1, kind="NEW", recipient="operator", text="x", status="SENDING",
                  sending_since=now - timedelta(minutes=10), attempts=1, cap_day=_day(6))
    db.add(row)
    db.commit()
    calls = []
    deliver(db, now, _settings(), send=lambda *a: calls.append(a) or True)
    db.refresh(row)
    assert row.status == "UNKNOWN" and "not resent" in row.last_error
    # other PENDING rows may be delivered in this pass (test order varies); the stuck one never is
    assert all(a[2] != "x" for a in calls)
    db.close()


def test_the_cap_holds_at_15_and_the_operator_is_exempt(client):
    from app.models.platform import TelegramSettings
    from app.models.user import User
    from app.security import encrypt_secret
    from stockhunter.models import ShAlert, ShSignal, ShSubscription
    from stockhunter.provider.synthetic import SyntheticProvider

    db = _db()
    user = db.query(User).filter_by(phone="+10000000001").first()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    tg.bot_token_enc, tg.chat_id, tg.verified = encrypt_secret("user-token"), "42", True
    sub = db.query(ShSubscription).filter_by(user_id=user.id).first() or ShSubscription(user_id=user.id)
    sub.enabled, sub.max_per_day = True, 99           # 99 asked; 15 is the ceiling
    db.add(sub)
    db.commit()
    now = _now(7)
    run = _scan(db, SyntheticProvider(now=now, extra_breakouts=22), now)
    assert run.status == "COMPLETE", run.reason
    day = _day(7)
    n_sigs = db.query(ShSignal).filter(ShSignal.session_date == day, ShSignal.alert_eligible.is_(True)).count()
    assert n_sigs >= 1          # 5.175: most synthetic breakouts are MISSED (price past the entry) — by design
    # 5.175: three NEW setups per day across the WHOLE scanner, the operator included; the rest CAPPED, visible
    # (the 4-signal case is in tests/test_stock_hunter_5175.py)
    op = db.query(ShAlert).filter(ShAlert.cap_day == day, ShAlert.recipient == "operator", ShAlert.kind == "NEW")
    assert op.count() == n_sigs and op.filter(ShAlert.status == "PENDING").count() == min(n_sigs, 3)
    assert op.filter(ShAlert.status == "CAPPED").count() == max(0, n_sigs - 3)
    mine = db.query(ShAlert).filter(ShAlert.cap_day == day, ShAlert.user_id == user.id, ShAlert.kind == "NEW")
    assert mine.filter(ShAlert.status == "PENDING").count() == min(n_sigs, 3)
    assert mine.filter(ShAlert.status == "CAPPED").count() == max(0, n_sigs - 3)
    db.close()


# ── lifecycle and outcomes ──────────────────────────────────────────────

class _B:
    def __init__(self, ts, o, h, l, c):
        self.ts, self.open, self.high, self.low, self.close = ts, o, h, l, c


def test_lifecycle_judges_from_closed_bars_stop_first(client):
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.signals import advance

    db = _db()
    now = _now(8)
    sig = ShSignal(signal_id="SH-TEST-LIFE", symbol="T", family="BREAKOUT_RVOL", direction="BUY",
                   session_date=_day(8), qualified_at=now - timedelta(hours=1), trigger_level=100.0,
                   entry=100.1, sl=99.1, tp1=101.1, tp2=102.1, rr=2.0, r_value=1.0, price_at_qualify=100.2,
                   evidence={}, alert_eligible=True, entry_state="TRIGGERED", triggered_at=now - timedelta(hours=1))
    db.add(sig)
    db.add(ShSignalEvent(signal_id=sig.signal_id, seq=1, kind="NEW"))
    db.commit()
    t = now - timedelta(minutes=50)
    ev = advance(db, sig, [_B(t, 100.2, 101.2, 100.0, 101.0)], "r", now, False)
    assert ev.kind == "TP1" and sig.tp1_reached and sig.status == "ACTIVE"
    ev = advance(db, sig, [_B(t + timedelta(minutes=5), 101.0, 102.5, 99.0, 100.0)], "r", now, False)
    assert ev.kind == "COMPLETED" and sig.result_r is None and "AMBIGUOUS" in sig.status_reason   # 5.178: stop AND target in one bar
    sig2 = ShSignal(signal_id="SH-TEST-LIFE2", symbol="T", family="BREAKOUT_RVOL", direction="SELL",
                    session_date=_day(8), qualified_at=now - timedelta(hours=1), trigger_level=50.0,
                    entry=49.9, sl=50.9, tp1=48.9, tp2=47.9, rr=2.0, r_value=1.0, price_at_qualify=49.8,
                    evidence={}, alert_eligible=True, entry_state="TRIGGERED", triggered_at=now - timedelta(hours=1))
    db.add(sig2)
    db.add(ShSignalEvent(signal_id=sig2.signal_id, seq=1, kind="NEW"))
    db.commit()
    ev = advance(db, sig2, [_B(t, 49.8, 50.3, 49.7, 50.2)], "r", now, False)
    assert ev.kind == "INVALIDATED" and "back through" in sig2.status_reason
    sig3 = ShSignal(signal_id="SH-TEST-LIFE3", symbol="T", family="BREAKOUT_RVOL", direction="BUY",
                    session_date=_day(8), qualified_at=now - timedelta(hours=1), trigger_level=10.0,
                    entry=10.1, sl=9.6, tp1=10.6, tp2=11.1, rr=2.0, r_value=0.5, price_at_qualify=10.15,
                    evidence={}, alert_eligible=True, entry_state="TRIGGERED", triggered_at=now - timedelta(hours=1))
    db.add(sig3)
    db.add(ShSignalEvent(signal_id=sig3.signal_id, seq=1, kind="NEW"))
    db.commit()
    ev = advance(db, sig3, [_B(t, 10.15, 10.3, 10.05, 10.2)], "r", now, True)
    assert ev.kind == "EXPIRED" and sig3.result_r == pytest.approx(0.2, abs=1e-6)
    db.commit()
    db.close()


def test_outcomes_come_from_stored_closed_bars(client):
    from stockhunter.models import ShOutcome, ShSignal
    from stockhunter.outcomes import compute_outcomes

    db = _db()
    now = _now(5) + timedelta(hours=3)
    out = compute_outcomes(db, now)
    assert out["computed"] >= 1
    sig = db.query(ShSignal).filter(ShSignal.session_date == _day(5), ShSignal.symbol == "ALPHA").first()
    if sig is not None:
        o = db.query(ShOutcome).filter_by(signal_id=sig.signal_id).first()
        assert o is not None and o.status in ("partial", "complete", "pending")
        if o.bars_used:
            assert o.mae_r is not None and o.mfe_r is not None
    db.close()


# ── pages and API ───────────────────────────────────────────────────────

PAGES = ["/stocks", "/stocks?direction=BUY&sort=rvol&order=asc&min_rvol=1&status=QUALIFIED,MISSED",
         "/stocks?q=ALPHA&confirmed=1", "/stocks/signals", "/stocks/signals?status=ACTIVE&days=30",
         "/stocks/alerts", "/stocks/cards", "/stocks/settings", "/stocks/performance", "/stocks/universe",
         "/stocks/universe?admitted=no", "/stocks/runs"]


def test_every_page_renders_and_says_what_it_is(user_client):
    for path in PAGES:
        r = user_client.get(path)
        assert r.status_code == 200, (path, r.status_code)
        assert "NON-EXECUTABLE" in r.text, path
    r = user_client.get("/stocks")
    assert "UNTESTED" in r.text and "ordering only" in r.text.lower()
    r = user_client.get("/stocks/performance")
    assert "UNVALIDATED RESEARCH" in r.text and "n&lt;20" in r.text or "LUCK" in r.text
    # a signal detail page and a candidate detail page, from the rows the cycles wrote
    from stockhunter.models import ShCandidate, ShSignal

    db = _db()
    sig = db.query(ShSignal).filter(ShSignal.symbol == "ALPHA").first()
    cand = db.query(ShCandidate).filter(ShCandidate.status == "QUALIFIED").first()
    db.close()
    r = user_client.get(f"/stocks/signal/{sig.signal_id}")
    assert r.status_code == 200 and "Evidence at qualification" in r.text and "Timeline" in r.text
    r = user_client.get(f"/stocks/candidate/{cand.run_id}/{cand.symbol}/{cand.family}")
    assert r.status_code == 200 and "Value seen" in r.text
    assert user_client.get("/stocks/signal/SH-NOPE").status_code == 200
    assert "No such signal" in user_client.get("/stocks/signal/SH-NOPE").text


def test_settings_save_is_audited_and_cannot_raise_the_cap(user_client):
    from app.models.user import AuditLog, User
    from stockhunter.models import ShSubscription

    r = user_client.post("/stocks/settings", data={"enabled": "on", "dir_BUY": "on", "fam_BREAKOUT_RVOL": "on",
                                                   "min_score": "40", "max_per_day": "99"}, follow_redirects=False)
    assert r.status_code == 302
    db = _db()
    user = db.query(User).filter_by(phone="+10000000001").first()
    sub = db.query(ShSubscription).filter_by(user_id=user.id).first()
    assert sub.enabled and sub.directions == ["BUY"] and sub.families == ["BREAKOUT_RVOL"] and sub.max_per_day == 15
    assert db.query(AuditLog).filter_by(user_id=user.id, action="stock_hunter_subscription").count() >= 1
    db.close()
    assert "Saved" in user_client.get("/stocks/settings?msg=Saved").text


def test_admin_page_renders(admin_client):
    r = admin_client.get("/admin/stocks")
    assert r.status_code == 200 and "Heartbeats" in r.text and "Provider" in r.text
    r = admin_client.post("/admin/stocks/config/reload", follow_redirects=False)
    assert r.status_code == 302 and "loaded" in r.headers["location"]


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "stock-hunter-test", "permissions": ""},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    return {"Authorization": f"Bearer {key}"}


def test_api_contract(user_client, api):
    paths = ["/api/v1/stocks/health", "/api/v1/stocks/runs", "/api/v1/stocks/candidates",
             "/api/v1/stocks/candidates?direction=SELL&sort=rvol&status=QUALIFIED,MISSED&limit=5",
             "/api/v1/stocks/signals", "/api/v1/stocks/signals?days=30&status=ACTIVE,COMPLETED",
             "/api/v1/stocks/alerts", "/api/v1/stocks/universe", "/api/v1/stocks/universe?admitted=no",
             "/api/v1/stocks/config", "/api/v1/stocks/performance"]
    for p in paths:
        r = user_client.get(p, headers=api)
        assert r.status_code == 200, (p, r.text[:200])
        j = r.json()
        assert j["executable"] is False and j["system"] == "stockhunter" and "provider_delay_min" in j, p
        assert j["rule"] == "stock_hunter-v1"
    j = user_client.get("/api/v1/stocks/candidates", headers=api).json()
    assert j["total"] >= 1 and j["run"]["status"] == "COMPLETE"
    row = j["candidates"][0]
    for k in ("freshness", "data_ts", "levels", "evidence", "status", "score_label", "session_tier"):
        assert k in row, k
    assert row["score_label"] == "ORDERING ONLY"
    sid = user_client.get("/api/v1/stocks/signals", headers=api).json()["signals"][0]["signal_id"]
    d = user_client.get(f"/api/v1/stocks/signals/{sid}", headers=api).json()["signal"]
    assert d["events"][0]["kind"] == "NEW" and d["executable"] is False and "evidence" in d
    o = user_client.get(f"/api/v1/stocks/signals/{sid}/outcomes", headers=api).json()
    assert "outcome" in o
    run_id = j["run"]["run_id"]
    r = user_client.get(f"/api/v1/stocks/runs/{run_id}", headers=api).json()
    assert "top_reject_reasons" in r
    det = user_client.get(f"/api/v1/stocks/candidates/{run_id}/{row['symbol']}/{row['family']}", headers=api).json()
    assert det["candidate"]["evidence"]["family"]["conditions"]
    cfg = user_client.get("/api/v1/stocks/config", headers=api).json()
    assert cfg["thresholds"]["validated"] is False
    assert all("UNTESTED" in f["label"] for f in cfg["thresholds"]["families"].values())
    perf = user_client.get("/api/v1/stocks/performance", headers=api).json()
    assert perf["validation"].startswith("UNVALIDATED RESEARCH")
    assert perf["total"]["evidence_label"] in ("LUCK — n<20", "EARLY — judge at ~100", "SAMPLE OK")
    # the alerts endpoint is the caller's own ledger: never the operator's rows
    al = user_client.get("/api/v1/stocks/alerts", headers=api).json()
    assert all(a["recipient"] != "operator" for a in al["alerts"])
    assert al["cap"]["cap"] <= 15 and al["cap"]["resets"] == "midnight America/New_York"
    assert user_client.get("/api/v1/stocks/health").status_code in (401, 403)
    assert user_client.get("/api/v1/stocks/signals/SH-NOPE", headers=api).status_code == 404


def test_health_is_a_heartbeat_read_model(client):
    from stockhunter.health import service_health

    db = _db()
    h = service_health(db, _now(0) + timedelta(minutes=3), _settings())
    assert h["jobs"]["scan"]["state"] in ("LIVE", "STALE")
    assert h["state"] in ("LIVE", "STALE", "UNKNOWN", "IDLE")
    h2 = service_health(db, _now(0) + timedelta(days=40), _settings())
    assert h2["jobs"]["scan"]["state"] in ("STALE", "IDLE")
    db.close()
