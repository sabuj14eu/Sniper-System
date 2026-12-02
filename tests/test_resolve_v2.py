"""lane-resolve-v2 -- the resolver BESIDE the frozen one (docs/FIVE_CHECKS_2026-12-02.md, 3+4, findings 1 and 4).

The first test was committed FAILING, before the ruleset existed: the hand case of the five checks must not
read TP1 when one bar's open/high/low/close is all there is to say which came first."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

T0 = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _bar(i, o, h, l, c, step=900):
    return SimpleNamespace(ts=T0 + timedelta(seconds=step * i), open=o, high=h, low=l, close=c)


def test_the_hand_case_is_not_a_take_profit_under_v2():
    # BUY entry 100, SL 99, TP 103; one bar O 103.5 H 104 L 100 C 100.2. The frozen rule says TP1 +3.0R.
    from app.services.collector import resolve_detailed
    from app.services.resolve_v2 import resolve_v2

    bars = [_bar(0, 103.5, 104.0, 100.0, 100.2)]
    frozen = resolve_detailed("BUY", 100.0, 99.0, 103.0, bars)
    assert (frozen["outcome"], frozen["r"]) == ("TP1", 3.0)          # v1 is unchanged and still says so
    got = resolve_v2("BUY", 100.0, 99.0, 103.0, bars)
    assert got["outcome"] != "TP1"
    assert (got["outcome"], got["r"]) == ("TIMEOUT", 0.2)            # filled; marked at the last close
    assert got["fill_bar"] == "CONSERVATIVE_NO_1M"
