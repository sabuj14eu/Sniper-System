"""🕰 THE BROKER'S CLOCK — one rule, in one place (v5.213, broker-clock-v1).

WHAT THE RULE IS. The broker's server keeps "New York + 7 hours": its
day ends at 17:00 New York, so the server reads UTC+3 while the US is on
summer time and UTC+2 after. It changes on the US dates (second Sunday
of March, first Sunday of November), NOT on the European ones.

HOW WE KNOW. The reporter's own log on the Windows box, 2026-11-01 (box
time is UTC+1): `06:22:48 UTC broker UTC offset detected: +3h` is the
last +3h line and `06:55:13 UTC broker offset CHANGED … was +3h, now
reads +2h` the first of the new one. Europe had changed a week earlier,
on 25 October; the terminal measured +3h, from live ticks with a 24/7
symbol agreeing, for the whole week between.

WHAT WAS WRONG UNTIL NOW. Since 2026-08-21 the reporter converted every
bar through `Europe/Athens`, and this platform's audit judged a stamp
"right" by the same calendar. The two calendars agree for about 48
weeks of the year. In the other four — about three weeks each March and
one each autumn, US on summer time, Europe on winter time — every bar
and every trade time was stamped ONE HOUR LATE, and the audit called
that row right. Uniform inside those weeks, so no grid test, no twin
test and no count could see it: INTERNAL CONSISTENCY IS NOT CORRECTNESS,
one level below where the law was first written.

ONE WITNESS, AND ITS LIMIT. The log shows ONE change (autumn 2026). The
March change and the earlier years are the rule's prediction, not yet a
measurement; a read-only check of the gold break hour in stored rows is
the second witness (docs/OPEN_ITEMS.md, 2026-11-21). The
server also moved somewhere between 06:22 and 06:55 UTC, not at the
stroke of 06:00, so a bar inside `GUARD_S` of a change is UNDECIDED here
rather than called either season.

THE REPORTER CARRIES ITS OWN COPY. `agents/mt5_reporter/mt5_reporter.py`
is one standalone file on a Windows box and cannot import this module.
`tests/test_broker_clock_5213.py` holds the two copies equal over
twenty-five years of timestamps; change one without the other and that
test fails.

Nothing here reads a price, a signal or a level.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.market_time import aware

RULE = "broker-clock-v1"
REF_TZ_NAME = "America/New_York"
SHIFT_S = 7 * 3600
NAME = "America/New_York+7h"
# The server did not move on the stroke of the US change (see above).
GUARD_S = 7200

_REF = ZoneInfo(REF_TZ_NAME)


def offset_s(at) -> int:
    """The server's UTC offset, in seconds, at a UTC instant."""
    return int(aware(at).astimezone(_REF).utcoffset().total_seconds()) + SHIFT_S


def wall_to_utc(mt5_time: int) -> int:
    """One MT5 timestamp -> true UTC epoch.

    MT5 hands back a Unix value whose UTC rendering IS the server's wall
    clock. Seven hours earlier is New York's wall clock, and New York's
    own calendar turns that into UTC. The hour that occurs twice at the
    autumn change resolves to its FIRST occurrence, as MT5 orders it."""
    wall = datetime.fromtimestamp(int(mt5_time), tz=timezone.utc).replace(tzinfo=None)
    local = (wall - timedelta(seconds=SHIFT_S)).replace(tzinfo=_REF, fold=0)
    return int(local.timestamp())


def season(at, guard_s: int = GUARD_S) -> str | None:
    """"summer" (server UTC+3), "winter" (UTC+2), or None inside
    `guard_s` of a change, where the stamp itself may be the hour that is
    in question."""
    at = aware(at)
    g = timedelta(seconds=guard_s)
    before, after = offset_s(at - g), offset_s(at + g)
    if before != after:
        return None
    return "summer" if before == 3 * 3600 else "winter"
