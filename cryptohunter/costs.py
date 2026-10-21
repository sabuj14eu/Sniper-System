"""Transaction-cost ESTIMATES, in basis points of the entry price, and the
reward-to-risk AFTER them. Nothing here assumes a zero fee or a zero
slippage: a missing fee configuration is UNKNOWN and gate E fails on it.

Fee assumption: the configured maker/taker bps (initial value: Binance's
published standard rate, 10 bps each; the user's actual tier and any BNB
discount are UNKNOWN and so is written on every card). Spread: the LIVE
book ticker at scan time (UNKNOWN when no book). Slippage: a configured
bps floor plus a walk of the visible book for the hypothetical notional.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CostEstimate:
    status: str                          # OK | UNKNOWN
    reason: str = ""
    entry_fee_bps: float | None = None
    exit_fee_bps: float | None = None
    spread_bps: float | None = None
    slippage_bps: float | None = None
    book_slippage_bps: float | None = None
    total_bps: float | None = None
    risk_bps: float | None = None
    reward_tp1_bps: float | None = None
    reward_tp2_bps: float | None = None
    cost_r: float | None = None
    rr_net: float | None = None
    rr_net_tp1: float | None = None
    position: dict = field(default_factory=dict)
    fee_label: str = ""
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def walk_book(levels: list, notional_quote: float, side: str) -> float | None:
    """Average fill price for `notional_quote` taken against the visible `levels` [(price, qty)] on `side`
    (asks for a BUY). None when the visible book cannot absorb the notional."""
    if not levels or notional_quote <= 0:
        return None
    remaining = notional_quote
    base = 0.0
    for price, qty in levels:
        take_q = min(qty * price, remaining)
        base += take_q / price
        remaining -= take_q
        if remaining <= 1e-9:
            break
    if remaining > 1e-9:
        return None
    return notional_quote / base if base else None


def estimate(direction: str, order_type: str, entry: float, sl: float, tp1: float, tp2: float, spread_bps: float | None,
             depth, risk_budget_quote: float | None, ccfg: dict) -> CostEstimate:
    maker = ccfg.get("maker_fee_bps")
    taker = ccfg.get("taker_fee_bps")
    slip = ccfg.get("slippage_bps")
    if maker is None or taker is None or slip is None:
        return CostEstimate("UNKNOWN", "fee or slippage assumption missing from config — never assumed zero")
    maker, taker, slip = float(maker), float(taker), float(slip)
    notes = []
    entry_fee = maker if order_type == "LIMIT" else taker
    exit_fee = taker                               # stops and targets are taken as market exits (conservative)
    if spread_bps is None:
        return CostEstimate("UNKNOWN", "spread UNKNOWN — no live book ticker at scan time", entry_fee_bps=entry_fee,
                            exit_fee_bps=exit_fee, slippage_bps=slip, fee_label=ccfg.get("fee_label", ""))
    # a LIMIT entry pays no spread on the way in; the exit crosses the spread; a STOP entry crosses it twice
    spread_cost = spread_bps if order_type == "LIMIT" else 2 * spread_bps
    risk_bps = abs(entry - sl) / entry * 1e4
    rew1 = abs(tp1 - entry) / entry * 1e4
    rew2 = abs(tp2 - entry) / entry * 1e4
    position = {"risk_budget_quote": risk_budget_quote, "label": "HYPOTHETICAL — research size from the configured risk budget; no account is read"}
    book_slip = None
    if risk_budget_quote and risk_bps > 0:
        notional = risk_budget_quote / (risk_bps / 1e4)
        position.update({"notional_quote": round(notional, 2), "base_qty": round(notional / entry, 8)})
        if depth is not None:
            levels = depth.asks if direction == "BUY" else depth.bids
            avg = walk_book(levels, notional, direction)
            if avg is None:
                notes.append("visible book cannot absorb the hypothetical notional — slippage UNKNOWN beyond the floor")
                book_slip = None
            else:
                best = levels[0][0]
                book_slip = round(abs(avg - best) / best * 1e4, 3)
    slippage = slip + (book_slip or 0.0)
    total = entry_fee + exit_fee + spread_cost + slippage
    cost_r = total / risk_bps if risk_bps else None
    rr_net = (rew2 - total) / (risk_bps + total) if risk_bps else None
    rr_net1 = (rew1 - total) / (risk_bps + total) if risk_bps else None
    return CostEstimate("OK", "", entry_fee, exit_fee, spread_bps, slippage, book_slip, round(total, 3), round(risk_bps, 3),
                        round(rew1, 3), round(rew2, 3), round(cost_r, 4) if cost_r is not None else None,
                        round(rr_net, 3) if rr_net is not None else None, round(rr_net1, 3) if rr_net1 is not None else None,
                        position, ccfg.get("fee_label", ""), notes)
