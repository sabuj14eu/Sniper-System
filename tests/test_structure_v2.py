"""Item 2 (FIVE_CHECKS 2026-12-02): swing ties — two equal highs within 3 bars turn HH/HL into MIXED.

`structure.classify` (structure-v1) feeds the frozen lanes (auto-v1, scalp/session/swing-v1 build only on HH/HL or
LH/LL) and backtest.precompute carries the same rule inline. Neither is changed. The first tests DOCUMENT what v1
does today, with the arithmetic; `classify_v2` (structure-v2) stands beside it and is NOT WIRED into any engine."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

T0 = datetime(2026, 3, 3, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[1]

#        index: 0   1   2   3    4   5   6     7     8     9   10  11  12    13    14    15
UP = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 14, 13, 12, 11.5, 12.5, 13.5, 14.5]
PLATEAU = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 14, 14, 12, 11.5, 12.5, 13.5, 14.5]      # index 10 = index 9
EQUAL_TOP = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 13, 12.5, 12, 11.5, 12.5, 13.5, 14.5]  # index 9 = index 3


def path(prices):
    return [SimpleNamespace(high=p + 0.5, low=p - 0.5, close=float(p), open=float(p), volume=100.0,
                            ts=T0 + timedelta(minutes=15 * i)) for i, p in enumerate(prices)]


def test_v1_today_a_two_bar_top_is_two_swing_highs_and_reads_mixed():
    """PLATEAU is UP with ONE more bar at the top (index 10 = 14, like index 9). By hand, swing = 3:
        index 3:  highest of bars 0..6            -> swing high 13.5
        index 9:  14.5 == max of bars 6..12       -> swing high 14.5
        index 10: 14.5 == max of bars 7..13       -> swing high 14.5 AGAIN (the test is `==`, so both bars pass)
        lows: index 6 -> 10.0, index 12 -> 11.0   (rising)
    v1 compares the LAST TWO swing highs: 14.5 against 14.5 — not higher, not lower -> MIXED. The 13.5 the top
    actually rose from is no longer compared. One swing counted twice hides a higher high: the lanes read this
    as "no structure" and wait. This is today's behaviour, documented, not changed."""
    from app.services.backtest import precompute
    from app.services.structure import classify

    out = classify(path(PLATEAU))
    assert out["state"] == "MIXED" and out["swing_highs"] == [14.5, 14.5] and out["swing_lows"] == [10.0, 11.0]
    assert classify(path(UP))["state"] == "HH/HL"                       # one bar fewer at the top: HH/HL
    assert precompute(path(PLATEAU))["structure"][15] == "MIXED"        # the backtest's inline copy agrees
    assert precompute(path(UP))["structure"][15] == "HH/HL"


def test_v1_today_an_equal_second_high_over_a_higher_low_reads_mixed():
    """EQUAL_TOP: swing highs 13.5 (index 3) and 13.5 (index 9, six bars later — a separate swing), swing lows
    10.0 -> 11.0. v1: the high is not higher (and not lower) -> MIXED, although nothing fell."""
    from app.services.structure import classify

    out = classify(path(EQUAL_TOP))
    assert out["state"] == "MIXED" and out["swing_highs"] == [13.5, 13.5] and out["swing_lows"] == [10.0, 11.0]


def test_v2_counts_a_plateau_once():
    """structure-v2 rule 1: a swing whose price EQUALS the previous swing of the same kind and sits within
    `swing` bars of it is the same swing (a flat top), counted once. PLATEAU: highs 13.5 -> 14.5 -> HH/HL."""
    from app.services.structure import classify_v2

    out = classify_v2(path(PLATEAU))
    assert out["rule"] == "structure-v2" and out["state"] == "HH/HL"
    assert out["swing_highs"] == [13.5, 14.5] and out["swing_lows"] == [10.0, 11.0]
    assert out["v1_state"] == "MIXED" and out["differs_from_v1"] is True
    mirror = classify_v2(path([24 - p for p in PLATEAU]))
    assert mirror["state"] == "LH/LL" and mirror["v1_state"] == "MIXED"


def test_v2_an_equal_high_is_not_a_lower_high():
    """structure-v2 rule 2: HH/HL when neither the high nor the low FELL and at least one ROSE; LH/LL when
    neither rose and at least one fell. EQUAL_TOP: high equal, low rose -> HH/HL. Its mirror -> LH/LL."""
    from app.services.structure import classify_v2

    assert classify_v2(path(EQUAL_TOP))["state"] == "HH/HL"
    assert classify_v2(path([24 - p for p in EQUAL_TOP]))["state"] == "LH/LL"


def test_v2_never_invents_a_direction():
    """Both equal -> MIXED (nothing rose, nothing fell). A real disagreement stays MIXED. Nothing measured stays
    UNKNOWN. And wherever v1 already gives a direction, v2 gives the same one."""
    import random

    from app.services.structure import classify, classify_v2

    flat = list(EQUAL_TOP)
    flat[12] = 10.5                                    # second swing low 10.0 == the first
    out = classify_v2(path(flat))
    assert out["swing_highs"] == [13.5, 13.5] and out["swing_lows"] == [10.0, 10.0] and out["state"] == "MIXED"
    broad = list(UP)
    broad[12] = 9                                      # highs rise, lows fall
    assert classify_v2(path(broad))["state"] == "MIXED"
    assert classify_v2(path(UP[:10]))["state"] == "UNKNOWN"
    assert classify_v2(path([10 + i for i in range(16)]))["state"] == "UNKNOWN"

    rnd = random.Random(7)
    seen = {"HH/HL": 0, "LH/LL": 0, "changed": 0}
    for _ in range(400):
        p, prices = 100.0, []
        for _ in range(rnd.randint(11, 60)):
            p += rnd.choice([-1.0, -0.5, 0.0, 0.5, 1.0])          # a coarse grid: ties are common
            prices.append(p)
        a, b = classify(path(prices)), classify_v2(path(prices))
        if a["state"] in ("HH/HL", "LH/LL"):
            assert b["state"] == a["state"], prices               # v2 never overturns a v1 direction
            seen[a["state"]] += 1
        if a["state"] == "UNKNOWN":
            assert b["state"] == "UNKNOWN"                        # v2 measures nothing v1 could not
        seen["changed"] += b["differs_from_v1"]
    assert seen["HH/HL"] and seen["LH/LL"] and seen["changed"]    # the property was exercised, and v2 does differ


def test_v2_is_not_wired_into_any_engine_or_page():
    """NOT WIRED. Wiring structure-v2 changes when a live lane builds a setup — the owner's decision, and by the
    constitution a NEW versioned engine, not an edit to auto-v1 / scalp / session / swing-v1."""
    hits = [str(p.relative_to(ROOT)) for p in (ROOT / "app").rglob("*") if p.suffix in (".py", ".html")
            and p.name != "structure.py" and ("classify_v2" in p.read_text() or "structure-v2" in p.read_text())]
    # JOB 4 wires it, on purpose, into the NEW v2 lane engines only (services/lanes_v2.py); no v1 engine, no page
    assert hits == ["app/services/lanes_v2.py"]
    from app.services import structure

    assert structure.RULE == "structure-v1" and structure.RULE_V2 == "structure-v2"
