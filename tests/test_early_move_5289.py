"""v5.289 — the Asset Radar (`early-move-v1`).

What is held here is mostly what the radar must NOT do: call an unmeasured asset QUIET, list a stale reading as
attention, state a direction it did not measure, ring Telegram twice for one change, ring for everything after a
restart, or reach anything that trades.
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.services import early_move as em

T0 = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)      # a Monday
NOW = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


class Bar:
    def __init__(self, ts, o, h, l, c, v=100.0):
        self.ts, self.open, self.high, self.low, self.close, self.volume = ts, o, h, l, c, v


def series(n=400, price=100.0, step=0.5, seed=1, volume=100.0):
    """A random walk of 15m bars ending one bar before NOW."""
    rnd = random.Random(seed)
    start = NOW - timedelta(minutes=15 * n)
    out, p = [], price
    for i in range(n):
        o = p
        c = o + rnd.uniform(-step, step)
        out.append(Bar(start + timedelta(minutes=15 * i), o, max(o, c) + rnd.uniform(0, step / 2),
                       min(o, c) - rnd.uniform(0, step / 2), c, volume))
        p = c
    return out


def squeeze(bars, k=40, width=0.01):
    """Make the last k bars tiny: a coil."""
    p = bars[-k - 1].close
    for b in bars[-k:]:
        b.open, b.close, b.high, b.low = p, p + width / 4, p + width, p - width
        p = b.close
    return bars


def ev(asset, key):
    return next(e for e in asset["evidence"] if e["key"] == key)


# ── UNKNOWN is never QUIET ──────────────────────────────────────────────────────────────────────────────────

def test_too_few_bars_is_unknown_not_quiet():
    a = em.measure("GOLD", series(150), None, NOW)
    assert a["state"] == em.UNKNOWN and a["rank"] == -1 and "fewer than 200" in a["reason"]


def test_stale_bars_are_unknown_whatever_they_say():
    a = em.measure("GOLD", squeeze(series(400)), None, NOW, fresh=False)
    assert a["state"] == em.UNKNOWN and "stale" in a["reason"]
    b = em.board({"GOLD": a}, NOW)
    assert b["assets"] == [] and b["attention"] == [] and b["unknown"][0]["symbol"] == "GOLD"


def test_a_fault_in_one_asset_is_a_reason_not_a_crash():
    a = em.measure("GOLD", [object()] * 300, None, NOW)
    assert a["state"] == em.UNKNOWN and (a["reason"].startswith("fault") or "fault" in a["reason"])


# ── the evidence ────────────────────────────────────────────────────────────────────────────────────────────

def test_a_coil_is_compression_and_a_normal_walk_is_not():
    coil = em.measure("GOLD", squeeze(series(400)), None, NOW)
    assert ev(coil, "compression")["on"] is True
    walk = em.measure("GOLD", series(400, seed=7), None, NOW)
    assert ev(walk, "compression")["on"] in (False, None)


def test_proximity_needs_an_untaken_level_and_says_not_measured_without_one():
    sat = datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)                 # WEEKEND-labelled: no Asia range
    bars = [Bar(sat + timedelta(minutes=15 * i), 100, 100.1, 99.9, 100) for i in range(100)]
    assert em.asia_range(bars) is None
    day = {"hi": 100.3, "lo": 90.0, "ts": bars[80].ts - timedelta(days=1)}  # the day ended at bar 80
    near = em._proximity(bars, 1.0, day)
    assert near["on"] is True and near["level_name"] == "prior-day high" and near["dist_atr"] == 0.3
    assert near["side"] == "above"
    bars[90].high = 100.4                                                    # traded through after the day closed
    gone = em._proximity(bars, 1.0, day)
    assert gone["on"] is False and gone["level_name"] == "prior-day low"     # the only untaken level is 10 ATR away
    bars[91].low = 89.0
    assert "already been traded through" in em._proximity(bars, 1.0, day)["text"]
    # no day candle and no completed Asia range: NOT MEASURED, never "nothing nearby"
    assert em._proximity(bars, 1.0, None)["on"] is None


def test_the_asia_range_is_the_last_completed_run_only():
    start = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
    bars = [Bar(start + timedelta(minutes=15 * i), 100, 100.5, 99.5, 100) for i in range(60)]   # 00:00 → 15:00
    got = em.asia_range(bars)
    assert got is not None and got["hi"] == 100.5 and got["lo"] == 99.5
    assert em.asia_range(bars[:20]) is None                  # still inside Asia: the range is not complete


def test_equal_highs_are_found_and_a_traded_through_level_is_not():
    bars = [Bar(T0 + timedelta(minutes=15 * i), 100, 100.2, 99.8, 100) for i in range(96)]
    for i in (30, 60):                                       # two swing highs at the same price
        bars[i].high = 101.0
    b = em._buildup(bars, atr=1.0)
    assert b["on"] is True and "equal highs ×2" in b["text"] and b["level"] == 101.0
    bars[80].high = 101.5                                    # price traded through them
    assert em._buildup(bars, atr=1.0)["on"] is False


def test_momentum_reads_tick_volume_and_says_when_none_is_stored():
    bars = series(400, seed=5)
    for b in bars[-4:]:
        b.volume = 300.0
    m = em.measure("GOLD", bars, None, NOW)
    assert ev(m, "momentum")["on"] is True and ev(m, "momentum")["vol_ratio"] == 3.0
    none = em.measure("GOLD", series(400, seed=5, volume=0.0), None, NOW)
    assert "tick volume not stored" in ev(none, "momentum")["text"]


# ── the states ──────────────────────────────────────────────────────────────────────────────────────────────

def _asset(on=(), moving=False, s_lean=None, m_lean=None):
    evs = [em._ev(k, k in on, "t", **({"lean": s_lean} if k == "structure" else {"lean": m_lean} if k == "momentum" else {}))
           for k in em.EVIDENCE_ORDER if k != "cross"]
    return {"symbol": "SILVER", "group": "METALS", "state": em.QUIET, "rank": 0, "reason": "", "bars": 400,
            "bar_ts": NOW.isoformat(), "moving": moving, "move_dir": "UP" if moving else None,
            "move_why": "3.0 ATR in 8 bars (p95 of its own baseline)", "direction": None, "direction_note": "",
            "evidence": evs, "n_on": 0, "price": 30.0, "change_pct": 1.0, "atr": 0.1, "summary": ""}


def test_the_state_ladder():
    assert em.decide(_asset(), [])["state"] == em.QUIET
    assert em.decide(_asset(on=("compression",)), [])["state"] == em.QUIET
    assert em.decide(_asset(on=("compression", "structure")), [])["state"] == em.EARLY
    assert em.decide(_asset(on=("compression", "proximity")), [])["state"] == em.BREAKOUT
    assert em.decide(_asset(on=("buildup", "structure", "momentum")), [])["state"] == em.PREPARING
    assert em.decide(_asset(on=("compression", "proximity"), moving=True), [])["state"] == em.MOVING


def test_trend_alone_is_not_early_evidence():
    """Structure and momentum without a coil, a level or resting liquidity is a trend, not a preparation."""
    assert em.decide(_asset(on=("structure", "momentum")), [])["state"] == em.QUIET
    gold = {"symbol": "GOLD", "moving": True, "move_dir": "UP"}
    assert em.decide(_asset(on=("structure", "momentum")), [gold])["state"] == em.QUIET


def test_a_related_mover_is_cross_asset_evidence():
    gold = {"symbol": "GOLD", "moving": True, "move_dir": "DOWN"}
    a = em.decide(_asset(on=("compression",)), [gold])
    assert ev(a, "cross")["on"] is True and "GOLD moving down" in ev(a, "cross")["text"] and a["state"] == em.EARLY
    assert ev(em.decide(_asset(moving=True), [gold]), "cross")["on"] is False


def test_direction_is_never_guessed():
    assert em.decide(_asset(on=("compression", "structure"), s_lean="DOWN"), [])["direction"] == "DOWN"
    clash = em.decide(_asset(on=("compression", "structure", "momentum"), s_lean="DOWN", m_lean="UP"), [])
    assert clash["direction"] is None and "disagree" in clash["direction_note"]
    none = em.decide(_asset(on=("compression", "proximity")), [])
    assert none["direction"] is None and "unconfirmed" in none["direction_note"]
    # momentum alone does not name a direction
    assert em.decide(_asset(on=("compression", "momentum"), m_lean="UP"), [])["direction"] is None


def test_a_real_impulse_reads_moving_with_its_measured_sign():
    bars = series(400, seed=11, step=0.2)
    p = bars[-9].close
    for b in bars[-8:]:
        b.open, b.close, b.high, b.low = p, p + 1.5, p + 1.6, p - 0.05
        p = b.close
    a = em.decide(em.measure("DOT", bars, None, NOW), [])
    assert a["state"] == em.MOVING and a["direction"] == "UP" and "already moving up" in a["summary"]
    assert a["change_pct"] is not None and a["change_pct"] > 0


def test_the_board_lists_assets_not_drivers_and_related_is_by_group():
    assert em.group_of("GOLD") == "METALS" and em.group_of("DOT") == "CRYPTO" and em.group_of("EURUSD") == "FX"
    assert em.group_of("US100") == "INDICES" and em.group_of("DXY") == "MACRO"
    uni = ["GOLD", "SILVER", "DXY", "BTC", "DOT", "US100", "VIX"]
    assert em.related("SILVER", uni) == ["GOLD", "DXY"] and em.related("US100", uni) == ["VIX"]
    assert set(em.related("DOT", uni)) == {"BTC", "DXY"}
    dxy = {**_asset(moving=True), "symbol": "DXY", "group": "MACRO"}
    b = em.board({"SILVER": _asset(on=("compression",)), "DXY": dxy}, NOW)
    assert [a["symbol"] for a in b["assets"]] == ["SILVER"] and b["attention"] == ["SILVER"]
    assert ev(b["assets"][0], "cross")["on"] is True


# ── the transition rule, the memory and Telegram ────────────────────────────────────────────────────────────

def _b(state, symbol="SILVER", as_of="x", **kw):
    a = em.decide(_asset(), [])
    a.update(symbol=symbol, state=state, rank=em.RANK[state], **kw)
    if state == em.UNKNOWN:
        return {"as_of": as_of, "assets": [], "unknown": [{"symbol": symbol, "reason": "stale", "bar_ts": None}]}
    return {"as_of": as_of, "assets": [a], "unknown": []}


@pytest.fixture()
def db(client):
    from app.database import SessionLocal
    from app.models.platform import Notification, SystemSetting

    s = SessionLocal()
    s.query(SystemSetting).filter_by(key=em.MEM_KEY).delete()
    s.query(Notification).filter_by(type="early_move").delete()
    s.commit()
    yield s
    s.query(SystemSetting).filter_by(key=em.MEM_KEY).delete()
    s.query(Notification).filter_by(type="early_move").delete()
    s.commit()
    s.close()


def _sent(db):
    from app.models.platform import Notification

    return db.query(Notification).filter_by(type="early_move").count()


def _recipients(db):
    from app.models.user import User

    return db.query(User).filter_by(is_banned=False, is_suspended=False, approval_status="APPROVED").count()


def test_the_first_pass_after_a_deploy_rings_for_nothing(db):
    r = em.reconcile(db, _b(em.MOVING), NOW)
    assert r["seeded"] is True and r["alerts"] == 0 and _sent(db) == 0
    # and the second pass, unchanged, still rings for nothing
    assert em.reconcile(db, _b(em.MOVING), NOW + timedelta(minutes=2))["alerts"] == 0 and _sent(db) == 0


def test_entering_an_alert_state_rings_once_and_the_cooldown_holds(db):
    n = _recipients(db)
    assert n >= 1
    em.reconcile(db, _b(em.QUIET), NOW)
    assert em.reconcile(db, _b(em.EARLY), NOW + timedelta(minutes=15))["alerts"] == 0      # below the alert rank
    assert em.reconcile(db, _b(em.PREPARING), NOW + timedelta(minutes=30))["alerts"] == 1
    assert _sent(db) == n
    em.reconcile(db, _b(em.QUIET), NOW + timedelta(minutes=45))
    # back to PREPARING inside the cooldown: silent
    assert em.reconcile(db, _b(em.PREPARING), NOW + timedelta(minutes=60))["alerts"] == 0 and _sent(db) == n
    # an ESCALATION inside the cooldown rings
    assert em.reconcile(db, _b(em.MOVING), NOW + timedelta(minutes=75))["alerts"] == 1 and _sent(db) == 2 * n
    # a step DOWN never rings
    assert em.reconcile(db, _b(em.PREPARING), NOW + timedelta(minutes=90))["alerts"] == 0
    # after the cooldown the same state may ring again
    em.reconcile(db, _b(em.QUIET), NOW + timedelta(minutes=100))
    late = NOW + timedelta(minutes=75 + em.COOLDOWN_MIN + 30)
    assert em.reconcile(db, _b(em.PREPARING), late)["alerts"] == 1
    feed = em._mem_load(db)["feed"]
    assert [f["to"] for f in feed if f["telegram"]] == [em.PREPARING, em.MOVING, em.PREPARING]
    assert all(f["price"] == 30.0 for f in feed)


def test_coming_back_from_unknown_is_silent(db):
    em.reconcile(db, _b(em.QUIET), NOW)
    em.reconcile(db, _b(em.UNKNOWN), NOW + timedelta(minutes=15))
    assert em.reconcile(db, _b(em.MOVING), NOW + timedelta(minutes=30))["alerts"] == 0 and _sent(db) == 0


def test_the_daily_cap_stops_the_messages_and_says_so(db, monkeypatch):
    monkeypatch.setattr(em, "MAX_ALERTS_PER_DAY", 1)
    em.reconcile(db, {"as_of": "a", "unknown": [], "assets": _b(em.QUIET, "GOLD")["assets"] + _b(em.QUIET, "BTC")["assets"]}, NOW)
    two = {"as_of": "b", "unknown": [], "assets": _b(em.MOVING, "GOLD")["assets"] + _b(em.MOVING, "BTC")["assets"]}
    r = em.reconcile(db, two, NOW + timedelta(minutes=15))
    assert r["alerts"] == 1 and r["capped"] == 1
    assert sum(1 for f in em._mem_load(db)["feed"] if f["capped"]) == 1


def test_the_message_says_what_it_is(db):
    a = em.decide(_asset(on=("compression", "proximity"), s_lean="DOWN"), [])
    title, body = em.format_alert(a)
    assert "SILVER" in title and em.BREAKOUT in title
    assert "ATTENTION ONLY — not a signal, not an order" in body and "Evidence 2/6" in body
    moving = em.decide(_asset(moving=True), [])
    assert "This is not early" in em.format_alert(moving)[1]


def test_the_event_is_appended_and_listed_on_the_settings_page(user_client):
    from app.models.platform import NOTIFICATION_TYPES, TELEGRAM_EVENTS

    # 5.322 appended "investment_plan" after it (append-only): nothing before it moved
    assert TELEGRAM_EVENTS[-2:] == ["early_move", "investment_plan"] and "early_move" in NOTIFICATION_TYPES
    assert TELEGRAM_EVENTS.index("sensor_watch") == TELEGRAM_EVENTS.index("early_move") - 1          # append-only
    assert "Asset Radar" in user_client.get("/telegram").text


# ── the read routes and the strip ───────────────────────────────────────────────────────────────────────────

def test_a_stale_radar_lists_no_attention(db, monkeypatch):
    b = {**em.board({"SILVER": _asset(on=("compression", "proximity"))}, NOW), "snap_age_s": 10 * em.SNAP_TTL_S}
    monkeypatch.setattr(em.SNAP, "cached", lambda _db, max_age_s=None: b)
    v = em.view(db)
    assert v["radar_state"] == "STALE" and v["attention"] == [] and em.strip(db)["attention"] == []
    assert em.sweep(db) == {"state": "radar stale — nothing reconciled"}
    b["snap_age_s"] = 5
    assert em.view(db)["radar_state"] == "LIVE" and em.strip(db)["attention"][0]["symbol"] == "SILVER"


def test_no_radar_yet_is_said_not_shown_as_empty(db, monkeypatch):
    monkeypatch.setattr(em.SNAP, "cached", lambda _db, max_age_s=None: None)
    v = em.view(db)
    assert v["radar_state"] in ("COLD", "COMPUTING", "FAILED", "FRESH") and v["assets"] == []
    assert em.sweep(db) == {"state": "no radar yet"}


def test_the_routes_need_a_login_or_a_key_and_change_nothing(client, user_client, db):
    assert client.get("/early-move.json", follow_redirects=False).status_code in (302, 303, 307, 401)
    assert client.get("/api/v1/market/early-move").status_code == 401
    before = em._mem_load(db)
    j = user_client.get("/early-move.json")
    assert j.status_code == 200
    d = j.json()
    assert d["rule"] == "early-move-v1" and {"attention", "feed", "radar_state", "measured", "unknown"} <= set(d)
    page = user_client.get("/early-move")
    assert page.status_code == 200 and "Asset Radar" in page.text and "Attention only" in page.text
    r = user_client.post("/api-access/keys/new", data={"label": "radar-5289", "permissions": ""}, follow_redirects=False)
    key = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    api = client.get("/api/v1/market/early-move", headers=key)
    assert api.status_code == 200 and api.json()["rule"] == "early-move-v1" and "thresholds" in api.json()
    db.expire_all()
    assert em._mem_load(db) == before, "a read route wrote the radar's memory"
    assert _sent(db) == 0, "a read route sent a message"


def test_every_dashboard_page_carries_the_strip(user_client):
    for path in ("/dashboard", "/radar"):
        text = user_client.get(path).text
        assert 'id="bb-radar"' in text and "/early-move.json" in text
    assert "/early-move" in user_client.get("/dashboard").text


def test_the_radar_from_the_database_runs_and_a_sweep_survives(db):
    em._MEASURE_CACHE.clear()
    b = em.build(db)
    assert b["rule"] == "early-move-v1" and isinstance(b["assets"], list) and isinstance(b["unknown"], list)
    for a in b["assets"]:
        assert a["state"] in em.RANK and len(a["evidence"]) == 6
    out = em.sweep(db)
    assert "fault" not in out


def test_the_radar_reaches_nothing_that_trades():
    """Iron Rule 1: the module reads candles and writes one memory row and notifications. Nothing else."""
    src = Path("app/services/early_move.py").read_text(encoding="utf-8")
    code = src.split('"""', 2)[2]
    for word in ("Signal", "Trade", "webhook", "dispatch", "executor", "httpx", "requests", "MT5Account",
                 "bridge", "order_send", "DecisionRecord"):
        assert word not in code, word
    assert math.isclose(em.PROX_ATR, 0.5) and em.RANK[em.UNKNOWN] < em.RANK[em.QUIET]
