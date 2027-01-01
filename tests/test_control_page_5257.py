"""v5.257 — the control page and the watch-only message.

Why: on 6 Dec 2026 five facts were true on the box while /admin/engineering was green, because no watcher looked
(shared ids, trades on another instrument's row, a snapshot taking 79 minutes of a 10-minute life, the sweeper at
2.3-2.6 GB of 3 GB, one arm posting 96 % of all signals). And Shyam asked to SEE on Telegram what the MT5 sensor
EA fires while nothing trades it. The watchers report; none opens an incident or moves a row."""
import time

import httpx
import pytest

from app.database import SessionLocal
from app.models.trading import Signal, SignalEvent, Trade
from app.services import control_checks as C
from tests.test_audit_tg02_5239 import CHAT_A, CHAT_B, H, TG_STAGES, telegram  # noqa: F401  (fixture)


MINE = ("PB-SELL--5700%", "PB-BUY--5700%", "PB-SELL-5700%", "NQ-5700%", "ZZ-5700%", "PB-SELL-2026120615%")


@pytest.fixture(scope="module", autouse=True)
def _leave_nothing_behind(client):
    from tests.test_identity_5257 import wipe

    yield
    wipe(MINE, "5799%")


def _post(client, body):
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _ea(sid, symbol="CTLBTC", **kw):
    """The MT5 EA's own journal line (the shape pinned by test_mt5_label_5146)."""
    return {"signal_id": sid, "system": "BS-MT5", "kind": "event", "event": "fired", "pine_ver": "18.12",
            "signal": "SMART_SCALP", "direction": "SELL", "symbol": symbol, "tf": "15", "entry": 100.0, "sl": 101.0,
            "tp": 98.0, "grade": "A", "status": "pending", **kw}


def _shadow(sid, symbol="CTLBTC", **kw):
    """The brain's mirror of an EA18 alert it only witnessed (shadow-v1, 5.256)."""
    return {"signal_id": sid, "system": "BSmt5", "symbol": symbol, "direction": "BUY", "entry": 100.0, "sl": 99.0,
            "tp1": 101.5, "grade": "A", "tf": "15", "status": "rejected", "council": {"approve": 0, "reject": 0},
            "executor_account": "52901228", "ticket": None, "pine_signal_id": sid, "rejected_by": "ShadowGate",
            "decision_path": "gate:ShadowGate", **kw}


@pytest.fixture
def texts(telegram, monkeypatch):  # noqa: F811
    """The Telegram fixture, plus the text of every message sent."""
    plan, calls = telegram
    db = SessionLocal()
    from app.models.platform import TelegramSettings

    for t in db.query(TelegramSettings).filter_by(verified=True).all():
        t.events = {**(t.events or {}), "sensor_watch": True}
    db.commit()
    db.close()
    sent: list = []
    inner = httpx.post

    def spy(url, json=None, timeout=None, **kw):
        sent.append((json or {}).get("text", ""))
        return inner(url, json=json, timeout=timeout, **kw)

    monkeypatch.setattr(httpx, "post", spy)
    return plan, calls, sent


def _tg_events(sid):
    db = SessionLocal()
    try:
        row = db.query(Signal).filter_by(signal_id=sid).one()
        return [(e.stage, e.detail, e.payload) for e in
                db.query(SignalEvent).filter(SignalEvent.signal_id == row.id, SignalEvent.stage.in_(TG_STAGES))]
    finally:
        db.close()


# ── the watch-only message ────────────────────────────────────────────
def test_a_new_ea_signal_sends_one_watch_only_message_and_a_repost_sends_none(client, texts):
    plan, calls, sent = texts
    _post(client, _ea("PB-SELL--57000001"))
    assert sorted(calls) == [CHAT_A, CHAT_B] and len(sent) == 2
    t = sent[0]
    assert "WATCH ONLY - NOT TRADED" in t.split("\n")[0]                    # the first line, as asked
    for part in ("SELL CTLBTC", "MT5 sensor EA (BSmt5)", "label as sent: BS-MT5", "SMART_SCALP", "grade A", "tf 15m",
                 "Entry: 100.0", "SL: 101.0", "TP: 98.0", "id: PB-SELL--57000001", "(platform clock)",
                 "This message places no order."):
        assert part in t, (part, t)
    assert "received " in t and " UTC on " in t
    assert "Council" not in t and "Approved" not in t                       # never the words of an approved plan
    ev = _tg_events("PB-SELL--57000001")
    assert len(ev) == 1 and ev[0][0] == "telegram_sent" and "WATCH ONLY" in ev[0][1]
    assert ev[0][2]["telegram_event"] == "sensor_watch" and ev[0][2]["accepted"] == 2
    _post(client, _ea("PB-SELL--57000001", status="closed", event="closed"))          # the same signal again
    _post(client, _ea("PB-SELL--57000001"))
    assert len(sent) == 2
    # the same id for ANOTHER symbol is another signal (identity-v1): its own row, its own message
    out = _post(client, _ea("PB-SELL--57000001", symbol="CTLETH"))
    assert out["row"] == "PB-SELL--57000001~mt5~CTLETH" and len(sent) == 4 and "SELL CTLETH" in sent[-1]
    assert "id: PB-SELL--57000001\n" in sent[-1]                             # the sender's id, never the row key


def test_the_fire_is_alerted_once_even_when_it_is_not_the_first_line_stored(client, texts):
    """The EA's journal writes several lines per signal; whichever is stored first, the FIRE gets the one message."""
    plan, calls, sent = texts
    _post(client, _ea("PB-SELL--57000011", event="armed"))                  # stored first, not a fire
    assert sent == []
    _post(client, _ea("PB-SELL--57000011"))                                 # the fire, as an update of that row
    assert len(sent) == 2 and "WATCH ONLY - NOT TRADED" in sent[0], _tg_events("PB-SELL--57000011")
    _post(client, _ea("PB-SELL--57000011"))                                 # a retry of the same line
    _post(client, _shadow("PB-SELL--57000011", direction="SELL", sl=101.0))  # the brain's witness of the same alert
    assert len(sent) == 2
    assert len([e for e in _tg_events("PB-SELL--57000011") if e[2].get("row") == "PB-SELL--57000011"]) == 1


def test_the_brains_shadow_witness_of_an_ea_alert_is_a_watch_message_too(client, texts):
    plan, calls, sent = texts
    _post(client, _shadow("PB-BUY--57000002"))
    assert len(sent) == 2 and "WATCH ONLY - NOT TRADED" in sent[0] and "witnessed this alert in shadow" in sent[0]


def test_rows_that_are_not_a_new_ea_signal_send_no_watch_message(client, texts):
    plan, calls, sent = texts
    _post(client, _ea("PB-SELL--57000003", event="closed", status="closed"))          # a journal line, not a fire
    _post(client, {k: v for k, v in _ea("PB-SELL--57000004").items() if k not in ("entry", "sl")})   # no levels
    _post(client, {**_ea("NQ-57000005"), "system": "NQ-EA"})                          # another arm: 580 a day
    _post(client, {"signal_id": "PB-SELL-57000006", "system": "BSv18", "symbol": "CTLBTC", "direction": "SELL",
                   "entry": 100.0, "sl": 101.0, "tp1": 98.0, "status": "rejected", "council": {"approve": 1}})
    # a brain REFUSAL of an EA alert on merit is a decision, not a watch-only witness
    _post(client, _shadow("PB-BUY--57000007", decision_path="council", rejected_by="council"))
    _post(client, _ea("PB-SELL--57000008", backfill=True))                            # history by its own word
    assert sent == []
    ev = _tg_events("PB-SELL--57000008")
    assert len(ev) == 1 and ev[0][0] == "telegram_skipped"                            # said, never silent


def test_the_watch_message_has_its_own_switch(client, texts):
    plan, calls, sent = texts
    from app.models.platform import TELEGRAM_EVENTS, TelegramSettings

    # 5.289 appended "early_move" AFTER it and 5.322 "investment_plan" after that (append-only): the watch event keeps its place
    assert TELEGRAM_EVENTS[-3:] == ["sensor_watch", "early_move", "investment_plan"]
    db = SessionLocal()
    for t in db.query(TelegramSettings).filter_by(verified=True).all():
        t.events = {**(t.events or {}), "sensor_watch": False}
    db.commit()
    db.close()
    _post(client, _ea("PB-SELL--57000009"))
    assert sent == []
    # and the approved message is not touched by it
    _post(client, {"signal_id": "PB-SELL-57000010", "system": "BSv18", "symbol": "CTLBTC", "direction": "SELL",
                   "entry": 100.0, "sl": 101.0, "tp1": 98.0, "status": "approved",
                   "council": {"approve": 6, "total": 6}})
    assert len(sent) == 2 and "WATCH ONLY" not in sent[0] and "Council: 6/6 Approved" in sent[0]


def test_the_settings_page_names_the_switch(user_client):
    r = user_client.get("/telegram")
    assert r.status_code == 200 and 'name="sensor_watch"' in r.text and "WATCH ONLY" in r.text


# ── the watchers ──────────────────────────────────────────────────────
def test_the_five_checks_are_on_the_board_and_open_no_incident(client):
    from app.models.platform import Incident
    from app.services.engineering import CHECKS, run_checks

    assert set(C.CHECKS) <= set(CHECKS) and len(C.CHECKS) == 5
    db = SessionLocal()
    try:
        before = db.query(Incident).filter(Incident.check_name.in_(list(C.CHECKS))).count()
        out = {name: run_checks(db, only=name)[name] for name in C.CHECKS}
        assert all(v["status"] in ("GREEN", "AMBER", "RED", "UNKNOWN") for v in out.values()), out
        assert not any("check raised" in v["detail"] for v in out.values()), out
        assert db.query(Incident).filter(Incident.check_name.in_(list(C.CHECKS))).count() == before
    finally:
        db.close()


def test_shared_ids_and_overwritten_rows_are_counted(client):
    sid = "PB-SELL-20261206150000"
    for sym in ("CTLSILVER", "CTLBTC"):
        _post(client, {"signal_id": sid, "system": "BSv18", "symbol": sym, "direction": "SELL", "entry": 1.0,
                       "sl": 2.0, "tp1": 0.5, "status": "rejected", "backfill": True})
    db = SessionLocal()
    try:
        status, detail, specs = C.check_shared_signal_ids(db)
        assert specs == [] and sid in detail and "each kept as its own row" in detail
        n0 = sum(C.overwritten_rows(db).values())
        # what a row looked like BEFORE 5.257: born for one symbol, printing another
        row = db.query(Signal).filter_by(signal_id=sid).one()
        row.symbol = "CTLXRP"
        db.commit()
        assert sum(C.overwritten_rows(db).values()) == n0 + 1
        status, detail, specs = C.check_shared_signal_ids(db)
        assert status == "AMBER" and "not born with" in detail and "Shyam's word" in detail and specs == []
        row.symbol = "CTLSILVER"
        db.commit()
        assert sum(C.overwritten_rows(db).values()) == n0
    finally:
        db.close()


def test_a_trade_on_another_instruments_row_turns_the_board_red(client):
    _post(client, {"signal_id": "PB-SELL-20261206151500", "system": "BSv18", "symbol": "CTLSILVER",
                   "direction": "SELL", "entry": 1.0, "sl": 2.0, "tp1": 0.5, "status": "rejected", "backfill": True})
    db = SessionLocal()
    try:
        row = db.query(Signal).filter_by(signal_id="PB-SELL-20261206151500").one()
        base = db.query(Trade).filter(Trade.signal_id.is_(None)).first() or db.query(Trade).first()
        assert base is not None, "the seed carries trades"
        t = Trade(user_id=base.user_id, account_id=base.account_id, ticket="57990001", symbol="CTLBTC",
                  direction="SELL", lots=0.1, entry_price=1.0, signal_id=row.id)        # how SI2's three look
        db.add(t)
        db.commit()
        status, detail, specs = C.check_trade_links(db)
        assert status == "RED" and "57990001" in detail and "CTLSILVER" in detail and specs == []
        assert "Shyam's word" in detail
        db.delete(t)
        db.commit()
        assert "57990001" not in C.check_trade_links(db)[1]
    finally:
        db.close()


def test_snapshot_cadence_reads_compute_time_against_life():
    from app.services import snapshots

    snap = snapshots.Snapshot("ctl-5257", lambda db: {}, ttl_s=600, warm_in_sweep=True)
    snapshots.register(snap)
    try:
        others = [s for s in snapshots.registered() if s is not snap and s.warm_in_sweep]
        saved = [(s, dict(s.state)) for s in others]
        for s in others:
            for k in ("took_s", "started_at"):
                s.state.pop(k, None)
            s.state["running"] = False
        try:
            assert C.check_snapshot_cadence(None)[0] == "UNKNOWN"            # nothing computed here: not GREEN
            snap.state["took_s"] = 120.0
            status, detail, _ = C.check_snapshot_cadence(None)
            assert status == "GREEN" and "ctl-5257 took 120 s of a 600 s life" in detail
            snap.state["took_s"] = 905.0
            assert C.check_snapshot_cadence(None)[0] == "AMBER"
            snap.state["took_s"] = 4741.1                                    # hits-14 on the box, 6 Dec 2026
            status, detail, specs = C.check_snapshot_cadence(None)
            assert status == "RED" and "took 4741 s of a 600 s life" in detail and specs == []
            snap.state.update(took_s=30.0, running=True, started_at=time.time() - 2000)
            status, detail, _ = C.check_snapshot_cadence(None)
            assert status == "RED" and "computing for" in detail            # a compute that never lands is seen too
        finally:
            for s, st in saved:
                s.state.clear()
                s.state.update(st)
    finally:
        with snapshots._REG_LOCK:
            snapshots._REGISTRY.pop("ctl-5257", None)


def test_a_snapshot_compute_records_how_long_it_took():
    from app.services import snapshots

    snap = snapshots.Snapshot("ctl-5257-b", lambda db: {"x": 1}, ttl_s=600)
    snap.store = lambda db, value, at: None
    snap._compute_in_thread()
    assert snap.state["took_s"] is not None and snap.state["started_at"] <= time.time()
    snap.reset()
    assert "took_s" not in snap.state and "started_at" not in snap.state


def test_sweeper_memory_is_read_against_the_limit(tmp_path):
    assert C.check_sweeper_memory(None, limit_mb=3072, rss=84)[0] == "GREEN"
    status, detail, specs = C.check_sweeper_memory(None, limit_mb=3072, rss=2300)       # the box on 6 Dec
    assert status == "AMBER" and "2300 MB of its 3072 MB limit (75 %)" in detail and specs == []
    assert C.check_sweeper_memory(None, limit_mb=3072, rss=2650)[0] == "RED"
    (tmp_path / "memory.max").write_text("3221225472\n")
    assert C.memory_limit_mb(str(tmp_path)) == 3072.0
    (tmp_path / "memory.max").write_text("max\n")
    assert C.memory_limit_mb(str(tmp_path)) is None                          # no limit is UNKNOWN, never GREEN
    assert C.memory_limit_mb(str(tmp_path / "absent")) is None
    assert C.check_sweeper_memory(None, limit_mb=0, rss=500)[0] == "UNKNOWN"


def test_signal_arms_names_an_arm_no_page_knows(client):
    _post(client, {**_ea("ZZ-57000020"), "system": "ZZ-NEW-EA", "backfill": True})
    db = SessionLocal()
    try:
        status, detail, specs = C.check_signal_arms(db)
        assert status == "AMBER" and "ZZ-NEW-EA" in detail and "no page knows" in detail and specs == []
        assert "last " in detail and "%" in detail
        db.query(SignalEvent).filter(SignalEvent.signal_id.in_(
            [r.id for r in db.query(Signal).filter_by(system="ZZ-NEW-EA")])).delete(synchronize_session=False)
        db.query(Signal).filter_by(system="ZZ-NEW-EA").delete()
        db.commit()
        assert "ZZ-NEW-EA" not in C.check_signal_arms(db)[1]
    finally:
        db.close()


# ── the window record ─────────────────────────────────────────────────
def test_the_window_record_reads_the_shipped_headings(tmp_path):
    (tmp_path / "OPEN_ITEMS.md").write_text("intro\n## newest entry\ntext\n### not a top heading\n## older entry\n")
    (tmp_path / "CHANGELOG.md").write_text("## 9.99 — a release\n\n## 9.98 — before\n")
    rec = C.window_record(tmp_path)
    assert rec["items"] == ["newest entry", "older entry"] and rec["release"] == "9.99 — a release"
    assert rec["missing"] == []
    gone = C.window_record(tmp_path / "absent")
    assert gone["items"] == [] and gone["missing"] == ["OPEN_ITEMS.md", "CHANGELOG.md"]   # said, never "nothing open"


def test_the_record_files_ship_in_the_image_and_show_on_the_page(admin_client):
    from pathlib import Path

    from app.version import VERSION

    assert "COPY docs/OPEN_ITEMS.md docs/CHANGELOG.md ./docs/" in Path("Dockerfile").read_text()
    rec = C.window_record()
    assert rec["missing"] == [] and len(rec["items"]) == C.RECORD_ITEMS and rec["release"].startswith(VERSION)     # the newest release heading is the running version
    r = admin_client.get("/admin/engineering")
    assert r.status_code == 200 and 'id="window-record"' in r.text
    import html

    assert "WHAT THE LAST WINDOW WROTE DOWN" in r.text and rec["items"][0][:60] in html.unescape(r.text)
