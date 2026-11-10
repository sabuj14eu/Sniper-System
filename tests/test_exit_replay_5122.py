"""v5.122 — THE SECOND POPULATION: v7's own journal, handed over verbatim as
artifact kind v7_trades_journal, replayed by the same frozen rule, and the
per-symbol agreement with the broker population.

Pinned: the journal's open and close rows merge by signal_id and the latest
copy wins; an open without a close is open, not a loss; the stop replayed
is v7's INSTALLED stop and A is v7's own exit price; v7's exit words are
counted, never translated; an absent journal is NO JOURNAL, not zero; the
agreement is CANNOT SEPARATE under the floor and never pooled.
"""
from datetime import datetime, timedelta, timezone

from tests.test_routes_5115 import H

# Three days back, on the 15m grid: /v7 renders journal_report() with its default
# 60-day window, so a date pinned in the calendar falls out of it (it did on
# 2026-11-09 and the suite went red on a docs-only commit). The bars and the
# journal rows are all built relative to T0, nothing else in the test is dated.
T0 = (datetime.now(timezone.utc) - timedelta(days=3)).replace(hour=8, minute=0, second=0, microsecond=0)


def _journal(client, rows, batch=1, batches=1):
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_trades_journal", "title": f"v7 trades journal {batch}/{batches}", "system": "BSv7",
        "generated_at": "2026-10-10T16:00:00+00:00", "batch": batch, "batches": batches,
        "rows_in_batch": len(rows), "rows_total": len(rows), "account": "52834417",
        "source_file": "learning/trades.jsonl", "rows": rows})
    assert r.status_code == 200 and r.json()["kind"] == "v7_trades_journal", r.text


def test_the_journal_is_the_second_population_and_the_agreement_never_pools(client, user_client, capsys):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact, Candle
    from app.services.exit_replay import (agreement, agreement_as_text, journal_as_text, journal_report,
                                          journal_rows, report)

    db = SessionLocal()
    try:
        db.query(BrainArtifact).filter(BrainArtifact.kind == "v7_trades_journal").delete(synchronize_session=False)
        db.commit()
        assert journal_report(db)["state"] == "NO JOURNAL"            # absent, not zero
        closes = [65000 + 10 * i for i in range(40)] + [65400.0, 65450.0, 65620.0, 65700.0]
        db.add_all([Candle(symbol="BTC", tf="15m", ts=T0 + timedelta(minutes=15 * i),
                           open=c, high=c + 30, low=c - 30, close=c, source="test") for i, c in enumerate(closes)])
        db.commit()
    finally:
        db.close()
    entry_ts = (T0 + timedelta(minutes=15 * 40)).isoformat()
    close_ts = (T0 + timedelta(minutes=15 * 44)).isoformat()
    opens = [
        {"_type": "open", "signal_id": "J-1", "order_id": 777001, "symbol": "BITSTAMP:BTCUSD", "direction": "BUY",
         "timestamp_open": entry_ts, "entry": 65400.0, "raw_sl": 65100.0, "inst_sl": 65200.0, "tp": 65600.0,
         "route": "pine_mirror", "tf": "15"},
        {"_type": "open", "signal_id": "J-2", "order_id": 777002, "symbol": "BITSTAMP:BTCUSD", "direction": "BUY",
         "timestamp_open": entry_ts, "entry": 65400.0, "raw_sl": 65100.0, "inst_sl": 65200.0, "tp": 65600.0,
         "route": "pine_mirror"},                                       # never closed: open, not a loss
    ]
    closes_rows = [
        {"_type": "close", "signal_id": "J-1", "timestamp_close": close_ts, "close_price": 65500.0,
         "exit_price": 65500.0, "net_profit": 12.0, "exit_reason": "MANUAL", "bars_held": 4, "bars_tf_min": 15,
         "be_done": False, "partial_done": True},
    ]
    _journal(client, opens + closes_rows, 1, 2)
    # a second hand-over repeats the rows: the latest copy wins, nothing doubles
    _journal(client, opens + closes_rows, 2, 2)
    db = SessionLocal()
    try:
        jr = journal_rows(db)
        assert jr["batches"] == 2 and jr["opens"] == 2 and jr["closes"] == 1 and jr["open_only"] == 1
        t = jr["trades"][0]
        assert t.symbol == "BTC" and t.sl == 65200.0 and t.exit_price == 65500.0        # installed stop, v7's exit
        rep_j = journal_report(db, days=400, now=T0 + timedelta(days=2))
        rep_b = report(db, days=400, now=T0 + timedelta(days=2))
    finally:
        db.close()
    assert rep_j["state"] == "MEASURED" and rep_j["n_replayed"] == 1
    row = rep_j["rows"][0]
    assert row["arm"] == "v7-journal" and row["route"] == "pine_mirror" and row["levels_from"] == "journal_inst_sl"
    assert row["actual_r"] == 0.5 and row["v7_exit_word"] == "MANUAL" and row["bars_held_v7"] == 4
    assert row["replay_why"] == "TP1" and row["replay_r"] == 1.0            # the bars reached 65600
    cell = rep_j["cells"][0]
    assert cell["v7_words"] == {"MANUAL": 1} and "decides nothing" in cell["verdict"]
    ag = agreement(rep_b, rep_j)
    btc = next(r for r in ag["rows"] if r["symbol"] == "BTC")
    assert btc["state"] == "CANNOT SEPARATE" and btc["journal_n"] == 1
    assert "no winner" in ag["law"] and "pooled" in ag["law"]
    txt = journal_as_text(rep_j) + "\n" + agreement_as_text(ag)
    assert "SECOND POPULATION" in txt and "[v7-journal / pine_mirror]" in txt and "CANNOT SEPARATE" in txt
    assert "better" not in txt.lower()
    page = user_client.get("/v7").text
    assert 'id="v7-exit-replay-journal"' in page and 'data-journal-state="MEASURED"' in page
    assert 'data-journal-route="pine_mirror"' in page and 'data-agree="CANNOT SEPARATE"' in page


def test_the_agreement_states_follow_the_floor():
    from app.services.exit_replay import FLOOR, agreement

    def pop(arm, n, delta):
        return {"cells": [{"arm": arm, "by_symbol": [{"key": "SILVER", "n": n, "delta_r": delta}]}]}

    assert agreement(pop("v7", FLOOR, +1.0), pop("v7-journal", FLOOR, +0.5))["rows"][0]["state"] == "AGREE"
    assert agreement(pop("v7", FLOOR, +1.0), pop("v7-journal", FLOOR, -0.5))["rows"][0]["state"] == "DISAGREE"
    assert agreement(pop("v7", FLOOR, +1.0), pop("v7-journal", FLOOR - 1, +1.0))["rows"][0]["state"] == "CANNOT SEPARATE"
    # a v18 broker cell is another arm's population and never meets the v7 journal
    assert agreement(pop("v18", FLOOR, +1.0), pop("v7-journal", FLOOR, +1.0))["rows"][0]["broker_n"] == 0
