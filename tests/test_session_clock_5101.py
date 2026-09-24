"""v5.101 — sessions on the exchange clocks (session-clock-v2), mirroring
Pine v18.12: NY 08:00–17:00 America/New_York, London 08:00–17:00
Europe/London, Asia 09:00–18:00 Asia/Tokyo; later-opening session wins the
overlap; weekends stay WEEKEND; the legacy table is documentation only."""
from datetime import datetime, timezone

from app.services.market_time import session_bounds, session_of, session_start


def _u(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=timezone.utc)


def test_new_york_opens_at_0800_new_york_time_summer_and_winter():
    # 24 Sep 2026 (EDT): 08:00 NY = 12:00 UTC = 14:00 Warsaw — Shyam's "NY open 14:00"
    assert session_of(_u(2026, 9, 24, 11, 59)) == "LONDON"
    assert session_of(_u(2026, 9, 24, 12, 0)) == "NEW YORK"
    assert session_of(_u(2026, 9, 24, 13, 26)) == "NEW YORK"      # 15:26 Warsaw: 86 min into NY, not "just opened"
    assert session_of(_u(2026, 9, 24, 20, 59)) == "NEW YORK"
    assert session_of(_u(2026, 9, 24, 21, 0)) == "ASIA"           # the post-NY gap keeps the legacy label
    # 15 Jan 2026 (EST): 08:00 NY = 13:00 UTC
    assert session_of(_u(2026, 1, 15, 12, 59)) == "LONDON"
    assert session_of(_u(2026, 1, 15, 13, 0)) == "NEW YORK"
    assert session_of(_u(2026, 1, 15, 21, 59)) == "NEW YORK"
    assert session_of(_u(2026, 1, 15, 22, 0)) == "ASIA"


def test_london_and_asia_follow_their_own_clocks_and_weekends_hold():
    assert session_of(_u(2026, 9, 24, 6, 59)) == "ASIA"           # 07:59 London BST
    assert session_of(_u(2026, 9, 24, 7, 0)) == "LONDON"          # 08:00 London BST
    assert session_of(_u(2026, 1, 15, 7, 59)) == "ASIA"           # 07:59 London GMT
    assert session_of(_u(2026, 1, 15, 8, 0)) == "LONDON"
    assert session_of(_u(2026, 9, 24, 0, 0)) == "ASIA"            # 09:00 Tokyo
    assert session_of(_u(2026, 9, 26, 12, 0)) == "WEEKEND"


def test_bounds_and_session_start_come_from_the_exchange_clock():
    o, c = session_bounds("NEW YORK", _u(2026, 9, 24, 3))
    assert (o.hour, o.minute, c.hour) == (12, 0, 21)
    o, c = session_bounds("NEW YORK", _u(2026, 1, 15, 3))
    assert (o.hour, c.hour) == (13, 22)
    assert session_start(_u(2026, 9, 24, 13, 26)) == _u(2026, 9, 24, 12, 0)
    assert session_start(_u(2026, 9, 24, 9, 0)) == _u(2026, 9, 24, 7, 0)     # London
    assert session_start(_u(2026, 9, 26, 9, 0)) is None                        # weekend
