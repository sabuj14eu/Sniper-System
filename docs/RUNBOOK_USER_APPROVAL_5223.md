# RUNBOOK — 5.223: user approval, the account clean-up, Telegram, Brevo (written 2026-11-23)

Read `docs/CHANGELOG.md` 5.223 for what the release is. This file is how it goes onto the box. Every block is one
paste. Nothing below W1 is run until W1 has been pasted back and read (CLAUDE.md, LIVE BEFORE COMMAND): the ids,
the branch and the backup folder in the later blocks are what Shyam wrote on 2026-11-23 and what the handoff said
on 22 Nov — W1 is what makes them true today.

The ids to keep, as Shyam listed them on 2026-11-23:

| id | contact | name | role | note |
|---|---|---|---|---|
| 14 | sabuj14eu@gmail.com | ani | user | gets `full` page access in S4 (W1: one MT5 account, 136 trades, a reporter key used that minute) |
| 4 | sabuj14@gmail.com | Shyam Sundar Datta | superadmin | W1: two MT5 accounts, 198 trades, a reporter key used that minute |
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

## W1 READ BACK — pasted by Shyam 2026-11-23, about 23:27 UTC (the newest API-key use in it reads 23:26)

- **Branch `claude/quirky-davinci-8wvfxd`, head `8a527df` (the 5.222 merge), version 5.222.** GitHub's head of that
  branch was `88baffc` — three docs-only merges ahead; the pull in S2 brings them with 5.223. The `git status -sb`
  lines were cut from the top of the paste, so "no local changes" is NOT witnessed: S1 prints it, and S2 is
  `--ff-only`, which refuses rather than overwrites.
- **The five ids are as listed**: 1 superadmin SUSPENDED, 2 Demo Trader, 3 BEMgers, 4 superadmin, 14 ani; none missing.
- **62 accounts; the other 57 are form posts and nothing more**: 0 verified an address, 0 ever logged in, 0 live
  sessions; all joined 2026-11-15 → 2026-11-23, from many addresses (the six most used: 6, 5, 4, 4, 4, 4 rows).
  Nobody was inside. Each of those posts did make the platform send one code email through Brevo.
- **Everything that is owned sits under kept ids**: MT5 accounts #4 (2) and #14 (1); trades #4 198, #14 136, #2 53;
  five active API keys, all on #4 and #14, two of them in use that minute. S7 has nothing to leave.
- **Backups on the box are `backups/pre-<version>-<date>.sql.gz`** (about 750 MB each, 108 GB free) — not the
  `brotherbot-*.dump` files of `scripts/backup.sh`. S1 and S7 below use the box's own line.
- **Telegram: the cause is the network, not the token.** One token is stored, under **#3 (BEMgers)**, 46 characters
  with the shape of a bot token, chat id 6662202325 — and the request to Telegram ended in `ReadTimeout` after 10 s.
  The old page could only say "check token/chat ID" for that. Brevo answered from the same container in the same
  minute, so outbound HTTPS works; it is this destination. P1 below (read-only) says whether the host reaches
  Telegram where the container does not. Also: the token sits under #3, which is not an admin, so registration
  notices have no admin bot to go to until the same token is saved under #4's `/telegram`.
- **Brevo: the key in service is ACTIVE** (admin form, provider brevo, `200`), and asking was itself API activity
  on it. A SECOND key is set in `.env`, which the platform does not use while the admin form has one. If the two
  differ, the unused one is what an inactivity warning would be about; P1 says "same" or "different".

---

## S1 — BACKUP (the box's own line; about 750 MB, a few minutes)

Linux box: vmi3221804

```
cd /srv/brotherbot && git status -sb | head -5 && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > backups/pre-5.223-$(date +%Y%m%d-%H%M).sql.gz) && ls -la backups/pre-5.223-*
```

Correct: the first line `## claude/quirky-davinci-8wvfxd...origin/claude/quirky-davinci-8wvfxd` with no ` M ` lines
under it, then one `pre-5.223-…sql.gz` of roughly 750,000,000 bytes. A file of a few bytes means the dump failed.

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

Correct: `5.223`, a readiness line with `"ok":true` and `"schema":"MATCH"`, `Application startup complete`, no
`Traceback`. Then in the browser: log in as #4 → `/admin/users` shows five Approved and N Pending approval; the
version chip reads v5.223. If readiness says DOWN, it prints the ALTER lines it is missing: S4 did not run.

## S6 — THE ACCOUNT AUDIT, READ ONLY

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.purge_users --keep 1,2,3,4,14
```

Correct: `DRY RUN`, five KEEP lines (#2, #4 and #14 with `OWNS DATA` — that is theirs and stays), one REMOVE line
per other account, `own data: 0 account(s)` in the TOTALS, and
`DRY RUN — nothing was changed`. Read the `OWNS DATA` lines and the `ever logged in` count before S7. Paste it back.

## S7 — THE REMOVAL (after S6 was read; takes its own backup first, then removes)

```
cd /srv/brotherbot && F=backups/pre-purge-5.223-$(date +%Y%m%d-%H%M).sql.gz && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > $F) && ls -la $F && docker compose exec -T app python -m scripts.purge_users --keep 1,2,3,4,14 --apply --yes --dump-file /$F
```

Correct: the new backup file (about 750 MB), `backup accepted: /backups/pre-purge-5.223-… · … MB · 0 min old`, one
`REMOVED user N …` line per account (57 by W1's count, more if bots registered since), `DONE — removed N
account(s); left 0`, the five remaining rows, and the last line `keep list intact: YES — [1, 2, 3, 4, 14]`. An
account printed as `LEFT` owns data or has a live API key: it is not removed, and it is PENDING_APPROVAL (no
access) all the same. Restore, if ever needed: `gunzip -c <that file> | docker compose exec -T db psql -U
brotherbot brotherbot` into an emptied database — a command of its own, with its own witness, not to be improvised.

## P1 — WHY TELEGRAM TIMES OUT, AND WHETHER THE TWO BREVO KEYS ARE ONE (read-only; any time, before or after the deploy)

Sends no message and uses no real token: `bot0:probe` is a made-up token Telegram refuses at once, so any HTTP
status (404 or 401) means "reached".

```
cd /srv/brotherbot && echo "== host -> Telegram ==" ; curl -4 -s -m 15 -o /dev/null -w "host ipv4: HTTP %{http_code} in %{time_total}s\n" https://api.telegram.org/bot0:probe/getMe ; curl -6 -s -m 15 -o /dev/null -w "host ipv6: HTTP %{http_code} in %{time_total}s\n" https://api.telegram.org/bot0:probe/getMe ; docker compose exec -T app python - <<'PY'
import socket
import time
import urllib.error
import urllib.request
import httpx
from app.config import get_settings
from app.services.mailer import db_config

U = "https://api.telegram.org/bot0:probe/getMe"
try:
    print("== container -> Telegram · DNS:", sorted({a[4][0] for a in socket.getaddrinfo("api.telegram.org", 443)}))
except Exception as exc:
    print("== container -> Telegram · DNS FAILED:", type(exc).__name__)


def t(label, fn):
    t0 = time.time()
    try:
        print("   %-38s HTTP %s in %.1fs" % (label, fn(), time.time() - t0))
    except Exception as exc:
        print("   %-38s FAILED %s after %.1fs" % (label, type(exc).__name__, time.time() - t0))


def plain():
    try:
        return urllib.request.urlopen(U, timeout=15).status
    except urllib.error.HTTPError as exc:
        return exc.code


t("urllib GET", plain)
t("httpx GET", lambda: httpx.get(U, timeout=15).status_code)
t("httpx POST json (what the app sends)", lambda: httpx.post(U, json={}, timeout=15).status_code)
t("httpx POST, IPv4 only", lambda: httpx.Client(transport=httpx.HTTPTransport(local_address="0.0.0.0"), timeout=15).post(U, json={}).status_code)
t("httpx GET, 40 s allowed", lambda: httpx.get(U, timeout=40).status_code)
s, cfg = get_settings(), db_config()
a, b = cfg.get("api_key") or "", s.brevo_api_key or ""
print("== Brevo: the admin-form key and the .env key are",
      "THE SAME key" if a and a == b else "DIFFERENT keys" if a and b else "not both set")
if b and b != a:
    try:
        r = httpx.get("https://api.brevo.com/v3/account", headers={"api-key": b}, timeout=12)
        print("   the .env key (set, but NOT the one the platform sends with):", r.status_code, "ACTIVE" if r.status_code == 200 else r.text[:140])
    except Exception as exc:
        print("   Brevo not reached:", type(exc).__name__)
PY
```

How to read it:
- **host answers, every container line FAILED** → the Docker network cannot reach Telegram; the fix is on the box's
  network, not in the platform, and is written only after this paste.
- **"IPv4 only" answers and the plain lines fail** → the container is trying an IPv6 address it has no route for;
  the fix is one line in `notify.py`.
- **only "40 s allowed" answers** → Telegram is slow from this box, not unreachable; the fix is the timeout.
- **host fails too** → the provider's network does not reach Telegram at all from this machine.
- **Brevo "DIFFERENT keys"** with the `.env` one ACTIVE → that unused key is the one going idle; either delete it
  in Brevo, or leave it — nothing on the platform depends on it. "THE SAME key" → the key is in use and alive; the
  warning mail concerns some other key in the Brevo account, or was sent before this week's sends.

## S8 — TELEGRAM AND BREVO, IN THE BROWSER (after P1 shows Telegram is reachable; as #4)

1. In Telegram open **@BEMIKbot** and press **START**.
2. Log in as #4 → `/telegram` → paste the token (the line under the field reads back "Token read: 46 characters …
   shape is right"), chat ID `6662202325`, press **Send test message**. Correct: a green box "Test message
   delivered", a message from the bot in Telegram, the badge "connected". A red box names the stage and carries
   Telegram's own words — while P1's fault stands it will read "the problem is the connection to Telegram".
   The token already stored under #3 stays where it is; #4 needs its own copy because notices go to admins.
3. `/admin/email` → **Check the Brevo key now**. Correct: `BREVO KEY IS ACTIVE — Brevo answered for account …`.
   Then **Send test** to your own address: `SENT`, and "Last send: ACCEPTED" on the page after a reload.
4. Register a throw-away account from a private window. Correct: the "Waiting for approval" page, a notice on
   `/admin` with Approve and Reject (and from @BEMIKbot once step 2 is green). Reject it, then delete it from its page.

## AFTER THE DEPLOY — what ran (pasted by Shyam, 24 Nov) and what is next

S1–S7 ran: `5.223`, `"schema":"MATCH"`, `DONE — removed 60 account(s); left 0`, `keep list intact: YES — [1, 2, 3,
4, 14]`. P1 ran: host and container reach Telegram in 0.1–0.3 s; the `.env` Brevo key is a different, dead key
(`401 Key not found`) and the platform does not use it.

## T1 — TELEGRAM WITH THE REAL TOKEN (sends ONE real message per stored token; prints no token)

It also prints branch, head and version: it is the witness for the 5.224 line below.

```
cd /srv/brotherbot && echo "== branch, head, version ==" && git status -sb | head -3 && git log --oneline -1 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python - <<'PY'
import re
import time
import httpx
from app.database import SessionLocal
from app.models.platform import TelegramSettings
from app.models.user import AuditLog
from app.security import decrypt_secret

db = SessionLocal()


def ask(tok, method, payload=None):
    t0 = time.time()
    try:
        r = httpx.post("https://api.telegram.org/bot%s/%s" % (tok, method), json=payload or {}, timeout=40)
        return r.status_code, r.json(), round(time.time() - t0, 1)
    except Exception as exc:
        return None, {"description": "NO ANSWER (" + type(exc).__name__ + ")"}, round(time.time() - t0, 1)


print("== what the Telegram page recorded when Send test was pressed (newest 6)")
rows = db.query(AuditLog).filter_by(action="telegram_test").order_by(AuditLog.id.desc()).limit(6).all()
for a in rows:
    print("  ", str(a.created_at)[:19], "user", a.user_id, "|", a.detail)
if not rows:
    print("   none — Send test has not been pressed since 5.223 was installed")
stored = db.query(TelegramSettings).filter(TelegramSettings.bot_token_enc != "").order_by(TelegramSettings.user_id).all()
print("== tokens stored:", [(t.user_id, t.chat_id or "no chat id", "connected" if t.verified else "not connected") for t in stored] or "NONE")
shape = re.compile(r"^\d{5,15}:[A-Za-z0-9_-]{30,64}$")
for tg in stored:
    print("== user", tg.user_id, "· chat id", tg.chat_id or "none")
    try:
        tok = decrypt_secret(tg.bot_token_enc)
    except Exception:
        print("   the stored token cannot be read (platform key changed) — paste it again on /telegram")
        continue
    if not shape.match(tok):
        print("   the stored text is NOT a bot token (%d characters) — paste the token again on /telegram" % len(tok))
        continue
    st, j, s = ask(tok, "getMe")
    print("   1. getMe      :", st, "@" + str((j.get("result") or {}).get("username")) if j.get("ok") else j.get("description"), "·", s, "s")
    if not j.get("ok"):
        continue
    st, j, s = ask(tok, "getWebhookInfo")
    w = j.get("result") or {}
    print("   2. webhook    :", st, "url set" if w.get("url") else "none", "· pending updates", w.get("pending_update_count"), "· last error", w.get("last_error_message") or "none", "·", s, "s")
    st, j, s = ask(tok, "getUpdates", {"limit": 30, "timeout": 0})
    if j.get("ok"):
        seen = {}
        for u in j.get("result") or []:
            m = u.get("message") or u.get("my_chat_member") or {}
            c = m.get("chat") or {}
            if c.get("id") is not None:
                seen[c["id"]] = (c.get("type"), (m.get("text") or "")[:12] if str(m.get("text") or "").startswith("/") else "")
        print("   3. who wrote to this bot lately (chat id, type, command):", [(k,) + v for k, v in seen.items()] or "nobody in Telegram's buffer", "·", s, "s")
    else:
        print("   3. getUpdates :", st, j.get("description"), "·", s, "s")
    if not tg.chat_id:
        print("   no chat id is stored — nothing to send to")
        continue
    st, j, s = ask(tok, "getChat", {"chat_id": tg.chat_id})
    print("   4. getChat    :", st, "this bot knows chat %s (%s)" % (tg.chat_id, (j.get("result") or {}).get("type")) if j.get("ok") else j.get("description"), "·", s, "s")
    st, j, s = ask(tok, "sendMessage", {"chat_id": tg.chat_id, "text": "SignalMesh server test (T1). If you can read this, the bot can write to you."})
    print("   5. sendMessage:", st, "DELIVERED, message id %s" % (j.get("result") or {}).get("message_id") if j.get("ok") else j.get("description"), "·", s, "s")
db.close()
PY
```

How to read it:
- **`5. sendMessage: 200 DELIVERED`** and a message from the bot in Telegram → the bot works from this server.
  Then on `/telegram` press Send test message once: that is what sets "connected". For admin notices, save the
  same token and chat ID once more while logged in as #4.
- **`1. getMe: 401 Unauthorized`** → Telegram does not know this token: it was revoked or re-generated in
  @BotFather after it was pasted here. Paste the current one.
- **`4. getChat: 400 Bad Request: chat not found`** → this bot has never been written to by chat 6662202325. Open
  the bot in Telegram, press START, run T1 again. If line 3 lists a DIFFERENT chat id, that number is the right
  chat ID — the stored one is not yours.
- **`403 … bot was blocked by the user`** → unblock the bot in Telegram, press START.
- **`NO ANSWER (ReadTimeout)` on line 1 after 40 s**, while P1 answered in 0.1 s → Telegram stalls for this real
  bot from this server and not for a made-up token; that is the one case that needs a fix in code, and the paste
  is the evidence for it.

## THE 5.224 LINE (after the pull request is merged on Shyam's word, and T1 above shows the branch and 5.223)

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "from app.services import reg_guard as g; print({d: g.domain_takes_mail(d) for d in ('gmail.com', 'example.com', 'no-such-domain-qzx-5224.com')})"
```

Correct: `Fast-forward`, the build, `5.224`, and `{'gmail.com': True, 'example.com': False,
'no-such-domain-qzx-5224.com': False}`. `None` for all three means the server's DNS could not be trusted: nothing
is being blocked by the domain check, and the app log says why. Then in the browser: `/register` shows the question
and the button reads "Register — verify by email" within a second; `/admin/registrations` shows the switch OPEN.

## VERIFICATION BEFORE THE MERGE — seven pastes on the box running 5.224; 5.225 is merged only on Shyam's word after them

Shyam, 24 Nov: a PASS / FAIL / NOT TESTED line for every section, nothing PASS from reading code, and no final
merge before he approves. So the two verification tools are read from the pull request's BRANCH and piped into the
running container. `git fetch` moves no file in the checkout and the service is not restarted.

### V1 — server, containers, logs, backups, the Caddyfile (read-only)

```
cd /srv/brotherbot && echo "== host ==" && uptime && free -m | sed -n 1,2p && df -h / | tail -1 && echo "== containers ==" && docker compose ps && docker ps --format '{{.Names}}  {{.Status}}' | grep -i terminal ; echo "== app log, last 24 h: tracebacks / slow pages ==" ; docker compose logs --since 24h app 2>&1 | grep -c "Traceback" ; docker compose logs --since 24h app 2>&1 | grep -c "SLOW PAGE" ; echo "== the commonest error lines ==" ; docker compose logs --since 24h app 2>&1 | grep -E "ERROR|Error:|SLOW PAGE" | sed 's/^[^|]*| //' | sed -E 's/[0-9]+\.[0-9]+s/Ns/g' | cut -c1-150 | sort | uniq -c | sort -rn | head -10 ; echo "== backups ==" ; ls -la --time-style=long-iso backups | tail -6 ; crontab -l 2>/dev/null | grep -i backup || echo "no backup line in this user's crontab" ; echo "== Caddyfile: the box against the repository ==" ; git status -sb | head -4 ; git diff Caddyfile
```

Correct: load well under the number of CPUs, memory and disk with room, every container `Up` (the database
`healthy`), the Terminal container `Up`. The traceback count is a number to read, not a pass mark by itself: the
lines under it say what they are. The Caddyfile diff is what gets reconciled — if a line of it holds a password
or a key, leave that line out of the paste and say so.

### V2 — engines and database, read-only (from the branch, on the running 5.224)

```
cd /srv/brotherbot && git fetch -q origin claude/festive-ride-nip4uq && git show FETCH_HEAD:scripts/health_report.py | docker compose exec -T app python -
```

Correct: a `RESULT — PASS … FAIL 0 …` line. Every FAIL and WARN names its rows. NOT TESTED lines say what else
proves the thing. Paste all of it.

### V3 — the security verification (rolled back; sends ONE Telegram message per saved bot and ONE email to #4's address)

```
cd /srv/brotherbot && git fetch -q origin claude/festive-ride-nip4uq && git show FETCH_HEAD:scripts/security_verify.py | docker compose exec -T app python - --deliver
```

Correct: `NOTHING LEFT BEHIND` with two PASS, `RESULT — PASS … · FAIL 0 …`, `VERDICT: every check that ran PASSED`.
Expected and not a failure: one WARN that no admin has a connected Telegram bot (until #4 saves the token) and one
NOT TESTED for the heavy pages. A message from @BEMIKbot and an email "SignalMesh verification email" should
ARRIVE — those two arrivals are yours to confirm; the tool sees only that Telegram and Brevo accepted them.

### V4 — every page drawn on the box, with its seconds (read-only; several minutes)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.page_timing --limit 70
```

Correct: each page with `200` and its seconds, slowest first. This is the test that the v7 Desk, the Trade Desk,
Signal History, the journal and the statistics pages draw. On 5.224 `/admin/data` is expected at the top, slow or
given up at 70 s — that is the 504, and 5.225 is its fix; the same block after the merge shows it gone.

### V5 — the backup restore drill (HEAVY: reads an 800 MB dump into a scratch database for some minutes; pick a quiet moment)

```
cd /srv/brotherbot && F=$(ls -t backups/*.sql.gz | head -1) && echo "restoring $F into the scratch database restore_check" && docker compose exec -T db psql -q -U brotherbot -d postgres -c "DROP DATABASE IF EXISTS restore_check" -c "CREATE DATABASE restore_check" && gunzip -c "$F" | docker compose exec -T db psql -q -U brotherbot -d restore_check -v ON_ERROR_STOP=1 > /dev/null && docker compose exec -T db psql -U brotherbot -d restore_check -Atc "SELECT 'users', count(*) FROM users UNION ALL SELECT 'trades', count(*) FROM trades UNION ALL SELECT 'signals', count(*) FROM signals UNION ALL SELECT 'audit_logs', count(*) FROM audit_logs UNION ALL SELECT 'candles', count(*) FROM candles" ; docker compose exec -T db psql -q -U brotherbot -d postgres -c "DROP DATABASE IF EXISTS restore_check" && echo "scratch database dropped"
```

Correct: five counts — for the pre-purge backup of 24 Nov, `users|65` (the sixty were still in it) and trades,
signals and candles in the size of production — then `scratch database dropped`. The live database is never
touched: the restore goes into `restore_check` and that is dropped whatever happened. An error line before the
counts means the dump does not restore; that is the finding.

### V6 — the Terminal's own acceptance run (read-only; nothing to type)

```
cd /srv/signalmesh-terminal && scripts/acceptance.sh
```

Correct: it ends with `0 FAIL`.

### V7 — the candle data: the newest bar of every instrument, and whether the series can be believed (read-only; about a minute)

```
cd /srv/brotherbot && git fetch -q origin claude/festive-ride-nip4uq && git show FETCH_HEAD:scripts/candle_report.py | docker compose exec -T app python -
```

Section 1 is the table Shyam asked for: per instrument and timeframe (1m, 5m, 15m, 1h, 4h) the newest bar's stamp
in UTC, when it closed, how long ago, the verdict, the bar count, where its history starts and its source. Then:
live updates per timeframe; timestamps and time zone (the 24/7 feeds against the server clock, nothing in the
future, the minute grid, the 4h season check, and each 1h bar against its 15m / 5m / 1m bars and each 4h bar
against its 1h bars at three dates); history as the API reads it; duplicates, one-hour copies and holes inside open
hours; source and delay; the last weekend as each instrument's bars show it.

Correct: `RESULT — … FAIL 0 …`. **One FAIL is half-expected and is a known open item, not a new fault:** the
comparison of timeframes may disagree in OLDER bars only ("0 of them in the last 3 days") — that is the history
written under the earlier clock rule, "1h and below are not repaired" in OPEN_ITEMS since 22 Nov. A disagreement in
the last three days, a STALE timeframe, a bar in the future, or bars inside a weekend would be new.

### F1 — the 5.225 line (Shyam, 24 Nov, after reading V1–V3, V6, V7: "after update marge and give final code"; no database step)

Witnessed in his V1 paste of 13:28 UTC: the checkout tracks `claude/quirky-davinci-8wvfxd`, level with its
origin; the service reports 5.224; `git status` shows ONE modified file, `Caddyfile`, whose blob is `efd83f8`.
5.225 commits that same file, and git refuses to pull over a locally changed file even when the incoming one is
identical — so the line first returns the box's copy to the committed one, **only if its blob is exactly
`efd83f8…`** (otherwise it leaves it alone and the pull stops by itself, changing nothing).

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && { [ "$(git hash-object Caddyfile)" != "efd83f85d457def5cce05bcd5fcb89f1becfb4fd" ] || git checkout -- Caddyfile; } && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && git status --short
```

Correct: `Fast-forward`, the build, `5.225`, and then NOTHING — `git status --short` prints no line (the
Caddyfile is the committed one; the two `.bak` copies are ignored now). Then
`https://app.signalmesh.dev/admin/data` answers at once: the first view says the dataset scan is COMPUTING, a
reload a minute later shows the table with "scanned N min ago". If the line stops at `git pull` with "would be
overwritten", the box's Caddyfile is no longer the file of 13:28 — paste `git diff Caddyfile` and nothing else.

## AFTER 5.225 — five pastes, G1 first. None of them changes a trade, a gate or a threshold

### G1 — the box into production mode (changes ONE line of `.env`, keeps a copy, recreates the app container)

The V3 paste read `BB_ENV=development`. In that mode the app serves its own route map (`/api/docs`, `/redoc`,
`/openapi.json`), leaves `/metrics` open when no token is set, sends no HTTPS-only header, writes a wallet deposit
as `completed`, and prints an SMS code into the log when no SMS provider is set. Production mode closes all five
and changes nothing else (every use of the setting was read; none is in an engine, a lane or an ingest route).
The block looks before it writes: it goes on only if `.env` holds one `BB_ENV=` line (it is rewritten) or none
(the mode is then the default, and the line is added), and no compose file names `BB_ENV`; otherwise it prints
what it found and stops.

```
cd /srv/brotherbot && N=$(grep -c '^BB_ENV=' .env); O=$(grep -l 'BB_ENV' docker-compose*.yml compose*.yml 2>/dev/null | tr '\n' ' '); echo "BB_ENV lines in .env: $N · compose files naming BB_ENV: ${O:-none}"; if [ "$N" -le 1 ] && [ -z "$O" ]; then cp -p .env .env.bak-before-production-mode && { if [ "$N" = "1" ]; then sed -i 's/^BB_ENV=.*/BB_ENV=production/' .env; else printf '\nBB_ENV=production\n' >> .env; fi; } && docker compose up -d --force-recreate app && sleep 60 && docker compose exec -T app python -c "from app.config import get_settings as g; import app; print(app.__version__, g().env)" && docker compose exec -T app python -c "import httpx; print({p: httpx.get('http://127.0.0.1:8000'+p).status_code for p in ('/readyz','/login','/api/docs','/redoc','/openapi.json','/metrics')})"; else echo "STOPPED — nothing was changed. Paste this output."; fi
```

Correct: `BB_ENV lines in .env: 1 · compose files naming BB_ENV: none` (or `0`), then `5.225 production`, then
`{'/readyz': 200, '/login': 200, '/api/docs': 404, '/redoc': 404, '/openapi.json': 404, '/metrics': 401}`.
If something outside reads `/metrics` (a Prometheus), it now needs `BB_METRICS_TOKEN`. To go back:
`cd /srv/brotherbot && cp -p .env.bak-before-production-mode .env && docker compose up -d --force-recreate app`.

### G2 — is the sweep slow or stopped (read-only; TWO readings, ten minutes apart)

```
cd /srv/brotherbot && for i in 1 2; do docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "SELECT to_char(now() AT TIME ZONE 'UTC','HH24:MI:SS') || ' UTC · newest watcher run ' || to_char(max(last_run_at) AT TIME ZONE 'UTC','HH24:MI:SS') || ' · ' || round(extract(epoch from now()-max(last_run_at))/60) || ' min ago · slowest watcher ' || max(duration_ms) || ' ms' FROM engineering_checks"; if [ $i = 1 ]; then sleep 600; fi; done
```

Correct: two lines whose "newest watcher run" times DIFFER — the loop is alive; the minutes-ago on each says how
long one sweep takes. The SAME time on both lines means the loop is stopped: paste it.

### G3 — the three tools again, from the image (the corrected ones; the security run is rolled back and sends nothing without `--deliver`)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.security_verify --keep 1,2,3,4,14 --admins 1,4 --full 14 | grep -v "^  PASS"; docker compose exec -T app python -m scripts.health_report | grep -v "^  PASS"; docker compose exec -T app python -m scripts.candle_report | grep -v "^  PASS" | grep -v "ON SCHEDULE"
```

Expected after G1 (expected, not yet seen): the security run ends `FAIL 0`; the health report has no FAIL (a
WARN on the sweeper line is G2's question) and prints the two hunters under D8; the candle report names its
failures in classes — feed outages, isolated holes, shifted copies, timeframe disagreements in OLDER bars — and
the US10Y rows read "RETIRED". Lines that are PASS, and table rows that are ON SCHEDULE, are not printed; the
RESULT line of each carries the counts. Whatever it prints is the verification — paste it.

### G4 — what the paste of V1 could not show: the six exceptions, and who serves the site (read-only)

```
cd /srv/brotherbot && echo "== exceptions of 48 h: the error line and the app file under each =="; docker compose logs --since 48h --no-log-prefix app 2>&1 | grep -A60 "Exception in ASGI application" | grep -E '^[A-Za-z_.]+(Error|Exception|Timeout)[:(]|File "/srv/brotherbot/app' | cut -c1-170 | sort | uniq -c | sort -rn | head -20; echo "== compose files =="; ls -la docker-compose*.yml compose*.yml 2>/dev/null; echo "== who listens on 80 and 443 =="; sudo ss -ltnp 2>/dev/null | grep -E ':(80|443) ' | awk '{print $4, $NF}'; echo "== the site's server block: timeouts, headers, routes (no secret lives in these lines) =="; sudo grep -rnE 'server_name|proxy_pass|proxy_read_timeout|Strict-Transport|location ' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>/dev/null | grep -B2 -A14 'app.signalmesh.dev' | head -60
```

Correct: any output. It is read here, not judged on the box.

### G5 — a nightly backup (ONLY on Shyam's word; adds ONE line to his crontab; 03:17 server time, keeps 14 days)

`scripts/backup.sh` is the repository's own script. Read it before the line is installed:

```
cd /srv/brotherbot && cat scripts/backup.sh && df -h /srv/brotherbot | tail -1 && crontab -l 2>/dev/null | grep -c . 
```

Each dump is about 820 MB today; fourteen of them are about 11.5 GB — the `df` line says whether the disk has
that. The install line is written after this paste is read (LIVE BEFORE COMMAND), not before.

## AFTER 5.225 — THE SIX ITEMS (Shyam, 24 Nov 16:2x UTC). Read-only blocks first; nothing below changes a trade, a gate or a threshold

Witnessed in his paste: the 5.225 line printed `5.225`; `git status --short` printed `?? backups/` and
`?? docker-compose.override.yml` (5.226 ignores the first; the second is a file this side has never read — H4
prints it); G1 printed `5.225 production` and `{'/readyz': 200, '/login': 200, '/api/docs': 404, '/redoc': 404,
'/openapi.json': 404, '/metrics': 401}`; the security run ended `PASS 65 · FAIL 0 · WARN 1 · NOT TESTED 2`.

Blocks H1, H3, H4 and H5 work on the box AS IT IS (5.225) — H5 reads its tool from the branch. H2, H6 and H7 need
5.226 on the box and are written out only after H1 has been read (LIVE BEFORE COMMAND).

### H1 — the backup witness (read-only): clock, disk, what exists, cron, tools

```
cd /srv/brotherbot && echo "== clock: server, then UTC =="; date; date -u; echo "== disk =="; df -h /srv/brotherbot /var/lib/docker 2>/dev/null; echo "== backups =="; du -sh backups 2>/dev/null; ls -la backups | tail -14; echo "== cron =="; (systemctl is-active cron 2>/dev/null || systemctl is-active crond 2>/dev/null); crontab -l 2>/dev/null | grep -v '^#' | sed -E 's/[A-Za-z0-9_\/+=-]{28,}/<long string hidden>/g; s/^/  /'; echo "(end of this user's crontab)"; echo "== tools =="; for t in flock sha256sum rclone gpg age; do printf '%s: ' $t; command -v $t || echo "not installed"; done; echo "== database =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'size ' || pg_size_pretty(pg_database_size(current_database())) || ' · PostgreSQL ' || current_setting('server_version')"; docker inspect -f 'db image: {{.Config.Image}}' "$(docker compose ps -q db)"; echo "== memory =="; free -m | sed -n 1,3p; echo "== who else is on this box =="; docker ps --format '{{.Names}}: {{.Status}}' | head -20
```

Correct: any output — it is read here. It decides three things the install line depends on: the server's time zone
(cron runs on server time; the job is put just after the 22:00 UTC rollover, the quietest minute this system has),
how many dumps the disk holds (each is about 0.8 GB; the default is 7), and that nothing else is in the crontab
that the line could collide with.

### H2 — install the nightly backup (ONLY after H1 is read and 5.226 is on the box; adds ONE crontab line)

Not written yet, on purpose. It will be one paste that: makes `backups/nightly/`, runs the job ONCE in the
foreground so the first verified dump and its `LAST.json` are seen, and only then adds the crontab line (keeping
every line already there). Correct output will be the script's own `verified: … MB · … tables with data · sha256 …`
and `done: … · off-site: NOT CONFIGURED …`, then the crontab with the one new line. After it the health board shows
`backup_freshness` AMBER — "exists ONLY on the server it backs up" — until the off-site remote is decided (below).

**Off the server — Shyam's decision, needed before this item can read PASS.** The dump must leave the box, encrypted
on this side. Three workable roads, cheapest first: (a) an S3-compatible bucket (Backblaze B2 or Contabo Object
Storage; about 6 GB for seven dumps — cents to a few euros a month) through an rclone `crypt` remote; (b) another
machine he already owns, by rclone over SFTP — NOT the Windows executor box, which shares this system's fate less
than nothing; (c) a Google Drive he already has, through rclone `crypt`. The passphrase is written down OUTSIDE
the box: a backup that only the lost server can decrypt is not a backup. `backups/offsite.env` then holds one
line naming the remote; the job copies, reads the far size back, and keeps the same count there.

### H3 — the sweep, read twice (read-only; the block waits ten minutes between its two lines)

```
cd /srv/brotherbot && for i in 1 2; do docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "SELECT to_char(now() AT TIME ZONE 'UTC','HH24:MI:SS') || ' UTC · newest watcher run ' || to_char(max(last_run_at) AT TIME ZONE 'UTC','HH24:MI:SS') || ' · ' || round(extract(epoch from now()-max(last_run_at))/60) || ' min ago · slowest watcher ' || max(duration_ms) || ' ms · all watchers together ' || sum(duration_ms) || ' ms' FROM engineering_checks"; if [ $i = 1 ]; then sleep 600; fi; done; echo "== when the last sweeps finished (the app's own 'sweep:' log line, with the time docker stamped on it) =="; docker compose logs --since 40m -t --no-log-prefix app 2>&1 | grep "sweep: " | tail -10 | cut -c1-30
```

Correct: two lines whose "newest watcher run" times DIFFER — the loop is alive, and "min ago" on each is how long
one round takes (the 13:28 reading was 8 min; the 14:25 one was under 5). The SAME time on both lines means the
loop is stopped: paste it. The last part is the direct measurement: one time per finished sweep — the distance
between two of them is how long a round takes (60 s of sleep plus the sweep). No lines there means the app does
not log at that level, and the two readings above are then the answer.

### H4 — exceptions, the host web server, the headers a browser gets, the settings, and one signal (read-only)

```
cd /srv/brotherbot && echo "== 1 · exceptions of 72 h: the error line and the app file under each =="; docker compose logs --since 72h --no-log-prefix app 2>&1 | grep -A60 "Exception in ASGI application" | grep -E '^[A-Za-z_.]+(Error|Exception|Timeout)[:(]|File "/srv/brotherbot/app' | cut -c1-170 | sort | uniq -c | sort -rn | head -20; echo "== 2 · tracebacks and slow pages since the 5.225 start =="; docker compose logs --since 3h --no-log-prefix app 2>&1 | grep -cE "^Traceback"; docker compose logs --since 3h --no-log-prefix app 2>&1 | grep -oE "SLOW PAGE [0-9.]+s [A-Z]+ [^ ?]+" | sed -E 's/ [0-9.]+s / /' | sort | uniq -c | sort -rn | head -8; echo "== 3 · compose files; the override with every value that looks like a secret hidden =="; ls -la docker-compose*.yml; sed -E 's/((PASSWORD|SECRET|TOKEN|KEY)[A-Za-z_]*["]?[:=] *).*/\1<hidden>/I' docker-compose.override.yml 2>/dev/null; echo "== 4 · who listens on 80 and 443 =="; sudo ss -ltnp 2>/dev/null | grep -E ':(80|443) ' | awk '{print $4, $NF}'; echo "== 5 · the site in the host web server: names, routes, timeouts, headers (no secret lives in these lines) =="; sudo grep -rnE 'server_name|proxy_pass|proxy_read_timeout|proxy_send_timeout|client_max_body_size|add_header|ssl_protocols|listen |location |limit_req' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>/dev/null | grep -B3 -A22 'app.signalmesh.dev' | head -70; echo "== 6 · what a browser is sent, asked from outside =="; curl -sI https://app.signalmesh.dev/login | grep -iE '^(HTTP|strict-transport|x-frame|x-content-type|referrer-policy|content-security|permissions-policy|server|set-cookie):' | sed -E 's/(set-cookie: [^=]+=)[^;]*/\1<hidden>/I'; for p in /api/docs /redoc /openapi.json /metrics /admin /readyz; do printf '%s ' $p; curl -s -o /dev/null -w '%{http_code}\n' https://app.signalmesh.dev$p; done; printf 'plain http answers: '; curl -sI http://app.signalmesh.dev/ | sed -n '1p;/^[Ll]ocation/p' | tr '\r\n' '  '; echo; printf 'TLS 1.0/1.1 offered: '; curl -s -o /dev/null --tlsv1.0 --tls-max 1.1 https://app.signalmesh.dev/ && echo "YES (old TLS accepted)" || echo "no (refused)"; echo "== 7 · the settings the app runs with (no secret is printed: only whether one is set) =="; docker compose exec -T app python -c "from app.config import get_settings as g; s=g(); print({'env': s.env, 'cookie_secure': s.cookie_secure, 'base_url': s.base_url, 'metrics_token_set': bool(getattr(s,'metrics_token','')), 'sms_provider': getattr(s,'sms_provider',''), 'email_provider': getattr(s,'email_provider',''), 'secret_key_chars': len(s.secret_key)})"; echo "== 8 · the one signal the health report failed: a v7 BUY with its stop above its entry =="; docker compose exec -T db psql -U brotherbot -d brotherbot -c "select id, system, symbol, tf, direction, entry, sl, tp1, tp2, status, outcome, created_at, raw_payload->>'entry' as sent_entry, raw_payload->>'sl' as sent_sl, raw_payload->>'tp' as sent_tp, raw_payload->>'tp1' as sent_tp1 from signals where signal_id='v7-GBPUSD:AL-BUY-GBPUSD-1793151900'" -c "select e.created_at, e.stage, left(e.detail,150) as detail from signal_events e join signals s on s.id=e.signal_id where s.signal_id='v7-GBPUSD:AL-BUY-GBPUSD-1793151900' order by e.created_at"
```

Correct: any output; it is read here and nothing on the server is changed before the findings are reviewed. What
each part answers: 1–2 the six exceptions and whether they continue; 3–5 who really serves the site (no Caddy
container runs) and with which timeouts and headers; 6 the security headers and the closed routes as the INTERNET
sees them, not as the container does; 7 the production settings; 8 whether that stop was SENT above the entry by
v7 (then it is the bot side's to read: the platform stores what it is sent) or moved there later (a stop trailed to
break-even on a BUY sits above its entry and is not a fault — the report must then learn to tell the two apart).

### H5 — the candle history audit (read-only; reads every stored bar; a few minutes; from the BRANCH, 5.225 untouched)

```
cd /srv/brotherbot && free -m | sed -n 2p && git fetch -q origin claude/festive-ride-nip4uq && git show FETCH_HEAD:scripts/candle_history.py | docker compose exec -T app nice -n 19 python - --runs 8; free -m | sed -n 2p
```

Correct: any output. It is the measurement item 5 asks for — per instrument and timeframe pair: how many bars
disagree with their finer bars, the first and last stamp, whether an hour's shift (and which way) explains them;
bars stored twice 1, 2 or 3 hours apart, with dates; missing bars by class; and one line for the last three days.
It writes nothing. The final report and the correction plan are written FROM this paste; nothing is corrected
before the plan is agreed.

### H6 — Telegram notices for the admin account (after the token is saved on `/telegram` as #4; sends REAL messages)

```
cd /srv/brotherbot && git fetch -q origin claude/festive-ride-nip4uq && git show FETCH_HEAD:scripts/admin_notice_test.py | docker compose exec -T app python - --deliver
```

Correct: `PASS admin #4 (superadmin): its own bot is saved and verified · chat 6662202325`; under "1 ·" one PASS
with `token: ok … · chat: ok … · message: ok`; under "2 ·" and again under "4 ·" a line `3 · sent with the bot
saved on account #4 to chat 6662202325: delivered (HTTP 200)` and `every reachable admin received it: [4]`; the
last line `row counts … are unchanged`. THREE messages arrive in Telegram, each labelled TEST: one test message
and the registration notice twice (the second time with #3's row removed inside the rolled-back transaction —
that is the proof it does not depend on #3). #1 is suspended and is told nothing, by design. If a line says
`NOT reached by Telegram — …`, the words after the dash are what to do on `/telegram`.

### H7 — the restore drill and the page timings (after 5.226; in a quiet hour — Saturday, when only the crypto feed is live)

Written out with the 5.226 line, after H1 (the drill needs the disk and memory numbers H1 prints). The drill runs
`scripts/restore_drill.sh` in the background, in its own container, and a second paste reads its result; the page
timings are `scripts.page_timing --limit 70` with the memory line before and after.

## 5.226 — K0 to K7. Witnessed for them: Shyam's pastes of 24 Nov 17:03–17:40 UTC (H1, H3, H4, H5, H6)

What those pastes established, and what each block below stands on: the server clock is CET (17:03 UTC read 18:03);
193 GB disk, 106 GB free; cron is active and holds two lines of the v7 bot (`auto_live.py`, `lane_live.py`, every
five minutes) — **the install keeps them and refuses to run if it cannot read them**; `flock`, `sha256sum` and `gpg`
are installed, `rclone` is not; the database is 6,726 MB on `postgres:16-alpine`; memory available was 4,580 MB at
17:03 and 1,149 MB at 13:28 — it moves, because the box also runs taksunuspa, lokaldowoz, balispa and an
`ai-helper` stack with Ollama; the site is served by nginx on the host (`docker-compose.override.yml`, 25 July:
port 127.0.0.1:8100, the Caddy service switched off); the app runs `production` with **`base_url`
`https://app.yourdomain.com`** — the example address; a sweep round took between 1 and 6 minutes.

### K0 — BEFORE the deploy: what the first diagnostics could not print (read-only). The container's log is lost when it is replaced, so this comes first

Three of the filters in H4 were wrong, each a fault of this side: `grep -r` does not follow the symlinks
`sites-enabled` is made of, so part 5 printed nothing; the header filter wanted `x-frame:` where the header is
`x-frame-options:`, so part 6 printed only two lines and proves nothing about the others; and the exception filter
wanted a colon after the error's name, so part 1 printed the middleware frames and not the error.

```
cd /srv/brotherbot && echo "== 1 · the three exceptions: the error itself =="; docker compose logs --since 24h --no-log-prefix app 2>&1 | grep -A80 "Exception in ASGI application" | grep -E '^[ |+-]*[A-Za-z_.]*(Error|Exception|EndOfStream|WouldBlock|Cancelled[A-Za-z]*|Timeout[A-Za-z]*|Disconnect[A-Za-z]*)([:( ]|$)' | sed -E 's/^[ |+-]*//' | cut -c1-200 | sort | uniq -c | sort -rn | head -12; echo "== 2 · slow requests, with their seconds =="; docker compose logs --since 24h --no-log-prefix app 2>&1 | grep -oE "SLOW PAGE [0-9.]+s [A-Z]+ [^ ?]+" | awk '{n[$4 " " $5]++; s=$3; sub(/s$/,"",s); if (s+0>m[$4 " " $5]) m[$4 " " $5]=s+0} END {for (k in n) printf "%4d  slowest %5.1f s  %s\n", n[k], m[k], k}' | sort -rn | head -8; echo "== 3 · the site in nginx (the whole configuration is read through nginx itself) =="; sudo nginx -T 2>/dev/null | grep -nE '# configuration file|server_name|proxy_pass|proxy_read_timeout|proxy_send_timeout|proxy_connect_timeout|client_max_body_size|add_header|ssl_protocols|server_tokens|listen |location |limit_req' | grep -B6 -A28 'app.signalmesh.dev' | head -90; echo "== 4 · what a browser is sent =="; curl -s -o /dev/null -D - https://app.signalmesh.dev/login | grep -iE '^HTTP/|^(strict-transport-security|x-frame-options|x-content-type-options|referrer-policy|content-security-policy|permissions-policy|server):'
```

Correct: any output. Part 4 should show `strict-transport-security`, `x-frame-options: DENY`,
`x-content-type-options: nosniff` and `referrer-policy: same-origin` (the application sends all four in production
mode; this is the first time they are read from outside).

### K1 — the platform's own address, and the 5.226 line (ONE restart for both; the old container's log is saved first)

`base_url` is what every link the platform WRITES is built from: the login link in the "your account is approved"
e-mail and the review link in the registration notice both point to `app.yourdomain.com` today, and the
form-origin check accepts a post that names that host. The first part sets it in `.env` (a copy is kept; it goes
on only if `.env` holds one `BB_BASE_URL=` line or none); the second is the standard line, which starts the new
container with it.

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && { N=$(grep -c '^BB_BASE_URL=' .env || true); [ "$N" -le 1 ]; } && cp -p .env .env.bak-before-base-url && { if [ "$N" = "1" ]; then sed -i 's|^BB_BASE_URL=.*|BB_BASE_URL=https://app.signalmesh.dev|' .env; else printf '\nBB_BASE_URL=https://app.signalmesh.dev\n' >> .env; fi; } && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.226-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url)" && git status --short
```

Correct: `Fast-forward`, the build, then `5.226 production https://app.signalmesh.dev`, and nothing after it (`backups/`
and the override file are ignored now). To go back on the address alone: `cp -p .env.bak-before-base-url .env` and
the standard line.

### K2 — install the nightly backup (first run in the foreground — about a quarter of an hour — then ONE crontab line)

23:22 server time is 22:22 UTC in winter and 21:22 UTC in summer: twenty minutes after the daily rollover in both,
the quietest minutes this system has, and two minutes off the v7 jobs' five-minute marks. Fourteen dumps are kept
(about 12 GB of 106 GB free). The block reads the existing crontab into a file first, goes on only if the
`lane_live.py` line is in it, keeps a copy of it, and writes back every line it read plus one.

```
cd /srv/brotherbot && [ "$(docker compose exec -T app python -c 'import app; print(app.__version__)' | tr -d '\r')" = "5.226" ] && grep -q 'by COUNT of verified files' scripts/backup.sh && mkdir -p backups/nightly && T=$(mktemp) && crontab -l > "$T" && [ "$(grep -c 'lane_live.py' "$T")" = "1" ] && cp "$T" backups/nightly/crontab-before-$(date +%Y%m%d-%H%M).txt && BACKUP_KEEP=14 scripts/backup.sh && cat backups/nightly/LAST.json && grep -v 'scripts/backup.sh' "$T" > "$T.new" && echo '22 23 * * * BACKUP_KEEP=14 /srv/brotherbot/scripts/backup.sh >> /srv/brotherbot/backups/nightly/backup.log 2>&1' >> "$T.new" && crontab "$T.new" && rm -f "$T" "$T.new" && echo "crontab lines now: $(crontab -l | grep -c .)" && crontab -l | grep 'backup.sh' || echo "STOPPED — nothing was installed. Paste this output."
```

Correct: `dumping brotherbot to …partial`, `verified: about 800 MB · N tables with data · sha256 …`,
`done: … · kept 1 of at most 14 · off-site: NOT CONFIGURED …`, the JSON with `"ok": true`, `crontab lines now: 3`,
and the new line. From the next sweep the health board shows `backup_freshness` AMBER — "exists ONLY on the server
it backs up" — until the second server's receipt arrives (the bot-side note of 24 Nov, §1).

### K3 — after K1 and K2, ten minutes later: what the two new watchers and the verification say (read-only)

```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','HH24:MI:SS') || ' UTC · ' || left(detail, 400) from engineering_checks where name in ('backup_freshness','sweep_cadence') order by name"; docker compose logs --since 30m --no-log-prefix app 2>&1 | grep "SLOW SWEEP" | tail -5 | cut -c1-300; docker compose exec -T app python -m scripts.security_verify --keep 1,2,3,4,14 --admins 1,4 --full 14 | grep -E "^  (FAIL|WARN)|^RESULT"
```

Correct: `backup_freshness · AMBER · … exists ONLY on the server it backs up …`; `sweep_cadence · GREEN or AMBER ·
… the previous sweep took N s · where: <function> N s, …` — THAT line is the answer to "why is the sweep slow",
and it is read here before anything is changed; `RESULT — … FAIL 0`.

### K4 — the candle history audit again, from the image (read-only; a few minutes; the 5.226 version)

```
cd /srv/brotherbot && docker compose exec -T app nice -n 19 python -m scripts.candle_history --runs 12
```

Correct: any output. New in it: 4h against 15m and 5m directly; section W, the Binance witness (its control lines
must read "on time"); every absent bar of the 24/7 instruments in three honest classes. `docs/CANDLE_HISTORY_2026-11-24.md`
§5 step 1 is decided from this paste.

### K5 — Telegram for the admin (after the bot is saved on `/telegram` as #4; sends three REAL messages labelled TEST)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.admin_notice_test --deliver
```

Correct: as written under H6. The paste of 17:4x read `admin #4 … NOT reached by Telegram — no bot token is saved
on THIS account` — the token was not saved yet; rows exist for #2, #3 and #14, and a notice never uses them.

### K6 — the restore drill (a quiet hour: Saturday morning UTC; about half an hour in the background; its own container)

```
cd /srv/brotherbot && mkdir -p backups/drills && (nohup setsid scripts/restore_drill.sh > backups/drills/last-run.txt 2>&1 < /dev/null &); sleep 30; cat backups/drills/last-run.txt
```

Correct: `RESTORE DRILL · file backups/nightly/brotherbot-….dump`, the memory and disk lines, `starting
bb-restore-drill from postgres:16-alpine — no network, memory 768m, 1 CPU, its own volume`, `restoring …`. Or `NOT
STARTED — …` with its reason, and then nothing was done. Half an hour later:

```
cd /srv/brotherbot && cat backups/drills/last-run.txt; echo "memory lines logged: $(grep -c ' watch ' "$(ls -t backups/drills/restore-drill-*.log | head -1)") · drill containers left: $(docker ps -a --format '{{.Names}}' | grep -c restore-drill)"
```

Correct: `restored in N s without an error · lowest memory available during the drill: N MB`, six tables each with
its count in the backup beside the live count, `PASS — … restores`, and `drill containers left: 0`. `ABORTED by the
watchdog` is not a verdict on the backup: it means the box needed its memory, and the drill is tried again later.

### K7 — the page timings (the same quiet hour, after the drill has finished; several minutes)

```
cd /srv/brotherbot && A=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo); echo "memory available before: $A MB · load $(cut -d' ' -f1-3 /proc/loadavg)"; if [ "$A" -ge 900 ]; then docker compose exec -T app nice -n 19 python -m scripts.page_timing --limit 70; echo "memory available after: $(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo) MB"; else echo "NOT STARTED — under 900 MB of memory is available"; fi
```

Correct: one line per page with its status and seconds. It is the measurement; nothing is judged on the box.

## AFTER THE BOT SIDE'S REPLY OF 24 NOV — L1 (one read-only paste), then the backup pull in five steps

What this stands on: the bot side's three read-only blocks of 24 Nov 19:43–19:45 UTC (their note; our answer is
`docs/MESSAGE_TO_BOT_SIDE_2026-11-24_B.md`). The Windows box has OpenSSH 9.5, PowerShell 5.1, 91 GB free, runs
everything as Administrator and can open port 22 here. 5.227 is a DRAFT: L1 reads its tool from the branch and
leaves the running 5.226 untouched, as H5 did.

### L1 — every number the reply owes, and the read of this box for the backup key (read-only; about a minute)

Linux box.

```
cd /srv/brotherbot && echo "== 0 · the checkout =="; git rev-parse --abbrev-ref HEAD; git log --oneline -1; git fetch -q origin claude/quirky-shannon-oq04jz && git show FETCH_HEAD:scripts/reply_witness.py | docker compose exec -T app nice -n 19 python -; echo; echo "== L · this box, for the backup key =="; whoami; python3 --version; stat -c '%U:%G %a %n' /srv/brotherbot /srv/brotherbot/backups/nightly "$HOME/.ssh" "$HOME/.ssh/authorized_keys" 2>&1; echo "authorized_keys lines: $(grep -c . "$HOME/.ssh/authorized_keys" 2>/dev/null)"; echo "-- sshd settings that are set:"; grep -hvE '^[[:space:]]*(#|$)' /etc/ssh/sshd_config /etc/ssh/sshd_config.d/*.conf 2>&1; echo "-- this box's host key (public):"; ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub; cat /etc/ssh/ssh_host_ed25519_key.pub; echo "-- the last verified dump:"; cat backups/nightly/LAST.json; echo; ls -l backups/nightly | tail -5; echo "-- who sends the reporter's heartbeats (the Windows box's address as this box sees it):"; tail -n 40000 /var/log/nginx/access.log 2>/dev/null | grep -F '/api/v1/heartbeat' | awk '{print $1}' | sort | uniq -c | sort -rn | head -3; echo "-- lane-live-v3's reads of the desk, as nginx logged them (time, path, status):"; grep -hF 'lane-live-v3' /var/log/nginx/access.log /var/log/nginx/access.log.1 2>/dev/null | awk '{print $4, $7, $9}' | tail -40; echo "== end =="
```

Correct: any output, ending `== end ==`. It writes nothing: the first part SELECTs (its last line reads "Nothing was
written"), the second reads files. It prints no secret — the host key shown is the PUBLIC one, and
`authorized_keys` is only counted. What each part is read for:

- **W1** — 25 lines, one per bar the bot side read from the terminal. "+1 h" on all of them confirms from OUR table
  that 1h is an hour late in the week of 26–30 October on FX, gold, the index and the stock, as it is on crypto.
- **W2** — which of our VIX timeframes prints December's numbers; five bars from before the roll for the bot side.
- **W3** — v7 signals with a stop on the wrong side (their journal says 1), GBPUSD by its stop (theirs: 6 of 6 on
  a whole cent).
- **W4** — the platform's paper lane plans in v7's cells, cut four ways by the bias. Counts, not a verdict.
- **W5** — the first bar of every 1h, 15m and 5m series: the depth of a re-send. It goes to the bot side as it is.
- **L** — the user and the permissions the key's line will sit under; whether this box's `sshd` allows a key with a
  forced command (`PubkeyAuthentication`, `AuthorizedKeysFile`, any `Match` block, `AllowUsers`); the host key the
  Windows box must see; that last night's dump is verified; the Windows box's address for `from=`. If the last two
  parts print nothing, nginx's log is not readable by this user or lives elsewhere — say so, and the address is
  asked of the bot side instead.

### M — the backup pull, in five steps. NO BLOCK IS WRITTEN HERE YET: each is written from L1's paste

A line that grants a key is not handed over on the strength of a design. In order, and what each needs first:

1. **5.227 on the box** (the door, `scripts/offsite_door.py`, must exist at the path the key's line names). Its own
   line, after Shyam's word to merge and a read of the checkout.
2. **The key, on the Windows box** — made there, no passphrase, in `C:\SignalMeshBackups`, readable by Administrator
   only; its PUBLIC half is pasted back. The bot side's caution holds for this and every Windows step: until the
   console copy of the bridge is shown to be gone, nobody signs OUT of that desktop (closing the remote-desktop
   window is safe).
3. **`known_hosts`, on the Windows box** — one line, the host key L1 printed, written by hand; the fingerprint the
   Windows box sees (`ssh-keyscan` there) must equal the one L1 printed here. Two boxes, one fingerprint.
4. **The key's line, on this box** — `from="<the address L1 printed>",restrict,command="/usr/bin/python3
   /srv/brotherbot/scripts/offsite_door.py"` and the public key, appended to the user's `authorized_keys` with a
   copy of the file kept first. Then a test FROM the Windows box that the door refuses: `ssh … ls` must print
   `REFUSED`.
5. **The first run by hand, then the task** — `offsite_pull.ps1` once in a PowerShell window (it is untested on
   Windows: this run is its test); the platform's `backup_freshness` watcher must turn GREEN and name the Windows
   box; only then a task at 23:45, as Administrator, whose password Shyam types into the Task Scheduler window and
   nowhere else.

### L1 WAS PASTED (24 Nov, evening) — what it established, and what it did not

Read back in `docs/OPEN_ITEMS.md` (the entry of 21:10 UTC) and `docs/CANDLE_HISTORY_2026-11-24.md` §9. For the
steps under M: the user is `shyam`; `/srv/brotherbot` and `backups/nightly` are `shyam:shyam` 775; `~/.ssh` is 700
and holds NO `authorized_keys` yet; the host's Python is 3.12.3; `sshd` shows no `Match` block and no
`AllowUsers`; the host key is ED25519 `SHA256:YxQ3n9Zgx1lJiboa02PBEE/KRYLZuea9rEWR+KlJtPg`; the last verified
dump is `brotherbot-20261124-1815.dump`. **Not established:** the checkout's branch, head and version (the top
of the paste was cut off); the content of `/etc/ssh/sshd_config.d/50-cloud-init.conf` (not readable by `shyam`);
the Windows box's address (nginx's log is not readable by `shyam` — asked of the bot side instead).

### L2 — before ANY line that changes this box: the checkout, the version, and `sshd` as it really runs (read-only; asks for the `sudo` password once)

Linux box.

```
cd /srv/brotherbot && echo "== the checkout =="; git rev-parse --abbrev-ref HEAD; git log --oneline -1; git status --short | head -5; echo "== the version the service reports =="; docker compose exec -T app python -c "import app; print(app.__version__)"; docker compose ps --format '{{.Service}} {{.Status}}' | head -8; echo "== sshd, effective =="; sudo sshd -T 2>/dev/null | grep -iE '^(passwordauthentication|permitrootlogin|pubkeyauthentication|authorizedkeysfile|allowusers|allowgroups|kbdinteractiveauthentication) '; echo "== python and the dump =="; command -v python3; cat backups/nightly/LAST.json; echo; echo "== end =="
```

Correct: the branch and its head, the version (5.226 today), the services, six or seven `sshd` lines, the path of
`python3`, `LAST.json`, ending `== end ==`. It changes nothing. The 5.227 line and the key's line are written from
THIS paste. Two of the `sshd` lines are also a plain security reading for Shyam: `permitrootlogin` printed `yes`
in L1, and if `passwordauthentication` prints `yes` here, root can be tried by password from the internet.

### N1 — AFTER the bot side's pilot (EURUSD 1h re-sent), and not before: what the re-send did (read-only; under a minute)

Linux box.

```
cd /srv/brotherbot && echo "== EURUSD 1h: rows held, first and last =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select count(*) || ' rows · first ' || min(ts) || ' · last ' || max(ts) from candles where symbol='EURUSD' and tf='1h'"; echo "== the first three rows held =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select ts, \"open\", high, low, \"close\" from candles where symbol='EURUSD' and tf='1h' order by ts limit 3"; docker compose exec -T app nice -n 19 python -m scripts.candle_history --symbols EURUSD --runs 40; echo "== three small reads for the sender cards =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'v18 by status and outcome: ' || coalesce(status,'-') || ' / ' || coalesce(nullif(outcome,''),'(none)') || ' = ' || count(*) from signals where system='v18' group by status, outcome order by count(*) desc limit 12"; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'v18 payload keys of ' || signal_id || ': ' || (select string_agg(k, ', ' order by k) from jsonb_object_keys(raw_payload::jsonb) k) from signals where system='v18' and jsonb_typeof(raw_payload::jsonb)='object' order by id desc limit 3"; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'account ' || a.login || ' (trade_mode ' || coalesce(a.trade_mode::text,'?') || '): ' || count(t.id) || ' trade rows, ' || count(t.id) filter (where t.comment like 'NQ-%') || ' with an NQ- comment' from mt5_accounts a left join trades t on t.account_id=a.id group by a.login, a.trade_mode order by a.login"; echo "== the last verified dump, and the version, printed last =="; cat backups/nightly/LAST.json; echo; git log --oneline -1; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: any output. It runs from the image already on the box (5.226 has the tool). **Predicted, written before the
push:** for EURUSD the 4h-against-1h disagreements — 119 four-hour bars late, 595 early on 24 Nov — read 0 or close
to it; the "stored twice" count on 1h rises from 14 by about one per repaired week, each at a week's first or
last hour; 15m and 5m are unchanged (they were not sent). If it reads otherwise, nothing else is sent until it is
explained. **A third prediction (24 Nov, from the terminal's own read):** the first row is `2024-12-30 04:00` and holds
1.04247 | 1.04262 | 1.04243 | 1.04254.

### M — additions from L1 and from the bot side's note of 20:27 UTC (still no block: the address, the public key and 5.227 on the box come first)

- The script reaches the Windows box by `GET /downloads/offsite-pull.ps1` and its `.sha256` (5.227), as the reporter
  does; the bot side's prepare block downloads to a `.new` name, compares both hashes, and asks PowerShell to
  PARSE the file without running it. The file is plain ASCII (a test refuses any byte above 127).
- **Step 2, the key — the bot side's traps, in their words:** `ssh-keygen -N ""` from PowerShell 5.1 passes
  nothing (the empty argument is dropped) — make the key through `cmd /c` as one quoted line; a key made inside
  `C:\SignalMeshBackups` inherits the folder's permissions and the Users group can read it — inheritance is
  removed on the key file AND on the folder, Administrator alone is granted.
- **Step 3, `known_hosts`:** `StrictHostKeyChecking=yes` matches the NAME. With `-Remote shyam@app.signalmesh.dev`
  the one line is `app.signalmesh.dev ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKcJ1n7mOmiAqELfDH14Mf9t4Z7SVTmn7lbQMaSsnKqG`,
  and `ssh-keyscan -t ed25519 app.signalmesh.dev` on the Windows box must print that key.
- **Step 4, the key's line:** it creates `/home/shyam/.ssh/authorized_keys` (the file does not exist), mode 600,
  with ONE line. `from=` takes the Windows box's public address as the bot side states it.
- Port 5001 on the Windows box has TWO listeners (the service's process and a console copy, both since 18 Oct —
  the bot side's W3). Nobody signs out of that desktop.

## 5.227 AND 5.228 — P1 and P2. Merged on Shyam's word of 24 Nov ("so finish 1 to 4 then marge")

What P1 stands on: Shyam's paste of L2 (about 21:30 UTC) — the service reports `5.226`, the app container is up and
healthy, `LAST.json` reads ok. **Its first lines were cut off, as L1's were: the checkout's branch and head were NOT
read.** So P1 does not take them on trust — it refuses unless the checkout is on `claude/quirky-davinci-8wvfxd`
with a clean tree, and prints the head before and after. No migration, no `.env` change. It does not touch the
database, the crontab, the hunters or anything of the bot side's.

**Do not run P1 while the bot side's pilot push is running, and not between 22:20 and 22:35 UTC** (the nightly dump).
The update replaces the app container; for a minute or two the reporter's posts are not answered.

### P1 — the update to 5.228 (one restart; the old container's log is saved first)

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short)" ] && echo "head before: $(git log --oneline -1)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.228-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url)" && echo "head after: $(git log --oneline -1)" && ls -l scripts/offsite_door.py scripts/offsite_pull.ps1 && git status --short && echo "== P1 done =="; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed files: $(git status --short | wc -l). Paste everything above."; }
```

Correct: `head before: dad2b91 …` (or whatever the box holds — it is read here for the first time since the
afternoon), `Fast-forward`, the build, then `5.228 production https://app.signalmesh.dev`, `head after: …`, the two
files listed, and `== P1 done ==`. If it prints `STOPPED`, nothing was changed after the line that refused: paste it.
To go back: read `head before` from this paste and ask — a rollback is a command and gets its own witness.

### P2 — ten minutes after P1: what the sweep takes now, and that the health report tells the truth (read-only)

Linux box.

```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','HH24:MI:SS') || ' UTC · ' || left(detail, 400) from engineering_checks where name in ('backup_freshness','sweep_cadence') order by name"; docker compose logs --since 15m --no-log-prefix app 2>&1 | grep -E "SLOW SWEEP|SLOW PAGE|event reaction recorder" | tail -12 | cut -c1-300; docker compose exec -T app python -m scripts.health_report | grep -E "D3 ·|signals carry all three|BETWEEN the entry" | cut -c1-420; curl -s -o /dev/null -w "download route: %{http_code}\n" https://app.signalmesh.dev/downloads/offsite-pull.ps1.sha256
```

Correct: `sweep_cadence · … the previous sweep took N s · where: …` — **N is the measurement of 5.228**; on 24 Nov it
was 332 s with `reaction.record_reactions` 204 s of it, and that name should now be small or absent from the
line. No number is promised here: a pair that has never produced a row is still asked every sweep, and how many
the box holds is what this paste shows. Then the D3 lines: **one FAIL, naming `v7-GBPUSD:AL-BUY-GBPUSD-1793151900`
and saying it is NOT a break-even stop** — that FAIL is true and stays until 27 Nov 02:08 UTC. Then
`download route: 200`.

## AFTER P2 (24 Nov, 22:16 UTC) — Q1, one read-only paste

P2's paste, read back: `sweep_cadence` GREEN, the previous sweep 152 s (it was 332 s) with `reaction.record_reactions`
39 s (it was 204 s); the download route answers 200; D3 prints its FAIL — with TWO rows, the known v7 one and a new
one of the `NQ-EA`. P1's own output was not pasted, and P2's first lines were cut: the version line has not been
read. So Q1 prints the checkout and the version LAST, where a cut top cannot lose them.

### Q1 — the contract table for the bot side, the two wrong-side stops from their senders' own posts, and what the recorder still measures (read-only; under a minute)

Linux box.

```
cd /srv/brotherbot && git fetch -q origin claude/quirky-shannon-oq04jz && git show FETCH_HEAD:scripts/reply_witness.py | docker compose exec -T app nice -n 19 python - --only W6,W7,W8; echo "== the checkout and the version, printed last =="; git rev-parse --abbrev-ref HEAD; git log --oneline -1; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: three sections and `Nothing was written`, then the branch, its head (`7812b1e` if P1 ran) and `5.228`,
ending `== end ==`. It reads the tool from the draft branch and leaves the running release untouched. What each
part is for:

- **W6** — fourteen lines, one per instrument: the broker's contract size as the reporter's heartbeat recorded
  it. It goes to the bot side as printed; a line that says NO ROW is an answer too.
- **W7** — the two signals with their stop on the wrong side. For each: the sender's own words, its `risk` beside
  |entry − sl|, `account_mode` (demo or real), and every post of it with the stop each carried. **The line to read
  for the NQ-EA row is "ONE stop on every post" (sent that way) or "different stops … MOVED" (moved after).**
- **W8** — how many (event, asset) pairs the recorder still measures on every sweep, by reason, with seconds.
  The largest group that can never produce a row is the next cut, and it gets its own proof first.

## 5.229 TO 5.231 — R1 and R2. Merged on Shyam's word of 25 Nov ("Mergeand give final update command")

What R1 stands on: his paste of Q1 (24 Nov, 22:54 UTC) — the checkout is `claude/quirky-davinci-8wvfxd` at `7812b1e`,
the service reports `5.228`. That was eleven hours before the merge, so R1 takes none of it on trust: it refuses
unless the checkout is on that branch with a clean tree, prints the head before and after, and prints the version
LAST (three pastes of 24 Nov lost their first lines). No migration, no `.env` change; it does not touch the
database, the crontab, the hunters or anything of the bot side's. The reporter file and `scripts/offsite_pull.ps1`
are unchanged, so the bot side's pilot block and its prepare block keep their hashes.

**Not while the bot side's pilot push is running, and not between 22:15 and 22:40 UTC** (the nightly dump). The update
replaces the app container; for a minute or two the reporter's posts are not answered.

### R1 — the update to 5.231 (one restart; the old container's log is saved first)

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short)" ] && echo "head before: $(git log --oneline -1)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.231-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && echo "head after: $(git log --oneline -1)" && git status --short && echo "== R1 done · the version the service reports: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed files: $(git status --short | wc -l). Paste everything above."; }
```

Correct: `head before: 7812b1e …`, `Fast-forward`, the build, `head after: …` (the merge of pull request 138), then
`== R1 done …` and as the LAST line `5.231 production https://app.signalmesh.dev`. If it prints `STOPPED`, nothing
after the line that refused ran: paste it. To go back: read `head before` from this paste and ask.

### R2 — the report, fifteen minutes after R1 (read-only; about a minute)

Linux box.

```
cd /srv/brotherbot && docker compose exec -T app nice -n 19 python -m scripts.senders_check; echo; echo "== the sweep =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','HH24:MI:SS') || ' UTC · ' || left(detail, 400) from engineering_checks where name in ('backup_freshness','sweep_cadence') order by name"; docker compose logs --since 20m --no-log-prefix app 2>&1 | grep -E "SLOW SWEEP|SLOW PAGE|Traceback" | tail -12 | cut -c1-300; echo "== the health report, D3 =="; docker compose exec -T app python -m scripts.health_report | grep -E "D3 ·|signals carry all three|BETWEEN the entry|MOVED it after" | cut -c1-460; echo "== the page =="; curl -s -o /dev/null -w "sources without a login: %{http_code}\n" https://app.signalmesh.dev/sources; echo "== the version, printed last =="; git log --oneline -1; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: any output, ending `== end ==`. What each part is read for:

- **The sender cards.** Three lines `OK` — or `FALLS BACK` with the database's own error, which is an answer too:
  the page then reads that sender row by row and still shows the card. Then every card with its lines. **These
  are the numbers to lay beside the page when it is opened; no line is a verdict, and a line marked UNPROVEN or
  EARLY is not judged.**
- **The sweep.** `sweep_cadence · … the previous sweep took N s · where: …`. On 5.228 it read 152 s outside the
  nightly dump and 194–253 s inside it, with `reaction.record_reactions` at 39–68 s. 5.231 removed the recorder's
  1,699 separate reads, so that name should now be small or gone; `collector.record_all` (54–75 s) is untouched
  and will still be there. No number is promised.
- **D3.** ONE row still fails — `v7-GBPUSD:AL-BUY-GBPUSD-1793151900`, until 27 Nov 02:08 UTC — and the NQ-EA row is
  now on a line of its own that says the sender MOVED the stop, with "the plan's own stop was 41.09".
- **The page.** `sources without a login: 302` (or 303/401): it is not public. The look itself is his to see, at
  `https://app.signalmesh.dev/sources`, GROUP S between the paper group and the last one; for the first ten
  minutes after the update it may read "NOT LOADED YET" — that is the background count, not a fault.

## 5.232 AND 5.233 — T1 and T2. Merged on Shyam's word of 25 Nov ("just finish emergency work and marge")

What T1 stands on: his paste of N1 (25 Nov, 10:59 UTC) — checkout `claude/quirky-davinci-8wvfxd` at `4dee077`, the
service reports `5.231`. T1 checks the branch and the tree itself and refuses otherwise; the version is printed
last. No migration, no `.env` change. The reporter file and `scripts/offsite_pull.ps1` are unchanged.

**Not while the bot side's re-send is running, and not between 22:15 and 22:40 UTC.**

### T1 — the update to 5.233 (one restart; the old container's log is saved first)

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short)" ] && echo "head before: $(git log --oneline -1)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.233-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && echo "head after: $(git log --oneline -1)" && git status --short && echo "== T1 done · the version the service reports: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed files: $(git status --short | wc -l). Paste everything above."; }
```

Correct: `head before: 4dee077 …`, `Fast-forward`, the build, `head after: …`, and as the LAST line
`5.233 production https://app.signalmesh.dev`. `STOPPED` means nothing after the refusing line ran: paste it.

### T2 — the report, fifteen minutes after T1 (read-only)

Linux box.

```
cd /srv/brotherbot && docker compose exec -T app python -c "
from app.database import SessionLocal
from app.services.position_card import cards
db = SessionLocal()
for c in cards(db):
    print(c['symbol'].ljust(8), c['state'].ljust(8), str(c.get('bars')).rjust(6), 'bars from', c.get('history_from'), '|', ' · '.join(r['name'].split(' (')[0] + ' ' + r['text'] for r in c['rows']) or c.get('note'))
db.close()"; echo "== the sender cards, their first table only =="; docker compose exec -T app nice -n 19 python -m scripts.senders_check | grep -E "^  (OK|FALLS)|^  S[0-9]|by signal type|by plan kind|^        [A-Z]" | head -40; echo "== the sweep =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select name || ' · ' || status || ' · ' || left(detail, 300) from engineering_checks where name = 'sweep_cadence'"; docker compose logs --since 20m --no-log-prefix app 2>&1 | grep -E "SLOW PAGE|Traceback" | tail -8 | cut -c1-200; echo "== the routes =="; for u in sources/senders market/positions; do curl -s -o /dev/null -w "$u without a key: %{http_code}\n" https://app.signalmesh.dev/api/v1/$u; done; echo "== the version, printed last =="; git log --oneline -1; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: one line per asset with its position figures (or UNKNOWN / STALE with the reason); the Pine card's first
table now split by its id's prefix (`PB- (id prefix)` …) instead of one UNKNOWN line; the sweep line; both routes
answering 401 or 403 without a key; `5.233` and `== end ==`. Then one look by eye: `/desk` (the card is at the
bottom of the page) and `/evidence-board` (section E).

## AFTER T2 — U1, three small reads (25 Nov; no release, nothing changes)

T2 showed all 31 of Pine's outcomes on ids that begin `SIG-`, and none on the 587 that carry Pine's own id
(`PB-`, `SS-`). U1 tells which of two things that is, and cuts the MT5 sensor's losses by side.

### U1 — read-only; a few seconds

Linux box.

```
cd /srv/brotherbot && echo "== U1a · Pine's signals by the first word of their id ==" && docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -c "select split_part(signal_id,'-',1) as id_word, status, coalesce(nullif(outcome,''),'none') as outcome, count(*) as n, min(created_at)::date as first, max(created_at)::date as last from signals where system='v18' group by 1,2,3 order by 1, 4 desc"; echo "== U1b · is one alert stored twice =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select count(*) || ' of ' || (select count(*) from signals where system='v18' and signal_id like 'SIG-%') || ' SIG- rows have a twin under one of the Pine ids (same asset, side and entry, within five minutes)' from signals a where a.system='v18' and a.signal_id like 'SIG-%' and exists (select 1 from signals b where b.system='v18' and b.signal_id not like 'SIG-%' and b.symbol=a.symbol and b.direction=a.direction and b.entry=a.entry and abs(extract(epoch from (b.created_at-a.created_at)))<300)"; echo "== U1c · the MT5 sensor's outcomes by asset and side =="; docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -c "select symbol, direction, sum((outcome='win')::int) as wins, sum((outcome='loss')::int) as losses from signals where system='mt5' and outcome in ('win','loss') group by 1,2 order by 1,2"; echo "== the version, printed last =="; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

How to read it. **U1a:** if the `PB` and `SS` lines are all `pending` or `rejected`, no outcome is owed and the
council simply took few; if any is `approved`, `executed` or `closed` with outcome `none`, an outcome is not
reaching rows under Pine's own id — a fault to find with the bot side. The `first` and `last` columns say whether
`SIG` stops where `PB`/`SS` begin. **U1b:** a count above 0 means one alert is stored twice (once under each id)
and "981 sent" counts it twice. **U1c:** GOLD and SILVER, BUY against SELL — every cell with its own n. The three
queries were run here on a PostgreSQL 16 with made-up rows (they parse and answer); the box's rows are the test.

## 5.234 — U2 (read-only, now), then V1 and V2 after the merge

### U2 — four small reads (read-only; a few seconds; any version)

Linux box.

```
cd /srv/brotherbot && echo "== U2a · signals of the last 7 days by sender and state ==" && docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -c "select system, status, count(*) as n, max(created_at)::timestamp(0) as newest from signals where created_at > now() - interval '7 days' group by 1,2 order by 1,3 desc"; echo "== U2b · closed trades the executors reported, by sender and id word =="; docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -c "select system, split_part(signal_ref,'-',1) as id_word, coalesce(raw_payload->>'outcome','none') as outcome, count(*) as n, count(distinct signal_ref) as signals, min(created_at)::date as first, max(created_at)::date as last from decision_events where raw_payload->>'kind' like 'executor_outcome%' group by 1,2,3 order by 1,2,4 desc"; echo "== U2c · entry, stop and first target of every sender, last 30 days (median, in percent of price) =="; docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -c "select system, coalesce(raw_payload->>'plan_kind', raw_payload->>'type', split_part(signal_id,'-',1)) as kind, count(*) as n, round((percentile_cont(0.5) within group (order by abs(entry-sl)/entry*100))::numeric,3) as stop_pct, round((percentile_cont(0.5) within group (order by abs(tp1-entry)/entry*100))::numeric,3) as tp1_pct, round((percentile_cont(0.5) within group (order by abs(tp1-entry)/abs(entry-sl)))::numeric,2) as rr_tp1, round((percentile_cont(0.5) within group (order by abs(tp2-entry)/abs(entry-sl)))::numeric,2) as rr_tp2, round((percentile_cont(0.5) within group (order by rr))::numeric,2) as rr_sent, sum((abs(tp1-entry) < abs(entry-sl))::int) as tp1_nearer_than_stop from signals where entry > 0 and sl > 0 and tp1 > 0 and entry <> sl and created_at > now() - interval '30 days' group by 1,2 order by 1,3 desc"; echo "== U2d · the last verified dump (for the bot window, before block R) =="; python3 -c "import json,datetime as d; l=json.load(open('backups/nightly/LAST.json')); age=(d.datetime.now(d.timezone.utc).replace(tzinfo=None)-d.datetime.strptime(l['finished'],'%Y-%m-%dT%H:%M:%SZ')).total_seconds()/3600; print('DUMP OK' if l.get('ok') is True and age<26 else 'DUMP NOT OK','|',l.get('file'),'| finished',l['finished'],'| age',round(age,1),'h')"; echo "== the version, printed last =="; date -u +%Y-%m-%dT%H:%MZ; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

How to read it. **U2a:** which senders' rows carry pending / approved / executed — the rows the old "brain plan"
could pick up. **U2b:** where the council's closed trades are recorded since August (the executors' own reports,
by id word) — the Pine card must read THESE, not the signal row's empty outcome. **U2c:** per sender and kind, the
median stop and first target in percent of price, the reward ÷ risk to TP1 and TP2 from the prices, the R:R the
sender sent, and how many plans have a first target NEARER than the stop. **U2d:** `DUMP OK | file | finished |
age` — the bot window's condition before block R. All four were tried here on PostgreSQL 16 with made-up rows.

### V1 — the update to 5.234 (one restart; the old container's log is saved first) — ONLY after the merge

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short)" ] && echo "head before: $(git log --oneline -1)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.234-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && echo "head after: $(git log --oneline -1)" && git status --short && echo "== V1 done · the version the service reports: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed files: $(git status --short | wc -l). Paste everything above."; }
```

Correct: `head before: 8134cd2 …`, `Fast-forward`, the build, `head after: …`, and as the LAST line
`5.234 production https://app.signalmesh.dev`. `STOPPED` means nothing after the refusing line ran: paste it.

### V2 — whose plan each page now shows (read-only)

Linux box.

```
cd /srv/brotherbot && docker compose exec -T app python -c "
from app.database import SessionLocal
from app.services import brain_view as B
db = SessionLocal()
for s in ('GOLD', 'SILVER', 'BTC', 'EURUSD', 'US100'):
    p = B._plan(db, s); print(s.ljust(7), 'BRAIN PLAN:', p.get('state'), p.get('signal_id', ''), p.get('system', ''), '|', p.get('sender', p.get('note', ''))[:70])
    for o in B._other_plans(db, s).get('rows', []): print('        beside it:', o['system'].ljust(6), o['state'].ljust(5), o['direction'].ljust(4), 'reward/risk to TP1', o['rr_tp1'], '|', o['age_h'], 'h old |', o['signal_id'][:40])
db.close()"; echo "== the version, printed last =="; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: per asset one `BRAIN PLAN:` line whose system is `v18` (or `NEVER_POSTED`), and under it one `beside it:`
line per other sender (`NQ-EA`, `mt5`) with its own reward/risk; `5.234`; `== end ==`. Then one look at
`/brain-view`.

## W1 — the NRTR EAs' closed plans cut by the EA's own context (read-only; no release, no restart)

Shyam's request of 25 Nov (seven cuts, n in every cell, under 100 marked, find on the first 80 % of days and
confirm on the last 20 %). The script is read from the working branch and run inside the app container; it reads
`signals` and `webhook_logs` and writes nothing. It may take a minute or two (it reads every event the EA posted).

Linux box.

```
cd /srv/brotherbot && git fetch -q origin claude/quirky-shannon-oq04jz && git show FETCH_HEAD:scripts/ea_context_cut.py | docker compose exec -T app nice -n 19 python -; echo "== the checkout, printed last =="; git log --oneline -1 | cut -c1-60; echo "== end =="
```

Correct: a header with the number of plans, the FIND / CONFIRM dates and how many plans have a context taken BEFORE
their outcome; then per plan kind the seven cuts, each line `FIND wins/closed rate (interval) | CONFIRM … | word`;
the line `SELECTION, DISCLOSED`; `== read-only · platform 5.234 · end ==`; the checkout line. Paste all of it.

## X1 — WHY THE SITE ANSWERS 504 (1 Dec 2026; read-only; under a minute; changes nothing)

Shyam: "app signalmash most time 504 Gateway Time-out". A 504 is nginx giving up on the app after its read
timeout. Before any command that changes something, this block reads: the box's load and memory; each container's
CPU and memory; the zombies by name; from the app's own log of the last six hours — worker restarts, waits for a
database connection, the app's own SLOW PAGE lines by path, the requests by path and by caller; nginx's upstream
timeouts by path and its timeout setting; the database's sessions, oldest queries and biggest tables; the
terminal container's own timeouts; and the branch, head and version, printed last.

Linux box.

```
cd /srv/brotherbot && echo "== X1 · $(date -u +%Y-%m-%dT%H:%MZ) · load and memory ==" && uptime && free -m | sed -n 1,3p; echo "== containers: cpu, memory, processes =="; docker stats --no-stream --format '{{.Name}} | cpu {{.CPUPerc}} | mem {{.MemUsage}} | pids {{.PIDs}}' | head -14; echo "== zombies: count, parent pid, name =="; ps -eo stat,ppid,comm | awk '$1 ~ /^Z/ {print $2, $3}' | sort | uniq -c | sort -rn | head -6; echo "== the app's own log, last 6 hours =="; docker compose logs --since 6h --no-log-prefix app 2>&1 | awk '/Started server process/{st++} /Child process|died|Waiting for child/{dead++} /QueuePool limit|TimeoutError/{pool++} /Traceback/{tb++} /terminal v18 pull failed/{tv++} /SLOW PAGE/{ if (match($0, /SLOW PAGE [0-9.]+s [A-Z]+ [^ ]+/)) { split(substr($0, RSTART, RLENGTH), a, " "); p=a[5]; sn[p]++; if (a[3]+0 > sm[p]) sm[p]=a[3]+0 } } /"(GET|POST) /{ if (match($0, /"(GET|POST) [^ ?"]+/)) { p=substr($0, RSTART+1, RLENGTH-1); rq[p]++; n++; if ($0 ~ /" 5[0-9][0-9]/) e5[p]++; split($0, c, ":"); gsub(/^[^0-9]*/, "", c[2]); ip[c[2]]++ } } END { printf "workers started %d · worker deaths %d · pool waits %d · tracebacks %d · terminal pull failed %d · requests %d\n", st, dead, pool, tb, tv, n; print "-- SLOW PAGE by path: count, slowest seconds"; for (p in sn) printf "%6d %7.1f %s\n", sn[p], sm[p], p | "sort -rn | head -14"; close("sort -rn | head -14"); print "-- requests by path: count (and 5xx)"; for (p in rq) printf "%7d %5d %s\n", rq[p], e5[p], p | "sort -rn | head -16"; close("sort -rn | head -16"); print "-- requests by caller"; for (i in ip) printf "%7d %s\n", ip[i], i | "sort -rn | head -4" }'; echo "== nginx: upstream timeouts by path (last 4000 error lines) and its timeout setting =="; { tail -n 4000 /var/log/nginx/error.log 2>/dev/null || sudo -n tail -n 4000 /var/log/nginx/error.log 2>/dev/null || echo "error.log not readable by this user"; } | grep "upstream timed out" | sed -E 's/.*request: "[A-Z]+ ([^ ?"]+).*/\1/' | sort | uniq -c | sort -rn | head -10; grep -rhoE "proxy_(read|connect|send)_timeout[^;]*" /etc/nginx/sites-enabled /etc/nginx/conf.d /etc/nginx/nginx.conf 2>/dev/null | sort | uniq -c | head -5; echo "== database: sessions, oldest queries, biggest tables =="; docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -Atc "select 'sessions ' || count(*) || ' of ' || current_setting('max_connections') || ' · active ' || count(*) filter (where state='active') || ' · idle in transaction ' || count(*) filter (where state like 'idle in transaction%') || ' · waiting on a lock ' || count(*) filter (where wait_event_type='Lock') from pg_stat_activity" -c "select round(extract(epoch from now()-query_start)) || ' s · ' || state || ' · ' || left(regexp_replace(query, '\s+', ' ', 'g'), 110) from pg_stat_activity where state <> 'idle' and pid <> pg_backend_pid() order by query_start limit 6" -c "select relname || ' · ' || pg_size_pretty(pg_total_relation_size(relid)) || ' · rows ' || n_live_tup || ' · dead ' || n_dead_tup from pg_stat_user_tables order by pg_total_relation_size(relid) desc limit 8" -c "select name || ' · ' || status || ' · ' || left(detail, 200) from engineering_checks where name = 'sweep_cadence'"; echo "== the terminal container, last 30 minutes =="; TC=$(docker ps --format '{{.Names}}' | grep -i terminal | head -1); echo "container: ${TC:-none found} · $(docker ps --format '{{.Names}} {{.Status}}' | grep -i terminal | head -1)"; [ -n "$TC" ] && docker logs --since 30m "$TC" 2>&1 | awk '/ReadTimeout|timed out|ProviderError| 504| 502/{bad++} END {printf "lines %d · lines naming a timeout or 502/504 from SignalMesh: %d\n", NR, bad}'; echo "== versions, printed last =="; echo "branch $(git rev-parse --abbrev-ref HEAD) · changed files $(git status --short | wc -l)"; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Paste all of it. No update or restart command is written before this is read (LIVE BEFORE COMMAND).

## X2 — WHY THE WORKERS DIE (1 Dec; read-only; a few seconds; changes nothing)

X1 showed about 8 worker deaths in six hours and requests waiting up to 165 s. X2 reads: the number of cores;
each worker's age, CPU time, memory and threads; whether the kernel killed anything for memory; what the app
logged just before each worker died; the errors by kind; nginx's answers by status and its upstream timeouts
(X1's section printed nothing — a fault of that block); the database container; the one changed file of the
checkout; branch, head, version and the uvicorn version, last.

Linux box.

```
cd /srv/brotherbot && echo "== X2 · $(date -u +%Y-%m-%dT%H:%MZ) · cores $(nproc) ==" && M=$(docker inspect -f '{{.State.Pid}}' brotherbot-app-1) && echo "== the app's processes: age, cpu time used, memory (MB), threads ==" && ps -o pid,etime,time,rss,nlwp,stat,comm --ppid "$M" | awk 'NR==1 {print; next} $6 ~ /^Z/ {z++; next} {printf "%s %12s %10s %6d MB %4s %s %s\n", $1, $2, $3, $4/1024, $5, $6, $7} END {print "zombies under the app master: " z+0}'; ps -o pid,etime,time,rss,comm -p "$M" | tail -1; echo "== did the kernel kill anything for memory =="; K=$( (dmesg -T 2>/dev/null || sudo -n dmesg -T 2>/dev/null || journalctl -k --no-pager -n 3000 2>/dev/null) | grep -iE "out of memory|oom-kill|killed process" | tail -5); echo "${K:-no out-of-memory line found (or the kernel log is not readable by this user)}" | cut -c1-200; echo "== what the app logged just before each worker died (last 6 h) =="; docker compose logs --since 6h --no-log-prefix app 2>&1 | grep -B3 "Child process" | cut -c1-170 | tail -24; echo "== the errors in the app log, by kind (last 6 h) =="; docker compose logs --since 6h --no-log-prefix app 2>&1 | grep -E "^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Timeout)\b" | cut -c1-110 | sort | uniq -c | sort -rn | head -8; echo "== nginx: answers by status (last 20000 requests) and upstream timeouts by path =="; { tail -n 20000 /var/log/nginx/access.log 2>/dev/null || sudo -n tail -n 20000 /var/log/nginx/access.log 2>/dev/null; } | awk '{s[$9]++} END {for (k in s) printf "%s:%d  ", k, s[k]; print ""}'; E=$( { tail -n 4000 /var/log/nginx/error.log 2>/dev/null || sudo -n tail -n 4000 /var/log/nginx/error.log 2>/dev/null; } | grep "upstream timed out" | sed -E 's/.*request: "[A-Z]+ ([^ ?"]+).*/\1/' | sort | uniq -c | sort -rn | head -8); echo "${E:-no upstream-timeout line found (or the nginx logs are not readable by this user)}"; echo "== the database container and the one changed file =="; docker stats --no-stream --format '{{.Name}} | cpu {{.CPUPerc}} | mem {{.MemUsage}}' brotherbot-db-1 brotherbot-app-1; git status --short | cut -c1-80; echo "== versions, printed last =="; echo "branch $(git rev-parse --abbrev-ref HEAD)"; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app, uvicorn; print(app.__version__, 'uvicorn', uvicorn.__version__)"; echo "== end =="
```

Paste all of it.

## 5.236 — Y1 (the update) and Y2 (the proof). The live state was witnessed in X2 (1 Dec 13:16 UTC)

Witnessed: branch `claude/quirky-davinci-8wvfxd`, head `f2f8098`, `5.235`, one UNTRACKED file `deploy-5.235.log`
(left alone; the guard below ignores untracked files and refuses on a changed TRACKED one).

### Y1 — the update to 5.236 (builds and starts `app` and the new `sweeper`; about five minutes; the site is away for some seconds)

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.236-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && { grep -q 'VERSION = "5.236"' app/version.py || { echo "the branch does not carry 5.236 yet - pull request 141 is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && echo "== the two services ==" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the sweeper's own log ==" && docker compose logs --no-log-prefix --tail 4 sweeper 2>&1 | cut -c1-160 && echo "== the web workers must say they do not sweep: lines naming a sweeper lock in the app log (0 is correct) ==" && { docker compose logs --no-log-prefix app 2>&1 | grep -c "sweeper lock" || true; } && echo "== Y1 done · the version the service reports: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url, 'web sweeps:', g().sweeper_enabled)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed tracked files: $(git status --short --untracked-files=no | wc -l). Paste everything above."; }
```

Correct: `head before: f2f8098 …`, `Fast-forward`, two builds, both containers started, `head after: …`, the two
services `running`, the sweeper's line "sweeper process started — platform 5.236", `0` lines naming a sweeper lock
in the app log, and LAST `5.236 production https://app.signalmesh.dev web sweeps: False`. `STOPPED` = nothing after
the refusing step ran: paste it.

### Y2 — fifteen minutes after Y1 (read-only)

Linux box.

```
cd /srv/brotherbot && echo "== Y2 · $(date -u +%Y-%m-%dT%H:%MZ) ==" && M=$(docker inspect -f '{{.State.Pid}}' brotherbot-app-1) && echo "== the web workers: age, cpu time, memory, threads (all the same age = none was killed) ==" && ps -o pid,etime,time,rss,nlwp,stat,comm --ppid "$M" | awk 'NR==1 {print; next} $6 ~ /^Z/ {z++; next} {printf "%s %12s %10s %6d MB %4s %s %s\n", $1, $2, $3, $4/1024, $5, $6, $7} END {print "zombies under the app master: " z+0}'; echo "== containers =="; docker stats --no-stream --format '{{.Name}} | cpu {{.CPUPerc}} | mem {{.MemUsage}} | pids {{.PIDs}}' brotherbot-app-1 brotherbot-sweeper-1 brotherbot-db-1; docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper; echo "== the sweep: how long, and which step gained memory =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select name || ' · ' || status || ' · ' || left(detail, 420) from engineering_checks where name = 'sweep_cadence'"; docker compose logs --no-log-prefix --tail 3 sweeper 2>&1 | cut -c1-160; echo "== the app since the update: worker deaths, pool waits, slow pages =="; docker compose logs --no-log-prefix app 2>&1 | awk '/Child process/{d++} /QueuePool limit/{q++} /SLOW PAGE/{s++; if (match($0, /SLOW PAGE [0-9.]+s [A-Z]+ [^ ]+/)) { split(substr($0, RSTART, RLENGTH), a, " "); sn[a[5]]++; if (a[3]+0 > sm[a[5]]) sm[a[5]]=a[3]+0 } } /"(GET|POST) /{n++} END {printf "requests %d · worker deaths %d · pool waits %d · slow pages %d\n", n, d, q, s; for (p in sn) printf "%6d %7.1f %s\n", sn[p], sm[p], p | "sort -rn | head -8"}'; echo "== versions, printed last =="; echo "branch $(git rev-parse --abbrev-ref HEAD)"; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

Correct: four web workers of the SAME age (none killed) and a few hundred MB each; zombies 0; `sweeper | running`;
the `sweep_cadence` line with "memory of the sweeping process … gained while running: …"; worker deaths 0; and
few or no slow pages. Paste all of it — the memory line names the step to look at next.

## AFTER 5.236 — Y3 (read-only, any time) and Z1 (the update to 5.237, only after its merge)

### Y3 — does the sweeper's memory level off or climb to its limit (read-only; a few seconds)

Linux box.

```
cd /srv/brotherbot && echo "== Y3 · $(date -u +%Y-%m-%dT%H:%MZ) ==" && echo "== the sweeper container: restarts, killed for memory, started ==" && docker inspect -f 'restarts {{.RestartCount}} · killed for memory {{.State.OOMKilled}} · started {{.State.StartedAt}} · state {{.State.Status}}' brotherbot-sweeper-1 && docker stats --no-stream --format '{{.Name}} | cpu {{.CPUPerc}} | mem {{.MemUsage}} | pids {{.PIDs}}' brotherbot-app-1 brotherbot-sweeper-1; echo "== the newest sweep: how long, and what gained memory =="; docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select to_char(last_run_at at time zone 'utc', 'HH24:MI') || ' UTC · ' || status || ' · ' || left(detail, 420) from engineering_checks where name = 'sweep_cadence'"; echo "== the sweeper's log: starts and snapshots computed =="; docker compose logs --no-log-prefix sweeper 2>&1 | grep -E "sweeper process started|computed in|SWEEP MEMORY|Traceback|Killed" | tail -10 | cut -c1-150; echo "== the web workers: age, cpu time, memory =="; M=$(docker inspect -f '{{.State.Pid}}' brotherbot-app-1); ps -o pid,etime,time,rss,nlwp,stat,comm --ppid "$M" | awk 'NR==1 {print; next} $6 ~ /^Z/ {z++; next} {printf "%s %12s %10s %6d MB %4s %s %s\n", $1, $2, $3, $4/1024, $5, $6, $7} END {print "zombies under the app master: " z+0}'; echo "== the app since the update: worker deaths, pool waits, slow pages =="; docker compose logs --no-log-prefix app 2>&1 | awk '/Child process/{d++} /QueuePool limit/{q++} /SLOW PAGE/{s++; if (match($0, /SLOW PAGE [0-9.]+s [A-Z]+ [^ ]+/)) { split(substr($0, RSTART, RLENGTH), a, " "); sn[a[5]]++; if (a[3]+0 > sm[a[5]]) sm[a[5]]=a[3]+0 } } /"(GET|POST) /{n++} END {printf "requests %d · worker deaths %d · pool waits %d · slow pages %d\n", n, d, q, s; for (p in sn) printf "%6d %7.1f %s\n", sn[p], sm[p], p | "sort -rn | head -8"}'; echo "== versions, printed last =="; echo "branch $(git rev-parse --abbrev-ref HEAD)"; git log --oneline -1 | cut -c1-60; docker compose exec -T app python -c "import app; print(app.__version__)"; echo "== end =="
```

How to read it: `restarts 0 · killed for memory false` and a memory that stays about the same between two pastes
= it levelled off. `restarts` above 0 or `killed for memory true` = it climbed to 3 GB and compose restarted it
(the site is not affected; the sweep loses one round) — then the step named on the sweep line is the next work.

### Z1 — the update to 5.237 (rebuilds `app` and `sweeper`, as Y1 did; the site is away for some seconds)

Both containers must run the same version: a snapshot written by one version is read as cold by another.

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.237-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && { grep -q 'VERSION = "5.237"' app/version.py || { echo "the branch does not carry 5.237 yet - the 5.237 pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && echo "== the two services ==" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the sweeper's own log ==" && docker compose logs --no-log-prefix --tail 4 sweeper 2>&1 | cut -c1-160 && echo "== the web workers must say they do not sweep: lines naming a sweeper lock in the app log (0 is correct) ==" && { docker compose logs --no-log-prefix app 2>&1 | grep -c "sweeper lock" || true; } && echo "== Z1 done · the version the service reports: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print(app.__version__, g().env, g().base_url, 'web sweeps:', g().sweeper_enabled)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed tracked files: $(git status --short --untracked-files=no | wc -l). Paste everything above."; }
```

Correct: as Y1, with `sweeper | running` WITHOUT "(unhealthy)", and LAST
`5.237 production https://app.signalmesh.dev web sweeps: False`. Afterwards `docker compose logs sweeper` carries
one `SWEEP MEMORY` line a sweep.

## 5.238 — AA1 (read-only witness, now) and AA2 (the update, after AA1 is pasted and read). AA2 REPLACES Z1

AA2 carries 5.237 and 5.238 together and rebuilds both containers, so Z1 is not needed once pull request for 5.238
is merged (Z1 would refuse anyway: it checks for exactly 5.237).

### AA1 — what the box runs, and can it reach a model provider (read-only; a few seconds)

Linux box.

```
cd /srv/brotherbot && echo "== AA1 · $(date -u +%Y-%m-%dT%H:%MZ) ==" && echo "== branch, head, changed tracked files ==" && git rev-parse --abbrev-ref HEAD && git log --oneline -1 | cut -c1-70 && git status --short --untracked-files=no | wc -l && echo "== head of that branch on GitHub ==" && git ls-remote origin "$(git rev-parse --abbrev-ref HEAD)" | cut -c1-12 && echo "== the version each container reports ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; echo "== the sweeper: restarts, killed for memory ==" && docker inspect -f 'restarts {{.RestartCount}} · killed for memory {{.State.OOMKilled}} · started {{.State.StartedAt}}' brotherbot-sweeper-1; echo "== can the app container reach a model provider (any HTTP answer = reachable) ==" && docker compose exec -T app python -c "import httpx; print('api.anthropic.com HTTP', httpx.get('https://api.anthropic.com/v1/models', timeout=10).status_code)" 2>&1 | tail -1; echo "== the Terminal is served under this site ==" && curl -s -o /dev/null -w "terminal page HTTP %{http_code}\n" https://app.signalmesh.dev/terminal/; echo "== disk for the backup ==" && df -h /srv/brotherbot | tail -1 && ls -la backups | tail -2; echo "== end =="
```

Correct: branch `claude/quirky-davinci-8wvfxd`; `0` changed tracked files; both containers report the same version
(5.236 or 5.237); `api.anthropic.com HTTP 401` (401 = reached, no key sent — that is right; a timeout or
`ConnectError` = the box cannot reach the provider, then the AI window cannot work and we stop); `terminal page
HTTP 200` (or 302 to the login); free disk well above 1 GB.

### AA2 — the update to 5.238 (backup, then rebuilds `app` and `sweeper`; about five minutes; the site is away for some seconds)

Run only after AA1 was pasted and read, and only after the 5.238 pull request is merged.

Linux box.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && F=backups/pre-5.238-$(date +%Y%m%d-%H%M).sql.gz && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > $F) && ls -la $F && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.238-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && { grep -q 'VERSION = "5.238"' app/version.py || { echo "the branch does not carry 5.238 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && echo "== the two services ==" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the three new tables (0 rows each is correct) ==" && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'ai_model_keys ' || count(*) from ai_model_keys union all select 'ai_chat_turns ' || count(*) from ai_chat_turns union all select 'ai_plans ' || count(*) from ai_plans" && echo "== the AI door answers (302 to login = it exists and wants a login) ==" && curl -s -o /dev/null -w "/ai/models.json HTTP %{http_code}\n" https://app.signalmesh.dev/ai/models.json && echo "== the sweeper's own log ==" && docker compose logs --no-log-prefix --tail 3 sweeper 2>&1 | cut -c1-160 && echo "== AA2 done · the versions: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print('app', app.__version__, g().env, 'web sweeps:', g().sweeper_enabled)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed tracked files: $(git status --short --untracked-files=no | wc -l). Paste everything above."; }
```

Correct: `head before …`, the backup file (about 750 MB), `Fast-forward`, two builds, `head after …`, both services
`running` (the sweeper WITHOUT "(unhealthy)"), `ai_model_keys 0`, `ai_chat_turns 0`, `ai_plans 0`, `/ai/models.json
HTTP 302`, and LAST `app 5.238 production web sweeps: False` and `sweeper 5.238`. Then **Y3 an hour later** — the
memory question is still open, and 5.238 adds nothing to the sweep.

## 5.239 — AB1 (the update; audit batch 1; no schema change). The live state was witnessed in C1 (1 Dec 19:17 UTC)

Witnessed: branch `claude/quirky-davinci-8wvfxd`, head `40b3ba1`, `app 5.238`, `sweeper 5.238`.

### AB1 — the update to 5.239 (rebuilds `app` and `sweeper`; about five minutes; the site is away for some seconds)

Linux box. Only after the 5.239 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.239-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && { grep -q 'VERSION = "5.239"' app/version.py || { echo "the branch does not carry 5.239 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && echo "== the two services ==" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the public status page no longer says ok without a heartbeat: rows reading STALE / UNKNOWN / ok ==" && curl -s https://app.signalmesh.dev/status | grep -o 'data-state="[A-Za-z]*"' | sort | uniq -c && echo "== the seeder refuses production (REFUSED is correct) ==" && { docker compose exec -T app python -m scripts.seed 2>&1 | cut -c1-90 | head -2 || true; } && echo "== the sweeper's own log ==" && docker compose logs --no-log-prefix --tail 3 sweeper 2>&1 | cut -c1-160 && echo "== AB1 done · the versions: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print('app', app.__version__, g().env, 'web sweeps:', g().sweeper_enabled)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed tracked files: $(git status --short --untracked-files=no | wc -l). Paste everything above."; }
```

Correct: `head before: 40b3ba1 …`, `Fast-forward`, two builds, both services `running`, status rows counted as
`STALE` and `UNKNOWN` with no `ok` (no row has a fresh heartbeat), a line starting `REFUSED`, and LAST
`app 5.239 production web sweeps: False` and `sweeper 5.239`.

## 5.240 — AC1 (the update; audit batch 2; no schema change). The live state was witnessed in AB1 (1 Dec 20:22 UTC)

Witnessed: branch `claude/quirky-davinci-8wvfxd`, head `2cf1f49`, `app 5.239`, `sweeper 5.239`.

### AC1 — the update to 5.240 (rebuilds `app` and `sweeper`; about five minutes; the site is away for some seconds)

Linux box. Only after the 5.240 pull request is merged. **Expect Telegram messages in the first minutes:** a live
plan stored under the old order-type key ends once with "order type changed", and a plan price has traded through
leaves the board with its reason (CHANGELOG 5.240, SE-01).

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && mkdir -p backups/logs && docker compose logs --no-color app 2>&1 | gzip > backups/logs/app-before-5.240-$(date +%Y%m%d-%H%M).log.gz && git pull --ff-only && { grep -q 'VERSION = "5.240"' app/version.py || { echo "the branch does not carry 5.240 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 120 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && echo "== the two services ==" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== approved plans of the last 12 h, and how the planner words the newest ones ==" && docker compose exec -T app python - <<'PY'
from datetime import timedelta
from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow
from app.routers.planner import build_plan
db = SessionLocal()
rows = db.query(Signal).filter(Signal.status == "approved", Signal.created_at >= utcnow() - timedelta(hours=12)).order_by(Signal.created_at.desc()).all()
print("approved signals in the last 12 h:", len(rows))
seen = set()
for s in rows:
    if s.symbol in seen or len(seen) >= 6:
        continue
    seen.add(s.symbol)
    p = build_plan(db, s.symbol, utcnow())
    print(" ", s.symbol, "|", p.get("status"), "|", (p.get("order_type") or "-"), "|", str(p.get("reason") or "")[:110])
PY
echo "== errors in the first two minutes (0 is correct) ==" && { docker compose logs --since 3m app sweeper 2>&1 | grep -c "Traceback" || true; } && echo "== the sweeper's own log ==" && docker compose logs --no-log-prefix --tail 3 sweeper 2>&1 | cut -c1-160 && echo "== AC1 done · the versions: ==" && docker compose exec -T app python -c "import app; from app.config import get_settings as g; print('app', app.__version__, g().env, 'web sweeps:', g().sweeper_enabled)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Branch: $(git rev-parse --abbrev-ref HEAD). Changed tracked files: $(git status --short --untracked-files=no | wc -l). Paste everything above."; }
```

Correct: `head before: 2cf1f49 …`, `Fast-forward`, two builds, both services `running`, the count of approved
signals and up to six lines `SYMBOL | READY or INVALIDATED or WAIT | order type | reason` (an INVALIDATED line names
the bar that touched the stop — that is the fix working, not a fault), `0` tracebacks, and LAST
`app 5.240 production web sweeps: False` and `sweeper 5.240`.

## 5.241 — AD1 (the update), AD2 (the dry run, read-only), AD3 (the quarantine itself — only on Shyam's word after AD2)

Witnessed in AC1 (1 Dec 21:30 UTC): branch `claude/quirky-davinci-8wvfxd`, head `f9ff380`, `app 5.240`, `sweeper 5.240`.

### AD1 — the update to 5.241 (backup first: one new table; rebuilds `app` and `sweeper`; moves no row)

Linux box. Only after the 5.241 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && F=backups/pre-5.241-$(date +%Y%m%d-%H%M).sql.gz && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > $F) && ls -la $F && git pull --ff-only && { grep -q 'VERSION = "5.241"' app/version.py || { echo "the branch does not carry 5.241 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the archive table exists and is empty (0 is correct) ==" && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select count(*) from quarantined_rows" && echo "== AD1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: the backup file (about 1 GB), `Fast-forward`, both services `running`, `0`, then `app 5.241` and `sweeper 5.241`.

### AD2 — the dry run (read-only; changes nothing; a few seconds, longer if the webhook log is large)

Linux box, after AD1.

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.quarantine_seed 2>&1 | cut -c1-200
```

Correct: `SIGNALS selected: 80` as v18 approved 31 / rejected 21, v7 approved 22 / rejected 6; `TRADES selected: 53 ·
profit sum +1583.97`, all on account #4, and the line saying its 73 remaining trades sum to -123.56; the dependent
rows by table; `LEFT ALONE` (anything that only looks alike); the seeder's four calendar events, five nodes and
three brokers reported and not moved; and LAST `GUARD: the totals match — an apply would be allowed.` then
`DRY RUN — nothing was changed.` Paste all of it. A `REFUSED` or a different number = nothing is applied; we read it.

### AD3 — the quarantine (takes its own fresh backup, then moves the rows into the archive; reversible)

Linux box. ONLY after AD2 was pasted and read, and Shyam said yes.

```
cd /srv/brotherbot && F=backups/pre-quarantine-5.241-$(date +%Y%m%d-%H%M).sql.gz && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > $F) && ls -la $F && docker compose exec -T app python -m scripts.quarantine_seed --apply --yes --actor shyam --dump-file /$F 2>&1 | tail -25 | cut -c1-200 && echo "== after: account 4 holds only real trades ==" && docker compose exec -T db psql -U brotherbot -d brotherbot -At -F ' | ' -c "select a.id, a.account_name, count(t.id), round(coalesce(sum(t.profit),0)::numeric,2) from mt5_accounts a left join trades t on t.account_id = a.id group by 1,2 order by 1" && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'archive rows: ' || count(*) from quarantined_rows"
```

Correct: the new backup file, the tool ending `DONE — batch seed-…` (keep that batch name: it is what a restore
needs), then `4 | V18-AI | 73 | -123.56` (rows 3 and 5 unchanged: `150 | -327.41`, `157 | -236.80`), and the
archive row count. `FAILED AND ROLLED BACK: check (c)…` = a reporter heartbeat changed a real trade in that second;
nothing moved; run AD3 again. To undo: `docker compose exec -T app python -m scripts.quarantine_seed --restore <batch>`
(a dry run; it prints the apply line).

## 5.242 — AE1 (the update: serves the MT5 comparison tool and `before=`; no schema change). Witnessed in AD1: `95a928b`, 5.241

### AE1 — the update to 5.242 (rebuilds `app` and `sweeper`; about five minutes)

Linux box. Only after the 5.242 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.242"' app/version.py || { echo "the branch does not carry 5.242 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the comparison tool is served, and its hash ==" && curl -s https://app.signalmesh.dev/downloads/mt5-compare.py.sha256 | cut -c1-64 && echo && echo "== AE1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `head before: 95a928b …`, `Fast-forward`, both services `running`, the hash
`fb1ec478e51b5682782b3f6a64f6d12d0440a41bb4cf6678d78db3a361579470`, then `app 5.242` and `sweeper 5.242`.
The Windows blocks W1 (read-only) -> W2 -> W3a -> W3b are in `agents/mt5_reporter/README.md` and in the handoff
message of 2 Dec; W1 is read back before W2 is run.

## 5.243 — AF1 (the update: the comparison tool with the Windows-session guard; no schema change). Witnessed in AE1: `7911d5f`, 5.242

### AF1 — the update to 5.243 (rebuilds `app` and `sweeper`; about five minutes)

Linux box. Only after the 5.243 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.243"' app/version.py || { echo "the branch does not carry 5.243 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the comparison tool is served, and its hash ==" && curl -s https://app.signalmesh.dev/downloads/mt5-compare.py.sha256 | cut -c1-64 && echo && echo "== AF1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `head before: 7911d5f …`, `Fast-forward`, both services `running`, the hash
`e8a56556ffb4e99c00de6902d70fcba0f0d27d6b9cfc24687df198991f74b8c9`, then `app 5.243` and `sweeper 5.243`.
Then the Windows blocks W2 -> W3a -> W3b of `agents/mt5_reporter/README.md` ("Running it on the VPS").

## 5.244 — AG1 (the update: the candle window repair and official actuals; no schema change). Witnessed in AF1: `0ba32ef`, 5.243

### AG1 — the update to 5.244 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

Linux box. Only after the 5.244 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.244"' app/version.py || { echo "the branch does not carry 5.244 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the repair tool is served, and its hash ==" && curl -s https://app.signalmesh.dev/downloads/mt5-repair.py.sha256 | cut -c1-64 && echo && echo "== AG1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `head before: 0ba32ef …`, `Fast-forward`, both services `running`, the hash
`b6c0e9da8d8d182b3ffd0c74885b092b91ef4688ab212490fb393377228c13ed`, then `app 5.244` and `sweeper 5.244`.
The repair itself: `agents/mt5_reporter/README.md`, "Repairing a past window" — R1 (fetch), R2 (dry run), then on
Shyam's word R3 (backup on the Linux box) and R4 (apply).

## 5.245 — AH1 (the update: the repair tool's two skip causes fixed; no schema change). Witnessed in AG1: `d8341ff`, 5.244

### AH1 — the update to 5.245 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

Linux box. Only after the 5.245 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.245"' app/version.py || { echo "the branch does not carry 5.245 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== the repair tool is served, and its hash ==" && curl -s https://app.signalmesh.dev/downloads/mt5-repair.py.sha256 && echo && curl -s https://app.signalmesh.dev/downloads/mt5-compare.py.sha256 | cut -c1-64 && echo && echo "== AH1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `head before: d8341ff …`, `Fast-forward`, both services `running`, the repair hash
`77943cbca96119c351d4020440056a6be953707856a7ede93d97c591c5f7d675`, the comparison hash
`789cd2f0f89a310c6aba6ce70c49c8c94521657b7e1270883dc9c10f28ec479f`, then `app 5.245` and `sweeper 5.245`.
Then on Windows: fetch BOTH tools (README W2 and R1), run the dry run again (R2's third line), read it back.

## 5.246 — AI1 (the update: the Radar lists every tracked market; no schema change). Witnessed in AH1: 5.245

### AI1 — the update to 5.246 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

Linux box. Only after the 5.246 pull request is merged.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.246"' app/version.py || { echo "the branch does not carry 5.246 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== radar answers (a login redirect or 200 is correct; 500 is not) ==" && curl -s -o /dev/null -w "%{http_code} in %{time_total}s\n" https://app.signalmesh.dev/radar && echo "== AI1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both services `running`, a `302` or `200` for the radar line, then `app 5.246` and
`sweeper 5.246`. Then open `/radar` in the browser: more rows than before, the new ones marked `no brain bias`.

## 5.247 — AJ1 (the update: the read-only outcome replay; no schema change). Hand it over only after block L1 has been read back

### L1 — read-only: where the box stands, and three measurements that need no update

Linux box. Six SELECTs; nothing is written. It shows: the branch, head and version; the doubled account and the
tickets under both of its rows; how many rows of each outcome table were born in each repaired period; the
"stored again one hour later" bars of the last 31 days by symbol, timeframe and day (the top 40) and by timeframe.

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T db psql -U brotherbot -d brotherbot -P pager=off -v ON_ERROR_STOP=1 -c "SELECT 'ACCOUNTS: one login on more than one row' AS what, login, count(*) AS account_rows, string_agg('row ' || id || ' [' || account_name || '] ' || status || ', last heartbeat ' || coalesce(to_char(last_heartbeat_at, 'YYYY-MM-DD'), 'never'), ' | ' ORDER BY id) AS the_rows FROM mt5_accounts GROUP BY login, server HAVING count(*) > 1" -c "SELECT 'TICKETS under two rows of one login' AS what, a.login, count(*) AS tickets_on_both_rows, round(sum(t1.profit)::numeric, 2) AS profit_on_lower_row, round(sum(t2.profit)::numeric, 2) AS profit_on_higher_row, count(*) FILTER (WHERE t1.status <> t2.status) AS status_differs, min(t1.ticket) AS example FROM trades t1 JOIN trades t2 ON t2.ticket = t1.ticket AND t2.account_id > t1.account_id JOIN mt5_accounts a ON a.id = t1.account_id JOIN mt5_accounts b ON b.id = t2.account_id AND b.login = a.login AND b.server = a.server WHERE t1.ticket <> '' GROUP BY a.login" -c "SELECT 'TRADES per row of a doubled login' AS what, t.account_id, t.status, count(*) AS trades, round(sum(t.profit)::numeric, 2) AS profit, min(t.open_time)::date AS first_open, max(t.open_time)::date AS last_open FROM trades t WHERE t.account_id IN (SELECT m.id FROM mt5_accounts m JOIN (SELECT login, server FROM mt5_accounts GROUP BY login, server HAVING count(*) > 1) d ON d.login = m.login AND d.server = m.server) GROUP BY t.account_id, t.status ORDER BY 2, 3" -c "WITH p(period, lo, hi) AS (VALUES ('2025-03', '2025-03-09'::timestamptz, '2025-03-31'::timestamptz), ('2025-10', '2025-10-26', '2025-11-03'), ('2026-03', '2026-03-08', '2026-03-30'), ('2026-10', '2026-10-25', '2026-11-02')) SELECT 'lane_observations ' || o.tf AS born_in_period, p.period, count(*) AS all_rows, count(*) FILTER (WHERE o.decision IN ('BUY', 'SELL')) AS buy_or_sell, count(*) FILTER (WHERE o.outcome IN ('TP1', 'SL', 'TIMEOUT')) AS scored_as_filled, count(*) FILTER (WHERE o.outcome = 'NO-FILL') AS scored_no_fill FROM lane_observations o JOIN p ON o.bar_ts >= p.lo AND o.bar_ts < p.hi GROUP BY 1, 2 UNION ALL SELECT 'session_candidates 15m', p.period, count(*), count(*), count(*) FILTER (WHERE c.outcome IN ('TP1', 'SL', 'TIMEOUT')), count(*) FILTER (WHERE c.outcome = 'NO-FILL') FROM session_candidates c JOIN p ON c.created_at >= p.lo AND c.created_at < p.hi GROUP BY 1, 2 UNION ALL SELECT 'decision_records 15m (bot lane shown)', p.period, count(*), count(*), count(*) FILTER (WHERE r.bot_outcome IN ('TP1', 'SL', 'TIMEOUT')), count(*) FILTER (WHERE r.bot_outcome = 'NO-FILL') FROM decision_records r JOIN p ON r.created_at >= p.lo AND r.created_at < p.hi GROUP BY 1, 2 UNION ALL SELECT 'signals (mirror; outcome is the sender word, not candles)', p.period, count(*), count(*), count(*) FILTER (WHERE s.outcome NOT IN ('', 'open')), 0 FROM signals s JOIN p ON s.created_at >= p.lo AND s.created_at < p.hi GROUP BY 1, 2 UNION ALL SELECT 'trades (broker facts, not candles)', p.period, count(*), count(*), count(*) FILTER (WHERE t.status = 'closed'), 0 FROM trades t JOIN p ON t.open_time >= p.lo AND t.open_time < p.hi GROUP BY 1, 2 ORDER BY 2, 1" -c "SELECT a.symbol, a.tf, a.ts::date AS utc_day, count(*) AS twin_bars, count(DISTINCT a.close) AS distinct_closes, round(avg(a.volume)::numeric, 1) AS avg_volume, to_char(min(a.ts), 'HH24:MI') AS first_at, to_char(max(a.ts), 'HH24:MI') AS last_at FROM candles a JOIN candles b ON b.symbol = a.symbol AND b.tf = a.tf AND b.ts = a.ts + interval '1 hour' AND b.open = a.open AND b.high = a.high AND b.low = a.low AND b.close = a.close AND b.volume = a.volume WHERE a.ts > now() - interval '31 days' AND a.volume > 0 AND a.high > a.low GROUP BY 1, 2, 3 ORDER BY twin_bars DESC, 1, 2, 3 LIMIT 40" -c "SELECT 'twin bars in 31 days, by timeframe' AS what, a.tf, count(*) AS twin_bars, count(DISTINCT a.symbol) AS symbols, count(DISTINCT a.ts::date) AS days, (SELECT count(*) FROM candles c WHERE c.tf = a.tf AND c.ts > now() - interval '31 days') AS all_bars_of_that_tf FROM candles a JOIN candles b ON b.symbol = a.symbol AND b.tf = a.tf AND b.ts = a.ts + interval '1 hour' AND b.open = a.open AND b.high = a.high AND b.low = a.low AND b.close = a.close AND b.volume = a.volume WHERE a.ts > now() - interval '31 days' AND a.volume > 0 AND a.high > a.low GROUP BY a.tf ORDER BY 3 DESC" && echo "== L1 done, nothing was changed =="
```

Correct: a `branch:` line, `app 5.246`, six tables (an empty one prints `(0 rows)`), then `== L1 done`.
**What it hides:** the day table is cut at 40 rows (largest first); the last table gives the full total.

### AJ1 — the update to 5.247 (rebuilds `app` and `sweeper`; moves no row)

Linux box. Only after the 5.247 pull request is merged AND L1 printed the branch `claude/quirky-davinci-8wvfxd`.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.247"' app/version.py || { echo "the branch does not carry 5.247 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AJ1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both services `running`, then `app 5.247` and `sweeper 5.247`.

### AJ2 — the replay (read-only; writes nothing; may take some minutes)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.outcome_replay --days 650
```

Correct: blocks per table and lane, then `== TOTAL ==`, line `A.` (shifted weeks against the control), line `B.`
(fill-bar take-profits) and the last line `NOTHING WAS WRITTEN.` 650 days reaches back before March 2025.

## 5.248 — AK0 (read-only witness), AK1 (the update: backup, build, MIGRATE, restart), AK2 (the replay), AK3 (three dry runs). AK1 REPLACES AJ1

5.248 carries 5.247, so AJ1 is not needed. **AK1 is handed over only after AK0 (or L1) has been pasted and read:**
the branch and the reported version are not known in this window (LIVE BEFORE COMMAND).

### AK0 — read-only: branch, head, version, and whether the five v2 columns already exist

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'v2 columns on lane_observations: ' || count(*) from information_schema.columns where table_name = 'lane_observations' and column_name in ('outcome_v2','outcome_r_v2','fill_bar_v2','v2_detail','evaluated_v2_at')" -c "select 'compare_reports table: ' || count(*) from information_schema.tables where table_name = 'compare_reports'" && df -h /srv/brotherbot | tail -1 && echo "== AK0 done =="
```

Correct: `branch: claude/quirky-davinci-8wvfxd`, `uncommitted tracked files: 0`, `app 5.246` (or 5.247),
`v2 columns on lane_observations: 0`, `compare_reports table: 0`, a disk line with at least 3 GB free (the backup
is about 1 GB), `== AK0 done ==`. Anything else: paste it, AK1 waits.

### AK1 — the update to 5.248 (backup, build, migration, then restart; about six minutes; moves and updates no row)

Linux box. Only after the 5.248 pull request is merged AND AK0 was read back.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && F=backups/pre-5.248-$(date +%Y%m%d-%H%M).sql.gz && (set -o pipefail; docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > $F) && ls -la $F && git pull --ff-only && { grep -q 'VERSION = "5.248"' app/version.py || { echo "the branch does not carry 5.248 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && echo "== the migration (five nullable columns) ==" && docker compose run --rm --no-deps app python -m scripts.migrate_resolve_v2 --apply && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && docker compose exec -T db psql -U brotherbot -d brotherbot -Atc "select 'v2 columns on lane_observations: ' || count(*) from information_schema.columns where table_name = 'lane_observations' and column_name in ('outcome_v2','outcome_r_v2','fill_bar_v2','v2_detail','evaluated_v2_at')" -c "select 'compare_reports rows: ' || count(*) from compare_reports" && echo "== AK1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: the backup file (about 1 GB), `Fast-forward`, the migration's own lines ending without an error, both
services `running`, `v2 columns on lane_observations: 5`, `compare_reports rows: 0`, then `app 5.248` and
`sweeper 5.248`. **If it stops after the build and before the migration finished**, the old containers are still
running the old code: nothing is down. **If `app` is `running` but pages answer 503**, the schema guard is naming a
missing column: paste `docker compose logs --tail 30 app`.
**What it starts:** the sweeper begins reading every historical BUY/SELL lane row into the five v2 columns, at most
300 rows a sweep. It writes only those columns. How long that takes on the box is NOT KNOWN.

### AK2 — the replay (read-only; writes nothing; may take some minutes) — the same line as AJ2

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.outcome_replay --days 650
```

Correct: blocks per table and lane, `== TOTAL ==`, line `A.` (shifted weeks against the control), line `B.`
(fill-bar take-profits), last line `NOTHING WAS WRITTEN.`

### AK3 — three dry runs of the integrity tools (read-only; nothing is archived, no index is made)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.dedupe_account_twins 2>&1 | cut -c1-220 && docker compose exec -T app python -m scripts.dedupe_reaction_twins --events 2>&1 | cut -c1-220 && docker compose exec -T app python -m scripts.integrity_report 2>&1 | cut -c1-220
```

Correct: three reports. The first has a line `would be archived: N`, the second `exact copies that would be
archived: N`; each ends `DRY RUN — nothing was changed. …` or `NOTHING TO ARCHIVE. Nothing was changed.`; the third
is lists and counts only (it has no apply). **What the line hides:** each
output line is cut at 220 characters; `integrity_report` prints at most 40 rows per list (its counts are whole).
An apply of either dedupe tool needs Shyam's word, a fresh backup, and the number its dry run printed.

## 5.249 — AL1 (the update: two tool files; no schema change). Witnessed on 3 Dec: branch `claude/quirky-davinci-8wvfxd`, `app 5.248`

### AL1 — the update to 5.249 (rebuilds `app` and `sweeper`; moves no row)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.249"' app/version.py || { echo "the branch does not carry 5.249 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AL1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both services `running`, `app 5.249`, `sweeper 5.249`. Then on Windows: W2 (compare 1.1.1)
and the repair fetch line of the reporter README (repair 1.0.2).

## 5.250 — AM1 (the update: v2 lane engines OFF by default, calendar actuals table). Witnessed on 3 Dec: branch `claude/quirky-davinci-8wvfxd`, `app 5.249`, head `cdf24bc`

### AM1 — the update to 5.250 (rebuilds `app` and `sweeper`; creates one empty table on start; moves no row)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.250"' app/version.py || { echo "the branch does not carry 5.250 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AM1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both services `running`, `app 5.250`, `sweeper 5.250`. The v2 lanes stay OFF until
`BB_LANES_V2_RECORD=true` is set by an explicit decision. The calendar shows `mt5.state` NEVER until the Windows
push tool's first run (reporter README, "Calendar ACTUALS from MT5").

## 5.251 — AN1 (the update), AN2 (turning the v2 lanes on, an explicit decision), AN3 (the fence witness)

### AN1 — the update to 5.251 (rebuilds `app` and `sweeper`; moves no row). Works from 5.249 or 5.250.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.251"' app/version.py || { echo "the branch does not carry 5.251 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AN1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both services `running`, `app 5.251`, `sweeper 5.251`.

### AN2 — v2 lane recording ON (Shyam's word of 3 Dec). First WITNESS where `.env` is and what it says (read-only):

```
cd /srv/brotherbot && ls -la .env | cut -c1-60 && grep -c '^BB_LANES_V2_RECORD' .env; grep -n 'env_file' docker-compose.yml
```

Correct: the file exists, the count is `0` (the flag is not set yet), and `env_file: .env` lines. Only then the
line that adds it and restarts `app` and `sweeper` is handed over.

### AN3 — the fence witness (deletes v2 rows INSIDE one transaction and ALWAYS rolls back; commits nothing)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.v2_fence_witness 2>&1 | cut -c1-230
```

Correct: last line `VERDICT: FENCE HOLDS — 21 readers identical with and without N v2 rows · NOTHING WAS CHANGED
(rolled back; v2 rows before N, after N)`. `NOTHING TO TEST` = no sweep has recorded yet. `LEAK`, `INCOMPLETE` or
`ROLLBACK CHECK FAILED` = turn the flag off and paste everything. Never run on Postgres before its first run here.

## 5.252 — AO1 (the update: the witness script only). Witnessed 3 Dec: `app 5.251`, head `ba9f3a6`, v2 recording ON (124 rows)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.252"' app/version.py || { echo "the branch does not carry 5.252 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AO1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.252`, `sweeper 5.252`. Then AN3 again.

### AO2 — why each symbol has its plan state (read-only; prints no secret)

```
cd /srv/brotherbot && docker compose exec -T app python -c "from app.database import SessionLocal as S;from app.models.user import utcnow;from app.models.trading import MarketBias as B,Candle as C;from app.routers.planner import build_plan as bp;from app.services.market_time import aware;db=S();now=utcnow();f=lambda s:(lambda p:print(s.ljust(8),p['status'].ljust(11),'|',(p.get('reason') or '')[:60],'| sig:',((p['signal'].system+' '+p['signal'].status+' made '+p['signal'].created_at.isoformat()[:16]) if p['signal'] else 'none in 48h'),'| bias:',((lambda b:(b.trend+' set '+b.updated_at.isoformat()[:16]+' age_h='+str(round((now-aware(b.updated_at)).total_seconds()/3600,1))) if b else 'NO ROW')(db.query(B).filter_by(symbol=s).first())),'| used_bias:',p['snap'].get('trend'),'stale_h:',p['snap'].get('bias_stale_h'),'| candle_age_min:',p['snap'].get('candle_age_min'),'news:',p['snap'].get('news'),'| state:',(__import__('app.services.plan_state',fromlist=['x']).explain(db,p,now)['plan_state_code'] if __import__('importlib').util.find_spec('app.services.plan_state') else 'n/a (platform predates plan_state)')))(bp(db,s,now));[f(s) for (s,) in db.query(C.symbol).distinct().order_by(C.symbol)]"
```

Correct: one line per symbol with candles: status, the planner's reason, newest signal, the bias row and its age,
the bias the planner used, candle age, news, and `state:` (the cause code). Hides: symbols with no candles.

## 5.253 — AP1 (the update: the witness script only). Witnessed 3 Dec: `app 5.252`, head `72b0af4`

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.253"' app/version.py || { echo "the branch does not carry 5.253 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AP1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.253`, `sweeper 5.253`. Then AN3 again: 21 `SAME`, a line `recorded
by the sweeper while this ran: N new v2 rows`, `unchanged`, `VERDICT: FENCE HOLDS`.

## 5.254 — AQ1 (the update: planner reads the brain's own row; carries 5.253's witness fix). Witnessed 3 Dec: `app 5.252`, head `72b0af4`

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.254"' app/version.py || { echo "the branch does not carry 5.254 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AQ1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.254`, `sweeper 5.254`. Then AN3 (witness) and AO2 (plan states).

## 5.255 — AR0 (read-only witness), AR1 (the update), AR2 (the timing, old page beside new), AR3 (which door the `mt5` rows came through). Witnessed 6 Dec: `app 5.254`, head `ebfd1ed`

No schema change, no migration, moves no row. Order: merge the pull request, AR0, AR1, AR2, AR3.

### AR0 — read-only: branch, head, version, both containers (run it right before AR1)

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)" && echo "== AR0 done =="
```

Correct: `branch: claude/quirky-davinci-8wvfxd`, `uncommitted tracked files: 0`, both `running`, `app 5.254`,
`sweeper 5.254`. Any other branch or a non-zero count: stop and paste it.

### AR1 — the update to 5.255 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.255"' app/version.py || { echo "the branch does not carry 5.255 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AR1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.255`, `sweeper 5.255`.

### AR2 — the timing after the update (read-only; several minutes; the old page is timed beside the new ones)

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.page_timing --only /desk,/radar,/live
```

Correct: a table. `/desk?symbol=GOLD`, `/desk?symbol=LTC`, `/desk?symbol=BTC` are the new first page;
`/desk?view=full&symbol=GOLD` and `…BTC` are the old single page on the same box in the same run. Before (5.254):
GOLD 14.1 s, LTC 22.1, BTC 62.2, `/desk` 23.4, `/radar` 11.9, `/live` 33.7. Paste the whole table.
**What it hides:** it runs inside one fresh process, so every 60-second and 300-second cache is cold — a page in
the browser is the same or faster. It does not time a page while the sweeper is mid-pass.

### AR3 — which door the `mt5` rows came through (read-only; one SELECT; prints no secret). Run now, and again after EA18's first decided alert

```
cd /srv/brotherbot && docker compose exec -T app python -c "from app.database import SessionLocal as S;from app.models.trading import Signal as G;from app.services.brain_door import door;from collections import Counter;db=S();c=Counter();f={};[(c.update([(door(s,rp),str(rp.get('system') if isinstance(rp,dict) else None))]),f.setdefault((door(s,rp),str(rp.get('system') if isinstance(rp,dict) else None)),str(t)[:16])) for s,rp,t in db.query(G.system,G.raw_payload,G.created_at).filter(G.system=='mt5').order_by(G.created_at.desc()).limit(20000)];print('newest mt5 rows read:',sum(c.values()),'(cut at 20000)');[print(str(n).rjust(7),k[0].ljust(12),'label',k[1].ljust(10),'newest',f[k]) for k,n in c.most_common()]"
```

Correct: one line per door and label with a count and the newest time, e.g. `SELF_POSTED label BS-MT5` (the EA's
own journal) and, once EA18 sends through the brain, `BRAIN label BSmt5`. **A line `UNKNOWN label BSmt5` is a
finding:** the brain's mirror did not write the two keys the rule reads — paste it. Needs 5.255 (on 5.254 it ends
`ModuleNotFoundError: app.services.brain_door`, which means AR1 has not run).

## IF SOMETHING GOES WRONG

- After S4 and before S5 nothing visible has changed; the columns are inert under the old code.
- After S5, to go back to 5.222: `cd /srv/brotherbot && git log --oneline -3` to read the previous head, then ask
  before running anything — a rollback is a command, and a command needs its own witness. The four columns can stay;
  the old code ignores them.
- If #4 cannot log in after S5 (it should: S4 printed it APPROVED), the fix is one audited line:
  `docker compose exec -T app python -m scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14 --apply`.

## 5.256 — AS0 (read-only witness), AS1 (the update), AS2 (read-only check)

No schema change, no migration, moves no row. Order: merge the pull request, AS0, AS1, AS2. **Linux box:
vmi3221804.** This release goes on the box BEFORE the brain's `SHADOW_SYSTEMS` is written.

### AS0 — read-only: branch, head, version, both containers (run it right before AS1)

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)" && echo "== AS0 done =="
```

Correct: `branch: claude/quirky-davinci-8wvfxd`, `uncommitted tracked files: 0`, both `running`, `app 5.255`,
`sweeper 5.255`. Any other branch or a non-zero count: stop and paste it.

### AS1 — the update to 5.256 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.256"' app/version.py || { echo "the branch does not carry 5.256 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== AS1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.256`, `sweeper 5.256`.

### AS2 — read-only: the witness count and the paths the rows carry (two SELECTs; prints no secret)

```
cd /srv/brotherbot && docker compose exec -T app python -c "from collections import Counter;from app.database import SessionLocal as S;from app.models.trading import Signal as G;from app.services.signal_senders import shadow_count as c;from app.services.brain_door import decision_path as dp;db=S();print('shadow witnesses · v18:',c(db,'v18'),'· mt5:',c(db,'mt5'));rows=db.query(G.system,G.raw_payload).filter(G.system.in_(('v18','mt5'))).order_by(G.created_at.desc()).limit(500).all();n=Counter((s,dp(p) or 'no path on the row') for s,p in rows);[print('   ',k[0],k[1],v) for k,v in sorted(n.items())];print('== AS2 done · newest',len(rows),'rows read ==')"
```

Correct (the brain was restarted with `decision_path` on 6 Dec 14:29:08 UTC — the bot window's word, not seen by
us): `shadow witnesses · v18: 0 · mt5: 0`; `v18` rows mirrored since that second print `council`, `grade_path`,
`manage` or `gate:…`, older ones `no path on the row`; every `mt5` row `no path on the row` (EA18 is not pointed at
the brain). If NO `v18` line carries a path although signals arrived after 14:29 UTC, paste it — the key is not
reaching us. `None` in place of a number = the database refused that read. After EA18's first alert,
`mt5 gate:ShadowGate` appears and the `mt5` witness count rises with it.

## 5.257 — BS0 (read-only witness), BS1 (the update), BS2 (read-only check, 20 minutes later)

No schema change, no migration, moves no row, deletes nothing. Order: Shyam says merge, the pull request is
merged, BS0, BS1, BS2. **Linux box: vmi3221804.** What changes on the box at BS1: a second symbol or arm under a
known signal id gets its own row from then on; the hit check computes faster (same report); five checks and the
window record appear on /admin/engineering; every approved user with a verified Telegram bot starts to receive
the `WATCH ONLY - NOT TRADED` message for new MT5 sensor EA signals (switch on /telegram: "MT5 sensor EA — WATCH
ONLY").

### BS0 — read-only: branch, head, version, both containers (run it right before BS1)

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)" && echo "== BS0 done =="
```

Correct: `branch: claude/quirky-davinci-8wvfxd`, `uncommitted tracked files: 0`, both `running`, `app 5.256`,
`sweeper 5.256`. Any other branch or a non-zero count: stop and paste it.

### BS1 — the update to 5.257 (rebuilds `app` and `sweeper`; about five minutes; moves no row)

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.257"' app/version.py || { echo "the branch does not carry 5.257 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== BS1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

Correct: `Fast-forward`, both `running`, `app 5.257`, `sweeper 5.257`. If it prints `the branch does not carry
5.257 yet`: the pull request is not merged; nothing was built or restarted.

### BS2 — read-only, about 20 minutes after BS1: the five checks, the hit check's new time, the sweeper's memory

```
cd /srv/brotherbot && docker compose exec -T app python -c "from app.database import SessionLocal as S;from app.models.platform import EngineeringCheck as E;db=S();names=('shared_signal_ids','trade_links','snapshot_cadence','sweeper_memory','signal_arms');rows=db.query(E).filter(E.name.in_(names)).order_by(E.name).all();[print(c.status,'|',c.name,'|',(c.detail or '')[:420]) for c in rows];print('== checks on the board:',len(rows),'of 5 ==')" && echo "-- hits-14 in the sweeper log since its start (the AFTER number):" && { docker compose logs sweeper 2>&1 | grep -E "snapshot hits-14 (computed|compute failed)" | tail -3 | sed 's/^[^|]*| //' ; echo "lines above: $(docker compose logs sweeper 2>&1 | grep -cE 'snapshot hits-14 (computed|compute failed)')"; } && echo "-- sweeper memory now:" && docker stats --no-stream --format "{{.Name}} | {{.MemUsage}} | {{.MemPerc}}" $(docker compose ps -q sweeper) && echo "== BS2 done =="
```

Correct: five lines `STATUS | name | detail`, then `== checks on the board: 5 of 5 ==`; then one to three lines
`snapshot hits-14 computed in N s` — **N is the AFTER number** (before: 4741.1 s; its life is 600 s); then the
sweeper's memory; then `== BS2 done ==`. Paste everything (about 12 lines).

How to read it: `trade_links` RED naming three tickets and `shared_signal_ids` AMBER with 43 rows are the
EXPECTED honest reading — both wait for Shyam's word and nothing in 5.257 moves them. `snapshot_cadence` names
any snapshot slower than its own life. `lines above: 0` for hits-14 means its first compute after the restart has
not finished yet: NOT SEEN, not "fast" — run BS2 again later.

What it hides: the checks are the last ones the sweeper wrote (one sweep old at most); `docker compose logs`
holds only this container's log, so the number is since BS1; the memory line is one instant, not the peak.
The Python line was tried here on a PostgreSQL 16 copy under a read-only session; the docker parts were not
run on a real box.

## 5.258 — BT0 (read-only witness), BT1 (the update), BT2 (read-only: the new hit check and THE REPAIR PLAN), BT3 (the repair)

No schema change, no migration. BT1 moves no row. **BT3 changes three trade links and is written only after BT2's
paste has been read back** — it needs the digest BT2 prints. Order: Shyam says merge, the pull request is merged,
BT0, BT1, BT2 twenty minutes later, BT3. **Linux box: vmi3221804.**

**BT0 — read-only.** Correct: branch `claude/quirky-davinci-8wvfxd`, uncommitted tracked files 0, both running,
app 5.257, sweeper 5.257, `== BT0 done ==`.

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)" && echo "== BT0 done =="
```

**BT1 — the update, about 5 minutes.** Correct: Fast-forward, both running, app 5.258, sweeper 5.258. If it says
"the branch does not carry 5.258 yet": not merged, nothing was built.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.258"' app/version.py || { echo "the branch does not carry 5.258 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 90 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper && echo "== BT1 done · the versions: ==" && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T sweeper python -c "import app; print('sweeper', app.__version__)"; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

**BT2 — read-only, about 20 minutes after BT1.** Correct: `app version 5.258`; the hit-check lines with
`rule hit-replay-v2` (if it says no snapshot yet, wait 10 minutes and run it again); the TRADE LINK REPAIR plan
with one block per trade and a `plan digest`; then the sweeper's `hit check stages` line(s); `== BT2 done ==`.
What it hides: it shows the stored snapshot, not a fresh compute; the log grep covers the last 40 minutes only.

```
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
import time

from app.database import SessionLocal
from app.services import trade_link_repair as R
from app.services.hits_snapshot import HITS
from app.version import VERSION

db = SessionLocal()
try:
    print("BT2 - READ-ONLY - app version", VERSION)
    got = HITS.load(db)
    if got is None:
        print("hit check: no snapshot from this version stored yet - the sweeper has not finished its first compute. Run BT2 again in 10 minutes.")
    elif not got[1].get("rule"):
        print("hit check: the stored snapshot has no rule on it - not 5.258's. Run BT2 again in 10 minutes.")
    else:
        at, rep = got
        print(f"hit check snapshot: {int((time.time() - at) / 60)} min old | rule {rep['rule']} | prints {rep['n']}")
        print("   clock:", rep["clock"])
        print("   bars used:", rep["replay_tfs"])
        print("   verdicts, new rule:", dict(sorted(rep["by_verdict"].items())))
        print("   verdicts, old rule:", dict(sorted(rep["old"]["by_verdict"].items())), "| rows whose candle outcome changed:", rep["old"]["rows_whose_candle_outcome_changed"])
        nq = [cuts for fam, cuts in rep["cells"].items() if fam.startswith("NQ:")]
        for cut in ("all", "approved", "never filled (pending / cancelled)"):
            cs = [c[cut] for c in nq if cut in c]
            tp, sl = sum(c["tp1"] for c in cs), sum(c["sl"] for c in cs)
            otp, osl = sum(c["old"]["tp1"] for c in cs), sum(c["old"]["sl"] for c in cs)
            pct = lambda a, b: f"{100 * a / (a + b):.1f}%" if a + b else "-"
            print(f"   NQ families, {cut:<34} n {sum(c['n'] for c in cs):>5} | new: decided {tp + sl:>5} win {pct(tp, sl):>6} net R {sum(c['net_r'] for c in cs):>+9.2f}"
                  f" | old: decided {otp + osl:>5} win {pct(otp, osl):>6} net R {sum(c['old']['net_r'] for c in cs):>+9.2f}")
    print()
    print(R.as_text(R.plan(db)))
    print("READ-ONLY: nothing was changed.")
finally:
    db.rollback()
    db.close()
PY
cd /srv/brotherbot && docker compose logs --no-log-prefix --since 40m sweeper 2>&1 | grep -E "hit check stages|snapshot hits-14 (computed|compute failed)" | tail -4; echo "== BT2 done =="
```

**BT3 — the repair. NOT WRITTEN HERE ON PURPOSE:** it is `python -m scripts.repair_trade_links --apply <digest>
--actor shyam` inside the app container, with the digest from BT2's paste, handed over only after that paste is
read. A digest that no longer matches the rows refuses and changes nothing.


## 5.259 — Stock Hunter R2. S0 (read-only witness + the 23/5 bars), S1 (the update), S2–S5 (research runs, read-only for production)

No schema change, no migration, no production rule moves. 5.258 (hit-replay-v2) rides in the same update if the
box is still on 5.257 — its BT2/BT3 stay as written above. Order: Shyam merges the pull request, S0, read back, S1,
read back, then S2 → S5 one at a time, each pasted back. **Linux box: vmi3221804.**

**S0 — read-only.** Shows: branch, head, uncommitted tracked files (want 0), the four services, the versions,
the disk, the daily-bar store, and what the store holds around the 23/5 start (SPY daily bars since 1 Dec with
their New York time stamps; SPY 5-minute bars since 6 Dec counted by New York hour — hours 20–03 would mean
overnight bars are arriving). Changes nothing.

```
cd /srv/brotherbot && echo "branch: $(git rev-parse --abbrev-ref HEAD) | head: $(git log --oneline -1 | cut -c1-70) | uncommitted tracked files: $(git status --short --untracked-files=no | wc -l)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper stockhunter db && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T stockhunter python -c "import app; print('stockhunter', app.__version__)" && df -h / | tail -1 && docker compose exec -T stockhunter python - <<'PY'
from collections import Counter
from datetime import datetime, timezone
from sqlalchemy import func
from app.database import SessionLocal
from stockhunter.clock import ET
from stockhunter.models import ShBar
db = SessionLocal()
n, lo, hi = db.query(func.count(ShBar.id), func.min(ShBar.ts), func.max(ShBar.ts)).filter(ShBar.tf == "1d").one()
print("1d bars:", n, "| first", lo, "| last", hi, "| symbols", db.query(func.count(func.distinct(ShBar.symbol))).filter(ShBar.tf == "1d").scalar())
for b in db.query(ShBar).filter(ShBar.symbol == "SPY", ShBar.tf == "1d", ShBar.ts >= datetime(2026, 12, 1, tzinfo=timezone.utc)).order_by(ShBar.ts):
    print("SPY 1d", b.ts.astimezone(ET).strftime("%a %Y-%m-%d %H:%M ET"), "o", b.open, "h", b.high, "l", b.low, "c", b.close, "v", int(b.volume or 0), "|", b.source, "| stored", b.ingested_at)
rows = db.query(ShBar.ts).filter(ShBar.symbol == "SPY", ShBar.tf == "5m", ShBar.ts >= datetime(2026, 12, 6, tzinfo=timezone.utc)).all()
print("SPY 5m since 6 Dec by New York date+hour:", sorted(Counter(r[0].astimezone(ET).strftime("%m-%d %H") for r in rows).items()))
db.rollback(); db.close()
print("READ-ONLY: nothing was changed.")
PY
echo "== S0 done =="
```

**S1 — the update (NOT handed over before S0's paste is read).** Builds app, sweeper and stockhunter; the
stockhunter restart drops at most one scan cycle. Correct: Fast-forward, all running, versions 5.259.

```
cd /srv/brotherbot && { [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ -z "$(git status --short --untracked-files=no)" ] && echo "head before: $(git log --oneline -1 | cut -c1-70)" && git pull --ff-only && { grep -q 'VERSION = "5.259"' app/version.py || { echo "the branch does not carry 5.259 yet - its pull request is not merged; nothing was built or restarted"; false; }; } && docker compose build --no-cache app && docker compose build sweeper stockhunter && docker compose up -d app sweeper stockhunter && sleep 120 && echo "head after: $(git log --oneline -1 | cut -c1-70)" && docker compose ps --format "{{.Service}} | {{.State}} | {{.Status}}" app sweeper stockhunter && docker compose exec -T app python -c "import app; print('app', app.__version__)" && docker compose exec -T stockhunter python -c "import app; print('stockhunter', app.__version__)" && echo "== S1 done =="; } || { echo "STOPPED - a check refused or a step failed; nothing after it ran. Paste everything above."; }
```

**S2 — backfill plan, no provider call, nothing written:**
`cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --days 1260 --extra SPY,QQQ,IWM --dry-run`

**S3 — the deeper daily backfill (insert-ignore; gaps recorded, nothing fabricated; best after 16:00 New York so
the scanner and the backfill do not share the provider's minute budget):**
`cd /srv/brotherbot && df -h / | tail -1 && docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --days 1260 --extra SPY,QQQ,IWM && df -h / | tail -1`

**5.260:** do NOT run S3 on 5.259 — it was OOM-killed at 3 GB and the kernel also killed the Terminal. From 5.260
the backfill works in 120-day slices and stops itself at 1200 MB RSS (`INCOMPLETE`, `MEMORY_CEILING`, exit 1).

**S4 — R2, the seven standalone daily plans beside the control, all four cost passes (≈ 10–20 min; capped before
the 23/5 start; writes research rows only):**
`cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group D --regime H --cost-pass all --note "R2 first run"`

**S5 — the seven scans as pre-filters on B0's intraday signals (regime L, light pass):**
`cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group D --cost-pass s5_c0 --note "D pre-filters"`

**Not here on purpose:** `--spend-holdout` (only for a variant whose validation verdict reads CANDIDATE, once,
after the reading) and `--allow-after-23x5` (only after S0 shows what the daily bars are since the change).
