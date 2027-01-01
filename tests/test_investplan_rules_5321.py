"""5.321 — the Investment Plan's rules block: one place for every limit, hashed onto every saved plan."""
import copy


def test_the_hash_is_stable_and_moves_with_any_value():
    from investplan import rules

    assert rules.rules_hash(rules.RULES) == rules.RULES_HASH and len(rules.RULES_HASH) == 12
    changed = copy.deepcopy(rules.RULES)
    changed["min_days_good"] += 1
    assert rules.rules_hash(changed) != rules.RULES_HASH


def test_the_limits_the_design_fixed():
    from investplan.rules import RULES

    assert RULES["min_days_good"] == 1095 and RULES["min_days_thin"] == 365
    assert RULES["crypto_max_age_h"] == 48 and RULES["mt5_max_age_h"] == 100 and RULES["stock_max_sessions_behind"] == 1
    assert RULES["jump_down"] == -0.45 and RULES["jump_up"] == 0.80 and RULES["jump_markets"] == ["STOCK", "MT5"]
    assert RULES["liq_floor"] == {"CRYPTO": 50_000_000, "STOCK": 20_000_000} and RULES["liq_good_mult"] == 10
    assert RULES["dd_buckets"] == [-0.10, -0.25, -0.50] and RULES["sma_days"] == 200
    assert RULES["cost_pct"] == {"CRYPTO": 0.25, "STOCK": 0.10, "MT5": None}
    assert RULES["stock_history_cap"] == "2026-12-04" and RULES["stock_after_23x5_witnessed"] is False


def test_the_evidence_label_follows_the_evidence_law():
    from investplan.rules import label

    assert label(0) == "LUCK" and label(19) == "LUCK" and label(20) == "EARLY" and label(99) == "EARLY" and label(100) == "JUDGEABLE"


def test_a_holding_time_is_a_preset_or_5_to_730_days():
    from investplan.rules import hold_days

    assert hold_days("1w", "") == 7 and hold_days("1m", "") == 30 and hold_days("3m", "") == 90
    assert hold_days("6m", "") == 180 and hold_days("1y", "") == 365
    assert hold_days("custom", "45") == 45 and hold_days("custom", "5") == 5 and hold_days("custom", "730") == 730
    assert hold_days("custom", "4") is None and hold_days("custom", "731") is None
    assert hold_days("custom", "abc") is None and hold_days("custom", "") is None and hold_days("nonsense", "30") is None


def test_a_bar_cannot_be_changed_after_it_is_made():
    import dataclasses
    from datetime import date, datetime, timezone

    import pytest

    from investplan.rules import Bar

    b = Bar(date(2026, 1, 1), datetime(2026, 1, 2, tzinfo=timezone.utc), 1.0, 2.0, 0.5, 1.5, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        b.close = 9.0
