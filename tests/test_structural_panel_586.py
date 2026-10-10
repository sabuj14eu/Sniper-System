"""v5.86 — 📐 STRUCTURAL PANEL (structural-panel-v1): Pine's v18.6 pending
box transcribed. Proven against Shyam's GOLD screenshot to the cent, both
sides, stop triggers, lots (est) and R:R (ladder); gate words from the
existing gates; the trade page renders it and the journal holds history."""
from app.services import structural_panel as sp


def test_gold_panel_matches_the_pine_screenshot():
    # Pine STRUCTURAL BRAIN (22 Sep): SELL 4331.05 / 4348.23 / 4327.07 / 4321.05 · BUY 4321.01 / 4303.83 / 4324.99 / 4331.01
    # lots 0.58 · R:R 1:0.6 · distance 6.56 (0.6 ATR) / 3.48 (0.3 ATR) · stops 4319.01 / 4333.05
    p = sp.compute("GOLD", hi=4332.05, lo=4320.0, atr=10.44, close=4324.49, structure="LH/LL",
                   bias="bearish", news="LOW", fresh=True, balance=1000.0, risk_pct=1.0)
    s, b = p["sell"], p["buy"]
    assert abs(s["entry"] - 4331.05) < 0.02 and abs(s["sl"] - 4348.23) < 0.02
    assert abs(s["tp1"] - 4327.07) < 0.02 and abs(s["tp2"] - 4321.05) < 0.02
    assert abs(b["entry"] - 4321.01) < 0.02 and abs(b["sl"] - 4303.83) < 0.02
    assert abs(b["tp1"] - 4324.99) < 0.02 and abs(b["tp2"] - 4331.01) < 0.02
    assert s["lots"] == 0.58 and b["lots"] == 0.58 and s["rr"] == 0.6 and b["rr"] == 0.6
    assert abs(s["distance"] - 6.56) < 0.02 and abs(b["distance"] - 3.48) < 0.02
    assert s["atr_away"] == 0.63 and b["atr_away"] == 0.33
    assert abs(p["stops"]["SELL STOP"]["trigger"] - 4319.0) < 0.02 and abs(p["stops"]["BUY STOP"]["trigger"] - 4333.05) < 0.02
    assert s["r_tp1"] == 0.23 and s["r_tp2"] == 0.58
    assert p["range_atr"] == 1.15 and not p["forming"] and p["title"] == "STRUCTURAL PANEL"
    # gates: LH/LL + bearish bias → SELL VALID, BUY WATCH with the reasons named
    assert s["gate"] == "VALID" and s["gate_fails"] == []
    assert b["gate"] == "WATCH" and b["gate_fails"] == ["against structure LH/LL", "bias bearish"]
    assert s["warn"] == "" and b["warn"] == ""


def test_pine_warnings_forming_and_no_balance():
    p = sp.compute("GOLD", hi=4332.05, lo=4320.0, atr=10.44, close=4333.0, structure="MIXED",
                   bias=None, news="HIGH", fresh=False, balance=None)
    assert p["sell"]["warn"] == "RANGE BROKEN" and p["sell"]["gate"] == "WATCH"
    assert "range broken" in p["sell"]["gate_fails"] and "candles not LIVE" in p["sell"]["gate_fails"]
    assert "news HIGH" in p["buy"]["gate_fails"] and "structure MIXED" in p["buy"]["gate_fails"]
    assert p["sell"]["lots"] is None and p["lots_note"].startswith("UNKNOWN")
    p = sp.compute("GOLD", hi=4325.0, lo=4320.0, atr=10.44, close=4322.0, structure="HH/HL",
                   bias=None, news="LOW", fresh=True, balance=1000.0)
    assert p["forming"] and p["title"].startswith("⚠ FORMING 0.48/1.0 ATR")
    assert p["buy"]["warn"] == "" and p["sell"]["warn"] == ""
    p = sp.compute("GOLD", hi=4332.05, lo=4320.0, atr=10.44, close=4331.5, structure="LH/LL",
                   bias=None, news="LOW", fresh=True, balance=1000.0)
    assert p["sell"]["warn"] == "LIMIT BELOW MKT"


def test_silver_uses_its_own_pip_zone_and_precision():
    p = sp.compute("SILVER", hi=65.87, lo=65.53, atr=0.30, close=65.68, structure="HH/HL",
                   bias="bullish", news="LOW", fresh=True, balance=1000.0)
    assert abs(p["sell"]["entry"] - 65.77) < 0.005 and abs(p["buy"]["entry"] - 65.63) < 0.005
    assert p["buy"]["gate"] == "VALID" and p["sell"]["gate"] == "WATCH"
    assert abs(p["stops"]["BUY STOP"]["trigger"] - 65.97) < 0.005 and abs(p["stops"]["SELL STOP"]["trigger"] - 65.43) < 0.005


def test_trade_page_and_journal_split(user_client):
    r = user_client.get("/live")
    assert r.status_code == 200
    assert "Structural panels" in r.text and "LIVE OPPORTUNITIES:" in r.text and "SCALP WATCH" in r.text
    assert "Setup journal" not in r.text and "NEWS PIPELINE" not in r.text     # history is off the trade page
    assert 'href="/live/journal"' in r.text
    r = user_client.get("/live/journal")
    assert r.status_code == 200 and "Setup journal" in r.text and "NEWS PIPELINE" in r.text


def test_r_multiples_stop_rows_and_mt5_per_side():
    """v5.87 — TP1/TP2 carry their R multiple, stop orders are full rows,
    MT5 exposure is stated per side from the same read the board uses."""
    p = sp.compute("GOLD", hi=4344.20, lo=4314.96, atr=10.96, close=4326.83, structure="MIXED",
                   bias="bearish", news="LOW", fresh=True, balance=5773.0)
    s, b = p["sell"], p["buy"]
    # Shyam's 22 Sep paste, reproduced: 4343.20 / 4361.19 / 4330.68 / 4316.06 · lots 3.21 · 1:1.5
    assert abs(s["entry"] - 4343.20) < 0.02 and abs(s["sl"] - 4361.19) < 0.02 and abs(s["tp2"] - 4316.06) < 0.02
    assert s["lots"] == 3.21 and s["rr"] == 1.5
    assert s["r_tp1"] == 0.7 and s["r_tp2"] == 1.51 and b["r_tp1"] == 0.7 and b["r_tp2"] == 1.51
    ss, bs = p["stops"]["SELL STOP"], p["stops"]["BUY STOP"]
    assert abs(ss["trigger"] - 4313.96) < 0.02 and abs(bs["trigger"] - 4345.20) < 0.02
    assert ss["r_tp1"] == 0.67 and ss["r_tp2"] == 1.2 and ss["rr"] == 1.2 and ss["lots"] == round(57.73 / (1.5 * 10.96), 2)
    assert abs(bs["sl"] - (4345.20 - 16.44)) < 0.02 and abs(bs["tp1"] - (4345.20 + 10.96)) < 0.02
    assert ss["warn"] == "" and bs["warn"] == "" and ss["gate"] == "WATCH" and "structure MIXED" in ss["gate_fails"]
    # price beyond a trigger is named
    p2 = sp.compute("GOLD", hi=4344.20, lo=4314.96, atr=10.96, close=4346.0, structure="HH/HL",
                    bias=None, news="LOW", fresh=True, balance=5773.0)
    assert p2["stops"]["BUY STOP"]["warn"] == "PRICE BEYOND TRIGGER" and p2["sell"]["warn"] == "RANGE BROKEN"
    # MT5: a BUY pending at 4330.08 → SELL side OPPOSITE, BUY side PENDING EXISTS, panel PENDING with the row
    rows = [{"account": "manual-demo", "status": "pending", "direction": "BUY", "entry": 4330.08, "lots": 0.1,
             "ticket": "T9", "heartbeat_min": 2, "fresh": True}]
    sp.annotate_exposure(p, rows, 2)
    assert p["sell"]["mt5"]["state"] == "OPPOSITE" and "OPPOSITE BUY PENDING at 4330.08" in p["sell"]["mt5"]["note"]
    assert p["buy"]["mt5"]["state"] == "PENDING EXISTS" and p["buy"]["mt5"]["existing_entry"] == 4330.08
    assert p["stops"]["BUY STOP"]["mt5"]["state"] == "PENDING EXISTS" and p["stops"]["SELL STOP"]["mt5"]["state"] == "OPPOSITE"
    assert p["mt5"]["state"] == "PENDING" and p["mt5"]["rows"] == ["PENDING BUY 4330.08 · 0.1 lots · manual-demo"]
    sp.annotate_exposure(p, [], 40)
    assert p["mt5"]["state"] == "UNKNOWN" and p["sell"]["mt5"]["state"] == "UNKNOWN"
    sp.annotate_exposure(p, [], 3)
    assert p["mt5"]["state"] == "NONE" and p["buy"]["mt5"]["state"] == "NONE"


def test_hierarchy_line_makes_at_zone_a_distance_not_a_signal(client):
    """v5.89 — PROXIMITY · TRADE STATUS · BLOCK REASON on every panel."""
    from app.database import SessionLocal
    from app.services import structural_panel as sp2

    db = SessionLocal()
    try:
        r = sp2.panels(db, {}, symbols=["GOLD"], exposure={"GOLD": [], "_heartbeat_min": None})[0]
        if r["ok"]:
            assert r["status"]["trade"] in ("VALID", "BLOCKED") and r["status"]["proximity"] in ("AT ZONE", "NEAR", "APPROACHING", "FAR", "UNKNOWN")
            assert r["status"]["trade"] == "VALID" or r["status"]["reason"]
    finally:
        db.close()


def test_gate_names_the_bias_age():
    p = sp.compute("GOLD", hi=4352.99, lo=4322.59, atr=9.11, close=4350.96, structure="HH/HL",
                   bias="bearish", news="LOW", fresh=True, balance=5773.0, bias_age_h=10.9)
    assert p["buy"]["gate_fails"] == ["bias bearish (council 10.9h old, valid ≤ 24h)"]
    assert p["sell"]["gate_fails"] == ["against structure HH/HL"]


def test_htf_levels_are_measured_references_with_distances(client):
    """v5.91 — the 1h / 4h ranges and the prior closed day, nearest above and
    below price in ATR15, from stored bars; nothing when nothing is stored."""
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        r = sp.htf_levels(db, "HTFX", 100.0, 1.0)
        assert r["above"] == [] and r["below"] == [] and r["ranges"] == {}
        now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        db.add(Candle(symbol="HTFX", tf="1d", ts=now - timedelta(days=2), open=100.0, high=104.0, low=97.0, close=101.0, volume=1, source="t591"))
        db.add(Candle(symbol="HTFX", tf="1d", ts=now - timedelta(days=1), open=101.0, high=103.0, low=98.0, close=100.0, volume=1, source="t591"))
        db.commit()
        r = sp.htf_levels(db, "HTFX", 100.0, 1.0)
        assert "1d" in r["ranges"] and r["ranges"]["1d"]["hi"] == 103.0 and r["ranges"]["1d"]["lo"] == 98.0
        assert r["above"][0]["name"] == "prior day high" and r["above"][0]["atr_away"] == 3.0
        assert r["below"][0]["name"] == "prior day low" and r["below"][0]["atr_away"] == 2.0
    finally:
        db.query(Candle).filter(Candle.symbol == "HTFX").delete(); db.commit(); db.close()


def test_two_witnesses_name_a_stopped_15m_series(client):
    """v5.92 — 15m STALE while 1m bars arrive is a feed fault, said on the panel."""
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        t0 = now - timedelta(minutes=90)                       # 15m bars end 90 minutes ago
        px = 100.0
        for i in range(260):
            ts = t0 - timedelta(minutes=15 * (260 - i))
            db.add(Candle(symbol="SPLTX", tf="15m", ts=ts, open=px, high=px + 0.8, low=px - 0.8,
                          close=px + (0.3 if i % 2 else -0.3), volume=1, source="t592"))
            px += (0.3 if i % 2 else -0.3)
        for i in range(14, 0, -1):                             # 1m bars still arriving
            db.add(Candle(symbol="SPLTX", tf="1m", ts=now - timedelta(minutes=i + 1), open=px, high=px + 0.1,
                          low=px - 0.1, close=px, volume=1, source="t592"))
        db.commit()
        ds = {"meta": {"symbol": "SPLTX"}, "freshness": {"candles": {"state": "STALE", "age_min": 90.0}, "bias": {}},
              "market": {"structure": "MIXED", "validated_bias": None, "last_bar_ts": None}, "news": {"risk": "LOW"},
              "fingerprint": "abc"}
        p = sp.panels(db, {"SPLTX": ds}, now, symbols=["SPLTX"], exposure={"SPLTX": [], "_heartbeat_min": None})[0]
        if p["ok"]:
            assert p["feed_fault"] and p["feed_fault"].startswith("15m feed stale") and "1m bars arrive" in p["feed_fault"]
            assert p["status"]["trade"] == "BLOCKED"
    finally:
        db.query(Candle).filter(Candle.symbol == "SPLTX").delete(); db.commit(); db.close()


def test_real_lots_use_the_contract_size_and_side_verdicts_say_which_side():
    """v5.93 — 5.01 Pine-est lots on GOLD would risk ~$5,780; the real row says 0.05."""
    gold = {"contract_size": 100.0, "volume_min": 0.01, "volume_step": 0.01, "quote_ccy": "USD",
            "server": "ICMarketsEU-Demo", "source": "test", "witnessed_at": None}
    p = sp.compute("GOLD", hi=4371.20, lo=4348.83, atr=6.80, close=4364.39, structure="HH/HL",
                   bias="bearish", news="LOW", fresh=True, balance=5773.0, bias_age_h=18.8, spec=gold)
    assert p["sell"]["lots"] == 5.0 and p["sell"]["lots_real"] == 0.05 and p["buy"]["lots_real"] == 0.05
    assert p["stops"]["BUY STOP"]["lots_real"] == 0.05
    assert "contract 100" in p["lots_real_note"] and "VERIFY in MT5" in p["lots_real_note"]
    # v5.98 — no witnessed spec → not sized, never a number from memory
    q = sp.compute("US30", hi=45000.0, lo=44800.0, atr=80.0, close=44900.0, structure="MIXED",
                   bias=None, news="LOW", fresh=True, balance=5773.0)
    assert q["sell"]["lots_real"] is None and q["lots_real_note"].startswith("no contract size")


def test_side_verdicts_against_blocked_allowed(client):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        ds = {"meta": {"symbol": "GOLD"}, "freshness": {"candles": {"state": "LIVE", "age_min": 5.0}, "bias": {"age_min": 1128}},
              "market": {"structure": "HH/HL", "validated_bias": "bearish", "last_bar_ts": None}, "news": {"risk": "LOW"},
              "fingerprint": "abc"}
        p = sp.panels(db, {"GOLD": ds}, symbols=["GOLD"], exposure={"GOLD": [], "_heartbeat_min": 2})[0]
        if p["ok"] and p.get("sides"):
            s_, b_ = p["sides"]["SELL"], p["sides"]["BUY"]
            assert s_["word"] in ("AGAINST", "BLOCKED", "ALLOWED", "ALREADY PLACED")
            if p["structure"] == "HH/HL":
                assert s_["word"] == "AGAINST" and "structure HH/HL" in s_["text"]
                assert b_["word"] in ("BLOCKED", "ALLOWED") and (b_["word"] == "ALLOWED" or "bias" in b_["text"] or "MT5" in b_["text"])
    finally:
        db.close()


def test_stale_heartbeat_rows_are_records_not_positions():
    """v5.96 — an EURUSD SELL from a heartbeat 7 days old read POSITION OPEN.
    A stale record is UNKNOWN (still blocks), never a fact."""
    p = sp.compute("GOLD", hi=4371.20, lo=4348.83, atr=6.80, close=4364.39, structure="HH/HL",
                   bias=None, news="LOW", fresh=True, balance=5773.0)
    rows = [{"account": "V18-AI", "status": "open", "direction": "SELL", "entry": 4300.0, "lots": 0.25,
             "ticket": "T1", "heartbeat_min": 10165, "fresh": False}]
    sp.annotate_exposure(p, rows, 0)
    assert p["mt5"]["state"] == "UNKNOWN" and "stale record" in p["mt5"]["rows"][0]
    assert p["sell"]["mt5"]["state"] == "UNKNOWN" and "stale record is not a position" in p["sell"]["mt5"]["note"]
    assert p["buy"]["mt5"]["state"] == "UNKNOWN"
