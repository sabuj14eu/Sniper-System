# Window P — 6 Dec 2026 — the blocks (all READ-ONLY; Linux box: vmi3221804)

Three blocks. None writes, builds, restarts or moves a row. Paste one at a time; paste back only the lines named.

## NOTE FOR THE BOT WINDOW (copy as it is)

```
Platform, 6 Dec: 5.256 is ON THE BOX (Shyam's AS1 + AS2 pastes: head 29ce0a9, app 5.256, sweeper 5.256). AS2, newest 500 rows: shadow witnesses v18 0, mt5 0; two v18 rows carry decision_path (gate:AgentError 1, gate:GradeGate 1), 277 v18 and 221 mt5 rows carry none. Nothing on our side holds EA18's first shadow alert now. Tell Shyam when it has fired: we read AS2 again and expect `mt5 gate:ShadowGate` with the mt5 witness count above 0.
Yours to look at, not ours: one decision ended at `gate:AgentError`. And a question: how many v18 decisions did you mirror since your restart of 14:29:08 UTC? We see two with a path; if you sent more, the key is not reaching us.
```

## SI1 — the shared signal id, counted (JOB 2). Linux box: vmi3221804. Read-only: SELECTs only, the session is rolled back

```
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import Counter, defaultdict
from sqlalchemy import func
from app.database import SessionLocal
from app.models.platform import WebhookLog
from app.models.trading import DecisionEvent, Signal, SignalAttribution, SignalEvent, Trade
from app.models.user import utcnow
from app.routers.webhooks import canonical_symbol, normalize_system
from app.services.link_guard import same_instrument

DOOR = "/webhooks/brain/signal"
BLANK = ("", "NONE", "NULL", "UNKNOWN")
db = SessionLocal()


def chunks(ids, n=500):
    ids = sorted(ids)
    return [ids[i:i + n] for i in range(0, len(ids), n)]


def can(s):
    s = str(s or "").strip()
    return "" if s.upper() in BLANK else canonical_symbol(s)


def day(t):
    return f"{t:%Y-%m-%d %H:%M}" if t else "?"


try:
    print(f"SI1 - SHARED SIGNAL ID - READ-ONLY - {utcnow():%Y-%m-%d %H:%M} UTC - nothing is written")

    # witness 1: the door log, every post as it was sent
    log = defaultdict(dict)          # id -> symbol -> [posts, first, last, entry, system]
    blank_posts, n_log, oldest = Counter(), 0, None
    q = (db.query(WebhookLog.payload["signal_id"].as_string(), WebhookLog.payload["symbol"].as_string(),
                  WebhookLog.payload["system"].as_string(), WebhookLog.payload["entry"].as_string(),
                  WebhookLog.created_at)
         .filter(WebhookLog.endpoint == DOOR).order_by(WebhookLog.id).yield_per(5000))
    for sid, sym, system, entry, at in q:
        n_log += 1
        oldest = oldest or at
        if not sid:
            continue
        c = can(sym)
        if not c:
            blank_posts[sid] += 1
            continue
        d = log[sid].setdefault(c, [0, at, at, entry, normalize_system(system or "v18")])
        d[0] += 1
        d[2] = at

    # witness 2: the decision stream, one row per decision, never overwritten
    dec = defaultdict(dict)          # id -> symbol -> rows
    for ref, sym, n in (db.query(DecisionEvent.signal_ref, DecisionEvent.symbol, func.count())
                        .filter(DecisionEvent.signal_ref != "").group_by(DecisionEvent.signal_ref, DecisionEvent.symbol)):
        if can(sym):
            dec[ref][can(sym)] = dec[ref].get(can(sym), 0) + n

    in_log = {i for i, m in log.items() if len(m) > 1}
    in_dec = {i for i, m in dec.items() if len(m) > 1}
    shared = in_log | in_dec

    rows = {s.signal_id: s for part in chunks(shared) for s in db.query(Signal).filter(Signal.signal_id.in_(part))}
    n_signals = db.query(func.count(Signal.id)).scalar()

    # the symbol each row was BORN with (its first alert_received event, payload verbatim)
    born = {}
    for rid, sym in (db.query(SignalEvent.signal_id, SignalEvent.payload["symbol"].as_string())
                     .filter(SignalEvent.stage == "alert_received").order_by(SignalEvent.id.desc()).yield_per(5000)):
        born[rid] = sym              # descending: the last one written here is the oldest event
    now_sym = {rid: (sid, system, sym) for rid, sid, system, sym in
               db.query(Signal.id, Signal.signal_id, Signal.system, Signal.symbol).yield_per(5000)}
    moved, blanked, no_birth = Counter(), Counter(), 0
    moved_ids = set()
    for rid, (sid, system, sym) in now_sym.items():
        if rid not in born:
            no_birth += 1
            continue
        b, n = can(born[rid]), can(sym)
        if b and n and b != n:
            moved[normalize_system(system)] += 1
            moved_ids.add(sid)
        elif b and not n:
            blanked[normalize_system(system)] += 1

    # trades
    linked = db.query(Trade, Signal).join(Signal, Signal.id == Trade.signal_id).all()
    wrong = [(t, s) for t, s in linked if not same_instrument(t.symbol, s.symbol)]
    wrong_shared = [(t, s) for t, s in wrong if s.signal_id in shared]
    right_on_shared = [(t, s) for t, s in linked if s.signal_id in shared and same_instrument(t.symbol, s.symbol)]
    refused = db.query(SignalEvent.signal_id).filter(SignalEvent.stage == "attribution_refused").all()
    refused_shared = sum(1 for (rid,) in refused if now_sym.get(rid, ("",))[0] in shared)
    maps = [m for part in chunks(shared) for m in db.query(SignalAttribution).filter(SignalAttribution.signal_id.in_(part))]

    # can the decision stream name the symbol of each ticket mapped to a shared id? (the proposed join: id + ticket)
    ticket_sym = {}
    for part in chunks(shared):
        for ref, sym, raw in db.query(DecisionEvent.signal_ref, DecisionEvent.symbol, DecisionEvent.raw_payload).filter(
                DecisionEvent.signal_ref.in_(part)):
            tk = str((raw or {}).get("ticket") or "") if isinstance(raw, dict) else ""
            if tk:
                ticket_sym.setdefault((ref, tk), set()).add(can(sym))
    named = sum(1 for m in maps if len(ticket_sym.get((m.signal_id, m.key.partition(":")[2]), ())) == 1)

    by_trade = defaultdict(list)
    for t, s in linked:
        if s.signal_id in shared:
            by_trade[s.signal_id].append(t)

    print(f"\nLIST - every id seen with more than one symbol ({len(shared)}; the first 60 are printed)")
    for sid in sorted(shared)[:60]:
        s = rows.get(sid)
        seen = log.get(sid) or {}
        parts = [f"{k} x{v[0]} {day(v[1])} entry {v[3]}" for k, v in sorted(seen.items(), key=lambda kv: kv[1][1])]
        if not parts:
            parts = [f"{k} x{v} (decision stream only)" for k, v in sorted(dec.get(sid, {}).items())]
        row = f"row now: {s.system} {s.symbol or '(blank)'} entry {s.entry}" if s is not None else "NO ROW"
        tr = "; ".join(f"ticket {t.ticket or '(blank)'} {t.symbol} @ {t.entry_price}" for t in by_trade.get(sid, [])) or "no trade"
        print(f"   {sid} | {' / '.join(parts)} | {row} | {tr}")

    sysn = Counter(normalize_system(rows[i].system) if i in rows else "no row" for i in shared)
    pairs = sum(len(set(log.get(i, {})) | set(dec.get(i, {}))) for i in shared)
    held = sum(1 for i in shared if i in rows)
    print("\n== SI1 RESULT - paste from this line down ==")
    print(f"reach: door log {n_log} posts, oldest {day(oldest)} | signals {n_signals} rows | rows with no birth event {no_birth}")
    print(f"A1 ids posted with 2+ symbols, door log: {len(in_log)}")
    print(f"A2 ids carrying 2+ symbols, decision stream: {len(in_dec)}")
    print(f"A3 either witness: {len(shared)} | in both: {len(in_log & in_dec)} | by system of the row now: {dict(sysn)}")
    print(f"B1 symbol+id pairs on those ids: {pairs} | rows that hold them: {held} | signals with NO row of their own: {pairs - held}")
    print(f"B2 of the {held} rows: symbol now is NOT the symbol at birth: {sum(1 for i in shared if i in moved_ids)}")
    print(f"C1 ALL signal rows whose symbol changed since birth: {sum(moved.values())} {dict(moved)} | on an id NOT in A3: {len(moved_ids - shared)}")
    print(f"C2 ALL signal rows blanked since birth (had a symbol, hold none now): {sum(blanked.values())} {dict(blanked)}")
    print(f"C3 ids that received a post with a blank symbol: {len(blank_posts)}")
    print(f"D1 trades linked to a signal: {len(linked)} | to a signal of ANOTHER instrument: {len(wrong)} "
          f"{dict(Counter(normalize_system(s.system) for _, s in wrong))}")
    print(f"D2 of those {len(wrong)}: on a shared id: {len(wrong_shared)} | NOT on a shared id (another cause): {len(wrong) - len(wrong_shared)}")
    print(f"D3 trades on a shared id whose symbol agrees with the row today: {len(right_on_shared)}")
    print(f"D4 links the 3 Dec guard refused: {len(refused)} | on a shared id: {refused_shared}")
    print(f"D5 ticket/comment mappings that point at a shared id: {len(maps)} | the decision stream names ONE symbol for the ticket: {named}")
    print("== SI1 done ==")
finally:
    db.rollback()
    db.close()
PY
```

**Correct:** a LIST of ids (the bot window counted 26 in the brain's journal; ours may differ), then the block from
`== SI1 RESULT` to `== SI1 done ==`. **Paste back only that last block (16 lines).** A traceback instead: paste its
last five lines.

**How to read it:** A1 = ids the door received with two symbols (every post is kept in the door log). B1 = how many
signals have no row of their own. B2 = rows that today print another symbol than the one they were born with.
C1 = the same over ALL rows, so a cause other than the shared id shows up. D1/D2 = trades joined to a signal of
another instrument, and how many of those the shared id explains. D5 = whether the decision stream already names
the right symbol for each ticket (if it does, the repair needs no guess).

**What it hides:** an id shared and written back before the door log's oldest row (the `reach` line prints that
date), with no decision row for the second symbol, is invisible. v7 ids that carry `EXCHANGE:SYMBOL:` in front are
different ids and are never counted as shared. Trades with NO link are not judged (D4 counts only the links the
3 Dec guard refused). The list stops at 60 ids; the counts are whole. Tried here on a hand-made SQLite and a
hand-made PostgreSQL 16 database, never on the box.

## SW1 — the sweeper: why it restarts, and which step gains the memory (JOB 3). Linux box: vmi3221804. Read-only

```
cd /srv/brotherbot && N=$(docker compose ps --format '{{.Name}}' sweeper) && echo "container: $N" && docker inspect -f 'started {{.State.StartedAt}} | restarts {{.RestartCount}} | limit bytes {{.HostConfig.Memory}}' "$N" && docker stats --no-stream --format 'memory now: {{.MemUsage}} ({{.MemPerc}})' "$N"; echo "-- kernel log, last 24 h --"; K=$(journalctl -k --since "24 hours ago" --no-pager 2>/dev/null); echo "kernel lines readable: $(printf '%s\n' "$K" | grep -c .)"; printf '%s\n' "$K" | grep -i -E 'out of memory|oom-kill|killed process' | tail -6 | cut -c1-200; echo "-- docker events (the daemon keeps only its newest) --"; E=$(docker events --since 24h --until "$(date +%s)" --format '{{.Time}} {{.Action}} {{.Actor.Attributes.name}} exit={{.Actor.Attributes.exitCode}}'); echo "events kept: $(printf '%s\n' "$E" | grep -c .) | oldest kept: $(date -u -d @"$(printf '%s\n' "$E" | head -1 | cut -d' ' -f1)" '+%F %T UTC' 2>/dev/null)"; printf '%s\n' "$E" | grep sweeper | grep -E ' (oom|die|start) ' | tail -8; echo "-- the sweeper's own memory lines since it started --"; M=$(docker compose logs --no-log-prefix sweeper 2>&1 | grep 'SWEEP MEMORY'); echo "sweeps logged: $(printf '%s\n' "$M" | grep -c .)"; printf '%s\n' "$M" | sed -n '1p;$p' | cut -c1-230; echo "MB gained, by step, all logged sweeps added:"; printf '%s\n' "$M" | awk -F'gained: ' '{n=split($2,a,", ");for(i=1;i<=n;i++) if(match(a[i],/ \+[0-9]+ MB$/)){s[substr(a[i],1,RSTART-1)]+=substr(a[i],RSTART+2,RLENGTH-5)}} END{for(k in s) print s[k]" MB · "k}' | sort -rn | head -8; echo "== SW1 done =="
```

**Correct:** the container name; its start time, restart count and limit (3221225472 = 3 GB); memory now; then
three parts and `== SW1 done ==`. **Paste everything it prints** (about 25 lines).

**How to read it:** a kernel line `Memory cgroup out of memory: Killed process … (python)` IS the proof that the
limit ended a run. `kernel lines readable: 0` means this user cannot read the kernel log: then it proves nothing
either way (NOT SEEN, not "no kill"). Docker keeps only its newest events: `oldest kept` says how far back that
part can see; an `oom` or `die exit=137` line for the sweeper is a second witness. The last part adds up the
sweeper's own `SWEEP MEMORY` lines: the step at the top of that list is where the memory is gained.

**What it hides:** AS1 made a NEW sweeper container, so the memory lines start at AS1 — the 2.5 GB run of this
afternoon is gone with the old container's log. The first lines after a start always show a gain (loading); the
picture is clearer after an hour. If the sweeper has been up less than an hour, run SW1 now and once more later.
Its docker and kernel parts were tried here against made-up output only, never on a real box.

## AS2 — again, AFTER EA18's first shadow alert (the same block as before). Linux box: vmi3221804. Read-only

```
cd /srv/brotherbot && docker compose exec -T app python -c "from collections import Counter;from app.database import SessionLocal as S;from app.models.trading import Signal as G;from app.services.signal_senders import shadow_count as c;from app.services.brain_door import decision_path as dp;db=S();print('shadow witnesses · v18:',c(db,'v18'),'· mt5:',c(db,'mt5'));rows=db.query(G.system,G.raw_payload).filter(G.system.in_(('v18','mt5'))).order_by(G.created_at.desc()).limit(500).all();n=Counter((s,dp(p) or 'no path on the row') for s,p in rows);[print('   ',k[0],k[1],v) for k,v in sorted(n.items())];print('== AS2 done · newest',len(rows),'rows read ==')"
```

**Correct after the alert:** a line `mt5 gate:ShadowGate` with a count, and `shadow witnesses · v18: 0 · mt5:` above 0.
If the alert fired and `mt5` shows no such line, paste it: the witness is not reaching us.

## WR1 + SI2 — the win rate from the broker's rows alone; and whether one id carries two arms. Linux box: vmi3221804. Read-only

```
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import defaultdict
from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow
from app.services.link_guard import same_instrument
from app.services.source_cards import V18_LOGIN, V7_LOGIN, _account_trades, dedupe_by_ticket

ACCOUNTS = (("v18 brain account", V18_LOGIN), ("v7 account", V7_LOGIN))
db = SessionLocal()


def line(label, rows):
    w = sum(1 for t in rows if t["net"] > 0)
    l = sum(1 for t in rows if t["net"] < 0)
    f = len(rows) - w - l
    rate = f"{100 * w / (w + l):5.1f} %" if (w + l) else "   no decided trade"
    note = "  (n<20: luck)" if 0 < (w + l) < 20 else ("  (under 100: do not judge yet)" if 20 <= (w + l) < 100 else "")
    print(f"   {label:<34} closed {len(rows):>4} | win {w:>4} | loss {l:>4} | flat {f:>3} | WIN RATE {rate} | net {sum(t['net'] for t in rows):>10.2f}{note}")


try:
    print(f"WR1 - WIN RATE FROM THE BROKER'S OWN ROWS - READ-ONLY - {utcnow():%Y-%m-%d %H:%M} UTC")
    print("a win = a closed trade whose profit + commission + swap is above 0; win rate = wins / (wins + losses); one ticket = one trade")
    for name, login in ACCOUNTS:
        raw, info = _account_trades(db, login)
        trades, copies = dedupe_by_ticket(raw)
        closed = [t for t in trades if t["status"] == "closed"]
        no_ticket = sum(1 for t in closed if not t["ticket"])
        span = sorted(t["closed"] for t in closed if t["closed"])
        print(f"\n{name} (login ends {login[-4:]}) - rows {len(raw)}, second copies of a ticket set aside {copies}, open now "
              f"{sum(1 for t in trades if t['status'] == 'open')}, closed with no ticket {no_ticket}")
        print(f"   closes from {span[0][:16] if span else '?'} to {span[-1][:16] if span else '?'} (platform receipt time)")
        line("ALL CLOSED TRADES", closed)
        sig = {s.id: s for s in db.query(Signal).filter(Signal.id.in_([t["signal_row"] for t in closed if t["signal_row"]]))}
        groups = defaultdict(list)
        for t in closed:
            s = sig.get(t["signal_row"])
            if s is None:
                groups["NO LINK to a signal"].append(t)
            elif not same_instrument(t["symbol"], s.symbol):
                groups["LINK TO ANOTHER SYMBOL (set apart)"].append(t)
            else:
                groups["type " + (s.signal_id.split(":")[-1].split("-")[0][:12] or "?") + "- (the id's own letters)"].append(t)
        for k in sorted(groups, key=lambda k: -len(groups[k])):
            line(k, groups[k])
    print("\n== WR1 done ==")

    # SI2 - does one id also carry two ARMS (v18 / v7 / mt5)? decides whether the arm belongs in a row's identity
    from collections import Counter
    from app.models.platform import WebhookLog
    from app.models.trading import SignalEvent
    from app.routers.webhooks import normalize_system
    arms = defaultdict(set)
    for sid, system in (db.query(WebhookLog.payload["signal_id"].as_string(), WebhookLog.payload["system"].as_string())
                        .filter(WebhookLog.endpoint == "/webhooks/brain/signal").yield_per(5000)):
        if sid and system:
            arms[sid].add(normalize_system(system))
    two = sorted(i for i, a in arms.items() if len(a) > 1)
    born = {}
    for rid, system in (db.query(SignalEvent.signal_id, SignalEvent.payload["system"].as_string())
                        .filter(SignalEvent.stage == "alert_received").order_by(SignalEvent.id.desc()).yield_per(5000)):
        born[rid] = system
    flipped = Counter()
    for rid, system in db.query(Signal.id, Signal.system).yield_per(5000):
        b = born.get(rid)
        if b and normalize_system(b) != normalize_system(system or ""):
            flipped[f"{normalize_system(b)} -> {normalize_system(system or '')}"] += 1
    print(f"SI2 ids posted by 2+ arms, door log: {len(two)} | first five: {two[:5]}")
    print(f"SI2 rows whose arm now is NOT the arm at birth: {sum(flipped.values())} {dict(flipped)}")
    print("== SI2 done ==")
finally:
    db.rollback()
    db.close()
PY
```

**What it hides:** a trade the reporter never posted is not in it; close times are platform receipt times; `flat` (net
exactly 0) is in neither side of the rate; the type is the id's own letters, nothing the payload says.

## SW2 — each sweep-warmed snapshot alone, memory before / after / peak. Linux box: vmi3221804. The database refuses every write

```
cd /srv/brotherbot && A=$(free -m | awk '/^Mem:/{print $7}') && echo "memory available on the box: $A MB" && { [ "$A" -ge 3500 ] || { echo "REFUSED - under 3500 MB available; nothing was run. Paste this line."; false; }; } && docker compose run --rm --no-deps -T -e PGOPTIONS="-c default_transaction_read_only=on" sweeper python - <<'PY'
import json, os, resource, subprocess, sys, time

CHILD = r'''
import json, os, resource, sys, time
def rss():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
name = sys.argv[1]
import app.services.hits_snapshot, app.services.macro_engine_snapshot, app.services.evidence_lab  # noqa
import app.services.source_cards, app.services.lane_cells  # noqa
from app.database import SessionLocal
from app.services import snapshots as S
snap = S.get(name)
db = SessionLocal()
r0, t0 = rss(), time.time()
try:
    value = S.one_shape(snap.compute(db))
    word = "ok"
except Exception as exc:
    value, word = {}, f"FAILED {type(exc).__name__}: {str(exc)[:110]}"
finally:
    db.rollback(); db.close()
print(json.dumps({"name": name, "word": word, "s": round(time.time() - t0, 1), "start": round(r0), "end": round(rss()),
                  "peak": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
                  "json_kb": round(len(json.dumps(value, default=str)) / 1024)}))
'''
print("SW2 - memory of each sweep-warmed snapshot, each alone in its own process - the database refuses every write")
import app.services.hits_snapshot, app.services.macro_engine_snapshot, app.services.evidence_lab  # noqa
import app.services.source_cards, app.services.lane_cells  # noqa
from app.services import snapshots as S
names = [s.name for s in S.registered() if s.warm_in_sweep]
print("snapshots the sweeper warms:", ", ".join(names))
print(f"{'snapshot':<16}{'seconds':>8}{'start MB':>10}{'end MB':>8}{'PEAK MB':>9}{'result KB':>11}  word")
total = 0
for n in names:
    try:
        p = subprocess.run([sys.executable, "-c", CHILD, n], capture_output=True, text=True, timeout=900)
        line = [x for x in p.stdout.splitlines() if x.startswith("{")]
        if not line:
            print(f"{n:<16} no result - exit {p.returncode} - {(p.stderr or '').strip().splitlines()[-1][:120] if p.stderr.strip() else 'no error text'}")
            continue
        d = json.loads(line[-1])
        total += d["peak"] - d["start"]
        print(f"{n:<16}{d['s']:>8}{d['start']:>10}{d['end']:>8}{d['peak']:>9}{d['json_kb']:>11}  {d['word']}")
    except subprocess.TimeoutExpired:
        print(f"{n:<16} stopped after 900 s (no figure)")
print(f"sum of (peak - start) over the snapshots: {total} MB  - what they would add if all ran at once and nothing was given back")
print("== SW2 done ==")
PY
```

**What it hides:** the sweep's own steps (they write, so they are not run here); a compute that writes prints FAILED and
no figure (`macro-engine` did here); memory several snapshots hold TOGETHER in one process is the last line's sum, not
a measurement. Tried here on a hand-made PostgreSQL 16 database; the `docker compose run` wrapper was not run here.

## SW3 — the sweeper's own log, read properly (SW2 refused itself: 2,584 MB free). Linux box: vmi3221804. Read-only

```
cd /srv/brotherbot && docker compose logs --no-log-prefix sweeper 2>&1 | grep -E 'SWEEP MEMORY|snapshot .* computed in' | docker compose exec -T app python -c "$(cat <<'PY'
import io, re, sys
from collections import Counter
step, thread, alone, comp, mem = Counter(), Counter(), 0, {}, []
for ln in io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace"):
    m = re.search(r"snapshot (\S+) computed in ([\d.]+)s", ln)
    if m:
        comp.setdefault(m.group(1), []).append(float(m.group(2)))
    m = re.search(r"SWEEP MEMORY (\d+) s . (\d+) MB -> (\d+) MB . gained: (.*)$", ln.rstrip())
    if not m:
        continue
    mem.append((ln[:19], int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for label, mb in re.findall(r"(.+?) \+(\d+) MB(?:, |$)", m.group(4)):
        s, _, rest = label.partition(" [while ")
        step[s] += int(mb)
        names = [x.strip() for x in rest.replace(" ran]", "").split(",") if x.strip()]
        if not names:
            alone += int(mb)
        for n in names:
            thread[n] += int(mb)
print(f"SW3 - sweeps logged: {len(mem)}")
for t, s, a, b in (mem if len(mem) <= 8 else mem[:4] + [("...", 0, 0, 0)] + mem[-4:]):
    print(f"   {t} | {s:>4} s | {a:>5} MB -> {b:>5} MB" if t != "..." else "   ...")
print("MB gained, by the sweep STEP running at that second:")
for k, v in step.most_common(6):
    print(f"   {v:>6} MB  {k}")
print(f"MB gained while each background THREAD was alive (present, not proven the cause; one gain counts for every thread alive) - with no thread alive: {alone} MB")
for k, v in thread.most_common(8):
    print(f"   {v:>6} MB  {k}")
print("snapshot computes logged (count, shortest, longest seconds):")
for k, v in sorted(comp.items()):
    print(f"   {k:<16} {len(v):>3}  {min(v):>7.1f}  {max(v):>7.1f}")
print("== SW3 done ==")
PY
)"
```

**What it hides:** a gain is filed under EVERY thread alive at that second, so the thread list says "present", never
"cause"; memory given back is not subtracted; the log starts at the container's last start.

## SW4 — is `hits-14` failing or still running, and how many signals it has to check. Linux box: vmi3221804. Read-only

```
cd /srv/brotherbot && docker compose logs --no-log-prefix sweeper 2>&1 | grep -E 'snapshot (hits-14|source-cards)|compute failed' | cut -c1-230 | tail -6; echo "lines above: hits-14 / source-cards / any failed compute (none printed = none logged)"; docker compose exec -T app python -c "from datetime import timedelta;from sqlalchemy import func;from app.database import SessionLocal as S;from app.models.trading import Signal as G;from app.models.user import utcnow;db=S();print('signals created in the last 14 days, by arm:',dict(db.query(G.system,func.count()).filter(G.created_at>=utcnow()-timedelta(days=14)).group_by(G.system).all()));print('== SW4 done ==')"
```

**What it hides:** a compute still running prints no line at all; only a finished or failed one does.

## HC1 — the hit check on the NQ families: clock, bar size, plan kind, H1, approved or not. Linux box: vmi3221804. Read-only

Run on 5.257 or later (it stops below). About 160 s for 8,150 prints. Result of 6 Dec 23:18 UTC: `docs/OPEN_ITEMS.md`.

```
# HC1 - Linux box: vmi3221804 - READ-ONLY (SELECTs only, the database session is set read-only). Paste back everything it prints
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, text

from app.database import SessionLocal
from app.models.platform import EngineeringCheck
from app.models.trading import Candle, Signal
from app.services.collector import resolve_detailed
from app.services.ea_performance import _TERMINAL_LOSS, _TERMINAL_WIN, kind_of
from app.services.market_time import aware
from app.services.structure import HH_HL, LH_LL, UNKNOWN, classify
from app.version import VERSION
from scripts import signal_hit_check as H

DAYS, HORIZON_H, SMALL = 14, 48, 100
TFS = (("15m", 15), ("5m", 5), ("1m", 1))
NEED = {"5m": 3, "1m": 12}                      # fine bars a 15m bucket must hold to count as covered
KIND_NAME = {"PULLBACK": "M5 PULLBACK", "SWING PB": "SWING PULLBACK"}
KIND_ORDER = ("SCALP", "M5 PULLBACK", "SWING PULLBACK", "RADAR", "QML", "SWING QML", "NY TRAP")
APPROVED = ("approved", "executed", "closed")
T0 = time.time()
print(f"HC1 - HIT CHECK, NQ FAMILIES, {DAYS} DAYS - READ-ONLY - app version {VERSION}")
if tuple(int(x) for x in VERSION.split(".")[:2]) < (5, 257):
    print("STOPPED: this box runs a version below 5.257 - the hit check there takes over an hour. Nothing was read.")
    sys.exit(0)


class B:
    __slots__ = ("ts", "high", "low", "close")

    def __init__(self, ts, high, low, close):
        self.ts, self.high, self.low, self.close = ts, high, low, close


def twin(d, e, sl, tp, bars):
    """Same rule as the lab's replay, but it also says WHICH bar filled and which bar ended it."""
    fill = None
    for i, c in enumerate(bars):
        if fill is None:
            if not (c.low <= e if d == "BUY" else c.high >= e):
                continue
            fill = i
        hs = c.low <= sl if d == "BUY" else c.high >= sl
        ht = c.high >= tp if d == "BUY" else c.low <= tp
        if hs:
            return "SL", fill, i, ht
        if ht:
            return "TP1", fill, i, False
    return ("TIMEOUT" if fill is not None else "NO-FILL"), fill, None, False


MISMATCH = Counter()


def replay(d, e, sl, tp, bars, max_bars, ticket, start):
    if not bars:
        return {"candle_outcome": "OPEN" if NOW < start + timedelta(hours=HORIZON_H) else "NO_DATA", "r": None, "entry_touched": None, "fill": None, "end": None, "both": False, "bars": bars}
    res = resolve_detailed(d, e, sl, tp, bars)
    out, fill, end, both = twin(d, e, sl, tp, bars)
    if out != res["outcome"]:
        MISMATCH["twin"] += 1
    outcome = res["outcome"]
    full = len(bars) >= max_bars
    if outcome == "TIMEOUT" and not full:
        outcome = "OPEN"
    if outcome == "NO-FILL" and not full and not ticket:
        outcome = "OPEN"
    return {"candle_outcome": outcome, "r": res["r"], "entry_touched": fill is not None, "fill": fill, "end": end,
            "both": both, "bars": bars}


def verdict(x, w2, ticket):
    o = x["candle_outcome"]
    if o == "NO_DATA":
        return "NOT MEASURED"
    if o in ("TP1", "SL") and x["both"]:
        return "CANNOT SEPARATE"
    if o == "OPEN":
        return "OPEN"
    if o == "NO-FILL" and ticket:
        return "DISAGREE"
    if o in ("NO-FILL", "TIMEOUT") and not w2:
        return "ONE WITNESS"
    return H.compare(o, w2, ticket)


def cell(xs):
    tp = [x["r"] for x in xs if x["candle_outcome"] == "TP1" and x["r"] is not None]
    sl = sum(1 for x in xs if x["candle_outcome"] == "SL")
    dec = len(tp) + sl
    return {"n": len(xs), "dec": dec, "tp": len(tp), "sl": sl, "net": sum(tp) - sl,
            "touched": sum(1 for x in xs if x["entry_touched"])}


def show(c):
    win = f"{100 * c['tp'] / c['dec']:5.1f}%" if c["dec"] else "   - "
    return f"dec {c['dec']:>4} TP1 {c['tp']:>4} SL {c['sl']:>4} win {win} R {c['net']:>+8.2f}{'*' if c['dec'] < SMALL else ' '}"


def ea_word(rows):
    w = sum(1 for r in rows if r["plan_status"] in _TERMINAL_WIN)
    lo = sum(1 for r in rows if r["plan_status"] in _TERMINAL_LOSS)
    fb = sum(1 for r in rows if r["plan_status"] == "FALSE BREAK")
    win = f"{100 * w / (w + lo):5.1f}%" if (w + lo) else "   - "
    return f"EA says: dec {w + lo:>4} win {win}{'*' if (w + lo) < SMALL else ' '}(false break {fb})"


def epoch(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        try:
            t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    if v > 1e12:
        v /= 1000.0
    return datetime.fromtimestamp(v, tz=timezone.utc) if v > 1e9 else None


db = SessionLocal()
try:
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SET TRANSACTION READ ONLY"))
    now = NOW = H._now()
    since = now - timedelta(days=DAYS)
    sigs = (db.query(Signal).filter(Signal.created_at >= since, Signal.created_at <= now,
                                    or_(Signal.system == "NQ-EA", Signal.signal_id.like("NQ:%")))
            .order_by(Signal.created_at.asc()).all())
    print(f"window {since:%d %b %H:%M} -> {now:%d %b %H:%M} UTC (by the time the platform first heard the print) | NQ prints: {len(sigs)}")
    if not sigs:
        print("STOPPED: no NQ print in the window.")
        sys.exit(0)

    # ---- 0. the clock: the EA's own fire time against the platform's receipt clock ----
    gaps = Counter()
    prompt = Counter()
    for s in sigs:
        if s.fired_at is None:
            gaps["no fire time on the row"] += 1
            continue
        g = (aware(s.fired_at) - aware(s.created_at)).total_seconds()
        k = round(g / 3600)
        if abs(g - k * 3600) <= 300:
            prompt[k] += 1
            gaps[f"fire time is {k:+d} h from receipt (within 5 min)"] += 1
        else:
            gaps["not on a whole hour (heard late, or sent again later)"] += 1
    K = prompt.most_common(1)[0][0] if prompt else 0
    share = 100 * prompt[K] / sum(prompt.values()) if prompt else 0.0
    print("\n== 0. CLOCK - the EA's fire time minus the time the platform heard it ==")
    for name, n in gaps.most_common():
        print(f"   {n:>6}  {name}")
    print(f"   -> clock shift used for the FIXED CLOCK columns: {K:+d} h (seen on {share:.1f}% of the prints heard on time)"
          + ("" if share >= 95 else "   WARNING: MIXED - do not trust the FIXED CLOCK columns"))
    SHIFT = timedelta(hours=K)

    # ---- load the bars once per symbol ----
    syms = sorted({s.symbol for s in sigs if s.symbol})
    first = since - timedelta(days=15)
    feed, opened, cover, hours = {}, {}, {}, {}
    sb = {}
    for sym in syms:
        sb[sym] = H._SymbolBars(db.query(Candle).filter(Candle.symbol == sym, Candle.tf == "15m", Candle.ts >= first,
                                                        Candle.ts <= now).order_by(Candle.ts.asc()).all(), aware(first))
        b15 = [b for b, t in zip(sb[sym].bars, sb[sym].opened_at) if t + timedelta(minutes=15) <= now]
        feed[sym, "15m"], opened[sym, "15m"] = b15, [aware(b.ts) for b in b15]
        for tf, mins in TFS[1:]:
            rows = db.query(Candle.ts, Candle.high, Candle.low, Candle.close).filter(
                Candle.symbol == sym, Candle.tf == tf, Candle.ts >= since - timedelta(days=1), Candle.ts <= now).order_by(Candle.ts.asc()).all()
            fb = [B(aware(t), h, lo, c) for t, h, lo, c in rows if aware(t) + timedelta(minutes=mins) <= now]
            feed[sym, tf], opened[sym, tf] = fb, [b.ts for b in fb]
            per = Counter(int(b.ts.timestamp()) // 900 for b in fb)
            bad, acc = [0], 0
            for t in opened[sym, "15m"]:
                acc += 0 if per.get(int(t.timestamp()) // 900, 0) >= NEED[tf] else 1
                bad.append(acc)
            cover[sym, tf] = bad
        hb, grp = [], defaultdict(list)
        for b, t in zip(b15, opened[sym, "15m"]):
            grp[t.replace(minute=0, second=0, microsecond=0)].append(b)
        for t in sorted(grp):
            if len(grp[t]) == 4:
                hb.append(B(t, max(x.high for x in grp[t]), min(x.low for x in grp[t]), grp[t][-1].close))
        hours[sym] = (hb, [x.ts + timedelta(hours=1) for x in hb], {})

    def after(sym, tf, start, n, inclusive):
        o = opened[sym, tf]
        i = bisect_left(o, start) if inclusive else bisect_right(o, start)
        return feed[sym, tf][i:i + n]

    def h1(sym, at):
        hb, closed, memo = hours[sym]
        hi = bisect_right(closed, at)
        if hi not in memo:
            win = hb[max(0, hi - 120):hi]
            st = classify(win)["state"]
            a = "UP" if st == HH_HL else "DOWN" if st == LH_LL else "UNKNOWN" if st == UNKNOWN else "NEUTRAL"
            b = "UNKNOWN"
            if len(win) >= 60:
                e20 = e50 = win[0].close
                for x in win[1:]:
                    e20 += (x.close - e20) * 2 / 21
                    e50 += (x.close - e50) * 2 / 51
                c = win[-1].close
                b = "UP" if (c > e50 and e20 > e50) else "DOWN" if (c < e50 and e20 < e50) else "NEUTRAL"
            memo[hi] = (a, b)
        return memo[hi]

    def side(direction, trend):
        if trend in ("NEUTRAL", "UNKNOWN"):
            return trend.lower()
        return "with" if (direction == "BUY") == (trend == "UP") else "against"

    # ---- one record per NQ print ----
    R = []
    for s in sigs:
        p = s.raw_payload or {}
        r = H.check_signal(db, s, now, HORIZON_H, sb.get(s.symbol))
        k = KIND_NAME.get(kind_of(p), kind_of(p))
        s0 = aware(s.fired_at or s.created_at)
        c0 = s0 - SHIFT if s.fired_at is not None else s0
        ticket = bool(r["exec_ticket"] or r["broker_ticket"])
        last = epoch(p.get("ts"))
        rec = {"page": r, "kind": k, "status": s.status, "plan_status": str(p.get("plan_status") or ""), "event": str(p.get("event") or ""),
               "w2": r["witness2"], "who": r["witness2_who"], "ticket": ticket, "s0": s0, "c0": c0,
               "last": (last - SHIFT) if last else None, "levels": r["candle_outcome"] != "NO_LEVELS", "sym": s.symbol, "x": {}}
        if rec["levels"] and s.symbol in sb:
            for tf, mins in TFS:
                mb = HORIZON_H * 60 // mins
                rec["x"][tf, "stored"] = replay(s.direction, s.entry, s.sl, s.tp1, after(s.symbol, tf, s0, mb, False), mb, ticket, s0)
                rec["x"][tf, "fixed"] = replay(s.direction, s.entry, s.sl, s.tp1, after(s.symbol, tf, c0, mb, True), mb, ticket, c0)
            mine = rec["x"]["15m", "stored"]["candle_outcome"]
            if mine != r["candle_outcome"]:
                MISMATCH[f"page says {r['candle_outcome']}, this block's same replay says {mine}"] += 1
            # is the fine feed there for the whole stretch this print needs?
            o15 = opened[s.symbol, "15m"]
            for tf, mins in TFS[1:]:
                ends, whole = [], False
                for v in ("stored", "fixed"):
                    x = rec["x"][tf, v]
                    if x["end"] is None:
                        whole = True
                    else:
                        ends.append(x["bars"][x["end"]].ts)
                i0 = max(0, bisect_right(o15, c0) - 1)
                if whole or not ends:
                    i1 = min(len(o15), bisect_right(o15, s0) + HORIZON_H * 4)
                else:
                    i1 = bisect_right(o15, max(ends))
                bad = cover[s.symbol, tf]
                rec["cov", tf] = bool(rec["x"][tf, "fixed"]["bars"]) and i1 > i0 and (bad[i1] - bad[i0] == 0)
            ta, tb = h1(s.symbol, c0)
            rec["h1a"], rec["h1b"] = side(s.direction, ta), side(s.direction, tb)
        R.append(rec)

    L = [r for r in R if r["x"]]
    fam = Counter(H.family_of(r["page"]) for r in R)
    print("\n== 1. WHO IS COUNTED ==")
    print("   families: " + " | ".join(f"{k} {v}" for k, v in fam.most_common()))
    print("   the page's verdicts on these prints, now: " + " | ".join(f"{k} {v}" for k, v in Counter(r["page"]["verdict"] for r in R).most_common()))
    print(f"   prints with entry, SL and TP1 and candles to replay: {len(L)} of {len(R)}")

    # ---- Q1 ----
    D = [r for r in L if r["page"]["verdict"] == "DISAGREE"]
    print(f"\n== Q1. THE DISAGREE ROWS (page rule: 15m bars, clock as stored) - {len(D)} now ==")
    pair = Counter((r["page"]["candle_outcome"], r["w2"], r["who"] or "ticket only") for r in D)
    for (co, w2, who), n in pair.most_common():
        print(f"   {n:>6}  candles say {co:<8} | {who} says {w2 or 'nothing (a ticket exists)'}")
    print(f"   -> candles SL while the second witness says TP: {sum(n for (co, w2, _), n in pair.items() if co == 'SL' and w2 == 'TP')}"
          f" | candles TP1 while it says SL: {sum(n for (co, w2, _), n in pair.items() if co == 'TP1' and w2 == 'SL')}")
    print("   the EA's own last word on these rows: " + " | ".join(f"{k or '(none)'} {v}" for k, v in Counter(r["plan_status"] for r in D).most_common(8)))

    def one_bar(r):
        x = r["x"]["15m", "stored"]
        s = r["page"]
        lo, hi = min(s["entry"], s["sl"], s["tp1"]), max(s["entry"], s["sl"], s["tp1"])
        bars = x["bars"] if x["end"] is None else x["bars"][:x["end"] + 1]
        return any(b.low <= lo and b.high >= hi for b in bars)

    cs = [r for r in L if r["page"]["verdict"] == "CANNOT SEPARATE"]
    print(f"   one 15m bar holds entry, SL and TP1: {sum(1 for r in D if one_bar(r))} of the {len(D)} DISAGREE rows")
    print(f"   the fill and the end are in the same 15m bar: {sum(1 for r in D if r['x']['15m', 'stored']['end'] is not None and r['x']['15m', 'stored']['end'] == r['x']['15m', 'stored']['fill'])}")
    print(f"   apart from these, the page already sets aside {len(cs)} NQ rows as CANNOT SEPARATE (first bar that touched a level touched both); "
          f"one bar holds all three levels on {sum(1 for r in cs if one_bar(r))} of them")
    over = sum(1 for r in D if r["last"] and r["x"]["15m", "stored"]["bars"] and r["last"] <= r["x"]["15m", "stored"]["bars"][0].ts)
    print(f"   the EA's last word (fixed clock) came BEFORE the page's first replay bar opened: {over} of {len(D)}")
    for tf, _ in TFS:
        dd = [r for r in D if tf == "15m" or r.get(("cov", tf))]
        vv = Counter(verdict(r["x"][tf, "fixed"], r["w2"], r["ticket"]) for r in dd)
        print(f"   same rows, FIXED CLOCK, {tf:>3} bars ({len(dd)} rows with bars): " + " | ".join(f"{k} {v}" for k, v in vv.most_common()))

    # ---- Q2 ----
    print("\n== Q2. THE REPLAY AGAIN - 15m next to 5m and 1m (same prints on each line group; * = under 100 decided: too small) ==")
    for tf, _ in TFS:
        rows = [r for r in L if tf == "15m" or r.get(("cov", tf))]
        print(f"   -- prints with {tf} bars for the whole stretch: {len(rows)} of {len(L)}")
        labels = [("15m clock as stored (the page)", ("15m", "stored")), ("15m fixed clock", ("15m", "fixed"))]
        if tf != "15m":
            labels += [(f"{tf} clock as stored", (tf, "stored")), (f"{tf} fixed clock", (tf, "fixed"))]
        for label, key in labels:
            xs = [r["x"][key] for r in rows]
            vv = Counter(verdict(r["x"][key], r["w2"], r["ticket"]) for r in rows)
            print(f"      {label:<31} {show(cell(xs))} | never touched {sum(1 for x in xs if x['candle_outcome'] == 'NO-FILL'):>4}"
                  f" | both in one bar {sum(1 for x in xs if x['both']):>4} | AGREE {vv['AGREE']:>4} DISAGREE {vv['DISAGREE']:>4}")
        print(f"      {ea_word(rows)}")
        if tf != "15m":
            mv = Counter((r["x"]["15m", "stored"]["candle_outcome"], r["x"][tf, "fixed"]["candle_outcome"]) for r in rows)
            print("      page result -> this result: " + " | ".join(f"{a}->{b} {n}" for (a, b), n in mv.most_common(9)))
            early = sum(1 for r in rows if r["x"][tf, "fixed"]["end"] is not None and r["x"]["15m", "stored"]["bars"]
                        and r["x"][tf, "fixed"]["bars"][r["x"][tf, "fixed"]["end"]].ts < r["x"]["15m", "stored"]["bars"][0].ts)
            print(f"      ended on {tf} bars before the page's first replay bar even opened: {early}")

    # ---- Q3 ----
    kinds = [k for k in KIND_ORDER if any(r["kind"] == k for r in L)] + sorted({r["kind"] for r in L} - set(KIND_ORDER))

    def line(label, rows):
        fine = [r for r in rows if r.get(("cov", "1m"))]
        return (f"   {label:<31} n {len(rows):>5} | page: {show(cell([r['x']['15m', 'stored'] for r in rows]))} | fixed clock 15m: "
                f"{show(cell([r['x']['15m', 'fixed'] for r in rows]))} | fixed 1m (n {len(fine)}): {show(cell([r['x']['1m', 'fixed'] for r in fine]))} | {ea_word(rows)}")

    print("\n== Q3. BY PLAN KIND AND BY H1 (H1 = the platform's structure rule on closed 1h bars built from the 15m feed, read at the fixed-clock print time) ==")
    for k in kinds:
        kr = [r for r in L if r["kind"] == k]
        print(line(k + " - all", kr))
        for a in ("with", "neutral", "against", "unknown"):
            ar = [r for r in kr if r["h1a"] == a]
            if ar or a != "unknown":
                print(line(f"   {a} H1", ar))
    print("   -- all kinds together, H1 by the structure rule, then by a second rule (close and EMA20 against EMA50 on 1h) --")
    for name, key in (("structure", "h1a"), ("EMA", "h1b")):
        for a in ("with", "neutral", "against", "unknown"):
            ar = [r for r in L if r[key] == a]
            if ar or a != "unknown":
                print(line(f"{name}: {a} H1", ar))

    # ---- Q4 ----
    print("\n== Q4. 'APPROVED' ON THIS PAGE = the row's status is approved, executed or closed ==")
    for st, n in Counter(r["status"] for r in R).most_common():
        rows = [r for r in L if r["status"] == st]
        print(f"   status {st or '(blank)':<10} n {n:>5} | page: {show(cell([r['x']['15m', 'stored'] for r in rows]))} | entry touched on candles {sum(1 for r in rows if r['x']['15m', 'stored']['entry_touched']):>5}"
              f" | EA's last word: " + ", ".join(f"{k or '(none)'} {v}" for k, v in Counter(r["plan_status"] for r in rows).most_common(4)))
    ap, na = [r for r in L if r["status"] in APPROVED], [r for r in L if r["status"] not in APPROVED]
    print(line("APPROVED (EA says filled)", ap))
    print(line("NOT APPROVED", na))
    for k in kinds:
        print(line(f"   {k}: approved", [r for r in ap if r["kind"] == k]))
        print(line(f"   {k}: not approved", [r for r in na if r["kind"] == k]))
    when = defaultdict(list)
    for r in na:
        x = r["x"]["15m", "stored"]
        if x["candle_outcome"] not in ("TP1", "SL"):
            continue
        t = x["bars"][x["fill"]].ts
        if r["last"] is None:
            when["EA gave no time"].append(x)
        elif t >= r["last"]:
            when["candle fill AFTER the EA's last word (order already gone or never placed)"].append(x)
        elif t + timedelta(minutes=15) <= r["last"]:
            when["candle fill BEFORE the EA's last word"].append(x)
        else:
            when["same 15m bar as the EA's last word"].append(x)
    print("   not-approved rows the page counts as decided - when did the candles 'fill' them?")
    for name, xs in sorted(when.items(), key=lambda kv: -len(kv[1])):
        print(f"      {name:<76} {show(cell(xs))}")

    # ---- feeds and self-checks ----
    print("\n== FEEDS AND SELF-CHECKS ==")
    for sym in syms:
        for tf, _ in TFS:
            f = feed[sym, tf]
            print(f"   {sym:<10} {tf:>3} closed bars {len(f):>6}" + (f" | {f[0].ts if tf != '15m' else aware(f[0].ts):%d %b %H:%M} -> {f[-1].ts if tf != '15m' else aware(f[-1].ts):%d %b %H:%M} UTC" if f else " | NONE"))
    print("   this block's replay against the page's own, row by row: " + ("SAME on every row" if not MISMATCH else " | ".join(f"{k}: {v}" for k, v in MISMATCH.items())))
    names = ("shared_signal_ids", "trade_links", "snapshot_cadence", "sweeper_memory", "signal_arms")
    for c in db.query(EngineeringCheck).filter(EngineeringCheck.name.in_(names)).order_by(EngineeringCheck.name).all():
        print(f"   check {c.status} | {c.name} | {(c.detail or '')[:200]}")
    print(f"== HC1 done in {time.time() - T0:.0f} s - nothing was written ==")
finally:
    db.rollback()
    db.close()
PY
```

**What it hides:** one whole-hour shift is applied to every NQ row; H1 is the platform's rule, not the EA's; the
under-100 mark is on decided trades; no spread or costs; the EA's net R is not shown (it states none).

