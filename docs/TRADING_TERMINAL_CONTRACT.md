# TRADING TERMINAL — the wire contract (v5.306)

Two wires. The BROWSER talks to the platform (`/trading-terminal/...`, session cookie). The BRIDGE talks to the
platform (`/webhooks/tt/bridge/...`, bearer token). The browser never talks to the bridge, and only the bridge talks
to MetaTrader 5. Tables: `app/models/tt.py`. Why it is built this way: `docs/TRADING_TERMINAL_FEASIBILITY.md`.

Rules that hold on both wires:

- A value that is not known is `null`. Nothing is filled in, defaulted or carried forward to look like data.
- `time`, `time_msc`, `server_now`, bar times: the BROKER'S SERVER TIME as MetaTrader gives it (seconds). Shown as
  "server time", never converted. Everything named `*_at` or `now` is the platform's UTC clock (ISO 8601).
- `age_s` of a quote = seconds since the BRIDGE last saw that quote change, by its own stopwatch. `null` = not known yet.
- An order is a success only when its command reads `CONFIRMED` (or `PARTIAL`, with the filled volume).

## 1. Sealing the password (browser → bridge; the platform cannot open it)

- Bridge key: ECDH P-256. `public_key` = standard base64 of the 65-byte uncompressed point (`04 || X || Y`).
  `fingerprint` = lowercase hex SHA-256 of those 65 bytes (64 characters; shown as the first 32 in groups of 4).
- Seal: ephemeral P-256 key pair `e`. `shared` = ECDH(e.private, bridge.public) (32 bytes).
  `key` = HKDF-SHA256(ikm = shared, salt = e.public_raw(65) || bridge.public_raw(65), info = `signalmesh-tt-seal-v1`, 32 bytes).
  `nonce` = 12 random bytes. Plaintext = UTF-8 JSON `{"login":"<login>","server":"<server>","password":"<password>"}`.
  AAD = UTF-8 `tt1|<login>|<server>`. `ct` = AES-256-GCM(key, nonce, plaintext, AAD) with the 16-byte tag appended.
- `sealed` = `tt1.` + b64(e.public_raw) + `.` + b64(nonce) + `.` + b64(ct).
- The bridge opens it, and refuses it unless the `login` and `server` inside equal the account's own.

## 2. Bridge wire — `POST /webhooks/tt/bridge/<door>`, JSON, `Authorization: Bearer ttb_...`

HTTP 401 = the token is unknown or revoked: the bridge stops every worker and forgets every password.
HTTP 404 = the module is switched off on the platform: the bridge keeps what it has, sends nothing, asks again later.
A `result` for a command the platform does not hold for this bridge is answered 200 with `{"ok": false, "final": true}`:
nothing was stored and offering it again changes nothing.

### 2.1 `hello` (at start, then every 60 s)

Request `{version, host, public_key, simulated, python, mt5_package}`.
Reply `{ok, bridge_id, name, key_status, fingerprint, poll_s, now}`.
`key_status`: `confirmed` · `awaiting_confirmation` (first key, an admin has not compared it yet) ·
`changed_awaiting_confirmation` (a different key than the confirmed one: nothing is sealed to it yet).

### 2.2 `sync` (the supervisor, every `poll_s`)

Request `{workers: {"<account_id>": {alive, cred_revision, status, detail}}}` — what the supervisor knows of each
worker (`status` as in `conn.status` below, plus `no_terminal`, `seal_failed`).
Reply `{ok, now, accounts: [{id, login, server, broker, desired, cred_revision, sealed}]}`.
`desired`: `connected` | `disconnected`. `sealed` is `""` unless the account is wanted connected, holds a credential,
and that credential was sealed to THIS bridge's confirmed key. An account missing from the list = stop its worker.

### 2.3 `state` (one worker per account; every 1 s while `fast`, else every 4 s — under half of the 10 s "LIVE" window)

Request (every part except `account_id`, `cred_revision`, `seq`, `conn` may be left out when unchanged or not due):

```
{account_id, cred_revision, seq, full,
 conn: {status, detail, terminal_connected, trade_allowed, ping_ms},
 account: {login, trade_mode, name, server, company, currency, leverage, balance, equity, margin, margin_free,
           margin_level, profit, credit, trade_allowed, trade_expert},
 positions: [{ticket, identifier, symbol, type, volume, price_open, sl, tp, price_current, profit, swap, time,
              time_msc, magic, comment}],
 orders: [{ticket, symbol, type, state, volume_initial, volume_current, price_open, price_stoplimit, sl, tp,
           price_current, time_setup, time_expiration, type_time, magic, comment}],
 quotes: {"<symbol>": {bid, ask, last, time, time_msc, age_s, spread_points}},
 symbols: {"<symbol>": {digits, point, tick_size, tick_value, tick_value_loss, tick_value_profit, contract_size,
           volume_min, volume_max, volume_step, stops_level, freeze_level, filling_mode, expiration_mode,
           order_mode, trade_mode, currency_profit, currency_margin, margin_1lot_buy, margin_1lot_sell,
           description, path}},
 all_symbols: ["<name>", ...],
 bars: [{symbol, tf, bars: [[time, open, high, low, close, tick_volume], ...]}],
 deals: [{ticket, order, position_id, time, time_msc, type, entry, symbol, volume, price, profit, commission, swap,
          fee, magic, comment, reason}],
 hist_orders: [{ticket, position_id, time_setup, time_done, type, state, symbol, volume_initial, volume_current,
                price_open, price_stoplimit, sl, tp, magic, comment}],
 server_now}
```

- `conn.status`: `connecting` | `connected` | `login_failed` | `lost` | `error`. `full: true` = this message carries
  account, positions and orders read together (the reconciliation the platform waits for after a lost link).
- `account.trade_mode`: the broker's own number (0 demo, 1 contest, 2 real).
- position `type`: `BUY` | `SELL`. order `type`: `BUY_LIMIT` | `SELL_LIMIT` | `BUY_STOP` | `SELL_STOP` |
  `BUY_STOP_LIMIT` | `SELL_STOP_LIMIT`. deal `type`: `BUY` | `SELL` | `BALANCE` | `CREDIT` | `OTHER`;
  deal `entry`: `IN` | `OUT` | `INOUT` | `OUT_BY` | `""`.
- `margin_1lot_*`: `order_calc_margin` for one lot at the current price, or `null` when the broker gives none.
- `server_now`: the largest `time` among the quotes of this message, or `null`.
- timeframes: `M1 M5 M15 M30 H1 H4 D1 W1`. The newest bar of `bars` is the forming one.

Reply:

```
{ok, now, desired, cred_revision, fast, watch: ["<symbol>", ...], chart: {symbol, tf, count} | null,
 history_from, commands: [...], unresolved: [{id, tag, kind, symbol, ticket, sent_at}],
 tick_s: <seconds> | null, book: true | false}        (the last two since 5.317; an older bridge ignores them)
```

- `desired` not `connected`, or a `cred_revision` other than the worker's own: the worker logs out and ends.
- `watch`: the symbols to quote (and to send `symbols` rules for). Since 5.310 they are the BROKER'S names: a
  stored name the broker does not offer is replaced by the broker's own name for the same asset when
  `all_symbols` holds one (`US100` -> `USTEC`), and a list nobody edited is the old default plus the platform's
  assets (`app/services/tt/watch.py`). Before `all_symbols` has arrived the list goes out as stored. `chart`: the one chart a browser is looking at.
- `history_from`: server seconds; send deals and history orders from there (0 = the last 90 days).
- `commands`: handed out ONCE. `unresolved`: commands this bridge took earlier and never answered — look each up in
  the broker's orders, positions and history by its `tag` (the order comment) and send a `result`.

A command: `{id, tag, kind, symbol, side, order_type, volume, price, stoplimit, sl, tp, expire_minutes, deviation,
ticket, magic, comment, ttl_s}`.

| kind | meaning | fields used |
|---|---|---|
| `open` | market order | symbol, side, volume, sl, tp, deviation |
| `pending` | place a pending order | symbol, order_type, volume, price, stoplimit (stop-limit only: the limit price; `price` is the trigger), sl, tp, expire_minutes (`null` = good till cancelled; else server-time now + minutes) |
| `modify` | set SL / TP of a position | ticket, sl, tp (`null` = none) |
| `close` | close a position | ticket, volume (`null` = all of it; a number = partial) |
| `cancel` | remove a pending order | ticket |
| `modify_order` | change a pending order | ticket, price, stoplimit, sl, tp, expire_minutes |

`comment` is what goes on the broker's order (it begins with `tag` = `SM<id>`); `ttl_s`: do not send to the broker
when more than this many seconds passed, by the bridge's stopwatch, since the reply carrying the command arrived.

### 2.4 `result` (the worker, once per command; repeating it is harmless)

Request `{account_id, command_id, outcome, retcode, retcode_name, comment, order, deal, price, volume, bid, ask,
guard, latency_ms, request}`. Reply `{ok, status}`.

- `outcome`: `done` (10009 DONE, or 10008 PLACED for a pending order) · `partial` (10010; `volume` = what was
  filled) · `rejected` (the broker said no; `retcode`, `comment`) · `not_executed` (never sent, or proven absent at
  the broker; `guard` says why) · `unknown` (sent, no answer, not found yet).
- `guard`: `LIVE_ACCOUNT` · `TRADE_MODE_UNKNOWN` · `GLOBAL_STOP` · `MAX_LOT` · `NOT_CONNECTED` · `SYMBOL_UNKNOWN` ·
  `ORDER_CHECK` · `TOO_OLD` · `LOGIN_MISMATCH` · `NOT_FOUND_AT_BROKER` · `BAD_COMMAND`.
- `request`: what was sent to the broker, without any credential.

### 2.5 `tick` (5.317; the worker of bridge 1.1.0, between two `state` messages; DISPLAY only)

`POST /webhooks/tt/bridge/tick`. Sent only while the last `state` reply held a `chart` and a `tick_s`: every `tick_s`
seconds (held by the bridge between 0.1 and 1.0) inside the wait between two `state` messages. The `state` message,
its pace and its reply are what they were; **commands are handed out in the `state` reply only, a `tick` never keeps
the link LIVE (`last_sync_at` is the `state` message's), and nothing that checks or builds an order reads what a
`tick` stored** (`tests/test_tt_live_5317.py`).

Request `{account_id, cred_revision, n, symbol, tf, bars: [[time, o, h, l, c, v], [..]], tick: {bid, ask, last,
time, time_msc}, book: [["SELL"|"BUY", price, volume], ...], book_state: "none"}` — `bars`: the two newest bars of
the open chart exactly as the terminal gave them (broker server seconds; the last one is forming); `book`: only when
the `state` reply said `book: true` (the page's depth-of-market panel is open), at most 64 rows, asks from the
farthest down to the best, then bids from the best down; `book_state: "none"` = the terminal gave no book for this symbol.
Reply `{ok, tick_s}`. `ok: false` with `tick_s: null` = not stored (not this bridge's account, another credential,
not connected, or not the chart a page has open): the bridge sends none until a `state` reply names a pace again.
A row that is not a bar (high under low, a text for a price, no time) is dropped, never mended. A `tick` that fails
or takes longer than its own pace: the bridge sends none for 30 s.

## 3. Browser wire — `/trading-terminal/...`, session cookie, JSON

Every `POST` carries `Content-Type: application/json` and the header `X-TT: 1`. A refusal is HTTP 200 with
`{"ok": false, "error": "<words for a person>"}` unless stated; 404 = the module is off; 403 = not this user's.

### 3.1 Reads

`GET /trading-terminal/accounts.json` → `{accounts: [ACCOUNT], flags, bridges: [BRIDGE], is_admin}`

`GET /trading-terminal/state.json?account=<id>` →

```
{now, flags: {module, execution, simulated},
 account: ACCOUNT,
 info: {balance, equity, margin, margin_free, margin_level, profit, credit, leverage, currency, age_s} | null,
 day: {server_day, closed_pnl, floating_pnl, total_pnl, trades} ,
 positions: [...] | null, positions_age_s, orders: [...] | null, orders_age_s,
 quotes: {"<symbol>": {bid, ask, spread_points, age_s, time, digits}}, quotes_age_s,
 symbols: {"<symbol>": SPEC}, watch: ["<symbol>"], watch_auto, watch_not_offered: ["<platform asset>"], all_symbols_n, server_now,
 commands: [COMMAND]   (newest 30),
 risk: RISK}
```

`ACCOUNT` = `{id, label, broker, server, login, claimed_type, desired, conn_status, conn_detail, link, link_age_s,
mode, can_trade, cannot_trade_reason, algo_on, emergency_stop, emergency_reason, needs_reconcile, has_secret,
bridge_id, bridge_name, bridge_online, simulated, currency, last_sync_at}`

- `link`: `LIVE` (state newer than 10 s) · `STALE` · `OFFLINE` (wanted connected, no state for 60 s) ·
  `DISCONNECTED` (not wanted) · `NEVER`.
- `mode`: `DEMO` | `REAL` | `CONTEST` | `NOT KNOWN` — the BROKER'S word (`account.trade_mode`), never the user's.
- `can_trade`: true only when the module's execution flag is on, the link is LIVE, and the broker says DEMO.

`COMMAND` = `{id, client_id, kind, symbol, side, order_type, volume, price, stoplimit, sl, tp, expire_minutes, ticket,
source, strategy, status, status_detail, broker_retcode, broker_order, broker_deal, fill_price, fill_volume,
created_at, sent_at, done_at, risk}`

`RISK` (settings) = `{risk_pct_default, max_risk_pct, require_sl, max_daily_loss_pct, max_open_positions,
max_trades_per_day, max_margin_pct, max_spread_pct, max_spread_points: {"<symbol>": n}, max_deviation_points,
max_quote_age_s, duplicate_window_s}`

`GET /trading-terminal/symbols.json?account=<id>&q=<text>` → `{symbols: ["<name>", ...]}` (the broker's own list)

`GET /trading-terminal/bars.json?account=<id>&symbol=<s>&tf=<tf>` →
`{symbol, tf, bars: [[time, o, h, l, c, v], ...], age_s, waiting, time_is: "broker server time"}`
(`waiting: true` = asked of the bridge, nothing has arrived yet. Asking also tells the bridge which chart is open.)

`GET /trading-terminal/live.json?account=<id>&symbol=<s>&tf=<tf>[&book=1]` (5.317; the page asks every 250 ms) →
`{symbol, tf, src: "tick" | "state" | null, bars: [[time, o, h, l, c, v], ..] (at most 3, the newest end),
tick: {bid, ask, last, time, time_msc} | null, age_s, n, book: [[side, price, volume], ..] | null, book_state: "" |
"ok" | "none", book_age_s, time_is: "broker server time"}`. `src: "tick"` = a `tick` message not older than 3 s;
else `"state"` = the last two bars of the `state` message's own series with THEIR age (so a bridge older than 1.1.0
gives about one reading a second); `null` = neither. Every bar is the broker's, as the bridge read it: nothing is
built from quotes and nothing is filled in between two readings. Asking also tells the bridge which chart is open,
and `book=1` that the depth of market is wanted. The page draws an answer older than 3 s as nothing.

`GET /trading-terminal/history.json?account=<id>&tab=<deals|orders|account|journal|exposure>&days=<n>` →
`{tab, rows: [...], note}`. Rows: `deals` = TTDeal fields; `orders` = TTHistOrder fields; `account` = balance
operations and closed positions `{time, kind, symbol, volume, price_in, price_out, profit, commission, swap, net,
balance_after, position_id, strategy}`; `journal` = `{id, at, actor, kind, command_id, detail}`; `exposure` =
`{symbol, buy_volume, sell_volume, net_volume, positions, floating, margin_est}`.

`GET /trading-terminal/stats.json?account=<id>&days=<n>` → `{closed, wins, losses, win_rate, profit_factor,
net, gross_profit, gross_loss, avg_r, r_n, max_drawdown, max_drawdown_pct, label, by_strategy: [{strategy, closed,
win_rate, profit_factor, net}]}` (`label` = the Evidence Law's word for this n; a ratio that cannot be computed is `null`).

`GET /trading-terminal/strategies.json` → `{strategies: [STRATEGY], accounts: [{id, label, mode}], note}`

**5.318 — three reads that are NOT this module's.** While its SignalMesh tab is on the screen the page's browser asks
the MAIN TERMINAL (another container, another repository), same site and same login, GET only, once a minute:
`/terminal/api/terminal/early-move`, `/terminal/api/terminal/outlook?symbol=<asset>`,
`/terminal/api/terminal/decision?symbol=<asset>`, where `<asset>` is `news.json`'s `asset`. The answers are printed
and nothing else: no value of them reaches a ticket, a check, Algo or an order, and no Python of this module asks
the main Terminal anything. A failed read is NOT READ and removes the older answer. The shape of those answers is
the main Terminal's to change; a shape the page does not know is NOT SHOWN.

**5.319 — the Account Manager's steps after Connect add NO message.** They are drawn from `accounts.json` as it is
(`has_secret`, `bridge_online`, `desired`, `conn_status`, `conn_detail`, `link`, `link_age_s`, `mode`, `can_trade`,
`cannot_trade_reason`). `mode` carries the WORDS `NOT KNOWN` until the broker has answered: a page must not read
them as a mode. The account chooser's entry `+` is a link to `/accounts#connect`, never an account id.

### 3.2 Orders

`POST /trading-terminal/order/preview` and `POST /trading-terminal/order`, body:

```
{account, client_id, kind, symbol, side, order_type, volume, risk_pct, price, stoplimit, sl, tp, expire_minutes,
 ticket, deviation}
```

`kind` as in 2.3. `order_type`: `MARKET` or one of the six pending types. Give `volume`, or leave it `null` and
give `risk_pct` (then the volume is sized from the stop, rounded DOWN to the broker's step). `client_id` is made by
the browser once per click (a UUID); the same `client_id` twice returns the first command and places nothing new.

Reply `{ok, verdict, reasons: [{code, text, blocks}], calc, command}`:

- `verdict`: `ACCEPT` | `REFUSE`. `reasons` lists every check that failed (`blocks: true`) and every warning.
- `calc` = `{entry, volume, sl_distance, loss_per_lot, risk_money, risk_pct, reward_money, rr, margin,
  margin_pct_after, spread_points, spread_pct, quote_age_s, volume_for_risk, currency}`; a number that cannot be
  computed is `null` and has a reason.
- `preview` stores nothing. `order` stores the command either way: `REFUSED`, or `QUEUED` and on its way.

`POST /trading-terminal/bulk` `{account, client_id, action, confirm}` — `action`: `cancel_all_pending` (confirm
`CANCEL ALL`) | `close_all_positions` (confirm `CLOSE ALL`). Reply `{ok, batch, commands: [COMMAND]}`.
These are the ONLY doors that act on many orders, and nothing else calls them — not Algo OFF, not the emergency stop.

### 3.3 Account manager

- `POST /trading-terminal/accounts/add` `{label, broker, server, login, claimed_type, bridge_id, sealed, fp}` → `{ok, account}`
- `POST /trading-terminal/account/<id>/connect` · `/disconnect` → `{ok, account}`
- `POST /trading-terminal/account/<id>/secret` `{sealed, fp}` (a new password) → `{ok}`
- `POST /trading-terminal/account/<id>/revoke` (delete the stored credential; the bridge forgets it) → `{ok}`
- `POST /trading-terminal/account/<id>/archive` → `{ok}`
- `POST /trading-terminal/account/<id>/watch` `{symbols: [...]}` → `{ok, watch}`
- `POST /trading-terminal/account/<id>/risk` `{...RISK}` → `{ok, risk}` (audited)
- `POST /trading-terminal/account/<id>/algo` `{on}` → `{ok, algo_on}` (changes ONE flag; touches nothing at the broker)
- `POST /trading-terminal/account/<id>/emergency` `{on, reason}` → `{ok, emergency_stop}` (blocks NEW exposure only)
- `GET /trading-terminal/servers.json?broker=<name>` → `{servers: ["ICMarketsEU-Demo", ...], note}`
- `POST /trading-terminal/strategies/save` `STRATEGY` → `{ok, strategy}`

`BRIDGE` = `{id, name, public_key, fingerprint, key_confirmed, pending_fingerprint, online, last_seen_at, version,
host, simulated, revoked, accounts}`. `STRATEGY` = `{id, key, name, version, description, kind, symbols, timeframes,
account_ids, mode, algo_on, allow_buy, allow_sell, allow_demo, allow_live, max_risk_pct, max_daily_trades,
max_open_positions, max_daily_loss_pct, status, stats}`.

### 3.4 Admin only

- `POST /trading-terminal/bridges/new` `{name}` → `{ok, bridge, token}` (the token is shown this once)
- `POST /trading-terminal/bridges/<id>/confirm` `{fingerprint}` → `{ok}` (the admin typed what the bridge printed)
- `POST /trading-terminal/bridges/<id>/revoke` → `{ok}`
- `POST /trading-terminal/flags` `{key, on}` — `key`: `trading_terminal` | `trading_terminal_execution` → `{ok, flags}`

### 3.5 Pages

`/trading-terminal` (the terminal) · `/trading-terminal/accounts` (Account Manager, bridges) ·
`/trading-terminal/strategies` (Strategy Manager, risk settings).
