"""v5.19 — one real SELL position must never make BOTH cards say
POSITION OPEN.

Shyam's chart-page audit (2026-09-03). The direction was lost at ONE
line: market_map.side_cards did `pos = bot.get("stage") == "ACTIVE"` and
applied that boolean to both sides of a BUY/SELL loop. Upstream,
chart._bot_state had collapsed mgmt["positions"] to [0] and emitted the
side only as display text. These tests reproduce every case in the
audit (A–H) and pin the invariant:

    CURRENT BROKER POSITION > MANAGEMENT STATE > ENTRY SIGNAL > EXPIRED PLAN
"""
import time
from datetime import datetime, timedelta, timezone

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}


# ── fixtures: candles, positions, an expired signal ──────────────────

def _candles(client, symbol, bars=60, base=4400.0, minutes_ago=2):
    end = int(time.time()) - minutes_ago * 60
    rows = [{"ts": end - (bars - i) * 900, "o": base, "h": base * 1.001,
             "l": base * 0.999, "c": base + (i % 3) * 0.1, "v": 100}
            for i in range(bars)]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": "15m",
                             "candles": rows}).status_code == 200


def _uid():
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    try:
        return db.query(User).order_by(User.id).first().id
    finally:
        db.close()


def _open(symbol, side, ticket, sl, signal_db_id=None, entry=4400.0):
    """A broker-reported open position. No signal_id ⇒ ORPHAN (manual)
    by mgmt._origin — the platform never guesses an origin."""
    from app.database import SessionLocal
    from app.models.trading import Trade

    db = SessionLocal()
    try:
        db.add(Trade(user_id=_uid(), symbol=symbol, direction=side,
                     status="open", ticket=ticket, entry_price=entry, sl=sl,
                     tp=entry + (30 if side == "BUY" else -30),
                     signal_id=signal_db_id,
                     open_time=datetime.now(timezone.utc) - timedelta(hours=3)))
        db.commit()
    finally:
        db.close()


def _expired_sell_signal(client, symbol, sid):
    """An approved v18 SELL plan, backdated past the 12h lifecycle."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": sid, "system": "BSv18", "symbol": symbol, "tf": "15m",
        "direction": "SELL", "entry": 4360.20, "sl": 4377.12,
        "tp1": 4330.08, "tp2": 4313.79, "grade": "B", "status": "approved",
        "council": {"approve": 5, "total": 6}})
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        sig = db.query(Signal).filter_by(signal_id=sid).first()
        sig.created_at = datetime.utcnow() - timedelta(hours=41)
        db.commit()
        return sig.id
    finally:
        db.close()


def _page(db, symbol):
    """The chart page's own objects, built the way the route builds them."""
    from app.routers.chart import _bot_state
    from app.services.market_map import market_map, side_cards
    from app.services.mgmt import panel

    mgmt = panel(db, symbol)
    bot = _bot_state(db, symbol, mgmt)
    mmap = market_map(db, symbol, bot, {"cell": "UNKNOWN"})
    cards = side_cards(db, symbol, bot, mmap)
    return mgmt, bot, mmap, cards


def _assert_invariant(bot, cards, mgmt):
    """The acceptance criterion, checked on every case."""
    ps = bot["position_state"]
    open_states = {s for s, c in cards.items() if c.get("state") == "POSITION OPEN"}
    if ps["state"] == "NONE":
        assert not open_states, f"no position but {open_states} say POSITION OPEN"
        assert bot["entry_state"] != "CLOSED"
        assert not mgmt["positions"]
    elif ps["state"] in ("BUY_OPEN", "SELL_OPEN"):
        only = ps["open_sides"][0]
        assert open_states == {only}, (
            f"ONE {only} position rendered POSITION OPEN on {open_states}")
        other = "SELL" if only == "BUY" else "BUY"
        assert cards[other]["state"] == "ENTRY CLOSED"
        assert only in cards[other]["label"]
        assert bot["entry_state"] == "CLOSED"
        assert bot["setup"] == f"{only} ACTIVE"
    elif ps["state"] == "HEDGED":
        assert not open_states
        assert all(c["state"] == "POSITIONS OPEN" for c in cards.values())
        assert "BUY 1 / SELL 1" in cards["BUY"]["label"]
    # Whatever the position, the count on the card equals the broker's.
    assert ps["count"] == len(mgmt["positions"])


# ── the normalizer itself ────────────────────────────────────────────

def test_the_normalizer_keeps_every_side_and_never_collapses_to_first():
    from app.services.position_state import position_state

    assert position_state(None)["state"] == "NONE"
    assert position_state([])["entry_closed"] is False
    one = position_state([{"position": {"side": "SELL", "origin": "ORPHAN",
                                        "ticket": "1900277473"}}])
    assert one["state"] == "SELL_OPEN" and one["orphan"] is True
    assert one["label"] == "SELL — POSITION OPEN (ORPHAN · manual)"
    two = position_state([{"position": {"side": "BUY"}},
                          {"position": {"side": "SELL"}}])
    assert two["state"] == "HEDGED" and two["buy"] == 1 and two["sell"] == 1
    multi = position_state([{"position": {"side": "BUY"}}] * 3)
    assert multi["state"] == "MULTI" and multi["count"] == 3
    # A position with no side is named, never guessed (audit case 6).
    unk = position_state([{"position": {"side": ""}}])
    assert unk["state"] == "SIDE_UNKNOWN" and unk["entry_closed"] is True


def test_the_other_side_says_entry_closed_never_position_open():
    from app.services.position_state import card_for_side, position_state

    ps = position_state([{"position": {"side": "SELL", "origin": "ORPHAN"}}])
    assert card_for_side("SELL", ps)["state"] == "POSITION OPEN"
    buy = card_for_side("BUY", ps)
    assert buy["state"] == "ENTRY CLOSED" and buy["own"] is False
    assert "hedge" in buy["note"] and "MANAGEMENT decision" in buy["note"]
    assert card_for_side("BUY", position_state([])) is None


# ── the audit's cases A–H, end to end through the page's own objects ─

def test_case_A_no_position(client):
    from app.database import SessionLocal

    _candles(client, "PDA")
    db = SessionLocal()
    try:
        mgmt, bot, mmap, cards = _page(db, "PDA")
        assert bot["position_state"]["state"] == "NONE"
        assert bot["signal_state"] == "NONE"
        assert bot["management_action"] == "NONE"
        for side in ("BUY", "SELL"):
            assert cards[side]["state"] != "POSITION OPEN"
        _assert_invariant(bot, cards, mgmt)
    finally:
        db.close()


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_case_B_C_one_signal_less_position(client, side):
    """B: BUY position. C: SELL position. (No joined signal ⇒ ORPHAN by
    the platform's own rule, which also covers D and E: manual trades.)"""
    from app.database import SessionLocal

    sym = f"PD{side[0]}"
    _candles(client, sym)
    _open(sym, side, f"T{side}1", sl=4377.69 if side == "SELL" else 4380.0)
    db = SessionLocal()
    try:
        mgmt, bot, mmap, cards = _page(db, sym)
        ps = bot["position_state"]
        assert ps["state"] == f"{side}_OPEN" and ps["orphan"] is True
        assert cards[side]["state"] == "POSITION OPEN"
        assert "ORPHAN" in cards[side]["label"]
        other = "SELL" if side == "BUY" else "BUY"
        assert cards[other]["state"] == "ENTRY CLOSED"
        assert bot["entry_state"] == "CLOSED"
        assert bot["management_action"] not in ("", "NONE")
        _assert_invariant(bot, cards, mgmt)
    finally:
        db.close()


def test_case_F_expired_sell_signal_and_no_position(client):
    """The expired plan is read-only history: it must not open a card,
    set a position, or become the bot's setup."""
    from app.database import SessionLocal

    _candles(client, "PDF")
    _expired_sell_signal(client, "PDF", "PDF-SELL-OLD")
    db = SessionLocal()
    try:
        mgmt, bot, mmap, cards = _page(db, "PDF")
        assert bot["position_state"]["state"] == "NONE"
        assert bot["signal_state"] == "EXPIRED"
        assert cards["SELL"]["state"] != "POSITION OPEN"
        assert cards["BUY"]["state"] != "POSITION OPEN"
        assert "SELL ACTIVE" not in bot["setup"]
        assert not bot["candidate"] or bot["candidate"].get("entry") != 4360.20, (
            "the bot candidate must never be the expired plan's levels")
        _assert_invariant(bot, cards, mgmt)
    finally:
        db.close()


def test_case_G_expired_sell_signal_plus_manual_sell_position(client):
    """The GOLD page exactly. The position is real, the plan is expired,
    and the four fields must say so independently."""
    from app.database import SessionLocal

    _candles(client, "PDG")
    _expired_sell_signal(client, "PDG", "PDG-SELL-OLD")
    _open("PDG", "SELL", "1900277473", sl=4377.69)     # no signal_id ⇒ ORPHAN
    db = SessionLocal()
    try:
        mgmt, bot, mmap, cards = _page(db, "PDG")
        assert bot["position_state"]["state"] == "SELL_OPEN"
        assert bot["position_state"]["orphan"] is True
        assert bot["entry_state"] == "CLOSED"
        assert bot["signal_state"] == "EXPIRED"
        assert bot["setup"] == "SELL ACTIVE"           # the POSITION talking
        assert cards["SELL"]["state"] == "POSITION OPEN"
        assert cards["BUY"]["state"] == "ENTRY CLOSED"  # THE bug
        # Fourth audit: the broker's stop and the plan's stop are two facts.
        hard = mgmt["positions"][0]["invalidation"]["hard"]
        assert hard == 4377.69 and hard != 4377.12
        assert mgmt["positions"][0]["invalidation"]["hard_source"] == "V7_FACT"
        _assert_invariant(bot, cards, mgmt)
    finally:
        db.close()


def test_case_H_hedged_positions_are_counted_not_collapsed(client):
    from app.database import SessionLocal

    _candles(client, "PDH")
    _open("PDH", "BUY", "H-B", sl=4380.0)
    _open("PDH", "SELL", "H-S", sl=4420.0)
    db = SessionLocal()
    try:
        mgmt, bot, mmap, cards = _page(db, "PDH")
        ps = bot["position_state"]
        assert ps["state"] == "HEDGED" and ps["count"] == 2
        assert cards["BUY"]["state"] == "POSITIONS OPEN"
        assert cards["SELL"]["state"] == "POSITIONS OPEN"
        assert "BUY 1 / SELL 1" in bot["setup"]
        _assert_invariant(bot, cards, mgmt)
    finally:
        db.close()


# ── the invariant, stated once, over every case at once ──────────────

def test_one_sell_position_never_opens_both_cards(client):
    """The sentence from the audit, as a test name."""
    from app.database import SessionLocal

    _candles(client, "PDINV")
    _open("PDINV", "SELL", "INV-1", sl=4377.69)
    db = SessionLocal()
    try:
        _, bot, _, cards = _page(db, "PDINV")
        assert not (cards["BUY"]["state"] == "POSITION OPEN"
                    and cards["SELL"]["state"] == "POSITION OPEN")
        assert cards["BUY"]["state"] != "POSITION OPEN"
    finally:
        db.close()


# ── it renders (v5.14's lesson), with the positive and the negative ──

def test_the_chart_page_renders_the_side_and_the_four_fields(client, user_client):
    _candles(client, "PDR")
    _expired_sell_signal(client, "PDR", "PDR-SELL-OLD")
    _open("PDR", "SELL", "R-1", sl=4377.69)
    r = user_client.get("/chart?symbol=PDR")
    assert r.status_code == 200, r.text[:400]
    body = r.text
    assert "SELL — POSITION OPEN (ORPHAN · manual)" in body
    assert "SELL position open — BUY entry closed" in body
    assert body.count("POSITION OPEN</span>") == 1, "exactly one card is open"
    assert "POSITION <b" in body and "SELL_OPEN" in body
    assert "SIGNAL <b" in body and "EXPIRED" in body
    assert "broker position &gt; management &gt; entry signal &gt; expired plan" in body


# ── second audit: the live bridge price cannot become a statistic ────

def test_the_bridge_price_has_no_path_into_stored_candles_or_engines():
    """Structural: the chart router never constructs or adds a Candle,
    and no statistical engine imports the chart router or the bridge."""
    import ast
    import pathlib

    src = pathlib.Path("app/routers/chart.py").read_text()
    tree = ast.parse(src)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert not any(isinstance(c.func, ast.Name) and c.func.id == "Candle" for c in calls)
    assert not any(isinstance(c.func, ast.Attribute) and c.func.attr in ("add", "add_all", "bulk_save_objects")
                   for c in calls), "the chart router writes nothing"
    for mod in ("desk", "trend_context", "scanner", "collector", "mgmt",
                "outlook", "brief", "evidence_lab", "market_map"):
        text = pathlib.Path(f"app/services/{mod}.py").read_text()
        assert "routers.chart" not in text and "bridge_fetch" not in text, mod


# ── third audit: the expired plan can feed nothing current ───────────

def test_the_bot_state_never_reads_the_signal_table():
    """_bot_state is built from the desk's own closed-bar engine and the
    broker's positions. It must not consult Signal — that is how an
    expired plan would leak into a current state."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/routers/chart.py").read_text())
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_bot_state")
    names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
    assert "Signal" not in names


def test_position_state_infers_nothing_from_signals_plans_or_levels():
    """The module reads only what the broker rows say. No imports at all
    beyond __future__: it cannot reach a signal, a plan or a chart."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/services/position_state.py").read_text())
    imports = [n for n in ast.walk(tree)
               if isinstance(n, (ast.Import, ast.ImportFrom))
               and getattr(n, "module", "") != "__future__"]
    assert not imports
