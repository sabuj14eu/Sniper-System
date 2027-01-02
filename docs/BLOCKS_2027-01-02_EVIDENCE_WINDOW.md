# BLOCKS — the evidence window (2 Jan 2027): his S0 paste read back, block U36 and his paste of it, block U37

One file per window. Nothing here is deleted. A block is handed once, after the live state it depends on was read
(CLAUDE.md, LIVE BEFORE COMMAND). What a block HIDES and what its stand-in could NOT test is written under it.

## HIS S0 PASTE OF 2 JAN 2027 (box clock 15:52:24 UTC), READ BACK

Block S0 is section 6 of `docs/START_HERE.md`, word for word. His paste is in the conversation; these are the values
read from it, not the paste itself.

- Linux box `vmi3221804`, `/srv/brotherbot`, branch `claude/quirky-davinci-8wvfxd`, head `47ba61d`. app 5.324 and
  sweeper 5.324. Six containers Up: app and sweeper 7 hours, the other four 3 days.
- Watchers: 20 rows, 17 GREEN. RED `candle_freshness`, RED `mt5_outside_witness`, AMBER `shared_signal_ids`.
- Backup `brotherbot-20270101-2222.dump` ok; off-server receipt True and True. Traceback 0 and 0. Disk 104G free of 193G.
- Compare: three rows, each 310 series, differ 3, missing 0, clock AGREE.

Read from the code beside the paste, 2 Jan 2027:
- `candle_freshness` printed "AAPL 5h, ANT 5h, AUDUSD 5h, DXY 5h, EURGBP 5h, EURJPY 5h, EURUSD 5h, GBPJPY 5h", the same
  "5h" as in his paste of 09:11 UTC. By `engineering.check_candle_freshness` the age is CAPPED (`CANDLE_DEAD_MIN + 60`)
  and the list is the first eight names in alphabetical order. So "eight symbols, 5 h" is a cut list with a capped
  age: how many symbols and how old is NOT SEEN. That 1 January was a holiday is a guess, not a finding.
- `shared_signal_ids`: the example id carries today's date, a Saturday. Which symbol: NOT SEEN (the line is cut).
- `mt5_outside_witness`: 266615 bars compared, 266612 identical. Which three: NOT SEEN (the line is cut).

His words under the paste: "you can merge and give update command. you think what way better sir. thanks". Read as:
the choice among the four ways of `docs/HANDOFF_2027-01-02_WINDOW.md` section 1.3 is the window's, and the build may
be merged once its tests pass. The way taken: ONE READING, display only, with a test record (5.325).

## BLOCK U36 — Linux box, update to 5.325 (written and tried 2027-01-02 16:18 UTC)

It starts from 5.324 or 5.325 and refuses any other version and any other branch. It RESTARTS app and sweeper
together. ONE new table (`asset_readings`) is made by the app at its start. Part 2 is read-only: it prints the new
table, the reading of each asset as it stands, and how many calls of the macro engine were judged by the dollar
call's scorer before 5.325 with what each would read by the engine's own rule. It changes none of them.

```bash
cd /srv/brotherbot && echo "== U36: update the box to 5.325 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; ONE NEW table, asset_readings, is made by the app at its start; NO column is added; NO existing row is changed or deleted; NO file for the Windows box changes; new: /evidence-board shows ten boxes and one reading per asset, and the sweeper writes that reading down once per closed daily bar to test it; the dollar call and the macro engine each score their own calls; THIS BLOCK SENDS NO MESSAGE AND NO ORDER, and the reading is read by no plan, gate or order) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.324" ] || [ "$v" = "5.325" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.325"' app/version.py && [ -f app/services/asset_reading.py ] && [ -f app/templates/dash/_asset_reading.html ] && grep -qF 'asset_reading import maybe_run' app/services/sweeper.py && grep -qF 'class AssetReading' app/models/trading.py && grep -qF 'MacroPrediction.rule == PREDICTION_RULE' app/services/macro_scorecard.py && grep -qF 'def rescore_misjudged' app/services/macro_engine.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the new table, the reading as it stands now, the engine calls the wrong scorer judged (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timezone\nfrom sqlalchemy import func, inspect, text\nfrom app.database import SessionLocal, engine\nnow = datetime.now(timezone.utc)\nprint("  table asset_readings:", "THERE" if "asset_readings" in inspect(engine).get_table_names() else "MISSING")\nfrom app.models.trading import AssetReading, MacroPrediction\nfrom app.services import asset_reading as ar, macro_engine as me, macro_engine_snapshot as mes, snapshots as S\nfrom app.services.tt import core\ndb = SessionLocal()\ntry:\n    try:\n        db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))\n        db.commit()\n        print("  this part is READ-ONLY and the database itself refuses a write from it")\n    except Exception:\n        db.rollback()\n        print("  this part is READ-ONLY by what it calls; the database was NOT told to refuse a write")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    try:\n        n = db.query(func.count(AssetReading.id)).scalar()\n        late = db.query(func.count(AssetReading.id)).filter(AssetReading.late.is_(True)).scalar()\n        print("  rows the sweeper has written so far:", n, "| of them LATE, counted nowhere:", late, "| scored:", db.query(func.count(AssetReading.id)).filter(AssetReading.h1_outcome.isnot(None)).scalar())\n    except Exception as e:\n        db.rollback()\n        print("  rows of asset_readings: FAILED", type(e).__name__, str(e)[:160])\n    try:\n        snap = mes.ENGINE.cached(db, max_age_s=10 ** 9)\n        eng = S.page_context(snap, mes.ENGINE.status(), mes.ENGINE_TTL_S)\n        print("  macro engine snapshot:", ("age " + str(eng.get("snap_age_s")) + " s") if eng.get("snap_ready") else "NONE STORED (every macro witness reads UNKNOWN)")\n        r = ar.readings(db, now, engine=eng, with_record=False)\n        bx = ar.boxes(db, r)\n        print("  boxes 7 to 10 (" + str(len(bx)) + "):", " | ".join(b["label"] + ": " + b["word"] for b in bx))\n        print("  the reading of each asset now (" + str(len(r["rows"])) + " rows; worked out here, NOTHING is written or sent):")\n        for x in r["rows"]:\n            print("    " + x["asset"].ljust(7), ("score " + x["score_text"]).ljust(14), x["word"].ljust(26), "| macro:", x["macro"]["word"], "| price:", x["price"]["word"])\n        print("  context that could not be read:", " ; ".join(r["faults"])[:300] if r["faults"] else "none")\n    except Exception as e:\n        db.rollback()\n        print("  the reading: FAILED", type(e).__name__, str(e)[:200])\n    try:\n        total = db.query(func.count(MacroPrediction.id)).filter(MacroPrediction.rule.like("macro-engine-v1:%")).scalar()\n        pend = db.query(func.count(MacroPrediction.id)).filter(MacroPrediction.rule.like("macro-engine-v1:%"), MacroPrediction.outcome == "PENDING").scalar()\n        dry = me.rescore_misjudged(db)\n        by = {}\n        for c in dry["changes"]:\n            k = c["rule"].split(":")[1] + " " + str(c["was"]) + " -> " + str(c["now"])\n            by[k] = by.get(k, 0) + 1\n        print("  macro engine calls stored:", total, "| still PENDING:", pend, "| judged before 5.325 by the scorer of the DOLLAR call:", dry["rows"], "| of them would read another word by the rule of the engine itself:", dry["changed"], "| written by this block:", "NOTHING" if not dry["applied"] else "ROWS WERE WRITTEN")\n        for k in sorted(by):\n            print("    " + k + ": " + str(by[k]))\n    except Exception as e:\n        db.rollback()\n        print("  the count of misjudged engine calls: FAILED", type(e).__name__, str(e)[:200])\nfinally:\n    db.rollback()\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/evidence-board", "/macro", "/api/v1/evidence/board", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login or a key (302 or 303 = sent to the login page; 401 or 403 = a key is asked; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-400 | tail -n 40 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "the sweeper's own build has the record: $(docker compose exec -T sweeper python -c 'from app.services import asset_reading as a, sweeper as s; print("yes, at most every", a.EVERY_S // 60, "minutes") if "asset_reading import maybe_run" in open(s.__file__, encoding="utf-8").read() else print("NO")' < /dev/null 2>&1 | tail -n 1 | cut -c1-120)" ; echo "== U36 done ==" ; }
```

**Correct output:** `running app 5.324  sweeper 5.324`, then after about five minutes `app 5.325  sweeper 5.325`,
`table asset_readings: THERE`, `boxes 7 to 10 (4)`, `11 rows`, `/evidence-board 302` or `303`, `/readyz 200`,
`written by this block: NOTHING`, `Traceback lines since the restart: app 0  sweeper 0`, `== U36 done ==`.
If it stops after the line `running app ...`, nothing was pulled, built or started: paste what it printed.

**Expected, written before the run on the box (2 Jan 16:19 UTC):** rows the sweeper has written: between 0 and 11,
every one of them LATE (the newest daily bars closed many hours before a Saturday afternoon), scored 0. The count of
engine calls judged by the other scorer: NOT KNOWN; if the macro page was opened while calls came due, more than 0.

Tried on the stand-in box (a real checkout at `/srv/brotherbot`, the app over sqlite, a made-up `docker` and a
made-up `sleep`), 2 Jan 2027, 16:17 to 16:19 UTC. Its database held MADE-UP daily bars for GOLD, DXY and BTC, and
four engine calls made ten days before and judged by the 5.324 code as `/macro` judges them on the box:
`USD | call UP | MISS | DXY moved +2.08% over the horizon` and `GOLD | call UP | HIT | DXY moved -96.47% over the
horizon` (the scorecard's scorer took 4, the engine's 0).
- From 5.324 at `33b9d3d`: exit 0. `app 5.325  sweeper 5.325`, `table asset_readings: THERE`, `rows the sweeper has
  written so far: 3 | of them LATE, counted nowhere: 3 | scored: 0`, `boxes 7 to 10 (4): Positioning (COT): UNKNOWN |
  Market pressure: UNKNOWN | Price structure (daily): MEASURED | What has been tested: UNPROVEN`, `USD score -1
  BEARISH · price only`, `GOLD score +1 BULLISH · price only`, `BTC score +1`, the other eight UNKNOWN,
  `macro engine calls stored: 4 | still PENDING: 0 | judged before 5.325 by the scorer of the DOLLAR call: 4 | of
  them would read another word by the rule of the engine itself: 1 | written by this block: NOTHING` with
  `USD MISS -> HIT: 1` and `GOLD HIT -> HIT: 1` (right by luck: gold did rise), `/evidence-board 302 | /macro 302 |
  /api/v1/evidence/board 401 | /readyz 200`, `40 of 40 equal`, Traceback 0 and 0.
  Expected before the run and met: 3 rows, 3 late, 0 scored; 4 boxes; 11 rows; 4 misjudged. Expected and NOT met:
  "1 would read another word" (2 were expected: it was forgotten that the made-up gold rose), and the engine
  snapshot (NONE STORED was expected; the stand-in's sweep had made one).
- Part 2 alone, run once more with every table of the database hashed before and after: 140 tables, changed NONE.
  The engine snapshot's age read 60 s on that run: it is read from the stored row, not computed again.
- A second run from 5.325: exit 0, `Already up to date.`, still 3 rows (a bar is never written twice).
- Before the release was on the remote: exit 1 after `Already up to date.` (the version check); nothing built.
- From 5.323 at `0bedc92`: exit 1 after the line `running app 5.323 ...`; nothing pulled, built or started.
- On another branch: exit 1 after the date line.

**NOT tried:** a real Docker build, a real restart, Postgres (so the line "the database itself refuses a write" was
never seen: on sqlite part 2 printed "the database was NOT told to refuse a write"), the 240 seconds of waiting,
real daily bars, a real engine snapshot, the page in a browser.

**What the block HIDES:** part 2 prints at most 40 lines of 400 characters; a longer line is cut. Errors of
`docker compose ps` are cut at 120 characters. The engine-call lines are grouped (asset, old word, new word) and the
single rows are not listed. The Traceback count covers the last 6 minutes of the two logs only. A sweeper pass that
has not run yet inside the wait shows as 0 rows; that is not a fault.

## HIS U36 PASTE OF 2 JAN 2027 (after 16:57 UTC), READ BACK — 5.325 IS ON THE BOX

His paste is in the conversation; these are the values read from it. The lines before `app 5.325` (the build) were
not in it: NOT SEEN.

- `app 5.325  sweeper 5.325`, head `d4a5651`. Six containers Up, app healthy. `table asset_readings: THERE`.
  "this part is READ-ONLY and the database itself refuses a write from it" (Postgres; the stand-in could not show it).
- Trading Terminal switches: ON | ON. His clicks; an update does not change them.
- Rows written 11, LATE 11, scored 0. Engine snapshot age 122 s. Boxes: Positioning DATA | Market pressure ELEVATED |
  Price structure MEASURED | What has been tested UNPROVEN.
- The readings: USD +1 (price only; macro BALANCED), EURUSD -1, GBPUSD -1, USDJPY +1, GOLD 0 NO LEAN, SILVER -2 (both
  witnesses: HEADWIND and DOWN), OIL -1, US100 +1, US500 0, BTC -1, ETH +1. All 11 assets have daily bars. Faults: none.
- **Macro engine calls: stored 28, PENDING 4, judged by the dollar call's scorer 24, would read another word 6.**
  GOLD HIT to FLAT 1, HIT to HIT 2, HIT to MISS 2, UNSCORABLE 1; SILVER MISS to HIT 2, MISS to MISS 2, UNSCORABLE 2;
  US100 HIT to HIT 2, UNSCORABLE 4; USD MISS to HIT 1, UNSCORABLE 5. By the engine's own rule: 7 hits, 4 misses of 11
  scorable — under 20, luck. Written by the block: NOTHING. The 24 rows on the box still carry the old words.
- Routes 302 | 302 | 401 | 200. Packages 40 of 40. Traceback 0 and 0. Disk 104G free.
- Expected before the run and met: 0 to 11 rows, all LATE, scored 0. The count of misjudged calls was NOT KNOWN: 24.

His words under it: "So all evidence can not combine take decision and trade signalmash sir?", then his text on a
fully autonomous system, then "What you think better for signalmash do that please". See
`docs/AUTONOMOUS_SYSTEM_PLAN.md`: the answer is a plan of four steps, and 5.326 is step 1.

## BLOCK U37 — Linux box, update to 5.326 (written and tried 2027-01-02 17:53 UTC)

**NOT HANDED until he writes "merge" for the pull request of 5.326 and it is merged.** It starts from 5.325 or 5.326 and
refuses any other version and any other branch. It RESTARTS app and sweeper together. TWO new tables
(`proving_units`, `proving_events`) are made by the app at its start. Part 2 is read-only: what the sweeper stored,
and the same measure worked out again from the tape without writing.

```bash
cd /srv/brotherbot && echo "== U37: update the box to 5.326 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; TWO NEW tables, proving_units and proving_events, are made by the app at its start; NO column is added; NO existing row is changed or deleted; NO file for the Windows box changes; new: the page /proving, and once an hour the sweeper measures the record of every lane engine on every asset and writes its state down; THIS BLOCK SENDS NO MESSAGE AND NO ORDER, no unit is eligible to trade, and the state is read by no plan, gate or order) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.325" ] || [ "$v" = "5.326" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.326"' app/version.py && [ -f app/services/proving.py ] && [ -f app/routers/proving_page.py ] && [ -f app/templates/dash/proving.html ] && grep -qF 'proving import maybe_run' app/services/sweeper.py && grep -qF 'class ProvingUnit' app/models/trading.py && grep -qF 'class ProvingEvent' app/models/trading.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the two new tables, what the sweeper stored, and the same measure worked out from the tape (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom datetime import datetime, timezone\nfrom sqlalchemy import func, inspect, text\nfrom app.database import SessionLocal, engine\nnow = datetime.now(timezone.utc)\nnames = inspect(engine).get_table_names()\nprint("  table proving_units:", "THERE" if "proving_units" in names else "MISSING", "| table proving_events:", "THERE" if "proving_events" in names else "MISSING")\nfrom app.models.trading import LaneObservation, ProvingEvent, ProvingUnit\nfrom app.services import lane_cells, proving as pv\nfrom app.services.tt import core\ndb = SessionLocal()\ntry:\n    try:\n        db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))\n        db.commit()\n        print("  this part is READ-ONLY and the database itself refuses a write from it")\n    except Exception:\n        db.rollback()\n        print("  this part is READ-ONLY by what it calls; the database was NOT told to refuse a write")\n    f = core.flags(db)\n    print("  Trading Terminal switches, not changed by an update: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF")\n    try:\n        b = pv.board(db, now)\n        print("  what the sweeper has stored: units", b["units"], "| changes of state written:", db.query(func.count(ProvingEvent.id)).scalar(), "| last pass:", (str(b["ran_age_min"]) + " min ago") if b["ran_at"] else "NONE YET (the first pass comes with the first sweep)", "| eligible to trade:", b["eligible"])\n        print("  stored, by state:", " | ".join(s + " " + str(b["counts"][s]) for s in pv.STATES), "| reviewed at 100 or more:", b["reviewed"], "| would pass by luck alone: about", b["lucky"])\n    except Exception as e:\n        db.rollback()\n        print("  the stored board: FAILED", type(e).__name__, str(e)[:200])\n    try:\n        series = pv.paper_lane_series(db)\n        plans = sum(len(v) for v in series.values())\n        fresh, rows, nocost = {s: 0 for s in pv.STATES}, [], 0\n        for (eng, sym), ser in series.items():\n            m = pv.measure(ser, now)\n            st, why = pv.decide(m)\n            fresh[st] += 1\n            nocost += 1 if m["cost_r"] is None else 0\n            rows.append((eng, sym, m, st, why))\n        print("  worked out here from the tape, NOTHING written: units", len(series), "| plans", plans, "| by state:", " | ".join(s + " " + str(fresh[s]) for s in pv.STATES), "| units with no stored spread at all (cost NOT KNOWN):", nocost)\n        try:\n            cells = lane_cells.compute_plans(db)["cells"]\n            theirs = sum(part[0] for g in cells.values() for part in g.values())\n            mine = sum(len(v) for (eng, sym), v in series.items() if not eng.endswith("-v2"))\n            print("  the same plans counted by the lanes own cells (v1 engines):", theirs, "| counted here (v1 engines):", mine, "|", "EQUAL" if theirs == mine else "DIFFERENT - paste this line")\n        except Exception as e:\n            db.rollback()\n            print("  the count against the lane cells: FAILED", type(e).__name__, str(e)[:160])\n        def r(x):\n            return "UNKNOWN" if x is None else format(x, "+.3f") + "R"\n        rows.sort(key=lambda t: (t[3] != pv.PASSED, -t[2]["n"]))\n        print("  every unit that passes, then the largest (at most 14 lines): engine symbol | plans / days | win | gross | cost | net (interval) | oldest 80 % from | newest 20 % | worst fall | state | first reason")\n        for eng, sym, m, st, why in rows[:14]:\n            print("    " + (eng + " " + sym).ljust(22), "|", m["n"], "/", m["days"], "|", str(m["win_pct"]) + "%", "|", r(m["gross_mean"]), "|", ("NOT KNOWN" if m["cost_r"] is None else format(m["cost_r"], ".3f") + "R of " + str(m["cost_known"])), "|", r(m["net"]["mean"]), "(" + r(m["net"]["lo"]) + " to " + r(m["net"]["hi"]) + ")", "|", r(m["search"]["lo"]) if m["search"] else "-", "|", (r(m["tail"]["mean"]) + " n=" + str(m["tail"]["n"])) if m["tail"] else "-", "|", m["max_dd_r"], "|", st, "|", (why[0] if why else "")[:110])\n        print("  the cost is the stored spread divided by the distance from entry to stop. Three stored rows, to check the unit (spread must be a PRICE distance):")\n        seen = set()\n        for o in db.query(LaneObservation).filter(LaneObservation.spread.isnot(None), LaneObservation.entry.isnot(None), LaneObservation.sl.isnot(None)).order_by(LaneObservation.id.desc()).limit(400):\n            if o.symbol in seen or len(seen) >= 3:\n                continue\n            seen.add(o.symbol)\n            risk = abs(o.entry - o.sl)\n            print("    " + o.symbol.ljust(8), "entry", o.entry, "| stop", o.sl, "| spread", o.spread, "| cost", (format(o.spread / risk, ".4f") + "R") if risk else "no distance")\n        if not seen:\n            print("    NO lane row carries a spread: every cost reads NOT KNOWN and no unit can pass")\n    except Exception as e:\n        db.rollback()\n        print("  the measure from the tape: FAILED", type(e).__name__, str(e)[:200])\nfinally:\n    db.rollback()\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/proving", "/evidence-board", "/readyz"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there; /readyz 200 = the app says it is ready):", " | ".join(out))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-420 | tail -n 40 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "the sweeper's own build has the pass: $(docker compose exec -T sweeper python -c 'from app.services import proving as p, sweeper as s; print("yes, at most every", p.EVERY_S // 60, "minutes") if "proving import maybe_run" in open(s.__file__, encoding="utf-8").read() else print("NO")' < /dev/null 2>&1 | tail -n 1 | cut -c1-120)" ; echo "== U37 done ==" ; }
```

**Correct output:** `running app 5.325  sweeper 5.325`, then after about five minutes `app 5.326  sweeper 5.326`,
`table proving_units: THERE | table proving_events: THERE`, `eligible to trade: 0`, the line `... | EQUAL`,
`/proving 302` or `303`, `/readyz 200`, `Traceback lines since the restart: app 0  sweeper 0`, `== U37 done ==`.
If it stops after the line `running app ...`, nothing was pulled, built or started: paste what it printed.

**Expected, written before the run on the box (2027-01-02 17:53 UTC):** how many units, plans and which states: NOT KNOWN — the
lanes' tape on the box was never read by this window. From the record of November (auto-v1 6,443 plans, scalp-v1
20,895) thousands of plans and dozens of units are expected. PASSED ON PAPER: 0 is the likeliest count (every
earlier study here read negative or could not separate); any other count is a finding to read with him, not a
result. "stored" and "worked out here" should show the same states unless the first pass has not run yet.

Tried on the stand-in box (a real checkout at `/srv/brotherbot`, the app over sqlite, a made-up `docker` and a
made-up `sleep`), 2 Jan 2027, 17:51 to 17:53 UTC. Its database held 472 MADE-UP lane plans: auto-v1 GOLD 150 (two
wins of 1R for each loss), scalp-v1 BTC 150 (two losses for each win), session-v1 GOLD 120 with NO spread stored,
swing-v1 DXY 40, auto-v2 BTC 12.
- From 5.325: exit 0. `app 5.326  sweeper 5.326`, both tables THERE, `what the sweeper has stored: units 5 | changes
  of state written: 5 | last pass: 0 min ago | eligible to trade: 0`, stored and worked out alike: `INSUFFICIENT
  EVIDENCE 1 | PROVISIONAL 1 | REVIEW FAILED 2 | PASSED ON PAPER 1 | SUSPENDED 0`, `units with no stored spread at
  all (cost NOT KNOWN): 1`, `the lanes own cells (v1 engines): 460 | counted here (v1 engines): 460 | EQUAL`,
  `auto-v1 GOLD | 150 / 150 | 66.7% | +0.333R | 0.010R of 150 | +0.323R (+0.196R to +0.450R) | +0.181R | +0.323R
  n=30 | 1.01 | PASSED ON PAPER`, `/proving 302 | /evidence-board 302 | /readyz 200`, `40 of 40 equal`, Traceback 0
  and 0. Every number was written before the run and met.
- Part 2 alone, with every table of the database hashed before and after: 142 tables, changed NONE.
- A second run from 5.326: exit 0, `Already up to date.`, still 5 units and 5 changes (a pass that moves nothing
  writes nothing).
- Before the release was on the remote: exit 1 after `Already up to date.` (the version check); nothing built.
- From 5.324: exit 1 after the line `running app 5.324 ...`; nothing pulled, built or started.
- On another branch: exit 1 after the date line.
- A fault of the stand-in itself, said because it printed a false line once: two `git reset` inside one second left
  a stale compiled `version.py`, and the block read 5.324 from a 5.325 tree. The box builds an image; it has no such file.

**NOT tried:** a real Docker build, a real restart, Postgres (so the plan query, a GROUP BY over the whole lane tape
with a join, was timed on 472 rows only: how long it takes on the box's tape is NOT KNOWN; it runs in the sweeper's
own step once an hour and in this block once), the 240 seconds of waiting, real lane rows, the page in a browser
(its style sheet comes from a host the sandbox cannot reach).

**What the block HIDES:** part 2 prints at most 40 lines of 420 characters; a longer line is cut. Only the units that
pass and then the largest are listed, 14 at most; the others are in the counts. A unit's reasons are cut to the
first, at 110 characters. Three rows are shown for the spread's unit, one a symbol, the newest of each. The
Traceback count covers the last 6 minutes of the two logs only. If the sweeper's first pass has not finished inside
the wait, "stored" reads 0 units while "worked out here" is full: that is not a fault, the page fills within the hour.

## NOT HANDED, ON HIS WORD ONLY — the engine calls the other scorer judged

`macro_engine.rescore_misjudged(db, apply=True)` rewrites `outcome`, `outcome_note` and `settle_price` of those rows
by the engine's own rule. It changes real rows (24 on the box, 6 of them change word: his U36 paste): it needs his word and a backup taken just before. Until then they
are counted nowhere (`track_record` leaves them out and says how many). No block for it is written yet.
