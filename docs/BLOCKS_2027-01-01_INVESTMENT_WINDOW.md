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

## HIS WORD FOR THE HISTORY TOOL, AND FOR THE CARD (1 Jan 2027, about 15:15 UTC; filed 2027-01-01 15:53 UTC)

Word for word: "run the full history tool for crypto sir it  should do everything and when he did got confirmation then
should make card entry, sl, tp duration time maybe. also send this invetment entry to Telegram massage sir. super
intelegent system sir". "It should do everything" was read as every stored pair. The two effects of the write outside
the Investment Plan (section 5 of `docs/INVESTMENT_PLAN.md`) were written to him before H2.

## BLOCK H1 — Linux box, the history tool as a DRY RUN (READ-ONLY)

Run from the `app` container (same image as `cryptohunter`, which was not rebuilt): no service is restarted. Tried on
the stand-in with three pairs of 1000 days and one pair Binance does not serve: the row count was the same before and
after H1 (3001); H2 added the missing days (9181) and a second H2 added 0; the unserved pair printed FAILED.

```
cd /srv/brotherbot && echo "== H1: the FULL daily history of every stored crypto pair from Binance — DRY RUN (READ-ONLY: nothing is written; it asks Binance's public market-data host and counts) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "branch claude/quirky-davinci-8wvfxd  head $(git rev-parse --short HEAD)  app $v" && [ "$v" = "5.321" ] && L="$(docker compose exec -T app python -c $'from app.database import SessionLocal\nfrom investplan import adapters\ndb = SessionLocal()\ntry:\n    print(",".join(adapters.choices(db, "CRYPTO", limit=2000)))\nfinally:\n    db.close()' < /dev/null 2>/dev/null | tail -n 1)" && echo "pairs with a stored daily candle: $(echo "$L" | tr ',' '\n' | grep -c .)   (silent for some minutes now: the tool prints when every pair is read)" && [ -n "$L" ] && { o="$(docker compose exec -T app python -m scripts.investplan_fetch_daily --symbols "$L" < /dev/null 2>&1 | cut -c1-330)" ; echo "$o" ; echo "pairs answered: $(echo "$o" | grep -c ' served ')   FAILED: $(echo "$o" | grep -c 'FAILED')   days that would be added in all: $(echo "$o" | sed -n 's/.* would add \([0-9][0-9]*\).*/\1/p' | awk '{s+=$1} END {print s+0}')" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "== H1 done ==" ; }
```

## HIS H1 PASTE — WORD FOR WORD

With it he wrote: "Do erything best from your side sir. do you need any github repo help or anyother web can help this
make build better."

```
== H1: the FULL daily history of every stored crypto pair from Binance — DRY RUN (READ-ONLY: nothing is written; it asks Binance's public market-data host and counts) ==
2027-01-01 15:29:06 UTC
branch claude/quirky-davinci-8wvfxd  head 672afbd  app 5.321
pairs with a stored daily candle: 105   (silent for some minutes now: the tool prints when every pair is read)
== Investment Plan: daily history from Binance · DRY RUN · asked from 2017-01-01 · read 2027-01-01 15:29 UTC ==
AAVEUSDT: served 2269 closed days 2020-10-15 .. 2026-12-31 (forming day dropped: 1) · stored before 1012 · would add 1257
ADAUSDT: served 3181 closed days 2018-04-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1070 · would add 2111
AIUSDT: served 1093 closed days 2024-01-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1024
ALGOUSDT: served 2750 closed days 2019-06-22 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 1751
ALLOUSDT: served 416 closed days 2025-11-11 .. 2026-12-31 (forming day dropped: 1) · stored before 394 · would add 22
ALTUSDT: served 1072 closed days 2024-01-25 .. 2026-12-31 (forming day dropped: 1) · stored before 1000 · would add 72
ANTBUSDT: served 43 closed days 2026-11-19 .. 2026-12-31 (forming day dropped: 1) · stored before 33 · would add 10
ARBUSDT: served 1380 closed days 2023-03-23 .. 2026-12-31 (forming day dropped: 1) · stored before 1020 · would add 360
ARKUSDT: served 1197 closed days 2023-09-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1128
ASTERUSDT: served 452 closed days 2025-10-06 .. 2026-12-31 (forming day dropped: 1) · stored before 424 · would add 28
ATUSDT: served 400 closed days 2025-11-27 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 331
AVAXUSDT: served 2292 closed days 2020-09-22 .. 2026-12-31 (forming day dropped: 1) · stored before 1045 · would add 1247
BANANAUSDT: served 895 closed days 2024-07-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 826
BANKUSDT: served 414 closed days 2025-11-13 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 345
BARDUSDT: served 470 closed days 2025-09-18 .. 2026-12-31 (forming day dropped: 1) · stored before 422 · would add 48
BCHUSDT: served 2591 closed days 2019-11-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2522
BEAMXUSDT: served 1144 closed days 2023-11-14 .. 2026-12-31 (forming day dropped: 1) · stored before 1001 · would add 143
BFUSDUSDT: served 506 closed days 2025-08-13 .. 2026-12-31 (forming day dropped: 1) · stored before 479 · would add 27
BMTUSDT: served 654 closed days 2025-03-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 585
BNBUSDT: served 3343 closed days 2017-11-06 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2272
BREVUSDT: served 360 closed days 2026-01-06 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 291
BTCUSDT: served 3424 closed days 2017-08-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2353
CATIUSDT: served 833 closed days 2024-09-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 764
CKBUSDT: served 2166 closed days 2021-01-26 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2097
CRCLBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 71
CYBERUSDT: served 1235 closed days 2023-08-15 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1166
DIAUSDT: served 2310 closed days 2020-09-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2241
DOGEUSDT: served 2737 closed days 2019-07-05 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1666
DOTUSDT: served 2327 closed days 2020-08-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2258
EDENUSDT: served 458 closed days 2025-09-30 .. 2026-12-31 (forming day dropped: 1) · stored before 446 · would add 12
ENAUSDT: served 1004 closed days 2024-04-02 .. 2026-12-31 (forming day dropped: 1) · stored before 1004 · would add 0
ENJUSDT: served 2815 closed days 2019-04-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2746
ERAUSDT: served 533 closed days 2025-07-17 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 464
ETHUSDT: served 3424 closed days 2017-08-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2353
EULUSDT: served 445 closed days 2025-10-13 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 376
FETUSDT: served 2864 closed days 2019-02-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2795
FILUSDT: served 2269 closed days 2020-10-15 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2200
GOOGLBUSDT: served 178 closed days 2026-07-07 .. 2026-12-31 (forming day dropped: 1) · stored before 137 · would add 41
GRAMUSDT: served 183 closed days 2026-07-02 .. 2026-12-31 (forming day dropped: 1) · stored before 134 · would add 49
HAEDALUSDT: served 590 closed days 2025-05-21 .. 2026-12-31 (forming day dropped: 1) · stored before 556 · would add 34
HBARUSDT: served 2651 closed days 2019-09-29 .. 2026-12-31 (forming day dropped: 1) · stored before 1037 · would add 1614
HOMEUSDT: served 568 closed days 2025-06-12 .. 2026-12-31 (forming day dropped: 1) · stored before 568 · would add 0
HYPEUSDT: served 99 closed days 2026-09-24 .. 2026-12-31 (forming day dropped: 1) · stored before 99 · would add 0
INITUSDT: served 617 closed days 2025-04-24 .. 2026-12-31 (forming day dropped: 1) · stored before 607 · would add 10
INJUSDT: served 2263 closed days 2020-10-21 .. 2026-12-31 (forming day dropped: 1) · stored before 1027 · would add 1236
INTCBUSDT: served 192 closed days 2026-06-23 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 59
IOSTUSDT: served 2842 closed days 2019-03-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2773
IOTXUSDT: served 2605 closed days 2019-11-14 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2536
KAVAUSDT: served 2625 closed days 2019-10-25 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2556
KITEUSDT: served 424 closed days 2025-11-03 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 355
KORUBUSDT: served 163 closed days 2026-07-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 94
LINKUSDT: served 2907 closed days 2019-01-16 .. 2026-12-31 (forming day dropped: 1) · stored before 1045 · would add 1862
LSKUSDT: served 2521 closed days 2020-02-06 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2452
LTCUSDT: served 3306 closed days 2017-12-13 .. 2026-12-31 (forming day dropped: 1) · stored before 1049 · would add 2257
MANTRAUSDT: served 303 closed days 2026-03-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 234
MARSCOINUSDT: served 119 closed days 2026-09-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 50
MEMEUSDT: served 1155 closed days 2023-11-03 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1086
MIRAUSDT: served 462 closed days 2025-09-26 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 393
MMTUSDT: served 423 closed days 2025-11-04 .. 2026-12-31 (forming day dropped: 1) · stored before 388 · would add 35
MSTRBUSDT: served 192 closed days 2026-06-23 .. 2026-12-31 (forming day dropped: 1) · stored before 168 · would add 24
MUBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 175 · would add 29
NEARUSDT: served 2270 closed days 2020-10-14 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1199
NILUSDT: served 648 closed days 2025-03-24 .. 2026-12-31 (forming day dropped: 1) · stored before 583 · would add 65
NOTUSDT: served 960 closed days 2024-05-16 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 891
NVDABUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 197 · would add 7
ONDOUSDT: served 630 closed days 2025-04-11 .. 2026-12-31 (forming day dropped: 1) · stored before 621 · would add 9
ONEUSDT: served 2771 closed days 2019-06-01 .. 2026-12-31 (forming day dropped: 1) · stored before 1003 · would add 1768
PARTIUSDT: served 647 closed days 2025-03-25 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 578
PEPEUSDT: served 1337 closed days 2023-05-05 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1268
PORTALUSDT: served 1037 closed days 2024-02-29 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 38
PREDICTUSDT: served 21 closed days 2026-12-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1 · would add 20
PROMUSDT: served 1386 closed days 2023-03-17 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 387
PUMPUSDT: served 477 closed days 2025-09-11 .. 2026-12-31 (forming day dropped: 1) · stored before 477 · would add 0
QNTUSDT: served 1982 closed days 2021-07-29 .. 2026-12-31 (forming day dropped: 1) · stored before 1004 · would add 978
QQQBUSDT: served 185 closed days 2026-06-30 .. 2026-12-31 (forming day dropped: 1) · stored before 144 · would add 41
RAREUSDT: served 1908 closed days 2021-10-11 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1839
REDUSDT: served 672 closed days 2025-02-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 603
RLUSDUSDT: served 344 closed days 2026-01-22 .. 2026-12-31 (forming day dropped: 1) · stored before 273 · would add 71
RWUSDUSDT: served 80 closed days 2026-10-13 .. 2026-12-31 (forming day dropped: 1) · stored before 65 · would add 15
SHELLUSDT: served 673 closed days 2025-02-27 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 604
SKHYBUSDT: served 172 closed days 2026-07-13 .. 2026-12-31 (forming day dropped: 1) · stored before 142 · would add 30
SKYUSDT: served 471 closed days 2025-09-17 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 402
SNDKBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 71
SOLUSDT: served 2334 closed days 2020-08-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1263
SOPHUSDT: served 583 closed days 2025-05-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 514
SOXLBUSDT: served 178 closed days 2026-07-07 .. 2026-12-31 (forming day dropped: 1) · stored before 107 · would add 71
SOXSBUSDT: served 156 closed days 2026-07-29 .. 2026-12-31 (forming day dropped: 1) · stored before 122 · would add 34
SPCXBUSDT: served 203 closed days 2026-06-12 .. 2026-12-31 (forming day dropped: 1) · stored before 132 · would add 71
STRKUSDT: served 1046 closed days 2024-02-20 .. 2026-12-31 (forming day dropped: 1) · stored before 1046 · would add 0
SUIUSDT: served 1339 closed days 2023-05-03 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 268
TAOUSDT: served 995 closed days 2024-04-11 .. 2026-12-31 (forming day dropped: 1) · stored before 995 · would add 0
TRUMPUSDT: served 712 closed days 2025-01-19 .. 2026-12-31 (forming day dropped: 1) · stored before 656 · would add 56
TRXUSDT: served 3126 closed days 2018-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1063 · would add 2063
UNIUSDT: served 2297 closed days 2020-09-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1226
USD1USDT: served 589 closed days 2025-05-22 .. 2026-12-31 (forming day dropped: 1) · stored before 518 · would add 71
UUSDT: served 353 closed days 2026-01-13 .. 2026-12-31 (forming day dropped: 1) · stored before 353 · would add 0
WINUSDT: served 2710 closed days 2019-08-01 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2641
WLDUSDT: served 1257 closed days 2023-07-24 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 186
WLFIUSDT: served 487 closed days 2025-09-01 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 418
XAUTUSDT: served 281 closed days 2026-03-26 .. 2026-12-31 (forming day dropped: 1) · stored before 260 · would add 21
XLMUSDT: served 3137 closed days 2018-05-31 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 2138
XPLUSDT: served 463 closed days 2025-09-25 .. 2026-12-31 (forming day dropped: 1) · stored before 437 · would add 26
XRPUSDT: served 3164 closed days 2018-05-04 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2093
ZECUSDT: served 2843 closed days 2019-03-21 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1772
ZROUSDT: served 925 closed days 2024-06-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 856
DRY RUN — nothing written
pairs answered: 105   FAILED: 0   days that would be added in all: 86413
2027-01-01 15:30:28 UTC
== H1 done ==
```

Read back: branch right, app 5.321, 105 pairs answered, 0 FAILED, 86,413 days would be added, nothing written. Many
pairs held 69 daily candles.

## BLOCK H2 — Linux box, the history tool WRITES (inserts only; handed after the H1 paste)

```
cd /srv/brotherbot && echo "== H2: the FULL daily history of every stored crypto pair from Binance — WRITES: it INSERTS the closed days that are not stored into ch_candles and re-reads each pair's daily row in ch_coverage; no stored candle is changed or deleted; no restart; no other table ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "branch claude/quirky-davinci-8wvfxd  head $(git rev-parse --short HEAD)  app $v" && [ "$v" = "5.321" ] && L="$(docker compose exec -T app python -c $'from app.database import SessionLocal\nfrom investplan import adapters\ndb = SessionLocal()\ntry:\n    print(",".join(adapters.choices(db, "CRYPTO", limit=2000)))\nfinally:\n    db.close()' < /dev/null 2>/dev/null | tail -n 1)" && echo "pairs with a stored daily candle: $(echo "$L" | tr ',' '\n' | grep -c .)   (silent for some minutes now: the tool prints when every pair is read)" && [ -n "$L" ] && { o="$(docker compose exec -T app python -m scripts.investplan_fetch_daily --symbols "$L" --write < /dev/null 2>&1 | cut -c1-330)" ; echo "$o" ; echo "pairs answered: $(echo "$o" | grep -c ' served ')   FAILED: $(echo "$o" | grep -c 'FAILED')   days inserted in all: $(echo "$o" | sed -n 's/.* inserted \([0-9][0-9]*\) .*/\1/p' | awk '{s+=$1} END {print s+0}')   refused in all: $(echo "$o" | sed -n 's/.* refused \([0-9][0-9]*\) .*/\1/p' | awk '{s+=$1} END {print s+0}')   lines that DO NOT MATCH: $(echo "$o" | grep -c 'DOES NOT MATCH')   coverage GAPPED: $(echo "$o" | grep -c 'coverage GAPPED')   VALIDATED: $(echo "$o" | grep -c 'coverage VALIDATED')" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "== H2 done ==" ; }
```

## HIS H2 PASTE — WORD FOR WORD

```
== H2: the FULL daily history of every stored crypto pair from Binance — WRITES: it INSERTS the closed days that are not stored into ch_candles and re-reads each pair's daily row in ch_coverage; no stored candle is changed or deleted; no restart; no other table ==
2027-01-01 15:37:33 UTC
branch claude/quirky-davinci-8wvfxd  head 672afbd  app 5.321
pairs with a stored daily candle: 105   (silent for some minutes now: the tool prints when every pair is read)
== Investment Plan: daily history from Binance · WRITE · asked from 2017-01-01 · read 2027-01-01 15:37 UTC ==
AAVEUSDT: served 2269 closed days 2020-10-15 .. 2026-12-31 (forming day dropped: 1) · stored before 1012 · would add 1257 · inserted 1257 · refused 0 · stored now 2269 · coverage VALIDATED n=2269 gaps=0 · MATCHES
ADAUSDT: served 3181 closed days 2018-04-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1070 · would add 2111 · inserted 2111 · refused 0 · stored now 3181 · coverage VALIDATED n=3181 gaps=0 · MATCHES
AIUSDT: served 1093 closed days 2024-01-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1024 · inserted 1024 · refused 0 · stored now 1093 · coverage VALIDATED n=1093 gaps=0 · MATCHES
ALGOUSDT: served 2750 closed days 2019-06-22 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 1751 · inserted 1751 · refused 0 · stored now 2750 · coverage VALIDATED n=2750 gaps=0 · MATCHES
ALLOUSDT: served 416 closed days 2025-11-11 .. 2026-12-31 (forming day dropped: 1) · stored before 394 · would add 22 · inserted 22 · refused 0 · stored now 416 · coverage VALIDATED n=416 gaps=0 · MATCHES
ALTUSDT: served 1072 closed days 2024-01-25 .. 2026-12-31 (forming day dropped: 1) · stored before 1000 · would add 72 · inserted 72 · refused 0 · stored now 1072 · coverage VALIDATED n=1072 gaps=0 · MATCHES
ANTBUSDT: served 43 closed days 2026-11-19 .. 2026-12-31 (forming day dropped: 1) · stored before 33 · would add 10 · inserted 10 · refused 0 · stored now 43 · coverage VALIDATED n=43 gaps=0 · MATCHES
ARBUSDT: served 1380 closed days 2023-03-23 .. 2026-12-31 (forming day dropped: 1) · stored before 1020 · would add 360 · inserted 360 · refused 0 · stored now 1380 · coverage VALIDATED n=1380 gaps=0 · MATCHES
ARKUSDT: served 1197 closed days 2023-09-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1128 · inserted 1128 · refused 0 · stored now 1197 · coverage VALIDATED n=1197 gaps=0 · MATCHES
ASTERUSDT: served 452 closed days 2025-10-06 .. 2026-12-31 (forming day dropped: 1) · stored before 424 · would add 28 · inserted 28 · refused 0 · stored now 452 · coverage VALIDATED n=452 gaps=0 · MATCHES
ATUSDT: served 400 closed days 2025-11-27 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 331 · inserted 331 · refused 0 · stored now 400 · coverage VALIDATED n=400 gaps=0 · MATCHES
AVAXUSDT: served 2292 closed days 2020-09-22 .. 2026-12-31 (forming day dropped: 1) · stored before 1045 · would add 1247 · inserted 1247 · refused 0 · stored now 2292 · coverage VALIDATED n=2292 gaps=0 · MATCHES
BANANAUSDT: served 895 closed days 2024-07-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 826 · inserted 826 · refused 0 · stored now 895 · coverage VALIDATED n=895 gaps=0 · MATCHES
BANKUSDT: served 414 closed days 2025-11-13 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 345 · inserted 345 · refused 0 · stored now 414 · coverage VALIDATED n=414 gaps=0 · MATCHES
BARDUSDT: served 470 closed days 2025-09-18 .. 2026-12-31 (forming day dropped: 1) · stored before 422 · would add 48 · inserted 48 · refused 0 · stored now 470 · coverage VALIDATED n=470 gaps=0 · MATCHES
BCHUSDT: served 2591 closed days 2019-11-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2522 · inserted 2522 · refused 0 · stored now 2591 · coverage VALIDATED n=2591 gaps=0 · MATCHES
BEAMXUSDT: served 1144 closed days 2023-11-14 .. 2026-12-31 (forming day dropped: 1) · stored before 1001 · would add 143 · inserted 143 · refused 0 · stored now 1144 · coverage VALIDATED n=1144 gaps=0 · MATCHES
BFUSDUSDT: served 506 closed days 2025-08-13 .. 2026-12-31 (forming day dropped: 1) · stored before 479 · would add 27 · inserted 27 · refused 0 · stored now 506 · coverage VALIDATED n=506 gaps=0 · MATCHES
BMTUSDT: served 654 closed days 2025-03-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 585 · inserted 585 · refused 0 · stored now 654 · coverage VALIDATED n=654 gaps=0 · MATCHES
BNBUSDT: served 3343 closed days 2017-11-06 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2272 · inserted 2271 · refused 1 · stored now 3342 · coverage GAPPED n=3342 gaps=1 · MATCHES · first refusals: ['candle integrity: close time 2018-02-08T00:28:15.787000+00:00 is not open + 1d at 2018-02-08T
BREVUSDT: served 360 closed days 2026-01-06 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 291 · inserted 291 · refused 0 · stored now 360 · coverage VALIDATED n=360 gaps=0 · MATCHES
BTCUSDT: served 3424 closed days 2017-08-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2353 · inserted 2352 · refused 1 · stored now 3423 · coverage GAPPED n=3423 gaps=1 · MATCHES · first refusals: ['candle integrity: close time 2018-02-08T00:28:14.789000+00:00 is not open + 1d at 2018-02-08T
CATIUSDT: served 833 closed days 2024-09-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 764 · inserted 764 · refused 0 · stored now 833 · coverage VALIDATED n=833 gaps=0 · MATCHES
CKBUSDT: served 2166 closed days 2021-01-26 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2097 · inserted 2097 · refused 0 · stored now 2166 · coverage VALIDATED n=2166 gaps=0 · MATCHES
CRCLBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 71 · inserted 71 · refused 0 · stored now 204 · coverage VALIDATED n=204 gaps=0 · MATCHES
CYBERUSDT: served 1235 closed days 2023-08-15 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1166 · inserted 1166 · refused 0 · stored now 1235 · coverage VALIDATED n=1235 gaps=0 · MATCHES
DIAUSDT: served 2310 closed days 2020-09-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2241 · inserted 2241 · refused 0 · stored now 2310 · coverage VALIDATED n=2310 gaps=0 · MATCHES
DOGEUSDT: served 2737 closed days 2019-07-05 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1666 · inserted 1666 · refused 0 · stored now 2737 · coverage VALIDATED n=2737 gaps=0 · MATCHES
DOTUSDT: served 2327 closed days 2020-08-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2258 · inserted 2258 · refused 0 · stored now 2327 · coverage VALIDATED n=2327 gaps=0 · MATCHES
EDENUSDT: served 458 closed days 2025-09-30 .. 2026-12-31 (forming day dropped: 1) · stored before 446 · would add 12 · inserted 12 · refused 0 · stored now 458 · coverage VALIDATED n=458 gaps=0 · MATCHES
ENAUSDT: served 1004 closed days 2024-04-02 .. 2026-12-31 (forming day dropped: 1) · stored before 1004 · would add 0 · inserted 0 · refused 0 · stored now 1004 · coverage VALIDATED n=1004 gaps=0 · MATCHES
ENJUSDT: served 2815 closed days 2019-04-18 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2746 · inserted 2746 · refused 0 · stored now 2815 · coverage VALIDATED n=2815 gaps=0 · MATCHES
ERAUSDT: served 533 closed days 2025-07-17 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 464 · inserted 464 · refused 0 · stored now 533 · coverage VALIDATED n=533 gaps=0 · MATCHES
ETHUSDT: served 3424 closed days 2017-08-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2353 · inserted 2352 · refused 1 · stored now 3423 · coverage GAPPED n=3423 gaps=1 · MATCHES · first refusals: ['candle integrity: close time 2018-02-08T00:28:14.800000+00:00 is not open + 1d at 2018-02-08T
EULUSDT: served 445 closed days 2025-10-13 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 376 · inserted 376 · refused 0 · stored now 445 · coverage VALIDATED n=445 gaps=0 · MATCHES
FETUSDT: served 2864 closed days 2019-02-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2795 · inserted 2795 · refused 0 · stored now 2864 · coverage VALIDATED n=2864 gaps=0 · MATCHES
FILUSDT: served 2269 closed days 2020-10-15 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2200 · inserted 2200 · refused 0 · stored now 2269 · coverage VALIDATED n=2269 gaps=0 · MATCHES
GOOGLBUSDT: served 178 closed days 2026-07-07 .. 2026-12-31 (forming day dropped: 1) · stored before 137 · would add 41 · inserted 41 · refused 0 · stored now 178 · coverage VALIDATED n=178 gaps=0 · MATCHES
GRAMUSDT: served 183 closed days 2026-07-02 .. 2026-12-31 (forming day dropped: 1) · stored before 134 · would add 49 · inserted 49 · refused 0 · stored now 183 · coverage VALIDATED n=183 gaps=0 · MATCHES
HAEDALUSDT: served 590 closed days 2025-05-21 .. 2026-12-31 (forming day dropped: 1) · stored before 556 · would add 34 · inserted 34 · refused 0 · stored now 590 · coverage VALIDATED n=590 gaps=0 · MATCHES
HBARUSDT: served 2651 closed days 2019-09-29 .. 2026-12-31 (forming day dropped: 1) · stored before 1037 · would add 1614 · inserted 1614 · refused 0 · stored now 2651 · coverage VALIDATED n=2651 gaps=0 · MATCHES
HOMEUSDT: served 568 closed days 2025-06-12 .. 2026-12-31 (forming day dropped: 1) · stored before 568 · would add 0 · inserted 0 · refused 0 · stored now 568 · coverage VALIDATED n=568 gaps=0 · MATCHES
HYPEUSDT: served 99 closed days 2026-09-24 .. 2026-12-31 (forming day dropped: 1) · stored before 99 · would add 0 · inserted 0 · refused 0 · stored now 99 · coverage VALIDATED n=99 gaps=0 · MATCHES
INITUSDT: served 617 closed days 2025-04-24 .. 2026-12-31 (forming day dropped: 1) · stored before 607 · would add 10 · inserted 10 · refused 0 · stored now 617 · coverage VALIDATED n=617 gaps=0 · MATCHES
INJUSDT: served 2263 closed days 2020-10-21 .. 2026-12-31 (forming day dropped: 1) · stored before 1027 · would add 1236 · inserted 1236 · refused 0 · stored now 2263 · coverage VALIDATED n=2263 gaps=0 · MATCHES
INTCBUSDT: served 192 closed days 2026-06-23 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 59 · inserted 59 · refused 0 · stored now 192 · coverage VALIDATED n=192 gaps=0 · MATCHES
IOSTUSDT: served 2842 closed days 2019-03-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2773 · inserted 2773 · refused 0 · stored now 2842 · coverage VALIDATED n=2842 gaps=0 · MATCHES
IOTXUSDT: served 2605 closed days 2019-11-14 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2536 · inserted 2536 · refused 0 · stored now 2605 · coverage VALIDATED n=2605 gaps=0 · MATCHES
KAVAUSDT: served 2625 closed days 2019-10-25 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2556 · inserted 2556 · refused 0 · stored now 2625 · coverage VALIDATED n=2625 gaps=0 · MATCHES
KITEUSDT: served 424 closed days 2025-11-03 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 355 · inserted 355 · refused 0 · stored now 424 · coverage VALIDATED n=424 gaps=0 · MATCHES
KORUBUSDT: served 163 closed days 2026-07-22 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 94 · inserted 94 · refused 0 · stored now 163 · coverage VALIDATED n=163 gaps=0 · MATCHES
LINKUSDT: served 2907 closed days 2019-01-16 .. 2026-12-31 (forming day dropped: 1) · stored before 1045 · would add 1862 · inserted 1862 · refused 0 · stored now 2907 · coverage VALIDATED n=2907 gaps=0 · MATCHES
LSKUSDT: served 2521 closed days 2020-02-06 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2452 · inserted 2452 · refused 0 · stored now 2521 · coverage VALIDATED n=2521 gaps=0 · MATCHES
LTCUSDT: served 3306 closed days 2017-12-13 .. 2026-12-31 (forming day dropped: 1) · stored before 1049 · would add 2257 · inserted 2256 · refused 1 · stored now 3305 · coverage GAPPED n=3305 gaps=1 · MATCHES · first refusals: ['candle integrity: close time 2018-02-08T00:28:16.812000+00:00 is not open + 1d at 2018-02-08T
MANTRAUSDT: served 303 closed days 2026-03-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 234 · inserted 234 · refused 0 · stored now 303 · coverage VALIDATED n=303 gaps=0 · MATCHES
MARSCOINUSDT: served 119 closed days 2026-09-04 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 50 · inserted 50 · refused 0 · stored now 119 · coverage VALIDATED n=119 gaps=0 · MATCHES
MEMEUSDT: served 1155 closed days 2023-11-03 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1086 · inserted 1086 · refused 0 · stored now 1155 · coverage VALIDATED n=1155 gaps=0 · MATCHES
MIRAUSDT: served 462 closed days 2025-09-26 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 393 · inserted 393 · refused 0 · stored now 462 · coverage VALIDATED n=462 gaps=0 · MATCHES
MMTUSDT: served 423 closed days 2025-11-04 .. 2026-12-31 (forming day dropped: 1) · stored before 388 · would add 35 · inserted 35 · refused 0 · stored now 423 · coverage VALIDATED n=423 gaps=0 · MATCHES
MSTRBUSDT: served 192 closed days 2026-06-23 .. 2026-12-31 (forming day dropped: 1) · stored before 168 · would add 24 · inserted 24 · refused 0 · stored now 192 · coverage VALIDATED n=192 gaps=0 · MATCHES
MUBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 175 · would add 29 · inserted 29 · refused 0 · stored now 204 · coverage VALIDATED n=204 gaps=0 · MATCHES
NEARUSDT: served 2270 closed days 2020-10-14 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1199 · inserted 1199 · refused 0 · stored now 2270 · coverage VALIDATED n=2270 gaps=0 · MATCHES
NILUSDT: served 648 closed days 2025-03-24 .. 2026-12-31 (forming day dropped: 1) · stored before 583 · would add 65 · inserted 65 · refused 0 · stored now 648 · coverage VALIDATED n=648 gaps=0 · MATCHES
NOTUSDT: served 960 closed days 2024-05-16 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 891 · inserted 891 · refused 0 · stored now 960 · coverage VALIDATED n=960 gaps=0 · MATCHES
NVDABUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 197 · would add 7 · inserted 7 · refused 0 · stored now 204 · coverage VALIDATED n=204 gaps=0 · MATCHES
ONDOUSDT: served 630 closed days 2025-04-11 .. 2026-12-31 (forming day dropped: 1) · stored before 621 · would add 9 · inserted 9 · refused 0 · stored now 630 · coverage VALIDATED n=630 gaps=0 · MATCHES
ONEUSDT: served 2771 closed days 2019-06-01 .. 2026-12-31 (forming day dropped: 1) · stored before 1003 · would add 1768 · inserted 1768 · refused 0 · stored now 2771 · coverage VALIDATED n=2771 gaps=0 · MATCHES
PARTIUSDT: served 647 closed days 2025-03-25 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 578 · inserted 578 · refused 0 · stored now 647 · coverage VALIDATED n=647 gaps=0 · MATCHES
PEPEUSDT: served 1337 closed days 2023-05-05 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1268 · inserted 1268 · refused 0 · stored now 1337 · coverage VALIDATED n=1337 gaps=0 · MATCHES
PORTALUSDT: served 1037 closed days 2024-02-29 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 38 · inserted 38 · refused 0 · stored now 1037 · coverage VALIDATED n=1037 gaps=0 · MATCHES
PREDICTUSDT: served 21 closed days 2026-12-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1 · would add 20 · inserted 20 · refused 0 · stored now 21 · coverage VALIDATED n=21 gaps=0 · MATCHES
PROMUSDT: served 1386 closed days 2023-03-17 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 387 · inserted 387 · refused 0 · stored now 1386 · coverage VALIDATED n=1386 gaps=0 · MATCHES
PUMPUSDT: served 477 closed days 2025-09-11 .. 2026-12-31 (forming day dropped: 1) · stored before 477 · would add 0 · inserted 0 · refused 0 · stored now 477 · coverage VALIDATED n=477 gaps=0 · MATCHES
QNTUSDT: served 1982 closed days 2021-07-29 .. 2026-12-31 (forming day dropped: 1) · stored before 1004 · would add 978 · inserted 978 · refused 0 · stored now 1982 · coverage VALIDATED n=1982 gaps=0 · MATCHES
QQQBUSDT: served 185 closed days 2026-06-30 .. 2026-12-31 (forming day dropped: 1) · stored before 144 · would add 41 · inserted 41 · refused 0 · stored now 185 · coverage VALIDATED n=185 gaps=0 · MATCHES
RAREUSDT: served 1908 closed days 2021-10-11 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 1839 · inserted 1839 · refused 0 · stored now 1908 · coverage VALIDATED n=1908 gaps=0 · MATCHES
REDUSDT: served 672 closed days 2025-02-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 603 · inserted 603 · refused 0 · stored now 672 · coverage VALIDATED n=672 gaps=0 · MATCHES
RLUSDUSDT: served 344 closed days 2026-01-22 .. 2026-12-31 (forming day dropped: 1) · stored before 273 · would add 71 · inserted 71 · refused 0 · stored now 344 · coverage VALIDATED n=344 gaps=0 · MATCHES
RWUSDUSDT: served 80 closed days 2026-10-13 .. 2026-12-31 (forming day dropped: 1) · stored before 65 · would add 15 · inserted 15 · refused 0 · stored now 80 · coverage VALIDATED n=80 gaps=0 · MATCHES
SHELLUSDT: served 673 closed days 2025-02-27 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 604 · inserted 604 · refused 0 · stored now 673 · coverage VALIDATED n=673 gaps=0 · MATCHES
SKHYBUSDT: served 172 closed days 2026-07-13 .. 2026-12-31 (forming day dropped: 1) · stored before 142 · would add 30 · inserted 30 · refused 0 · stored now 172 · coverage VALIDATED n=172 gaps=0 · MATCHES
SKYUSDT: served 471 closed days 2025-09-17 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 402 · inserted 402 · refused 0 · stored now 471 · coverage VALIDATED n=471 gaps=0 · MATCHES
SNDKBUSDT: served 204 closed days 2026-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 133 · would add 71 · inserted 71 · refused 0 · stored now 204 · coverage VALIDATED n=204 gaps=0 · MATCHES
SOLUSDT: served 2334 closed days 2020-08-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1263 · inserted 1263 · refused 0 · stored now 2334 · coverage VALIDATED n=2334 gaps=0 · MATCHES
SOPHUSDT: served 583 closed days 2025-05-28 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 514 · inserted 514 · refused 0 · stored now 583 · coverage VALIDATED n=583 gaps=0 · MATCHES
SOXLBUSDT: served 178 closed days 2026-07-07 .. 2026-12-31 (forming day dropped: 1) · stored before 107 · would add 71 · inserted 71 · refused 0 · stored now 178 · coverage VALIDATED n=178 gaps=0 · MATCHES
SOXSBUSDT: served 156 closed days 2026-07-29 .. 2026-12-31 (forming day dropped: 1) · stored before 122 · would add 34 · inserted 34 · refused 0 · stored now 156 · coverage VALIDATED n=156 gaps=0 · MATCHES
SPCXBUSDT: served 203 closed days 2026-06-12 .. 2026-12-31 (forming day dropped: 1) · stored before 132 · would add 71 · inserted 71 · refused 0 · stored now 203 · coverage VALIDATED n=203 gaps=0 · MATCHES
STRKUSDT: served 1046 closed days 2024-02-20 .. 2026-12-31 (forming day dropped: 1) · stored before 1046 · would add 0 · inserted 0 · refused 0 · stored now 1046 · coverage VALIDATED n=1046 gaps=0 · MATCHES
SUIUSDT: served 1339 closed days 2023-05-03 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 268 · inserted 268 · refused 0 · stored now 1339 · coverage VALIDATED n=1339 gaps=0 · MATCHES
TAOUSDT: served 995 closed days 2024-04-11 .. 2026-12-31 (forming day dropped: 1) · stored before 995 · would add 0 · inserted 0 · refused 0 · stored now 995 · coverage VALIDATED n=995 gaps=0 · MATCHES
TRUMPUSDT: served 712 closed days 2025-01-19 .. 2026-12-31 (forming day dropped: 1) · stored before 656 · would add 56 · inserted 56 · refused 0 · stored now 712 · coverage VALIDATED n=712 gaps=0 · MATCHES
TRXUSDT: served 3126 closed days 2018-06-11 .. 2026-12-31 (forming day dropped: 1) · stored before 1063 · would add 2063 · inserted 2063 · refused 0 · stored now 3126 · coverage VALIDATED n=3126 gaps=0 · MATCHES
UNIUSDT: served 2297 closed days 2020-09-17 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1226 · inserted 1226 · refused 0 · stored now 2297 · coverage VALIDATED n=2297 gaps=0 · MATCHES
USD1USDT: served 589 closed days 2025-05-22 .. 2026-12-31 (forming day dropped: 1) · stored before 518 · would add 71 · inserted 71 · refused 0 · stored now 589 · coverage VALIDATED n=589 gaps=0 · MATCHES
UUSDT: served 353 closed days 2026-01-13 .. 2026-12-31 (forming day dropped: 1) · stored before 353 · would add 0 · inserted 0 · refused 0 · stored now 353 · coverage VALIDATED n=353 gaps=0 · MATCHES
WINUSDT: served 2710 closed days 2019-08-01 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 2641 · inserted 2641 · refused 0 · stored now 2710 · coverage VALIDATED n=2710 gaps=0 · MATCHES
WLDUSDT: served 1257 closed days 2023-07-24 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 186 · inserted 186 · refused 0 · stored now 1257 · coverage VALIDATED n=1257 gaps=0 · MATCHES
WLFIUSDT: served 487 closed days 2025-09-01 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 418 · inserted 418 · refused 0 · stored now 487 · coverage VALIDATED n=487 gaps=0 · MATCHES
XAUTUSDT: served 281 closed days 2026-03-26 .. 2026-12-31 (forming day dropped: 1) · stored before 260 · would add 21 · inserted 21 · refused 0 · stored now 281 · coverage VALIDATED n=281 gaps=0 · MATCHES
XLMUSDT: served 3137 closed days 2018-05-31 .. 2026-12-31 (forming day dropped: 1) · stored before 999 · would add 2138 · inserted 2138 · refused 0 · stored now 3137 · coverage VALIDATED n=3137 gaps=0 · MATCHES
XPLUSDT: served 463 closed days 2025-09-25 .. 2026-12-31 (forming day dropped: 1) · stored before 437 · would add 26 · inserted 26 · refused 0 · stored now 463 · coverage VALIDATED n=463 gaps=0 · MATCHES
XRPUSDT: served 3164 closed days 2018-05-04 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 2093 · inserted 2093 · refused 0 · stored now 3164 · coverage VALIDATED n=3164 gaps=0 · MATCHES
ZECUSDT: served 2843 closed days 2019-03-21 .. 2026-12-31 (forming day dropped: 1) · stored before 1071 · would add 1772 · inserted 1772 · refused 0 · stored now 2843 · coverage VALIDATED n=2843 gaps=0 · MATCHES
ZROUSDT: served 925 closed days 2024-06-20 .. 2026-12-31 (forming day dropped: 1) · stored before 69 · would add 856 · inserted 856 · refused 0 · stored now 925 · coverage VALIDATED n=925 gaps=0 · MATCHES
pairs answered: 105   FAILED: 0   days inserted in all: 86409   refused in all: 4   lines that DO NOT MATCH: 0   coverage GAPPED: 4   VALIDATED: 101
2027-01-01 15:39:33 UTC
== H2 done ==
```

Read back: 105 pairs answered, 0 FAILED, 86,409 days inserted (86,413 less the 4 refused), 0 lines that do not match,
coverage GAPPED for BNBUSDT, BTCUSDT, ETHUSDT and LTCUSDT (the candle of 2018-02-08) and VALIDATED for 101. Two minutes.
What the older `/crypto-hunter/investment` page shows after it: NOT SEEN.

## BLOCK U33 — Linux box, update to 5.322 (written and tried 2027-01-01 16:13 UTC; HANDED 16:57 UTC after his S0 paste below, RUN by him)

It was handed only after his word "merge" for 5.322 AND a fresh S0 paste read back (LIVE BEFORE COMMAND). It is U32 with
the version moved, two files checked after the pull, and one more read-only part: the card of an EXAMPLE plan worked out
on the box (not saved, not sent) and the Telegram line. **It restarts app and sweeper together. It makes no table and
no column, touches no row, saves no plan and sends no message.** What it hides: the check's output is cut at 560
characters a line and 34 lines; the build's own output is shown whole.

```
cd /srv/brotherbot && echo "== U33: update the box to 5.322 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO column is made; NO row is touched; NO file for the Windows box changes; new: on /investment the CARD of a plan, entry, SL, TP, duration, and its message to your own Telegram when YOU save a plan; THIS BLOCK SAVES NO PLAN AND SENDS NO MESSAGE) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.321" ] || [ "$v" = "5.322" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.322"' app/version.py && [ -f investplan/card.py ] && [ -f app/services/investplan_message.py ] && grep -qF 'COPY investplan ./investplan' Dockerfile && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Investment Plan: its tables, what it reads on this box, the card of an example plan (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timedelta, timezone\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("ip_"))\nprint("  tables:", len(names), "of 2 |", " ".join(names) if names else "NONE")\nfrom investplan import adapters, card, page, rules\nfrom app.models.platform import TELEGRAM_EVENTS, TelegramSettings\nfrom investplan.models import IpPlan, IpPlanRevision\nfrom app.services.tt import core\nprint("  rules:", rules.RULES_VERSION, rules.RULES_HASH[:12], "(ip-v2 = the rules with the target)")\ndb = SessionLocal()\ntry:\n    print("  rows: plans", db.query(func.count(IpPlan.id)).scalar(), "| revisions", db.query(func.count(IpPlanRevision.id)).scalar(), "(an update writes none; rows appear only when a plan is saved on the page)")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    now = datetime.now(timezone.utc)\n    for m, want in (("CRYPTO", "BTCUSDT"), ("STOCK", "AAPL"), ("MT5", "XAUUSD")):\n        try:\n            ch = adapters.choices(db, m)\n            if not ch:\n                print("  " + m + ": 0 assets with a stored daily bar: the page will say NOT USABLE for this market")\n                continue\n            sym = want if want in ch else ch[0]\n            r = page.research(db, m, sym, 30, now)\n            q = r["quality"]\n            bad = [c["label"] + " = " + c["grade"] for c in q["checks"] if c["grade"] != "GOOD"]\n            t = r.get("table") or {}\n            a = t.get("all") or {}\n            print("  " + m + ":", len(ch), "assets listed (the list stops at 400) | read", sym, "from", r["source"], "| grade", q["grade"], "| not GOOD:", "; ".join(bad)[:200] if bad else "none", "| independent 30-day windows:", a.get("n", "no table"), a.get("label", ""))\n        except Exception as e:\n            print("  " + m + ": FAILED", type(e).__name__, str(e)[:160])\n    try:\n        r = page.research(db, "CRYPTO", "BTCUSDT", 30, now)\n        if r["quality"]["grade"] == "NOT USABLE" or not r.get("position"):\n            print("  the card of an EXAMPLE plan: BTCUSDT reads NOT USABLE on this box, so no card is made")\n        else:\n            p, err = page.preview(r, 1000, 5, 3, round(r["position"]["last_close"] * 0.8, 2))\n            if p is None:\n                print("  the card of an EXAMPLE plan: no plan:", err)\n            else:\n                print("  the card of an EXAMPLE plan (BTCUSDT, 30 days, amount 1000, loss 5 %, 3 steps, wrong below 80 % of the last close, data", r["quality"]["grade"] + "; worked out here, NOT saved, NOT sent):")\n                for k, v in card.lines(page.card_of(p, symbol="BTCUSDT", market="CRYPTO", hold_days=30, made=now, review_at=now + timedelta(days=30), grade=r["quality"]["grade"])):\n                    print("    " + k + ": " + v)\n    except Exception as e:\n        print("  the card of an EXAMPLE plan: FAILED", type(e).__name__, str(e)[:160])\n    try:\n        print("  Telegram: the switch investment_plan is", "in the list" if "investment_plan" in TELEGRAM_EVENTS else "MISSING", "| users with a verified bot of their own:", db.query(func.count(TelegramSettings.id)).filter(TelegramSettings.verified.is_(True)).scalar(), "| card messages recorded (rows of kind SEND):", db.query(func.count(IpPlanRevision.id)).filter(IpPlanRevision.kind == "SEND").scalar(), "| this block sends none")\n    except Exception as e:\n        print("  Telegram: FAILED", type(e).__name__, str(e)[:160])\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/investment", "/crypto-hunter/investment", "/trading-terminal", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-560 | tail -n 34 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U33 done ==" ; }
```

Tried on the stand-in box (a real checkout of this branch, a real app on 127.0.0.1:8000 over sqlite, a made-up `docker`
that copies what the Dockerfile copies; Binance's real BTCUSDT days, MADE-UP stock and MetaTrader rows for the stand-in
only), on commit `84d50c2`:
- from 5.321: exit 0, app and sweeper 5.322, and this tail (lines cut at 400 characters here):

```
app 5.322  sweeper 5.322  head 84d50c2
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, what it reads on this box, the card of an example plan (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v2 9c5bbc2571da (ip-v2 = the rules with the target)
  rows: plans 0 | revisions 0 (an update writes none; rows appear only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal OFF | trading_terminal_execution OFF
  CRYPTO: 1 assets listed (the list stops at 400) | read BTCUSDT from binance | grade GOOD | not GOOD: none | independent 30-day windows: 114 JUDGEABLE
  STOCK: 1 assets listed (the list stops at 400) | read AAPL from standin | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 50 EARLY
  MT5: 1 assets listed (the list stops at 400) | read XAUUSD from mt5:52834417 | grade GOOD | not GOOD: Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 51 EARLY
  the card of an EXAMPLE plan (BTCUSDT, 30 days, amount 1000, loss 5 %, 3 steps, wrong below 80 % of the last close, data GOOD; worked out here, NOT saved, NOT sent):
    ENTRY: step 1 at 49,382.95 (144.81) · step 2 at 44,938.484 (144.81) · step 3 at 40,494.019 (144.81) — 434.44 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
    SL: 39,506.36 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap
    TP: 55,334.356 (+12.1 %) — from this asset's own history: in 57 of 114 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 17.45, with every step filled 104.03; gain to loss with every step filled 2.08 to 1
    DURATION: 30 days — review on 2027-01-31
  Telegram: the switch investment_plan is in the list | users with a verified bot of their own: 0 | card messages recorded (rows of kind SEND): 0 | this block sends none
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 60G free of 252G, 15% used
== U33 done ==
Terminated
```

- a second run, from 5.322: exit 0, the same tail.
- from 5.320: exit 1 after the line "running app 5.320", nothing pulled, nothing built, nothing started.
The stand-in proves the block's own logic. It does not prove the box: the container lines, the switches, the counts and
the disk are the stand-in's.

## HIS WORD FOR 5.322, THE MERGE, AND THE S0 BEFORE THE UPDATE (1 Jan 2027; filed 2027-01-01 17:31 UTC)

Word for word: "why sir 50 skipped? Merge". The 50: all in `tests/test_indicator_reference.py` (45 need `numpy`, 5 need
`talib`; neither is in `requirements.lock`; the file was run by itself to count them). GitHub's two `test` checks on
`540eeba` ended `success` at 16:38 and 16:40 UTC; pull request 252 was merged at 16:40:36 UTC as `6a7c01b`, and the
merged tree equals the tested tree. Then block S0 (section 6 of `docs/START_HERE.md`) was given.

## HIS S0 PASTE (box clock 16:43:05 UTC) — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2027-01-01 16:43:05 UTC
branch claude/quirky-davinci-8wvfxd  head 672afbd
app 5.321  sweeper 5.321
-- 1 the containers --
app  Up 2 hours (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 2 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 01-01 16:41 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 01-01 16:41 UTC · no 15m candles: AAPL 5h, ANT 5h, AUDUSD 5h, DXY 5h, EURGBP 5h, EURJPY 5h, EURUSD 5h, GBPJPY 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 01-01 16:41 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 266772 bars compared, 266769 identical, MISSING
watcher rows: 20   GREEN 17   newest run 01-01 16:41 UTC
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

Read back: the right branch, head `672afbd`, app and sweeper 5.321, six containers Up, the backup of 31 Dec ok with
its off-server copy, Traceback 0 and 0, 105G free. Three watchers not GREEN, reading as at 14:07 UTC; why eight symbols
have no 15m candles for 5 hours is NOT KNOWN. U33 was handed after it (16:57 UTC; the branch ended at `6a7c01b`).

## HIS U33 PASTE — WORD FOR WORD (the lines above "app 5.322" were not pasted)

Before it he pasted the block itself, with no output; he was asked for the output and sent this.

```
app 5.322  sweeper 5.322  head 6a7c01b
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, what it reads on this box, the card of an example plan (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v2 9c5bbc2571da (ip-v2 = the rules with the target)
  rows: plans 0 | revisions 0 (an update writes none; rows appear only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal ON | trading_terminal_execution ON
  CRYPTO: 105 assets listed (the list stops at 400) | read BTCUSDT from binance | grade GOOD | not GOOD: none | independent 30-day windows: 114 JUDGEABLE
  STOCK: 400 assets listed (the list stops at 400) | read AAPL from alpaca | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 65 EARLY
  MT5: 32 assets listed (the list stops at 400) | read AAPL from mt5:52834417 | grade THIN | not GOOD: Stored daily history = THIN; Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 14 LUCK
  the card of an EXAMPLE plan (BTCUSDT, 30 days, amount 1000, loss 5 %, 3 steps, wrong below 80 % of the last close, data GOOD; worked out here, NOT saved, NOT sent):
    ENTRY: step 1 at 49,382.95 (144.81) · step 2 at 44,938.484 (144.81) · step 3 at 40,494.019 (144.81) — 434.44 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
    SL: 39,506.36 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap
    TP: 55,334.356 (+12.1 %) — from this asset's own history: in 57 of 114 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 17.45, with every step filled 104.03; gain to loss with every step filled 2.08 to 1
    DURATION: 30 days — review on 2027-01-31
  Telegram: the switch investment_plan is in the list | users with a verified bot of their own: 1 | card messages recorded (rows of kind SEND): 0 | this block sends none
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 105G free of 193G, 46% used
== U33 done ==
```

Read back: app and sweeper 5.322 at `6a7c01b`; tables 2 of 2; rules `ip-v2`; 0 plans, 0 revisions; the two Trading
Terminal switches ON and ON, unchanged (his own clicks); BTCUSDT GOOD with 114 independent 30-day windows (JUDGEABLE);
the example card has its four lines, TP +12.1 % "in 57 of 114", the same numbers as in the sandbox; stocks THIN
(the last bar is old), MetaTrader THIN with 14 windows (LUCK); ONE user has a verified bot of his own; 0 card messages;
`/investment` 302, `/readyz` 200; 40 of 40 packages; Traceback 0 and 0. NOT SEEN: the build's own output and the time
of the run (not pasted); the page in his browser; a card in his Telegram.

## AFTER U33: WHAT HE PASTED FROM HIS BROWSER, AND HIS WORD FOR 5.323 (1 Jan 2027; filed 2027-01-01 20:08 UTC)

First he pasted the OLDER page, `/crypto-hunter/investment`, with no other words; he was told it is not the page with
the card and that its first link leads there. Then "Merge 253" (the documents-only pull request; merged 19:36 UTC as
`2903546`, both checks green, the merged tree equal to the tested tree). Then the message below: his order, and the
new page `/investment` as his browser showed it on 5.322 — **so the page IS SEEN in his browser** (read 19:44 UTC,
rules `ip-v2 9c5bbc2571da`, BTCUSDT GOOD, 114 windows JUDGEABLE). He had typed 500 in the loss box and got "No plan".

### His paste of the older page — word for word

```
💎 Crypto Investment Plan — long-term research
🧭 Investment Plan for crypto and stocks (holding time, evidence count, a sized plan) → · ← intraday screener (a different thing)
Research support for evaluating assets over months to years. It reads stored daily candles and the universe snapshot; everything the exchange's data cannot support is marked UNAVAILABLE or QUALITATIVE, never invented. An intraday signal never becomes a thesis here. Not individualised financial advice; no guarantee of suitability or return; zones are analytical estimates, not guaranteed support; no capital amount is assumed.

🪙 CRYPTO HUNTER · RESEARCH — NON-EXECUTABLE
Service LIVE
Last scan scan-20270101-185032-11d7e4 COMPLETE 10 pairs · 1 qualified · 0 review · 0 gate-fail · 0 missed · 0 stale · data to 2027-01-01 18:50Z
Market data LIVE binance BTC 2.8m ETH 2.8m
Last candle 2027-01-01 18:50Z
Latest signal 2027-01-01 18:45Z
Book STALE 128s of 120s (stored)
Config d832372a4fed UNTESTED
alerts ON · operator channel ON
admin →
Asset (pair)
BTCUSDT
or type e.g. BTCUSDT
Research
BTC · BTCUSDT · BINANCE_SPOT
WATCHLIST data confidence HIGH · as of 2027-01-01 18:52Z
volatility MEDIUM, current drawdown -60.39% — monitor; fundamentals UNAVAILABLE here
liquidity LOW or confidence LOW → NOT_RECOMMENDED_NOW; volatility HIGH/EXTREME or drawdown < −60% → WATCHLIST; else FURTHER_RESEARCH (research-suitability only)
Criterion	Status	Value	Note
Last daily close	VERIFIED	49382.95	closed 1d candle 2026-12-31 (source binance); 18.9 h old
Stored daily history	VERIFIED	3424.0	3423 closed 1d candles from 2017-08-17; nothing before that is known here
Liquidity (24h quote volume, last universe snapshot)	VERIFIED	702855666.6437777	class HIGH; spread 0.002 bps at snapshot 2027-01-01 17:00Z
Realised volatility (annualised, daily closes)	VERIFIED	30d 0.896 1y 0.5	class MEDIUM (1y window where available)
Drawdown history (stored closes)	VERIFIED	max_drawdown_pct -83.19 peak_index 121 trough_index 484 current_drawdown_pct -60.39	max drawdown -83.19% peak 2017-12-16 → trough 2018-12-15; now -60.39% below the highest stored close
200-day EMA reference	VERIFIED	67095.79345736	price vs the 200-day EMA: -26.4%
Trailing returns (closes)	VERIFIED	30d -17.28 90d -41.57 1y -43.66	past returns are not forecasts
Asset purpose and utility	QUALITATIVE	—	QUALITATIVE — entered in the thesis by the researcher; not computed
Network activity and adoption	UNAVAILABLE	—	UNAVAILABLE — no on-chain / adoption data provider is configured (none purchased); not invented
Token supply and dilution	UNAVAILABLE	—	UNAVAILABLE — supply schedules are not served by Binance market data; no provider configured; not invented
Concentration and unlock risk	UNAVAILABLE	—	UNAVAILABLE — requires a tokenomics / holder-distribution source; none configured; not invented
Security, governance and protocol risk	QUALITATIVE	—	QUALITATIVE — entered in the thesis; not computed
Competitive position	QUALITATIVE	—	QUALITATIVE — entered in the thesis; not computed
Dependence on market cycles	PARTIAL	—	PARTIAL — the drawdown history below is the only measured input; interpretation is the researcher's
Potential accumulation zones (ANALYTICAL ESTIMATES from stored candles — not guaranteed support)
40832.87 (-17.3%) — weekly pivot low of 2026-12-04 ESTIMATE
research support only — not individualised financial advice, no guarantee of suitability or return; zones are analytical estimates, not guaranteed support
Save / revise the thesis for BTC
Horizon
SHORT_WATCH (review every 30 days)
Suitability
WATCHLIST
Research thesis
purpose, utility, why it matters over the horizon

Main supporting evidence (say which facts are verified vs. your estimate)

Main risks

Conditions that invalidate the plan

Reason for this revision
original thesis / what changed and why
Save revision (append-only)
Your research watchlist
Nothing on the watchlist
Research an asset above and save a thesis. Every later change is appended as a revision with its reason; nothing is overwritten.
```

### His order with the new page — word for word

```
build the Telegram message when a plan turns DUE or TARGET REACHED and 🧭 Investment Plan — crypto and stocks
rules ip-v2 · 9c5bbc2571da
For holding an asset for weeks to months. research support only — not advice, not a recommendation; a description of stored past prices and the arithmetic of your own numbers; this page sends no order: you place every order yourself. No code can know where a price turns; what is shown is where the price stands in its own stored history and how much evidence stands behind each number.

Source
Crypto (Binance spot)
Asset
BTCUSDT
Hold for
1 month
Days (read only with "my own number of days": 5 to 730)
7
Show
105 asset(s) of this source have stored daily bars. An asset with none stops at the data check below.
1 · DATA QUALITY — BTCUSDT · Crypto (Binance spot)
GOOD source binance · read 2027-01-01 19:44 UTC
The grade is the worst single check. THIN is shown on everything below. NOT USABLE stops the page here: nothing is estimated from data that did not pass.
Check	Grade	What was found	Limit
Last closed daily bar	GOOD	closed 19.7 h ago	closed at most 48 h ago
Stored daily history	GOOD	3423 closed daily bars from 2017-08-17 to 2026-12-31; nothing before that is known here	GOOD from 1095 days (3 years); NOT USABLE under 365 days
Missing days	GOOD	1 missing (0.03 %), 0 of them in the newest 400 days; against the market's own calendar; newest: 2018-02-08	GOOD: none in the newest 400 days and at most 0.5 % overall; NOT USABLE above 5.0 %
Unsound bars	GOOD	none	none
Liquidity (median money a day, newest 30 bars)	GOOD	median 1,229,768,916 a day from the same stored bars	GOOD from 500,000,000; NOT USABLE under 50,000,000
One-day step (an unadjusted split)	GOOD	not applied	not applied to Binance spot (no splits; real one-day falls near 40 % have happened)
· Binance spot daily candles (UTC days); returns are price returns
2 · WHERE THE PRICE STANDS
A description of the stored past — not a forecast.
Last daily close (2026-12-31)	49382.95
Against the highest stored close (2025-10-06)	-60.4 %
Share of stored daily closes at or below the last close	65 of 100
Against the 200-day average (68075.114)	-27.5 %
Realised volatility a year, from the newest 30 days / the newest year	91.2 % / 50.1 %
3423 stored closed daily bars. Nothing before the first of them is known here.
3 · WHAT HISTORY DID OVER 30 DAYS
Stored bars 2017-08-17 to 2026-12-31. Counted on independent windows of at most 30 calendar days (from a closed bar back to the earliest bar within the holding time): no two share a day, so n is the real amount of evidence.
Windows	n	Evidence	Median	10th .. 90th	Ended higher	Median fall inside	Worst fall inside
All independent windows	114	JUDGEABLE enough to judge	+1.6 %	-18.3 % .. +31.3 %	56 %	-8.3 %	-57.4 %
Windows that began in a state like today	29	EARLY not enough to judge	+1.9 %	-17.7 % .. +20.9 %	62 %	-6.5 %	-50.1 %
Today's state: the close is more than 50 % under the highest stored close, and below the 200-day average.
Windows like today against the other windows: CANNOT SEPARATE difference of the medians -6.4 % .. +4.0 % (95 of 100 resamples; 85 other windows)
Read DIFFERENT with care: about 1 table in 20 reads DIFFERENT by chance alone, and trying many assets and holding times finds exactly those. One DIFFERENT is a note to check, not a finding.
n under 20 is LUCK; 20 to 99 is EARLY; from 100 it can be judged. A fall inside a window is the lowest low after the start against the starting close. a description of this asset's own stored past, not a forecast; the buckets were fixed before looking. every number comes from independent windows only (no two share a day); percentile method: linear interpolation.
4 · YOUR PLAN — your numbers, arithmetic only
A buying plan. The steps are sized so that, if every step fills and the price then reaches your wrong-below price, the loss is the loss you accept. It never uses more than the amount.
Amount (in the asset's quote currency)
1000
Loss I accept, % of the amount (0.5 to 50)
500
Buying steps (1 to 5)
1
The plan is wrong below (price)
38555
Target price, TP (empty = from this asset's history)
60000
Work out the plan
Prices you may take the wrong-below price from (ESTIMATES from stored bars; none is chosen for you, and none is a promise that price holds there):
49000 (-0.8 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2024-08-02)
40832.87 (-17.3 % against the last close) — lowest stored low of the last 30 days
38555 (-21.9 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2024-01-19)
24901 (-49.6 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2023-09-08)
No plan: The loss you accept must be between 0.5 % and 50 % of the amount.
5 · YOUR SAVED PLANS
No saved plan yet. A saved plan is read again on every visit against the closed daily bars stored since it was made. make auto card idea with 1000 amount . should not need full details to give.
```

Read as two orders: (1) the message when a saved plan turns; PROVEN WRONG was added by this window and said so;
(2) a card without typing: amount 1000 is his word, loss 5 % and 3 steps are starting numbers of this window, the
wrong-below price comes from the asset's own history. Built as 5.323 (`docs/INVESTMENT_PLAN.md` section 9).

## BLOCK U34 — Linux box, update to 5.323 (written and tried 2027-01-01 20:33 UTC; HANDED 21:13 UTC after his S0 paste below, RUN by him)

It was handed only after his word "merge" for 5.323 AND a fresh S0 paste read back (LIVE BEFORE COMMAND). It is U33 with
the version moved, the new file and the sweeper's call checked after the pull, and the read-only part changed: the card
with NOTHING typed, worked out on the box (not saved, not sent), and one line about the new job. **It restarts app and
sweeper together. It makes no table and no column, touches no row, saves no plan and sends no message.** After it the
sweeper reads the saved plans every 30 minutes; with 0 plans saved that is one small query. What it hides: the check's
output is cut at 560 characters a line and to its last 34 lines; the sweeper's own line shows its last line only, cut
at 120 characters; the build's own output is shown whole.

```
cd /srv/brotherbot && echo "== U34: update the box to 5.323 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO column is made; NO row is touched; NO file for the Windows box changes; new: on /investment a card from DEFAULT numbers when you type none, and a job of the sweeper that tells the OWNER of a saved plan once when it turns DUE, TARGET REACHED or PROVEN WRONG; THIS BLOCK SAVES NO PLAN AND SENDS NO MESSAGE; after it the sweeper reads the saved plans every 30 minutes) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.322" ] || [ "$v" = "5.323" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.323"' app/version.py && [ -f investplan/card.py ] && [ -f app/services/investplan_watch.py ] && grep -qF 'investplan_watch import maybe_run' app/services/sweeper.py && grep -qF 'COPY investplan ./investplan' Dockerfile && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Investment Plan: its tables, what it reads on this box, the card with nothing typed, the job of the sweeper (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timedelta, timezone\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("ip_"))\nprint("  tables:", len(names), "of 2 |", " ".join(names) if names else "NONE")\nfrom investplan import adapters, card, page, rules\nfrom app.models.platform import TELEGRAM_EVENTS, TelegramSettings\nfrom investplan.models import IpPlan, IpPlanRevision\nfrom app.services.tt import core\nprint("  rules:", rules.RULES_VERSION, rules.RULES_HASH[:12], "(ip-v3 = the rules with the default numbers)")\ndb = SessionLocal()\ntry:\n    print("  rows: plans", db.query(func.count(IpPlan.id)).scalar(), "| revisions", db.query(func.count(IpPlanRevision.id)).scalar(), "(an update writes none; rows appear only when a plan is saved on the page)")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    now = datetime.now(timezone.utc)\n    for m, want in (("CRYPTO", "BTCUSDT"), ("STOCK", "AAPL"), ("MT5", "XAUUSD")):\n        try:\n            ch = adapters.choices(db, m)\n            if not ch:\n                print("  " + m + ": 0 assets with a stored daily bar: the page will say NOT USABLE for this market")\n                continue\n            sym = want if want in ch else ch[0]\n            r = page.research(db, m, sym, 30, now)\n            q = r["quality"]\n            bad = [c["label"] + " = " + c["grade"] for c in q["checks"] if c["grade"] != "GOOD"]\n            t = r.get("table") or {}\n            a = t.get("all") or {}\n            print("  " + m + ":", len(ch), "assets listed (the list stops at 400) | read", sym, "from", r["source"], "| grade", q["grade"], "| not GOOD:", "; ".join(bad)[:200] if bad else "none", "| independent 30-day windows:", a.get("n", "no table"), a.get("label", ""))\n        except Exception as e:\n            print("  " + m + ": FAILED", type(e).__name__, str(e)[:160])\n    try:\n        r = page.research(db, "CRYPTO", "BTCUSDT", 30, now)\n        if r["quality"]["grade"] == "NOT USABLE" or not r.get("position"):\n            print("  the card with NOTHING typed: BTCUSDT reads NOT USABLE on this box, so no card is made")\n        else:\n            filled, used, how, why = page.auto_fill(r, {})\n            p, err = (None, why) if why else page.preview(r, filled["amount"], filled["loss_pct"], filled["steps"], filled["wrong_below"], "", how)\n            if p is None:\n                print("  the card with NOTHING typed: no plan:", err)\n            else:\n                print("  the card with NOTHING typed (BTCUSDT, 30 days, data", r["quality"]["grade"] + "; " + page.auto_note(filled, used) + "; worked out here, NOT saved, NOT sent):")\n                for k, v in card.lines(page.card_of(p, symbol="BTCUSDT", market="CRYPTO", hold_days=30, made=now, review_at=now + timedelta(days=30), grade=r["quality"]["grade"])):\n                    print("    " + k + ": " + v)\n    except Exception as e:\n        print("  the card with NOTHING typed: FAILED", type(e).__name__, str(e)[:160])\n    try:\n        from app.services import investplan_watch as w\n        kinds = dict(db.query(IpPlanRevision.kind, func.count(IpPlanRevision.id)).group_by(IpPlanRevision.kind).all())\n        print("  the message when a saved plan turns: the job is in this build, at most every", w.EVERY_S // 60, "minutes | it is NOT run by this block | rows of kind STATE (one per message):", kinds.get("STATE", 0), "| card messages (SEND):", kinds.get("SEND", 0), "| users with a verified bot of their own:", db.query(func.count(TelegramSettings.id)).filter(TelegramSettings.verified.is_(True)).scalar(), "| the switch investment_plan is", "in the list" if "investment_plan" in TELEGRAM_EVENTS else "MISSING")\n    except Exception as e:\n        print("  the message when a saved plan turns: FAILED", type(e).__name__, str(e)[:160])\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/investment", "/crypto-hunter/investment", "/trading-terminal", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-560 | tail -n 34 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "the sweeper's own build has the job: $(docker compose exec -T sweeper python -c 'from app.services import investplan_watch as w, sweeper as s; print("yes, every", w.EVERY_S // 60, "minutes") if "investplan_watch" in open(s.__file__, encoding="utf-8").read() else print("NO")' < /dev/null 2>&1 | tail -n 1 | cut -c1-120)" ; echo "== U34 done ==" ; }
```

Tried on the stand-in box (a real checkout of this branch, a real app on 127.0.0.1:8000 over sqlite, a made-up `docker`
that copies what the Dockerfile copies; Binance's real BTCUSDT days, MADE-UP stock and MetaTrader rows for the stand-in
only), on commit `c871d95` (the code after the review's fixes):
- from 5.322: exit 0, app and sweeper 5.323, and this tail (lines cut at 400 characters here):

```
app 5.323  sweeper 5.323  head c871d95
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, what it reads on this box, the card with nothing typed, the job of the sweeper (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v3 aeec9a309ab1 (ip-v3 = the rules with the default numbers)
  rows: plans 0 | revisions 0 (an update writes none; rows appear only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal OFF | trading_terminal_execution OFF
  CRYPTO: 1 assets listed (the list stops at 400) | read BTCUSDT from binance | grade GOOD | not GOOD: none | independent 30-day windows: 114 JUDGEABLE
  STOCK: 1 assets listed (the list stops at 400) | read AAPL from standin | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 50 EARLY
  MT5: 1 assets listed (the list stops at 400) | read XAUUSD from mt5:52834417 | grade GOOD | not GOOD: Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 51 EARLY
  the card with NOTHING typed (BTCUSDT, 30 days, data GOOD; DEFAULT numbers (the field was empty): amount 1000, loss 5 %, 3 steps, wrong-below price 35588.846; worked out here, NOT saved, NOT sent):
    ENTRY: step 1 at 49,382.95 (101.55) · step 2 at 43,175.603 (101.55) · step 3 at 36,968.256 (101.55) — 304.65 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
    SL: 35,588.846 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap. This price is a DEFAULT from history: the depth that 103 of 114 independent windows of 30 days did not go under (-27.9 % under the starting close, JUDGEABLE); a description of the past, not a promise that the price holds there
    TP: 55,334.356 (+12.1 %) — from this asset's own history: in 57 of 114 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 12.24, with every step filled 91.29; gain to loss with every step filled 1.83 to 1
    DURATION: 30 days — review on 2027-01-31
  the message when a saved plan turns: the job is in this build, at most every 30 minutes | it is NOT run by this block | rows of kind STATE (one per message): 0 | card messages (SEND): 0 | users with a verified bot of their own: 0 | the switch investment_plan is in the list
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 59G free of 252G, 15% used
the sweeper's own build has the job: yes, every 30 minutes
== U34 done ==
Terminated
```

- a second run, from 5.323: exit 0, the same tail.
- from 5.321 (tried on the first commit, `99f0192`; the block's own lines did not change after it): exit 1 after the line "running app 5.321"; nothing pulled, nothing built, nothing started.
- NOT tried, because the stand-in has no Docker: the real build, the real restart, Postgres.

## HIS WORD FOR 5.323, THE MERGE, AND THE S0 BEFORE THE UPDATE (1 Jan 2027; filed 2027-01-01 21:51 UTC)

Word for word: "Merge 254". GitHub's two `test` checks on `11ebf26` ended `success` at 20:57 and 21:00 UTC; pull
request 254 was merged at 21:00:38 UTC as `0bedc92`, and the merged tree equals the tested tree. Block S0 was given.
He answered with "give update command for box." and this paste.

## HIS S0 PASTE (box clock 21:12:33 UTC) — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2027-01-01 21:12:33 UTC
branch claude/quirky-davinci-8wvfxd  head 6a7c01b
app 5.322  sweeper 5.322
-- 1 the containers --
app  Up 4 hours (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 01-01 21:11 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 01-01 21:11 UTC · no 15m candles: AAPL 5h, ANT 5h, AUDUSD 5h, DXY 5h, EURGBP 5h, EURJPY 5h, EURUSD 5h, GBPJPY 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 01-01 21:11 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 266772 bars compared, 266769 identical, MISSING
watcher rows: 20   GREEN 17   newest run 01-01 21:11 UTC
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

Read back: the right branch, head `6a7c01b`, app and sweeper 5.322, six containers Up, the backup of 31 Dec ok with
its off-server copy, Traceback 0 and 0, 105G free. The same three watchers not GREEN as at 14:07 and 16:43 UTC; why
eight symbols have no 15m candles for 5 hours is NOT KNOWN. At 21:13 UTC the branch on GitHub ended at `0bedc92`,
7 commits ahead of the box, and U34 in the merged document equalled the tried block. U34 was handed.

## HIS U34 PASTE — WORD FOR WORD (the lines above "app 5.323" were not pasted), followed by "so all done sir"

```
app 5.323  sweeper 5.323  head 0bedc92
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, what it reads on this box, the card with nothing typed, the job of the sweeper (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v3 aeec9a309ab1 (ip-v3 = the rules with the default numbers)
  rows: plans 0 | revisions 0 (an update writes none; rows appear only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal ON | trading_terminal_execution ON
  CRYPTO: 105 assets listed (the list stops at 400) | read BTCUSDT from binance | grade GOOD | not GOOD: none | independent 30-day windows: 114 JUDGEABLE
  STOCK: 400 assets listed (the list stops at 400) | read AAPL from alpaca | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 65 EARLY
  MT5: 32 assets listed (the list stops at 400) | read AAPL from mt5:52834417 | grade THIN | not GOOD: Stored daily history = THIN; Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 14 LUCK
  the card with NOTHING typed (BTCUSDT, 30 days, data GOOD; DEFAULT numbers (the field was empty): amount 1000, loss 5 %, 3 steps, wrong-below price 35588.846; worked out here, NOT saved, NOT sent):
    ENTRY: step 1 at 49,382.95 (101.55) · step 2 at 43,175.603 (101.55) · step 3 at 36,968.256 (101.55) — 304.65 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
    SL: 35,588.846 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap. This price is a DEFAULT from history: the depth that 103 of 114 independent windows of 30 days did not go under (-27.9 % under the starting close, JUDGEABLE); a description of the past, not a promise that the price holds there
    TP: 55,334.356 (+12.1 %) — from this asset's own history: in 57 of 114 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 12.24, with every step filled 91.29; gain to loss with every step filled 1.83 to 1
    DURATION: 30 days — review on 2027-01-31
  the message when a saved plan turns: the job is in this build, at most every 30 minutes | it is NOT run by this block | rows of kind STATE (one per message): 0 | card messages (SEND): 0 | users with a verified bot of their own: 1 | the switch investment_plan is in the list
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 105G free of 193G, 47% used
the sweeper's own build has the job: yes, every 30 minutes
== U34 done ==
```

Read back: app and sweeper 5.323 at `0bedc92`; tables 2 of 2; rules `ip-v3 aeec9a309ab1`; 0 plans, 0 revisions; the
two Trading Terminal switches ON and ON, unchanged (his own clicks); the card with nothing typed has its four lines and
the same numbers as in the sandbox (SL 35,588.846 "103 of 114 ... did not go under", TP 55,334.356 "57 of 114"); the
job is in the app's build and in the sweeper's own build; 0 rows of kind STATE, 0 card messages, ONE user with a
verified bot; `/investment` 302, `/readyz` 200; 40 of 40 packages; Traceback 0 and 0. Stocks THIN (the last bar is
old), MetaTrader THIN with 14 windows (LUCK). NOT SEEN: the build's own output and the time of the run (not pasted);
a run of the job in the sweeper's log; a saved plan; a card or a state message in his Telegram.

## THE PAGE ON 5.323 IN HIS BROWSER — HIS PASTE, WORD FOR WORD (read 21:52 UTC; filed 2027-01-01 21:53 UTC)

Pasted with no other words, after the update. SILVER from MetaTrader, one month, nothing typed.

```
🧭 Investment Plan — crypto and stocks
rules ip-v3 · aeec9a309ab1
For holding an asset for weeks to months. research support only — not advice, not a recommendation; a description of stored past prices and the arithmetic of your own numbers; this page sends no order: you place every order yourself. No code can know where a price turns; what is shown is where the price stands in its own stored history and how much evidence stands behind each number.

Source
MT5 (IC Markets EU)
Asset
SILVER
Hold for
1 month
Days (read only with "my own number of days": 5 to 730)
7
Show
32 asset(s) of this source have stored daily bars. An asset with none stops at the data check below.
1 · DATA QUALITY — SILVER · MT5 (IC Markets EU)
THIN source mt5:52834417 · read 2027-01-01 21:52 UTC
The grade is the worst single check. THIN is shown on everything below. NOT USABLE stops the page here: nothing is estimated from data that did not pass.
Check	Grade	What was found	Limit
Last closed daily bar	GOOD	closed 23.9 h ago	closed at most 100 h ago
Stored daily history	GOOD	6368 closed daily bars from 2002-09-15 to 2026-12-31; nothing before that is known here	GOOD from 1095 days (3 years); NOT USABLE under 365 days
Missing days	THIN	67 missing (1.04 %), 0 of them in the newest 400 days; weekdays missing between two neighbouring bars, counted when 2 or more are missing in a row (no exchange calendar is held for a broker symbol; one missing weekday is read as a holiday); newest: 2017-04-11	GOOD: none in the newest 400 days and at most 0.5 % overall; NOT USABLE above 5.0 %
Unsound bars	GOOD	none	none
Liquidity (median money a day, newest 30 bars)	NOT MEASURED	NOT MEASURED — a broker's tick volume is not money; this line is neither a pass nor a fail	not applied to a broker CFD
One-day step (an unadjusted split)	GOOD	none	no close-to-close change at or beyond -45 % or +80 %
· the broker's own daily bars; a bar's day is the BROKER's day (New York + 7 hours), not the UTC day
· a CFD price is the broker's quote: spread and the swap for holding overnight are NOT KNOWN here and are not counted
2 · WHERE THE PRICE STANDS THIN
A description of the stored past — not a forecast.
Last daily close (2026-12-31)	42.23
Against the highest stored close (2026-01-28)	-63.8 %
Share of stored daily closes at or below the last close	95 of 100
Against the 200-day average (61.854275)	-31.7 %
Realised volatility a year, from the newest 30 days / the newest year	51.5 % / 65.1 %
6368 stored closed daily bars. Nothing before the first of them is known here.
3 · WHAT HISTORY DID OVER 30 DAYS THIN
Stored bars 2002-09-15 to 2026-12-31. Counted on independent windows of at most 30 calendar days (from a closed bar back to the earliest bar within the holding time): no two share a day, so n is the real amount of evidence.
Windows	n	Evidence	Median	10th .. 90th	Ended higher	Median fall inside	Worst fall inside
All independent windows	310	JUDGEABLE enough to judge	+0.1 %	-8.8 % .. +12.3 %	50 %	-4.6 %	-38.2 %
Windows that began in a state like today	86	EARLY not enough to judge	-0.6 %	-6.7 % .. +8.9 %	49 %	-4.7 %	-32.5 %
Today's state: the close is more than 50 % under the highest stored close, and below the 200-day average.
Windows like today against the other windows: CANNOT SEPARATE difference of the medians -3.3 % .. +2.2 % (95 of 100 resamples; 224 other windows)
Read DIFFERENT with care: about 1 table in 20 reads DIFFERENT by chance alone, and trying many assets and holding times finds exactly those. One DIFFERENT is a note to check, not a finding.
n under 20 is LUCK; 20 to 99 is EARLY; from 100 it can be judged. A fall inside a window is the lowest low after the start against the starting close. a description of this asset's own stored past, not a forecast; the buckets were fixed before looking. every number comes from independent windows only (no two share a day); percentile method: linear interpolation.
4 · YOUR PLAN — your numbers, arithmetic only THIN
A buying plan. The steps are sized so that, if every step fills and the price then reaches your wrong-below price, the loss is the loss you accept. It never uses more than the amount. Units here are units of the instrument as the broker quotes it, NOT lots: the contract size of this symbol is NOT KNOWN here, so the lot size is yours to work out.
Amount (in the asset's quote currency; empty = 1000)
1000
Loss I accept, % of the amount (0.5 to 50; 5 means 5 %, not money; empty = 5)
5
Buying steps (1 to 5; empty = 3)
3
The plan is wrong below (price; empty = from this asset's history)
36.426841
Target price, TP (empty = from this asset's history)
Work out the plan
Prices you may take the wrong-below price from (ESTIMATES from stored bars; none of these is chosen for you, and none is a promise that price holds there; with the box empty the default named under the form is used):
40.129 (-5.0 % against the last close) — lowest stored low of the last 30 days
38.193 (-9.6 % against the last close) — lowest stored low of the last 60 days
31.651 (-25.1 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2025-05-08)
30.803 (-27.1 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2025-02-27)
28.218 (-33.2 % against the last close) — lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from 2025-03-28)
DEFAULT numbers (the field was empty): amount 1000, loss 5 %, 3 steps, wrong-below price 36.426841 — the depth that 279 of 310 independent windows of 30 days did not go under (-13.7 % under the starting close, JUDGEABLE); a description of the past, not a promise that the price holds there. Type your own number in any box and press "Work out the plan" to change it; a box you leave empty keeps its default. These are starting numbers, not advice.
THE CARD
ENTRY step 1 at 42.23 (213.99) · step 2 at 39.618578 (213.99) · step 3 at 37.007157 (213.99) — 641.96 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
SL 36.426841 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap. This price is a DEFAULT from history: the depth that 279 of 310 independent windows of 30 days did not go under (-13.7 % under the starting close, JUDGEABLE); a description of the past, not a promise that the price holds there
TP 44.79599 (+6.1 %) — from this asset's own history: in 155 of 310 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 13.00, with every step filled 86.00; gain to loss with every step filled 1.72 to 1
DURATION 30 days — review on 2027-01-31
a target is a price, not a forecast: the count beside it says in how many windows of the stored history the price rose that far inside the holding time. How often the price first closed under the wrong-below price is not counted here. If the price rises without falling first, only step 1 is bought, so the gain at the target is the smaller figure. Saving sends this card to your own Telegram, if your bot is verified on the Telegram page.
Step	Buy at	Money	Share of the amount	Units	Loss of this step at 36.426841
Step 1 (the last close)	42.23	213.99	21.4 %	5.0671432	−29.41
Step 2	39.618578	213.99	21.4 %	5.4011392	−17.24
Step 3	37.007157	213.99	21.4 %	5.7822722	−3.36
Money used if every step fills: 641.96 · kept in cash: 358.04
Loss if every step fills and the price reaches 36.426841: −50.00 (5.00 % of the amount; you accept 50.00)
Costs for buying and later selling, ASSUMED: NOT KNOWN for this source (the broker's spread and the swap for holding overnight are not counted)
If the worst fall inside any stretch of 30 days of the stored history (-45.2 %, from the close of 2026-01-28 to the low of 2026-02-06) came again from here, the price would be 23.159413 and the steps it reaches would be down −265.60 — 5.3 times the loss you accept. That fall is looked for from every start day, not only in the independent windows counted above, so it can be deeper than the table's worst.
the loss above is at exactly the wrong-below price; the plan counts as wrong only at a daily CLOSE below it, so with every step filled the loss at that close is larger than the figure above, and a gap makes it larger still. Review day: 2027-01-31.
How it is worked out: step 1 at the last close, the others evenly spaced down to 10 % of the way above the wrong-below price; equal money per step; the money is scaled so that Σ units × (step price − wrong-below price) = amount × accepted loss, and never above the amount.
Your note (why this asset, what would change your mind)
Save this plan (append-only)
Saving writes a note of your numbers and of what the stored bars said today, and sends the card to your own Telegram if your bot is verified there. It places no order anywhere.
5 · YOUR SAVED PLANS
No saved plan yet. A saved plan is read again on every visit against the closed daily bars stored since it was made.
```

Read back: rules `ip-v3 aeec9a309ab1`; the card appeared with nothing typed, and the page names all four defaults
(amount 1000, loss 5 %, 3 steps, wrong-below price 36.426841, "279 of 310 independent windows ... did not go under");
TP 44.79599 (+6.1 %, "155 of 310"); 641.96 of 1,000.00 used. The data reads THIN because 67 weekdays are missing
(1.04 %, the newest in 2017), and the page says so on every part. For a broker symbol the units are NOT lots, and
spread and swap are NOT KNOWN: the page says both. No plan is saved. **So the page on 5.323 IS SEEN in his browser.**
NOT KNOWN from a paste of text: whether the four numbers in the boxes are the grey hints or typed numbers; the line
"DEFAULT numbers (the field was empty)" says they were empty.

## HIS FIRST SAVED PLAN — HIS PASTE FROM THE PAGE, WORD FOR WORD (saved 22:32 UTC; filed 2027-01-01 22:55 UTC)

Pasted after pull request 255 was merged, ending with the words "so all done."

```
BTCUSDT
Crypto (Binance spot) · hold 30 days · made 2027-01-01 · review 2027-01-31
OPEN
steps reached 1 of 3
Made on data graded GOOD under rules aeec9a309ab1 · amount 1000.00 · accepted loss 5.0 % · wrong below 35588.846
Steps: 49382.95 (101.55) · 43175.603 (101.55) · 36968.256 (101.55)
THE CARD
ENTRY step 1 at 49,382.95 (101.55) · step 2 at 43,175.603 (101.55) · step 3 at 36,968.256 (101.55) — 304.65 of 1,000.00 if every step fills; step 1 is at the close the plan was sized on
SL 35,588.846 — the plan is wrong at a daily CLOSE under it; loss there with every step filled about 50.00 (5.00 % of the amount), larger on a gap. This price is a DEFAULT from history: the depth that 103 of 114 independent windows of 30 days did not go under (-27.9 % under the starting close, JUDGEABLE); a description of the past, not a promise that the price holds there
TP 55,334.356 (+12.1 %) — from this asset's own history: in 57 of 114 independent windows of 30 days the price rose at least this far (JUDGEABLE); not a forecast. Gain there with step 1 only 12.24, with every step filled 91.29; gain to loss with every step filled 1.83 to 1
DURATION 30 days — review on 2027-01-31
Step 3	36968.256 BTC
No daily bar has closed since the plan was made: nothing to judge yet.
Only bars that closed after the plan was made are read. The bar that was forming at that moment counts by its close alone (its low may have come before the plan); step 1 is taken as bought at the close the plan was sized on.
History of this plan (append-only)
#1	2027-01-01 22:32 UTC	CREATE	the plan as first made	Step 3 36968.256 BTC
#2	2027-01-01 22:32 UTC	SEND	the card, to the owner's own Telegram — NOT sent (skipped: no verified bot of your own, or this message or Telegram is switched off in your settings)	 so all done.
```

Read back: plan BTCUSDT saved 22:32 UTC from the default numbers (OPEN, steps 49382.95 / 43175.603 / 36968.256, SL
35,588.846, TP 55,334.356, review 2027-01-31). Row #2: the card was NOT sent — skipped, so no send was tried. The page
names three possible causes and cannot tell which. "Step 3 36968.256 BTC" is the note he typed. So it was not "all done".

## BLOCK T1 — Linux box, why the card was not sent (READ-ONLY; written, tried and handed 22:45 UTC)

```bash
cd /srv/brotherbot && echo "== T1: why the card of the saved plan was not sent to Telegram (READ-ONLY: it saves nothing, sends nothing, restarts nothing) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; docker compose exec -T app python -c $'from datetime import timezone\nfrom sqlalchemy import func, text\nfrom app.database import SessionLocal\nfrom app.models.platform import NotificationPrefs, TelegramSettings\nfrom app.models.user import User\nfrom investplan.models import IpPlan, IpPlanRevision\ndb = SessionLocal()\ntry:\n    if db.get_bind().dialect.name == "postgresql":\n        db.execute(text("SET TRANSACTION READ ONLY"))\n    def utc(d):\n        return "no time" if d is None else (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).strftime("%m-%d %H:%M UTC")\n    print("-- 1 the newest saved plans (at most 5) and what each row says about Telegram --")\n    plans = db.query(IpPlan).order_by(IpPlan.id.desc()).limit(5).all()\n    if not plans:\n        print("  NO saved plan")\n    for p in plans:\n        print("  plan", p.id, "| user", p.user_id, "|", p.market, p.symbol, "|", p.state, "| made", utc(p.created_at))\n        for r in db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all():\n            j = r.judgement or {}\n            print("    #" + str(r.seq), utc(r.created_at), r.kind, ("| telegram " + str(j.get("telegram")) + (" | why: " + str(j.get("why"))[:140] if j.get("why") else "")) if r.kind in ("SEND", "STATE") else "")\n    print("-- 2 the owner of each plan, and every user with Telegram settings (no token, no chat id, no e-mail is printed) --")\n    owners = {p.user_id for p in plans}\n    rows = {t.user_id: t for t in db.query(TelegramSettings).order_by(TelegramSettings.user_id).limit(20).all()}\n    print("  Telegram settings rows in all:", db.query(func.count(TelegramSettings.id)).scalar(), "(at most 20 are shown)")\n    for uid in sorted(owners | set(rows)):\n        u = db.get(User, uid)\n        t = rows.get(uid) or db.query(TelegramSettings).filter_by(user_id=uid).first()\n        n = db.query(NotificationPrefs).filter_by(user_id=uid).first()\n        if u is None:\n            print("  user", uid, "| NO SUCH USER")\n            continue\n        ev = None if t is None else (t.events or {}).get("investment_plan")\n        if not u.has_access:\n            v = "STOPPED: this account has no access (" + u.account_status + (", banned" if u.is_banned else "") + ")"\n        elif n is not None and not n.telegram_enabled:\n            v = "STOPPED: Telegram is switched OFF in the notification settings of this user"\n        elif t is None:\n            v = "STOPPED: this user has NO Telegram settings: no bot was ever saved under this login"\n        elif not t.bot_token_enc:\n            v = "STOPPED: no bot token is stored for this user"\n        elif not t.verified:\n            v = "STOPPED: a bot is saved but NOT verified: press Send test message on the Telegram page"\n        elif ev is False:\n            v = "STOPPED: the switch of the Investment Plan message is OFF on the Telegram page"\n        else:\n            v = "nothing stops it: a card WOULD BE SENT"\n        print("  user", uid, "(" + u.role + ")", "| owner of a plan above:", "YES" if uid in owners else "no", "| access:", "yes" if u.has_access else "NO",\n              "| Telegram in notification settings:", "no row (= on)" if n is None else ("on" if n.telegram_enabled else "OFF"),\n              "| Telegram settings:", "NONE" if t is None else "saved", "| verified:", "-" if t is None else ("yes" if t.verified else "NO"),\n              "| token stored:", "-" if t is None else ("yes" if t.bot_token_enc else "NO"), "| chat id stored:", "-" if t is None else ("yes" if t.chat_id else "NO"),\n              "| Investment Plan switch:", "-" if t is None else ("not in the list (= on)" if ev is None else ("on" if ev else "OFF")))\n        print("    ->", v)\nfinally:\n    db.rollback()\n    db.close()' < /dev/null 2>&1 | cut -c1-420 | tail -n 60 ; echo "== T1 done =="
```

Tried on the stand-in in eight states (no plan; the verified bot under ANOTHER login; bot not verified; the switch off;
Telegram off in the notification settings; no token; account suspended; nothing stops it): each printed its own verdict,
exit 0, and the database file was the same before and after every run. On a Postgres 16 in the sandbox the same check
ran in three states, and a write inside its read-only transaction was refused (`ReadOnlySqlTransaction`). It prints user
numbers and roles only: no token, no chat id, no e-mail. It hides: lines cut at 420 characters, the last 60 lines, at
most 5 plans and 20 Telegram rows.

## HIS T1 PASTE (box clock 22:47:10 UTC) — WORD FOR WORD, AND HIS WORDS UNDER IT

```
== T1: why the card of the saved plan was not sent to Telegram (READ-ONLY: it saves nothing, sends nothing, restarts nothing) ==
box clock 2027-01-01 22:47:10 UTC
app 5.323
-- 1 the newest saved plans (at most 5) and what each row says about Telegram --
  plan 1 | user 4 | CRYPTO BTCUSDT | OPEN | made 01-01 22:32 UTC
    #1 01-01 22:32 UTC CREATE
    #2 01-01 22:32 UTC SEND | telegram skipped | why: no verified bot of your own, or this message or Telegram is switched off in your settings
-- 2 the owner of each plan, and every user with Telegram settings (no token, no chat id, no e-mail is printed) --
  Telegram settings rows in all: 6 (at most 20 are shown)
  user 1 (superadmin) | owner of a plan above: no | access: NO | Telegram in notification settings: on | Telegram settings: saved | verified: NO | token stored: NO | chat id stored: NO | Investment Plan switch: not in the list (= on)
    -> STOPPED: this account has no access (SUSPENDED)
  user 2 (user) | owner of a plan above: no | access: yes | Telegram in notification settings: on | Telegram settings: saved | verified: NO | token stored: NO | chat id stored: NO | Investment Plan switch: not in the list (= on)
    -> STOPPED: no bot token is stored for this user
  user 3 (user) | owner of a plan above: no | access: yes | Telegram in notification settings: on | Telegram settings: saved | verified: yes | token stored: yes | chat id stored: yes | Investment Plan switch: not in the list (= on)
    -> nothing stops it: a card WOULD BE SENT
  user 4 (superadmin) | owner of a plan above: YES | access: yes | Telegram in notification settings: on | Telegram settings: saved | verified: NO | token stored: NO | chat id stored: NO | Investment Plan switch: not in the list (= on)
    -> STOPPED: no bot token is stored for this user
  user 14 (user) | owner of a plan above: no | access: yes | Telegram in notification settings: on | Telegram settings: saved | verified: NO | token stored: NO | chat id stored: NO | Investment Plan switch: not in the list (= on)
    -> STOPPED: no bot token is stored for this user
  user 115 (user) | owner of a plan above: no | access: yes | Telegram in notification settings: on | Telegram settings: saved | verified: NO | token stored: NO | chat id stored: NO | Investment Plan switch: not in the list (= on)
    -> STOPPED: no bot token is stored for this user
== T1 done ==
```

His words, right after the last line, word for word: "this massage should go when price near plan and that time also this plan valid then send is it . if now send then we will forget is it?"

Read back: the plan belongs to user 4 (superadmin: the login he saved it with). That login has NO bot stored (token NO,
verified NO, chat id NO), so nothing can reach Telegram from it: not the card, not a state message. The ONE verified bot
is user 3's, a standard user. User 1 (superadmin) reads SUSPENDED. Six Telegram rows in all; five hold no token.
His words were read as the order for 5.324: a message when the price comes near a buying step while the plan still
stands. That reading is his to confirm or take back at the merge.

## BLOCK U35 — Linux box, update to 5.324 (written and tried 2027-01-01 23:13 UTC; HANDED 2 Jan 2027 after his S0 paste below, RUN by him)

It was handed only after his word "merge" for 5.324 AND a fresh S0 paste read back (LIVE BEFORE COMMAND). It is U34 with
the versions moved (it starts from 5.323 or 5.324 and refuses any other), two more checks before the build (the job
holds `near_steps`, the judge holds `day_move`), and in place of "the card with nothing typed" one line for each saved
plan as the job reads it now: its state, the ordinary day of its asset, the close from which each later step is NEAR,
and what the job would tell at this moment. It RESTARTS app and sweeper together. It saves no plan and sends no message.

```bash
cd /srv/brotherbot && echo "== U35: update the box to 5.324 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO column is made; NO row is touched; NO file for the Windows box changes; new: the job of the sweeper also tells the OWNER of a saved plan once when the price comes NEAR a buying step, or reaches it, while the plan still stands; THIS BLOCK SAVES NO PLAN AND SENDS NO MESSAGE; after it the sweeper reads the saved plans every 30 minutes, and a user with no verified bot gets the note in the app only) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.323" ] || [ "$v" = "5.324" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.324"' app/version.py && [ -f investplan/card.py ] && [ -f app/services/investplan_watch.py ] && grep -qF 'investplan_watch import maybe_run' app/services/sweeper.py && grep -qF 'near_steps' app/services/investplan_watch.py && grep -qF 'def day_move' investplan/judge.py && grep -qF 'COPY investplan ./investplan' Dockerfile && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Investment Plan: its tables, what it reads on this box, the card with nothing typed, the job of the sweeper (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timedelta, timezone\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("ip_"))\nprint("  tables:", len(names), "of 2 |", " ".join(names) if names else "NONE")\nfrom investplan import adapters, card, judge, page, rules\nfrom app.models.platform import TELEGRAM_EVENTS, TelegramSettings\nfrom investplan.models import IpPlan, IpPlanRevision\nfrom app.services.tt import core\nprint("  rules:", rules.RULES_VERSION, rules.RULES_HASH[:12], "(ip-v4 = the rules with the ordinary day)")\ndb = SessionLocal()\ntry:\n    print("  rows: plans", db.query(func.count(IpPlan.id)).scalar(), "| revisions", db.query(func.count(IpPlanRevision.id)).scalar(), "(an update writes none; rows appear only when a plan is saved on the page)")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    now = datetime.now(timezone.utc)\n    for m, want in (("CRYPTO", "BTCUSDT"), ("STOCK", "AAPL"), ("MT5", "XAUUSD")):\n        try:\n            ch = adapters.choices(db, m)\n            if not ch:\n                print("  " + m + ": 0 assets with a stored daily bar: the page will say NOT USABLE for this market")\n                continue\n            sym = want if want in ch else ch[0]\n            r = page.research(db, m, sym, 30, now)\n            q = r["quality"]\n            bad = [c["label"] + " = " + c["grade"] for c in q["checks"] if c["grade"] != "GOOD"]\n            t = r.get("table") or {}\n            a = t.get("all") or {}\n            print("  " + m + ":", len(ch), "assets listed (the list stops at 400) | read", sym, "from", r["source"], "| grade", q["grade"], "| not GOOD:", "; ".join(bad)[:200] if bad else "none", "| independent 30-day windows:", a.get("n", "no table"), a.get("label", ""))\n        except Exception as e:\n            print("  " + m + ": FAILED", type(e).__name__, str(e)[:160])\n    try:\n        plans = db.query(IpPlan).order_by(IpPlan.id.desc()).limit(5).all()\n        print("  the saved plans as the job reads them now (at most 5; worked out here, NOTHING is sent):", "NO saved plan" if not plans else "")\n        for p in plans:\n            try:\n                first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).first()\n                j = page.judge_plan(db, p, first, now)\n                m = judge.day_move(adapters.load(db, p.market, p.symbol, now).bars, rules.RULES["near_window"], rules.RULES["near_least"])\n                ev = page.near_steps(db, p, first, j, now)\n                at = " | ".join("step " + str(x["n"]) + " at " + format(x["price"], ".8g") + ": NEAR from a daily close at or under " + format(x["price"] * (1 + m), ".8g") for x in first.steps["steps"] if x["n"] > 1) if m is not None else "no ordinary day (too few bars): NEAR is not told"\n                print("    plan", p.id, "| user", p.user_id, "|", p.market, p.symbol, "| reads", j["state"], j.get("stale_words") or "", "| steps reached", j["steps_reached"], "of", j["steps_total"], "| last counted close:", "none yet" if j.get("marked_at") is None else format(j["marked_at"], ".8g") + " on " + str(j.get("marked_day")),\n                      "| ordinary day:", "NOT KNOWN" if m is None else format(m * 100, ".2f") + " %", "|", at or "the plan has one step", "| the job would tell now:", card.near_title(ev) or "nothing near")\n            except Exception as e:\n                print("    plan", p.id, "FAILED", type(e).__name__, str(e)[:160])\n    except Exception as e:\n        print("  the saved plans: FAILED", type(e).__name__, str(e)[:160])\n    try:\n        from app.services import investplan_watch as w\n        kinds = dict(db.query(IpPlanRevision.kind, func.count(IpPlanRevision.id)).group_by(IpPlanRevision.kind).all())\n        print("  the message when a saved plan turns: the job is in this build, at most every", w.EVERY_S // 60, "minutes | it is NOT run by this block | rows of kind STATE (one per message):", kinds.get("STATE", 0), "| of kind NEAR (one per message near a buying step):", kinds.get("NEAR", 0), "| card messages (SEND):", kinds.get("SEND", 0), "| users with a verified bot of their own:", db.query(func.count(TelegramSettings.id)).filter(TelegramSettings.verified.is_(True)).scalar(), "| the switch investment_plan is", "in the list" if "investment_plan" in TELEGRAM_EVENTS else "MISSING")\n    except Exception as e:\n        print("  the message when a saved plan turns: FAILED", type(e).__name__, str(e)[:160])\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/investment", "/crypto-hunter/investment", "/trading-terminal", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-700 | tail -n 34 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "the sweeper's own build has the job: $(docker compose exec -T sweeper python -c 'from app.services import investplan_watch as w, sweeper as s; print("yes, every", w.EVERY_S // 60, "minutes, with the near message" if "near_steps" in open(w.__file__, encoding="utf-8").read() else "minutes, WITHOUT the near message") if "investplan_watch" in open(s.__file__, encoding="utf-8").read() else print("NO")' < /dev/null 2>&1 | tail -n 1 | cut -c1-120)" ; echo "== U35 done ==" ; }
```

Tried on the stand-in box with the final code (`b06e8e3`), 1 Jan 2027, 23:13 UTC, with Binance's real BTCUSDT days in
its database and one plan saved there as the page saves it (the default numbers):
- From 5.323 at `0bedc92`: exit 0. `app 5.324  sweeper 5.324  head b06e8e3`, rules `ip-v4 cede81b31f0b`, and the line
  `plan 1 | user 4 | CRYPTO BTCUSDT | reads OPEN | steps reached 1 of 3 | last counted close: 49382.95 on 2026-12-31 |
  ordinary day: 1.31 % | step 2 at 43175.603: NEAR from a daily close at or under 43739.689 | step 3 at 36968.256: NEAR
  from a daily close at or under 37451.244 | the job would tell now: nothing near`; `the sweeper's own build has the
  job: yes, every 30 minutes, with the near message`; Traceback 0 and 0.
- A second run, after the newest stored bar was moved (MADE UP, in the stand-in only) to close just above step 2:
  exit 0, `Already up to date.`, and `the job would tell now: NEAR STEP 2`.
- From 5.322 at `6a7c01b`: exit 1 after the line `running app 5.322 ...`; nothing pulled, built or started.
NOT tried: a real Docker build, a real restart, Postgres. The block sends nothing, so no message was seen in it.

## HIS WORD FOR 5.324, THE MERGE, AND THE S0 BEFORE THE UPDATE (1 and 2 Jan 2027; filed 2027-01-02 09:31 UTC)

- 1 Jan 2027, 23:32:58 UTC, his whole message: "Merge 256".
- Pull request 256, head `10d872b`: the two GitHub checks named `test` ended `success` at 23:36:39 and 23:40:41 UTC. Marked
  ready and merged at 23:41:09 UTC as `47ba61d` (parents `088c1c6` and `10d872b`). The merged tree equals the tested tree
  (`0a7aa11191ec`); `app/version.py` there reads 5.324.
- Block S0 was handed at once, word for word from `docs/START_HERE.md` section 6. He pasted it the next morning.
- Before U35 was handed it was run once more on the stand-in, 2 Jan 09:12 UTC, from 5.323 at `0bedc92` up to the MERGED
  commit `47ba61d`: exit 0, 58 lines, `app 5.324  sweeper 5.324  head 47ba61d`, rules `ip-v4 cede81b31f0b`, Traceback 0
  and 0. The block names no commit, and the one in this document equals the one that was run. NOT tried: a real Docker
  build, a real restart, Postgres.

## HIS S0 PASTE (box clock 2027-01-02 09:11:19 UTC) — WORD FOR WORD, followed by "Done sir?"

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2027-01-02 09:11:19 UTC
branch claude/quirky-davinci-8wvfxd  head 0bedc92
app 5.323  sweeper 5.323
-- 1 the containers --
app  Up 11 hours (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 11 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 01-02 09:10 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 01-02 09:10 UTC · no 15m candles: AAPL 5h, ANT 5h, AUDUSD 5h, DXY 5h, EURGBP 5h, EURJPY 5h, EURUSD 5h, GBPJPY 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 01-02 09:10 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 266615 bars compared, 266612 identical, MISSING
watcher rows: 20   GREEN 17   newest run 01-02 09:10 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
01-02 02:26 | 52834417 | 310 | 3 | 266615 | 0 | 0 | 3 | 0 | AGREE
01-01 02:19 | 52834417 | 310 | 3 | 266772 | 0 | 0 | 3 | 0 | AGREE
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20270101-2222.dump  bytes 1439223893  ok True  finished 2027-01-01T22:43:54Z  reason
off-server receipt: file brotherbot-20270101-2222.dump  host VMI3230873  at 2027-01-01T23:20:24Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 105G free of 193G, 46% used
== S0 done == Done sir?
```

Read back to him: branch right, head `0bedc92`, app and sweeper 5.323, six containers Up (app and sweeper 11 hours:
since U34); the same three watchers as on 1 Jan are not GREEN (`shared_signal_ids` AMBER; `candle_freshness` RED, eight
symbols named before the line is cut at 300 characters, cause NOT KNOWN; `mt5_outside_witness` RED, 3 of 310); the
backup of 1 Jan ok with an off-server receipt of the same sha256; Traceback 0 and 0; 105G free. His question "Done sir?"
was answered "Not done yet": the box still ran 5.323. Block U35 was handed between this paste and the next.

## HIS U35 PASTE — WORD FOR WORD (the lines above "app 5.324" were not pasted), followed by "if done then good job."

His message arrived 2 Jan 2027 09:29:57 UTC. The block's own clock line, the line `running app ...`, the pull and the
build output were NOT pasted (he was asked for the part from `app 5.324` down), so the minute of the restart is NOT
KNOWN from the paste.

```
app 5.324  sweeper 5.324  head 47ba61d
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 2 days (healthy)
redis  Up 2 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Investment Plan: its tables, what it reads on this box, the card with nothing typed, the job of the sweeper (READ-ONLY) --
  tables: 2 of 2 | ip_plan_revisions ip_plans
  rules: ip-v4 cede81b31f0b (ip-v4 = the rules with the ordinary day)
  rows: plans 1 | revisions 2 (an update writes none; rows appear only when a plan is saved on the page)
  Trading Terminal switches, not changed by an update: trading_terminal ON | trading_terminal_execution ON
  CRYPTO: 105 assets listed (the list stops at 400) | read BTCUSDT from binance | grade GOOD | not GOOD: none | independent 30-day windows: 114 JUDGEABLE
  STOCK: 400 assets listed (the list stops at 400) | read AAPL from alpaca | grade THIN | not GOOD: Last closed daily bar = THIN | independent 30-day windows: 65 EARLY
  MT5: 32 assets listed (the list stops at 400) | read AAPL from mt5:52834417 | grade THIN | not GOOD: Stored daily history = THIN; Liquidity (median money a day, newest 30 bars) = NOT MEASURED | independent 30-day windows: 14 LUCK
  the saved plans as the job reads them now (at most 5; worked out here, NOTHING is sent):
    plan 1 | user 4 | CRYPTO BTCUSDT | reads OPEN  | steps reached 1 of 3 | last counted close: 47381.01 on 2027-01-01 | ordinary day: 1.33 % | step 2 at 43175.603: NEAR from a daily close at or under 43751.854 | step 3 at 36968.256: NEAR from a daily close at or under 37461.66 | the job would tell now: nothing near
  the message when a saved plan turns: the job is in this build, at most every 30 minutes | it is NOT run by this block | rows of kind STATE (one per message): 0 | of kind NEAR (one per message near a buying step): 0 | card messages (SEND): 1 | users with a verified bot of their own: 1 | the switch investment_plan is in the list
  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready): /investment 302 | /crypto-hunter/investment 302 | /trading-terminal 302 | /readyz 200
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 104G free of 193G, 47% used
the sweeper's own build has the job: yes, every 30 minutes, with the near message
== U35 done == if done then good job.
```

Read back:
- app and sweeper 5.324 at `47ba61d`, both Up 4 minutes, the other four containers untouched; tables 2 of 2; rules
  `ip-v4 cede81b31f0b`; 40 of 40 packages equal; Traceback 0 and 0; the sweeper's own build has the job with the near
  message. Every line is as the hand-over said it would be.
- The two Trading Terminal switches read ON and ON, as in his U33 and U34 pastes: not changed by the update.
- `plans 1 | revisions 2`: his plan of 1 Jan, its first revision and the row of the card that was skipped. `card
  messages (SEND): 1` counts that row; it is NOT a message that was sent.
- His plan as the job reads it: OPEN, steps reached 1 of 3, last counted close 47381.01 on 2027-01-01, ordinary day
  1.33 %, NEAR STEP 2 from a daily close at or under 43751.854, NEAR STEP 3 from 37461.66, "nothing near". Worked out
  by the block; nothing was sent.
- `users with a verified bot of their own: 1`: the same count as in block T1, where it was user 3 and not the plan's
  owner. Whose it is today is not printed by U35: NOT KNOWN from this paste.
- NOT SEEN: a run of the job in the sweeper's log; a row of kind NEAR or STATE (0 and 0); a message in his Telegram.

## HIS WORD OF 2 JAN 2027, 10:50 UTC: THE TWO SATURDAY TESTS AND THE TWO LIBRARIES (filed 2027-01-02 11:00 UTC)

Before it, at 10:13 UTC, he wrote "Merge 257 and i have another problem ..." (word for word in
`docs/HANDOFF_2027-01-02_WINDOW.md`, section 1.1). Pull request 257 was merged at 10:31:21 UTC as `c60e6d6`, with both
checks RED on exactly the two Saturday tests (4233 passed, 2 failed, 50 skipped); he had been told so before his word.
Then, word for word:

```
fix the two Saturday tests sir maybe this for weekend gap and yearly market close and installing the missing dependencies in the test environment:

* NumPy: 45 tests.
* TA-Lib: 5 tests. so will you do this or new windoe sir
```

Answered: done in this window. Read as an order by name for the tests and the checks, not for the weekend rule itself.
What was done and what was found: `docs/CHANGELOG.md`, in the entry of 5.324 ("Tests and checks only"). Two of his
guesses, answered from runs: the yearly market close is not the cause; and the 50 do not split into 45 for numpy and
5 for TA-Lib — all 50 need TA-Lib, 45 of them stop one line earlier at numpy, which TA-Lib needs.

## HIS LOGIN GETS A TELEGRAM BOT FROM INSIDE: BLOCKS T2 AND T3, HIS PASTES, HIS TEST MESSAGE (2 Jan 2027; filed 2027-01-02 13:04 UTC)

Before it, at 11:55:45 UTC, pull request 258 (the tests and checks above) was merged on his word "Merge aannd give
update command sir. thanks for fix error" as `5241eab`, all four checks green. No update block was handed: nothing the
running services load had changed, and the box ran 5.324.

Then he pasted the page `/telegram` of his login ("Stored now: no token stored · no chat ID") and wrote, word for word:
"i forget id and token so give me command if need to save again sir. if not use old system can take from inside."
Read as his order to take the connection the server already holds (his word of 23 Dec 2026 for the RED alerts: "you
can take telegram env and can read automatic"). No token and no chat id was asked for, typed or printed.

### Block T2 — Linux box, READ-ONLY (tried on the stand-in in eight states: no row changed, no secret printed)

```bash
cd /srv/brotherbot && echo "== T2: what Telegram connection the system holds inside (READ-ONLY: it saves nothing, sends nothing, restarts nothing; no token, no chat id and no e-mail is printed) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; docker compose exec -T app python -c $'import re\nfrom sqlalchemy import text\nfrom app.config import get_settings\nfrom app.database import SessionLocal\nfrom app.models.platform import TelegramSettings\nfrom app.models.user import User\nfrom app.security import decrypt_secret\nfrom app.services.notify import clean_token, token_problem\nfrom app.services.watcher_alerts import operator_channel\nfrom investplan.models import IpPlan\ndb = SessionLocal()\ntry:\n    if db.get_bind().dialect.name == "postgresql":\n        db.execute(text("SET TRANSACTION READ ONLY"))\n    cfg = get_settings()\n    def has(v):\n        return "set" if (v or "").strip() else "EMPTY"\n    def kind(chat):\n        return "a group or a channel" if chat.startswith("-") else ("a public name" if chat.startswith("@") else "one person\'s chat")\n    print("-- 1 what the server itself holds (names only: no token and no chat id is printed) --")\n    print("  BB_ALERT_TELEGRAM_BOT_TOKEN:", has(cfg.alert_telegram_bot_token), "| BB_ALERT_TELEGRAM_CHAT_ID:", has(cfg.alert_telegram_chat_id),\n          "| BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN:", has(cfg.stockhunter_telegram_bot_token), "| BB_STOCKHUNTER_TELEGRAM_CHAT_ID:", has(cfg.stockhunter_telegram_chat_id),\n          "| taking Stock Hunter\'s pair when the first is empty:", "on" if cfg.alert_telegram_inherit else "OFF")\n    ch = operator_channel()\n    good = False\n    if ch is None:\n        print("  the server\'s channel: NONE (no complete pair of token and chat id)")\n    else:\n        tok, chat = clean_token(ch.token), "".join(ch.chat.split())\n        t_ok = token_problem(tok) is None\n        c_ok = bool(re.match(r"^(-?\\d{3,20}|@[A-Za-z0-9_]{4,64})$", chat))\n        good = t_ok and c_ok\n        print("  the server\'s channel:", ch.source, "| the token has the shape of a bot token:", "yes" if t_ok else "NO",\n              "| the chat id has the shape the page accepts:", "yes" if c_ok else "NO", "| that chat is:", kind(chat) if c_ok else "NOT KNOWN")\n    print("-- 2 the logins: every admin, every owner of a saved plan, every login with a stored token (at most 20; no e-mail is printed) --")\n    owners = {r[0] for r in db.query(IpPlan.user_id).distinct().all()}\n    stored = {t.user_id: t for t in db.query(TelegramSettings).all()}\n    ids = sorted({u.id for u in db.query(User).filter(User.role.in_(["admin", "superadmin"])).all()} | owners | {i for i, t in stored.items() if t.bot_token_enc})[:20]\n    can = []\n    for uid in ids:\n        u, t = db.get(User, uid), stored.get(uid)\n        if u is None:\n            print("  user", uid, "| NO SUCH USER")\n            continue\n        same_bot = same_chat = "-"\n        if t is not None and t.bot_token_enc:\n            try:\n                mine = decrypt_secret(t.bot_token_enc)\n                same_bot = "-" if ch is None else ("yes" if mine == clean_token(ch.token) else "no")\n            except Exception:\n                same_bot = "the stored token CANNOT BE READ"\n            same_chat = "-" if ch is None else ("yes" if "".join((t.chat_id or "").split()) == "".join(ch.chat.split()) else "no")\n        empty = t is None or not t.bot_token_enc\n        if empty and u.has_access and uid in owners:\n            can.append(uid)\n        print("  user", uid, "(" + u.role + ")", "| access:", "yes" if u.has_access else "NO", "| owner of a saved plan:", "YES" if uid in owners else "no",\n              "| token stored:", "NO" if empty else "yes", "| chat id stored:", "yes" if (t is not None and t.chat_id) else "NO",\n              "| verified:", "yes" if (t is not None and t.verified) else "NO", "| same bot as the server\'s channel:", same_bot, "| same chat:", same_chat)\n    print("-- 3 what a second block could do (this one does nothing) --")\n    if not good:\n        print("  NOTHING to take from inside: the server holds no usable channel. Then the token comes from @BotFather and the chat id from @userinfobot, typed on /telegram.")\n    elif not can:\n        print("  the server has a usable channel, but no owner of a saved plan is without a token: nothing to copy")\n    else:\n        print("  the server\'s channel can be stored under user", ", ".join(str(i) for i in can), "(encrypted, NOT verified); after that Send test message on /telegram decides")\nfinally:\n    db.rollback()\n    db.close()' < /dev/null 2>&1 | cut -c1-420 | tail -n 40 ; echo "== T2 done =="
```

### His T2 paste, word for word

```
== T2: what Telegram connection the system holds inside (READ-ONLY: it saves nothing, sends nothing, restarts nothing; no token, no chat id and no e-mail is printed) ==
box clock 2027-01-02 12:40:47 UTC
app 5.324
-- 1 what the server itself holds (names only: no token and no chat id is printed) --
  BB_ALERT_TELEGRAM_BOT_TOKEN: EMPTY | BB_ALERT_TELEGRAM_CHAT_ID: EMPTY | BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN: set | BB_STOCKHUNTER_TELEGRAM_CHAT_ID: set | taking Stock Hunter's pair when the first is empty: on
  the server's channel: BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter) | the token has the shape of a bot token: yes | the chat id has the shape the page accepts: yes | that chat is: one person's chat
-- 2 the logins: every admin, every owner of a saved plan, every login with a stored token (at most 20; no e-mail is printed) --
  user 1 (superadmin) | access: NO | owner of a saved plan: no | token stored: NO | chat id stored: NO | verified: NO | same bot as the server's channel: - | same chat: -
  user 3 (user) | access: yes | owner of a saved plan: no | token stored: yes | chat id stored: yes | verified: yes | same bot as the server's channel: no | same chat: no
  user 4 (superadmin) | access: yes | owner of a saved plan: YES | token stored: NO | chat id stored: NO | verified: NO | same bot as the server's channel: - | same chat: -
-- 3 what a second block could do (this one does nothing) --
  the server's channel can be stored under user 4 (encrypted, NOT verified); after that Send test message on /telegram decides
== T2 done ==
```

Read back: the server holds ONE usable pair, Stock Hunter's, and that chat is one person's chat. User 4 (his login,
the owner of plan 1) has a settings row with nothing in it. User 3 has a bot of its own: another bot, another chat.

### Block T3 — Linux box, WRITES one settings row of user 4 and one audit row (tried on the stand-in in twelve states)

It refuses, changing nothing, when: the server holds no complete pair · a shape is wrong · user 4 is missing, not an
admin, without access or owns no saved plan · a token or a chat id is ALREADY stored (a second run is refused). It
stores the token encrypted and leaves `verified` false: only Telegram's answer to Send test message sets it.

```bash
cd /srv/brotherbot && echo "== T3: store the Telegram channel the server already holds under login 4 (WRITES one settings row of user 4 and one audit row; sends nothing, restarts nothing, replaces no stored connection; no token, no chat id and no e-mail is printed) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; docker compose exec -T app python -c $'import re\nfrom app.database import SessionLocal\nfrom app.models.platform import TelegramSettings\nfrom app.models.user import AuditLog, User\nfrom app.security import decrypt_secret, encrypt_secret\nfrom app.services.audit import audit\nfrom app.services.notify import clean_token, token_problem\nfrom app.services.watcher_alerts import operator_channel\nfrom investplan.models import IpPlan\nLOGIN = 4\ndb = SessionLocal()\ntry:\n    ch = operator_channel()\n    u = db.get(User, LOGIN)\n    t = db.query(TelegramSettings).filter_by(user_id=LOGIN).first()\n    tok = "" if ch is None else clean_token(ch.token)\n    chat = "" if ch is None else "".join(ch.chat.split())\n    why = None\n    if ch is None:\n        why = "the server holds no complete pair of token and chat id"\n    elif token_problem(tok) is not None or not re.match(r"^(-?\\d{3,20}|@[A-Za-z0-9_]{4,64})$", chat):\n        why = "the server\'s token or chat id does not have the shape the page accepts"\n    elif u is None:\n        why = "there is no user " + str(LOGIN)\n    elif u.role not in ("admin", "superadmin") or not u.has_access:\n        why = "user " + str(LOGIN) + " is not an admin with access (role " + u.role + ")"\n    elif db.query(IpPlan).filter(IpPlan.user_id == LOGIN).count() == 0:\n        why = "user " + str(LOGIN) + " owns no saved plan: this is not the login that was seen"\n    elif t is not None and (t.bot_token_enc or t.chat_id):\n        why = "a token or a chat id is ALREADY stored under user " + str(LOGIN) + ": a stored connection is never replaced by this block"\n    if why:\n        print("  REFUSED, nothing is changed:", why)\n    else:\n        made = t is None\n        if made:\n            t = TelegramSettings(user_id=LOGIN)\n            db.add(t)\n        t.bot_token_enc = encrypt_secret(tok)\n        t.chat_id = chat\n        t.verified = False\n        u.telegram_connected = False\n        audit(db, "setting_change", "telegram settings: the channel the server holds (" + ch.source + ") was stored under this login by box block T3, on the owner\'s word of 2 Jan 2027; not verified",\n              user_id=LOGIN, actor="box:T3", commit=False)\n        db.commit()\n        print("  STORED under user", LOGIN, "| the settings row was", "made new" if made else "there and is filled", "| source:", ch.source)\n    db.expire_all()\n    t = db.query(TelegramSettings).filter_by(user_id=LOGIN).first()\n    back = "-"\n    if t is not None and t.bot_token_enc:\n        try:\n            back = "yes" if decrypt_secret(t.bot_token_enc) == tok and tok else "NO"\n        except Exception:\n            back = "CANNOT BE READ"\n    a = db.query(AuditLog).filter(AuditLog.user_id == LOGIN, AuditLog.action == "setting_change").order_by(AuditLog.id.desc()).first()\n    print("  read back: user", LOGIN, "| token stored:", "yes" if (t is not None and t.bot_token_enc) else "NO", "| it reads back as the server\'s token:", back,\n          "| chat id stored:", "yes" if (t is not None and t.chat_id) else "NO", "| it is the server\'s chat:", "-" if (t is None or not t.chat_id or not chat) else ("yes" if t.chat_id == chat else "NO"),\n          "| verified:", "-" if t is None else ("yes" if t.verified else "NO (Send test message on /telegram decides)"))\n    print("  newest audit row of this login for a setting:", "NONE" if a is None else ("#" + str(a.id) + " by " + str(a.actor) + ": " + (a.detail or "")[:150]))\nfinally:\n    db.rollback()\n    db.close()' < /dev/null 2>&1 | cut -c1-420 | tail -n 20 ; echo "== T3 done =="
```

### His T3 paste, word for word

```
== T3: store the Telegram channel the server already holds under login 4 (WRITES one settings row of user 4 and one audit row; sends nothing, restarts nothing, replaces no stored connection; no token, no chat id and no e-mail is printed) ==
box clock 2027-01-02 12:46:13 UTC
app 5.324
  STORED under user 4 | the settings row was there and is filled | source: BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter)
  read back: user 4 | token stored: yes | it reads back as the server's token: yes | chat id stored: yes | it is the server's chat: yes | verified: NO (Send test message on /telegram decides)
  newest audit row of this login for a setting: #628 by box:T3: telegram settings: the channel the server holds (BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter)) was stored under this login by box block T
== T3 done ==
```

### After it

He pressed Send test message on `/telegram` and pasted what arrived, word for word: "✅ SignalMesh connected. This is
the test message you asked for — nothing else to do". That is the text of `TG_TEST_TEXT` (`app/routers/accounts.py`).
- SEEN: the server's channel stored under user 4 (audit row #628, actor `box:T3`); the test message in his Telegram
  (his paste). The messages of a plan will arrive in the same chat as Stock Hunter's.
- From the code, NOT SEEN on the box: the row now reads `verified` (the page sets it from Telegram's answer); the RED
  alerts (5.294) now go through the bot under this admin login instead of the server's channel: the same bot, the
  same chat, and an episode already told is not told again (`_told_ids` is per episode).
- NOT SEEN: a message of a plan in his Telegram; a run of the job in the sweeper's log; a row of kind NEAR or STATE.
- The card of plan 1 that was skipped on 1 Jan is not sent again by itself ("skipped" ends it, `docs/INVESTMENT_PLAN.md`
  section 9); the button on the saved plan sends it.
