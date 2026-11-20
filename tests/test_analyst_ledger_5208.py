"""v5.208 — the ANALYST LEDGER (`/analyst-ledger`): outside analysts' calls, recorded before their outcome.

Shyam, 2026-11-20, about a trader on X: "my gold trade played out to perfection … now he predicts gold head and
shoulders down to 3370". A feed of winners proves nothing. Pinned here: a call is stamped by the server and
measured from a price the recorder cannot type; a call that is already "right" or already wrong is refused; only
candles that open after the stamp count; a bar reaching both levels is counted, never guessed; the verdict is on
the mean R against zero with the Evidence Law's floors; a hit rate from near targets and far stops does not read
as skill; a filled outcome is never recomputed; nothing is edited or deleted; nothing here reaches an executor.
"""
from __future__ import annotations

import ast
import pathlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
T0 = datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)          # the recording moment in the pure tests
EXP = T0 + timedelta(days=10)


def _bar(h, high, low, close=None):
    return SimpleNamespace(ts=T0 + timedelta(hours=h), high=high, low=low, close=close if close is not None else (high + low) / 2)


# ── the rules, pure ───────────────────────────────────────────────────────────────────────────
def test_a_call_that_is_already_right_or_already_wrong_is_refused():
    from app.services.analyst_ledger import BEARISH, BULLISH, validate

    ok = dict(now=T0, expires_at=EXP)
    assert validate(BEARISH, 3370, 3850, 3660, **ok) == ""
    assert validate(BULLISH, 50, 40, 43, **ok) == ""
    assert validate(BEARISH, 3370, None, 3660, **ok) == ""                      # no invalidation given: allowed
    assert "record of the past" in validate(BEARISH, 3700, 3850, 3660, **ok)     # "target" above price on a short
    assert "record of the past" in validate(BULLISH, 40, 30, 43, **ok)
    assert "already be wrong" in validate(BEARISH, 3370, 3600, 3660, **ok)
    assert "already be wrong" in validate(BULLISH, 50, 45, 43, **ok)
    assert "can never be wrong" in validate(BEARISH, 3370, 3850, 3660, now=T0, expires_at=None)
    assert "already past" in validate(BEARISH, 3370, 3850, 3660, now=T0, expires_at=T0)
    assert "366 days" in validate(BEARISH, 3370, 3850, 3660, now=T0, expires_at=T0 + timedelta(days=400))
    assert "no reference price" in validate(BEARISH, 3370, 3850, None, **ok)
    assert "BULLISH or BEARISH" in validate("SHORT", 3370, 3850, 3660, **ok)


def test_resolve_target_invalidation_both_expiry_and_pending():
    from app.services.analyst_ledger import BEARISH, BOTH, BULLISH, EXPIRED, INVALIDATED, PENDING, TARGET_HIT, resolve

    call = dict(direction=BEARISH, ref_price=3660.0, target=3370.0, invalidation=3850.0, recorded_at=T0, expires_at=EXP)
    quiet = [_bar(h, 3670, 3640) for h in range(5)]
    assert resolve(**call, bars=quiet, now=T0 + timedelta(hours=6))["outcome"] == PENDING
    hit = resolve(**call, bars=quiet + [_bar(5, 3650, 3365)], now=T0 + timedelta(hours=7))
    assert hit["outcome"] == TARGET_HIT and hit["r"] == pytest.approx(290 / 190) and hit["at"] == T0 + timedelta(hours=5)
    wrong = resolve(**call, bars=quiet + [_bar(5, 3851, 3640), _bar(6, 3650, 3300)], now=T0 + timedelta(hours=8))
    assert wrong["outcome"] == INVALIDATED and wrong["r"] == -1.0               # the first level reached decides
    both = resolve(**call, bars=quiet + [_bar(5, 3900, 3300)], now=T0 + timedelta(hours=7))
    assert both["outcome"] == BOTH and both["r"] is None                         # counted, never guessed
    exp = resolve(**call, bars=quiet + [_bar(5, 3600, 3560, close=3565)], now=EXP)
    assert exp["outcome"] == EXPIRED and exp["price"] == 3565 and exp["r"] == pytest.approx(95 / 190)
    up = resolve(BULLISH, 43.0, 50.0, 40.0, T0, EXP, [_bar(1, 44, 42.5), _bar(2, 50.2, 44)], T0 + timedelta(hours=3))
    assert up["outcome"] == TARGET_HIT and up["r"] == pytest.approx(7 / 3)
    # no invalidation given: it can only reach its target or run out of time, and has no R
    none = resolve(BEARISH, 3660.0, 3370.0, None, T0, EXP, [_bar(1, 9999, 3400)], EXP)
    assert none["outcome"] == EXPIRED and none["r"] is None


def test_only_bars_that_open_after_the_stamp_and_before_the_expiry_count():
    from app.services.analyst_ledger import BEARISH, EXPIRED, PENDING, resolve

    call = dict(direction=BEARISH, ref_price=3660.0, target=3370.0, invalidation=3850.0, recorded_at=T0, expires_at=EXP)
    before = _bar(-1, 3660, 3300)              # the low was reached BEFORE the call was written
    after_expiry = SimpleNamespace(ts=EXP, high=3660, low=3300, close=3310)
    out = resolve(**call, bars=[before, _bar(0, 3670, 3640)], now=T0 + timedelta(hours=2))
    assert out["outcome"] == PENDING and out["bars_seen"] == 1
    out = resolve(**call, bars=[_bar(0, 3670, 3640, close=3650), after_expiry], now=EXP + timedelta(hours=2))
    assert out["outcome"] == EXPIRED and out["price"] == 3650


def test_scoreboard_floors_no_skill_is_zero_and_a_high_hit_rate_is_not_skill():
    from app.services.analyst_ledger import EXPIRED, INVALIDATED, PENDING, TARGET_HIT, VOID, scoreboard

    def row(outcome, r=None, p=None, late=False):
        return {"outcome": outcome, "r": r, "p_no_skill": p, "late": late}

    assert scoreboard([])["verdict"].startswith("NO RESOLVED CALL")
    few = scoreboard([row(TARGET_HIT, 2.0, 1 / 3)] * 5 + [row(PENDING, p=1 / 3), row(VOID)])
    assert few["verdict"].startswith("UNPROVEN") and few["calls"] == 6 and few["void"] == 1 and few["pending"] == 1
    assert few["hit_rate"] == 1.0 and few["label"] == "UNPROVEN"                 # five of five is still luck
    # near targets, far stops: 80% "right", and the mean R is NEGATIVE — target 0.2 R away, stop 1 R away
    scalper = scoreboard([row(TARGET_HIT, 0.2, 1 / 1.2)] * 24 + [row(INVALIDATED, -1.0, 1 / 1.2)] * 6)
    assert scalper["hit_rate"] == 0.8 and scalper["r_mean"] == pytest.approx(-0.04)
    assert scalper["verdict"].startswith("CANNOT SEPARATE") and scalper["coin_expected"] == pytest.approx(25.0)
    assert scalper["coin_hits"] == 24                                            # the coin would have made 25
    good = scoreboard([row(TARGET_HIT, 2.0, 1 / 3)] * 15 + [row(INVALIDATED, -1.0, 1 / 3)] * 10)
    assert good["verdict"].startswith("ABOVE NO SKILL") and "one population" in good["verdict"]
    assert good["coin_expected"] == pytest.approx(25 / 3) and good["coin_hits"] == 15
    bad = scoreboard([row(TARGET_HIT, 1.0, 0.5)] * 5 + [row(INVALIDATED, -1.0, 0.5)] * 25)
    assert bad["verdict"].startswith("BELOW NO SKILL")
    # calls with no invalidation resolve but carry no R: they cannot lift the verdict off UNPROVEN
    vague = scoreboard([row(TARGET_HIT)] * 30 + [row(EXPIRED)] * 2)
    assert vague["resolved"] == 32 and vague["r_n"] == 0 and vague["verdict"].startswith("UNPROVEN")
    assert vague["no_invalidation"] == 32 and vague["coin_n"] == 0


# ── the page and the two writes ───────────────────────────────────────────────────────────────
SYM = "LEDGERTST"


def _hour(now):
    return now.replace(minute=0, second=0, microsecond=0)


def _seed(db, price=3660.0, hours=30):
    """Closed 1h candles up to the last full hour, flat at `price`."""
    from app.models.trading import AnalystCall, Candle

    db.query(Candle).filter(Candle.symbol == SYM).delete(synchronize_session=False)
    db.query(AnalystCall).filter(AnalystCall.symbol == SYM).delete(synchronize_session=False)
    top = _hour(datetime.now(timezone.utc))
    for k in range(hours, 0, -1):
        db.add(Candle(symbol=SYM, tf="1h", ts=top - timedelta(hours=k), open=price, high=price + 5, low=price - 5,
                      close=price, volume=1.0, source="test"))
    db.commit()
    return top


def _clean(db):
    from app.models.trading import AnalystCall, Candle

    db.query(Candle).filter(Candle.symbol == SYM).delete(synchronize_session=False)
    db.query(AnalystCall).filter(AnalystCall.symbol == SYM).delete(synchronize_session=False)
    db.commit()


def _form(**over):
    exp = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d")
    f = {"analyst": "Gordon", "symbol": SYM, "direction": "BEARISH", "target": "3,370", "invalidation": "3850",
         "expires": exp, "said_at": "", "source_url": "https://x.com/example/status/1", "quote": "head and shoulders, 3370"}
    f.update(over)
    return f


def test_recording_stamps_the_time_and_the_price_itself_and_refuses_the_past(user_client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall
    from app.models.user import AuditLog
    from tests.conftest import page_content

    db = SessionLocal()
    try:
        _seed(db, price=3660.0)
        before = datetime.now(timezone.utc)
        r = user_client.post("/analyst-ledger/record", data=_form(), follow_redirects=False)
        assert r.status_code == 302 and "ok=" in r.headers["location"]
        (row,) = db.query(AnalystCall).filter(AnalystCall.symbol == SYM).all()
        assert row.ref_price == 3660.0 and row.target == 3370.0 and row.invalidation == 3850.0     # "3,370" is a price
        assert row.outcome is None and row.rule == "analyst-ledger-v1" and row.analyst == "Gordon"
        assert abs((row.recorded_at.replace(tzinfo=timezone.utc) - before).total_seconds()) < 60
        assert db.query(AuditLog).filter(AuditLog.action == "analyst_call_recorded",
                                         AuditLog.detail.like(f"call {row.id}:%")).count() == 1
        # refused: a "bearish target" above the price, an invalidation on the wrong side, no expiry, a dead symbol
        for bad, word in ((_form(target="3700"), "record+of+the+past"), (_form(invalidation="3600"), "already+be+wrong"),
                          (_form(expires=""), "can+never+be+wrong"), (_form(symbol="NOSUCHSYM"), "no+reference+price"),
                          (_form(target="abc"), "must+be+a+price"), (_form(analyst=" "), "name+is+required")):
            rr = user_client.post("/analyst-ledger/record", data=bad, follow_redirects=False)
            assert rr.status_code == 302 and "err=" in rr.headers["location"] and word in rr.headers["location"], bad
        assert db.query(AnalystCall).filter(AnalystCall.symbol == SYM).count() == 1               # nothing else written
        page = user_client.get("/analyst-ledger")
        t = page_content(page.text)
        assert page.status_code == 200 and "Call Ledger" in t and 'data-analyst="Gordon"' in t
        cell = t.split(f'data-call="{row.id}"')[1].split("</tr>")[0]
        assert "PENDING" in cell and "3370" in cell and "3850" in cell and "3660" in cell and "1.53" in cell
        assert "NO RESOLVED CALL YET" in t and "no skill is zero" in t
    finally:
        _clean(db)
        db.close()


def test_the_get_writes_nothing_and_the_sweep_fills_an_outcome_once(user_client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall, Candle
    from app.services import analyst_ledger as ledger
    from tests.conftest import page_content

    db = SessionLocal()
    try:
        _seed(db, price=3660.0)
        user_client.post("/analyst-ledger/record", data=_form(), follow_redirects=False)
        (row,) = db.query(AnalystCall).filter(AnalystCall.symbol == SYM).all()
        rec = row.recorded_at.replace(tzinfo=timezone.utc)
        # a bar that opens AFTER the stamp and trades down through the target
        nxt = _hour(rec) + timedelta(hours=1)
        db.add(Candle(symbol=SYM, tf="1h", ts=nxt, open=3660, high=3665, low=3360, close=3380, volume=1.0, source="test"))
        db.commit()
        later = nxt + timedelta(hours=1, minutes=5)                 # that bar has closed
        v = ledger.view(db, row.user_id, later)
        (d,) = [x for x in v["rows"] if x["id"] == row.id]
        assert d["outcome"] == "TARGET HIT" and d["stored"] is False and d["r"] == pytest.approx(290 / 190)
        db.refresh(row)
        assert row.outcome is None                                   # reading the ledger wrote nothing
        assert ledger.resolve_pending(db, later) >= 1
        db.refresh(row)
        assert row.outcome == "TARGET HIT" and row.outcome_r == pytest.approx(290 / 190) and row.outcome_filled_at
        # the candle is later "repaired" to never reach the target: the recorded outcome does not move
        db.query(Candle).filter(Candle.symbol == SYM, Candle.ts == nxt).update({"low": 3650.0})
        db.commit()
        assert ledger.resolve_pending(db, later) == 0
        (d2,) = [x for x in ledger.view(db, row.user_id, later)["rows"] if x["id"] == row.id]
        assert d2["outcome"] == "TARGET HIT" and d2["stored"] is True
        # a resolved call cannot be voided
        rv = user_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": "oops"}, follow_redirects=False)
        assert "err=" in rv.headers["location"] and "cannot+be+voided" in rv.headers["location"]
        t = page_content(user_client.get("/analyst-ledger").text)
        assert "TARGET HIT" in t.split(f'data-call="{row.id}"')[1].split("</tr>")[0]
    finally:
        _clean(db)
        db.close()


def test_void_needs_a_reason_keeps_the_row_and_is_the_owners_only(user_client, admin_client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall
    from app.models.user import AuditLog
    from app.services import analyst_ledger as ledger

    db = SessionLocal()
    try:
        _seed(db, price=43.0)
        user_client.post("/analyst-ledger/record", data=_form(direction="BULLISH", target="50", invalidation="40",
                                                               analyst="Typo"), follow_redirects=False)
        (row,) = db.query(AnalystCall).filter(AnalystCall.symbol == SYM).all()
        assert "reason+is+required" in user_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": " "},
                                                        follow_redirects=False).headers["location"]
        other = admin_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": "not mine"}, follow_redirects=False)
        assert "no+such+call" in other.headers["location"]            # another user's ledger does not hold it
        ok = user_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": "wrong target typed"}, follow_redirects=False)
        assert "ok=" in ok.headers["location"]
        db.refresh(row)
        assert row.voided_at is not None and row.void_reason == "wrong target typed" and row.outcome is None
        assert db.query(AuditLog).filter(AuditLog.action == "analyst_call_voided").count() >= 1
        v = ledger.view(db, row.user_id, datetime.now(timezone.utc))
        (board,) = [b for b in v["boards"] if b["analyst"] == "Typo"]
        assert board["calls"] == 0 and board["void"] == 1              # visible, counted nowhere
        assert ledger.resolve_pending(db) == 0                          # a void row is never resolved
        assert admin_client.get("/analyst-ledger").status_code == 200   # the other user's page: their own, empty
    finally:
        _clean(db)
        db.close()


def test_append_only_login_gated_and_nothing_here_can_reach_an_executor(client):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.models.trading import AnalystCall
    from app.routers import analyst_ledger as r

    routes = {(rt.path, tuple(sorted(rt.methods))) for rt in r.router.routes}
    assert routes == {("/analyst-ledger", ("GET",)), ("/analyst-ledger/record", ("POST",)),
                      ("/analyst-ledger/{call_id}/void", ("POST",))}             # no edit, no delete
    cols = {c.name for c in AnalystCall.__table__.columns}
    for bad in ("lot", "lots", "ticket", "order_id", "account_id", "confidence"):
        assert bad not in cols
    forbidden = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "notify", "telegram", "desk")
    for f in (ROOT / "app/services/analyst_ledger.py", ROOT / "app/routers/analyst_ledger.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for n in names:
                assert not any(x in n.lower() for x in forbidden), f"{f.name} imports {n}"
    svc = (ROOT / "app/services/analyst_ledger.py").read_text()
    assert "db.delete(" not in svc and ".delete(" not in svc
    readers = [f.name for f in ROOT.glob("app/**/*.py") if "analyst_ledger" in f.read_text()
               and f.name not in ("analyst_ledger.py", "main.py", "sweeper.py", "market_outlook.py", "api_outlook.py")   # 5.210: the outlook page shows the system's own record
               and f.parent.name != "models"]                    # the model's docstring names its service
    assert readers == [], f"no engine, lane or gate may read the ledger: {readers}"
    anon = TestClient(app)
    assert anon.get("/analyst-ledger", follow_redirects=False).status_code in (302, 303, 307, 401)
    assert "'/analyst-ledger'" in (ROOT / "app/templates/dash/_base.html").read_text()     # 5.210: named "Call Ledger"


def test_release_is_documented_with_its_schema_note():
    from app.version import VERSION

    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    # 5.209 moved the version on; this pins what the 5.208 ENTRY says, wherever it now sits in the log.
    assert VERSION >= "5.208" and "## 5.208 — " in text
    head = "## 5.208 — " + text.split("## 5.208 — ")[1].split("## 5.207")[0]
    assert "analyst_calls" in head and "NEW TABLE" in head and "analyst-ledger-v1" in head
    assert "2026-11-20 — ANALYST LEDGER" in (ROOT / "docs" / "OPEN_ITEMS.md").read_text()
    assert (ROOT / "docs" / "MARKET_SCENARIOS_SPEC_2026-11-20.md").exists()
