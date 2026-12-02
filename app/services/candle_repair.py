"""v5.244 — the candle WINDOW REPAIR: one symbol, one timeframe, one closed past window, set to what MT5 holds.

WHY (2 Dec 2026, `agents/mt5_reporter/mt5_compare.py` against the terminal). In the weeks where the US and the
EU clocks disagree the platform's 1m / 5m / 15m / 30m bars are stamped one hour late — IN PLACE of the bar that
belongs at that time — and the 1h series carries stray extra bars in the closed hour. Prices are never wrong;
4h and 1d are clean. Because the candle key is (symbol, tf, ts), a re-push cannot fix it: the right bars
overwrite the rows they collide with and the tail of the late series stays behind as rows MT5 never had.

WHAT. The caller sends the AUTHORITATIVE set of bars for [from_ts, to_ts] (bar OPEN times, UTC, both
inclusive). The plan sorts the platform's rows of that window into identical / overwrite (same ts, other
values) / insert (missing) / remove (a ts the set does not hold). DRY RUN by default. An apply archives every
row it will overwrite or remove into `quarantined_rows` (whole row, append-only), then writes, then reads the
window back and refuses to commit unless it now equals the set. Nothing is deleted for good:
`scripts/quarantine_seed.py --restore <batch>` puts a batch back through `restore_batch` below.

WHAT IT REFUSES, each with a sentence and with nothing changed: a timeframe outside 1m..1h; a window over 31
days, or reaching into the last 48 hours (the live edge is the reporter's); a bar outside the window, off the
timeframe's grid, twice in the set, or whose values cannot be a bar; a set smaller than 80 % of what the
platform holds there (an MT5 history that does not reach the window must not wipe it); an apply with no
actor; an apply with no fresh backup where the app can see it (`backup_gate.check_dump`, the quarantine
tool's own test).

It moves candles only. It dispatches nothing and reads no signal.
"""
from __future__ import annotations

import math
import re
import secrets
from datetime import datetime, timezone

from sqlalchemy import delete, insert, select, update

from app.models.platform import QuarantinedRow
from app.models.trading import Candle
from app.models.user import AuditLog
from app.services.backup_gate import DEFAULT_MAX_AGE_H, check_dump

RULE = "candle-repair-v1"
TOOL = "api:candles/repair"
REPAIR_TFS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600}
MAX_WINDOW_S = 31 * 86400
LIVE_EDGE_S = 48 * 3600
MIN_SHARE = 0.8                    # the set must be at least this share of the platform's rows in the window
MAX_BARS = 50_000                  # 31 days of 1m is 44,640
EXAMPLES = 5
BATCH_RE = re.compile(r"candle-repair-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}")
BATCH_PREFIX = "candle-repair-"
T = Candle.__table__
U = timezone.utc


class Refused(Exception):
    """The request is not acted on; the message is the sentence for the caller."""


class Failed(Exception):
    """A check inside the transaction did not hold: the caller rolls back."""


def new_batch(now: datetime | None = None) -> str:
    return f"{BATCH_PREFIX}{(now or datetime.now(U)):%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


def _epoch(ts) -> int:
    if ts.tzinfo is None:                                   # sqlite hands naive UTC back
        ts = ts.replace(tzinfo=U)
    return int(ts.timestamp())


def _dt(epoch: int) -> datetime:
    return datetime.fromtimestamp(int(epoch), tz=U)


def _iso(epoch: int) -> str:
    return _dt(epoch).strftime("%Y-%m-%d %H:%M:%S")


def _same(a: float, b: float) -> bool:
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12)


def _snapshot(row: dict) -> dict:
    """The whole candle row as JSON (the shape `quarantine_seed.snapshot` writes): datetimes as ISO text."""
    out = {}
    for c in T.columns:
        v = row[c.name]
        out[c.name] = v.isoformat() if isinstance(v, datetime) else v
    return out


def _window_rows(db, symbol: str, tf: str, lo: int, hi: int, lock: bool = False) -> list[dict]:
    q = (select(T).where(T.c.symbol == symbol, T.c.tf == tf, T.c.ts >= _dt(lo), T.c.ts <= _dt(hi))
         .order_by(T.c.ts))
    if lock:
        q = q.with_for_update()
    return [dict(r) for r in db.execute(q).mappings()]


def _parse_bars(tf: str, lo: int, hi: int, bars: list) -> dict:
    """{epoch: (o, h, l, c, v)} or Refused. Every bar must be a bar: one bad one refuses the whole set, because
    the set is authoritative and a set with a hole in it would remove the platform's row at that time."""
    from app.routers.webhooks import _bar_fault

    period = REPAIR_TFS[tf]
    out: dict = {}
    for i, b in enumerate(bars):
        try:
            ts = b["ts"]
            if isinstance(ts, bool) or not isinstance(ts, (int, float)) or ts != int(ts):
                raise ValueError
            ts = int(ts)
            o, h, l, c = (float(b[k]) for k in ("o", "h", "l", "c"))
            v = float(b.get("v", 0) or 0)
        except (KeyError, TypeError, ValueError):
            raise Refused(f"bar {i} is not readable: each bar is {{ts (UTC epoch seconds), o, h, l, c, v}}")
        if not lo <= ts <= hi:
            raise Refused(f"bar {i} ({_iso(ts)} UTC) is outside the window {_iso(lo)} .. {_iso(hi)} UTC")
        if ts % period:
            raise Refused(f"bar {i} ({_iso(ts)} UTC) is not on the {tf} grid")
        if ts in out:
            raise Refused(f"bar {i} ({_iso(ts)} UTC) is in the set twice")
        fault = _bar_fault(o, h, l, c, {"v": v})
        if fault:
            raise Refused(f"bar {i} ({_iso(ts)} UTC) cannot be a bar: {fault}")
        out[ts] = (o, h, l, c, v)
    return out


def build_plan(db, symbol: str, tf: str, from_ts, to_ts, bars: list, now: datetime | None = None,
               lock: bool = False) -> dict:
    """The plan for one window, or Refused. Reads only."""
    from app.routers.webhooks import canonical_symbol

    now = now or datetime.now(U)
    if not (symbol or "").strip():
        raise Refused("symbol is required")
    symbol = canonical_symbol(symbol.strip())
    tf = (tf or "").strip().lower()
    if tf not in REPAIR_TFS:
        raise Refused(f"timeframe '{tf}' is not repaired here: only {', '.join(REPAIR_TFS)} "
                      "(4h and 1d sit on a seasonal grid and were found clean)")
    try:
        lo, hi = int(from_ts), int(to_ts)
    except (TypeError, ValueError):
        raise Refused("from_ts and to_ts are UTC epoch seconds")
    if hi < lo:
        raise Refused("to_ts is before from_ts")
    if hi - lo > MAX_WINDOW_S:
        raise Refused(f"the window is {(hi - lo) / 86400:.1f} days; at most 31 days are repaired in one request")
    if hi + REPAIR_TFS[tf] > now.timestamp() - LIVE_EDGE_S:
        raise Refused(f"the window ends {_iso(hi)} UTC, inside the last 48 hours: the live edge is the "
                      "reporter's, and a repair never touches it")
    if not isinstance(bars, list):
        raise Refused("bars is a list")
    if len(bars) > MAX_BARS:
        raise Refused(f"{len(bars)} bars in one request; at most {MAX_BARS}")
    want = _parse_bars(tf, lo, hi, bars)

    held = _window_rows(db, symbol, tf, lo, hi, lock=lock)
    if held and len(want) < MIN_SHARE * len(held):
        raise Refused(f"the set holds {len(want)} bar(s) and the platform holds {len(held)} in this window: "
                      f"under {MIN_SHARE:.0%}, which is what an MT5 history that does not reach the window "
                      "looks like. Nothing is removed on that evidence")
    by_ts = {_epoch(r["ts"]): r for r in held}
    identical, overwrite, remove = [], [], []
    for ts, r in by_ts.items():
        if ts not in want:
            remove.append(ts)
            continue
        o, h, l, c, v = want[ts]
        same = (_same(r["open"], o) and _same(r["high"], h) and _same(r["low"], l) and _same(r["close"], c)
                and _same(r["volume"] or 0, v))
        (identical if same else overwrite).append(ts)
    missing = sorted(ts for ts in want if ts not in by_ts)

    def show(ts_list, with_new=False):
        out = []
        for ts in sorted(ts_list)[:EXAMPLES]:
            item = {"ts": _dt(ts).isoformat()}
            if ts in by_ts:
                r = by_ts[ts]
                item["platform"] = {"o": r["open"], "h": r["high"], "l": r["low"], "c": r["close"],
                                    "v": r["volume"], "source": r["source"]}
            if with_new and ts in want:
                item["set"] = dict(zip("ohlcv", want[ts]))
            out.append(item)
        return out

    return {"rule": RULE, "symbol": symbol, "tf": tf, "from": _dt(lo).isoformat(), "to": _dt(hi).isoformat(),
            "bars_sent": len(want), "platform_rows": len(held), "identical": len(identical),
            "would_overwrite": len(overwrite), "would_insert": len(missing), "would_remove": len(remove),
            "examples": {"overwrite": show(overwrite, True), "insert": show(missing, True),
                         "remove": show(remove)},
            "_lo": lo, "_hi": hi, "_want": want, "_by_ts": by_ts, "_overwrite": sorted(overwrite),
            "_missing": missing, "_remove": sorted(remove)}


def public(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if not k.startswith("_")}


def apply(db, plan: dict, actor: str, source: str = "", batch: str = "", backup: str = "") -> dict:
    """Archive, write, read back — in the caller's transaction. Raises Failed; the caller rolls back."""
    batch = batch or new_batch()
    symbol, tf, want, by_ts = plan["symbol"], plan["tf"], plan["_want"], plan["_by_ts"]
    touched = plan["_overwrite"] + plan["_remove"]
    reason = f"{RULE}: {symbol} {tf} {plan['from']} .. {plan['to']} set to the sender's bars"
    now = datetime.now(U)
    snaps = {by_ts[ts]["id"]: _snapshot(by_ts[ts]) for ts in touched}
    kinds = {by_ts[ts]["id"]: "overwritten" for ts in plan["_overwrite"]}
    kinds.update({by_ts[ts]["id"]: "removed" for ts in plan["_remove"]})
    rows = [{"batch": batch, "source_table": T.name, "source_pk": pk, "row": snap,
             "reason": f"{reason} ({kinds[pk]})", "quarantined_at": now, "actor": actor}
            for pk, snap in snaps.items()]
    for i in range(0, len(rows), 500):
        db.execute(insert(QuarantinedRow.__table__), rows[i:i + 500])
    db.flush()

    for ts in plan["_overwrite"]:
        o, h, l, c, v = want[ts]
        vals = {"open": o, "high": h, "low": l, "close": c, "volume": v}
        if source:
            vals["source"] = source
        db.execute(update(T).where(T.c.id == by_ts[ts]["id"]).values(**vals))
    pks = [by_ts[ts]["id"] for ts in plan["_remove"]]
    gone = 0
    for i in range(0, len(pks), 500):
        gone += db.execute(delete(T).where(T.c.id.in_(pks[i:i + 500]))).rowcount
    if gone != len(pks):
        raise Failed(f"removing {len(pks)} row(s) removed {gone}")
    new = [{"symbol": symbol, "tf": tf, "ts": _dt(ts), "open": want[ts][0], "high": want[ts][1],
            "low": want[ts][2], "close": want[ts][3], "volume": want[ts][4], "source": source or ""}
           for ts in plan["_missing"]]
    for i in range(0, len(new), 500):
        db.execute(insert(T), new[i:i + 500])
    db.flush()

    # (a) the archive holds exactly the rows that were changed or removed, whole
    qt = QuarantinedRow.__table__
    kept, spks = {}, sorted(snaps)
    for i in range(0, len(spks), 500):
        for q in db.execute(select(qt.c.source_pk, qt.c.row).where(
                qt.c.batch == batch, qt.c.source_table == T.name, qt.c.source_pk.in_(spks[i:i + 500]))):
            kept[q.source_pk] = q.row
    if kept != snaps:
        raise Failed(f"check (a): the archive holds {len(kept)} of the {len(snaps)} row(s) changed or removed")
    # (b) the window now IS the set: what the receiver stored, read back from the table
    after = {_epoch(r["ts"]): r for r in _window_rows(db, symbol, tf, plan["_lo"], plan["_hi"])}
    off = [ts for ts in want if ts not in after or not all(
        _same(a, b) for a, b in zip((after[ts]["open"], after[ts]["high"], after[ts]["low"], after[ts]["close"],
                                     after[ts]["volume"] or 0), want[ts]))]
    if set(after) != set(want) or off:
        raise Failed(f"check (b): after the write the window holds {len(after)} row(s), the set is {len(want)}, "
                     f"and {len(off)} differ")

    db.add(AuditLog(actor=actor, action="candle_repair",
                    detail=f"batch {batch} via {TOOL}: {symbol} {tf} {plan['from']} .. {plan['to']}: "
                           f"overwritten {len(plan['_overwrite'])} removed {len(pks)} inserted {len(new)} "
                           f"identical {plan['identical']}; backup {backup or '(none named)'}; source "
                           f"{source or '(unchanged)'}; restore with scripts.quarantine_seed --restore {batch}"))
    db.flush()
    return {"batch": batch, "archived": len(snaps), "overwritten": len(plan["_overwrite"]), "removed": len(pks),
            "inserted": len(new), "stored_rows": len(after), "stored_identical_to_set": len(want) - len(off)}


BACKUP_DIR = "/backups"


def check_backup(backup_file: str, max_age_h: float = DEFAULT_MAX_AGE_H) -> tuple[bool, str]:
    """The quarantine tool's own gate, from inside the app. The app container sees the host's ./backups as
    /backups (read-only); a file NAME is read there and nothing outside that folder is looked at."""
    import os

    name = (backup_file or "").strip()
    if name.startswith(BACKUP_DIR + "/"):
        name = name[len(BACKUP_DIR) + 1:]
    if not name:
        return check_dump("", max_age_h)
    if os.path.basename(name) != name or name.startswith("."):
        return False, f"REFUSED: backup_file is a file name inside {BACKUP_DIR}, not a path ({name[:80]})."
    return check_dump(os.path.join(BACKUP_DIR, name), max_age_h)


# ------------------------------------------------------------------------------------------------ restore
def restore_batch(db, batch: str, applying: bool, actor: str, dump_file: str, max_age_h: float,
                  say=print) -> int:
    """Put a candle-repair batch back, BY KEY (symbol, tf, ts): a removed row is inserted again, an
    overwritten row gets its old values. The archived id is kept where the database still has it free (SQLite
    hands a deleted id to the next insert; Postgres does not). Rows the repair INSERTED are left where they
    are — they were never in the archive; each is a bar the sender held at a time the platform had none.
    Called by `scripts/quarantine_seed.py --restore`; exit codes as there (0 done or dry, 2 refused, 1 failed)."""
    from sqlalchemy.exc import SQLAlchemyError

    held = db.execute(select(QuarantinedRow).where(QuarantinedRow.batch == batch)
                      .order_by(QuarantinedRow.id)).scalars().all()
    say(f"CANDLE REPAIR — RESTORE batch {batch} · {'APPLY' if applying else 'DRY RUN (nothing changes)'}")
    if not held:
        say(f"\nREFUSED: `quarantined_rows` holds no batch {batch!r}. Nothing was changed.")
        return 2
    other = sorted({q.source_table for q in held} - {T.name})
    if other:
        say(f"\nREFUSED: the batch holds rows of table(s) {other}; a candle-repair batch holds candles only. "
            "Nothing was changed.")
        return 2

    def live_at(snap):
        sym, tf, ts = _key(snap)
        r = db.execute(select(T).where(T.c.symbol == sym, T.c.tf == tf, T.c.ts == _dt(ts))).mappings().first()
        return dict(r) if r else None

    back_in, revert, taken, already = [], [], [], 0
    for q in held:
        live = live_at(q.row)
        if live is None:
            back_in.append(q)
        elif _values(_snapshot(live)) == _values(q.row):
            already += 1
        elif q.reason.endswith("(removed)"):
            sym, tf, ts = _key(q.row)
            taken.append(f"{sym} {tf} {_iso(ts)} (row {live['id']})")
        else:
            revert.append((q, live["id"]))
    say(f"\nROWS in the batch: {len(held)} candle(s) · to insert again (removed by the repair) {len(back_in)} · "
        f"to return to their old values (overwritten) {len(revert)} · already as archived {already}")
    say("Rows the repair inserted are not in the archive and stay: the audit log entry `candle_repair` of this "
        "batch says how many.")
    if taken:
        say(f"\nREFUSED: {len(taken)} removed row(s) cannot be put back — their time is held by another row now: "
            + "; ".join(taken[:5]) + ". Nothing was changed.")
        return 2
    if not back_in and not revert:
        say("\nNOTHING TO RESTORE — every archived row is in the live table as archived. Nothing was changed.")
        return 0
    if not applying:
        say(f"\nDRY RUN — nothing was changed. To restore: --restore {batch} --apply --yes --actor <your name> "
            "--dump-file /backups/<fresh backup>.")
        return 0
    ok, said = check_dump(dump_file, max_age_h)
    if not ok:
        say(f"\n{said} Nothing was changed.")
        return 2
    say(f"\n{said}")
    try:
        for q, live_id in revert:
            vals = _unsnapshot(q.row)
            vals.pop("id")
            db.execute(update(T).where(T.c.id == live_id).values(**vals))
        for q in back_in:
            vals = _unsnapshot(q.row)
            if db.execute(select(T.c.id).where(T.c.id == vals["id"])).first():
                vals.pop("id")                              # the id went to another row since; a new one is given
            db.execute(insert(T).values(**vals))
        db.flush()
        bad = [q.source_pk for q in held if (lambda r: r is None or _values(_snapshot(r)) != _values(q.row))(
            live_at(q.row))]
        if bad:
            raise Failed(f"{len(bad)} restored candle(s) do not read back equal to the archive (ids {bad[:10]})")
        db.add(AuditLog(actor=actor, action="candle_repair_restore",
                        detail=f"batch {batch} via script:quarantine_seed: inserted again {len(back_in)}, "
                               f"returned to old values {len(revert)}; the archive rows are kept"))
        db.commit()
    except (Failed, SQLAlchemyError) as exc:
        db.rollback()
        say(f"\nFAILED AND ROLLED BACK: {exc}\nNothing was changed.")
        return 1
    say(f"\nDONE — batch {batch}: {len(back_in)} candle(s) inserted again, {len(revert)} returned to their old "
        "values. The archive rows are kept (append-only).")
    return 0


def _key(snap: dict) -> tuple:
    return snap["symbol"], snap["tf"], _epoch(datetime.fromisoformat(snap["ts"]))


def _values(snap: dict) -> tuple:
    """A snapshot without its id and with its time as an epoch (SQLite reads a stamp back naive)."""
    return tuple((k, _epoch(datetime.fromisoformat(v)) if k == "ts" else v)
                 for k, v in sorted(snap.items()) if k != "id")


def _unsnapshot(snap: dict) -> dict:
    unknown = sorted(set(snap) - {c.name for c in T.columns})
    if unknown:
        raise Failed(f"the archived candle row has column(s) {unknown} the live table does not have")
    out = dict(snap)
    ts = datetime.fromisoformat(out["ts"])
    out["ts"] = ts if ts.tzinfo else ts.replace(tzinfo=U)
    return out
