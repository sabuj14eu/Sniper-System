"""fake_mt5 — a MADE-UP broker with the function names of the `MetaTrader5` package.

WHY THIS EXISTS. The Trading Terminal bridge (`tt_bridge.py`) can only be exercised on Windows beside a real
MetaTrader 5 terminal. Its guards, its journal and its "never twice" logic have to be tested on any machine, and a
developer has to be able to see the whole terminal work without a broker. This module is that stand-in. It is
imported INSTEAD OF `MetaTrader5` only when the environment says `TT_BRIDGE_FAKE=1`, and by the tests.

WHAT IT IS NOT. Nothing here is market data. Prices are a seeded function of a clock; fills are instant and always
at the simulated bid/ask; there is no slippage, no swap, no commission, no requote, no market hours. So that nobody
can ever read one of its numbers as real: the account's `company` is "SIMULATED BROKER — NOT REAL", its `server` is
"SIMULATED", and the bridge sends `simulated: true` in its `hello`.

Shape notes (kept the same as the real package so the bridge's thin MT5 calls are the ones under test):
- read functions return namedtuples (`_asdict()` works) or tuples of them; a failed read returns `None`;
- `order_send` / `order_check` take the MqlTradeRequest as a dict and return a result namedtuple, or `None`;
- times are "server seconds", `time_msc` their milliseconds; `copy_rates_from_pos` returns rows that answer
  `row["time"]`, `row["open"]` ... like the numpy records of the real package (plain dicts here: no numpy needed).

Test hooks (not part of MetaTrader5): `reset`, `advance`, `force_next_send`, `force_next_check`, `set_connected`,
`set_trade_mode`, `book`, `send_log`, `broker`.
"""
from __future__ import annotations

import math
import os
import time as _time
import zlib
from collections import namedtuple
from datetime import datetime
from typing import Any

__version__ = "SIMULATED"
__author__ = "SignalMesh test double — not MetaQuotes"

# --- constants (the real package's numbers) ---------------------------------------------------------------------------
TRADE_ACTION_DEAL = 1
TRADE_ACTION_PENDING = 5
TRADE_ACTION_SLTP = 6
TRADE_ACTION_MODIFY = 7
TRADE_ACTION_REMOVE = 8
TRADE_ACTION_CLOSE_BY = 10

ORDER_TYPE_BUY = 0
ORDER_TYPE_SELL = 1
ORDER_TYPE_BUY_LIMIT = 2
ORDER_TYPE_SELL_LIMIT = 3
ORDER_TYPE_BUY_STOP = 4
ORDER_TYPE_SELL_STOP = 5
ORDER_TYPE_BUY_STOP_LIMIT = 6
ORDER_TYPE_SELL_STOP_LIMIT = 7
ORDER_TYPE_CLOSE_BY = 8

ORDER_FILLING_FOK = 0
ORDER_FILLING_IOC = 1
ORDER_FILLING_RETURN = 2
ORDER_FILLING_BOC = 3

ORDER_TIME_GTC = 0
ORDER_TIME_DAY = 1
ORDER_TIME_SPECIFIED = 2
ORDER_TIME_SPECIFIED_DAY = 3

ORDER_STATE_STARTED = 0
ORDER_STATE_PLACED = 1
ORDER_STATE_CANCELED = 2
ORDER_STATE_PARTIAL = 3
ORDER_STATE_FILLED = 4
ORDER_STATE_REJECTED = 5
ORDER_STATE_EXPIRED = 6

POSITION_TYPE_BUY = 0
POSITION_TYPE_SELL = 1

DEAL_TYPE_BUY = 0
DEAL_TYPE_SELL = 1
DEAL_TYPE_BALANCE = 2
DEAL_TYPE_CREDIT = 3

DEAL_ENTRY_IN = 0
DEAL_ENTRY_OUT = 1
DEAL_ENTRY_INOUT = 2
DEAL_ENTRY_OUT_BY = 3

DEAL_REASON_CLIENT = 0
DEAL_REASON_EXPERT = 3
DEAL_REASON_SL = 4
DEAL_REASON_TP = 5

ACCOUNT_TRADE_MODE_DEMO = 0
ACCOUNT_TRADE_MODE_CONTEST = 1
ACCOUNT_TRADE_MODE_REAL = 2

SYMBOL_FILLING_FOK = 1
SYMBOL_FILLING_IOC = 2

TIMEFRAME_M1 = 1
TIMEFRAME_M5 = 5
TIMEFRAME_M15 = 15
TIMEFRAME_M30 = 30
TIMEFRAME_H1 = 16385
TIMEFRAME_H4 = 16388
TIMEFRAME_D1 = 16408
TIMEFRAME_W1 = 32769
TIMEFRAME_MN1 = 49153

TRADE_RETCODE_REQUOTE = 10004
TRADE_RETCODE_REJECT = 10006
TRADE_RETCODE_CANCEL = 10007
TRADE_RETCODE_PLACED = 10008
TRADE_RETCODE_DONE = 10009
TRADE_RETCODE_DONE_PARTIAL = 10010
TRADE_RETCODE_ERROR = 10011
TRADE_RETCODE_TIMEOUT = 10012
TRADE_RETCODE_INVALID = 10013
TRADE_RETCODE_INVALID_VOLUME = 10014
TRADE_RETCODE_INVALID_PRICE = 10015
TRADE_RETCODE_INVALID_STOPS = 10016
TRADE_RETCODE_TRADE_DISABLED = 10017
TRADE_RETCODE_MARKET_CLOSED = 10018
TRADE_RETCODE_NO_MONEY = 10019
TRADE_RETCODE_PRICE_CHANGED = 10020
TRADE_RETCODE_PRICE_OFF = 10021
TRADE_RETCODE_INVALID_EXPIRATION = 10022
TRADE_RETCODE_ORDER_CHANGED = 10023
TRADE_RETCODE_TOO_MANY_REQUESTS = 10024
TRADE_RETCODE_NO_CHANGES = 10025
TRADE_RETCODE_SERVER_DISABLES_AT = 10026
TRADE_RETCODE_CLIENT_DISABLES_AT = 10027
TRADE_RETCODE_LOCKED = 10028
TRADE_RETCODE_FROZEN = 10029
TRADE_RETCODE_INVALID_FILL = 10030
TRADE_RETCODE_CONNECTION = 10031
TRADE_RETCODE_INVALID_ORDER = 10035
TRADE_RETCODE_POSITION_CLOSED = 10036
TRADE_RETCODE_INVALID_CLOSE_VOLUME = 10038

_TF_SECONDS = {TIMEFRAME_M1: 60, TIMEFRAME_M5: 300, TIMEFRAME_M15: 900, TIMEFRAME_M30: 1800, TIMEFRAME_H1: 3600,
               TIMEFRAME_H4: 14400, TIMEFRAME_D1: 86400, TIMEFRAME_W1: 604800, TIMEFRAME_MN1: 2592000}

# --- result shapes ----------------------------------------------------------------------------------------------------
AccountInfo = namedtuple("AccountInfo", "login trade_mode leverage limit_orders margin_so_mode trade_allowed "
                         "trade_expert margin_mode currency_digits fifo_close balance credit profit equity margin "
                         "margin_free margin_level margin_so_call margin_so_so name server currency company")
TerminalInfo = namedtuple("TerminalInfo", "community_account community_connection connected dlls_allowed "
                          "trade_allowed tradeapi_disabled email_enabled ftp_enabled notifications_enabled mqid "
                          "build maxbars codepage ping_last community_balance retransmission company name language "
                          "path data_path commondata_path")
SymbolInfo = namedtuple("SymbolInfo", "name description path digits point spread trade_tick_size trade_tick_value "
                        "trade_tick_value_profit trade_tick_value_loss trade_contract_size volume_min volume_max "
                        "volume_step trade_stops_level trade_freeze_level filling_mode expiration_mode order_mode "
                        "trade_mode currency_base currency_profit currency_margin visible select bid ask last time")
Tick = namedtuple("Tick", "time bid ask last volume time_msc flags volume_real")
TradePosition = namedtuple("TradePosition", "ticket time time_msc time_update time_update_msc type magic identifier "
                           "reason volume price_open sl tp price_current swap profit symbol comment external_id")
TradeOrder = namedtuple("TradeOrder", "ticket time_setup time_setup_msc time_done time_done_msc time_expiration type "
                        "type_time type_filling state magic position_id position_by_id reason volume_initial "
                        "volume_current price_open sl tp price_current price_stoplimit symbol comment external_id")
TradeDeal = namedtuple("TradeDeal", "ticket order time time_msc type entry magic position_id reason volume price "
                       "commission swap profit fee symbol comment external_id")
OrderSendResult = namedtuple("OrderSendResult", "retcode deal order volume price bid ask comment request_id "
                             "retcode_external request")
OrderCheckResult = namedtuple("OrderCheckResult", "retcode balance equity profit margin margin_free margin_level "
                              "comment request")

# name: (description, path, digits, contract, base price, spread points, volume_min, volume_step, volume_max,
#        profit currency, wave amplitude as a share of price)
_SPECS: dict[str, tuple] = {
    "XAUUSD": ("SIMULATED Gold vs US Dollar", "Simulated\\Metals\\XAUUSD", 2, 100.0, 2650.00, 12, 0.01, 0.01, 100.0, "USD", 0.004),
    "XAGUSD": ("SIMULATED Silver vs US Dollar", "Simulated\\Metals\\XAGUSD", 3, 5000.0, 30.500, 20, 0.01, 0.01, 100.0, "USD", 0.006),
    "EURUSD": ("SIMULATED Euro vs US Dollar", "Simulated\\Forex\\EURUSD", 5, 100000.0, 1.08500, 8, 0.01, 0.01, 200.0, "USD", 0.002),
    "GBPUSD": ("SIMULATED Pound vs US Dollar", "Simulated\\Forex\\GBPUSD", 5, 100000.0, 1.27000, 10, 0.01, 0.01, 200.0, "USD", 0.002),
    "USDJPY": ("SIMULATED US Dollar vs Yen", "Simulated\\Forex\\USDJPY", 3, 100000.0, 151.000, 9, 0.01, 0.01, 200.0, "JPY", 0.002),
    "US100": ("SIMULATED US Tech 100 index", "Simulated\\Indices\\US100", 2, 1.0, 20500.00, 150, 0.1, 0.1, 250.0, "USD", 0.005),
    "US500": ("SIMULATED US 500 index", "Simulated\\Indices\\US500", 2, 1.0, 5900.00, 60, 0.1, 0.1, 250.0, "USD", 0.004),
    "US30": ("SIMULATED Wall Street 30 index", "Simulated\\Indices\\US30", 2, 1.0, 43000.00, 250, 0.1, 0.1, 250.0, "USD", 0.004),
    "ETHUSD": ("SIMULATED Ethereum vs US Dollar", "Simulated\\Crypto\\ETHUSD", 2, 1.0, 3400.00, 180, 0.01, 0.01, 100.0, "USD", 0.012),
}

SIM_COMPANY = "SIMULATED BROKER — NOT REAL"
SIM_SERVER = "SIMULATED"
_MANUAL_EPOCH = 1_800_000_000        # a fixed server second for tests (no relation to any calendar event)


def _stamp(x: Any) -> float:
    """history_*_get takes a datetime or a number of seconds, as the real package does."""
    return x.timestamp() if isinstance(x, datetime) else float(x)


class FakeBroker:
    """The whole made-up broker: one account, a book, a history, and a clock that moves prices."""

    def __init__(self, *, seed: int = 1, login: int = 90001234, trade_mode: int = ACCOUNT_TRADE_MODE_DEMO,
                 balance: float = 10_000.0, leverage: int = 100, password: str | None = None,
                 auto_clock: bool = False) -> None:
        self.seed = seed
        self.login = login
        self.trade_mode: int | None = trade_mode
        self.balance = balance
        self.leverage = leverage
        self.password = password            # None = any password is accepted
        self.auto_clock = auto_clock        # True: the server clock follows the PC (a developer's desk)
        self._manual_now = float(_MANUAL_EPOCH)
        self.initialized = False
        self.connected = True
        self.trade_allowed = True
        self.selected: set[str] = set()
        self.positions: dict[int, dict] = {}
        self.orders: dict[int, dict] = {}
        self.hist_orders: list[dict] = []
        self.deals: list[dict] = []
        self.send_log: list[dict] = []      # every request that reached order_send, in order
        self.init_calls: list[dict] = []    # initialize() arguments WITHOUT the password
        self.terminal_dir = "SIMULATED"        # what terminal_info().path says; set by initialize(path=...)
        self.terminal_dir_forced: str | None = None   # a test's way to make ANOTHER terminal answer
        self.shutdown_calls = 0
        self._ticket = 900_000_000
        self._forced_send: list[dict] = []
        self._forced_check: list[dict] = []
        self.margin_calc_none = False
        self.fail_initialize: tuple[int, str] | None = None
        self.fail_reads: set[str] = set()   # names of read functions that must return None
        self._last_error: tuple[int, str] = (1, "Success")

    # -- clock and prices --------------------------------------------------------------------------------------------
    def now(self) -> float:
        # The simulated server runs two hours ahead of the PC on a desk, so that nobody reads it as UTC.
        return _time.time() + 7200 if self.auto_clock else self._manual_now

    def advance(self, seconds: float) -> None:
        self._manual_now += seconds
        self._sweep()

    def _mid(self, symbol: str, t: float) -> float:
        """A seeded, repeatable function of the clock: two slow waves and a per-second jitter. Not a market."""
        _, _, digits, _, base, _, _, _, _, _, amp = _SPECS[symbol]
        k = zlib.crc32(f"{self.seed}:{symbol}".encode())
        p1, p2 = 5400 + k % 1800, 420 + k % 240
        ph1, ph2 = (k % 628) / 100.0, ((k >> 8) % 628) / 100.0
        jitter = ((zlib.crc32(f"{k}:{int(t)}".encode()) % 2001) - 1000) / 1000.0
        rel = amp * math.sin(2 * math.pi * t / p1 + ph1) + amp * 0.3 * math.sin(2 * math.pi * t / p2 + ph2) \
            + amp * 0.02 * jitter
        return round(base * (1 + rel), digits)

    def _bid_ask(self, symbol: str, t: float | None = None) -> tuple[float, float]:
        t = self.now() if t is None else t
        _, _, digits, _, _, spread, *_ = _SPECS[symbol]
        point = 10 ** -digits
        bid = self._mid(symbol, t)
        return bid, round(bid + spread * point, digits)

    def _tick_value(self, symbol: str) -> float:
        _, _, digits, contract, _, _, _, _, _, ccy, _ = _SPECS[symbol]
        v = contract * 10 ** -digits
        return v if ccy == "USD" else v / max(self._bid_ask(symbol)[0], 1e-9)

    def _profit(self, symbol: str, side: int, volume: float, price_open: float, price_now: float) -> float:
        point = 10 ** -_SPECS[symbol][2]
        diff = (price_now - price_open) if side == POSITION_TYPE_BUY else (price_open - price_now)
        return round(diff / point * self._tick_value(symbol) * volume, 2)

    def _margin(self, symbol: str, volume: float, price: float) -> float:
        contract, ccy = _SPECS[symbol][3], _SPECS[symbol][9]
        notional = contract * volume * (1.0 if ccy != "USD" else price)
        return round(notional / self.leverage, 2)

    def _floating(self) -> float:
        total = 0.0
        for p in self.positions.values():
            bid, ask = self._bid_ask(p["symbol"])
            total += self._profit(p["symbol"], p["type"], p["volume"], p["price_open"],
                                  bid if p["type"] == POSITION_TYPE_BUY else ask)
        return round(total, 2)

    def _used_margin(self) -> float:
        return round(sum(self._margin(p["symbol"], p["volume"], p["price_open"]) for p in self.positions.values()), 2)

    def _next_ticket(self) -> int:
        self._ticket += 1
        return self._ticket

    # -- the book ----------------------------------------------------------------------------------------------------
    def _hist_order(self, *, ticket: int, symbol: str, otype: int, state: int, volume_initial: float,
                    volume_current: float, price: float, req: dict, position_id: int = 0, setup: float | None = None) -> None:
        now = self.now()
        self.hist_orders.append({
            "ticket": ticket, "time_setup": int(setup if setup is not None else now),
            "time_setup_msc": int((setup if setup is not None else now) * 1000), "time_done": int(now),
            "time_done_msc": int(now * 1000), "time_expiration": int(req.get("expiration") or 0), "type": otype,
            "type_time": int(req.get("type_time") or 0), "type_filling": int(req.get("type_filling") or 0),
            "state": state, "magic": int(req.get("magic") or 0), "position_id": position_id, "position_by_id": 0,
            "reason": DEAL_REASON_EXPERT, "volume_initial": volume_initial, "volume_current": volume_current,
            "price_open": price, "sl": float(req.get("sl") or 0.0), "tp": float(req.get("tp") or 0.0),
            "price_current": price, "price_stoplimit": float(req.get("stoplimit") or 0.0), "symbol": symbol,
            "comment": str(req.get("comment") or ""), "external_id": ""})

    def _deal(self, *, order: int, symbol: str, dtype: int, entry: int, volume: float, price: float, profit: float,
              position_id: int, req: dict, reason: int = DEAL_REASON_EXPERT) -> int:
        now = self.now()
        ticket = self._next_ticket()
        self.deals.append({"ticket": ticket, "order": order, "time": int(now), "time_msc": int(now * 1000),
                           "type": dtype, "entry": entry, "magic": int(req.get("magic") or 0),
                           "position_id": position_id, "reason": reason, "volume": volume, "price": price,
                           "commission": 0.0, "swap": 0.0, "profit": profit, "fee": 0.0, "symbol": symbol,
                           "comment": str(req.get("comment") or ""), "external_id": ""})
        return ticket

    def _open_position(self, symbol: str, side: int, volume: float, price: float, req: dict, order: int) -> int:
        now = self.now()
        self.positions[order] = {
            "ticket": order, "time": int(now), "time_msc": int(now * 1000), "time_update": int(now),
            "time_update_msc": int(now * 1000), "type": side, "magic": int(req.get("magic") or 0),
            "identifier": order, "reason": DEAL_REASON_EXPERT, "volume": volume, "price_open": price,
            "sl": float(req.get("sl") or 0.0), "tp": float(req.get("tp") or 0.0), "swap": 0.0, "symbol": symbol,
            "comment": str(req.get("comment") or ""), "external_id": ""}
        return self._deal(order=order, symbol=symbol, dtype=side, entry=DEAL_ENTRY_IN, volume=volume, price=price,
                          profit=0.0, position_id=order, req=req)

    def _close_position(self, pos: dict, volume: float, price: float, req: dict, order: int, reason: int) -> int:
        profit = self._profit(pos["symbol"], pos["type"], volume, pos["price_open"], price)
        self.balance = round(self.balance + profit, 2)
        closing = DEAL_TYPE_SELL if pos["type"] == POSITION_TYPE_BUY else DEAL_TYPE_BUY
        deal = self._deal(order=order, symbol=pos["symbol"], dtype=closing, entry=DEAL_ENTRY_OUT, volume=volume,
                          price=price, profit=profit, position_id=pos["ticket"], req=req, reason=reason)
        left = round(pos["volume"] - volume, 8)
        if left <= 1e-9:
            self.positions.pop(pos["ticket"], None)
        else:
            pos["volume"] = left
        return deal

    def _sweep(self) -> None:
        """Let the made-up clock act on the book: expiries, pending triggers, stops and targets."""
        now = self.now()
        for ticket, o in list(self.orders.items()):
            if o["type_time"] == ORDER_TIME_SPECIFIED and o["time_expiration"] and now >= o["time_expiration"]:
                self.orders.pop(ticket)
                self._hist_order(ticket=ticket, symbol=o["symbol"], otype=o["type"], state=ORDER_STATE_EXPIRED,
                                 volume_initial=o["volume_initial"], volume_current=o["volume_current"],
                                 price=o["price_open"], req=o["_req"], setup=o["time_setup"])
                continue
            bid, ask = self._bid_ask(o["symbol"])
            buy = o["type"] in (ORDER_TYPE_BUY_LIMIT, ORDER_TYPE_BUY_STOP, ORDER_TYPE_BUY_STOP_LIMIT)
            hit = {ORDER_TYPE_BUY_LIMIT: ask <= o["price_open"], ORDER_TYPE_SELL_LIMIT: bid >= o["price_open"],
                   ORDER_TYPE_BUY_STOP: ask >= o["price_open"], ORDER_TYPE_SELL_STOP: bid <= o["price_open"],
                   ORDER_TYPE_BUY_STOP_LIMIT: ask >= o["price_open"], ORDER_TYPE_SELL_STOP_LIMIT: bid <= o["price_open"]}
            if not hit.get(o["type"], False):
                continue
            # A stop-limit is simplified here: once the trigger is touched it fills at the market like a stop.
            self.orders.pop(ticket)
            side = POSITION_TYPE_BUY if buy else POSITION_TYPE_SELL
            price = ask if buy else bid
            self._hist_order(ticket=ticket, symbol=o["symbol"], otype=o["type"], state=ORDER_STATE_FILLED,
                             volume_initial=o["volume_initial"], volume_current=0.0, price=o["price_open"],
                             req=o["_req"], position_id=ticket, setup=o["time_setup"])
            self._open_position(o["symbol"], side, o["volume_current"], price, o["_req"], ticket)
        for pos in list(self.positions.values()):
            bid, ask = self._bid_ask(pos["symbol"])
            out = bid if pos["type"] == POSITION_TYPE_BUY else ask
            is_buy = pos["type"] == POSITION_TYPE_BUY
            reason = None
            if pos["sl"] and ((is_buy and out <= pos["sl"]) or (not is_buy and out >= pos["sl"])):
                reason = DEAL_REASON_SL
            elif pos["tp"] and ((is_buy and out >= pos["tp"]) or (not is_buy and out <= pos["tp"])):
                reason = DEAL_REASON_TP
            if reason is not None:
                order = self._next_ticket()
                req = {"magic": pos["magic"], "comment": "[sl]" if reason == DEAL_REASON_SL else "[tp]"}
                self._hist_order(ticket=order, symbol=pos["symbol"],
                                 otype=ORDER_TYPE_SELL if is_buy else ORDER_TYPE_BUY, state=ORDER_STATE_FILLED,
                                 volume_initial=pos["volume"], volume_current=0.0, price=out, req=req,
                                 position_id=pos["ticket"])
                self._close_position(pos, pos["volume"], out, req, order, reason)

    # -- order_check / order_send ------------------------------------------------------------------------------------
    def _validate(self, req: dict) -> tuple[int, str]:
        """(0, 'Done') when this broker would take the request; else the retcode it would answer."""
        action = req.get("action")
        if not self.trade_allowed:
            return TRADE_RETCODE_CLIENT_DISABLES_AT, "AutoTrading disabled by client"
        if action in (TRADE_ACTION_DEAL, TRADE_ACTION_PENDING):
            symbol = req.get("symbol")
            if symbol not in _SPECS:
                return TRADE_RETCODE_INVALID, "Invalid request"
            _, _, _, _, _, _, vmin, vstep, vmax, _, _ = _SPECS[symbol]
            vol = req.get("volume")
            if not isinstance(vol, (int, float)) or vol < vmin - 1e-9 or vol > vmax + 1e-9 \
                    or abs(round(vol / vstep) * vstep - vol) > 1e-7:
                return TRADE_RETCODE_INVALID_VOLUME, "Invalid volume"
        if action == TRADE_ACTION_DEAL:
            if req.get("type") not in (ORDER_TYPE_BUY, ORDER_TYPE_SELL):
                return TRADE_RETCODE_INVALID, "Invalid request"
            if req.get("type_filling") not in (ORDER_FILLING_FOK, ORDER_FILLING_IOC):
                return TRADE_RETCODE_INVALID_FILL, "Unsupported filling mode"
            ticket = req.get("position")
            if ticket:
                pos = self.positions.get(int(ticket))
                if pos is None:
                    return TRADE_RETCODE_POSITION_CLOSED, "Position closed"
                if (pos["type"] == POSITION_TYPE_BUY) != (req["type"] == ORDER_TYPE_SELL) or pos["symbol"] != req["symbol"]:
                    return TRADE_RETCODE_INVALID, "Invalid request"
                if req["volume"] > pos["volume"] + 1e-9:
                    return TRADE_RETCODE_INVALID_CLOSE_VOLUME, "Invalid close volume"
            else:
                free = self.balance + self._floating() - self._used_margin()
                if self._margin(req["symbol"], req["volume"], float(req.get("price") or 0.0)) > free:
                    return TRADE_RETCODE_NO_MONEY, "No money"
            return 0, "Done"
        if action == TRADE_ACTION_PENDING:
            if req.get("type") not in range(ORDER_TYPE_BUY_LIMIT, ORDER_TYPE_SELL_STOP_LIMIT + 1):
                return TRADE_RETCODE_INVALID, "Invalid request"
            if not req.get("price") or req["price"] <= 0:
                return TRADE_RETCODE_INVALID_PRICE, "Invalid price"
            if req["type"] in (ORDER_TYPE_BUY_STOP_LIMIT, ORDER_TYPE_SELL_STOP_LIMIT) and not req.get("stoplimit"):
                return TRADE_RETCODE_INVALID_PRICE, "Invalid price"
            if req.get("type_time") == ORDER_TIME_SPECIFIED and int(req.get("expiration") or 0) <= self.now():
                return TRADE_RETCODE_INVALID_EXPIRATION, "Invalid expiration"
            return 0, "Done"
        if action == TRADE_ACTION_SLTP:
            pos = self.positions.get(int(req.get("position") or 0))
            if pos is None:
                return TRADE_RETCODE_POSITION_CLOSED, "Position closed"
            if float(req.get("sl") or 0.0) == pos["sl"] and float(req.get("tp") or 0.0) == pos["tp"]:
                return TRADE_RETCODE_NO_CHANGES, "No changes"
            return 0, "Done"
        if action in (TRADE_ACTION_MODIFY, TRADE_ACTION_REMOVE):
            if int(req.get("order") or 0) not in self.orders:
                return TRADE_RETCODE_INVALID_ORDER, "Invalid order"
            return 0, "Done"
        return TRADE_RETCODE_INVALID, "Invalid request"

    def order_check(self, req: dict) -> OrderCheckResult | None:
        if self._forced_check:
            forced = self._forced_check.pop(0)
            if forced.get("returns_none"):
                self._last_error = (-2, "Invalid arguments")
                return None
            code, text = forced["retcode"], forced.get("comment", "forced by the test")
        else:
            code, text = self._validate(req)
        equity = round(self.balance + self._floating(), 2)
        margin = self._used_margin()
        return OrderCheckResult(code, self.balance, equity, self._floating(), margin, round(equity - margin, 2),
                                round(equity / margin * 100, 2) if margin else 0.0, text, dict(req))

    def _apply(self, req: dict, fill: float | None) -> OrderSendResult:
        """Do what the request says to the book and answer as a broker would."""
        code, text = self._validate(req)
        bid = ask = 0.0
        if req.get("symbol") in _SPECS:
            bid, ask = self._bid_ask(req["symbol"])
        if code != 0:
            return OrderSendResult(code, 0, 0, 0.0, 0.0, bid, ask, text, 0, 0, dict(req))
        action = req["action"]
        if action == TRADE_ACTION_DEAL:
            symbol, want = req["symbol"], float(req["volume"])
            got = want if fill is None else min(want, float(fill))
            price = ask if req["type"] == ORDER_TYPE_BUY else bid
            order = self._next_ticket()
            partial = got < want - 1e-9
            ticket = int(req.get("position") or 0)
            self._hist_order(ticket=order, symbol=symbol, otype=req["type"],
                             state=ORDER_STATE_PARTIAL if partial else ORDER_STATE_FILLED, volume_initial=want,
                             volume_current=round(want - got, 8), price=price, req=req, position_id=ticket or order)
            if ticket:
                deal = self._close_position(self.positions[ticket], got, price, req, order, DEAL_REASON_EXPERT)
            else:
                side = POSITION_TYPE_BUY if req["type"] == ORDER_TYPE_BUY else POSITION_TYPE_SELL
                deal = self._open_position(symbol, side, got, price, req, order)
            rc = TRADE_RETCODE_DONE_PARTIAL if partial else TRADE_RETCODE_DONE
            return OrderSendResult(rc, deal, order, got, price, bid, ask, "Request executed partially" if partial
                                   else "Request executed", 1, 0, dict(req))
        if action == TRADE_ACTION_PENDING:
            now = self.now()
            order = self._next_ticket()
            self.orders[order] = {
                "ticket": order, "time_setup": int(now), "time_setup_msc": int(now * 1000), "time_done": 0,
                "time_done_msc": 0, "time_expiration": int(req.get("expiration") or 0), "type": req["type"],
                "type_time": int(req.get("type_time") or 0), "type_filling": int(req.get("type_filling") or 0),
                "state": ORDER_STATE_PLACED, "magic": int(req.get("magic") or 0), "position_id": 0,
                "position_by_id": 0, "reason": DEAL_REASON_EXPERT, "volume_initial": float(req["volume"]),
                "volume_current": float(req["volume"]), "price_open": float(req["price"]),
                "sl": float(req.get("sl") or 0.0), "tp": float(req.get("tp") or 0.0),
                "price_stoplimit": float(req.get("stoplimit") or 0.0), "symbol": req["symbol"],
                "comment": str(req.get("comment") or ""), "external_id": "", "_req": dict(req)}
            return OrderSendResult(TRADE_RETCODE_PLACED, 0, order, float(req["volume"]), 0.0, bid, ask,
                                   "Request placed", 1, 0, dict(req))
        if action == TRADE_ACTION_SLTP:
            pos = self.positions[int(req["position"])]
            pos["sl"], pos["tp"] = float(req.get("sl") or 0.0), float(req.get("tp") or 0.0)
            pos["time_update"] = int(self.now())
            return OrderSendResult(TRADE_RETCODE_DONE, 0, 0, 0.0, 0.0, 0.0, 0.0, "Request executed", 1, 0, dict(req))
        if action == TRADE_ACTION_MODIFY:
            o = self.orders[int(req["order"])]
            o["price_open"] = float(req.get("price") or o["price_open"])
            o["sl"], o["tp"] = float(req.get("sl") or 0.0), float(req.get("tp") or 0.0)
            o["price_stoplimit"] = float(req.get("stoplimit") or 0.0)
            o["type_time"] = int(req.get("type_time") or 0)
            o["time_expiration"] = int(req.get("expiration") or 0)
            o["_req"].update({k: req[k] for k in ("sl", "tp", "stoplimit", "type_time", "expiration") if k in req})
            return OrderSendResult(TRADE_RETCODE_DONE, 0, o["ticket"], 0.0, 0.0, 0.0, 0.0, "Request executed", 1, 0, dict(req))
        o = self.orders.pop(int(req["order"]))                                           # TRADE_ACTION_REMOVE
        self._hist_order(ticket=o["ticket"], symbol=o["symbol"], otype=o["type"], state=ORDER_STATE_CANCELED,
                         volume_initial=o["volume_initial"], volume_current=o["volume_current"],
                         price=o["price_open"], req=o["_req"], setup=o["time_setup"])
        return OrderSendResult(TRADE_RETCODE_DONE, 0, o["ticket"], 0.0, 0.0, 0.0, 0.0, "Request executed", 1, 0, dict(req))

    def order_send(self, req: dict) -> OrderSendResult | None:
        self.send_log.append(dict(req))
        forced = self._forced_send.pop(0) if self._forced_send else {}
        if forced.get("retcode") is not None:
            # The broker said no (or the test's chosen code) and did nothing.
            bid, ask = self._bid_ask(req["symbol"]) if req.get("symbol") in _SPECS else (0.0, 0.0)
            return OrderSendResult(int(forced["retcode"]), 0, 0, 0.0, 0.0, bid, ask,
                                   forced.get("comment", "forced by the test"), 0, 0, dict(req))
        result: OrderSendResult | None = None
        if forced.get("apply", True):
            result = self._apply(req, forced.get("fill"))
        if forced.get("raises") is not None:
            raise forced["raises"]
        if forced.get("returns_none"):
            self._last_error = (-10005, "IPC timeout")
            return None
        return result


_B = FakeBroker(auto_clock=True)      # a desk run moves with the PC clock; tests call reset() for a hand-moved one


# --- test hooks (not part of MetaTrader5) -----------------------------------------------------------------------------
def reset(**kwargs: Any) -> FakeBroker:
    """A fresh broker. Tests get a hand-moved clock unless they ask otherwise."""
    global _B
    kwargs.setdefault("auto_clock", False)
    _B = FakeBroker(**kwargs)
    return _B


def broker() -> FakeBroker:
    return _B


def advance(seconds: float = 1.0) -> None:
    """Move the made-up server clock (and so every price) forward."""
    _B.advance(seconds)


def force_next_send(*, retcode: int | None = None, comment: str = "forced by the test", fill: float | None = None,
                    returns_none: bool = False, raises: BaseException | None = None, apply: bool = True) -> None:
    """Script the next `order_send`.

    retcode       the broker answers this code and does nothing (a rejection).
    fill          a market order fills only this volume: retcode 10010.
    returns_none  `order_send` returns None. With apply=True the broker DID execute and only the answer was lost;
                  with apply=False nothing happened at all.
    raises        the same two cases, with an exception instead of None.
    """
    _B._forced_send.append({"retcode": retcode, "comment": comment, "fill": fill, "returns_none": returns_none,
                            "raises": raises, "apply": apply})


def force_next_check(*, retcode: int = TRADE_RETCODE_NO_MONEY, comment: str = "forced by the test",
                     returns_none: bool = False) -> None:
    _B._forced_check.append({"retcode": retcode, "comment": comment, "returns_none": returns_none})


def set_connected(connected: bool) -> None:
    _B.connected = connected


def set_trade_mode(mode: int | None) -> None:
    _B.trade_mode = mode


def send_log() -> list[dict]:
    return _B.send_log


def book() -> dict:
    """The broker's own books, for a test to look at directly."""
    return {"positions": {k: dict(v) for k, v in _B.positions.items()},
            "orders": {k: {a: b for a, b in v.items() if a != "_req"} for k, v in _B.orders.items()},
            "hist_orders": [dict(x) for x in _B.hist_orders], "deals": [dict(x) for x in _B.deals],
            "balance": _B.balance}


# --- the MetaTrader5 surface ------------------------------------------------------------------------------------------
def _up(name: str) -> bool:
    """A read works only on an initialised link, and a test may make one read fail."""
    if not _B.initialized:
        _B._last_error = (-10004, "No IPC connection")
        return False
    if name in _B.fail_reads:
        _B._last_error = (-1, "Generic fail")
        return False
    return True


def initialize(path: str | None = None, *, login: int | None = None, password: str | None = None,
               server: str | None = None, timeout: int | None = None, portable: bool = False) -> bool:
    _B.init_calls.append({"path": path, "login": login, "server": server, "timeout": timeout, "portable": portable,
                          "password_given": password is not None})
    if _B.fail_initialize is not None:
        _B._last_error = _B.fail_initialize
        return False
    if login is not None and int(login) != _B.login:
        _B._last_error = (-6, "Terminal: Authorization failed")
        return False
    if _B.password is not None and password != _B.password:
        _B._last_error = (-6, "Terminal: Authorization failed")
        return False
    _B.initialized = True
    _B._last_error = (1, "Success")
    if path and _B.terminal_dir_forced is None:
        _B.terminal_dir = os.path.dirname(str(path))      # a real terminal says which folder it runs from
    return True


def shutdown() -> None:
    _B.shutdown_calls += 1
    _B.initialized = False


def last_error() -> tuple[int, str]:
    return _B._last_error


def version() -> tuple[int, int, str]:
    return (500, 0, "SIMULATED")


def terminal_info() -> TerminalInfo | None:
    if not _up("terminal_info"):
        return None
    return TerminalInfo(False, False, _B.connected, False, _B.trade_allowed, False, False, False, False, False, 0,
                        100000, 0, 21000, 0.0, 0.0, SIM_COMPANY, "SIMULATED TERMINAL", "English",
                        _B.terminal_dir_forced if _B.terminal_dir_forced is not None else _B.terminal_dir,
                        "SIMULATED", "SIMULATED")


def account_info() -> AccountInfo | None:
    if not _up("account_info"):
        return None
    profit = _B._floating()
    equity = round(_B.balance + profit, 2)
    margin = _B._used_margin()
    return AccountInfo(_B.login, _B.trade_mode, _B.leverage, 200, 0, _B.trade_allowed, True, 2, 2, False, _B.balance,
                       0.0, profit, equity, margin, round(equity - margin, 2),
                       round(equity / margin * 100, 2) if margin else 0.0, 100.0, 50.0, "SIMULATED ACCOUNT",
                       SIM_SERVER, "USD", SIM_COMPANY)


def symbols_get(group: str | None = None) -> tuple[SymbolInfo, ...] | None:
    if not _up("symbols_get"):
        return None
    return tuple(_symbol(name) for name in _SPECS)


def symbol_select(symbol: str, enable: bool = True) -> bool:
    if not _B.initialized or symbol not in _SPECS:
        return False
    (_B.selected.add if enable else _B.selected.discard)(symbol)
    return True


def _symbol(name: str) -> SymbolInfo:
    desc, path, digits, contract, _, spread, vmin, vstep, vmax, ccy, _ = _SPECS[name]
    point = 10 ** -digits
    bid, ask = _B._bid_ask(name)
    tv = round(_B._tick_value(name), 6)
    base = name[:3] if len(name) == 6 and name.isalpha() else name
    return SymbolInfo(name, desc, path, digits, point, spread, point, tv, tv, tv, contract, vmin, vmax, vstep, 0, 0,
                      SYMBOL_FILLING_FOK | SYMBOL_FILLING_IOC, 15, 127, 4, base, ccy, "USD", True,
                      name in _B.selected, bid, ask, 0.0, int(_B.now()))


def symbol_info(symbol: str) -> SymbolInfo | None:
    if not _up("symbol_info") or symbol not in _SPECS:
        return None
    return _symbol(symbol)


def symbol_info_tick(symbol: str) -> Tick | None:
    if not _up("symbol_info_tick") or symbol not in _SPECS:
        return None
    now = _B.now()
    if _B.auto_clock:
        _B._sweep()
    bid, ask = _B._bid_ask(symbol, now)
    return Tick(int(now), bid, ask, 0.0, 0, int(now * 1000), 6, 0.0)


def order_calc_margin(action: int, symbol: str, volume: float, price: float) -> float | None:
    if not _up("order_calc_margin") or symbol not in _SPECS or _B.margin_calc_none:
        return None
    return _B._margin(symbol, volume, price)


def copy_rates_from_pos(symbol: str, timeframe: int, start_pos: int, count: int) -> list[dict] | None:
    if not _up("copy_rates_from_pos") or symbol not in _SPECS or timeframe not in _TF_SECONDS:
        return None
    step = _TF_SECONDS[timeframe]
    now = _B.now()
    newest = int(now // step) * step - start_pos * step
    spread = _SPECS[symbol][5]
    rows = []
    for i in range(count - 1, -1, -1):
        t0 = newest - i * step
        end = min(t0 + step, now)
        samples = [_B._mid(symbol, t0 + (end - t0) * k / 8.0) for k in range(9)]
        rows.append({"time": t0, "open": samples[0], "high": max(samples), "low": min(samples),
                     "close": samples[-1], "tick_volume": 40 + zlib.crc32(f"{symbol}:{t0}".encode()) % 400,
                     "spread": spread, "real_volume": 0})
    return rows


def _filter(rows: list[dict], cls: Any, symbol: str | None, ticket: int | None) -> tuple:
    out = []
    for r in rows:
        if symbol is not None and r["symbol"] != symbol:
            continue
        if ticket is not None and r["ticket"] != int(ticket):
            continue
        out.append(cls(**{f: r[f] for f in cls._fields if f in r}))
    return tuple(out)


def positions_get(symbol: str | None = None, group: str | None = None, ticket: int | None = None) -> tuple | None:
    if not _up("positions_get"):
        return None
    rows = []
    for p in _B.positions.values():
        bid, ask = _B._bid_ask(p["symbol"])
        cur = bid if p["type"] == POSITION_TYPE_BUY else ask
        rows.append({**p, "price_current": cur,
                     "profit": _B._profit(p["symbol"], p["type"], p["volume"], p["price_open"], cur)})
    return _filter(rows, TradePosition, symbol, ticket)


def orders_get(symbol: str | None = None, group: str | None = None, ticket: int | None = None) -> tuple | None:
    if not _up("orders_get"):
        return None
    rows = []
    for o in _B.orders.values():
        bid, ask = _B._bid_ask(o["symbol"])
        rows.append({**{k: v for k, v in o.items() if k != "_req"}, "price_current": ask if o["type"] % 2 == 0 else bid})
    return _filter(rows, TradeOrder, symbol, ticket)


def _history(rows: list[dict], cls: Any, time_key: str, args: tuple, ticket: int | None, position: int | None) -> tuple:
    if ticket is not None:
        return _filter([r for r in rows if r["ticket"] == int(ticket)], cls, None, None)
    if position is not None:
        return _filter([r for r in rows if r["position_id"] == int(position)], cls, None, None)
    lo, hi = _stamp(args[0]), _stamp(args[1])
    return _filter([r for r in rows if lo <= r[time_key] <= hi], cls, None, None)


def history_orders_get(*args: Any, group: str | None = None, ticket: int | None = None,
                       position: int | None = None) -> tuple | None:
    if not _up("history_orders_get"):
        return None
    return _history(_B.hist_orders, TradeOrder, "time_done", args, ticket, position)


def history_deals_get(*args: Any, group: str | None = None, ticket: int | None = None,
                      position: int | None = None) -> tuple | None:
    if not _up("history_deals_get"):
        return None
    return _history(_B.deals, TradeDeal, "time", args, ticket, position)


def order_check(request: dict) -> OrderCheckResult | None:
    if not _up("order_check"):
        return None
    return _B.order_check(request)


def order_send(request: dict) -> OrderSendResult | None:
    if not _B.initialized:
        _B._last_error = (-10004, "No IPC connection")
        return None
    return _B.order_send(request)
