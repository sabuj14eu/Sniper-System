"""Item 7 (FIVE_CHECKS 2026-12-02): the weekly RSI and the 200-week ratio include the unfinished week.

The card is display-only inside this repository (test_position_card_5233 searches for readers), but /api/v1 hands
`value` to the Terminal, whose use of it cannot be read from here. So `value` keeps its exact number; the row SAYS
that it includes the unfinished week and carries the closed-weeks-only figure beside it (append-only)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services import position_card as PC

U = timezone.utc


def _days(n, last_day, close_of=lambda i: 100.0 + (i % 7) * 3.0 + i * 0.05):
    """n closed daily bars ending on `last_day` (a date at 00:00 UTC), oldest first."""
    out = []
    for i in range(n):
        ts = last_day - timedelta(days=n - 1 - i)
        c = close_of(i)
        out.append((ts, c + 1.0, c - 1.0, c))
    return out


WED = datetime(2026, 12, 2, tzinfo=U)                     # Wednesday: its ISO week ends Sunday 6 Dec 24:00 UTC


def test_closed_weekly_closes_drops_the_week_that_has_not_ended():
    """Mon 23 Nov .. Wed 2 Dec: the week of 23 Nov is complete (its last close is Sunday's), the week of 30 Nov
    holds Mon, Tue, Wed only. weekly_closes keeps Wednesday's close as that week's "weekly close"; the closed
    list stops at Sunday 29 Nov. From Monday 7 Dec 00:00 UTC the same bars are all closed weeks."""
    days = [(datetime(2026, 11, 23, tzinfo=U) + timedelta(days=i), 0, 0, float(i)) for i in range(10)]
    assert PC.weekly_closes(days) == [6.0, 9.0]
    mid = datetime(2026, 12, 3, 0, 0, tzinfo=U)
    assert PC.closed_weekly_closes(days, mid) == [6.0]
    assert PC.closed_weekly_closes(days, datetime(2026, 12, 6, 23, 59, tzinfo=U)) == [6.0]
    assert PC.closed_weekly_closes(days, datetime(2026, 12, 7, 0, 0, tzinfo=U)) == [6.0, 9.0]
    assert PC.closed_weekly_closes([], mid) == []


def test_mid_week_the_rows_keep_their_number_and_say_what_it_includes():
    days = _days(1600, WED)
    now = WED + timedelta(days=1, hours=6)                # Thursday 06:00 UTC: Wednesday's bar is the newest closed
    rows = {r["key"]: r for r in PC.build("TEST", days, now)["rows"]}
    weeks, closed = PC.weekly_closes(days), PC.closed_weekly_closes(days, now)
    assert len(closed) == len(weeks) - 1 and closed == weeks[:-1]
    for key in ("w200", "rsi_w"):
        r = rows[key]
        assert r["includes_unfinished_week"] is True
        assert "includes the unfinished week" in r["unfinished_note"] and "2026-11-30" in r["unfinished_note"]
        assert r["closed_weeks_text"] in r["unfinished_note"]
    # the number every reader already has is NOT moved …
    assert rows["rsi_w"]["value"] == PC.rsi(weeks)
    assert rows["w200"]["value"] == round(days[-1][3] / (sum(weeks[-200:]) / 200), 3)
    # … and the closed-weeks figure is computed from closed weeks only
    assert rows["rsi_w"]["closed_weeks_value"] == PC.rsi(closed)
    assert rows["w200"]["closed_weeks_value"] == round(days[-1][3] / (sum(closed[-200:]) / 200), 3)
    assert rows["rsi_w"]["closed_weeks_value"] != rows["rsi_w"]["value"]          # on this series they differ
    assert "includes_unfinished_week" not in rows["mayer"]                         # daily rows have no such thing


def test_when_the_newest_bar_ends_its_week_there_is_nothing_to_disclose():
    sunday = datetime(2026, 11, 29, tzinfo=U)
    now = sunday + timedelta(days=1, hours=6)             # Monday 06:00 UTC: Sunday's bar closed, the week is over
    days = _days(1600, sunday)
    rows = {r["key"]: r for r in PC.build("TEST", days, now)["rows"]}
    for key in ("w200", "rsi_w"):
        assert rows[key]["includes_unfinished_week"] is False and rows[key]["unfinished_note"] == ""
        assert rows[key]["closed_weeks_value"] == rows[key]["value"]


def test_the_card_prints_the_disclosure_only_in_that_branch():
    """Render both branches of the macro."""
    from app.templating import templates

    tpl = templates.env.from_string('{% from "dash/_position_card.html" import position_card %}{{ position_card(c) }}')
    mid = tpl.render(c=PC.build("TEST", _days(1600, WED), WED + timedelta(days=1, hours=6)))
    assert mid.count("includes the unfinished week") == 2 and "on closed weeks only" in mid
    done = tpl.render(c=PC.build("TEST", _days(1600, datetime(2026, 11, 29, tzinfo=U)),
                                 datetime(2026, 11, 30, 6, tzinfo=U)))
    assert "includes the unfinished week" not in done and "Weekly RSI" in done


def test_too_few_closed_weeks_is_unknown_beside_a_known_number():
    """15 weekly closes with the unfinished one, 14 without: the old RSI exists, the closed-weeks one cannot
    (it needs 15) and says UNKNOWN — never a number borrowed from the other definition."""
    days = _days(7 * 14 + 3, WED)
    now = WED + timedelta(days=1, hours=6)
    assert len(PC.weekly_closes(days)) == 15 and len(PC.closed_weekly_closes(days, now)) == 14
    r = {x["key"]: x for x in PC.build("TEST", days, now)["rows"]}["rsi_w"]
    assert r["value"] is not None and r["closed_weeks_value"] is None and r["closed_weeks_text"] == "UNKNOWN"
    assert "UNKNOWN" in r["unfinished_note"]
