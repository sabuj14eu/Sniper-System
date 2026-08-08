# Service Architecture Audit — 2026-08-08

Scope: audit only. No trading logic changed. Sources: this repo's configs
and tests, the v7 repo (read-only clone: `sniper-bot.service`,
`gunicorn.conf.py`, `bot.py`, `sniper_executor.py`, `learning/platform_mirror.py`),
the live Service Map / Data Health pages, and the operator's console
transcripts. Items only provable at runtime are marked NEEDS FURTHER AUDIT
with the exact command to close them.

Verdict legend: 🟢 SAFE/VERIFIED · 🟠 CONFIRMED PROBLEM · 🔵 HISTORICAL/HARMLESS
· ⚪ NOT MONITORED · 🟡 NEEDS FURTHER AUDIT

## Priority 2 — Bot isolation (config-level proof)

The two bots CANNOT cross-execute, for three independent reasons:

1. **v7's only execution path is pinned.** `bot.py` never talks to MT5; it
   POSTs to `EXECUTOR_URL` (env) → `sniper_executor.py` (Flask, VPS
   port 5001) → `mt5.initialize(path=V7_MT5_PATH)` where `V7_MT5_PATH` is
   HARD-CODED to v7's own terminal install ("v7 owns its OWN terminal —
   prevents grabbing v18's terminal/account" — comment in the file). An MT5
   terminal holds exactly one login → v7 can only ever trade the account
   its terminal is logged into (52834417).
2. **No cross-credentials exist.** The v7 repo contains no credentials or
   config for 52901228; account passwords live per-terminal, not shared.
3. **The platform cannot execute at all** (Iron Rule 1, enforced by the
   test suite): mirrors are one-way, the reporter is read-only, Quant Lab
   has no execution surface.

Residual runtime check (🟡): confirm on the VPS that exactly one executor
process runs per terminal and that v18's executor uses a DIFFERENT install
path than `C:\Program Files\MetaTrader 5 IC Markets EU\` — see commands
below.

## Priority 1 — Duplicate 52901228 registration (🟠 → fix)

The duplicate is under a DIFFERENT platform user (that's why /mt5 shows one
row — not a display bug). The user-facing Delete does a bare row delete and
would trip the `trades.account_id` / `copier_links` foreign keys if
history references the stale row. Safe cleanup (reassign history, then
delete), on Contabo:

```bash
cd /srv/brotherbot
docker compose exec -T db psql -U brotherbot -d brotherbot -c \
 "SELECT id,user_id,account_name,status,last_heartbeat_at FROM mt5_accounts WHERE login='52901228' ORDER BY last_heartbeat_at DESC NULLS LAST;"
# KEEP = the id with the fresh heartbeat; STALE = the ~13-day-old one. Then:
docker compose exec -T db psql -U brotherbot -d brotherbot -c \
 "UPDATE trades SET account_id=KEEP_ID WHERE account_id=STALE_ID;
  UPDATE copier_links SET master_account_id=KEEP_ID WHERE master_account_id=STALE_ID;
  UPDATE copier_links SET slave_account_id=KEEP_ID WHERE slave_account_id=STALE_ID;
  DELETE FROM mt5_accounts WHERE id=STALE_ID;
  SELECT count(*) AS remaining FROM mt5_accounts WHERE login='52901228';"
# remaining must be 1; the Service Map conflict line disappears on reload.
```

## Priority 3 — Duplicate/conflicting services

Platform (from code): ONE scheduler (in-app sweeper), ONE webhook consumer
(`webhooks.py`), ONE signal processor per stream, zero executors — 🟢.
v7 box (from configs): ONE systemd unit, gunicorn `workers=1` BY DESIGN — 🟢.
Runtime sweep to close the remaining 🟡 (old installations, stray
processes):

```bash
# Contabo — expect: 1 sniper-bot.service, 4 compose containers, nothing stray
systemctl list-units --type=service --state=running | grep -iE "sniper|brother|bot|gunicorn"
docker compose -f /srv/brotherbot/docker-compose.yml ps
ps aux | grep -E "gunicorn|python" | grep -v grep
crontab -l 2>/dev/null; ls /etc/cron.d/ 2>/dev/null
```
```powershell
# VPS — expect: reporter task(s) + one v7 executor; ZERO nssm services
schtasks /query /fo LIST | findstr /i "brother sniper reporter executor"
tasklist /v | findstr /i "python"
sc query state= all | findstr /i "nssm brother sniper"
```
The Data Health page shows BOTH logins heartbeating "0m ago" → TWO reporter
processes exist (one per terminal). That is a valid design (each account's
balance/equity needs reporting) — the runtime sweep should confirm exactly
two, and identify what launches the second one.

## Priority 4 — Candle sources (🔵 today, canonicalize going forward)

Verified from code + tests: ingest is idempotent (unique
`symbol/tf/ts` upsert), provenance recorded per row (`candles.source`),
last-writer-wins, closed-bars-only, future-ts rejected. Both reporters push
candles because `BB_PUSH_CANDLES=1` is MACHINE-level env shared by both.
Same broker → same bars → harmless, but canonical-source discipline says
one pusher.

**Canonical source going forward: `mt5:52834417` for ALL symbols** (it ran
the 10k backfills). The 52901228 reporter should become heartbeat-only: in
whatever launches it (its .bat or task action), add `set BB_PUSH_CANDLES=0`
before the python line — per-process override beats machine env. Historical
dual-source rows stay (append-only; not provably wrong).

## Priority 5 — Monitoring truth

Already enforced in code: 🟢 requires a heartbeat or mirrored stream;
caddy/redis/TradingView show ⚪ NOT MONITORED / NOT CONSUMED; "process
exists" and "HTTPS reachable" are never converted to health. Broker
connectivity truth = executor/reporter heartbeats only.

## Priority 6 — NSSM

Removed 2026-08-08 (service deleted after SERVICE_PAUSED; Session 0 cannot
attach to desktop MT5). Tombstoned on the Service Map: **never reinstall**.

## Additional findings from this audit

- 🟠 **Both MT5 accounts are stored with TRADING passwords** (visible on
  /mt5). The platform only reads; re-save both with INVESTOR passwords to
  cut blast radius. Constitution already recommends this.
- 🟠 **API key `bb_yems…` repeatedly exposed in chat** and was written into
  the (now removed) NSSM config. Revoke → new key → machine env → restart
  reporter task(s).

## Master table

| SERVICE | OWNER | SERVER | PURPOSE | DEPENDS | STATUS | EVIDENCE | CONFLICT | ACTION |
|---|---|---|---|---|---|---|---|---|
| app (FastAPI) | platform | Contabo | dashboard, mirrors, research | db | 🟢 UP | serves pages; 91 tests | — | keep |
| db (Postgres 16) | shared | Contabo | persistent truth | — | 🟢 UP | own queries | — | keep; nightly pg_dump |
| redis | platform | Contabo | reserved | — | ⚪ NOT CONSUMED | none claimed | — | keep idle |
| caddy | platform | Contabo | TLS proxy | app | ⚪ NOT MONITORED | HTTPS ≠ health | — | external cert watch |
| sweeper | platform | Contabo | alerts, stops, outcomes | app+db | 🟢 UP | in-app; outcomes advance | — | keep |
| sniper-bot.service (v7 brain) | v7 ONLY | Contabo | decisions (XTB feed) | XTB, .env | 🟢 PRODUCING | mirrored decision 0m | — | keep |
| v7 platform mirror | v7 ONLY | Contabo | one-way copy | sniper-bot | 🟢 | stream IS the check | — | keep |
| sniper_executor.py (v7) | v7 ONLY | VPS :5001 | MT5 orders 52834417 | pinned terminal | 🟡 RUNTIME CHECK | trades on account; path pinned | — | tasklist confirm |
| v18 council brain | v18 ONLY | Contabo | AI council | TV webhooks | 🟢 PRODUCING | mirrored signal 0m | — | keep |
| v18 executor | v18 ONLY | VPS | MT5 orders 52901228 | own terminal | 🟡 RUNTIME CHECK | account trades/heartbeat | — | confirm separate path |
| reporter → 52834417 | shared read-only | VPS | heartbeat + candles | terminal, env | 🟢 UP | heartbeat 0m | — | CANONICAL candle source |
| reporter → 52901228 | shared read-only | VPS | heartbeat | 2nd terminal | 🟢 UP | heartbeat 0m | dual candle push | set BB_PUSH_CANDLES=0 |
| scheduled task(s) | — | VPS | launchers | machine env | 🟡 RUNTIME CHECK | 1 task seen, 2 reporters live | identify 2nd launcher | schtasks audit |
| NSSM | — | VPS | removed | — | 🟢 REMOVED | tombstone | — | never reinstall |
| TradingView Pine | v18 | TV cloud | signal source | — | ⚪ NOT MONITORED | inferred via mirror | — | keep |

## Conflict table

| CONFLICT | SEVERITY | PROOF | FIX | RESULT |
|---|---|---|---|---|
| Duplicate 52901228 registration | 🟠 CONFIRMED (low risk) | Map: 2 rows; one heartbeat 13d old | SQL above (reassign→delete) | exactly 1 registration |
| Trading passwords stored | 🟠 CONFIRMED (security) | /mt5 shows "trading password" ×2 | re-save with investor passwords | read-only credentials |
| Leaked API key | 🟠 CONFIRMED (security) | pasted in chat; ex-NSSM config | revoke, rotate, machine env, restart | dead key |
| Dual candle sources (ongoing) | 🔵 HARMLESS today | 2 sources/feed; idempotent upserts proven by tests | 52901228 → BB_PUSH_CANDLES=0 | one canonical source |
| Two reporters running | 🟢 intended (1/account) · 🟡 confirm launcher | both heartbeats 0m | schtasks/tasklist sweep | documented launchers |
| v7↔v18 cross-execution | 🟢 SAFE at config level | pinned terminal paths; no cross-credentials; platform can't execute | runtime ps confirm | isolation proven |
| Duplicate schedulers/consumers | 🟢 SAFE on platform · 🟡 boxes | code audit (one sweeper, one ingest) | runtime sweep above | confirmed clean |
