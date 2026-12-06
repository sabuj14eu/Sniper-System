"""v5.102 — SESSION CARDS: 1–3 pending orders per session, chosen by rules
that already exist (verdict ALLOWED, the behaviour's entry model row, gate
VALID), refused on a negative developing cell, nearest first, once per
session per day, 30 min after the exchange-clock open; NO CARD is sent."""
from datetime import datetime, timezone

from app.services import session_cards as sc


def _side(gate="VALID", warn="", entry="100.00", atr_away=0.5, lots=0.03, ot="SELL LIMIT"):
    return {"order_type": ot, "entry_txt": entry, "trigger_txt": entry, "sl_txt": "101.00", "tp1_txt": "99.00",
            "tp2_txt": "98.00", "gate": gate, "warn": warn, "atr_away": atr_away, "lots_real": lots}


def _panel(sym, state="TRENDING", sell="ALLOWED", buy="AGAINST", n=0, exp=None, gate="VALID", warn="", atr_away=0.5):
    return {"symbol": sym, "ok": True,
            "behaviour": {"state": state, "model": "pullback / retest", "evidence": {"n": n, "expectancy": exp, "status": "INSUFFICIENT" if n < 20 else "DEVELOPING"}},
            "sides": {"SELL": {"word": sell, "text": "every gate passes"}, "BUY": {"word": buy, "text": "structure LH/LL"}},
            "sell": _side(gate, warn, atr_away=atr_away), "buy": _side(ot="BUY LIMIT"),
            "stops": {"SELL STOP": _side(ot="SELL STOP", atr_away=atr_away), "BUY STOP": _side(ot="BUY STOP")}}


def test_pick_uses_verdict_model_row_gate_and_ranks_nearest_first():
    ps = [_panel("GOLD", atr_away=0.9), _panel("SILVER", atr_away=0.2),
          _panel("US100", state="BREAKOUT", atr_away=0.4),                       # STOP row by the model
          _panel("US30", sell="BLOCKED"), _panel("EURUSD", state="TRANSITION"),
          _panel("BTC", n=25, exp=-0.4), _panel("ETH", gate="WATCH"), _panel("XRP", warn="RANGE BROKEN"),
          {"symbol": "NVDA", "ok": False, "why": "no structural read"}, _panel("OIL", atr_away=1.5)]
    r = sc.pick(ps)
    assert [c["symbol"] for c in r["cards"]] == ["SILVER", "US100", "GOLD"]        # 3 max, nearest first
    assert r["cards"][1]["order_type"] == "SELL STOP" and r["cards"][0]["order_type"] == "SELL LIMIT"
    assert [c["symbol"] for c in r["dropped"]] == ["OIL"]
    joined = " | ".join(r["refusals"])
    for word in ("US30 SELL: BLOCKED", "EURUSD: behaviour TRANSITION", "BTC: TRENDING cell n=25 expectancy -0.4R — refused",
                 "ETH SELL SELL LIMIT: gate WATCH", "XRP SELL SELL LIMIT: gate VALID · RANGE BROKEN", "NVDA: no structural read"):
        assert word in joined, word
    ch = r["cards"][0]["chain"]
    assert any("structure" in x for x in ch["counted"]) and any("verdict ALLOWED" in x for x in ch["counted"])
    assert any(x.startswith("DXY") for x in ch["context_not_counted"]) and any("validated relationships: NONE" in x for x in ch["context_not_counted"])
    t, b = sc.message("NEW YORK", r, datetime(2026, 9, 24, 12, 30, tzinfo=timezone.utc))
    assert "chain: candles" in b and "context, NOT counted: DXY" in b
    assert t == "🎴 SIGNALMESH — NEW YORK CARDS" and "1. SILVER · SELL LIMIT" in b and "Entry 100.00 · SL 101.00" in b
    assert "NOT AN AUTOMATIC ORDER" in b
    t, b = sc.message("ASIA", sc.pick([]), datetime(2026, 9, 24, 0, 30, tzinfo=timezone.utc))
    assert "NO CARD" in b and "a reading, not a silence" in b


def test_due_is_thirty_minutes_after_the_exchange_clock_open():
    u = lambda h, m: datetime(2026, 9, 24, h, m, tzinfo=timezone.utc)      # noqa: E731 — EDT/BST day
    assert sc.due(u(12, 29)) is None and sc.due(u(12, 30)) == "NEW YORK" and sc.due(u(12, 35)) == "NEW YORK"
    assert sc.due(u(12, 36)) is None
    assert sc.due(u(7, 30)) == "LONDON" and sc.due(u(0, 30)) == "ASIA"
    assert sc.due(datetime(2026, 1, 15, 13, 30, tzinfo=timezone.utc)) == "NEW YORK"     # winter: 13:30
    assert sc.due(datetime(2026, 9, 26, 12, 30, tzinfo=timezone.utc)) is None            # weekend


def test_sweep_sends_once_per_session_and_the_page_reads_the_store(client, user_client):
    from app.database import SessionLocal
    from app.models.platform import Notification, SystemSetting

    db = SessionLocal()
    now = datetime(2026, 9, 24, 12, 31, tzinfo=timezone.utc)
    try:
        db.query(SystemSetting).filter(SystemSetting.key.like("session_cards:%")).delete(synchronize_session=False); db.commit()
        r = sc.sweep_cards(db, now, builder=lambda d, n: [_panel("GOLD"), _panel("SILVER", atr_away=0.2)])
        assert r["sent"] and r["due"] == "NEW YORK" and r["cards"] == 2 and r["users"] >= 1
        assert sc.sweep_cards(db, now, builder=lambda d, n: [])["why"] == "already sent"     # idempotent
        assert db.query(Notification).filter_by(type="session_cards").count() >= 1
        got = sc.latest(db, now)
        assert got and got[0]["session"] == "NEW YORK" and [c["symbol"] for c in got[0]["cards"]] == ["SILVER", "GOLD"]
        assert sc.sweep_cards(db, datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc))["due"] is None    # not due: nothing built
        from app.models.user import utcnow

        if utcnow().strftime("%Y-%m-%d") == "2026-09-24":                      # the page reads TODAY's store only
            page = user_client.get("/live")
            assert page.status_code == 200 and "NEW YORK CARDS" in page.text and "SILVER · SELL LIMIT" in page.text
    finally:
        db.query(SystemSetting).filter(SystemSetting.key.like("session_cards:%")).delete(synchronize_session=False)
        db.query(Notification).filter_by(type="session_cards").delete(synchronize_session=False)
        db.commit(); db.close()


def test_registry_and_settings_page_carry_the_event():
    from app.models.platform import NOTIFICATION_TYPES, TELEGRAM_EVENTS

    assert "session_cards" in TELEGRAM_EVENTS and "session_cards" in NOTIFICATION_TYPES
    assert TELEGRAM_EVENTS.index("session_cards") == 14        # append-only: its place never moves (5.257 appended `sensor_watch` after it)
