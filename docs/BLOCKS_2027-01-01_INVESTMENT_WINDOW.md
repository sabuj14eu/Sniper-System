# Blocks of the investment window (1 Jan 2027): what was handed, and what came back

History in the order it happened. A block here is what Shyam was given, word for word. Nothing here is a command for
today: a block is handed only after a fresh S0 paste (LIVE BEFORE COMMAND).

## HIS WORD, 1 Jan 2027 (filed 2027-01-01 14:48 UTC)

Word for word: "So if done all then merge sir and give update command for box". Read as the merge word for pull
request 250 and as the order for the update block. Before the merge: the pull request open, a draft, head `e5671c8`,
base `claude/quirky-davinci-8wvfxd` at `3bcbc5b`, mergeable. GitHub's two `test` runs on the head HAD started (13:47
UTC; the record said its checks do not start on this repository) and were waited for: both success, 13:56 and 14:00
UTC. Marked ready and merged with a merge commit at that head: **14:01:00 UTC, merge `672afbd`**. Read back from the
branch: `VERSION = "5.321"`.

## HIS S0 PASTE (box clock 14:07:40 UTC) — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2027-01-01 14:07:40 UTC
branch claude/quirky-davinci-8wvfxd  head 82a8d60
app 5.320  sweeper 5.320
-- 1 the containers --
app  Up 13 hours (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 13 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 01-01 14:06 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 01-01 14:06 UTC · no 15m candles: AAPL 5h, ANT 5h, AUDUSD 5h, DXY 5h, EURGBP 5h, EURJPY 5h, EURUSD 5h, GBPJPY 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 01-01 14:06 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 266772 bars compared, 266769 identical, MISSING
watcher rows: 20   GREEN 17   newest run 01-01 14:06 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
01-01 02:19 | 52834417 | 310 | 3 | 266772 | 0 | 0 | 3 | 0 | AGREE
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261231-2222.dump  bytes 1430581997  ok True  finished 2026-12-31T22:41:55Z  reason
off-server receipt: file brotherbot-20261231-2222.dump  host VMI3230873  at 2026-12-31T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 105G free of 193G, 46% used
== S0 done ==
```

Read back: the branch U32 asks for, head `82a8d60` (the pull brings `672afbd`), app and sweeper 5.320, every
container Up, the backup of 31 Dec ok with its off-server copy, Traceback 0 / 0, 105G free. The same three watchers
not GREEN as at 00:42; `candle_freshness` names eight symbols at 5 h where it named one: NOT KNOWN why (1 January).

## BLOCK U32 — Linux box, update to 5.321 (handed 1 Jan 2027, 14:20 UTC, after the S0 above)

Takes the box from 5.320 or 5.321 to 5.321. It RESTARTS app and sweeper. It is U31's shape with the version moved, a
check that the Dockerfile copies `investplan/`, and the Investment Plan's own read-only check in place of the
Terminal's. Tried on a stand-in (a fake `docker` whose "image" is a folder holding exactly what the checkout's
Dockerfile COPYs; a real app on port 8000; sqlite): good from 5.320 and again from 5.321 with rows in all three
markets (`== U32 done ==`, exit 0); on another branch, with a failed pull, with a failed build and from 5.318 it stops
with exit 1 and starts nothing. The stand-in's first run printed `/investment 404`: the stand-in had not stopped the
old app, so the old code answered — which is what that line is for. NOT tested before it ran: the real image build.
What it hides: the check is cut at 520 characters and to its last 30 lines; Traceback is a count; it does not log in,
so no page is rendered; it reads one asset a market; after a failed build the checkout is at the new head while the
old version runs.

```
cd /srv/brotherbot && echo "== U32: update the box to 5.321 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; TWO NEW EMPTY TABLES are made at the start, ip_plans and ip_plan_revisions; NO existing table and NO row is touched; NO file for the Windows box changes; new: the page /investment, Investment Plan, under INVESTMENT in the menu) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.320" ] || [ "$v" = "5.321" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.321"' app/version.py && grep -qF 'COPY investplan ./investplan' Dockerfile && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Investment Plan: its tables, its page, what it reads on this box (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timezone\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("ip_"))\nprint("  tables:", len(names), "of 2 |", " ".join(names) if names else "NONE")\nfrom investplan import adapters, page, rules\nfrom investplan.models import IpPlan, IpPlanRevision\nfrom app.services.tt import core\nprint("  rules:", rules.RULES_VERSION, rules.RULES_HASH[:12])\ndb = SessionLocal()\ntry:\n    print("  rows: plans", db.query(func.count(IpPlan.id)).scalar(), "| revisions", db.query(func.count(IpPlanRevision.id)).scalar(), "(an update writes none; a row appears only when a plan is saved on the page)")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    now = datetime.now(timezone.utc)\n    for m, want in (("CRYPTO", "BTCUSDT"), ("STOCK", "AAPL"), ("MT5", "XAUUSD")):\n        try:\n            ch = adapters.choices(db, m)\n            if not ch:\n                print("  " + m + ": 0 assets with a stored daily bar: the page will say NOT USABLE for this market")\n                continue\n            sym = want if want in ch else ch[0]\n            r = page.research(db, m, sym, 30, now)\n            q = r["quality"]\n            bad = [c["label"] + " = " + c["grade"] for c in q["checks"] if c["grade"] != "GOOD"]\n            t = r.get("table") or {}\n            a = t.get("all") or {}\n            print("  " + m + ":", len(ch), "assets listed (the list stops at 400) | read", sym, "from", r["source"], "| grade", q["grade"], "| not GOOD:", "; ".join(bad)[:200] if bad else "none", "| independent 30-day windows:", a.get("n", "no table"), a.get("label", ""))\n        except Exception as e:\n            print("  " + m + ": FAILED", type(e).__name__, str(e)[:160])\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/investment", "/crypto-hunter/investment", "/trading-terminal", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U32 done ==" ; }
```

## HIS U32 PASTE — WORD FOR WORD (the lines above "app 5.321" were not pasted)

```
app 5.321  sweeper 5.321  head 672afbd
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, its page, what it reads on this box (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v1 33fac5598ee7
  rows: plans 0 | revisions 0 (an update writes none; a row appears only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal ON | trading_terminal_execution ON
  CRYPTO: 105 assets listed (the list stops at 400) | read BTCUSDT from binance | grade THIN | not GOOD: Stored daily history = THIN | independent 30-day windows: 35 EARLY
  STOCK: 400 assets listed (the list stops at 400) | read AAPL from alpaca | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 65 EARLY
  MT5: 32 assets listed (the list stops at 400) | read AAPL from mt5:52834417 | grade THIN | not GOOD: Stored daily history = THIN; Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 14 LUCK
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 105G free of 193G, 46% used
== U32 done ==
```

Read back: app and sweeper 5.321 at `672afbd`; every container Up; both tables; 0 plans; the two switches ON and ON
as at every update since 30 Dec (`docs/TRADING_TERMINAL_GUARD.md`); `/investment` 302; 40 of 40 packages; Traceback
0 / 0. All three assets read are THIN and the MetaTrader one has 14 windows (LUCK): section 7 of
`docs/INVESTMENT_PLAN.md`. The box clock of the run and the lines before the restart: NOT SEEN (not pasted).
