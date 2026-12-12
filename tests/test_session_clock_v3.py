"""Item 5 (FIVE_CHECKS 2026-12-02): Sunday 22:00–24:00 UTC bars are labelled WEEKEND while the market is open.

`session_of` (session-clock-v2) writes the session word onto evidence rows (LaneObservation.session, the backtest's
session series, spread history, macro reactions, fingerprints), so it is NOT changed. `session_of_v3` stands beside
it, NOT wired into any recorder; two pure displays (the Workspace badge and the clock strip on every page) use it."""
from __future__ import annotations

import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

U = timezone.utc
ROOT = Path(__file__).resolve().parents[1]
WINTER_SUN = datetime(2026, 1, 11, tzinfo=U)             # Sunday, New York on EST, London on GMT
SUMMER_SUN = datetime(2026, 7, 12, tzinfo=U)             # Sunday, New York on EDT, London on BST


def at(day, h, m=0):
    return day + timedelta(hours=h, minutes=m)


def test_v2_today_labels_the_open_sunday_evening_weekend():
    """Documented, not changed: v2 asks only "is it Saturday or Sunday (UTC)". The 24/5 week reopens Sunday 22:00
    UTC by the platform's own market_status, and v2 still says WEEKEND until midnight — in both seasons."""
    from app.services.market_time import SESSION_RULE, market_status, session_of

    assert SESSION_RULE == "session-clock-v2"
    for sun in (WINTER_SUN, SUMMER_SUN):
        assert sun.weekday() == 6
        assert market_status("GOLD", at(sun, 22, 30))["open"] is True
        assert session_of(at(sun, 22, 30)) == "WEEKEND"
        assert session_of(at(sun, 23, 59)) == "WEEKEND"


def test_v3_sunday_open_in_both_dst_seasons():
    """session-clock-v3: WEEKEND is the closed trading week (the predicate market_status already uses: Friday
    22:00 UTC to Sunday 22:00 UTC), not the calendar day. After the Sunday open the word is the exchange-clock
    session; at 22:00 UTC Tokyo reads 07:00 Monday in both seasons (Japan has no DST), before its 09:00 open, so
    the word is the gap label ASIA — the same word v2 gives the same hour on any weekday."""
    from app.services.market_time import SESSION_RULE_V3, session_of, session_of_v3

    assert SESSION_RULE_V3 == "session-clock-v3"
    for sun in (WINTER_SUN, SUMMER_SUN):
        assert session_of_v3(at(sun, 12)) == "WEEKEND"
        assert session_of_v3(at(sun, 21, 59)) == "WEEKEND"
        assert session_of_v3(at(sun, 22, 0)) == "ASIA"
        assert session_of_v3(at(sun, 23, 59)) == "ASIA"
        assert session_of_v3(at(sun, 22, 0)) == session_of(at(sun, 22, 0) + timedelta(days=1))   # Monday's word
        assert session_of_v3(at(sun, -24 + 12)) == "WEEKEND"                                     # Saturday noon


def test_v3_friday_close_in_both_dst_seasons():
    """The other edge of the same predicate: from Friday 22:00 UTC the week is closed. v2 says ASIA there (the
    after-New-York gap label) while nothing can trade; v3 says WEEKEND. Before 22:00 the two agree."""
    from app.services.market_time import session_of, session_of_v3

    for sun in (WINTER_SUN, SUMMER_SUN):
        fri = sun - timedelta(days=2)
        assert fri.weekday() == 4
        assert session_of_v3(at(fri, 21, 59)) == session_of(at(fri, 21, 59))
        assert session_of(at(fri, 22, 0)) == "ASIA" and session_of_v3(at(fri, 22, 0)) == "WEEKEND"


def test_v3_equals_v2_everywhere_else_and_agrees_with_market_status():
    """Every 30 minutes of two whole weeks (one per season): outside the two edges v3 == v2, and v3 says WEEKEND
    exactly when market_status says the 24/5 week is closed."""
    from app.services.market_time import market_status, session_of, session_of_v3

    edges = 0
    for sun in (WINTER_SUN, SUMMER_SUN):
        t = sun - timedelta(days=6)
        while t < sun + timedelta(days=1):
            closed = not market_status("GOLD", t)["open"]
            assert (session_of_v3(t) == "WEEKEND") == closed, t
            edge = (t.weekday() == 6 and t.hour >= 22) or (t.weekday() == 4 and t.hour >= 22)
            if edge:
                edges += 1
                assert session_of_v3(t) != session_of(t), t
            else:
                assert session_of_v3(t) == session_of(t), t
            t += timedelta(minutes=30)
    assert edges == 16


def test_v3_is_wired_into_no_recorder():
    """The session word on evidence rows stays session-clock-v2. v3 may be named only by market_time itself and
    by the Workspace page's badge (app/routers/dashboard.py)."""
    hits = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "app").rglob("*.py")
                  if "session_of_v3" in p.read_text() or "current_session_v3" in p.read_text())
    # JOB 4: the NEW v2 lane engines (services/lanes_v2.py) read it; the v1 recorders still do not
    assert hits == ["app/routers/dashboard.py", "app/services/lanes_v2.py", "app/services/market_time.py"]
    assert '"session_rule": "session-clock-v2"' in (ROOT / "app/services/collector.py").read_text()


def test_the_workspace_badge_shows_the_v3_word(user_client, monkeypatch):
    """Render the branch: on an open Sunday evening the badge must not say WEEKEND."""
    from app.services import market_time

    real = datetime

    class Frozen(real):
        @classmethod
        def now(cls, tz=None):
            return real(2026, 7, 12, 22, 30, tzinfo=tz or U)

    monkeypatch.setattr(market_time, "datetime", Frozen)
    assert market_time.current_session() == "WEEKEND" and market_time.current_session_v3() == "ASIA"
    page = user_client.get("/dashboard")
    assert page.status_code == 200
    assert "SESSION: ASIA" in page.text and "SESSION: WEEKEND" not in page.text


def _clock_js():
    src = (ROOT / "app/templates/dash/_base.html").read_text()
    a = src.index("function sessionOf(d)")
    return src[a:src.index("function tick()", a)]


def test_the_clock_strip_on_every_page_follows_the_trading_week():
    """The strip's own script said WEEKEND and "FX · metals · indices CLOSED" for the whole of Sunday. Run the
    page's actual function (cut out of the template) under node at the edges."""
    js = _clock_js()
    assert "wd === 0 || wd === 6" not in js                       # the calendar-day test is gone
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: the script was read, not run")
    cases = {"2026-07-12T21:59:00Z": "WEEKEND", "2026-07-12T22:00:00Z": "ASIA", "2026-01-11T23:30:00Z": "ASIA",
             "2026-01-11T12:00:00Z": "WEEKEND", "2026-01-10T12:00:00Z": "WEEKEND", "2026-01-09T20:59:00Z": "NEW YORK", "2026-01-09T21:59:00Z": "ASIA",
             "2026-01-09T22:00:00Z": "WEEKEND", "2026-01-07T08:00:00Z": "LONDON"}
    prog = ("var shift = 0;\n" + js + "\nvar out = {};\n"
            + "".join(f"out['{k}'] = sessionOf(new Date('{k}'));\n" for k in cases)
            + "console.log(JSON.stringify(out));")
    import json

    got = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    for k, word in cases.items():
        assert got[k][0] == word, (k, got[k])
        assert ("CLOSED" in got[k][1]) == (word == "WEEKEND"), (k, got[k])
