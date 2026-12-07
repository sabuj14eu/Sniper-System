"""v5.258 — hit-replay-v2: the hit check replays a print from the RIGHT TIME, on the FINEST bars that are there.

Why (Shyam's HC1 paste, box, 6 Dec 2026, 8,150 NQ-EA prints in 14 days): 8,134 carried a fire time exactly 2 h
AFTER the platform heard them (the EA stamps broker server time as UTC — audit EA-03 / DB-16), and the hit check
began every replay at that stamp. On 1,848 of the 1,944 DISAGREE rows the EA had said its last word before the
page's first bar opened. Same 7,457 prints: 36.6 % wins on the page, 51.1 % on 1m bars from the heard time, and the
EA's own word 49.7 %.

The rule, and what these tests hold:
  * CLOCK — the sender's fire time, unless it is later than the time the platform heard the print; then the heard
    time. Nothing is subtracted from the stamp: no offset is guessed.
  * BARS — 1m, else 5m, else 15m: the finest feed that is THERE for the whole stretch. A hole in a fine feed sends
    the row to the next coarser one; it is never read as "nothing happened".
  * The replay itself is the lab's frozen `resolve_detailed`, unchanged; the fine bars are fed to it from plain
    numbers and must give the same answer as candle objects would.
  * hit-replay-v1's answer stays BESIDE the new one, per row and per cell.
  * A pending / cancelled print (the sender says nothing filled) has a cut of its own."""
import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

H = H_ = {"X-Brain-Secret": "test-brain-secret"}
_n = datetime.now(timezone.utc).replace(second=0, microsecond=0)
T0 = (_n - timedelta(hours=6)).replace(minute=(_n.minute // 15) * 15)
HEARD = T0 + timedelta(seconds=4)


def _print(client, sid, symbol, direction, entry, sl, tp1, *, fired, heard=HEARD, system="NQ-EA", status="closed", **extra):
    """Post through the real door, then set the platform's hearing time (the door stamps `now`)."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    body = {"system": system, "signal_id": sid, "symbol": symbol, "direction": direction, "entry": entry, "sl": sl,
            "tp1": tp1, "tf": "5", "status": status, **extra}
    if fired is not None:
        body["fired_at"] = int(fired.timestamp())
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        s = db.query(Signal).filter(Signal.signal_id == sid).one()
        s.created_at = heard
        db.commit()
    finally:
        db.close()


def _bars(symbol, tf, path, start=T0):
    """path: {minutes after T0: (low, high)} — one closed bar of `tf` opening at each."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        for m, (lo, hi) in path.items():
            db.add(Candle(symbol=symbol, tf=tf, ts=start + timedelta(minutes=m), open=(lo + hi) / 2, high=hi, low=lo,
                          close=(lo + hi) / 2, source="t5258"))
        db.commit()
    finally:
        db.close()


def _run(days=4):
    from app.database import SessionLocal
    from scripts.signal_hit_check import as_text, run

    db = SessionLocal()
    try:
        rep = run(db, now=T0 + timedelta(hours=72), days=days, include_all=True)
        return rep, as_text(rep)
    finally:
        db.close()


def _row(rep, sid):
    return next(r for r in rep["rows"] if r["signal_id"] == sid)


def test_the_clock_is_the_fire_time_unless_that_is_after_the_hearing():
    from scripts.signal_hit_check import replay_clock

    sig = SimpleNamespace(created_at=HEARD, fired_at=HEARD + timedelta(hours=2) - timedelta(seconds=4))
    start, clock, note, ahead = replay_clock(sig)
    assert start == HEARD and clock == "HEARD" and ahead == 7196.0
    assert "AFTER the platform heard" in note and "impossible" in note
    # a normal print: fired a moment before it was heard -> its own fire time, no note
    assert replay_clock(SimpleNamespace(created_at=HEARD, fired_at=T0)) == (T0, "FIRED", "", None)
    # two honest clocks a moment apart are not a wrong stamp: the sender's time stands, nothing is counted
    near = HEARD + timedelta(seconds=20)
    assert replay_clock(SimpleNamespace(created_at=HEARD, fired_at=near)) == (near, "FIRED", "", None)
    assert replay_clock(SimpleNamespace(created_at=HEARD, fired_at=HEARD + timedelta(seconds=61)))[1] == "HEARD"
    # a fire time hours BEFORE the hearing is a late delivery, never "fixed": the sender's time stands
    old = T0 - timedelta(hours=46)
    assert replay_clock(SimpleNamespace(created_at=HEARD, fired_at=old))[:2] == (old, "FIRED")
    # no fire time at all: the heard time, and it is not counted as a wrong stamp
    start, clock, note, ahead = replay_clock(SimpleNamespace(created_at=HEARD, fired_at=None))
    assert (start, clock, ahead) == (HEARD, "HEARD", None) and "no fire time" in note
    # naive datetimes (SQLite hands them back naive) are read as UTC, the same as everywhere else here
    naive = replay_clock(SimpleNamespace(created_at=HEARD.replace(tzinfo=None), fired_at=(HEARD + timedelta(hours=2)).replace(tzinfo=None)))
    assert naive[0] == HEARD and naive[1] == "HEARD"


def test_a_print_stamped_two_hours_ahead_is_replayed_from_when_it_was_heard_and_the_old_answer_stays_beside(client):
    """The fault itself, on 15m bars only: the trade won in the first half hour; two hours later the same levels
    lost. The old rule looked only at the second story."""
    _print(client, "NQ:T58A:NQ-Q1", "T58A", "BUY", 100.0, 99.0, 101.0, fired=T0 + timedelta(hours=2),
           outcome="win", plan_status="reached TP1", event="tp1")
    _bars("T58A", "15m", {15: (99.9, 100.4), 30: (100.2, 101.2),                 # fill, then TP1 — the real trade
                          45: (100.3, 100.8), 60: (100.3, 100.8), 75: (100.3, 100.8), 90: (100.3, 100.8),
                          105: (100.3, 100.8), 120: (100.3, 100.8),
                          135: (99.9, 100.4), 150: (98.8, 100.0)})               # after the stamp: fill, then SL
    rep, text = _run()
    r = _row(rep, "NQ:T58A:NQ-Q1")
    assert r["clock"] == "HEARD" and r["printed_at"] == HEARD and round(r["clock_ahead_s"]) == 7196
    assert r["candle_outcome"] == "TP1" and r["verdict"] == "AGREE" and r["replay_tf"] == "15m" and r["rule"] == "hit-replay-v2"
    assert r["old"] == {"rule": "hit-replay-v1", "printed_at": T0 + timedelta(hours=2), "feed_tf": "15m",
                        "candle_outcome": "SL", "verdict": "DISAGREE", "r": -1.0, "bars": 2, "entry_touched": True}
    assert rep["clock"]["fire_time_after_heard"] >= 1 and rep["clock"]["ahead_by_h"]["+2 h"] >= 1
    assert rep["old"]["rows_whose_candle_outcome_changed"] >= 1 and rep["old"]["by_verdict"]["DISAGREE"] >= 1
    fam = rep["cells"]["NQ:T58A:NQ"]["all"]
    assert (fam["tp1"], fam["sl"], fam["win_pct"]) == (1, 0, 100) and fam["old"] == {"decided": 1, "tp1": 0, "sl": 1, "win_pct": 0, "net_r": -1.0}
    assert "HEARD-CLOCK (old rule: SL)" in text and "OLD RULE hit-replay-v1" in text and "+2 h 1" in text.replace(":", "")


def test_one_minute_bars_order_what_a_fifteen_minute_bar_cannot(client):
    """Entry, TP1 and SL all inside one 15m bar: the old rule could only say CANNOT SEPARATE. The 1m bars are there
    for the whole stretch and say TP1 came first."""
    _print(client, "NQ:T58B:NQ-S1", "T58B", "BUY", 100.0, 99.0, 101.0, fired=T0, outcome="win", plan_status="reached TP")
    _bars("T58B", "15m", {0: (100.2, 100.6), 15: (98.9, 101.2), 30: (99.5, 100.0)})
    one = {m: (100.2, 100.6) for m in range(0, 45)}
    one.update({16: (99.95, 100.3), 18: (100.4, 101.2), 25: (98.9, 99.6)})          # fill, TP1, and only then the stop
    _bars("T58B", "1m", one)
    rep, _ = _run()
    r = _row(rep, "NQ:T58B:NQ-S1")
    assert r["replay_tf"] == "1m" and r["candle_outcome"] == "TP1" and r["verdict"] == "AGREE" and r["sources"] == ["t5258"]
    assert r["clock"] == "FIRED" and r["clock_ahead_s"] is None and r["bars"] == 44          # the bars that OPEN after the print
    assert r["old"]["candle_outcome"] == "SL" and r["old"]["verdict"] == "CANNOT SEPARATE"
    assert rep["replay_tfs"]["1m"] >= 1 and rep["fine_feeds"] is True


def test_a_hole_in_the_fine_feed_sends_the_row_to_the_next_coarser_feed_never_to_a_wrong_answer(client):
    """Same market as above, three prints. 1m bars with a hole where the stop was hit would say TP1 never followed
    by anything — or, worse, miss the fill. The row must fall back: to 5m where that is whole, to 15m where not."""
    for sym in ("T58C", "T58D", "T58E"):
        _print(client, f"NQ:{sym}:NQ-P1", sym, "BUY", 100.0, 99.0, 101.0, fired=T0, outcome="loss", plan_status="hit SL")
        _bars(sym, "15m", {0: (100.2, 100.6), 15: (99.9, 100.6), 30: (98.9, 100.4), 45: (99.0, 99.6)})
    # T58C: 1m has only 5 bars in the 15:00-15:30 quarter (the fill is in the hole) -> 5m, whole, says fill then SL
    _bars("T58C", "1m", {**{m: (100.2, 100.6) for m in range(0, 15)}, **{m: (100.2, 100.6) for m in range(15, 20)},
                         **{m: (99.2, 99.6) for m in range(30, 60)}})
    _bars("T58C", "5m", {0: (100.2, 100.6), 5: (100.2, 100.6), 10: (100.2, 100.6), 15: (100.1, 100.6), 20: (99.9, 100.4),
                         25: (99.95, 100.3), 30: (98.9, 100.1), 35: (99.0, 99.6), 40: (99.0, 99.6), 45: (99.0, 99.6),
                         50: (99.0, 99.6), 55: (99.0, 99.6)})
    # T58D: the same 1m hole, and 5m is missing one bar of the quarter the stop fell in -> 15m
    _bars("T58D", "1m", {m: (100.2, 100.6) for m in range(0, 20)})
    _bars("T58D", "5m", {0: (100.2, 100.6), 5: (100.2, 100.6), 10: (100.2, 100.6), 15: (100.1, 100.6), 20: (99.9, 100.4),
                         25: (99.95, 100.3), 30: (98.9, 100.1), 40: (99.0, 99.6)})
    # T58E: no fine bars at all -> 15m, and the answer is the old rule's own
    rep, _ = _run()
    c, d, e = (_row(rep, f"NQ:{s}:NQ-P1") for s in ("T58C", "T58D", "T58E"))
    assert (c["replay_tf"], c["candle_outcome"], c["verdict"]) == ("5m", "SL", "AGREE")
    assert (d["replay_tf"], d["candle_outcome"], d["verdict"]) == ("15m", "SL", "AGREE")
    assert (e["replay_tf"], e["candle_outcome"]) == ("15m", "SL") and e["old"]["candle_outcome"] == "SL"
    assert e["bars"] == e["old"]["bars"] == 3


def test_an_undecided_print_needs_the_fine_feed_for_the_whole_horizon(client):
    """Nothing touched the entry on the 1m bars that exist — but they stop after 40 minutes while the 15m feed goes
    on and DOES touch it. "Never touched" from a feed that ended early would be false: the 15m bars decide."""
    _print(client, "NQ:T58F:NQ-R1", "T58F", "SELL", 105.0, 106.0, 104.0, fired=T0, status="cancelled", plan_status="expired unfilled")
    _bars("T58F", "15m", {0: (100.2, 100.6), 15: (100.2, 100.6), 30: (100.2, 100.6), 45: (104.0, 105.2), 60: (103.8, 104.5)})
    _bars("T58F", "1m", {m: (100.2, 100.6) for m in range(0, 40)})
    rep, _ = _run()
    r = _row(rep, "NQ:T58F:NQ-R1")
    assert r["replay_tf"] == "15m" and r["entry_touched"] is True and r["candle_outcome"] == "TP1"
    # and the sender said nothing filled: the row is in the cut that says so, not in "approved", not in "rejected"
    from scripts.signal_hit_check import NOT_FILLED_CUT

    cuts = rep["cells"]["NQ:T58F:NQ"]
    assert cuts[NOT_FILLED_CUT]["n"] == 1 and cuts[NOT_FILLED_CUT]["tp1"] == 1 and cuts["approved"]["n"] == 0 and cuts["rejected"]["n"] == 0
    assert rep["cells"]["ALL"][NOT_FILLED_CUT]["n"] >= 1


def test_the_frozen_replay_reads_plain_numbers_exactly_as_it_reads_candle_objects():
    """`_Slice` hands `resolve_detailed` bars made from arrays. Same rule, same answer, key for key — on random
    markets, both sides, and at the edges (first bar decides, nothing decides, one bar only)."""
    from app.services.collector import resolve_detailed
    from scripts.signal_hit_check import _FineBars, same_bar

    rnd = random.Random(58)
    base = datetime(2026, 12, 1, tzinfo=timezone.utc)
    now = base + timedelta(days=30)
    seen = set()
    for case in range(120):
        px, rows = 1000.0, []
        for i in range(rnd.choice((1, 3, 40, 400))):
            o = px
            px += rnd.uniform(-3, 3)
            rows.append((base + timedelta(minutes=i), max(o, px) + rnd.uniform(0, 2), min(o, px) - rnd.uniform(0, 2), px, "feedA" if i % 7 else "feedB"))
        feed = _FineBars("1m", rows, base - timedelta(hours=1), now)
        objs = [SimpleNamespace(ts=t, high=h, low=lo, close=c) for t, h, lo, c, _ in rows]
        cut = rnd.randrange(0, len(rows))
        start = rows[cut][0] if case % 3 else rows[cut][0] + timedelta(seconds=30)
        sl = feed.after(start, 200)
        ref = [o for o in objs if o.ts > start][:200]
        assert len(sl) == len(ref) and bool(sl) == bool(ref)
        if not ref:
            continue
        assert sl[0].ts == ref[0].ts and sl[-1].close == ref[-1].close and sl[-1].ts == ref[-1].ts
        d = rnd.choice(("BUY", "SELL"))
        e = ref[0].close + rnd.uniform(-4, 4)
        risk = rnd.uniform(1, 8)
        stop, tp = (e - risk, e + risk * 1.3) if d == "BUY" else (e + risk, e - risk * 1.3)
        a, b = resolve_detailed(d, e, stop, tp, sl), resolve_detailed(d, e, stop, tp, ref)
        assert a == b, (case, a, b)
        if a["outcome"] in ("TP1", "SL"):
            assert sl[sl.read - 1].ts == next(o.ts for i, o in enumerate(ref) if resolve_detailed(d, e, stop, tp, ref[:i + 1])["outcome"] == a["outcome"])
        assert same_bar(d, e, stop, tp, sl) == same_bar(d, e, stop, tp, ref)
        seen.add(a["outcome"])
    assert {"TP1", "SL", "NO-FILL", "TIMEOUT"} <= seen
    # a forming bar is never handed over; a feed asked about a time before it was loaded says so (None), not "empty"
    feed = _FineBars("5m", [(base, 2, 1, 1.5, "x"), (base + timedelta(minutes=5), 2, 1, 1.5, "x")], base, base + timedelta(minutes=9))
    assert len(feed.t) == 1 and feed.after(base - timedelta(minutes=1), 10) is None and len(feed.after(base - timedelta(seconds=0), 10)) == 0
    assert feed.after(base, 10).sources() == [] and _FineBars("1m", [(base, 2, 1, 1.5, "")], base, now).after(base - timedelta(0), 5) is not None


def test_the_page_says_which_rule_it_is_and_keeps_the_old_numbers_beside(client, user_client):
    _print(client, "NQ:T58G:NQ-Q1", "T58G", "BUY", 100.0, 99.0, 101.0, fired=T0 + timedelta(hours=2), outcome="win", plan_status="reached TP1")
    _bars("T58G", "15m", {15: (99.9, 100.4), 30: (100.2, 101.2), 135: (99.9, 100.4), 150: (98.8, 100.0)})
    page = user_client.get("/hits?days=6").text
    assert 'id="hit-rule"' in page and "RULE hit-replay-v2" in page and "OLD RULE hit-replay-v1" in page
    assert "old win%" in page and "old net R" in page and "never filled" in page
    assert "a print cannot fire after it was heard" in page and "feed 1m / 5m / 15m closed bars" in page
    assert "fire time AFTER the platform heard it" in page and "+2 h:" in page
    row = page[page.index("NQ:T58G:NQ-Q1"):][:2400]
    assert "(old SL)" in row and "⏱" in row and "15m" in row


def test_the_second_witness_read_for_everyone_at_once_is_the_report_read_one_by_one(client, monkeypatch):
    """Every signal, decision row and trade the suite has stored so far: the report with two batched reads must be
    the report with two reads per print — the executor's word and the broker's row are the same rows either way."""
    import json

    from app.database import SessionLocal
    from scripts import signal_hit_check as H

    _print(client, "NQ:T58H:NQ-Q1", "T58H", "BUY", 100.0, 99.0, 101.0, fired=T0, outcome="win", plan_status="reached TP1")
    for n, word in enumerate(("accepted", "executed"), start=1):            # two decision rows: the NEWEST one is the word
        r = client.post("/webhooks/brain/decision", headers=H_, json={
            "system": "v7", "signal_id": "NQ:T58H:NQ-Q1", "symbol": "T58H", "status": word, "ticket": f"58000{n}",
            "executor_status": f"placed-{n}", "exec_sl": 99.0 - n, "exec_tp": 101.0 + n})
        assert r.status_code == 200, r.text
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        batched = H.run(db, now=now, days=14, include_all=True)
        row = next(x for x in batched["rows"] if x["signal_id"] == "NQ:T58H:NQ-Q1")
        assert row["exec_ticket"] == "580002" and row["exec_status"] == "placed-2" and row["exec_sl"] == 97.0
        monkeypatch.setattr(H, "_Words", lambda db, sigs: None)
        one_by_one = H.run(db, now=now, days=14, include_all=True)
    finally:
        db.close()
    assert sum(1 for x in batched["rows"] if x["exec_ticket"]) >= 1 and sum(1 for x in batched["rows"] if x["broker_ticket"]) >= 1
    assert json.dumps(batched, default=str, sort_keys=True) == json.dumps(one_by_one, default=str, sort_keys=True)


def test_cleanup_5258():
    from app.database import SessionLocal
    from app.models.trading import Candle, Signal, SignalEvent

    db = SessionLocal()
    try:
        ids = [s.id for s in db.query(Signal).filter(Signal.signal_id.like("NQ:T58%")).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
        from app.models.trading import DecisionEvent, SignalAttribution

        db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("NQ:T58%")).delete(synchronize_session=False)
        db.query(SignalAttribution).filter(SignalAttribution.signal_id.like("NQ:T58%")).delete(synchronize_session=False)
        db.query(Candle).filter(Candle.source == "t5258").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
