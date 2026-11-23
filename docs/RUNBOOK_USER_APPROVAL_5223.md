# RUNBOOK — 5.223: user approval, the account clean-up, Telegram, Brevo (written 2026-11-23)

Read `docs/CHANGELOG.md` 5.223 for what the release is. This file is how it goes onto the box. Every block is one
paste. Nothing below W1 is run until W1 has been pasted back and read (CLAUDE.md, LIVE BEFORE COMMAND): the ids,
the branch and the backup folder in the later blocks are what Shyam wrote on 2026-11-23 and what the handoff said
on 22 Nov — W1 is what makes them true today.

The ids to keep, as Shyam listed them on 2026-11-23:

| id | contact | name | role | note |
|---|---|---|---|---|
| 14 | sabuj14eu@gmail.com | ani | user | gets `full` page access in S4 (it is the account the MT5 rows and reporter keys were last seen under) |
| 4 | sabuj14@gmail.com | Shyam Sundar Datta | superadmin | |
| 3 | b.e.m.beats@gmail.com | BEMgers | user | standard pages |
| 2 | +10000000001 | Demo Trader | user | standard pages |
| 1 | +10000000000 | Platform Admin | superadmin | suspended today, and stays suspended: approving does not lift a suspension |

His first text said "three accounts"; the list he closed with has five rows. The five are used. Changing who has
`full` pages is one click per user afterwards (Admin → Users → the user → Set pages).

---

## W1 — WITNESS (read-only; changes nothing, sends no message)

Linux box: vmi3221804

```
cd /srv/brotherbot && echo "== branch and head ==" && git status -sb | head -4 && git log --oneline -1 && echo "== head of that branch on GitHub ==" && git ls-remote origin "$(git rev-parse --abbrev-ref HEAD)" && echo "== version the service reports ==" && docker compose exec -T app python -c "import app; print(app.__version__)" && echo "== backups folder and disk ==" && ls -la backups | tail -3 && df -h /srv/brotherbot | tail -1 && docker compose exec -T app python - <<'PY'
import re
import httpx
from sqlalchemy import func, inspect
from app.config import get_settings
from app.database import SessionLocal, engine
from app.models.platform import ApiKey, TelegramSettings
from app.models.trading import MT5Account, Trade
from app.models.user import AuditLog, User, UserSession
from app.security import decrypt_secret
from app.services.mailer import db_config

KEEP = (1, 2, 3, 4, 14)
db = SessionLocal()
new = sorted(c["name"] for c in inspect(engine).get_columns("users")
             if c["name"] in ("approval_status", "approval_by_id", "approval_at", "access_level"))
print("== 5.223 columns already on users:", new or "none (expected before the migration)")
users = db.query(User).order_by(User.id).all()
print("== users:", len(users), "· admins:", [(u.id, u.role) for u in users if u.role in ("admin", "superadmin")])
print("== the five to keep: id · role · state · address · last login · contact · name")
for u in users:
    if u.id in KEEP:
        print("  ", u.id, u.role, "SUSPENDED" if u.is_suspended else "active",
              "verified" if (u.email_verified or u.phone_verified) else "UNVERIFIED",
              str(u.last_login_at)[:16], u.email or u.phone, repr(u.name))
print("   keep ids missing from the table:", [i for i in KEEP if i not in {u.id for u in users}] or "none")
others = [u for u in users if u.id not in KEEP]
ver = [u.id for u in others if u.email_verified or u.phone_verified]
print("== the other", len(others), "accounts · address verified:", len(ver), ver[:40], "· never verified:", len(others) - len(ver))
print("   ever logged in:", [(u.id, str(u.last_login_at)[:10]) for u in others if u.last_login_at] or "none")
if others:
    print("   joined between", str(min(u.created_at for u in others))[:10], "and", str(max(u.created_at for u in others))[:10])
ids = [u.id for u in others] or [0]
print("   live sessions among them:", db.query(UserSession).filter(UserSession.user_id.in_(ids), UserSession.revoked.is_(False)).count())
ips = (db.query(AuditLog.ip, func.count(AuditLog.id)).filter(AuditLog.action == "register", AuditLog.user_id.in_(ids))
       .group_by(AuditLog.ip).order_by(func.count(AuditLog.id).desc()).limit(6).all())
print("   registration IPs (top 6):", [(ip or "not recorded", n) for ip, n in ips])
print("== who owns what, all accounts")
print("   MT5 accounts by user:", db.query(MT5Account.user_id, func.count(MT5Account.id)).group_by(MT5Account.user_id).all())
print("   trades by user:", db.query(Trade.user_id, func.count(Trade.id)).group_by(Trade.user_id).all())
for k in db.query(ApiKey).filter_by(active=True).order_by(ApiKey.user_id).all():
    print("   active API key: user", k.user_id, k.prefix, k.permissions, "last used", str(k.last_used_at)[:16])
print("== Telegram (a token is never printed; getMe and getChat send no message)")
shape = re.compile(r"^\d{5,15}:[A-Za-z0-9_-]{30,64}$")
for tg in db.query(TelegramSettings).filter(TelegramSettings.bot_token_enc != "").order_by(TelegramSettings.user_id).all():
    try:
        tok = decrypt_secret(tg.bot_token_enc)
    except Exception:
        print("   user", tg.user_id, "token stored but unreadable (platform key changed)")
        continue
    ok = bool(shape.match(tok))
    print("   user", tg.user_id, "· chat id", tg.chat_id or "none", "· verified", tg.verified, "· stored text:", len(tok),
          "chars,", "has the shape of a bot token" if ok else "NOT a bot token (colon in it: %s)" % (":" in tok))
    if not ok:
        continue
    try:
        r = httpx.post("https://api.telegram.org/bot%s/getMe" % tok, timeout=10)
        j = r.json()
        print("      getMe:", r.status_code, "@" + str((j.get("result") or {}).get("username")) if j.get("ok") else j.get("description"))
        if j.get("ok") and tg.chat_id:
            r = httpx.post("https://api.telegram.org/bot%s/getChat" % tok, json={"chat_id": tg.chat_id}, timeout=10)
            j = r.json()
            print("      getChat:", r.status_code, "chat reachable, type " + str((j.get("result") or {}).get("type")) if j.get("ok") else j.get("description"))
    except Exception as exc:
        print("      Telegram not reached from this box:", type(exc).__name__)
s, cfg = get_settings(), db_config()
print("== mail · admin form: provider", repr(cfg.get("provider", "")), "key", "stored" if cfg.get("api_key") else "none",
      "from", cfg.get("from") or "-", "· .env: provider", s.email_provider, "brevo key", "set" if s.brevo_api_key else "none")
key = cfg.get("api_key") if cfg.get("provider") == "brevo" else (s.brevo_api_key if s.email_provider == "brevo" and not cfg.get("provider") else "")
if key:
    try:
        r = httpx.get("https://api.brevo.com/v3/account", headers={"api-key": key}, timeout=12)
        print("   Brevo, asked with the key in service:", r.status_code, "KEY ACTIVE" if r.status_code == 200 else r.text[:140])
    except Exception as exc:
        print("   Brevo not reached from this box:", type(exc).__name__)
else:
    print("   no Brevo key is in service on this platform")
db.close()
PY
cd /srv/brotherbot && echo "== service log ==" && docker compose logs --tail 8 app
```

What a correct paste looks like, and what each line decides:
- **branch**: `## claude/quirky-davinci-8wvfxd...origin/claude/quirky-davinci-8wvfxd`, no `M` lines under it. Another
  branch name means every later block is rewritten for that branch before anything runs.
- **head on GitHub** equals the merge commit of this release's pull request. If it equals the box's own head the
  pull request is not merged yet: S2 would print "Already up to date" and change nothing.
- **version**: `5.222`.
- **the five to keep**: five lines, ids 1, 2, 3, 4, 14, contacts as in the table above; "missing: none". ANY
  difference stops the run — the ids are the whole safety of S4 and S6.
- **the other N accounts**: how many ever verified an address, ever logged in, hold a live session — this is the
  audit. An account that logged in is somebody who was inside; it is named here before it is removed.
- **who owns what**: MT5 accounts, trades and active API keys must sit under kept ids only. A row under any other id
  means S6 will LEAVE that account and say so.
- **Telegram**: for the account Shyam pasted the token into — "has the shape of a bot token", `getMe: 200 @BEMIKbot`,
  `getChat: 200 chat reachable`. "NOT a bot token" = the browser stored a password there (paste it again after S5).
  `getMe: 401` = Telegram does not know that token. `getChat: 400 … chat not found` = press START in the bot.
- **mail**: which provider and key are in service, and Brevo's answer for that key: `200 KEY ACTIVE`, or its refusal.

---

## S1 — BACKUP

Linux box: vmi3221804

```
cd /srv/brotherbot && scripts/backup.sh && ls -la backups | tail -2
```

Correct: `backup done: backups/brotherbot-<date>-<time>.dump (<size>)` and that file in the listing, written this
minute, megabytes not bytes.

## S2 — CODE AND IMAGE (the running app is not restarted here)

```
cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app
```

Correct: `Fast-forward`, files listed, the build ends without an error. "Already up to date" = the pull request is
not merged; stop.

## S3 — MIGRATION, READ ONLY

```
cd /srv/brotherbot && docker compose run --rm --no-deps app python -m scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14
```

Correct: `MISSING approval_status, approval_by_id, approval_at, access_level`, five `APPROVE` lines (ids 1, 2, 3, 4,
14 — #14 "pages: full", #2 and #3 "pages: standard", #1 and #4 "all (admin)"), `PENDING_APPROVAL (no access) for the
other N account(s)`, and `READ ONLY — nothing was written`.

## S4 — MIGRATION, APPLIED

```
cd /srv/brotherbot && docker compose run --rm --no-deps app python -m scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14 --apply
```

Correct: `columns added: approval_status, approval_by_id, approval_at, access_level`, `approved now: [1, 2, 3, 4, 14]`,
and the last line `MIGRATED — every id on the --approve list is APPROVED: YES · and nobody else is`. The old code is
still serving and does not read these columns; a registration in this minute lands as PENDING_APPROVAL by the
database default.

## S5 — RESTART AND VERIFY

```
cd /srv/brotherbot && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/readyz').read().decode())" && docker compose logs --tail 40 app | grep -E "SCHEMA|startup complete|Traceback|Error" 
```

Correct: `5.223`, a readiness line with `"ready":true`, `SCHEMA MATCH`, `Application startup complete`, no
`Traceback`. Then in the browser: log in as #4 → `/admin/users` shows five Approved and N Pending approval; the
version chip reads v5.223. If readiness says DOWN, it prints the ALTER lines it is missing: S4 did not run.

## S6 — THE ACCOUNT AUDIT, READ ONLY

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.purge_users --keep 1,2,3,4,14
```

Correct: `DRY RUN`, five KEEP lines, one REMOVE line per other account with what it owns, the TOTALS, and
`DRY RUN — nothing was changed`. Read the `OWNS DATA` lines and the `ever logged in` count before S7. Paste it back.

## S7 — THE REMOVAL (after S6 was read; needs the S1 backup, and takes a second one first)

```
cd /srv/brotherbot && scripts/backup.sh && docker compose exec -T app python -m scripts.purge_users --keep 1,2,3,4,14 --apply --yes --dump-file "/backups/$(ls -t backups/brotherbot-*.dump | head -1 | xargs basename)"
```

Correct: `backup accepted: /backups/brotherbot-… · … MB · 0 min old`, one `REMOVED user N …` line per account,
`DONE — removed N account(s); left 0`, the five remaining rows, and the last line
`keep list intact: YES — [1, 2, 3, 4, 14]`. An account printed as `LEFT` owns data or has a live API key: it is not
removed, and it is PENDING_APPROVAL (no access) all the same. Restore, if ever needed, is the line at the bottom of
`scripts/backup.sh`.

## S8 — TELEGRAM AND BREVO, IN THE BROWSER (as #4, or whichever account holds the bot)

1. In Telegram open **@BEMIKbot** and press **START**.
2. `/telegram` → paste the token (the line under the field reads back "Token read: 46 characters … shape is right"),
   chat ID `6662202325`, press **Send test message**. Correct: a green box "Test message delivered", a message
   from the bot in Telegram, the badge "connected". A red box names the stage and carries Telegram's own words.
3. `/admin/email` → **Check the Brevo key now**. Correct: `BREVO KEY IS ACTIVE — Brevo answered for account …`.
   Then **Send test** to your own address: `SENT`, and "Last send: ACCEPTED" on the page after a reload.
4. Register a throw-away account from a private window. Correct: the "Waiting for approval" page, a notice on
   `/admin` with Approve and Reject, and the same notice from @BEMIKbot. Reject it, then delete it from its page.

## IF SOMETHING GOES WRONG

- After S4 and before S5 nothing visible has changed; the columns are inert under the old code.
- After S5, to go back to 5.222: `cd /srv/brotherbot && git log --oneline -3` to read the previous head, then ask
  before running anything — a rollback is a command, and a command needs its own witness. The four columns can stay;
  the old code ignores them.
- If #4 cannot log in after S5 (it should: S4 printed it APPROVED), the fix is one audited line:
  `docker compose exec -T app python -m scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14 --apply`.
