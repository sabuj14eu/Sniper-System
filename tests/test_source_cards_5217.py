"""v5.217 — SOURCE CARDS (`/sources`, rule `source-cards-v1`, join `v7-ticket-join-v1`).

Shyam, 2026-11-21: "I want one page: make card — trade source name and win rate." Pinned here, one test
per sentence of the ask:

  * six GROUP A cards always appear, even an empty door (A6 with no row is NEVER POSTED, not missing);
  * a v7 trade joins its card by TICKET only (`order_id = trades.ticket`); the broker comment may only
    confirm or refuse; a trade that joins nothing is KEPT, listed, and sits in no card's statistics;
  * cards are never added together: no total, no rank, and the counts reconcile to the account's tickets;
  * every card carries its win rate WITH its Wilson interval AND its break-even, and the Evidence word;
  * a value the rows cannot give is UNKNOWN (None), never 0;
  * GROUP B is paper, counted by PLANS (the plan of lane-cells-v2 — held equal to it by a test), in R;
  * GROUP C is two cards with no statistics;
  * the state comes from the v7 heartbeat's source_gate inside its window; a stale heartbeat is UNKNOWN;
  * the auto-live-v1 sentence is on A3;
  * the page has no control of any kind, and the join WRITES NOTHING (attribution-v1 is untouched).
"""
from __future__ import annotations

import hashlib
import pathlib
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_routes_5115 import H, _clear_heartbeats, _heartbeat, _v7

ROOT = pathlib.Path(__file__).resolve().parents[1]
V7, V18 = "5217007", "5217018"                      # logins only this file uses
NOW = datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc)


def _t(i, ticket, net, status="closed", comment="", signal_row=None, day=1):
    opened = (NOW - timedelta(days=40 - day)).isoformat()
    return {"id": i, "ticket": ticket, "symbol": "GOLD", "direction": "BUY", "status": status, "net": net,
            "opened": opened, "closed": (NOW - timedelta(days=39 - day)).isoformat() if status == "closed" else None,
            "updated": opened, "comment": comment, "signal_row": signal_row}


def _order(route="UNKNOWN", engine="", sensor="UNKNOWN", sid="", comment=""):
    from app.services.source_cards import merge_order_rows

    return merge_order_rows([{"route": route, "engine": engine, "sensor": sensor, "signal_ref": sid,
                              "broker_comment": comment}])


INFO7 = {"login": V7, "rows": 1, "names": ["v7"], "currency": "USD", "trade_mode": 0, "login_source": "test"}
INFO18 = {"login": V18, "rows": 1, "names": ["v18"], "currency": "USD", "trade_mode": 0, "login_source": "test"}
NO_MT5 = {"signals": 0, "first": None, "last": None, "accounts": []}


# ── the figures ──────────────────────────────────────────────────────

def test_the_three_evidence_words_come_from_the_count_alone():
    from app.services.source_cards import evidence_word

    assert [evidence_word(n) for n in (0, 19, 20, 99, 100, 5000)] == [
        "UNPROVEN", "UNPROVEN", "EARLY", "EARLY", "JUDGEABLE", "JUDGEABLE"]


def test_the_bot_sides_own_figures_for_auto_live_come_out_of_the_same_arithmetic():
    """v7's journal, 2026-11-21: 60 closed, 17 wins, average win 32.58, average loss −23.02 — 28.3 %,
    Wilson 18.5–40.8, break-even 41.4 %. The card's arithmetic must give exactly those."""
    from app.services.source_cards import outcome_stats

    s = outcome_stats([32.58] * 17 + [-23.02] * 43, "money")
    assert (s["n"], s["wins"], s["losses"], s["flat"]) == (60, 17, 43, 0)
    assert s["win_rate"] == 28.3 and s["ci"] == [18.5, 40.8] and s["break_even"] == 41.4
    assert s["net"] == round(17 * 32.58 - 43 * 23.02, 2) and s["evidence"] == "EARLY"
    assert "BELOW the break-even" in s["reading"] and "not judged" in s["reading"]


def test_nothing_closed_is_unknown_never_zero():
    from app.services.source_cards import outcome_stats

    s = outcome_stats([], "money")
    assert s["n"] == 0 and s["wins"] == 0 and s["evidence"] == "UNPROVEN"
    for k in ("win_rate", "ci", "avg_win", "avg_loss", "break_even", "net", "per"):
        assert s[k] is None, f"{k} must be UNKNOWN on an empty cell, not a number"


def test_break_even_is_unknown_without_a_win_and_a_loss_and_flat_is_neither():
    from app.services.source_cards import break_even, outcome_stats

    assert break_even(10.0, None) is None and break_even(None, -5.0) is None
    assert break_even(30.0, -10.0) == 25.0
    s = outcome_stats([5.0, 5.0, 0.0], "R")
    assert (s["wins"], s["losses"], s["flat"]) == (2, 0, 1) and s["break_even"] is None
    assert s["win_rate"] == 66.7, "a flat result is in the count and is not a win"


def test_the_reading_never_speaks_under_twenty_and_says_cannot_separate_when_it_cannot():
    from app.services.source_cards import outcome_stats, reading

    assert "no reading" in outcome_stats([1.0] * 10 + [-1.0] * 9, "R")["reading"]
    assert "CONTAINS" in reading(40, [30.0, 55.0], 41.0)
    assert "ABOVE" in reading(200, [60.0, 70.0], 41.0) and "not judged" not in reading(200, [60.0, 70.0], 41.0)
    assert "UNKNOWN" in reading(40, [30.0, 55.0], None)


# ── the join ─────────────────────────────────────────────────────────

def test_a_trade_joins_by_ticket_only_and_the_comment_may_only_confirm_or_refuse():
    from app.services.source_cards import join_v7_trade

    sid = "PINE-5217-1"
    good = "BS_" + hashlib.md5(("BS_" + sid).encode()).hexdigest()[:8]
    orders = {"9001": _order("council_forward", "", "BSv18", sid),
              "9002": _order("independent_bot", "auto-live-v1", "AUTOLIVE", "AL-1")}
    assert join_v7_trade(_t(1, "9001", 5.0), orders)["cell"] == ("council_forward", "", "BSv18")
    assert join_v7_trade(_t(1, "9001", 5.0, comment=good), orders)["comment_check"] == "comment agrees"
    assert join_v7_trade(_t(2, "9002", 5.0), orders)["cell"] == ("independent_bot", "auto-live-v1", "AUTOLIVE")
    # same symbol, same side, same hour — and no row carries its ticket: it joins NOTHING
    assert "no v7 decision row" in join_v7_trade(_t(3, "9003", 5.0), orders)["why"]
    assert "no ticket" in join_v7_trade(_t(4, "", 5.0), orders)["why"]
    bad = join_v7_trade(_t(5, "9001", 5.0, comment="BS_deadbeef"), orders)
    assert "cell" not in bad and bad["why"].startswith("CONFLICT")


def test_a_silent_row_does_not_disagree_but_two_named_routes_do():
    from app.services.source_cards import join_v7_trade, merge_order_rows

    row = lambda route, sensor="UNKNOWN": {"route": route, "engine": "", "sensor": sensor, "signal_ref": "S",  # noqa: E731
                                           "broker_comment": ""}
    spoke = merge_order_rows([row("pine_mirror", "BSv18"), row("UNKNOWN")])     # the close row carries no route
    assert (spoke["route"], spoke["sensor"], spoke["conflict"]) == ("pine_mirror", "BSv18", "")
    two = merge_order_rows([row("pine_mirror"), row("council_forward")])
    assert "two routes" in two["conflict"]
    assert join_v7_trade(_t(1, "7", 1.0), {"7": two})["why"].startswith("CONFLICT")
    assert merge_order_rows([row("UNKNOWN")])["route"] == "UNKNOWN", "route absent stays UNKNOWN, never pine"


def test_one_ticket_stored_under_two_account_rows_is_one_trade():
    from app.services.source_cards import dedupe_by_ticket

    a = {**_t(1, "55", 0.0, status="open"), "updated": "2026-09-15T10:00:00+00:00"}
    b = {**_t(2, "55", 12.5), "updated": "2026-09-16T10:00:00+00:00"}
    kept, set_aside = dedupe_by_ticket([a, b, _t(3, "", 1.0), _t(4, "", 2.0)])
    assert set_aside == 1 and len(kept) == 3
    assert next(t for t in kept if t["ticket"] == "55")["status"] == "closed", "the closed copy is the trade"


# ── GROUP A ──────────────────────────────────────────────────────────

@pytest.fixture()
def group_a():
    from app.services.source_cards import build_group_a

    orders = {}
    v7_trades = []
    i = 0

    def put(n, net, route, engine="", sensor="UNKNOWN"):
        nonlocal i
        for _ in range(n):
            i += 1
            orders[str(i)] = _order(route, engine, sensor, f"S{i}")
            v7_trades.append(_t(i, str(i), net, day=i % 30))

    put(17, 32.58, "independent_bot", "auto-live-v1", "AUTOLIVE")
    put(43, -23.02, "independent_bot", "auto-live-v1", "AUTOLIVE")
    put(3, 10.0, "council_forward", "", "BSv18")
    put(30, 8.0, "UNKNOWN")                                   # before the route field
    put(29, -6.0, "UNKNOWN")
    put(2, 4.0, "pine_mirror", "", "UNKNOWN")                 # a pine_mirror row that names no sensor
    put(1, 9.0, "council_forward", "", "BSmt5")               # born at the MT5 sensor, came through door B
    v7_trades += [_t(900, "900", -5.0), _t(901, "901", 7.0), _t(902, "902", 0.0, status="open")]   # no order row
    v18_signals = {1: {"arm": "v18", "sensor": "BSv18", "signal_id": "P1"},
                   2: {"arm": "v7", "sensor": "", "signal_id": "v7-X"}}
    v18_trades = ([_t(1000 + k, f"A{k}", 12.0, signal_row=1) for k in range(12)]
                  + [_t(1100 + k, f"B{k}", -20.0, signal_row=1) for k in range(8)]
                  + [_t(1200, "C0", 3.0), _t(1201, "C1", 3.0, signal_row=2)])
    v7_cells = {("pine_mirror", "", "BSv18"): {"rows": 40, "traded": 0, "refused_by_mode": 40,
                                               "first": "2026-10-10T09:00:00+00:00", "last": "2026-11-20T09:00:00+00:00",
                                               "refused_first": "2026-10-10T09:00:00+00:00",
                                               "refused_last": "2026-11-20T09:00:00+00:00"}}
    return build_group_a(v7_trades, dict(INFO7), v18_trades, dict(INFO18), orders, v7_cells, v18_signals, NO_MT5)


def _card(a, cid, extra=False):
    return next(c for c in a["cards"] if c["id"] == cid and c["extra"] is extra)


def test_all_six_named_cards_appear_and_each_holds_only_its_own_trades(group_a):
    own = [c["id"] for c in group_a["cards"] if not c["extra"]]
    assert own == ["A1", "A2", "A3", "A4", "A5", "A6", "A7"], "v5.219: the lane engine is the seventh named card"
    a1, a2, a3, a4, a5 = (_card(group_a, k) for k in ("A1", "A2", "A3", "A4", "A5"))
    assert (a1["n"], a1["wins"], a1["net"], a1["login"]) == (20, 12, round(12 * 12.0 - 8 * 20.0, 2), V18)
    assert (a2["n"], a2["wins"], a2["evidence"]) == (3, 3, "UNPROVEN")
    assert (a3["n"], a3["wins"], a3["win_rate"], a3["break_even"], a3["evidence"]) == (60, 17, 28.3, 41.4, "EARLY")
    assert a3["technical"] == "independent_bot × engine auto-live-v1 × AUTOLIVE"
    assert (a5["n"], a5["wins"], a5["technical"]) == (59, 30, "route absent × sensor absent")
    assert a4["n"] == 0 and a4["win_rate"] is None and a4["net"] is None, "an empty door is UNKNOWN, not 0 %"
    assert a4["decisions"]["refused_by_mode"] == 40, "the refusals are the control sample of the closed door"
    for c in group_a["cards"]:
        assert {"n", "wins", "win_rate", "ci", "break_even", "net", "first", "last", "evidence", "born",
                "decides", "login", "technical", "costs", "record"} <= set(c)


def test_a_cell_the_six_names_do_not_cover_gets_its_own_card_and_is_never_added_in(group_a):
    second = _card(group_a, "A4", extra=True)            # pine_mirror with the sensor absent
    assert second["technical"] == "pine_mirror × sensor absent" and second["n"] == 2
    mt5 = [c for c in group_a["cards"] if c["id"] == "A6"]
    assert len(mt5) == 1 and mt5[0]["n"] == 1 and mt5[0]["route"] == "council_forward", (
        "a row born at the MT5 sensor sits on A6 whichever door carried it — never with the Pine-born rows of A2")
    assert _card(group_a, "A2")["n"] == 3


def test_unmatched_tickets_are_kept_listed_and_in_no_cards_statistics(group_a):
    v7, v18 = group_a["ledgers"]
    assert (v7["login"], v7["expected"], v7["matched"], len(v7["unmatched"])) == (V7, 128, 125, 3)
    assert sorted(t["ticket"] for t in v7["unmatched"]) == ["900", "901", "902"]
    assert all("no v7 decision row" in t["why"] for t in v7["unmatched"])
    in_cards = sum(c["trades"] for c in group_a["cards"] if c["login"] == V7)
    assert in_cards + len(v7["unmatched"]) == v7["expected"], "every ticket is on a card or on the list — none lost"
    # the council's account: one trade with no stored link, one whose link names a v7 signal
    assert (v18["expected"], v18["matched"]) == (22, 20)
    assert sorted(t["ticket"] for t in v18["unmatched"]) == ["C0", "C1"]
    assert next(t for t in v18["unmatched"] if t["ticket"] == "C1")["why"].startswith("CONFLICT")
    assert v7["witness"]["matched"] == 118 and v7["witness"]["expected"] == 121


def test_there_is_no_total_no_rank_and_no_best(group_a):
    assert set(group_a) == {"cards", "ledgers", "senders"}     # v5.220: per-ticket senders for the trades route
    for c in group_a["cards"]:
        assert not ({"rank", "best", "total", "score", "position"} & set(c))
    src = (ROOT / "app/services/source_cards.py").read_text()
    assert "sorted(" in src and "key=lambda c: (not c[\"own\"], c[\"technical\"])" in src, (
        "cards are ordered by their name in the spec, never by a result")


# ── GROUP B ──────────────────────────────────────────────────────────

def test_group_b_is_four_paper_cards_counted_by_plans_in_r():
    from app.services.source_cards import build_group_b

    rows = []
    for d in range(25):                                    # 50 plans over 25 days
        ts = NOW - timedelta(days=60 - d)
        rows += [("scalp-v1", "SILVER", 2.0, ts, 3), ("scalp-v1", "SILVER", -1.0, ts + timedelta(hours=1), 1)]
    for k in range(30):                                    # 30 plans, all on ONE day
        rows.append(("swing-v1", "GOLD", 1.0 if k % 2 else -1.0, NOW - timedelta(days=3, minutes=k), 1))
    b = build_group_b(rows, {"scalp-v1": 80, "swing-v1": 31}, {"scalp-v1": NOW.isoformat()}, None)
    assert [(c["id"], c["engine"]) for c in b["cards"]] == [
        ("B1", "scalp-v1"), ("B2", "auto-v1"), ("B3", "session-v1"), ("B4", "swing-v1")]
    scalp, auto, _session, swing = b["cards"]
    assert all(c["login"] == "PAPER" and c["unit"] == "R" for c in b["cards"])
    assert (scalp["n"], scalp["wins"], scalp["win_rate"], scalp["break_even"], scalp["net"]) == (50, 25, 50.0, 33.3, 25.0)
    assert (scalp["bars"], scalp["days"], scalp["proposed"], scalp["evidence"]) == (100, 25, 80, "EARLY")
    assert [s["symbol"] for s in scalp["symbols"]] == ["SILVER"]
    assert auto["n"] == 0 and auto["win_rate"] is None and auto["proposed"] is None, "no plan is UNKNOWN, not 0 %"
    assert swing["n"] == 30 and swing["evidence"] == "UNPROVEN" and "20-day floor" in swing["evidence_why"], (
        "thirty plans of one afternoon are not thirty independent observations")
    assert "gross R" in scalp["costs"] and "not a backtest" in scalp["record"]


def test_the_plan_here_is_the_plan_of_lane_cells_v2(client):
    """Two readers of one definition must count the same thing."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services import lane_cells
    from app.services.source_cards import _plan_rows

    db = SessionLocal()
    sym = "SC5217"
    try:
        db.query(LaneObservation).filter(LaneObservation.symbol == sym).delete(synchronize_session=False)
        base = datetime.now(timezone.utc) - timedelta(days=30)
        for i in range(12):                                # 4 plans (entry 100..103), three bars each
            db.add(LaneObservation(symbol=sym, engine="session-v1", tf="1h", lookback=24,
                                   bar_ts=base + timedelta(hours=i), decision="SELL", order_type="SELL LIMIT",
                                   entry=100.0 + i // 3, sl=105.0 + i, tp1=95.0, structure="LH/LL", atr=1.0,
                                   outcome="TP1" if i // 3 % 2 else "SL", outcome_r=1.5 if i // 3 % 2 else -1.0,
                                   evaluated_at=base))
        db.commit()
        mine: dict = {}
        for engine, symbol, r, _ts, bars in _plan_rows(db):
            m = mine.setdefault(engine, [0, 0.0, 0, 0])
            m[0] += 1; m[1] += float(r); m[2] += 1 if r > 0 else 0; m[3] += int(bars)        # noqa: E702
        theirs: dict = {}
        for key, group in lane_cells.compute_plans(db)["cells"].items():
            for part in group.values():
                t = theirs.setdefault(key.split("|")[0], [0, 0.0, 0, 0])
                t[0] += part[0]; t[1] += part[1]; t[2] += part[3]; t[3] += part[5]          # noqa: E702
        assert set(mine) == set(theirs)
        for engine in mine:
            assert mine[engine][0] == theirs[engine][0] and mine[engine][2:] == theirs[engine][2:], engine
            assert abs(mine[engine][1] - theirs[engine][1]) < 1e-6
        mine_sym = [(float(r), int(b)) for e, s, r, _ts, b in _plan_rows(db) if s == sym]
        assert sorted(mine_sym) == [(-1.0, 3), (-1.0, 3), (1.5, 3), (1.5, 3)], "twelve bars are four plans"
    finally:
        db.query(LaneObservation).filter(LaneObservation.symbol == sym).delete(synchronize_session=False)
        db.commit()
        db.close()


# ── the state ────────────────────────────────────────────────────────

def test_state_comes_from_the_heartbeat_and_a_stale_heartbeat_is_unknown():
    from app.services.source_cards import gate_words

    brain = {"state": "RUNNING", "age_min": 4, "note": "council reported running at its last post"}
    card = lambda slot, **kw: {"slot": slot, "engine": kw.get("engine", ""),  # noqa: E731
                               "route": kw.get("route", "independent_bot" if slot in ("A3", "A7") else "")}
    council = {"state": "MEASURED", "mode": "council", "age_s": 120, "at": NOW, "independent_engines": ["auto-live-v1"]}
    assert gate_words(card("A2"), council, brain)["state"] == "ARMED"
    assert gate_words(card("A4"), council, brain)["state"] == "REFUSED BY THE GATE"
    # v5.219 — the gate lists the engine: that is REGISTERED. Whether it is armed is another fact (below).
    assert gate_words(card("A3", engine="some-engine-v9"), {**council, "independent_engines": ["some-engine-v9"]},
                      brain)["state"] == "REGISTERED — ARM NOT REPORTED"
    assert gate_words(card("A3", engine="other-v1"), council, brain)["state"] == "REFUSED BY THE GATE"
    assert gate_words(card("A5"), council, brain)["state"] == "HISTORY ONLY"
    assert "2 min" in gate_words(card("A2"), council, brain)["heartbeat"]
    pine = {**council, "mode": "pine", "independent_engines": "NOT REPORTED"}
    assert gate_words(card("A2"), pine, brain)["state"] == "REFUSED BY THE GATE"
    # 5.265 — the gate alone no longer arms A4: this heartbeat carries no pullback_systems, so the word says so
    assert gate_words(card("A4"), pine, brain)["state"] == "GATE OPEN — PULLBACK SWITCH NOT REPORTED"
    assert gate_words(card("A4"), {**pine, "pullback_systems": ["BSV18"]}, brain)["state"] == "ARMED"
    assert gate_words(card("A3", engine="auto-live-v1"), pine, brain)["state"] == "UNKNOWN"
    stale = {"state": "STALE", "mode": "UNKNOWN", "age_s": 9000, "at": NOW, "note": "old"}
    for slot in ("A2", "A3", "A4", "A5"):
        assert gate_words(card(slot, engine="auto-live-v1"), stale, brain)["state"] == "UNKNOWN", slot
    none = {"state": "NO HEARTBEAT", "mode": "UNKNOWN", "age_s": None, "at": None, "note": "none"}
    assert "none received" in gate_words(card("A2"), none, brain)["heartbeat"]
    # the council's own executor is not behind the v7 heartbeat: its card reads the brain's own post
    a1 = gate_words(card("A1"), stale, brain)
    assert a1["state"] == "COUNCIL RUNNING" and "brain" in a1["state_from"] and "4 min" in a1["heartbeat"]
    assert gate_words(card("A1"), council, {"state": "STALE", "age_min": 900})["state"] == "UNKNOWN"


# ── the stored rows, end to end ──────────────────────────────────────

@pytest.fixture()
def stored(client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent, MT5Account, SignalAttribution, Trade
    from app.models.user import User

    db = SessionLocal()
    me = db.query(User).first()

    def wipe():
        ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login.in_((V7, V18))).all()]
        if ids:
            db.query(Trade).filter(Trade.account_id.in_(ids)).delete(synchronize_session=False)
            db.query(MT5Account).filter(MT5Account.id.in_(ids)).delete(synchronize_session=False)
        db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("SC5217-%")).delete(synchronize_session=False)
        db.commit()

    wipe()
    acc = MT5Account(user_id=me.id, broker="IC", server="Demo", login=V7, status="active", currency="USD")
    db.add(acc)
    db.flush()
    t0 = datetime.now(timezone.utc) - timedelta(days=10)

    def trade(ticket, profit, status="closed", comment=""):
        db.add(Trade(user_id=me.id, account_id=acc.id, ticket=ticket, symbol="GOLD", direction="BUY", lots=0.1,
                     entry_price=100.0, status=status, profit=profit, commission=-0.5, swap=0.0, comment=comment,
                     open_time=t0, close_time=t0 + timedelta(hours=2) if status == "closed" else None))

    sid = "SC5217-AL-1"
    trade("52170001", 30.5, comment="BS_" + hashlib.md5(("BS_" + sid).encode()).hexdigest()[:8])
    trade("52170002", -19.5)
    trade("52170003", 10.5)                              # council_forward
    trade("52170004", 4.5)                               # its v7 row carries no route
    trade("52170005", 9.5)                               # no v7 row at all
    trade("52170006", 0.0, status="open")
    db.commit()
    _v7(client, sid, "GOLD", "executed", route="independent_bot", engine="auto-live-v1",
        sensor_system="AUTOLIVE", order_id=52170001)
    _v7(client, "SC5217-AL-2", "GOLD", "executed", route="independent_bot", engine="auto-live-v1",
        sensor_system="AUTOLIVE", order_id="52170002")
    _v7(client, "SC5217-CF-1", "GOLD", "executed", route="council_forward", sensor_system="BSv18", order_id=52170003)
    _v7(client, "SC5217-OLD-1", "GOLD", "executed", order_id=52170004)
    _v7(client, "SC5217-AL-3", "GOLD", "executed", route="independent_bot", engine="auto-live-v1",
        sensor_system="AUTOLIVE", order_id=52170006)
    _v7(client, "SC5217-PM-1", "GOLD", "blocked", route="pine_mirror", sensor_system="BSv18",
        reason="source gate: pine_mirror refused: V7_SOURCE_GATE=council")
    before = (db.query(SignalAttribution).count(),
              db.query(Trade).filter(Trade.account_id == acc.id, Trade.signal_id.isnot(None)).count())
    yield db, before, acc.id
    wipe()
    db.close()


def test_the_stored_rows_reach_their_cards_by_ticket_and_the_join_writes_nothing(stored):
    from app.models.trading import SignalAttribution, Trade
    from app.services import snapshots as S
    from app.services.source_cards import compute

    db, before, acc_id = stored
    out = S.one_shape(compute(db, v7_login=V7, v18_login=V18))        # the shape the snapshot row holds
    a3 = _card({"cards": out["group_a"]}, "A3")
    assert (a3["n"], a3["wins"], a3["net"], a3["open_now"], a3["trades"]) == (2, 1, 10.0, 1, 3)
    assert a3["login"] == V7 and a3["currency"] == "USD" and a3["first"] and a3["last"]
    assert a3["decisions"]["rows"] >= 3 and a3["decisions"]["traded"] >= 3
    assert _card({"cards": out["group_a"]}, "A2")["net"] == 10.0, "net is profit + commission + swap"
    assert _card({"cards": out["group_a"]}, "A5")["n"] == 1
    assert _card({"cards": out["group_a"]}, "A4")["decisions"]["refused_by_mode"] >= 1
    a1 = _card({"cards": out["group_a"]}, "A1")
    assert a1["n"] == 0 and a1["net"] is None
    v7, v18 = out["ledgers"]
    assert (v7["expected"], v7["matched"]) == (6, 5) and [t["ticket"] for t in v7["unmatched"]] == ["52170005"]
    assert v7["comment_checks"]["comment agrees"] == 1
    assert v18["account"]["rows"] == 0 and v18["expected"] == 0
    assert [c["id"] for c in out["group_b"]][:4] == ["B1", "B2", "B3", "B4"]
    assert [c["id"] for c in out["group_c"]] == ["C1", "C2"]
    # read-only: attribution-v1's stored link and its mapping table are exactly as they were
    assert (db.query(SignalAttribution).count(),
            db.query(Trade).filter(Trade.account_id == acc_id, Trade.signal_id.isnot(None)).count()) == before


# ── the page ─────────────────────────────────────────────────────────

def _block(html: str) -> str:
    start = html.index('<div id="source-cards"')
    return html[start:html.index("</main>", start)] if "</main>" in html[start:] else html[start:]


def test_the_page_shows_every_group_every_card_and_no_control(user_client, stored):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _clear_heartbeats(db)
        _heartbeat(user_client, source_gate="council", independent_engines=["auto-live-v1"])
        r = user_client.get("/sources")
        assert r.status_code == 200, r.text[:400]
        page = _block(r.text)
        # acceptance 1–3: six A cards, four B cards, C apart and after both
        for cid in ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "B1", "B2", "B3", "B4", "C1", "C2"):
            assert f'data-card="{cid}"' in page, cid
        assert page.index('id="group-a"') < page.index('id="group-b"') < page.index('id="group-c"')
        assert "GROUP A — DEMO EXECUTION SOURCES" in page and "GROUP B — PAPER SOURCES" in page
        assert "GROUP C — NOT TRADING SOURCES" in page and page.count("NOT A SOURCE") >= 2
        assert "13132434" in page and "Evidence layer" in page
        # acceptance 4 and 6: every source card carries its own rows, interval and break-even
        cards = re.findall(r'<div class="sc-card.*?(?=<div class="sc-card|<div id="sc-tickets"|</section>)', page, re.S)
        assert len(cards) >= 11
        for c in cards:
            for label in ("Signal born", "Final decision", "Account", "State now", "Heartbeat age", "Wins",
                          "Win rate", "95 % interval (Wilson)", "Break-even win rate", "Net result",
                          "Evidence Law"):
                assert label in c, label
            assert "Closed trades" in c or "Evaluated plans" in c
            assert "First trade" in c or "First plan" in c
        # acceptance 5: what the rows cannot give reads UNKNOWN
        a6 = next(c for c in cards if 'data-card="A6"' in c)
        assert "NEVER POSTED" in a6 and "UNKNOWN" in a6 and "never submitted a signal" in a6
        # acceptance 7: the ticket line and the unmatched ticket, by name
        assert 'id="sc-tickets"' in page and "expected" in page and "matched" in page and "unmatched" in page
        # acceptance 8: the auto-live-v1 sentence, on A3 only
        a3 = next(c for c in cards if 'data-card="A3"' in c)
        assert 'id="sc-autolive"' in a3 and "NOT</b> the performance of the original auto-v1 lane" in a3
        assert "1.00 ATR" in a3 and "2.90 ATR" in a3 and "not a forecast" in a3
        assert page.count('id="sc-autolive"') == 1
        # v5.219 — registered at the gate is not armed. This fixture's auto-live-v1 rows placed orders NOW,
        # after the declared pause, so the page withdraws the declaration instead of repeating it.
        assert '<b class="sc-state">UNKNOWN</b>' in a3 and "the declaration no longer holds" in a3
        assert '<b class="sc-state">ARMED</b>' not in a3
        assert "REFUSED BY THE GATE" in next(c for c in cards if 'data-card="A4"' in c)
        # v5.219 — the lane engine's own card, with what it is NOT, and the pointer on its paper lanes
        a7 = next(c for c in cards if 'data-card="A7"' in c)
        assert "lane-live-v3" in a7 and 'id="sc-lanelive"' in a7 and "enters at MARKET" in a7
        assert "12 h / 24 h horizon" in a7 and "never added" in a7 and "by alignment" in a7
        assert "REFUSED BY THE GATE" in a7, "this heartbeat registers auto-live-v1 only"
        assert page.count('id="sc-lanelive"') == 1
        # both registered, no arm on the heartbeat: the lane engine's word is the DECLARED one, said to be one
        _clear_heartbeats(db)
        _heartbeat(user_client, source_gate="council", independent_engines=["auto-live-v1", "lane-live-v3"])
        again = _block(user_client.get("/sources").text)
        a7b = next(c for c in re.findall(r'<div class="sc-card.*?(?=<div class="sc-card|<div id="sc-tickets"|</section>)',
                                         again, re.S) if 'data-card="A7"' in c)
        assert '<b class="sc-state">ARMED — DECLARED, NOT MEASURED</b>' in a7b and "LANE_LIVE_ARM=1" in a7b
        assert "does not report an engine&#39;s arm" in a7b
        b1 = next(c for c in cards if 'data-card="B1"' in c)
        assert "lane-live-v3 (card A7)" in b1 and "Neither is a forecast of the other" in b1
        assert ">PAPER<" in next(c for c in cards if 'data-card="B1"' in c)
        # acceptance 9: nothing on the page can be pressed, typed into or sent
        for tag in ("<button", "<form", "<input", "<select", "<textarea", "onclick", "method=", "<a "):
            assert tag not in page.lower(), f"{tag} on a read-only page"
        # no result is coloured, and nothing is ranked or totalled
        for tone in ("emerald", "rose-", "green-", "red-", "lime-"):
            assert tone not in page, f"a performance colour ({tone}) on a card"
        low = page.lower()
        assert "overall win rate" not in low and "best source" not in low and "pooled" not in low
    finally:
        _clear_heartbeats(db)
        db.close()


def test_the_page_needs_a_login_and_the_app_has_one_get_for_it():
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get("/sources", follow_redirects=False).status_code in (302, 303, 307, 401)
    from app.routers import source_cards as r

    assert [rt.path for rt in r.router.routes] == ["/sources"]
    assert all(rt.methods == {"GET"} for rt in r.router.routes)
    for verb in ("post", "put", "patch", "delete"):
        assert getattr(TestClient(app), verb)("/sources").status_code in (401, 405, 302, 303, 307)


def test_a_cold_snapshot_is_computing_never_a_page_of_zeros(monkeypatch):
    from app.database import SessionLocal
    from app.services import source_cards as SC

    monkeypatch.setattr(SC.CARDS, "cached", lambda db: None)
    monkeypatch.setattr(SC.CARDS, "status", lambda: {"state": "COMPUTING", "error": ""})
    db = SessionLocal()
    try:
        p = SC.page(db, datetime.now(timezone.utc))
    finally:
        db.close()
    assert p["ready"] is False and p["snap_state"] == "COMPUTING" and p["group_a"] == [] and p["group_b"] == []


def test_the_read_model_writes_nothing_and_nothing_that_decides_reads_it():
    src = (ROOT / "app/services/source_cards.py").read_text()
    code = src.split('"""', 2)[2]
    for word in ("db.add(", "db.commit(", "db.delete(", ".delete(", "db.flush(", "synchronize_session", "requests.", "httpx"):
        assert word not in code, f"{word} in a read model"
    router = (ROOT / "app/routers/source_cards.py").read_text()
    assert router.count("@router.") == 1 and "@router.get(" in router
    readers = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app").rglob("*.py")
                     if "source_cards" in p.read_text() and "__pycache__" not in p.parts)
    assert readers == ["app/main.py", "app/routers/api_v1.py", "app/routers/source_cards.py", "app/services/sweeper.py"], (
        "only the page's own router, the app that mounts it, (v5.220) the read-only trades route and (v5.293) the "
        "sweeper's registration list name the cards — no engine, gate or lane does")
    # v5.293 — the sweeper REFRESHES the snapshot (declared `warm_in_sweep` since 5.217, never registered in the
    # sweeper's own process since 5.236). It names the module once, to import it; it reads nothing from it.
    mentions = [ln.strip() for ln in (ROOT / "app/services/sweeper.py").read_text().splitlines() if "source_cards" in ln]
    assert len(mentions) == 1 and mentions[0].startswith("import app.services.source_cards  # noqa: F401"), mentions


# ── v5.218 — the page answered 500 on the box: one card was built by hand and lacked one key ──────────

@pytest.fixture()
def session_calls(client):
    """The brain's session caller posts under system v18. The box holds such rows; until 5.218 no test did."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    db.query(Signal).filter(Signal.signal_id.like("SC5218-CALL-%")).delete(synchronize_session=False)
    for i, outcome in enumerate(["win", "loss", "win", "be", "", "open"]):
        db.add(Signal(signal_id=f"SC5218-CALL-{i}", system="v18", symbol="GOLD", direction="BUY", status="approved",
                      outcome=outcome, raw_payload={"origin": "session_caller", "pine_ver": "session_caller"}))
    db.commit()
    yield db
    db.query(Signal).filter(Signal.signal_id.like("SC5218-CALL-%")).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_every_card_has_one_shape_whoever_built_it(group_a, session_calls):
    """The fault of 5.217: the session caller's card was a hand-written dict without `per`. Every card —
    a demo cell, a second cell, an empty door, a lane, the session caller — now carries the same keys."""
    from app.services.source_cards import _session_caller, build_group_b, complete

    caller = _session_caller(session_calls)
    assert caller is not None and caller["proposed"] >= 6 and caller["n"] >= 4 and caller["wins"] >= 2
    assert caller["net"] is None and caller["per"] is None and caller["break_even"] is None, (
        "the mirror holds win / loss for a call, not R — its net is UNKNOWN, never 0")
    ts = NOW - timedelta(days=30)
    b = build_group_b([("scalp-v1", "SILVER", 1.0, ts, 2)], {"scalp-v1": 3}, {}, caller)
    assert [c["engine"] for c in b["cards"]] == ["scalp-v1", "auto-v1", "session-v1", "swing-v1", "session_caller"]
    assert b["cards"][-1]["id"] == "B5" and b["cards"][-1]["login"] == "PAPER"
    shapes = {frozenset(c) for c in group_a["cards"] + b["cards"]}
    assert len(shapes) == 1, "two cards with two key sets — the next missing key is the next 500"
    # and a card a builder left bare is completed, with UNKNOWN where it said nothing
    bare = complete({"id": "X", "unit": "R", "n": 3})
    assert frozenset(bare) in shapes and bare["per"] is None and bare["net"] is None and bare["n"] == 3


def test_the_page_renders_with_the_session_callers_card_and_reads_no_missing_key(user_client, stored, session_calls):
    """Rendered STRICTLY: any attribute the card macro reads that a card does not carry raises here,
    instead of on the box."""
    from jinja2 import StrictUndefined

    from app.database import SessionLocal
    from app.services.source_cards import page
    from app.templating import templates

    r = user_client.get("/sources")
    assert r.status_code == 200, r.text[:300]
    html = _block(r.text)
    caller = next(c for c in re.findall(r'<div class="sc-card.*?(?=<div class="sc-card|</section>)', html, re.S)
                  if "Brain · session caller" in c)
    assert 'data-group="B"' in caller and ">PAPER<" in caller and "UNKNOWN" in caller
    assert "cannot be read against anything" in caller
    db = SessionLocal()
    try:
        p = page(db, datetime.now(timezone.utc))
    finally:
        db.close()
    strict = templates.env.overlay(undefined=StrictUndefined)
    source = (ROOT / "app/templates/dash/source_cards.html").read_text()
    body = source.replace('{% extends "dash/_base.html" %}', "").replace("{% block content %}", "").replace(
        "{% endblock %}", "")
    out = strict.from_string(body).render(p=p)
    assert out.count('class="sc-card') == len(p["group_a"]) + len(p["group_b"]) >= 11


def test_a_sensor_that_has_posted_and_a_cell_of_its_own_render_strictly(group_a, monkeypatch):
    """The other branches only real rows reach: the MT5 sensor HAS posted (state POSTED, its account named),
    and a second cell beside a named card. Served from a snapshot, rendered strictly."""
    from jinja2 import StrictUndefined

    from app.database import SessionLocal
    from app.services import snapshots as S
    from app.services import source_cards as SC
    from app.templating import templates

    cards = S.one_shape({"c": group_a["cards"]})["c"]
    for c in cards:
        if c["id"] == "A6":
            c["sensor_rows"] = {"signals": 7, "first": "2026-10-12T08:00:00+00:00",
                                "last": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(),
                                "accounts": ["53081172"]}
    cards.append({**next(c for c in cards if c["id"] == "A6"), "arm": "v18", "login": V18, "route": "council",
                  "technical": "council × BSmt5", "extra": True})
    snap = {"rule": SC.RULE, "join_rule": SC.JOIN_RULE, "group_a": cards, "group_b": [], "group_c": [],
            "ledgers": S.one_shape({"l": group_a["ledgers"]})["l"], "orders_seen": 1,
            "snap_as_of": 0, "snap_age_s": 30, "snap_state": "FRESH"}
    monkeypatch.setattr(SC.CARDS, "cached", lambda db: snap)
    db = SessionLocal()
    try:
        p = SC.page(db, datetime.now(timezone.utc))
    finally:
        db.close()
    posted = [c for c in p["group_a"] if c["id"] == "A6"]
    assert [c["state"] for c in posted] == ["REFUSED BY THE GATE", "POSTED"] or all(
        c["state"] in ("POSTED", "ARMED", "REFUSED BY THE GATE", "UNKNOWN") for c in posted)
    assert any(c["state"] == "POSTED" and "5.0 h" in c["heartbeat"] for c in posted)
    source = (ROOT / "app/templates/dash/source_cards.html").read_text()
    body = source.replace('{% extends "dash/_base.html" %}', "").replace("{% block content %}", "").replace(
        "{% endblock %}", "")
    out = templates.env.overlay(undefined=StrictUndefined).from_string(body).render(p=p)
    assert out.count('class="sc-card') == len(cards) and "a second cell of this source" in out
    assert "Rows this sensor has posted to the platform" in out and ">7<" in out


# ── v5.219 — a second engine behind the same door, and REGISTERED is not ARMED ───────────────────────

def test_the_lane_engine_has_its_own_card_and_is_never_pooled_with_auto_live():
    """Bot side, 2026-11-21: `independent_bot × LANELIVE`, engine lane-live-v3. Same door as auto-live-v1,
    another engine, another stop — its own card. An engine the page has no name for is shown under its
    OWN name, never under another engine's."""
    from app.services.source_cards import build_group_a

    orders, trades = {}, []

    def put(i, net, engine, sensor, alignment="", lane="", symbol="SILVER", side="SELL", day=1):
        o = _order("independent_bot", engine, sensor, f"LL-{i}")
        orders[str(i)] = {**o, "alignment": alignment, "lane": lane}
        trades.append({**_t(i, str(i), net, day=day), "symbol": symbol, "direction": side})

    for i in range(5):
        put(i, 20.0, "auto-live-v1", "AUTOLIVE")
    put(10, 30.0, "lane-live-v3", "LANELIVE", "WITH-TREND", "scalp-v1", day=10)       # October
    put(11, -10.0, "lane-live-v3", "LANELIVE", "WITH-TREND", "scalp-v1", day=10)
    put(12, -10.0, "lane-live-v3", "LANELIVE", "AGAINST-BIAS", "auto-v1", day=35)     # November
    put(13, 15.0, "lane-live-v3", "LANELIVE", "", "scalp-v1", symbol="GOLD", side="BUY", day=35)
    put(20, 5.0, "other-engine-v2", "OTHER")
    a = build_group_a(trades, dict(INFO7), [], dict(INFO18), orders, {}, {}, NO_MT5)
    a3, a7 = _card(a, "A3"), _card(a, "A7")
    assert (a3["n"], a3["engine"]) == (5, "auto-live-v1")
    assert (a7["n"], a7["wins"], a7["net"], a7["engine"]) == (4, 2, 25.0, "lane-live-v3")
    assert a7["technical"] == "independent_bot × engine lane-live-v3 × LANELIVE" and a7["evidence"] == "UNPROVEN"
    other = _card(a, "A3", extra=True)
    assert other["name"] == "v7 · engine other-engine-v2" and other["n"] == 1, "never under auto-live-v1's name"
    # the cuts the bot side asked for: alignment and month, n in EVERY cell — and what the row did not say
    by = {c["title"].split(" ")[1]: {r["label"]: r for r in c["rows"]} for c in a7["cuts"]}
    assert [r for r in by["alignment"]] == ["WITH-TREND", "AGAINST-BIAS", "UNKNOWN", "NOT RECORDED"]
    assert (by["alignment"]["WITH-TREND"]["n"], by["alignment"]["WITH-TREND"]["wins"]) == (2, 1)
    assert by["alignment"]["AGAINST-BIAS"]["n"] == 1 and by["alignment"]["UNKNOWN"]["n"] == 0
    assert by["alignment"]["UNKNOWN"]["win_rate"] is None, "an empty cell is printed with n 0 and UNKNOWN"
    assert by["alignment"]["NOT RECORDED"]["n"] == 1, "a row with no alignment is not guessed from its side"
    months = by["calendar"]
    assert sorted(months) == ["2026-10", "2026-11"] and (months["2026-10"]["n"], months["2026-11"]["n"]) == (2, 2)
    assert set(by["lane"]) == {"scalp-v1 · SILVER · SELL", "auto-v1 · SILVER · SELL", "scalp-v1 · GOLD · BUY"}
    assert all(r["evidence"] == "UNPROVEN" for rows in by.values() for r in rows.values())
    assert a3["cuts"] == [], "only the lane engine's card is cut; auto-live-v1's rows carry no alignment"


def test_registered_at_the_gate_is_not_armed_and_a_declared_word_is_marked_and_can_be_withdrawn():
    """5.217 printed ARMED for an engine the gate merely lists. The heartbeat's `independent_engines` says
    REGISTERED; armed or dry is another .env switch. Measured (`engine_arm`) wins; otherwise the page
    prints what was declared, marked NOT MEASURED; a declared pause dies when a row arrives after it."""
    from app.services.source_cards import ARM_KEY, engine_state, gate_words

    both = ["auto-live-v1", "lane-live-v3"]
    v1 = {"slot": "A3", "route": "independent_bot", "engine": "auto-live-v1",
          "decisions": {"traded_last": "2026-11-20T09:00:00+00:00", "last": "2026-11-25T09:00:00+00:00"}}
    v3 = {"slot": "A7", "route": "independent_bot", "engine": "lane-live-v3", "decisions": {"traded_last": None}}
    # nothing measured: the declaration, said to be one
    s1, s3 = engine_state(v1, both, None), engine_state(v3, both, None)
    assert s1["state"] == "PAUSED — DECLARED, NOT MEASURED" and "AUTO_LIVE_ARM=0" in s1["state_from"]
    assert s3["state"] == "ARMED — DECLARED, NOT MEASURED" and "LANE_LIVE_ARM=1" in s3["state_from"]
    assert "does not report an engine's arm" in s1["state_note"] and "21 Nov 2026" in s1["state_from"]
    # (v1 above carries a LATER row that placed nothing — the close of an old position — and still reads PAUSED)
    # an ORDER from the "paused" engine after the declaration: a dry engine places nothing
    woke = {**v1, "decisions": {"traded_last": "2026-11-24T10:00:00+00:00"}}
    assert engine_state(woke, both, None)["state"] == "UNKNOWN"
    assert "no longer holds" in engine_state(woke, both, None)["state_note"]
    # the heartbeat's own word outranks any declaration, in both directions
    assert engine_state(v1, both, {"auto-live-v1": "dry"})["state"] == "PAUSED (DRY RUN)"
    assert engine_state(v1, both, {"auto-live-v1": "armed"})["state"] == "ARMED"
    assert engine_state(v3, both, {"lane-live-v3": "dry"})["state"] == "PAUSED (DRY RUN)"
    assert engine_state(woke, both, {"auto-live-v1": "armed"})["state"] == "ARMED"
    # the gate still comes first, and a heartbeat that lists nothing knows nothing
    assert engine_state(v3, ["auto-live-v1"], {"lane-live-v3": "armed"})["state"] == "REFUSED BY THE GATE"
    assert engine_state(v3, "NOT REPORTED", None)["state"] == "UNKNOWN"
    # through the page's own door: measured heartbeat carries the key; a stale one says nothing at all
    fresh = {"state": "MEASURED", "mode": "council", "age_s": 60, "at": NOW, "independent_engines": both,
             ARM_KEY: {"lane-live-v3": "armed", "auto-live-v1": "dry"}}
    assert gate_words(v3, fresh, {})["state"] == "ARMED" and "60 s old" in gate_words(v3, fresh, {})["heartbeat"]
    assert gate_words(v1, fresh, {})["state"] == "PAUSED (DRY RUN)"
    assert gate_words(v3, {**fresh, "state": "STALE"}, {})["state"] == "UNKNOWN"


def test_the_lane_engines_rows_reach_their_card_from_the_mirror_and_the_heartbeat_arms_it(client, user_client, stored):
    """End to end on stored rows: a LANELIVE decision row with the new append-only keys, its trade by
    ticket, and a heartbeat that says which engine is armed and which runs dry."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account, Trade
    from app.models.user import User
    from app.services import snapshots as S
    from app.services.source_cards import compute

    db, _before, acc_id = stored
    me = db.query(User).first()
    t0 = datetime.now(timezone.utc) - timedelta(days=2)
    db.add(Trade(user_id=me.id, account_id=acc_id, ticket="52190001", symbol="SILVER", direction="SELL", lots=0.3,
                 entry_price=30.0, status="closed", profit=21.0, commission=-1.0, swap=0.0, open_time=t0,
                 close_time=t0 + timedelta(hours=1)))
    db.commit()
    _v7(client, "SC5217-LL-scalp-v1-SELL-SILVER-1", "SILVER", "executed", route="independent_bot",
        engine="lane-live-v3", sensor_system="LANELIVE", type="LANE_PULLBACK", order_id=52190001,
        lane="scalp-v1", level=30.05, plan_rr=2.1, alignment="WITH-TREND", bias_word="bearish", bias_state="FRESH")
    out = S.one_shape(compute(db, v7_login=V7, v18_login=V18))
    a7 = _card({"cards": out["group_a"]}, "A7")
    assert (a7["n"], a7["wins"], a7["net"], a7["sensor"]) == (1, 1, 20.0, "LANELIVE")
    assert _card({"cards": out["group_a"]}, "A3")["n"] == 2, "auto-live-v1's two trades are still only its own"
    with_trend = next(r for r in a7["cuts"][0]["rows"] if r["label"] == "WITH-TREND")
    assert (with_trend["n"], with_trend["net"]) == (1, 20.0)
    assert a7["cuts"][2]["rows"][0]["label"] == "scalp-v1 · SILVER · SELL"
    d2 = SessionLocal()
    try:
        _clear_heartbeats(d2)
        _heartbeat(user_client, source_gate="council", independent_engines=["auto-live-v1", "lane-live-v3"],
                   engine_arm={"lane-live-v3": "armed", "auto-live-v1": "dry"})
        html = _block(user_client.get("/sources").text)
        cards = re.findall(r'<div class="sc-card.*?(?=<div class="sc-card|<div id="sc-tickets"|</section>)', html, re.S)
        a7_html = next(c for c in cards if 'data-card="A7"' in c)
        a3_html = next(c for c in cards if 'data-card="A3"' in c)
        assert '<b class="sc-state">ARMED</b>' in a7_html and "the v7 heartbeat&#39;s engine_arm" in a7_html
        assert '<b class="sc-state">PAUSED (DRY RUN)</b>' in a3_html
        assert "DECLARED" not in a7_html and "DECLARED" not in a3_html, "a measured word needs no quotation"
    finally:
        _clear_heartbeats(d2)
        d2.close()
