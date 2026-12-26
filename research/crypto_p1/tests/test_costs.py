import pytest

from p1.costs import cost_bps, cost_r


def test_costs_hand_computed(cfg):
    assert (cfg["maker_fee_bps"], cfg["taker_fee_bps"], cfg["slippage_bps_round_trip"]) == (10, 10, 5)
    assert cfg["spread_bps"] == {"BTCUSDT": 1, "ETHUSDT": 1, "SOLUSDT": 2}
    # LIMIT in (maker 10, no spread) + target out (maker 10, no spread) + slippage 5
    assert cost_bps("LIMIT", "TP2", "BTCUSDT", cfg) == 25
    # LIMIT in + stop out (taker 10, spread 1) + 5
    assert cost_bps("LIMIT", "SL", "BTCUSDT", cfg) == 26
    # STOP in (taker 10, spread 2) + stop out (taker 10, spread 2) + 5 on SOL
    assert cost_bps("STOP", "SL", "SOLUSDT", cfg) == 29
    # MARKET in (taker, spread) + target out (maker) on ETH; expiry exit is a market exit
    assert cost_bps("MARKET", "TP2", "ETHUSDT", cfg) == 26
    assert cost_bps("MARKET", "EXPIRED_MTM", "ETHUSDT", cfg) == 27
    assert cost_bps("STOP", "SL", "SOLUSDT", cfg, 2) == 58           # the double-cost run


def test_cost_in_r_and_net_r():
    # 25 bps of an entry at 100 with a stop 1.00 away = 0.25 / 1 = 0.25 R
    assert cost_r(25, 100.0, 99.0) == pytest.approx(0.25)
    # the same cost against a stop 0.20 away is 1.25 R: a +1R gross trade nets -0.25 R
    assert 1.0 - cost_r(25, 100.0, 99.8) == pytest.approx(-0.25)
    assert cost_r(26, 50.0, 55.0) == pytest.approx(0.0026 * 50 / 5)   # short: stop above


def test_fee_configuration_is_never_assumed_zero(cfg):
    for k in ("maker_fee_bps", "taker_fee_bps", "slippage_bps_round_trip"):
        c = dict(cfg)
        c.pop(k)
        with pytest.raises(ValueError):
            cost_bps("LIMIT", "SL", "BTCUSDT", c)
    with pytest.raises(ValueError):
        cost_bps("LIMIT", "SL", "DOGEUSDT", cfg)                      # no spread assumption for this pair
    with pytest.raises(ValueError):
        cost_r(25, 100.0, 100.0)
