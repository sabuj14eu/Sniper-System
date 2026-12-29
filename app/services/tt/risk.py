"""THE RISK ENGINE of the Trading Terminal (v5.306) — one pure function, `judge`.

Every order intent passes here BEFORE it can become a command for the bridge: a manual click and an automated
proposal alike. It reads a picture of the account (`Ctx`) and answers ACCEPT or REFUSE with every reason, plus the
numbers a person is shown before he presses the button (`calc`).

FOUR RULES THAT SHAPE THE CODE
1. NOT KNOWN REFUSES. A limit that cannot be checked — no equity, no quote age, no contract rule, no deal history —
   is a failed check, never a passed one (CLAUDE.md, Freshness Law; audit V18-01: an unreadable stop file read CLEAR).
2. NOTHING HERE BLOCKS A WAY OUT. Closing a position, cancelling a pending order and changing a stop are judged only
   for whether they are possible. The emergency stop, the daily-loss limit and every count limit apply to NEW
   exposure alone (audit V18-06: a kill switch that also blocked closes).
3. THE VOLUME IS NEVER RAISED. Sizing by risk rounds DOWN to the broker's step; when that falls under the broker's
   minimum the order is refused with the arithmetic, never placed at the minimum.
4. NO REAL ACCOUNT. `mode` is the broker's own word. Anything but DEMO refuses every kind in this version, and the
   bridge refuses it again on its own reading.

No database, no clock, no network in this module: the caller builds `Ctx`, so every test is a table.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

RULE = "tt-risk-v1"

PENDING_TYPES = ("BUY_LIMIT", "SELL_LIMIT", "BUY_STOP", "SELL_STOP", "BUY_STOP_LIMIT", "SELL_STOP_LIMIT")
KINDS = ("open", "pending", "modify", "close", "cancel", "modify_order")
NEW_EXPOSURE = ("open", "pending")

# The settings a user owns (per account). Changing one is audited with his name.
DEFAULTS: dict = {
    "risk_pct_default": 0.5,      # what "size by risk" starts at
    "max_risk_pct": 1.0,          # no single order may risk more of equity than this
    "require_sl": True,           # an order without a stop has no measurable risk
    "max_daily_loss_pct": 2.0,    # closed + floating, of the balance the day started with
    "max_open_positions": 5,      # open positions + resting pending orders
    "max_trades_per_day": 10,
    "max_margin_pct": 30.0,       # margin in use after the order, of equity ("total exposure")
    "max_spread_pct": 0.10,       # spread as a share of price
    "max_spread_points": {},      # per symbol, in points; a symbol named here uses this instead of the share
    "max_deviation_points": 20,   # slippage allowance sent to the broker
    "max_quote_age_s": 30,        # the bridge's stopwatch since the quote last moved
    "duplicate_window_s": 5,      # the same order twice within this is refused
}
# (lowest, highest) a setting may be given. Outside it the change is refused, not clipped.
BOUNDS: dict = {
    "risk_pct_default": (0.01, 5.0), "max_risk_pct": (0.01, 5.0), "max_daily_loss_pct": (0.1, 20.0),
    "max_open_positions": (1, 100), "max_trades_per_day": (1, 500), "max_margin_pct": (1.0, 100.0),
    "max_spread_pct": (0.001, 5.0), "max_deviation_points": (0, 1000), "max_quote_age_s": (1, 300),
    "duplicate_window_s": (0, 60),
}
_INT_KEYS = ("max_open_positions", "max_trades_per_day", "max_deviation_points", "max_quote_age_s", "duplicate_window_s")

STATE_MAX_AGE_S = 15.0       # account / positions / quotes as RECEIVED by the platform
LINK_LIVE_S = 10.0


def settings(stored: dict | None) -> dict:
    """The account's settings over the defaults. A stored value of the wrong kind falls back to the default."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    for k, v in (stored or {}).items():
        if k not in DEFAULTS:
            continue
        if k == "max_spread_points":
            if isinstance(v, dict):
                out[k] = {str(s)[:32]: float(n) for s, n in v.items() if _num(n) is not None and float(n) > 0}
        elif k == "require_sl":
            out[k] = bool(v)
        elif _num(v) is not None:
            out[k] = int(v) if k in _INT_KEYS else float(v)
    return out


def validate_settings(new: dict) -> tuple[dict | None, str]:
    """(clean settings, "") or (None, why). Unknown keys are refused: a typo must not look like a saved limit."""
    clean: dict = {}
    for k, v in (new or {}).items():
        if k not in DEFAULTS:
            return None, f"'{k}' is not a risk setting"
        if k == "require_sl":
            if not isinstance(v, bool):
                return None, "require_sl is yes or no"
            clean[k] = v
        elif k == "max_spread_points":
            if not isinstance(v, dict):
                return None, "max_spread_points is a list of symbol: points"
            pts = {}
            for s, n in v.items():
                if _num(n) is None or not (0 < float(n) <= 100000):
                    return None, f"spread limit for {s} must be a number of points above 0"
                pts[str(s)[:32]] = float(n)
            clean[k] = pts
        else:
            n = _num(v)
            lo, hi = BOUNDS[k]
            if n is None or not (lo <= n <= hi):
                return None, f"{k} must be between {lo} and {hi}"
            clean[k] = int(n) if k in _INT_KEYS else float(n)
    merged = settings(clean)
    if merged["risk_pct_default"] > merged["max_risk_pct"]:
        return None, "the default risk cannot be above the maximum risk per order"
    return clean, ""


@dataclass
class Ctx:
    """The picture an order is judged against. `None` anywhere means NOT KNOWN."""
    execution: bool = False                    # the module's order-sending flag
    link: str = "NEVER"                        # LIVE | STALE | OFFLINE | DISCONNECTED | NEVER
    mode: str = "NOT KNOWN"                    # the broker's word: DEMO | REAL | CONTEST | NOT KNOWN
    emergency_stop: bool = False
    algo_on: bool = False
    needs_reconcile: bool = True
    info: dict | None = None                   # balance, equity, margin, margin_free, currency
    info_age_s: float | None = None
    positions: list | None = None
    positions_age_s: float | None = None
    orders: list | None = None
    quotes: dict = field(default_factory=dict)
    quotes_age_s: float | None = None
    symbols: dict = field(default_factory=dict)
    day_closed_pnl: float | None = None        # None = the broker's history has not arrived
    day_trades: int | None = None
    pending_opens: int = 0                     # open/pending commands accepted here and not settled yet
    recent: list = field(default_factory=list)  # [{kind, symbol, side, order_type, volume, price, age_s}] not refused
    busy_tickets: dict = field(default_factory=dict)   # ticket -> kind of a command for it that is still on its way
    settings: dict = field(default_factory=dict)
    source: str = "manual"                     # manual | strategy
    strategy: dict | None = None               # the strategy row's permissions, for source == "strategy"


@dataclass
class Verdict:
    verdict: str
    reasons: list
    calc: dict
    order: dict            # the order as it will be queued (volume decided, deviation set)

    @property
    def ok(self) -> bool:
        return self.verdict == "ACCEPT"


def _num(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _pos(v) -> float | None:
    f = _num(v)
    return f if f is not None and f > 0 else None


def _fmt(v: float | None, digits: int = 2) -> str:
    return "—" if v is None else f"{v:.{digits}f}"


def floor_to_step(volume: float, step: float) -> float:
    """`volume` rounded DOWN to a multiple of `step` (0.1 + 0.2 is not 0.3 in a computer: the small lift absorbs it)."""
    n = math.floor(volume / step + 1e-9)
    return round(n * step, 8)


def on_step(volume: float, step: float) -> bool:
    return abs(volume / step - round(volume / step)) < 1e-6


def side_of(order: dict) -> str:
    ot = str(order.get("order_type") or "")
    if ot.startswith("BUY"):
        return "BUY"
    if ot.startswith("SELL"):
        return "SELL"
    return str(order.get("side") or "").upper()


class _R:
    def __init__(self):
        self.items: list = []

    def block(self, code: str, text: str):
        self.items.append({"code": code, "text": text, "blocks": True})

    def warn(self, code: str, text: str):
        self.items.append({"code": code, "text": text, "blocks": False})

    @property
    def blocked(self) -> bool:
        return any(i["blocks"] for i in self.items)


def _gate_common(ctx: Ctx, r: _R) -> None:
    """What must hold for ANY command to be worth sending."""
    if not ctx.execution:
        r.block("EXECUTION_OFF", "Order sending is switched off on this server.")
    if ctx.mode != "DEMO":
        if ctx.mode == "NOT KNOWN":
            r.block("MODE_NOT_KNOWN", "The broker has not said whether this account is demo or real. Nothing is sent until it has.")
        else:
            r.block("LIVE_NOT_BUILT", f"The broker says this account is {ctx.mode}. Orders on a real account are not built in this version.")
    if ctx.link != "LIVE":
        r.block("LINK_NOT_LIVE", f"The link to the broker is {ctx.link}: the order could not be delivered now, and it is never delivered late.")


def judge(order: dict, ctx: Ctx) -> Verdict:
    """ACCEPT or REFUSE `order` against `ctx`. Pure: the same inputs give the same answer."""
    r = _R()
    s = settings(ctx.settings)
    o = dict(order)
    kind = str(o.get("kind") or "")
    symbol = str(o.get("symbol") or "")
    calc: dict = {k: None for k in ("entry", "volume", "sl_distance", "loss_per_lot", "risk_money", "risk_pct", "reward_money", "rr", "margin",
                                    "margin_pct_after", "spread_points", "spread_pct", "quote_age_s", "volume_for_risk", "currency")}
    calc["currency"] = (ctx.info or {}).get("currency")
    if kind not in KINDS:
        r.block("BAD_KIND", "This is not an order kind the terminal knows.")
        return Verdict("REFUSE", r.items, calc, o)

    _gate_common(ctx, r)
    if kind in ("close", "cancel", "modify", "modify_order"):
        _judge_existing(o, ctx, s, r, calc)
    else:
        _judge_new(o, ctx, s, r, calc)
    if kind in NEW_EXPOSURE or kind == "modify_order":
        dev = _num(o.get("deviation"))
        if dev is not None and dev > s["max_deviation_points"]:
            r.block("DEVIATION", f"Allowed slippage {dev:.0f} points is above your limit of {s['max_deviation_points']}.")
        o["deviation"] = int(dev if dev is not None and dev >= 0 else s["max_deviation_points"])
    return Verdict("REFUSE" if r.blocked else "ACCEPT", r.items, calc, o)


# ── a way out, or a change to something that exists ─────────────────────────────────────────────────────────────

def _find(rows: list | None, ticket) -> dict | None:
    t = _num(ticket)
    if rows is None or t is None:
        return None
    for row in rows:
        if _num(row.get("ticket")) == t:
            return row
    return None


def _judge_existing(o: dict, ctx: Ctx, s: dict, r: _R, calc: dict) -> None:
    kind = o["kind"]
    if _num(o.get("ticket")) is None:
        r.block("NO_TICKET", "No ticket was given.")
        return
    busy = ctx.busy_tickets.get(int(float(o["ticket"])))
    if busy:
        # A second close while the first is on its way would, on a partial close, take the volume off twice.
        r.block("TICKET_BUSY", f"A '{busy}' for ticket {int(float(o['ticket']))} is already on its way. Wait for the broker's answer.")
        return
    if kind in ("close", "modify"):
        if ctx.positions is None:
            r.block("POSITIONS_NOT_KNOWN", "The open positions are not known right now.")
            return
        p = _find(ctx.positions, o["ticket"])
        if p is None:
            r.block("NO_SUCH_POSITION", f"Position {int(float(o['ticket']))} is not among the open positions the broker reported.")
            return
        o["symbol"] = p.get("symbol") or o.get("symbol") or ""
        spec = ctx.symbols.get(o["symbol"]) or {}
        if kind == "close":
            have = _pos(p.get("volume"))
            vol = _num(o.get("volume"))
            if vol is None:
                o["volume"] = None            # all of it: the bridge reads the volume at the broker
                calc["volume"] = have
                return
            step, vmin = _pos(spec.get("volume_step")), _pos(spec.get("volume_min"))
            if have is None or step is None or vmin is None:
                r.block("RULES_NOT_KNOWN", "The broker's volume rules for this symbol are not known, so a partial close cannot be checked. Close the whole position instead.")
                return
            if vol <= 0 or vol > have + 1e-9:
                r.block("VOLUME", f"Volume {vol:g} is not between the step and the position's {have:g}.")
            elif not on_step(vol, step) or vol < vmin - 1e-9:
                r.block("VOLUME_STEP", f"Volume {vol:g} does not fit the broker's minimum {vmin:g} and step {step:g}.")
            elif 1e-9 < have - vol < vmin - 1e-9:
                r.block("REMAINDER", f"Closing {vol:g} of {have:g} would leave {have - vol:g}, under the broker's minimum {vmin:g}.")
            if abs(vol - have) < 1e-9:
                o["volume"] = None
            calc["volume"] = vol
            return
        # modify: SL / TP of a position
        _check_stops(str(p.get("type") or ""), _num(p.get("price_current")), _num(p.get("price_current")), o, spec, r, market=True)
        po, vol, new_sl = _num(p.get("price_open")), _pos(p.get("volume")), _pos(o.get("sl"))
        lpl = _loss_per_unit(spec)
        calc["entry"], calc["volume"] = po, vol
        if new_sl is not None and po is not None and vol is not None and lpl is not None:
            losing = (po - new_sl) if str(p.get("type")) == "BUY" else (new_sl - po)
            calc["sl_distance"] = round(abs(po - new_sl), 10)
            calc["risk_money"] = round(max(losing, 0.0) * lpl * vol, 2)
            eq = _pos((ctx.info or {}).get("equity"))
            calc["risk_pct"] = round(calc["risk_money"] / eq * 100, 3) if eq else None
            old_sl = _pos(p.get("sl"))
            if old_sl is not None:
                old_losing = (po - old_sl) if str(p.get("type")) == "BUY" else (old_sl - po)
                if losing > old_losing + 1e-12:
                    r.warn("RISK_WIDENED", f"This moves the stop further from the entry: the loss at the stop grows from "
                                           f"{_fmt(max(old_losing, 0.0) * lpl * vol)} to {_fmt(calc['risk_money'])} {calc['currency'] or ''}.".rstrip())
        elif new_sl is None and _pos(p.get("sl")) is not None:
            r.warn("STOP_REMOVED", "This removes the stop loss: the position's loss is then not limited by an order at the broker.")
        return
    # cancel / modify_order: a pending order
    if ctx.orders is None:
        r.block("ORDERS_NOT_KNOWN", "The pending orders are not known right now.")
        return
    od = _find(ctx.orders, o["ticket"])
    if od is None:
        r.block("NO_SUCH_ORDER", f"Order {int(float(o['ticket']))} is not among the pending orders the broker reported.")
        return
    o["symbol"] = od.get("symbol") or o.get("symbol") or ""
    if kind == "cancel":
        return
    if ctx.emergency_stop:
        r.block("EMERGENCY_STOP", "The emergency stop is on: a pending order can be cancelled, not moved.")
    o["order_type"] = od.get("type") or ""
    o["volume"] = _num(od.get("volume_current"))
    _judge_prices(o, ctx, s, r, calc, market=False)


# ── new exposure ────────────────────────────────────────────────────────────────────────────────────────────────

def _loss_per_unit(spec: dict) -> float | None:
    """Money lost per 1.0 of price, per lot: tick value over tick size. The broker's own `tick_value_loss` when it
    gives one (it differs from the profit side on cross-currency symbols)."""
    ts = _pos(spec.get("tick_size"))
    tv = _pos(spec.get("tick_value_loss")) or _pos(spec.get("tick_value"))
    return tv / ts if ts and tv else None


def _gain_per_unit(spec: dict) -> float | None:
    ts = _pos(spec.get("tick_size"))
    tv = _pos(spec.get("tick_value_profit")) or _pos(spec.get("tick_value"))
    return tv / ts if ts and tv else None


def _check_stops(side: str, bid: float | None, ask: float | None, o: dict, spec: dict, r: _R, market: bool, entry: float | None = None) -> None:
    """SL and TP on the right side of the reference price and no nearer than the broker's stops level."""
    sl, tp = _num(o.get("sl")), _num(o.get("tp"))
    for name, v in (("stop loss", sl), ("take profit", tp)):
        if v is not None and v <= 0:
            r.block("BAD_PRICE", f"The {name} must be a price above 0, or empty.")
            return
    point, level = _pos(spec.get("point")), _num(spec.get("stops_level")) or 0.0
    gap = level * point if point else 0.0
    if market:
        ref_sl = bid if side == "BUY" else ask        # a BUY is closed at the bid
        ref_tp = ref_sl
    else:
        ref_sl = ref_tp = entry
    if ref_sl is None:
        if sl is not None or tp is not None:
            r.block("PRICE_NOT_KNOWN", "The current price is not known, so the stop and the target cannot be checked.")
        return
    if side == "BUY":
        if sl is not None and sl >= ref_sl - gap + 1e-12:
            r.block("SL_SIDE", f"For a BUY the stop loss must be below {_fmt(ref_sl - gap, 5)}" + (f" (the broker keeps stops {level:.0f} points away)." if gap else "."))
        if tp is not None and tp <= ref_tp + gap - 1e-12:
            r.block("TP_SIDE", f"For a BUY the take profit must be above {_fmt(ref_tp + gap, 5)}" + (f" (the broker keeps stops {level:.0f} points away)." if gap else "."))
    elif side == "SELL":
        if sl is not None and sl <= ref_sl + gap - 1e-12:
            r.block("SL_SIDE", f"For a SELL the stop loss must be above {_fmt(ref_sl + gap, 5)}" + (f" (the broker keeps stops {level:.0f} points away)." if gap else "."))
        if tp is not None and tp >= ref_tp - gap + 1e-12:
            r.block("TP_SIDE", f"For a SELL the take profit must be below {_fmt(ref_tp - gap, 5)}" + (f" (the broker keeps stops {level:.0f} points away)." if gap else "."))


def _judge_prices(o: dict, ctx: Ctx, s: dict, r: _R, calc: dict, market: bool) -> tuple[float | None, dict, dict]:
    """Quote, contract rules, entry and stops for an order on `o['symbol']`. Returns (entry, spec, quote)."""
    symbol = str(o.get("symbol") or "")
    side = side_of(o)
    spec = ctx.symbols.get(symbol) or {}
    q = ctx.quotes.get(symbol) or {}
    if not symbol:
        r.block("NO_SYMBOL", "No symbol was given.")
        return None, spec, q
    if side not in ("BUY", "SELL"):
        r.block("NO_SIDE", "BUY or SELL was not given.")
        return None, spec, q
    if not spec:
        r.block("RULES_NOT_KNOWN", f"The broker's contract rules for {symbol} have not arrived. Add it to Market Watch and wait a moment.")
        return None, spec, q
    tm = _num(spec.get("trade_mode"))
    if tm is not None:
        if tm == 0:
            r.block("SYMBOL_DISABLED", f"The broker has trading in {symbol} disabled.")
        elif tm == 3 and o["kind"] in NEW_EXPOSURE:
            r.block("SYMBOL_CLOSE_ONLY", f"The broker allows only closing in {symbol}.")
        elif tm == 1 and side == "SELL" and o["kind"] in NEW_EXPOSURE:
            r.block("SYMBOL_LONG_ONLY", f"The broker allows only BUY in {symbol}.")
        elif tm == 2 and side == "BUY" and o["kind"] in NEW_EXPOSURE:
            r.block("SYMBOL_SHORT_ONLY", f"The broker allows only SELL in {symbol}.")
    bid, ask = _pos(q.get("bid")), _pos(q.get("ask"))
    age = _num(q.get("age_s"))
    calc["quote_age_s"] = age
    if bid is None or ask is None:
        r.block("NO_QUOTE", f"There is no price for {symbol} from the broker.")
        return None, spec, q
    if ctx.quotes_age_s is None or ctx.quotes_age_s > STATE_MAX_AGE_S:
        r.block("QUOTES_OLD", "The prices on this server are older than 15 seconds.")
    if age is None:
        r.block("QUOTE_AGE_NOT_KNOWN", f"The price of {symbol} has not moved since the terminal connected, so its age is not known. Wait for one tick.")
    elif age > s["max_quote_age_s"]:
        r.block("STALE_PRICE", f"The price of {symbol} last moved {age:.0f} s ago (your limit is {s['max_quote_age_s']} s). The market may be closed.")
    point = _pos(spec.get("point"))
    if point:
        calc["spread_points"] = round((ask - bid) / point, 1)
    mid = (ask + bid) / 2
    calc["spread_pct"] = round((ask - bid) / mid * 100, 4)
    lim_pts = _pos((s.get("max_spread_points") or {}).get(symbol))
    too_wide = None
    if lim_pts is not None:
        if calc["spread_points"] is None:
            too_wide = f"The spread of {symbol} cannot be measured in points (no point size from the broker)."
        elif calc["spread_points"] > lim_pts:
            too_wide = f"The spread of {symbol} is {calc['spread_points']:.1f} points; your limit for it is {lim_pts:g}."
    elif calc["spread_pct"] > s["max_spread_pct"]:
        too_wide = f"The spread of {symbol} is {calc['spread_pct']:.3f} % of the price; your limit is {s['max_spread_pct']:g} %."
    if too_wide:
        if market:
            r.block("SPREAD", too_wide)
        else:
            r.warn("SPREAD", too_wide + " (A pending order is not filled now, so this is a warning.)")

    ot = str(o.get("order_type") or "")
    price, stoplimit = _pos(o.get("price")), _pos(o.get("stoplimit"))
    entry: float | None
    if market:
        entry = ask if side == "BUY" else bid
        _check_stops(side, bid, ask, o, spec, r, market=True)
    else:
        if ot not in PENDING_TYPES:
            r.block("BAD_TYPE", "This is not a pending order type.")
            return None, spec, q
        if price is None:
            r.block("NO_PRICE", "A pending order needs its price.")
            return None, spec, q
        level = (_num(spec.get("stops_level")) or 0.0) * (point or 0.0)
        entry = price
        if ot == "BUY_LIMIT" and price >= ask - level + 1e-12:
            r.block("PRICE_SIDE", f"A BUY LIMIT sits below the market: its price must be under {_fmt(ask - level, 5)}.")
        elif ot == "SELL_LIMIT" and price <= bid + level - 1e-12:
            r.block("PRICE_SIDE", f"A SELL LIMIT sits above the market: its price must be over {_fmt(bid + level, 5)}.")
        elif ot == "BUY_STOP" and price <= ask + level - 1e-12:
            r.block("PRICE_SIDE", f"A BUY STOP sits above the market: its price must be over {_fmt(ask + level, 5)}.")
        elif ot == "SELL_STOP" and price >= bid - level + 1e-12:
            r.block("PRICE_SIDE", f"A SELL STOP sits below the market: its price must be under {_fmt(bid - level, 5)}.")
        elif ot in ("BUY_STOP_LIMIT", "SELL_STOP_LIMIT"):
            if stoplimit is None:
                r.block("NO_STOPLIMIT", "A stop-limit order needs two prices: the trigger and the limit.")
                return None, spec, q
            entry = stoplimit
            if ot == "BUY_STOP_LIMIT":
                if price <= ask + level - 1e-12:
                    r.block("PRICE_SIDE", f"A BUY STOP LIMIT triggers above the market: the trigger must be over {_fmt(ask + level, 5)}.")
                if stoplimit >= price - level + 1e-12:
                    r.block("STOPLIMIT_SIDE", "For a BUY STOP LIMIT the limit price must be below the trigger.")
            else:
                if price >= bid - level + 1e-12:
                    r.block("PRICE_SIDE", f"A SELL STOP LIMIT triggers below the market: the trigger must be under {_fmt(bid - level, 5)}.")
                if stoplimit <= price + level - 1e-12:
                    r.block("STOPLIMIT_SIDE", "For a SELL STOP LIMIT the limit price must be above the trigger.")
        _check_stops(side, bid, ask, o, spec, r, market=False, entry=entry)
        exp = _num(o.get("expire_minutes"))
        if exp is not None and not (1 <= exp <= 60 * 24 * 90):
            r.block("EXPIRY", "The expiry must be between 1 minute and 90 days, or empty for good-till-cancelled.")
    calc["entry"] = entry
    return entry, spec, q


def _judge_new(o: dict, ctx: Ctx, s: dict, r: _R, calc: dict) -> None:
    kind = o["kind"]
    market = kind == "open"
    if market:
        o["order_type"] = "MARKET"
    side = side_of(o)
    o["side"] = side
    symbol = str(o.get("symbol") or "")

    if ctx.emergency_stop:
        r.block("EMERGENCY_STOP", "The emergency stop is on: no new order can be placed. Closing, cancelling and changing stops still work.")
    if ctx.source == "strategy":
        _judge_strategy(o, ctx, r)

    entry, spec, q = _judge_prices(o, ctx, s, r, calc, market)

    # the account's own numbers
    info = ctx.info or {}
    equity, balance = _pos(info.get("equity")), _pos(info.get("balance"))
    if equity is None or ctx.info_age_s is None or ctx.info_age_s > STATE_MAX_AGE_S:
        r.block("EQUITY_NOT_KNOWN", "The account's equity is not known or is older than 15 seconds, so no risk can be measured.")
        equity = None

    # volume: given, or sized from the stop
    sl = _pos(o.get("sl"))
    tp = _pos(o.get("tp"))
    vol = _num(o.get("volume"))
    risk_pct_in = _num(o.get("risk_pct"))
    lpl = _loss_per_unit(spec) if spec else None
    dist = abs(entry - sl) if (entry is not None and sl is not None) else None
    calc["sl_distance"] = round(dist, 10) if dist is not None else None
    loss_per_lot = dist * lpl if (dist is not None and lpl is not None) else None
    calc["loss_per_lot"] = round(loss_per_lot, 2) if loss_per_lot is not None else None
    step, vmin, vmax = _pos(spec.get("volume_step")), _pos(spec.get("volume_min")), _pos(spec.get("volume_max"))
    if spec and (step is None or vmin is None or vmax is None):
        r.block("RULES_NOT_KNOWN", f"The broker's volume rules for {symbol} are not known.")

    want_pct = risk_pct_in if risk_pct_in is not None else s["risk_pct_default"]
    if equity is not None and loss_per_lot and step:
        calc["volume_for_risk"] = floor_to_step(equity * want_pct / 100.0 / loss_per_lot, step)
    if vol is None:
        if risk_pct_in is None:
            r.block("NO_VOLUME", "Give a volume, or a risk % to size from.")
        elif risk_pct_in <= 0:
            r.block("BAD_RISK", "The risk % must be above 0.")
        elif sl is None:
            r.block("NO_SL_FOR_SIZING", "Sizing by risk needs a stop loss: the volume is the risk divided by the distance to the stop.")
        elif calc["volume_for_risk"] is None:
            r.block("RISK_NOT_KNOWN", "The volume for this risk cannot be computed: the broker's tick value, or the equity, is not known.")
        else:
            vol = calc["volume_for_risk"]
            if vmin is not None and vol < vmin - 1e-9:
                at_min = (vmin * loss_per_lot / equity * 100) if (loss_per_lot and equity) else None
                r.block("BELOW_MIN_VOLUME", f"{risk_pct_in:g} % risk gives {vol:g} lots, under the broker's minimum {vmin:g}"
                                           + (f" (the minimum would risk {at_min:.2f} %)." if at_min is not None else ".") + " The volume is never raised to fit.")
                vol = None
            elif vmax is not None and vol > vmax:
                vol = floor_to_step(vmax, step) if step else vmax     # down, never up
                r.warn("CAPPED_AT_MAX", f"The volume was lowered to the broker's maximum {vmax:g}.")
    elif vol <= 0:
        r.block("VOLUME", "The volume must be above 0.")
        vol = None
    elif step and vmin is not None and vmax is not None:
        if vol < vmin - 1e-9 or vol > vmax + 1e-9:
            r.block("VOLUME", f"Volume {vol:g} is outside the broker's {vmin:g} to {vmax:g}.")
        elif not on_step(vol, step):
            r.block("VOLUME_STEP", f"Volume {vol:g} does not fit the broker's step {step:g}.")
    o["volume"] = vol
    o["risk_pct"] = None
    calc["volume"] = vol

    # risk of this order
    if sl is None:
        if s["require_sl"]:
            r.block("NO_SL", "An order needs a stop loss (your setting). Without one its risk cannot be measured.")
        else:
            r.warn("NO_SL", "No stop loss: the risk of this order is not measured and not limited by an order at the broker.")
    elif vol is not None:
        if loss_per_lot is None:
            r.block("RISK_NOT_KNOWN", "The broker's tick value for this symbol is not known, so the risk cannot be measured.")
        else:
            calc["risk_money"] = round(loss_per_lot * vol, 2)
            if equity is not None:
                calc["risk_pct"] = round(calc["risk_money"] / equity * 100, 3)
                cap = s["max_risk_pct"]
                if ctx.source == "strategy" and ctx.strategy and _pos(ctx.strategy.get("max_risk_pct")) is not None:
                    cap = min(cap, float(ctx.strategy["max_risk_pct"]))
                if calc["risk_pct"] > cap + 1e-9:
                    r.block("RISK_TOO_HIGH", f"This order risks {calc['risk_pct']:.2f} % of equity ({_fmt(calc['risk_money'])} {calc['currency'] or ''}); the limit is {cap:g} %.")
    if tp is not None and entry is not None and vol is not None:
        gpl = _gain_per_unit(spec)
        if gpl is not None:
            calc["reward_money"] = round(abs(tp - entry) * gpl * vol, 2)
        if dist:
            calc["rr"] = round(abs(tp - entry) / dist, 2)

    # limits on the account as a whole — each one refuses when it cannot be read
    if ctx.positions is None or ctx.orders is None or ctx.positions_age_s is None or ctx.positions_age_s > STATE_MAX_AGE_S:
        r.block("POSITIONS_NOT_KNOWN", "The open positions and pending orders are not known or are older than 15 seconds, so the limits cannot be checked.")
    else:
        slots = len(ctx.positions) + len(ctx.orders) + ctx.pending_opens
        if slots >= s["max_open_positions"]:
            r.block("MAX_POSITIONS", f"{len(ctx.positions)} open position(s), {len(ctx.orders)} pending order(s) and {ctx.pending_opens} on the way: your limit is {s['max_open_positions']}.")
    if ctx.day_closed_pnl is None or ctx.day_trades is None:
        r.block("DAY_NOT_KNOWN", "The broker's history for today has not arrived, so the daily loss and the trade count are not known.")
    else:
        if ctx.day_trades + ctx.pending_opens >= s["max_trades_per_day"]:
            r.block("MAX_TRADES", f"{ctx.day_trades} trade(s) opened today (broker's day) and {ctx.pending_opens} on the way: your limit is {s['max_trades_per_day']}.")
        if balance is not None and equity is not None:
            floating = _num(info.get("profit")) or 0.0
            day_total = ctx.day_closed_pnl + floating
            start = balance - ctx.day_closed_pnl
            if start > 0 and day_total <= -(s["max_daily_loss_pct"] / 100.0) * start:
                r.block("DAILY_LOSS", f"Today's result is {_fmt(day_total)} {calc['currency'] or ''} (closed {_fmt(ctx.day_closed_pnl)}, open {_fmt(floating)}): "
                                      f"that is past your daily loss limit of {s['max_daily_loss_pct']:g} % of {_fmt(start)}.")

    # margin ("total exposure")
    if vol is not None:
        m1 = _pos(spec.get("margin_1lot_buy" if side == "BUY" else "margin_1lot_sell"))
        if m1 is None:
            r.block("MARGIN_NOT_KNOWN", f"The broker gave no margin figure for {symbol}, so the exposure limit cannot be checked.")
        else:
            calc["margin"] = round(m1 * vol, 2)
            used, free = _num(info.get("margin")), _num(info.get("margin_free"))
            if equity is not None and used is not None:
                calc["margin_pct_after"] = round((used + calc["margin"]) / equity * 100, 2)
                if calc["margin_pct_after"] > s["max_margin_pct"] + 1e-9:
                    r.block("EXPOSURE", f"Margin in use would be {calc['margin_pct_after']:.1f} % of equity; your limit is {s['max_margin_pct']:g} %.")
            if free is not None and calc["margin"] > free:
                r.block("NO_MARGIN", f"The order needs {_fmt(calc['margin'])} margin; {_fmt(free)} is free.")

    # the same order twice
    win = s["duplicate_window_s"]
    if win and vol is not None:
        for prev in ctx.recent:
            if (prev.get("kind") == kind and prev.get("symbol") == symbol and prev.get("side") == side and prev.get("order_type") == o.get("order_type")
                    and _num(prev.get("age_s")) is not None and prev["age_s"] <= win and abs((_num(prev.get("volume")) or 0) - vol) < 1e-9
                    and (_num(prev.get("price")) or 0) == (_num(o.get("price")) or 0)):
                r.block("DUPLICATE", f"The same order was sent {prev['age_s']:.0f} s ago. Wait {win} s if you mean to place it twice.")
                break


def _judge_strategy(o: dict, ctx: Ctx, r: _R) -> None:
    """The extra gates of an AUTOMATED order. A manual order never comes here."""
    st = ctx.strategy
    if not ctx.algo_on:
        r.block("ALGO_OFF", "Algo Trading is OFF for this account.")
    if ctx.needs_reconcile:
        r.block("NOT_RECONCILED", "The link was lost: automated orders wait until the account, positions and orders have been read again.")
    if not st:
        r.block("NO_STRATEGY", "No strategy permission row was given.")
        return
    name = st.get("name") or st.get("key") or "strategy"
    if st.get("mode") != "trade" or not st.get("algo_on"):
        r.block("STRATEGY_OFF", f"{name} is set to analysis only.")
    side = side_of(o)
    if side == "BUY" and not st.get("allow_buy"):
        r.block("STRATEGY_NO_BUY", f"{name} has no BUY permission.")
    if side == "SELL" and not st.get("allow_sell"):
        r.block("STRATEGY_NO_SELL", f"{name} has no SELL permission.")
    if ctx.mode == "DEMO" and not st.get("allow_demo"):
        r.block("STRATEGY_NO_DEMO", f"{name} has no permission for demo accounts.")
    if o.get("symbol") not in (st.get("symbols") or []):
        r.block("STRATEGY_SYMBOL", f"{name} is not authorised for {o.get('symbol')}.")
    if st.get("account_id") not in (st.get("account_ids") or []):
        r.block("STRATEGY_ACCOUNT", f"{name} is not authorised for this account.")
    if _num(st.get("day_trades")) is None or _num(st.get("open_positions")) is None or _num(st.get("day_pnl_pct")) is None:
        r.block("STRATEGY_COUNTS_NOT_KNOWN", f"{name}'s own trades today are not known.")
        return
    if st["day_trades"] >= (st.get("max_daily_trades") or 0):
        r.block("STRATEGY_MAX_TRADES", f"{name} has opened {st['day_trades']} trade(s) today; its limit is {st.get('max_daily_trades')}.")
    if st["open_positions"] >= (st.get("max_open_positions") or 0):
        r.block("STRATEGY_MAX_POSITIONS", f"{name} has {st['open_positions']} open position(s); its limit is {st.get('max_open_positions')}.")
    if st["day_pnl_pct"] <= -abs(st.get("max_daily_loss_pct") or 0):
        r.block("STRATEGY_DAILY_LOSS", f"{name} is at {st['day_pnl_pct']:.2f} % today; its limit is -{abs(st.get('max_daily_loss_pct') or 0):g} %.")
