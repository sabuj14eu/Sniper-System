# PLATFORM-SIDE ENGINEERING AUDIT — 2026-09-01

Full-code audit of `Sniper-System` (ingest path, reporter agent, candle
audit, quant lab, auth/admin, freshness services), including dynamic probes
against a running app and a full test run (`pytest -q` → **596 passed**).
Every item carries file:line evidence and is labeled FACT (verified, most
reproduced live) or HYPOTHESIS. This list is FOR THE PLATFORM/UI-SIDE AGENT.
The bot-side agent has its own list in
`brother_sniper_v7/docs/AUDIT_2026-09-01_BOT_SIDE.md` (same doc mirrored in
`brother-brain-v2/docs/`).

Severity: P0 = data-corruption / security / feed-stalling · P1 = wrong
behavior · P2 = minor but real.

Constitution claims verified TRUE (no action): two-witness clock enforcement
in `mt5_reporter.detect_broker_offset`; `upsert_candles_report` count
round-trip; `candle_audit.season_check`/`grid_check` + conservative purge
gate; `desk.distance_confounders`; OTP/API keys hashed; MT5 passwords
encrypted; all `/admin` routes gated; raw_payload stored verbatim;
candle upsert race-safe; forming/future bars rejected; freshness gates
(bias, news UNKNOWN, planner, weekend clock) correct; every template
target exists; seed matches models.

---

## P1 — wrong behavior / feed-stalling

**1 (FACT, reproduced) `/webhooks/brain/bias` 500s on a non-numeric
`confidence`** — `app/routers/webhooks.py:617`:
`float(item.get("confidence") or 0)` with no try/except (unlike
`trend_strength` at 611-615). One malformed item crashes the WHOLE batch,
and the sender halts on non-2xx → stalls the entire bias feed.

**2 (FACT, reproduced) A spread-only bias post for a NEW symbol invents a
fresh directional bias** — `app/routers/webhooks.py:606,626-627`: on a
freshly created `MarketBias` row the Python column defaults aren't applied
yet, so `str(item.get("trend", bias.trend))` stores the literal string
`"None"`; `regime_of()` → "BEAR TREND", and `workspace.py:118-119` /
`scanner.py:187-188` render a SELL ZONE because `"None" != "neutral"`. The
new row's `updated_at` default stamps now → passes `bias_freshness` as LIVE
for 24h. Same `str(None)` class as the v4.20 symbol fix; direct Freshness-Law
violation ("UNKNOWN ≠ any direction"). The v4.55 spread-sampler guard
protects existing rows but NOT new ones.

**3 (FACT code / overlap HYPOTHESIS) Trade→signal attribution is wiped by
every reporter heartbeat** — `app/routers/api_v1.py:165`:
`trade.signal_id = sig.id if sig else None` runs unconditionally on every
`/heartbeat/trade` upsert; the reporter never sends `signal_id`
(`mt5_reporter.py:421-448,477-490`) and re-posts every open position every
60s → an executor-linked trade loses its signal link within one cycle and
the `mt5_execution` SignalEvent timeline stops accruing. Fix: only
overwrite when the incoming report actually carries an attribution.

**4 (FACT) Admin "resend verification code" issues a code that can never be
verified** — `app/routers/admin.py:181` issues purpose `"verify_email"`, but
the only consumer `POST /verify` checks purpose `"register"`
(`app/routers/auth.py:182`). No path verifies `"verify_email"` (grepped).
The v4.92 remedy is dead on arrival.

**5 (FACT) Telegram fan-out blocks the event loop inside the signal
webhook** — `app/routers/webhooks.py:305-315` → `app/services/notify.py:16-26`:
sync `httpx.post`, 10s timeout, sequential per recipient, inside an
`async def`. One Telegram slowdown holds the loop `10s × N users` → sender
timeouts → the documented "sender halts" failure. Move to background task /
async client with a small pool.

**6 (HYPOTHESIS, depends on prod .env) Default webhook secret with no
production guard** — `app/config.py:45` `"dev-brain-secret"`; nothing
refuses to start in production with the default. If unset in prod, the
entire mirror ingest is writable by anyone reading this public default.
Add a startup refusal when secret==default and env==production.

## P2 — crashes / security hardening

**7 (FACT, reproduced)** `/bot/save` 500 on malformed numeric form input —
`app/routers/settings_bot.py:58-64` (`float(form.get(...))`, no
validation; the `/risk/save` sibling with typed `Form(...)` correctly 422s).

**8 (FACT)** `?page=0` → negative SQL OFFSET → 500 on Postgres —
`app/routers/workspace.py:512`, `app/routers/trading.py:38,58`. Invisible in
tests because SQLite tolerates it; prod is postgres:16.

**9 (FACT, reproduced)** Open redirect after login — `app/routers/auth.py:70`
uses `next` unvalidated → `Location: https://evil.example/phish`. Restrict
to relative paths.

**10 (FACT, reproduced)** Millisecond epochs silently drop `event_time` —
`app/routers/webhooks.py:109`: `parse_event_ts` accepts only second-scale;
ms-epoch raises, is swallowed, stores None (and `:299-300` then skips
historical `created_at`). NOTE: Pine's `fired_at` IS epoch-ms — once the
brain mirror starts forwarding it (bot-side item C3/C6), this parser must
accept ms and read the `fired_at` key.

**11 (FACT)** Rate limiter is per-process but the Dockerfile runs
`--workers 4` — `app/services/ratelimit.py:1-13`: login/OTP limits and the
lockout are 4× looser and non-deterministic.

**12 (FACT)** Admin temp password travels in a redirect query string —
`app/routers/admin.py:157,196` → Caddy access logs + browser history.
Iron Rule 4 tension.

**13 (FACT)** Session `last_seen_at` update rolled back on read-only
requests — `app/deps.py:36`: `get_db` never commits, `close()` discards →
`sessions_active` gauge (`main.py:242-243`) runs on stale data.

**14 (FACT, probed)** `/api/v1/heartbeat/candles` silently truncates >500
candles and misreports `received` — `app/routers/api_v1.py:266`
(`batch.candles[:500]`), while the webhook twin has NO cap (600 stored in
probe). Two ingest doors, two contracts — violates "the receiver says what
it stored". Either reject >500 loudly or store all and report truly.

**15 (FACT code)** `validate_broker_tz` feeds a naive-UTC datetime to
`ZoneInfo.utcoffset()` — `agents/mt5_reporter/mt5_reporter.py:253`: within
~2-3h of an EET/EEST switch the expected offset can be computed on the wrong
side → spurious REFUSING-TO-RUN or a false pass exactly when it matters.
(HYPOTHESIS: `history_deals_get(since_utc, now_utc)` at 454-455 — MT5 reads
bounds in server time, shifting the 7-day window by the broker offset.)

**16 (FACT)** Password reset does not revoke existing sessions
(`app/routers/auth.py:288-307`); and `forgot_reset` burns the OTP before the
`len<8` check (`:298` marks used → `:300` fails → user needs a fresh code).

**17 (FACT)** Session cookies lack `secure=True` —
`app/routers/auth.py:71-77`, `app/routers/admin.py:212`.

**18 (FACT)** `/metrics` unauthenticated — `app/main.py:228-255` exposes
user counts, active sessions, webhook error totals publicly.

## P2 — Quant Lab Law enforcement gaps

**19 (FACT)** Model Lab's test slice re-arms on every retrain —
`app/services/modellab.py:74-84,147-185`: the Factory enforces the one-shot
holdout (`factory.py:221-248`) but `train_model` can re-run indefinitely,
re-reading the same chronological test slice with `metrics["test"]` shown
each time. The FINAL-HOLDOUT law covers the Model Lab too — add the same
one-shot flag.

**20 (FACT)** `confirm_holdout` evaluates a DIFFERENT slice than was
reserved — `app/services/factory.py:228-229` (also cross_market:262,
ablation:289): the 80/20 cut is recomputed from CURRENT candles at click
time, not the dataset frozen at `run_experiment`. Forward-only so no
search-leak, but the one-shot verdict is not reproducible and the bars
between old and new cut are never evaluated. Freeze the dataset id/cut at
run time.

**21 (FACT, minor)** Strategy-Lab leaderboard ranks on a re-armable "OOS" —
`app/routers/workspace.py:540-583` + `app/routers/strategy_lab.py:91-149`:
manual iteration re-runs `walk_forward`'s last-20% on every try and
`_strategy_leaderboard` ranks on it without the Factory's selection-bias
disclosure — a hand-iterating user can dredge the OOS segment. (200-candle
floor and closed-candles-only verified enforced everywhere.)

## Cross-contract items landing on the platform side
(the emitting half is on the bot-side list, section C)

- **X1** When the brain mirror starts forwarding `tf` (Pine vocabulary
  "15"/"60"/"240"/"D"), normalize to the platform canon ("15m"/"1h"/"4h"/
  "1d", `market_time.py:71-72`) at ingest — today `Signal.tf=""` for the
  whole v18 stream.
- **X2** `parse_event_ts`: accept epoch-ms and read `fired_at` (see #10).
- **X3** `Signal.reason` is always "" for v18 rows because the mirror sends
  `rejection_reason`/`rejected_by` while `webhooks.py:224` reads `reason` —
  read the existing keys as fallback (display already survives via
  raw_payload, but the indexed column is dead).
- **X4** `pair_signals` joins on pine_id WITHOUT a symbol check
  (`fingerprint.py:73-80`, unlike `opportunity.py:62`) — combined with
  Pine's symbol-less ids (bot-side C1), two symbols firing the same second
  pair as one two-lane row. Add the symbol guard.
- **X5** FALLBACK_ID acceptance watch (OPEN_ITEMS): the brain repo on
  GitHub does NOT contain the claimed adoption commit `6063676` — the watch
  is currently measuring code that isn't in git. Keep the watch, but the
  finding is real: report it (bot-side META 0.1).

---

## SUGGESTED ORDER OF WORK (platform side)

1. #1 + #2 — bias-feed stall and the fabricated "BEAR TREND" on new rows
   (Freshness-Law violations, live impact now).
2. #3 — stop wiping trade→signal attribution.
3. #5 — un-block the event loop in the signal webhook.
4. #9, #6, #18, #17 — cheap security hardening batch.
5. X1-X4 — coordinate with the bot side's mirror fix (their C3/C6) so tf,
   fired_at, reason land in one release pair.
6. #19/#20 — holdout law enforcement in Model Lab / Factory.
7. Remaining P2s.

Each fix: own branch, regression test first (`pytest -q` green before every
commit), CHANGELOG note per schema change, entry in docs/OPEN_ITEMS.md until
verified live.

---

## MILESTONE ACCEPTANCE + FREEZE (locked 2026-09-02, explicit user decision)

Complete only with recorded evidence of both chains — not "the page renders":
1. watcher → incident auto-opened → investigation → root cause + fix +
   tests written INTO the incident → visible in browser → human
   APPROVE/REJECT → real recovery → RESOLVED → audit trail preserved.
   INC-0001/2/3 (opened unattended 2026-09-02 21:57:32) ARE the acceptance
   test — work them through the UI; do not stage a fake fault.
2. live market data → source + timestamp + freshness → /brain-view →
   honest state. STALE/UNKNOWN never becomes a direction.
THEN 🧊 FREEZE: no new indicators, councils, autonomous trading logic, or
features. The system runs and collects evidence. PLAT-HOLDOUT-1 is the one
build item exempt (it enforces an existing law). FALLBACK_ID acceptance
watch: PASSED — engineering board, fallback_id 0/29, 2026-09-02.
