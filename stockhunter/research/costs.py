"""The four cost passes (design §5). Spread by price tier is the production ESTIMATE table (no quotes on
the free plan); slippage and commission are per leg, both legs charged."""
from __future__ import annotations

from stockhunter.gates import spread_bps_estimate


def cost_per_share(price: float, cost_pass: dict, spread_table: dict) -> float:
    spread = spread_bps_estimate(price, spread_table) or 0.0
    slip = float(cost_pass.get("slippage_bps", 5))
    comm = float(cost_pass.get("commission_per_share", 0.0))
    return price * (spread + 2 * slip) / 1e4 + 2 * comm


def cost_r(price: float, r_value: float | None, cost_pass: dict, spread_table: dict) -> float | None:
    if not r_value or r_value <= 0 or not price:
        return None
    return round(cost_per_share(price, cost_pass, spread_table) / r_value, 4)


def pass_by_name(reg: dict, name: str) -> dict:
    for p in (reg.get("costs") or {}).get("passes") or []:
        if p.get("name") == name:
            return p
    raise KeyError(f"cost pass {name!r} is not in the registry")
