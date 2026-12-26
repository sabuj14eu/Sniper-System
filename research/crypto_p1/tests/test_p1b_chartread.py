"""Chart Read (plan 5.9): the ported conditions against the Terminal's own chartread + smc, and no look-ahead."""
import numpy as np
import pytest

import terminal_ref
from p1.chartread import CONDS, CONFIRMED, FAILED, NA, WAITING, WEIGHTS, chart_read

NAMES = {"CONFIRMED": CONFIRMED, "WAITING": WAITING, "FAILED": FAILED, "NOT APPLICABLE": NA}


def _bars(seed, n=420, vol=0.004):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1])) * (1 + rng.normal(0, vol / 3, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol, n)))
    return o, h, l, c


def test_weights_are_the_terminals_and_sum_to_14():
    assert WEIGHTS == {"bos": 3, "choch": 3, "rejection": 3, "engulfing": 2, "swing": 2, "ema": 1} and sum(WEIGHTS.values()) == 14


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_score_reads_nothing_after_its_own_bar(seed):
    o, h, l, c = _bars(seed, 900)
    full = chart_read(o, h, l, c)
    for N in (130, 477, 760):
        cut = chart_read(o[:N], h[:N], l[:N], c[:N])
        assert np.array_equal(cut["sell"], full["sell"][:N]) and np.array_equal(cut["buy"], full["buy"][:N])
        for side in ("SELL", "BUY"):
            for k in CONDS:
                assert np.array_equal(cut["status"][side][k], full["status"][side][k][:N]), (side, k, N)


def test_every_condition_fires_somewhere_on_random_bars():
    o, h, l, c = _bars(7, 3000, 0.006)
    r = chart_read(o, h, l, c)
    for side in ("SELL", "BUY"):
        for k in CONDS:
            assert (r["status"][side][k] == CONFIRMED).any(), (side, k)
    assert r["sell"].max() <= 14 and r["buy"].max() <= 14 and (r["sell"] + r["buy"]).max() <= 14 + 5      # rejection + engulfing can be on both sides


@pytest.mark.skipif(not terminal_ref.present(), reason="Terminal source not present")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_conditions_match_the_terminals_chart_read_on_growing_windows(seed):
    T = terminal_ref.terminal("smc", "studies", "chartread")
    CR, SMC = T["chartread"], T["smc"]
    assert CR.WEIGHTS == WEIGHTS
    o, h, l, c = _bars(seed)
    b = [{"t": 1_600_000_000 + 900 * i, "o": float(o[i]), "h": float(h[i]), "l": float(l[i]), "c": float(c[i]), "v": 1.0} for i in range(len(c))]
    mine = chart_read(o, h, l, c)
    seen = {k: set() for k in CONDS}
    for N in list(range(60, 420, 7)) + [420]:
        ref = CR.analyse("TEST", "15m", b[:N], smc_by_tf={"15m": SMC.analyse("TEST", "15m", b[:N])})
        assert ref["state"] == "OK"
        for side in ("SELL", "BUY"):
            rows = {r["name"]: r["status"] for r in ref["conditions"][side]["conditions"]}
            for k in CONDS:
                assert NAMES[rows[k]] == int(mine["status"][side][k][N - 1]), (seed, N, side, k, rows[k])
                seen[k].add(rows[k])
            assert ref["conditions"][side]["weight"] == int(mine["sell" if side == "SELL" else "buy"][N - 1])
    for k in CONDS:
        assert "CONFIRMED" in seen[k]                      # the comparison is not vacuous


def test_the_reading_rule_is_the_declared_one():
    from p1.chartread_study import reading
    weak = {"n": 500, "excess": [0.01, -0.01, 0.03]}
    assert reading({"n": 300, "excess": [0.05, 0.01, 0.09]}, weak) == "SAYS SOMETHING"
    assert reading({"n": 99, "excess": [0.05, 0.01, 0.09]}, weak) == "NO INFORMATION FOUND"            # under 100: not enough to say so
    assert reading({"n": 300, "excess": [0.005, 0.001, 0.009]}, weak) == "NO INFORMATION FOUND"        # not above the weak bucket
    assert reading({"n": 300, "excess": [0.05, -0.01, 0.09]}, weak) == "NO INFORMATION FOUND"
    assert reading({"n": 300, "excess": [-0.05, -0.09, -0.01]}, weak) == "SAYS THE OPPOSITE"
    assert reading({"n": 19, "excess": [0.5, 0.1, 0.9]}, weak) == "CANNOT SEPARATE"
