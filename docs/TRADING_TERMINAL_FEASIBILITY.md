# TRADING TERMINAL — feasibility, design and rollback (5.306, 29 Dec 2026)

Shyam's specification asked for this review before the build ("Investigate the supported MT5 integration method
first"). It is short on purpose. The wire formats are in `docs/TRADING_TERMINAL_CONTRACT.md`; the install steps for
the Windows side are in `agents/terminal_bridge/README.md`.

**What was SEEN and what was not.** Everything below marked SEEN was run in the build container: the platform's own
code, a browser, and the execution service against a stand-in for MetaTrader 5 (`fake_mt5.py`). **No real MetaTrader 5
terminal and no broker was reached from the build container. Every statement about how a real terminal or IC Markets
behaves is from MetaQuotes' published documentation of the `MetaTrader5` Python package and is NOT SEEN here.** The
first run on the Windows box is the test of those statements, and it is on a DEMO account.

## 1. How can a web page trade an MT5 account? The four ways

| Way | What it is | Verdict |
|---|---|---|
| **A. `MetaTrader5` Python package beside a terminal on Windows** | MetaQuotes' own package. It talks to a terminal installed on the same Windows machine; the terminal holds the broker session. | **CHOSEN.** Official, free, no third party sees the password, and the Windows box already runs MT5. One terminal folder per account. |
| B. A cloud relay (MetaApi and similar) | A company runs the terminals; you give it the login and password and call its REST API. | REFUSED. The password leaves his hands and every order passes through a third party. Monthly cost per account. |
| C. Manager / Gateway API | The broker-side API of the MT5 server. | NOT AVAILABLE. It is licensed to brokers, not to their clients. |
| D. The broker's web terminal, driven by a script | Automating the browser page. | REFUSED. Unsupported, breaks at every page change, and usually against the broker's terms. |
| (E. An Expert Advisor inside the terminal that polls the platform) | MQL5 code with `WebRequest`. | Kept as the fallback if A fails on the box. More to maintain: the EA must be attached to a chart of every terminal, and MQL5 is harder to test. |

**Limits of way A, known before the build:** Windows only; the package attaches to ONE terminal per Python process
(so the service starts one worker process per account); the terminal must be allowed to trade ("Algo Trading" button
of that terminal and the account's own permission); a broker may refuse automated trading on an account type. Each is
reported by the service as a refusal with its reason, never worked around.

## 2. The design in one picture

```
 browser ──HTTPS──► platform (Linux box)  ◄──HTTPS, outbound only── execution service (Windows box) ──► its OWN MT5 terminals
   seals the           stores intents,          asks every second:          one portable terminal folder
   password            judges risk,             "anything for me?"          per connected account
                       shows broker truth       reports what the broker said
```

- **The platform never connects to a broker and never opens a port to Windows.** It writes an intent row; the
  execution service fetches it, sends it, and reports the broker's own answer. A page shows "confirmed" only from that
  answer (`CONFIRMED`, `PARTIAL`, `REJECTED`, `NOT_EXECUTED`, `UNKNOWN`). `UNKNOWN` is never sent again: the service
  looks the order up at the broker by its tag (`SM<id>`) until it is known.
- **The password.** The browser seals it to the execution service's public key (ECDH P-256, HKDF-SHA256, AES-256-GCM)
  before it leaves the page. The platform stores the sealed text and cannot open it; an admin, a database copy or a
  log cannot either. The service's key is used only after an admin types the fingerprint the service printed on the
  Windows screen (two witnesses). "Revoke" deletes the sealed text on the platform and the session on the service.
- **The service keeps its hands off everything it did not make.** It starts terminals only from its own folder and
  refuses a path outside it. It never attaches to an MT5 that is already running. `C:\MT5_real`, the v7 install and
  the v18 install are not named in its code and cannot be reached by a setting.
- **DEMO only.** The account's mode is what the BROKER reports (`trade_mode`), not what the user ticked. Anything but
  demo is refused for every order kind on the platform, and again inside the service. No switch enables live trading;
  it is not built. A live account can be connected and WATCHED (positions, history), never traded.
- **Two switches**, both off after the update, each change in the audit log: `trading_terminal` (the pages) and
  `trading_terminal_execution` (order sending). The service has its own stop file as a third, local stop.
- **Algo OFF** stops NEW orders from strategies and nothing else: it closes nothing, cancels nothing, changes no stop.
  "Close all" and "Cancel all" are separate buttons with a typed confirmation. **Nothing ever blocks a way out**:
  close, cancel and modify pass through the emergency stop and every limit.
- **Risk** is judged on the platform before the intent is written and the hard limits again in the service. NOT KNOWN
  refuses (no quote, an old quote, no symbol rules). Volume is never raised: sizing by risk rounds DOWN and refuses
  under the broker's minimum.

## 3. What 5.306 contains, against the five phases of the specification

| Phase of the spec | In 5.306 | Not in 5.306 |
|---|---|---|
| 1. Account connection, account data, charts, market watch | Built. | Seen only against the stand-in. |
| 2. Manual trading | Built: market, the six pending kinds, modify, close, partial close, cancel, close all / cancel all; risk shown before sending. | Trailing stop; one-click trading. |
| 3. Algo ON/OFF, strategy permissions, risk controls | Built: master switch, emergency stop, per-strategy permissions and limits, the gate (`algo.propose`). | **No strategy is connected to the gate. Nothing can trade by itself in 5.306.** The seven strategy rows are permission records, as the spec says ("examples … not automatic authorisation to trade"). |
| 4. AI analysis, strategy performance, monitoring | Per-strategy and per-account numbers from the broker's own deals, with the Evidence Law label (n < 20 is luck). | AI proposals. An LLM never sits in the decision path (V7 plan); an AI proposal would enter the same gate as a strategy and wait for a human click. |
| 5. Live trading | **Not built.** | Needs his separate decision, a separate acceptance, and code that does not exist. |

## 4. Security and regulatory notes

- The platform now has a path that ends in an order. That path exists ONLY in `app/services/tt/`,
  `app/routers/trade_terminal.py` and `agents/terminal_bridge/`; a test fails if order code appears in the reporter,
  or if anything else calls the algo gate. The old read-only rule still holds for the rest of the platform.
- A stolen browser session can place a DEMO order within the user's own risk limits and nothing more: it cannot read
  a password, cannot raise a limit without the audit log, cannot reach another user's account (an admin is no
  exception), and cannot touch a live account.
- A stolen platform database holds sealed passwords that only the Windows service can open, and hashed service tokens.
- Trading his own accounts with his own software needs no licence. **Offering this terminal to other people who trade
  their own money through it is a different matter** (it may be a regulated service where they live, and the broker's
  terms on third-party tools apply). That question is his and a lawyer's before any second user gets a live account.

## 5. Bringing it to the boxes, and taking it away

1. **Linux box:** the update block U17 (new tables are made at start; no column of an existing table changes). After
   it, both switches are OFF and the three pages say "switched off". Nothing else behaves differently.
2. **Platform, by an admin:** switch the module on, enrol the execution service (a token is shown once).
3. **Windows box (his word first — it is a new service on the box that also runs the real-money terminal):** install
   a second, clean MT5 as the template, install the service, paste the token, read the fingerprint, type it on the
   platform. Steps: `agents/terminal_bridge/README.md`.
4. **First account:** a DEMO account; watch only. Then switch order sending on and send the smallest order by hand.

**Rollback, each step alone:** switch `trading_terminal_execution` off (orders stop at once, open positions stay with
their stops at the broker); switch `trading_terminal` off (the pages close); stop the Windows service (the terminals
it started close; positions stay at the broker); `git revert` of the 5.306 merge and one update block (the nine `tt_`
tables stay in the database untouched and unused — dropping them is a deletion and needs his word).
