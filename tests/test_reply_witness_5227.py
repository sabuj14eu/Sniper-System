"""v5.227 — `scripts.reply_witness`: the platform's counts beside the bot side's note of 24 Nov, read-only.

Each test builds the rows the box is expected to hold (or the rows that would prove the claim wrong) and reads the
line the tool prints. The tool must never write: the last test counts every table before and after.
"""
import re
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal

UTC = timezone.utc


def _run(capsys, only):
    from scripts import reply_witness as rw

    assert rw.main(["--only", only]) == 0
    return capsys.readouterr().out


def test_a_bar_is_found_by_its_prices_and_the_hour_it_is_late_is_printed(client, capsys):
    from app.models.trading import Candle
    from scripts import reply_witness as rw

    true_ts = rw._dt("2026-10-26 07:00")
    eur, gold, ustec, nvda, btc = rw.W1_BARS[0][1]
    db = SessionLocal()
    rows = [Candle(symbol="EURUSD", tf="1h", ts=true_ts + timedelta(hours=1), open=eur[0], high=eur[1], low=eur[2], close=eur[3]),
            Candle(symbol="EURUSD", tf="1h", ts=true_ts, open=1.2, high=1.3, low=1.1, close=1.25),          # another bar in the true slot
            Candle(symbol="GOLD", tf="1h", ts=true_ts, open=gold[0], high=gold[1], low=gold[2], close=gold[3]),
            Candle(symbol="GOLD", tf="1h", ts=true_ts + timedelta(hours=1), open=gold[0], high=gold[1], low=gold[2], close=gold[3]),
            Candle(symbol="US100", tf="1h", ts=true_ts + timedelta(hours=2), open=1.0, high=2.0, low=0.5, close=1.5),
            Candle(symbol="NVDA", tf="4h", ts=true_ts + timedelta(hours=1), open=nvda[0], high=nvda[1], low=nvda[2], close=nvda[3])]
    db.add_all(rows)
    db.commit()
    try:
        out = _run(capsys, "W1")
        first = {ln.split()[0]: ln for ln in out.splitlines() if "true 2026-10-26 07:00" in ln}
        assert "held at 26 Oct 08:00 (+1 h)" in first["EURUSD"] and "ON TIME" not in first["EURUSD"]
        assert "26 Oct 07:00 (ON TIME) and 26 Oct 08:00 (+1 h)" in first["GOLD"]           # a right bar beside the late one
        assert "NOT FOUND among 1 stored bars" in first["US100"]                           # USTEC is stored as US100
        assert "NO 1h BAR STORED" in first["NVDA"]                                         # a 4h bar is not a 1h bar
        assert "NO 1h BAR STORED" in first["BTC"]
        assert any(ln.strip().startswith("SUM EURUSD") and "+1 h: 1" in ln for ln in out.splitlines())
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


def test_offsets_are_whole_hours_and_a_near_price_is_not_a_match():
    from scripts import reply_witness as rw

    t = rw._dt("2026-10-27 13:00")
    p = (1.11518, 1.11533, 1.11425, 1.11446)
    rows = [(t + timedelta(hours=1), *p), (t - timedelta(hours=1), p[0], p[1], p[2], 1.11447), (t.replace(tzinfo=None), *p)]
    assert rw.offsets_of(rows, t, p) == [0, 1]                       # the naive stamp is read as UTC; the near close is not it


def test_vix_says_which_timeframe_prints_decembers_numbers(client, capsys):
    from app.models.trading import Candle
    from scripts import reply_witness as rw

    db = SessionLocal()
    hi, hour = rw._dt("2026-11-13 16:00"), rw._dt("2026-11-16 20:00")
    rows = [Candle(symbol="VIX", tf="1h", ts=hi, open=19.9, high=20.02, low=19.8, close=19.95),
            Candle(symbol="VIX", tf="1h", ts=hour, open=21.0, high=21.57, low=20.9, close=21.2),
            Candle(symbol="VIX", tf="15m", ts=hi + timedelta(minutes=15), open=19.9, high=20.33, low=19.8, close=19.95),
            Candle(symbol="VIX", tf="15m", ts=hour + timedelta(minutes=30), open=21.0, high=21.80, low=20.9, close=21.2),
            Candle(symbol="VIX", tf="1h", ts=rw._dt("2026-10-01 14:00"), open=17.1, high=17.4, low=17.0, close=17.25)]
    db.add_all(rows)
    db.commit()
    try:
        out = _run(capsys, "W2")
        one_h = next(ln for ln in out.splitlines() if ln.strip().startswith("VIX 1h "))
        fifteen = next(ln for ln in out.splitlines() if ln.strip().startswith("VIX 15m"))
        assert "highest high 20.02 in the bar of 13 Nov 16:00" in one_h and "BOTH numbers are VIX_Z6's" in one_h
        assert "highest high 20.33" in fifteen and "NEITHER number is VIX_Z6's" in fifteen
        assert "VIX 5m  holds no bar" in out
        # the 4h bar that CONTAINS December's hour (the first run on the box called this "neither")
        four = Candle(symbol="VIX", tf="4h", ts=rw._dt("2026-11-13 14:00"), open=19.9, high=20.02, low=19.7, close=19.95)
        db.add(four)
        db.commit()
        rows.append(four)
        out4 = _run(capsys, "W2")
        line4 = next(ln for ln in out4.splitlines() if ln.strip().startswith("VIX 4h "))
        assert "bar of 13 Nov 14:00" in line4 and "the first window is VIX_Z6's" in line4 and "NEITHER" not in line4
        assert "VIX 2026-10-01 14:00 UTC · 1h 17.10 / 17.40 / 17.00 / 17.25 · 15m no bar" in out
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


def test_a_wrong_side_stop_and_the_whole_cent_stops_are_counted_from_the_mirror(client, capsys):
    from app.models.trading import Signal

    db = SessionLocal()
    now = datetime.now(UTC)
    rows = [Signal(signal_id="RW-GBP-WRONG", system="v7", symbol="GBPUSD", direction="BUY", entry=1.32977, sl=1.33, tp1=1.33198,
                   status="closed", created_at=now, raw_payload={"system": "BSv7"}),
            Signal(signal_id="RW-GBP-CENT", system="v7", symbol="GBPUSD", direction="BUY", entry=1.3350, sl=1.33, tp1=1.34,
                   status="closed", created_at=now, raw_payload={"system": "BSv7"}),
            Signal(signal_id="RW-GBP-FINE", system="v7", symbol="GBPUSD", direction="SELL", entry=1.3350, sl=1.33612, tp1=1.33,
                   status="closed", created_at=now, raw_payload={"system": "LANELIVE"}),
            Signal(signal_id="RW-V18-WRONG", system="v18", symbol="GBPUSD", direction="BUY", entry=1.2, sl=1.3, tp1=1.4,
                   status="closed", created_at=now, raw_payload={})]
    db.add_all(rows)
    db.commit()
    try:
        out = _run(capsys, "W3")
        wrong = [ln for ln in out.splitlines() if ln.strip().startswith("RW-")]
        assert any("RW-GBP-WRONG BUY entry 1.32977 sl 1.33" in ln for ln in wrong)
        assert "RW-V18-WRONG" not in out                                   # the brain's rows are not v7's
        col = next(ln for ln in out.splitlines() if "by the system COLUMN" in ln)
        assert re.search(r"v18 \d+ · [1-9]", col) and re.search(r"v7 \d+ · [1-9]", col)   # … but no system is outside the count
        n_wrong = int(re.search(r"of the v7 rows, stop on the WRONG side of the entry: (\d+)", out).group(1))
        gbp, cent = map(int, re.search(r"GBPUSD signals with a stop: (\d+) · on a whole cent: (\d+)", out).groups())
        assert n_wrong >= 1 and gbp >= 3 and cent >= 2 and gbp - cent >= 1
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


def test_the_bias_is_cut_four_ways_and_neutral_is_not_pooled_with_no_word():
    from scripts import reply_witness as rw

    assert rw.bias_class("BUY", "bullish") == "WITH" and rw.bias_class("SELL", "Bearish") == "WITH"
    assert rw.bias_class("BUY", "bearish") == "AGAINST" and rw.bias_class("SELL", "bullish") == "AGAINST"
    assert rw.bias_class("BUY", "neutral") == "NEUTRAL" and rw.bias_class("SELL", " NEUTRAL ") == "NEUTRAL"
    for word in ("", None, "stale", "unknown", "invalid"):
        assert rw.bias_class("BUY", word) == "NOT VALID"
    assert rw.bias_class("WAIT", "bullish") == "NOT VALID"
    assert rw.evidence_word(9, 3) == "luck" and rw.evidence_word(40, 3).startswith("under the 20-day")
    assert rw.evidence_word(40, 25) == "too few to judge" and rw.evidence_word(120, 30) == "may be read"
    assert rw.cell_text([]) == "n=0" and rw.cell_text([(1.0, 1), (-1.0, 1), (-1.0, 2)]) == "n=3 wins=1 mean=-0.33R days=2 [luck]"


def test_lane_plans_are_counted_once_per_entry_level_in_the_cell_of_their_first_bar(client, capsys):
    from app.models.trading import LaneObservation as L

    db = SessionLocal()
    t0 = datetime(2026, 11, 23, 8, 0, tzinfo=UTC)

    def obs(i, symbol, side, entry, bias, r, outcome="SL"):
        return L(symbol=symbol, engine="rw-test-v1", tf="15m", bar_ts=t0 + timedelta(minutes=15 * i), decision=side,
                 entry=entry, structure="LH/LL", bias=bias, outcome=outcome, outcome_r=r)

    rows = [obs(0, "GOLD", "SELL", 4000.0, "bearish", -1.0), obs(1, "GOLD", "SELL", 4000.0, "neutral", 1.5, "TP1"),   # one plan, two bars
            obs(2, "GOLD", "SELL", 4010.0, "neutral", 1.5, "TP1"),
            obs(3, "US100", "BUY", 29000.0, "neutral", -1.0), obs(4, "US100", "BUY", 29050.0, "", -1.0),
            obs(5, "US100", "BUY", 29100.0, "bearish", -1.0), obs(6, "EURUSD", "BUY", 1.1, "bullish", 1.0, "TP1")]
    db.add_all(rows)
    db.commit()
    try:
        out = _run(capsys, "W4")
        block = out.split("-- plans born in: 22–24 Nov")[1].split("-- plans born in:")[0]
        gold = next(ln for ln in block.splitlines() if ln.split()[:3] == ["rw-test-v1", "GOLD", "SELL"])
        us = next(ln for ln in block.splitlines() if ln.split()[:3] == ["rw-test-v1", "US100", "BUY"])
        assert "WITH n=1 wins=0 mean=-1.00R days=1 [luck]" in gold and "NEUTRAL n=1 wins=1 mean=+1.50R" in gold
        assert "AGAINST n=1" in us and "NEUTRAL n=1 wins=0" in us and "NOT VALID n=1 wins=0" in us
        assert "EURUSD" not in block                                       # only the three instruments v7's v3 traded
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


def test_the_depth_table_and_the_whole_run_write_nothing(client, capsys):
    from sqlalchemy import func

    from app.models.trading import Candle, LaneObservation, Signal, Trade

    db = SessionLocal()
    before = [db.query(func.count(m.id)).scalar() for m in (Candle, LaneObservation, Signal, Trade)]
    db.close()
    out = _run(capsys, "")
    for section in ("== W1", "== W2", "== W3", "== W4", "== W5", "Nothing was written"):
        assert section in out
    db = SessionLocal()
    assert [db.query(func.count(m.id)).scalar() for m in (Candle, LaneObservation, Signal, Trade)] == before
    db.close()
    text = open(__import__("scripts.reply_witness", fromlist=["x"]).__file__).read()
    for verb in ("db.add(", "db.delete(", "db.commit(", ".update(", "db.execute("):
        assert verb not in text, verb
