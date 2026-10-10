# SECURITY PASS — PLATFORM SIDE (Sniper-System, app.signalmesh.dev)

**Status: NOT SIGNED.** Written 2026-09-23 at v5.98 as the platform-side
equivalent of the bot's `docs/SECURITY_PASS_BOT_2026-09-23.md`, so that
Shyam's Phase-5 sign-off ("real accounts only after the user's separate
security pass and explicit sign-off", V7_SELF_DEPENDENCE_PLAN §4) covers
both sides. Verdicts are PASS / FAIL / UNKNOWN / NOT TESTED. UNKNOWN is
never PASS. Each UNKNOWN names the box paste that resolves it; the
result of that paste is what Shyam signs, not this file.

Scope: the platform container on vmi3221804 (`/srv/brotherbot`, Caddy →
uvicorn ×4, Postgres 16, Redis 7), its ingest surface (`/webhooks/brain/*`
from the bot box, `/api/v1/heartbeat/*` from the Windows reporters), the
dashboard, and the secrets that reach it. Out of scope: the bot box and
the Windows terminals (the bot's pass), TradingView.

## A. What the platform can and cannot do (Iron Rule 1)

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| A1 | No code path sends an order, a dispatch, or an instruction to an executor | PASS (by grep) · NOT TESTED (by fault injection) | No MT5, broker or executor client in `app/`; the reporter is read-only (`agents/mt5_reporter`, investor login, `positions_get`/`orders_get`/`history_deals_get` only). The Brother Developer sandbox refuses executor reach by ADR. |
| A2 | The live page never places; every order is Shyam's hand in MT5 | PASS | `/live` has no POST that reaches a broker; "NOT AN AUTOMATIC ORDER" on every Telegram. |
| A3 | An ingest secret leak can poison evidence but cannot trade | PASS (design) | `/webhooks/brain/*` write signals/candles/bias/news mirrors only. |

## B. Secrets

| # | Item | Verdict | Evidence / paste |
|---|------|---------|------------------|
| B1 | No secret committed | PASS | `.env`, `*.db` ignored; `git grep` for `bb_…` keys, bot tokens, `sk-…` returns nothing outside docs. |
| B2 | API keys stored hashed | PASS | `security.generate_api_key`: sha256, shown once, prefix kept. |
| B3 | OTP codes stored hashed, rate-limited, attempt-capped | PASS | `services/otp.py` (`hash_otp`), `otp_max_attempts`, `ratelimit("otp_send")`. |
| B4 | MT5 passwords encrypted at rest | PASS with note | `security.encrypt_secret` keyed from `BB_SECRET_KEY`; a leaked `.env` unlocks stored credentials. Recommended before real money: investor passwords only on the platform (the reporter needs nothing else). |
| B5 | Webhook secret compared constant-time | PASS | `hmac.compare_digest` in `routers/webhooks.py` and `api_v1.api_or_brain`. |
| B6 | Bridge key never in an error string | PASS | scrubbed in `services/bridge.py`, asserted by test. |
| B7 | **Secrets that have been through a chat window rotated** | **FAIL (1 of 3) — brain webhook secret ROTATED 2026-09-24 14:17 UTC, fingerprint 341d37cc77a6 on all three files, witnessed by an accepted bias push; bridge key and the two reporter keys remain** | The bot side rotated the v7↔bridge key on 2026-09-24 (its own list). Whether `BB_BRAIN_WEBHOOK_SECRET` (the value the posters send) was rotated is UNKNOWN: the platform `.env` was not edited and ingest kept working, which is what an unrotated value looks like. Fingerprint paste in OPEN_ITEMS settles it. Remaining regardless: the chart-feed bridge key, the two reporter API keys. |
| B8 | Seeded default passwords not live | **PASS (2026-09-24)** — superadmin non-default; demo user rotated by G-1, then rotated again after the value reached chat | `scripts/seed.py` creates `+10000000000 / admin1234` and `+10000000001 / demo1234`; DEPLOYMENT.md runs the seed once on the box. Paste (vmi3221804): see §G-1. If it prints `DEFAULT PASSWORD STILL VALID: True`, that is a FAIL and the password changes the same minute. |
| B9 | `.env` file permissions on the box | UNKNOWN | Paste §G-2. |
| B10 | `BB_SECRET_KEY` is not the dev default | PASS (2026-09-24, status paste) | Paste §G-2 (checks the name, never prints the value). |

## C. Sessions, browser, admin

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| C1 | Session cookie HttpOnly + SameSite=Lax | PASS | `routers/auth.py`, `routers/admin.py`. |
| C2 | Session cookie Secure | **PASS (v5.98; cookie_secure=True on the box, 2026-09-24)** | Was unset: a plain-HTTP request would carry the session. `BB_COOKIE_SECURE` default true. Verify after deploy: §G-3. |
| C3 | CSRF: state-changing browser requests must come from our origin | PASS | `main.csrf_origin_check`. |
| C4 | Login/register rate limits and lockout | PASS | `ratelimit.allow("login")`, `is_locked("login_fail")`, `allow("register")`. |
| C5 | Admin routes require the admin role | PASS | every `routers/admin.py` route depends on `deps.admin_user`; impersonation audited, cannot target another admin. |
| C6 | Open-redirect on login `next` | PASS | `safe_next` honours local paths only. |
| C7 | HSTS / TLS config at the edge | UNKNOWN | Caddy terminates TLS (`docker-compose.yml`); HSTS not verified from here. Paste §G-4. |

## D. Ingest and API keys

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| D1 | API keys scoped: read vs write; write touches the owner's OWN accounts only | PASS | `deps.api_key_auth`, `api_user_write`; heartbeat routes look the account up by `(user_id, login)`. |
| D2 | No API key can create or alter signals | PASS | none of `/api/v1` writes `Signal`. |
| D3 | Candle ingest reports what it stored (two witnesses) | PASS | `upsert_candles_report` counts returned to the reporter. |
| D4 | Key issue/revoke audited | PASS | `api_key_created` / `api_key_revoked` audit rows. |
| D5 | Two reporter users each hold their own WRITE key | UNKNOWN until rotation | Steps in OPEN_ITEMS. |

## E. Risk numbers and audit (Iron Rule 3)

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| E1 | Risk limits / emergency stop changes audited with actor | PASS | `settings_bot.py`: `risk_change` audit on every change, engage and release. |
| E2 | Lots (real) never from memory | PASS (v5.98) | `instrument_specs` table; no row → NOT SIZED. Witnessed rows for ICMarketsEU-Demo need the §G-5 paste until the 1.9.0 reporter runs. |
| E3 | Money numbers from the database, not templates | PASS | balance from `MT5Account`, risk % disclosed as a setting. |

## F. Container, data, recovery

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| F1 | App runs as non-root | PASS | `Dockerfile`: `USER brotherbot`. |
| F2 | Postgres/Redis not published to the host network | PASS (compose) | only Caddy publishes 80/443. |
| F3 | Nightly backup running, 14-day retention, copied off-box | UNKNOWN | documented in DEPLOYMENT §7; paste §G-6 shows the newest dump and its age. Off-box copy: Shyam's word. |
| F4 | Dependencies pinned | PASS | `requirements.txt`; no CVE scan run (NOT TESTED). |
| F5 | Logs carry no secrets | PASS (by grep) | the only secret-adjacent log line says "token undecryptable", never the token. Webhook payload log stores brain payloads (no credentials by contract). |

## G. Pastes that turn UNKNOWN into a verdict (vmi3221804, one per step)

G-1 seeded passwords — correct output ends with two `False` lines:
```
cd /srv/brotherbot && docker compose exec app python -c "
from app.database import SessionLocal; from app.models.user import User; from app.security import verify_password
db=SessionLocal()
for phone,pw in (('+10000000000','admin1234'),('+10000000001','demo1234')):
    u=db.query(User).filter_by(phone=phone).first(); print(phone, 'exists:', bool(u), 'DEFAULT PASSWORD STILL VALID:', bool(u and verify_password(pw, u.password_hash)))"
```
G-2 env file — correct output: `-rw------- 1 root root` (or the deploy user) and `secret_key_is_default: False`:
```
cd /srv/brotherbot && ls -l .env && docker compose exec app python -c "from app.config import get_settings as g; s=g(); print('secret_key_is_default:', s.secret_key=='dev-only-secret-change-me', 'brain_secret_is_default:', s.brain_webhook_secret=='dev-brain-secret', 'cookie_secure:', s.cookie_secure)"
```
G-3 cookie flags after the v5.98 deploy — correct output contains `HttpOnly` and `Secure`:
```
cd /srv/brotherbot && curl -s -o /dev/null -D - -X POST https://app.signalmesh.dev/login -d 'phone=+10000000009&password=wrong' | grep -i "set-cookie" || echo "no cookie on a failed login — try a real login from the browser and read the cookie flags in devtools"
```
G-4 HSTS — correct output contains `strict-transport-security`:
```
curl -s -D - -o /dev/null https://app.signalmesh.dev/ | grep -i "strict-transport-security\|server:"
```
G-5 witnessed instrument specs (bot session relay 2026-09-23) — correct output: nine `recorded` lines:
```
cd /srv/brotherbot && docker compose exec app python -m scripts.instrument_specs record --server ICMarketsEU-Demo --source "ICMarketsEU-Demo symbol spec, probe relayed by the bot session 2026-09-23 (brother-developer 7ffaa7f)" GOLD=100:0.01:0.01:USD:XAUUSD SILVER=1000:0.01:0.01:USD:XAGUSD US30=1:0.1:0.1:USD:US30 US100=1:0.1:0.1:USD:USTEC BTC=1:0.01:0.01:USD:BTCUSD ETH=1:0.01:0.01:USD:ETHUSD EURUSD=100000:0.01:0.01:USD:EURUSD USDJPY=100000:0.01:0.01:JPY:USDJPY OIL=100:0.5:0.5:USD:XTIUSD
```
G-6 backups — correct output: a dump younger than 24 h:
```
cd /srv/brotherbot && ls -lt backups/ | head -3
```

## Cross-side facts from the bot's paste (2026-09-23 21:51 UTC, judged in the bot's pass)

Recorded here so the joint sign-off sees both halves on one page: v7 →
bridge scheme **http**; brain → executor scheme **http**;
`BRAIN_REQUIRE_SECRET` **empty**; nginx geo/allow lines 1; nginx
`X-Webhook-Secret` lines **0**. These are the bot side's B-class
findings; the platform's ingest is unaffected by them but the evidence
tables it fills are only as trustworthy as the brain's own gate.

## Sign-off

Not signed. Signature line for Shyam, to be completed only after B7 is
done (all three secrets rotated, old ones revoked), B8 prints False
twice, and G-2/G-3/G-4/G-6 read as their correct outputs:

    Platform security pass reviewed and accepted: ____________  date ________
