"""v5.84 — 🟨 GOLD + SILVER SCALP WATCH (scalp-watch-v1): one source per
row by fixed precedence, the GOLD $10–15 band as a FILTER on the source's
own TP1 (never a manufactured level), SILVER on its own scale, NO VALID
SCALP as a row, MT5 word on every valid row, the scalp Telegram wording."""
from datetime import datetime, timezone

from app.services import live_opps as lo
from app.services import scalp_watch as sw
from tests.test_live_opps_582 import _ds

NOW = datetime(2026, 9, 22, 15, 0, tzinfo=timezone.utc)


def test_scale_check_is_a_filter_on_the_sources_own_target():
    assert sw.scale_check("GOLD", 4321.69, 4292.47, 11.0)["ok"] is False        # $29 — not a scalp
    assert "above the $15" in sw.scale_check("GOLD", 4321.69, 4292.47, 11.0)["why"]
    assert sw.scale_check("GOLD", 4321.69, 4315.5, 6.2)["ok"] is False          # $6 — noise
    assert "below the $10" in sw.scale_check("GOLD", 4321.69, 4315.5, 6.2)["why"]
    assert sw.scale_check("GOLD", 4321.69, 4309.0, 11.0)["ok"] is True          # $12.69 — in band
    assert sw.scale_check("SILVER", 64.561, 64.9, 0.3)["ok"] is True            # own scale, no dollar band
    assert "own ATR/structure scale" in sw.scale_check("SILVER", 64.561, 64.9, 0.3)["why"]


def test_select_precedence_never_combines_sources():
    pine = {"entry": 4321.69, "tp1": 4292.47, "source": "PINE"}     # valid plan, but $29 target
    scalp = {"entry": 4321.69, "tp1": 4309.0, "source": "SCALP"}
    bot = {"entry": 4300.0, "tp1": 4312.0, "source": "BOT"}
    r = sw.select("GOLD", {"PINE": (pine, None), "SCALP": (scalp, None), "BOT": (bot, None)}, 11.0)
    assert r["valid"] and r["via"] == "SCALP" and r["setup"] is scalp
    assert r["refusals"] == ["PINE: target $29.22 above the $15 scalp scale — not a scalp, see Live Opportunities"]
    r = sw.select("GOLD", {"PINE": (None, "no READY production plan"), "SCALP": (None, "WAIT: NO_HISTORY"),
                           "BOT": (bot, None)}, 11.0)
    assert r["valid"] and r["via"] == "BOT"
    r = sw.select("GOLD", {"PINE": (None, "no READY production plan"), "SCALP": (None, "WAIT: STRUCTURE_MIXED"),
                           "BOT": (None, "no paper candidate")}, 11.0)
    assert not r["valid"] and len(r["refusals"]) == 3


def test_rows_expose_the_setup_and_no_valid_scalp_and_the_scalp_message(client, monkeypatch):
    from app.database import SessionLocal

    gold = _ds("GOLD", 4315.0, atr=11.0, structure="LH/LL", r_high=4345.0, r_low=4300.0,
               decision={"status": "READY", "order_type": "SELL LIMIT", "entry": 4321.69, "sl": 4333.5,
                         "tp1": 4292.47, "tp2": 4256.12, "reason": "confirmed", "lifecycle": "READY — not yet placed"},
               bias="bearish")
    silver = _ds("SILVER", 64.8, atr=0.3, structure="MIXED")

    def fake_lane(db, ds):
        if ds["meta"]["symbol"] != "GOLD":
            return None, "WAIT: NO_HISTORY"
        s = lo._base(ds, "SCALP", "SELL LIMIT", 4322.0, 4333.0, 4310.0, 4299.0)
        s.update(engine="scalp-v1", lane_tf="15m", lookback=12, lane_atr=11.0, lane_structure="LH/LL")
        return lo._finish(s, ds)

    monkeypatch.setattr(sw, "desk_scalp_setup", fake_lane)
    monkeypatch.setattr("app.services.market_state.market_state", lambda db, sym, now=None, tf="15m": {"state": "HIGH"})
    db = SessionLocal()
    try:
        b = lo.board({"GOLD": gold, "SILVER": silver}, {}, NOW)
        n_before = len(b["setups"])
        rows = sw.rows(db, {"GOLD": gold, "SILVER": silver}, b["setups"], {}, NOW)
    finally:
        db.close()
    g, s = rows
    # GOLD: the production plan is valid but a $29 target — the desk scalp lane ($12) wins, and says why
    assert g["valid"] and g["via"] == "SCALP" and g["state"] == "NEAR"        # 4315 vs 4322, ATR 11 → 0.64 ATR
    assert g["setup"]["entry"] == 4322.0 and "within the $10–$15 practical scale" in g["reason"]
    assert "PINE: target $29.22 above the $15 scalp scale" in " ".join(g["refusals"])
    assert g["mt5_word"] == "MT5 UNKNOWN — VERIFY" and g["market_state"] == "HIGH"
    # the winner was appended to the board's setups so ONE reconcile alerts it
    assert len(b["setups"]) == n_before + 1 and b["setups"][-1]["source"] == "SCALP"
    # SILVER: nothing valid, and the row says it
    assert not s["valid"] and "NO VALID SCALP" in s["reason"] and "SCALP: WAIT: NO_HISTORY" in s["reason"]
    assert "TRADE" in s["reason"].split(" · ")[0]           # v5.88: a WHY NO TRADE class leads the reason (its wording depends on live state)
    # the scalp message wording
    title, body = lo._fmt_alert(g["setup"])
    assert title == "⚡ SIGNALMESH — GOLD SCALP CHECK"
    assert "SELL LIMIT" in body and "Entry: 4322.00" in body and "TP: 4310.00 / 4299.00" in body
    assert "MT5: MT5 UNKNOWN — VERIFY" in body and "NOT AN AUTOMATIC ORDER" in body
    assert "Structure: LH/LL (15m, scalp-v1)" in body and "Scale: target $12.00 within the $10–$15" in body


def test_live_page_renders_scalp_watch_and_news_pipeline(user_client):
    r = user_client.get("/live")
    assert r.status_code == 200 and "SCALP WATCH" in r.text
    r = user_client.get("/live/journal")
    assert r.status_code == 200
    assert "NEWS PIPELINE" in r.text and "NEWS DIRECTION" in r.text and "NEWS UNDERSTANDING" not in r.text
