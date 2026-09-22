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
