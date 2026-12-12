"""v5.230 — GROUP S of `/sources`: the signal senders (rule `signal-senders-v1`).

Shyam, 24 Nov: "there have 2 EA send signal to web. so that performance i want to see, also i want to see card
pine v18 … all different." Each test is one promise of that group:

  - three senders, each from its own rows: Pine v18 (the session caller's rows left out), the MT5 EA sensor,
    the NQ-EA per account mode;
  - no headline win rate on a sender card — the rates are per signal type or plan kind, never added together;
  - an outcome is the row's own word, a signal without one is counted as without one, never as a loss;
  - no R: the break-even is the PLANNED one and says so; nothing reads as 0 when it is not known;
  - the grouped read and the row-by-row fallback give the same cards;
  - a fault is a named fault on the page, and a snapshot from before this group is "not loaded yet".
"""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.database import SessionLocal

ROOT = Path(__file__).resolve().parents[1]
UTC = timezone.utc


def test_a_type_is_what_the_sender_named_and_a_side_is_not_a_type():
    from app.services import signal_senders as SS

    assert SS.family("PULLBACK", "BUY") == "PULLBACK" and SS.family(None, "smart_scalp") == "SMART_SCALP"
    assert SS.family("", "BUY") == SS.family(None, None) == SS.family("", "SELL") == "UNKNOWN"
    assert SS.family("fib_retrace", "SELL") == "FIB_RETRACE" and SS.family("", "BREAKOUT") == "BREAKOUT"
    # v5.232 — the brain's mirror of a Pine alert names no type; its id does (`PB-SELL-20261125103000`)
    assert SS.family(None, None, "PB") == "PB- (id prefix)" and SS.family("", "BUY", "pb") == "PB- (id prefix)"
    assert SS.family(None, None, "SS") == "SMART_SCALP (from id)" and SS.family(None, None, "SC") == "SESSION_CALLER (from id)"
    assert SS.family("PULLBACK", None, "SS") == "PULLBACK"                       # the payload's word outranks the id
    for not_a_prefix in ("", None, "20261125103000", "TOOLONGPREFIX", "V7 X"):
        assert SS.family(None, None, not_a_prefix) == "UNKNOWN"
    assert SS.is_session_caller("session_caller", None) and SS.is_session_caller(None, "SESSION_CALLER")
    assert not SS.is_session_caller("pine", "18.12")


def test_the_break_even_is_the_planned_one_and_unknown_without_a_plan():
    from app.services import signal_senders as SS

    assert SS.planned_break_even(1.0) == 50.0 and SS.planned_break_even(3.0) == 25.0
    assert SS.planned_break_even(None) is None and SS.planned_break_even(0) is None
    none = SS.stat_row("X", 5, 0, 0, 0, 0.0, 0)
    assert none["n"] == 0 and none["win_rate"] is None and none["ci"] is None and none["planned_be"] is None
    assert none["sent"] == 5 and "no outcome on record" in none["reading"]
    few = SS.stat_row("X", 30, 6, 6, 0, 24.0, 12)
    assert few["n"] == 12 and few["win_rate"] == 50.0 and few["avg_rr"] == 2.0 and few["planned_be"] == 33.3
    assert few["evidence"] == "UNPROVEN" and "counts only" in few["reading"]
    many = SS.stat_row("X", 400, 60, 140, 0, 200.0, 200)
    assert many["evidence"] == "JUDGEABLE" and many["planned_be"] == 50.0 and "BELOW the planned break-even" in many["reading"]
    assert "CONTAINS the planned break-even" in SS.stat_row("X", 60, 15, 15, 0, 30.0, 30)["reading"]
    assert "nothing to be read against" in SS.stat_row("X", 60, 15, 15, 0, 0.0, 0)["reading"]


def _tuple(symbol, status, outcome, type_w, n=1, rr=2.0, origin=None, day="2026-11-20", prefix=""):
    at = datetime(2026, 11, 20, 12, tzinfo=UTC)
    return (symbol, status, outcome, type_w, "BUY", origin, None, prefix, day, n, rr * n, n, at, at)


def test_a_brain_sender_card_keeps_its_types_apart_and_has_no_headline_rate():
    from app.services import signal_senders as SS

    rows = [_tuple("GOLD", "closed", "win", "PULLBACK", n=3), _tuple("GOLD", "closed", "loss", "PULLBACK", n=1),
            _tuple("SILVER", "closed", "loss", "SMART_SCALP", n=4), _tuple("SILVER", "rejected", "", "SMART_SCALP", n=10),
            _tuple("GOLD", "closed", "be", "PULLBACK", n=1, day="2026-11-21"),
            _tuple("GOLD", "closed", "win", "SESSION", n=50, origin="session_caller")]
    card = SS.build_brain_sender(rows, card_id="S1", name="Pine v18", technical="t", born="b", see="A1",
                                 skip_session_caller=True)
    assert card["sent"] == 19 and card["with_outcome"] == 9 and card["without_outcome"] == 10      # the 50 are not Pine's
    assert card["days"] == 2 and card["state"] == "POSTED"
    assert "win_rate" not in card and "wins" not in card and "net" not in card              # no pooled number exists
    by_type = {r["label"]: r for r in card["tables"][0]["rows"]}
    assert set(by_type) == {"PULLBACK", "SMART_SCALP"}
    assert (by_type["PULLBACK"]["sent"], by_type["PULLBACK"]["n"], by_type["PULLBACK"]["wins"],
            by_type["PULLBACK"]["losses"], by_type["PULLBACK"]["flat"]) == (5, 5, 3, 1, 1)
    assert by_type["PULLBACK"]["win_rate"] == 60.0
    scalp = by_type["SMART_SCALP"]
    assert (scalp["sent"], scalp["n"], scalp["wins"], scalp["losses"]) == (14, 4, 0, 4)     # ten rejected: no outcome, not ten losses
    assert dict(card["statuses"]) == {"closed": 9, "rejected": 10}
    kept = SS.build_brain_sender(rows, card_id="S2", name="x", technical="t", born="b", see="", skip_session_caller=False)
    assert kept["sent"] == 69                                                   # only S1 leaves the session caller out
    # a Pine row with no type in its payload lands on its id's own line, never pooled under UNKNOWN
    typed = SS.build_brain_sender([_tuple("GOLD", "closed", "win", None, n=2, prefix="PB"),
                                   _tuple("GOLD", "closed", "loss", None, n=1, prefix="SS"),
                                   _tuple("GOLD", "rejected", "", None, n=4, prefix="")],
                                  card_id="S1", name="x", technical="t", born="b", see="", skip_session_caller=True)
    assert {r["label"]: r["sent"] for r in typed["tables"][0]["rows"]} == {
        "PB- (id prefix)": 2, "SMART_SCALP (from id)": 1, "UNKNOWN": 4}
    assert "council" in typed["judged_by"] and "brain's own journal" in typed["outcome_is"]     # the council's card
    own = SS.build_brain_sender([], card_id="S2", name="x", technical="t", born="b", see="", skip_session_caller=False,
                                judged_by="nobody", outcome_is="its own word", record="its own record")
    assert (own["judged_by"], own["outcome_is"], own["record"]) == ("nobody", "its own word", "its own record")
    silent = SS.build_brain_sender([], card_id="S2", name="x", technical="t", born="b", see="", skip_session_caller=False)
    assert silent["state"] == "NEVER POSTED" and silent["sent"] == 0 and silent["tables"] == [] and "silent" in silent["note"]


def _plan(kind, plan_status, mode="demo", symbol="XAUUSD", rr=1.5, status="closed", outcome="", n=1):
    at = datetime(2026, 11, 22, 9, tzinfo=UTC)
    return (("GOLD" if symbol == "XAUUSD" else "SILVER"), symbol, kind, kind, "5", plan_status, status, outcome, mode, "3.4",
            "180915" if symbol == "XAUUSD" else "180916", "2026-11-22", n, rr * n, n, at, at)


def test_the_ea_is_one_card_per_account_mode_and_its_own_words_decide_a_plans_fate():
    from app.services import signal_senders as SS

    rows = [_plan("QML", "reached TP1"), _plan("QML", "hit SL"), _plan("QML", "FALSE BREAK"),
            _plan("QML", "expired unfilled", status="cancelled"), _plan("PULLBACK", "reached TP1", symbol="XAGUSD"),
            _plan("PULLBACK", "FILLED - RUNNING", status="executed", outcome="open"),
            _plan("RADAR", "hit SL", mode="real"), _plan("SCALP", "reached TP", mode="real")]
    cards = SS.build_ea_senders(rows)
    assert [c["id"] for c in cards] == ["S3", "S4"] and "DEMO account" in cards[0]["name"] and "REAL account" in cards[1]["name"] and "NRTR EAs" in cards[0]["name"]
    demo = {r["label"]: r for r in cards[0]["tables"][0]["rows"]}
    qml = demo["QML"]
    assert (qml["sent"], qml["filled"], qml["no_fill"], qml["n"], qml["wins"], qml["losses"], qml["false_break"]) == (4, 3, 1, 3, 1, 2, 1)
    assert qml["win_rate"] == 33.3 and qml["avg_rr"] == 1.5 and qml["planned_be"] == 40.0
    pb = demo["PULLBACK"]
    assert (pb["sent"], pb["filled"], pb["running"], pb["n"], pb["wins"]) == (2, 2, 1, 1, 1)      # a running plan is not a result
    assert cards[0]["sent"] == 6 and cards[0]["with_outcome"] == 4 and cards[0]["without_outcome"] == 2
    assert "win_rate" not in cards[0] and "EA 3.4" in cards[0]["technical"]
    assert {r["label"] for r in cards[0]["tables"][2]["rows"]} == {"XAUUSD", "XAGUSD"}
    by_ea = {r["label"]: r for r in cards[0]["tables"][1]["rows"]}                 # one line per EA, by its magic number
    assert set(by_ea) == {"magic 180915 · EA 3.4", "magic 180916 · EA 3.4"} and by_ea["magic 180916 · EA 3.4"]["sent"] == 1
    real = {r["label"]: r for r in cards[1]["tables"][0]["rows"]}
    assert set(real) == {"RADAR", "SCALP"} and real["SCALP"]["wins"] == 1 and real["RADAR"]["losses"] == 1
    assert "REAL account by the EA's own word" in cards[1]["see"] and "REAL account" not in cards[0]["see"]
    # a group of n is n plans: the same card as n single rows
    assert SS.build_ea_senders([_plan("QML", "hit SL", n=3), _plan("QML", "reached TP1", n=2)]) == SS.build_ea_senders(
        [_plan("QML", "hit SL")] * 3 + [_plan("QML", "reached TP1")] * 2)
    none = SS.build_ea_senders([])
    assert len(none) == 1 and none[0]["state"] == "NEVER POSTED" and none[0]["tables"] == []


@pytest.fixture()
def sender_rows(client):
    from app.models.trading import Signal

    db = SessionLocal()
    now = datetime.now(UTC)

    def sig(i, system, symbol, status, outcome, payload, rr=2.0):
        return Signal(signal_id=f"SS5230-{system}-{i}", system=system, symbol=symbol, direction="BUY", entry=1.0, sl=0.9,
                      tp1=1.2, rr=rr, status=status, outcome=outcome, raw_payload=payload, created_at=now - timedelta(hours=i))

    pine = Signal(signal_id="PB-BUY-SS5230A", system="v18", symbol="SS_GOLD", direction="BUY", entry=1.0, sl=0.9, tp1=1.2,
                  rr=2.0, status="approved", outcome="", raw_payload={"direction": "BUY", "grade": "A"}, created_at=now)
    rows = [pine, sig(1, "v18", "SS_GOLD", "closed", "win", {"type": "PULLBACK", "signal": "BUY"}),
            sig(2, "v18", "SS_GOLD", "closed", "loss", {"type": "PULLBACK", "signal": "BUY"}),
            sig(3, "v18", "SS_GOLD", "rejected", "", {"type": "SMART_SCALP"}),
            sig(4, "v18", "SS_GOLD", "closed", "win", {"origin": "session_caller", "type": "SESSION_CALL"}),
            sig(5, "mt5", "SS_SILVER", "closed", "loss", {"type": "PULLBACK"}, rr=1.0),
            sig(6, "NQ-EA", "SS_GOLD", "closed", "win", {"system": "NQ-EA", "plan_kind": "QML", "plan_status": "reached TP1",
                                                         "account_mode": "demo", "symbol": "SS_XAU", "rr": 1.2, "tf": "5"}),
            sig(7, "NQ-EA", "SS_GOLD", "closed", "loss", {"system": "NQ-EA", "plan_kind": "QML", "plan_status": "hit SL",
                                                          "account_mode": "demo", "symbol": "SS_XAU", "rr": 1.2, "tf": "5"})]
    db.add_all(rows)
    db.commit()
    yield db
    for r in rows:
        db.delete(r)
    db.commit()
    db.close()


def _mine(card, table=0):
    return {r["label"]: r for r in card["tables"][table]["rows"]} if card["tables"] else {}


def test_the_stored_rows_reach_their_own_card_and_the_two_readers_agree(sender_rows):
    from app.services import signal_senders as SS

    db = sender_rows
    out = SS.compute(db)
    assert out["fault"] == "" and out["rule"] == "signal-senders-v1"
    cards = {c["id"]: c for c in out["cards"]}
    pine_sym = _mine(cards["S1"], 1)["SS_GOLD"]
    assert (pine_sym["sent"], pine_sym["n"], pine_sym["wins"], pine_sym["losses"]) == (4, 2, 1, 1)   # not the session caller's row
    assert _mine(cards["S1"], 0)["PB- (id prefix)"]["sent"] == 1                   # typed by its id, on this database too
    assert "council does not judge" in cards["S2"]["judged_by"] and "EA's own word" in cards["S2"]["outcome_is"]
    assert "council" in cards["S1"]["judged_by"] and "not to the brain" in cards["S2"]["born"]
    assert _mine(cards["S2"], 1)["SS_SILVER"]["losses"] == 1 and _mine(cards["S2"], 1)["SS_SILVER"]["planned_be"] == 50.0
    ea = next(c for c in out["cards"] if c["name"].startswith("NQ-EA") and "DEMO" in c["name"])
    assert _mine(ea, 2)["SS_XAU"]["wins"] == 1 and _mine(ea, 2)["SS_XAU"]["losses"] == 1
    assert list(_mine(ea, 1)) == ["magic not stated"]
    # the grouped read and the row-by-row fallback: the same card, line for line
    assert SS.build_ea_senders(SS._ea_grouped_rows(db)) == SS.build_ea_senders(SS._ea_streamed_rows(db))
    for system, skip in (("v18", True), ("mt5", False)):
        kw = dict(card_id="S", name="n", technical="t", born="b", see="", skip_session_caller=skip)
        assert SS.build_brain_sender(SS._grouped_rows(db, system), **kw) == SS.build_brain_sender(SS._streamed_rows(db, system), **kw)


def test_the_grouped_read_failing_falls_back_and_a_total_failure_is_a_named_fault(sender_rows, monkeypatch):
    from app.services import signal_senders as SS

    db = sender_rows
    good = SS.compute(db)
    monkeypatch.setattr(SS, "_grouped_rows", lambda db, system: (_ for _ in ()).throw(RuntimeError("no such operator")))
    monkeypatch.setattr(SS, "_ea_grouped_rows", lambda db: (_ for _ in ()).throw(RuntimeError("no such operator")))
    assert SS.compute(db) == good                                   # the fallback reads the same rows
    monkeypatch.setattr(SS, "_streamed_rows", lambda db, system: (_ for _ in ()).throw(RuntimeError("database is gone")))
    bad = SS.compute(db)
    assert bad["cards"] == [] and bad["fault"].startswith("RuntimeError: database is gone")


def _render(p):
    from jinja2 import StrictUndefined

    from app.templating import templates

    source = (ROOT / "app/templates/dash/source_cards.html").read_text()
    body = source.replace('{% extends "dash/_base.html" %}', "").replace("{% block content %}", "").replace("{% endblock %}", "")
    return templates.env.overlay(undefined=StrictUndefined).from_string(body).render(p=p)


def _page(monkeypatch, group_s):
    from app.services import source_cards as SC

    snap = {"rule": SC.RULE, "join_rule": SC.JOIN_RULE, "group_a": [], "group_b": [], "group_c": [], "ledgers": [],
            "orders_seen": 0, "snap_as_of": 0, "snap_age_s": 30, "snap_state": "FRESH"}
    if group_s is not None:
        snap["group_s"] = group_s
    monkeypatch.setattr(SC.CARDS, "cached", lambda db: snap)
    db = SessionLocal()
    try:
        return SC.page(db, datetime.now(UTC))
    finally:
        db.close()


def test_the_page_draws_every_sender_card_strictly_with_no_headline_rate_and_no_control(sender_rows, monkeypatch):
    from app.services import signal_senders as SS

    p = _page(monkeypatch, SS.compute(sender_rows))
    assert p["senders_loaded"] and not p["senders_fault"] and len(p["group_s"]) >= 3
    html = _render(p)
    block = html[html.index('id="group-s"'):html.index('id="group-c"')]
    assert "GROUP S — SIGNAL SENDERS" in block and block.count('class="ss-card') == len(p["group_s"])
    for cid in ("S1", "S2", "S3"):
        assert f'data-card="{cid}"' in block
    assert "Pine v18 (sensor BSv18)" in block and "MT5 EA sensor (BSmt5)" in block and "NQ-EA · the NRTR EAs" in block and "by EA" in block
    assert "There is no headline win rate" in block and "PLANNED" in block and "Where the money is" in block
    assert "SS_GOLD" in block and "SS_XAU" in block and "planned break-even" in block
    for control in ("<form", "<button", "<input", "<select", "method=\"post\""):
        assert control not in block.lower(), control
    for word in ("best", "rank", "total", "winner"):                # the page's law: no ranking, no total
        assert not re.search(rf"\b{word}\b", re.sub(r"no total|no ranking|no \"best\"", "", block.lower())), word
    assert html.index('id="group-b"') < html.index('id="group-s"') < html.index('id="group-c"') if 'id="group-b"' in html else True


def test_a_snapshot_from_before_this_group_is_not_loaded_and_a_fault_is_named(monkeypatch):
    old = _render(_page(monkeypatch, None))
    assert 'id="ss-loading"' in old and "NOT LOADED YET" in old and 'class="ss-card' not in old
    bad = _render(_page(monkeypatch, {"rule": "signal-senders-v1", "cards": [], "fault": "RuntimeError: database is gone"}))
    assert 'id="ss-fault"' in bad and "RuntimeError: database is gone" in bad and "not affected" in bad
    # a card cached with a key missing still renders: every key is completed where it is served
    thin = _render(_page(monkeypatch, {"cards": [{"id": "S1", "name": "Pine v18", "tables": [{"rows": [{"label": "PULLBACK"}]}]}]}))
    assert 'data-card="S1"' in thin and "PULLBACK" in thin and "UNKNOWN" in thin


def test_the_group_reads_only_and_nothing_that_decides_reads_it():
    src = (ROOT / "app/services/signal_senders.py").read_text()
    for verb in ("db.add(", "db.delete(", "db.commit(", ".update(", "db.execute(", "db.merge("):
        assert verb not in src, verb
    for path in (ROOT / "app").rglob("*.py"):
        if path.name in ("signal_senders.py", "source_cards.py"):
            continue
        assert "signal_senders" not in path.read_text(), f"{path} reads the sender cards"


def test_the_box_check_prints_every_card_names_a_fallback_and_writes_nothing(sender_rows, capsys, monkeypatch):
    """`scripts.senders_check` — the first witness of GROUP S on PostgreSQL. It must say which read ran, print the
    cards, and add nothing."""
    from sqlalchemy import func

    from app.models.trading import Signal
    from app.services import signal_senders as SS
    from scripts import senders_check

    before = sender_rows.query(func.count(Signal.id)).scalar()
    assert senders_check.main([]) == 0
    out = capsys.readouterr().out
    assert out.count("  OK    ") == 3 and "FALLS BACK" not in out and "fault: none" in out
    assert "S1 · Pine v18 (sensor BSv18) · POSTED" in out and "S2 · MT5 EA sensor (BSmt5)" in out and "NRTR EAs" in out
    assert "SS_GOLD" in out and "planned break-even" in out and "Nothing was written" in out
    monkeypatch.setattr(SS, "_ea_grouped_rows", lambda db: (_ for _ in ()).throw(RuntimeError("operator does not exist")))
    assert senders_check.main([]) == 0
    again = capsys.readouterr().out
    assert "FALLS BACK  NRTR EAs (NQ-EA): the grouped read raised RuntimeError: operator does not exist" in again
    assert "fault: none" in again and "NRTR EAs" in again.split("== 2")[1]          # the page still has the card
    assert sender_rows.query(func.count(Signal.id)).scalar() == before
    src = open(senders_check.__file__).read()
    for verb in ("db.add(", "db.delete(", "db.commit(", ".update(", "db.execute("):
        assert verb not in src, verb
