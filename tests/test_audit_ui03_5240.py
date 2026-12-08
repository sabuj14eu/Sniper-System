"""Audit UI-03 (v5.240) — /vps says "running" only while the heartbeat
is inside the window the engineering board uses.

Before: the page drew green "EA running / MT5 running" straight from the
stored booleans; the heartbeat time was printed above them and gated
nothing. For the same row `engineering.check_heartbeats` said RED
"heartbeat stale … UNKNOWN health, never healthy". Two readers of one
row, two answers.

These tests RENDER the real route as the row's owner, and ask the
engineering board about the SAME row in the same test.
"""
import re
from contextlib import contextmanager
from datetime import timedelta

import pytest

from app.services.engineering import HEARTBEAT_STALE_MIN, check_heartbeats
from app.services.freshness import LIVE, STALE, UNKNOWN

DEMO_PHONE = "+10000000001"          # the account `user_client` is logged in as


@contextmanager
def _only_row(**fields):
    """The demo user's VPS row set to `fields`, and the ONLY row in the
    table — so the board's verdict is about this row and nothing else.
    Every row is put back afterwards."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account, VPSStatus
    from app.models.user import User

    db = SessionLocal()
    cols = [c.name for c in VPSStatus.__table__.columns if c.name != "id"]
    snapshot = [{c: getattr(r, c) for c in cols} for r in db.query(VPSStatus).all()]
    try:
        uid = db.query(User).filter_by(phone=DEMO_PHONE).one().id
        db.query(VPSStatus).delete()
        db.add(VPSStatus(user_id=uid, **fields))
        db.commit()
        expected = db.query(MT5Account).filter_by(user_id=uid, status="active").count() > 0
        yield db, uid, expected
    finally:
        db.rollback()
        db.query(VPSStatus).delete()
        db.expunge_all()
        for row in snapshot:
            db.add(VPSStatus(**row))
        db.commit()
        db.close()


def _monitor(html: str) -> str:
    """The page's own content about the VPS — heartbeat line to the restart
    form — without the navigation chrome around it."""
    m = re.search(r"<p[^>]*data-vps-heartbeat.*?(?=<form[^>]*/vps/restart)", html, re.S)
    assert m, "the VPS monitor block is not on the page"
    return m.group(0)


def _ago(**kw):
    from app.models.user import utcnow

    return utcnow() - timedelta(**kw)


def test_never_reported_reads_unknown_and_shows_no_state(user_client):
    """(a) The registration row: no heartbeat. The booleans are set True
    here to prove they are not printed without one."""
    with _only_row(updated_at=None, ea_running=True, mt5_running=True,
                   internet_ok=True) as (db, uid, _):
        block = _monitor(user_client.get("/vps").text)
        assert f'data-state="{UNKNOWN}"' in block and ">UNKNOWN<" in block
        assert "No agent heartbeat received yet" in block
        assert "running" not in block and "stopped" not in block
        assert "emerald" not in block and "rose" not in block
        assert "data-vps-reported" not in block

        status, summary, _ = check_heartbeats(db)
        assert status != "GREEN" and f"never posted: user {uid}" in summary


def test_registration_default_row_is_not_reported_as_stopped(user_client):
    """Never reported is not "stopped": the default row (all False) used to
    render red "EA stopped / MT5 stopped" beside "no heartbeat yet"."""
    with _only_row() as _:
        block = _monitor(user_client.get("/vps").text)
        assert f'data-state="{UNKNOWN}"' in block
        assert "stopped" not in block and "rose" not in block


def test_fresh_heartbeat_shows_running_in_green(user_client):
    """(b) Inside the window the page says what the reporter says."""
    with _only_row(updated_at=_ago(minutes=2), ea_running=True, mt5_running=True,
                   internet_ok=True) as (db, uid, _):
        block = _monitor(user_client.get("/vps").text)
        assert f'data-state="{LIVE}"' in block
        assert re.search(r"Last heartbeat: \d{4}-\d\d-\d\d \d\d:\d\d UTC \(heartbeat [0-3] min ago\)", block)
        for word in ("EA running", "MT5 running"):
            assert re.search(rf'<span class="[^"]*emerald[^"]*">{word}</span>', block), word
        assert "last reported" not in block.lower() and "STALE" not in block

        status, summary, _ = check_heartbeats(db)
        assert status == "GREEN" and "1 reporting, terminals up" in summary


def test_fresh_heartbeat_with_mt5_down_is_red_on_both(user_client):
    """A live reporter whose terminal is down: both readers say so."""
    with _only_row(updated_at=_ago(minutes=1), ea_running=True, mt5_running=False) as (db, uid, _):
        block = _monitor(user_client.get("/vps").text)
        assert f'data-state="{LIVE}"' in block
        assert re.search(r'<span class="[^"]*rose[^"]*">MT5 stopped</span>', block)
        assert "MT5 running" not in block

        status, summary, _ = check_heartbeats(db)
        assert status == "RED" and f"user {uid}" in summary and "MT5 NOT RUNNING" in summary


def test_stale_heartbeat_reads_stale_and_running_is_never_green(user_client):
    """(c) The audit's reproduction: an old heartbeat above green badges."""
    hb = _ago(hours=2, minutes=5)
    with _only_row(updated_at=hb, ea_running=True, mt5_running=True, internet_ok=True,
                   last_order_ok_at=hb) as (db, uid, expected):
        block = _monitor(user_client.get("/vps").text)
        stamp = hb.strftime("%Y-%m-%d %H:%M UTC")
        assert f'data-state="{STALE}"' in block and ">STALE<" in block
        assert f"last heartbeat 2 h 5 min ago ({stamp}) — health unknown" in block
        assert "Whether the EA and MT5 are running now is not known" in block
        # no green, no red: nothing on a stale row is a current fact
        assert "emerald" not in block and "rose" not in block
        # the last REPORTED value may be shown — labelled, dated, grey
        assert f"Last reported at {stamp} — not current" in block
        for word in ("EA running", "MT5 running"):
            assert re.search(rf'<span class="[^"]*text-slate-400[^"]*">last reported: {word}</span>', block), word
            assert f">{word}<" not in block

        status, summary, findings = check_heartbeats(db)
        assert status != "GREEN" and f"user {uid} 2h" in summary
        if expected:                       # an active account is expected to report
            assert status == "RED" and summary.startswith("stale: ")
            assert "UNKNOWN health, never healthy" in findings[0]["evidence"]


def test_months_old_heartbeat_carries_its_age_in_days(user_client):
    with _only_row(updated_at=_ago(days=129, hours=3, minutes=1), ea_running=True,
                   mt5_running=True) as _:
        block = _monitor(user_client.get("/vps").text)
        assert f'data-state="{STALE}"' in block and "129 d 3 h ago" in block
        assert "emerald" not in block


@pytest.mark.parametrize("age_min,live", [(HEARTBEAT_STALE_MIN - 1, True),
                                          (HEARTBEAT_STALE_MIN + 1, False)])
def test_page_and_engineering_board_agree_on_the_same_row(user_client, age_min, live):
    """ONE window. A minute inside it both readers call the row live; a
    minute outside it neither does — the page is never green where the
    board is not."""
    with _only_row(updated_at=_ago(minutes=age_min), ea_running=True,
                   mt5_running=True, internet_ok=True) as (db, uid, _):
        block = _monitor(user_client.get("/vps").text)
        status, summary, _ = check_heartbeats(db)

        page_live = f'data-state="{LIVE}"' in block
        board_live = status == "GREEN"
        assert page_live is live and board_live is live, (block[:300], status, summary)
        assert ("emerald" in block) is live
        if not live:
            assert f'data-state="{STALE}"' in block and f"user {uid}" in summary


def test_page_states_its_window(user_client):
    with _only_row(updated_at=_ago(minutes=1)) as _:
        html = user_client.get("/vps").text
        assert f"only a heartbeat from the last {HEARTBEAT_STALE_MIN} minutes is shown as current" in html
        assert "a live process, not a green endpoint, is the proof" not in html


def test_route_uses_the_engineering_window_not_its_own():
    from app.routers import accounts
    from app.services import engineering, public_status

    assert accounts.HEARTBEAT_STALE_MIN is engineering.HEARTBEAT_STALE_MIN
    assert public_status.HEARTBEAT_STALE_MIN is engineering.HEARTBEAT_STALE_MIN
