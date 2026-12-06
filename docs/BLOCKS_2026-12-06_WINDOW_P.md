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
