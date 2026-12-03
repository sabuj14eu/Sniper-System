"""v5.244 — the candle WINDOW REPAIR (`services/candle_repair.py`, POST /api/v1/market/candles/repair,
`agents/mt5_reporter/mt5_repair.py`, `scripts/quarantine_seed.py --restore candle-repair-…`).

WHY. `mt5_compare.py` against the terminal (2 Dec 2026): in the weeks where the US and the EU clocks disagree
the platform's 1m..30m bars are stamped one hour late IN PLACE of the right bar, and 1h carries stray extra
bars in the closed hour. A re-push overwrites the collisions and leaves the late tail behind.

Pinned here:
- a dry run changes nothing and says what an apply would do;
- an apply sets the window to the sender's bars (in-place rows overwritten, the tail removed, missing bars
  inserted), archives exactly the rows it changed or removed, and answers what is stored;
- every refusal, each with nothing changed;
- a restore puts the archived rows back, dry run by default;
- the Windows tool makes no trading call and no MT5 call outside the comparison's read-only set, sends nothing
  but the comparison's GET and one POST to the repair route, and writes only with --apply --yes --actor
  --backup-file.

Every row here lives under the symbols ZZREPAIR* and its own batches; the module removes its candles afterwards
(the archive rows stay: `quarantined_rows` is append-only by rule).
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
import time
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = ROOT / "agents" / "mt5_reporter"
REPAIR_PATH = AGENT_DIR / "mt5_repair.py"
U = timezone.utc
H = 3600
LO = int(datetime(2026, 10, 26, tzinfo=U).timestamp())          # a Monday in a clock-mismatch week
ROUTE = "/api/v1/market/candles/repair"


def _vals(ts: int) -> tuple:
    o = 100.0 + (ts // 900) % 977 * 0.25
    return o, o + 2.0, o - 2.0, o + 0.5, float(10 + ts // 900 % 13)


def _bars(first: int, n: int, period: int = 900) -> list:
    return [dict(zip(("ts", "o", "h", "l", "c", "v"), (first + i * period,) + _vals(first + i * period)))
            for i in range(n)]


def _seed(symbol: str, tf: str, bars: list, shift: int = 0, source: str = "mt5:old") -> None:
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        for b in bars:
            db.add(Candle(symbol=symbol, tf=tf, ts=datetime.fromtimestamp(b["ts"] + shift, tz=U), open=b["o"],
                          high=b["h"], low=b["l"], close=b["c"], volume=b["v"], spread=1.5, source=source))
        db.commit()
    finally:
        db.close()


def _held(symbol: str, tf: str = "15m") -> dict:
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        out = {}
        for r in db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf).all():
            ts = r.ts if r.ts.tzinfo else r.ts.replace(tzinfo=U)
            out[int(ts.timestamp())] = (r.id, r.open, r.high, r.low, r.close, r.volume, r.spread, r.source)
        return out
    finally:
        db.close()


def _archive(batch: str) -> list:
    from app.database import SessionLocal
    from app.models.platform import QuarantinedRow

    db = SessionLocal()
    try:
        return [(q.source_table, q.source_pk, q.row, q.reason, q.actor)
                for q in db.query(QuarantinedRow).filter(QuarantinedRow.batch == batch).all()]
    finally:
        db.close()


def _audit(action: str, needle: str) -> int:
    from app.database import SessionLocal
    from app.models.user import AuditLog

    db = SessionLocal()
    try:
        return db.query(AuditLog).filter(AuditLog.action == action, AuditLog.detail.contains(needle)).count()
    finally:
        db.close()


@pytest.fixture(scope="module")
def api(user_client, admin_client):
    # an apply needs an ADMIN's key (a repair rewrites shared history); the plain user's write key is kept
    # for the refusal test
    r = admin_client.post("/api-access/keys/new", data={"label": "repair-5244", "permissions": "write"},
                          follow_redirects=False)
    write = {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    r = user_client.post("/api-access/keys/new", data={"label": "repair-5244-ro", "permissions": "read"},
                         follow_redirects=False)
    read = {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    yield write, read
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        db.query(Candle).filter(Candle.symbol.like("ZZREPAIR%")).delete(synchronize_session=False)
        # the keys made here go too: an admin holding a write key changes what the key-rotation test
        # (test_security_pass_599) sees as "the first user with a write key"
        from app.models.platform import ApiKey

        db.query(ApiKey).filter(ApiKey.label.like("repair-5244%")).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


@pytest.fixture
def backups(tmp_path, monkeypatch):
    """A folder the app reads as /backups, holding one fresh, real-sized dump."""
    from app.services import candle_repair as cr

    monkeypatch.setattr(cr, "BACKUP_DIR", str(tmp_path))
    (tmp_path / "fresh.sql.gz").write_bytes(b"x" * 20_000)
    old = tmp_path / "old.sql.gz"
    old.write_bytes(b"x" * 20_000)
    os.utime(old, (time.time() - 9 * H, time.time() - 9 * H))
    (tmp_path / "tiny.sql.gz").write_bytes(b"x" * 10)
    return tmp_path


def _post(user_client, headers, **body):
    r = user_client.post(ROUTE, json=body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _shifted(symbol: str, n: int = 96):
    """MT5 holds n 15m bars from LO; the platform holds each of them one hour LATE."""
    true = _bars(LO, n)
    _seed(symbol, "15m", true, shift=H)
    return true


# ------------------------------------------------------------------------------------------- the route
def test_a_dry_run_says_what_it_would_do_and_changes_nothing(user_client, api):
    write, _ro = api
    true = _shifted("ZZREPAIRA")
    before = _held("ZZREPAIRA")
    body = _post(user_client, write, symbol="ZZREPAIRA", tf="15m", from_ts=LO, to_ts=LO + 96 * 900 + H,
                 bars=true)                                               # dry_run is the default
    assert body["ok"] is True and body["applied"] is False and body["dry_run"] is True
    assert body["platform_rows"] == 96 and body["bars_sent"] == 96
    # the first hour has no platform row (insert 4); the last hour of the late series is the tail (remove 4);
    # the 92 in between hold the bar of an hour earlier (overwrite)
    assert (body["identical"], body["would_overwrite"], body["would_insert"], body["would_remove"]) == (0, 92, 4, 4)
    assert len(body["examples"]["overwrite"]) == 5 and len(body["examples"]["insert"]) == 4
    assert body["examples"]["overwrite"][0]["platform"]["o"] != body["examples"]["overwrite"][0]["set"]["o"]
    assert "set" not in body["examples"]["remove"][0]
    assert "batch" not in body and "_want" not in body
    assert _held("ZZREPAIRA") == before


def test_an_apply_sets_the_window_to_the_bars_and_archives_exactly_what_it_changed(user_client, api, backups):
    write, _ro = api
    true = _shifted("ZZREPAIRB")
    outside = _bars(LO + 200 * 900, 3)                                    # after the window: never touched
    _seed("ZZREPAIRB", "15m", outside)
    _seed("ZZREPAIRB", "1h", _bars(LO, 5, H))                             # another timeframe: never touched
    before = _held("ZZREPAIRB")
    body = _post(user_client, write, symbol="zzrepairb", tf="15m", from_ts=LO, to_ts=LO + 96 * 900 + H, bars=true,
                 dry_run=False, actor="pytest-5244", backup_file="fresh.sql.gz", source="mt5:52834417")
    assert body["ok"] is True and body["applied"] is True, body
    assert (body["overwritten"], body["removed"], body["inserted"], body["archived"]) == (92, 4, 4, 96)
    assert body["stored_rows"] == 96 and body["stored_identical_to_set"] == 96
    assert body["backup"].startswith("backup accepted")
    batch = body["batch"]
    assert re.fullmatch(r"candle-repair-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}", batch)

    after = _held("ZZREPAIRB")
    for b in true:                                                        # the window IS the set now
        row = after[b["ts"]]
        assert row[1:6] == (b["o"], b["h"], b["l"], b["c"], b["v"])
    in_window = {ts for ts in after if LO <= ts <= LO + 96 * 900 + H}
    assert in_window == {b["ts"] for b in true}
    for b in outside:
        assert after[b["ts"]] == before[b["ts"]]
    assert _held("ZZREPAIRB", "1h") and len(_held("ZZREPAIRB", "1h")) == 5
    # an overwritten row keeps its id and its spread, and carries the sender's source; an inserted one is new
    kept_ts = true[10]["ts"]
    assert after[kept_ts][0] == before[kept_ts][0] and after[kept_ts][6] == 1.5 and after[kept_ts][7] == "mt5:52834417"
    assert after[true[0]["ts"]][0] not in {v[0] for v in before.values()}

    arch = _archive(batch)
    assert len(arch) == 96 and {a[0] for a in arch} == {"candles"} and {a[4] for a in arch} == {"pytest-5244"}
    by_pk = {v[0]: (ts, v) for ts, v in before.items()}
    for _table, pk, row, reason, _actor in arch:                          # each is the row AS IT WAS, whole
        ts, old = by_pk[pk]
        assert row["id"] == pk and row["symbol"] == "ZZREPAIRB" and row["tf"] == "15m"
        assert int(datetime.fromisoformat(row["ts"]).replace(tzinfo=U).timestamp()) == ts
        assert (row["open"], row["high"], row["low"], row["close"], row["volume"], row["spread"],
                row["source"]) == old[1:]
        assert reason.endswith("(overwritten)") or reason.endswith("(removed)")
    assert sum(1 for a in arch if a[3].endswith("(removed)")) == 4
    assert _audit("candle_repair", batch) == 1

    # a second apply of the same set has nothing to do and writes nothing
    again = _post(user_client, write, symbol="ZZREPAIRB", tf="15m", from_ts=LO, to_ts=LO + 96 * 900 + H, bars=true,
                  dry_run=False, actor="pytest-5244", backup_file="fresh.sql.gz")
    assert again["applied"] is False and again["identical"] == 96 and "already equals" in again["note"]
    assert _held("ZZREPAIRB") == after


def test_stray_extra_bars_in_the_closed_hour_are_removed_and_the_series_left_alone(user_client, api, backups):
    """The 1h picture: the series is right, and one late copy a day sits where MT5 has no bar."""
    write, _ro = api
    true = [b for b in _bars(LO, 48, H) if (b["ts"] // H) % 24 != 21]     # MT5: no bar in the 21:00 hour
    _seed("ZZREPAIRC", "1h", true)
    strays = [b for b in _bars(LO, 48, H) if (b["ts"] // H) % 24 == 21]
    _seed("ZZREPAIRC", "1h", strays)
    before = _held("ZZREPAIRC", "1h")
    body = _post(user_client, write, symbol="ZZREPAIRC", tf="1h", from_ts=LO, to_ts=LO + 48 * H, bars=true,
                 dry_run=False, actor="pytest-5244", backup_file=str(backups / "fresh.sql.gz"))
    assert body["applied"] is True
    assert (body["identical"], body["overwritten"], body["inserted"], body["removed"]) == (46, 0, 0, 2)
    after = _held("ZZREPAIRC", "1h")
    assert set(after) == {b["ts"] for b in true}
    assert all(after[ts] == before[ts] for ts in after)                   # identical rows were not rewritten
    assert len(_archive(body["batch"])) == 2


def test_one_batch_id_can_carry_several_series(user_client, api, backups):
    write, _ro = api
    batch = "candle-repair-20261203T101500Z-abc123"
    for sym in ("ZZREPAIRD", "ZZREPAIRE"):
        true = _shifted(sym, 40)
        body = _post(user_client, write, symbol=sym, tf="15m", from_ts=LO, to_ts=LO + 40 * 900 + H, bars=true,
                     dry_run=False, actor="pytest-5244", backup_file="fresh.sql.gz", batch=batch)
        assert body["applied"] is True and body["batch"] == batch and body["archived"] == 40
    arch = _archive(batch)
    assert len(arch) == 80 and {a[2]["symbol"] for a in arch} == {"ZZREPAIRD", "ZZREPAIRE"}


def test_every_refusal_changes_nothing(user_client, api, backups):
    write, read = api
    true = _shifted("ZZREPAIRF")
    before = _held("ZZREPAIRF")
    hi = LO + 96 * 900 + H
    base = dict(symbol="ZZREPAIRF", tf="15m", from_ts=LO, to_ts=hi, bars=true)

    def refused(**over):
        body = _post(user_client, write, **{**base, **over})
        assert body["ok"] is False and body["applied"] is False, body
        assert _held("ZZREPAIRF") == before
        return body["refused"]

    assert "only 1m, 5m, 15m, 30m, 1h" in refused(tf="4h")
    assert "only 1m, 5m, 15m, 30m, 1h" in refused(tf="1d")
    assert "at most 31 days" in refused(to_ts=LO + 32 * 86400)
    assert "to_ts is before from_ts" in refused(to_ts=LO - 1)
    now = int(time.time())
    recent = now // 900 * 900 - 24 * H
    assert "inside the last 48 hours" in refused(from_ts=recent - 10 * 900, to_ts=recent, bars=[])
    assert "outside the window" in refused(bars=true + _bars(hi + 900, 1))
    assert "not on the 15m grid" in refused(bars=true[:-1] + [dict(true[-1], ts=true[-1]["ts"] + 60)])
    assert "in the set twice" in refused(bars=true + [true[3]])
    assert "cannot be a bar: high_below_low" in refused(bars=true[:-1] + [dict(true[-1], h=1.0, l=2.0)])
    assert "is not readable" in refused(bars=true[:-1] + [{"ts": true[-1]["ts"], "o": 1.0}])
    assert "is not readable" in refused(bars=true[:-1] + [dict(true[-1], ts="2026-10-26T00:00:00")])
    assert "under 80%" in refused(bars=true[:70])                         # 70 of 96 held
    assert "under 80%" in refused(bars=[])                                # an empty MT5 history wipes nothing
    assert "symbol is required" in refused(symbol="  ")
    # the apply-only refusals
    assert "needs an actor" in refused(dry_run=False, backup_file="fresh.sql.gz")
    assert "needs an actor" in refused(dry_run=False, actor="   ", backup_file="fresh.sql.gz")
    assert "64 characters" in refused(dry_run=False, actor="x" * 65, backup_file="fresh.sql.gz")
    assert "not a candle-repair batch id" in refused(dry_run=False, actor="a", backup_file="fresh.sql.gz",
                                                     batch="seed-20261201T232819Z-d0edd8")
    assert "no backup" in refused(dry_run=False, actor="pytest-5244")
    assert "no backup" in refused(dry_run=False, actor="pytest-5244", backup_file="missing.sql.gz")
    assert "9.0 h old" in refused(dry_run=False, actor="pytest-5244", backup_file="old.sql.gz")
    assert "10 bytes" in refused(dry_run=False, actor="pytest-5244", backup_file="tiny.sql.gz")
    assert "not a path" in refused(dry_run=False, actor="pytest-5244", backup_file="../etc/passwd")
    assert "not a path" in refused(dry_run=False, actor="pytest-5244", backup_file="/backups/sub/fresh.sql.gz")
    # a platform with NO rows in the window is not refused by the 80 % rule (there is nothing to wipe)
    empty = _post(user_client, write, symbol="ZZREPAIRNONE", tf="15m", from_ts=LO, to_ts=hi, bars=true[:3])
    assert empty["ok"] is True and empty["platform_rows"] == 0 and empty["would_insert"] == 3
    # the key: a read-only key and no key are refused at the door
    assert user_client.post(ROUTE, json=base, headers=read).status_code == 403
    assert user_client.post(ROUTE, json=base).status_code == 401
    assert _held("ZZREPAIRF") == before and not _held("ZZREPAIRNONE")


def test_a_non_finite_value_and_a_failed_read_back_are_refused_in_the_service():
    from app.database import SessionLocal
    from app.services import candle_repair as cr

    db = SessionLocal()
    try:
        bars = _bars(LO, 4)
        with pytest.raises(cr.Refused, match="non_finite"):
            cr.build_plan(db, "ZZREPAIRG", "15m", LO, LO + H, bars[:-1] + [dict(bars[-1], c=float("nan"))])
        with pytest.raises(cr.Refused, match="non_positive"):
            cr.build_plan(db, "ZZREPAIRG", "15m", LO, LO + H, bars[:-1] + [dict(bars[-1], l=0.0)])
        with pytest.raises(cr.Refused, match="at most"):
            cr.build_plan(db, "ZZREPAIRG", "15m", LO, LO + H, [{}] * (cr.MAX_BARS + 1))
        # the live edge is measured on the caller's clock, and the END of the last bar counts
        now = datetime.fromtimestamp(LO + 49 * H, tz=U)
        with pytest.raises(cr.Refused, match="last 48 hours"):
            cr.build_plan(db, "ZZREPAIRG", "1h", LO - H, LO + H, [], now=now)
        assert cr.build_plan(db, "ZZREPAIRG", "1h", LO - H, LO, [], now=now)["platform_rows"] == 0
    finally:
        db.rollback()
        db.close()


def test_a_write_that_does_not_read_back_as_the_set_is_rolled_back(monkeypatch):
    from app.database import SessionLocal
    from app.models.platform import QuarantinedRow
    from app.services import candle_repair as cr

    true = _shifted("ZZREPAIRH", 20)
    before = _held("ZZREPAIRH")
    db = SessionLocal()
    try:
        plan = cr.build_plan(db, "ZZREPAIRH", "15m", LO, LO + 20 * 900 + H, true)
        plan["_want"][true[5]["ts"]] = (1.0, 2.0, 0.5, 1.5, 3.0)          # the write and the read-back target part
        real = cr._window_rows
        monkeypatch.setattr(cr, "_window_rows", lambda *a, **k: real(*a, **k)[:-1])
        with pytest.raises(cr.Failed, match=r"check \(b\)"):
            cr.apply(db, plan, actor="pytest-5244", batch="candle-repair-20261203T101501Z-00dead")
        db.rollback()
        assert db.query(QuarantinedRow).filter(
            QuarantinedRow.batch == "candle-repair-20261203T101501Z-00dead").count() == 0
    finally:
        db.close()
    assert _held("ZZREPAIRH") == before


# ------------------------------------------------------------------------------------------- the restore
def test_a_restore_puts_the_removed_rows_back_and_the_overwritten_rows_to_their_old_values(user_client, api, backups,
                                                                                         capsys):
    from scripts import quarantine_seed as qs

    write, _ro = api
    true = _shifted("ZZREPAIRR", 60)
    before = _held("ZZREPAIRR")
    hi = LO + 60 * 900 + H
    body = _post(user_client, write, symbol="ZZREPAIRR", tf="15m", from_ts=LO, to_ts=hi, bars=true,
                 dry_run=False, actor="pytest-5244", backup_file="fresh.sql.gz", source="mt5:52834417")
    batch = body["batch"]
    repaired = _held("ZZREPAIRR")
    assert repaired != before

    assert qs.main(["--restore", batch]) == 0                             # a dry run
    said = capsys.readouterr().out
    assert "DRY RUN" in said and "to insert again (removed by the repair) 4" in said
    assert "to return to their old values (overwritten) 56" in said and "nothing was changed" in said
    assert _held("ZZREPAIRR") == repaired

    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", "pytest-5244"]) == 2      # no backup named
    assert "REFUSED: no backup" in capsys.readouterr().out and _held("ZZREPAIRR") == repaired

    dump = str(backups / "fresh.sql.gz")
    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", "pytest-5244", "--dump-file", dump]) == 0
    assert "DONE" in capsys.readouterr().out
    after = _held("ZZREPAIRR")
    for ts, row in before.items():                                        # every old row is back, whole
        assert after[ts][1:] == row[1:]
    assert sum(1 for ts, row in before.items() if after[ts][0] == row[0]) >= 56      # the overwritten keep their id
    # the four bars the repair inserted were never in the archive: they stay, and the tool says so
    assert set(after) - set(before) == {b["ts"] for b in true[:4]}
    assert _audit("candle_repair_restore", batch) == 1 and len(_archive(batch)) == 60

    assert qs.main(["--restore", batch]) == 0                             # nothing left to do
    assert "NOTHING TO RESTORE" in capsys.readouterr().out
    assert qs.main(["--restore", "candle-repair-20200101T000000Z-ffffff"]) == 2
    assert "holds no batch" in capsys.readouterr().out


def test_a_restore_refuses_when_a_removed_rows_time_is_taken(user_client, api, backups, capsys):
    from scripts import quarantine_seed as qs

    write, _ro = api
    true = _shifted("ZZREPAIRS", 20)
    hi = LO + 20 * 900 + H
    body = _post(user_client, write, symbol="ZZREPAIRS", tf="15m", from_ts=LO, to_ts=hi, bars=true,
                 dry_run=False, actor="pytest-5244", backup_file="fresh.sql.gz")
    removed_ts = LO + 20 * 900                                            # the first bar of the removed tail
    _seed("ZZREPAIRS", "15m", [dict(true[0], ts=removed_ts)], source="mt5:later")
    now = _held("ZZREPAIRS")
    dump = str(backups / "fresh.sql.gz")
    assert qs.main(["--restore", body["batch"], "--apply", "--yes", "--actor", "p", "--dump-file", dump]) == 2
    assert "held by another row now" in capsys.readouterr().out
    assert _held("ZZREPAIRS") == now


# ------------------------------------------------------------------------------------- the Windows tool
def test_the_tool_holds_no_trading_call_and_one_post():
    src = REPAIR_PATH.read_text(encoding="utf-8")
    for word in ("order_" + "send", "order_" + "check", "order_" + "calc", "positions_" + "get",
                 "orders_" + "get", "history_", "symbol_" + "select", "market_book", "login="):
        assert word not in src, word
    for verb in ("put", "patch", "delete", "request", "get"):
        assert not re.search(r"session_http\.%s\s*\(" % verb, src), verb
    assert len(re.findall(r"\.post\s*\(", src)) == 1 and "rep.session_http.post(rep.PLATFORM_URL + REPAIR_PATH" in src
    # every call it makes on the terminal is one of the comparison's read-only set
    allowed = {"initialize", "shutdown", "terminal_info", "account_info", "symbol_info", "symbol_info_tick",
               "copy_rates_from_pos", "copy_rates_from", "copy_rates_range", "last_error"}
    used = set(re.findall(r"\b(?:mt5|attach)\.([a-z_0-9]+)\s*\(", src))
    assert used == {"initialize", "shutdown", "account_info", "last_error", "copy_rates_from"} and used <= allowed
    assert max(src.encode("utf-8")) < 128                                 # plain ASCII, like the comparison


def test_the_tool_is_served_with_the_hash_of_its_own_bytes(client):
    r = client.get("/downloads/mt5-repair.py")
    assert r.status_code == 200 and "mt5_repair.py" in r.headers.get("content-disposition", "")
    h = client.get("/downloads/mt5-repair.py.sha256")
    assert h.status_code == 200
    assert h.text.strip() == hashlib.sha256(r.content).hexdigest() == hashlib.sha256(
        REPAIR_PATH.read_bytes()).hexdigest()


KEY = "bb_THIS_KEY_MUST_NEVER_BE_PRINTED_5244"
NOW = int(datetime(2026, 11, 25, 12, 0, 30, tzinfo=U).timestamp())
WLO = int(datetime(2026, 11, 9, tzinfo=U).timestamp())                   # the window the tool is asked for
WHI = int(datetime(2026, 11, 11, tzinfo=U).timestamp()) - 1              # --from 2026-11-09 --to 2026-11-10


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class _Box:
    """A fake terminal and a fake platform for the tool: MT5 holds `mt5[(symbol, tf)]` (UTC epoch -> row),
    the platform's GET answers `platform[(canon, tf)]`, and every POST is recorded and answered by `answer`."""

    def __init__(self, rep):
        self.rep, self.mt5, self.platform, self.posts, self.calls = rep, {}, {}, [], []
        self.answer = lambda payload: {"ok": True, "applied": False, "dry_run": payload["dry_run"],
                                       "platform_rows": 9, "identical": 1, "would_overwrite": 5,
                                       "would_insert": 2, "would_remove": 3}

    def module(self):
        m = types.ModuleType("MetaTrader5")
        tfs = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
        for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                        ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
            setattr(m, nm, val)
        name = {v: k for k, v in tfs.items()}

        def in_range(symbol, tf_const, d1, d2):
            self.calls.append("copy_rates_range")
            rows = []
            for utc, v in sorted(self.mt5.get((symbol, name[tf_const]), {}).items()):
                raw = utc + self.rep.calendar_offset_s(utc)
                if d1.timestamp() <= raw <= d2.timestamp():
                    rows.append(dict(v, time=raw))
            return rows or None

        def from_date(symbol, tf_const, d, count):
            self.calls.append("copy_rates_from")
            rows = []
            for utc, v in sorted(self.mt5.get((symbol, name[tf_const]), {}).items()):
                raw = utc + self.rep.calendar_offset_s(utc)
                if raw <= d.timestamp():
                    rows.append(dict(v, time=raw))
            return rows[-count:] or None

        def note(nm, value):
            def call(*a, **k):
                self.calls.append(nm)
                return value
            return call

        m.initialize = note("initialize", True)
        m.shutdown = note("shutdown", None)
        m.last_error = note("last_error", (1, "Success"))
        m.account_info = note("account_info", _Obj(login=52834417, server="Demo-Server", trade_mode=0))
        m.copy_rates_range = in_range
        m.copy_rates_from = from_date
        return m

    def fill(self, symbol, canon, tf, first, n, period, platform=True):
        m = self.mt5.setdefault((symbol, tf), {})
        p = self.platform.setdefault((canon, tf), {})
        for i in range(n):
            utc = first + i * period
            o, h, l, c, v = _vals(utc)
            m[utc] = {"open": o, "high": h, "low": l, "close": c, "tick_volume": v, "spread": 12.0}
            if platform:
                p[utc + H] = {"open": o, "high": h, "low": l, "close": c, "tick_volume": v, "source": "mt5:old"}

    def get(self, url, params=None, timeout=None):
        rows = self.platform.get((params["symbol"], params["tf"]), {})
        body = {"symbol": params["symbol"], "tf": params["tf"]}
        if params.get("before"):
            cut = datetime.fromisoformat(params["before"]).timestamp()
            rows = {t: r for t, r in rows.items() if t < cut}
            body["before"] = params["before"]
        keep = sorted(rows)[-int(params["n"]):]
        body["candles"] = [dict(rows[t], ts=datetime.fromtimestamp(t, tz=U).isoformat()) for t in keep]
        return _Resp(200, body)

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        reply = self.answer(json)
        return reply if isinstance(reply, _Resp) else _Resp(200, reply)


@pytest.fixture
def tool(monkeypatch):
    """(repair module, compare module, box). The reporter is loaded by its own name over a fake MetaTrader5,
    as `tests/test_mt5_compare_5242.py` loads it."""
    from tests.test_mt5_compare_5242 import _stub_requests

    monkeypatch.setenv("BB_API_KEY", KEY)
    monkeypatch.setenv("BB_PLATFORM_URL", "https://platform.test")
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", "XAUUSD,BTCUSD")
    monkeypatch.setenv("BB_CANDLE_TFS", "1m,15m,1h")
    for k in ("BB_BROKER_UTC_OFFSET", "BB_BROKER_TZ", "BB_BROKER_TZ_SHIFT_H", "BB_MT5_PATH", "BB_LAST_BAR_GRACE_S"):
        monkeypatch.delenv(k, raising=False)
    stub = types.ModuleType("MetaTrader5")
    for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                    ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
        setattr(stub, nm, val)
    monkeypatch.setitem(sys.modules, "MetaTrader5", stub)
    if "requests" not in sys.modules:
        try:
            import requests  # noqa: F401
        except ImportError:
            monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("mt5_reporter", AGENT_DIR / "mt5_reporter.py")
    rep = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "mt5_reporter", rep)
    spec.loader.exec_module(rep)
    rep.time = types.SimpleNamespace(time=lambda: float(NOW), sleep=lambda s: None, monotonic=lambda: 0.0)
    spec = importlib.util.spec_from_file_location("mt5_compare", AGENT_DIR / "mt5_compare.py")
    mc = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "mt5_compare", mc)                  # the tool imports it by this name
    spec.loader.exec_module(mc)
    monkeypatch.setattr(mc, "_now", lambda: float(NOW))
    monkeypatch.setattr(mc, "terminal_running", lambda path: True)
    monkeypatch.setattr(mc, "load_reporter", lambda path="": rep)
    spec = importlib.util.spec_from_file_location("_bb_repair_5244", REPAIR_PATH)
    mr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mr)
    assert mr.mc is mc
    box = _Box(rep)
    rep.mt5 = box.module()
    rep.session_http = types.SimpleNamespace(get=box.get, post=box.post, headers={"Authorization": "Bearer " + KEY})
    return mr, mc, box


ARGS = ["--from", "2026-11-09", "--to", "2026-11-10", "--pause", "0"]


def _line(text, start):
    return next(l for l in text.splitlines() if l.startswith(start))


def test_the_tool_sends_mt5s_bars_of_the_window_as_a_dry_run_by_default(tool, capsys):
    mr, _mc, box = tool
    box.fill("XAUUSD", "GOLD", "15m", WLO - 8 * H, 300, 900)             # history from before the window
    code = mr.main(ARGS + ["--symbols", "XAUUSD", "--tfs", "15m"])
    text = capsys.readouterr().out
    assert code == 0, text
    assert "MODE: DRY RUN -- nothing is changed anywhere" in text and "VERDICT: DRY RUN COMPLETE" in text
    assert len(box.posts) == 1
    url, payload = box.posts[0]
    assert url == "https://platform.test/api/v1/market/candles/repair"
    assert payload["dry_run"] is True and payload["symbol"] == "GOLD" and payload["tf"] == "15m"
    assert (payload["from_ts"], payload["to_ts"]) == (WLO, WHI) and payload["source"] == "mt5:52834417"
    assert payload["batch"] == "" and payload["actor"] == "" and payload["backup_file"] == ""
    sent = [b["ts"] for b in payload["bars"]]
    assert sent == sorted(sent) and sent[0] == WLO and sent[-1] == WHI + 1 - 900 and len(sent) == 192
    assert all(WLO <= ts <= WHI for ts in sent)
    o, h, l, c, v = _vals(sent[7])
    assert payload["bars"][7] == {"ts": sent[7], "o": o, "h": h, "l": l, "c": c, "v": v}
    line = _line(text, "XAUUSD>GOLD 15m")
    assert "MT5 192" in line and "overwrite 5" in line and "insert 2" in line and "remove 3" in line and "DRY RUN" in line
    assert "rows: overwrite 5" in text and KEY not in text
    assert set(box.calls) <= {"initialize", "shutdown", "account_info", "last_error", "copy_rates_range"}
    assert box.calls[0] == "initialize" and box.calls[-1] == "shutdown"


def test_the_tool_writes_only_with_apply_yes_actor_and_a_backup_file(tool, capsys):
    mr, _mc, box = tool
    box.fill("XAUUSD", "GOLD", "15m", WLO - 8 * H, 300, 900)
    base = ARGS + ["--symbols", "XAUUSD", "--tfs", "15m"]
    for extra, why in ((["--apply"], "--apply needs --yes"),
                       (["--apply", "--yes"], "--apply needs --actor"),
                       (["--apply", "--yes", "--actor", "  "], "--apply needs --actor"),
                       (["--apply", "--yes", "--actor", "shyam"], "--apply needs --backup-file")):
        assert mr.main(base + extra) == 2
        text = capsys.readouterr().out
        assert why in text and "Nothing was read from MT5 and nothing was changed" in text
    assert box.posts == [] and box.calls == []                            # refused before the terminal is touched
    # --yes, --actor or --backup-file without --apply is still a dry run
    assert mr.main(base + ["--yes", "--actor", "shyam", "--backup-file", "b.sql.gz"]) == 0
    assert box.posts[-1][1]["dry_run"] is True and "DRY RUN" in capsys.readouterr().out

    box.posts.clear()
    box.answer = lambda p: {"ok": True, "applied": True, "dry_run": False, "platform_rows": 9, "identical": 1,
                            "would_overwrite": 5, "would_insert": 2, "would_remove": 3, "batch": p["batch"],
                            "archived": 8, "stored_rows": 192, "stored_identical_to_set": 192}
    box.fill("BTCUSD", "BTC", "15m", WLO - 8 * H, 300, 900)
    code = mr.main(ARGS + ["--symbols", "XAUUSD,BTCUSD", "--tfs", "15m", "--apply", "--yes", "--actor", "shyam",
                           "--backup-file", "pre-repair.sql.gz"])
    text = capsys.readouterr().out
    assert code == 0, text
    assert "MODE: APPLY" in text and "VERDICT: APPLIED" in text
    payloads = [p for _u, p in box.posts]
    assert len(payloads) == 2 and all(p["dry_run"] is False and p["actor"] == "shyam"
                                      and p["backup_file"] == "pre-repair.sql.gz" for p in payloads)
    batch = payloads[0]["batch"]
    assert re.fullmatch(r"candle-repair-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}", batch) and payloads[1]["batch"] == batch
    assert "archived 16 row(s) under batch " + batch in text
    assert "scripts.quarantine_seed --restore " + batch in text
    assert "APPLIED: archived 8, stored 192 row(s), 192 identical to MT5" in _line(text, "BTCUSD>BTC 15m")


def test_the_tool_skips_what_it_cannot_stand_behind_and_never_sends_it(tool, capsys):
    mr, _mc, box = tool
    box.fill("XAUUSD", "GOLD", "15m", WLO - 8 * H, 300, 900, platform=False)        # the platform holds nothing
    box.fill("BTCUSD", "BTC", "15m", WLO + 6 * H, 150, 900)                         # MT5 starts INSIDE the window
    box.platform[("ETH", "15m")] = {WLO + 900: {"open": 1, "high": 2, "low": 0.5, "close": 1.5,
                                                "tick_volume": 3, "source": "x"}}   # MT5 holds no ETH at all
    code = mr.main(ARGS + ["--symbols", "XAUUSD,BTCUSD,ETHUSD", "--tfs", "15m"])
    text = capsys.readouterr().out
    assert code == 0, text
    assert "SKIPPED: nothing held by the platform in this window" in _line(text, "XAUUSD>GOLD 15m")
    assert "SKIPPED: MT5's history does not reach back before the window" in _line(text, "BTCUSD>BTC 15m")
    assert "SKIPPED: MT5 returned 0 bars" in _line(text, "ETHUSD>ETH 15m")
    assert box.posts == [] and "skipped 3" in text


def test_a_window_that_opens_on_a_closed_weekend_is_not_a_short_history(tool, capsys):
    """5.245. Shyam's dry run of 2 Dec: every non-24/7 symbol was skipped for 25 Oct -> 1 Nov, because the window
    opens on a Sunday and the read looks 13 h back. Gold's last bar before a Sunday is Friday evening."""
    mr, mc, box = tool
    lo = int(datetime(2026, 11, 8, tzinfo=U).timestamp())                 # a Sunday, 00:00 UTC
    friday = lo - 27 * H                                                  # the last bar before the weekend
    assert lo - friday > mc.RANGE_MARGIN_S
    box.fill("XAUUSD", "GOLD", "15m", friday - 40 * 900, 41, 900)         # ... up to Friday 21:00
    box.fill("XAUUSD", "GOLD", "15m", lo + 23 * H, 200, 900)              # Sunday 23:00 onward
    box.fill("BTCUSD", "BTC", "15m", lo + 23 * H, 200, 900)               # MT5 really starts inside the window
    code = mr.main(["--from", "2026-11-08", "--to", "2026-11-10", "--pause", "0",
                    "--symbols", "XAUUSD,BTCUSD", "--tfs", "15m"])
    text = capsys.readouterr().out
    assert code == 0, text
    assert "DRY RUN" in _line(text, "XAUUSD>GOLD 15m") and len(box.posts) == 1
    assert box.posts[0][1]["symbol"] == "GOLD" and box.posts[0][1]["from_ts"] == lo
    assert "SKIPPED: MT5's history does not reach back before the window" in _line(text, "BTCUSD>BTC 15m")


def test_a_collision_in_the_clock_change_hour_no_longer_narrows_the_window(tool, capsys):
    """5.245. Shyam's dry run: BTC and ETH were skipped whole for both March periods over ONE bar that shares
    a UTC time with another (the hour the broker calendar springs forward). 1.0.2: the day is no longer narrowed
    away (see test_the_clock_change_day_is_repaired_...); the doubled stamp is named and the window is whole."""
    mr, mc, box = tool
    rep = box.rep
    lo = int(datetime(2026, 3, 8, tzinfo=U).timestamp())
    change = lo + 7 * H                                                   # 02:00 New York, 8 Mar 2026
    twin = change + 2 * H                                                 # the wall hour that does not exist
    assert rep.server_epoch_to_utc(twin) == change == rep.server_epoch_to_utc(change + rep.calendar_offset_s(change))
    box.fill("BTCUSD", "BTC", "1h", lo - 30 * H, 30 + 72, H)
    real = rep.mt5.copy_rates_range

    def with_twin(symbol, tf_const, d1, d2):
        rows = real(symbol, tf_const, d1, d2)
        return sorted(rows + [dict(rows[0], time=twin)], key=lambda r: r["time"])

    rep.mt5.copy_rates_range = with_twin
    args = ["--from", "2026-03-08", "--to", "2026-03-10", "--pause", "0", "--symbols", "BTCUSD", "--tfs", "1h"]
    code = mr.main(args)
    text = capsys.readouterr().out
    line = _line(text, "BTCUSD>BTC 1h")
    assert code == 0 and "DRY RUN" in line and "DOUBLED STAMP 1 at 2026-03-08 07:00:00 UTC" in line, text
    assert "NARROWED" not in line
    sent = box.posts[0][1]
    assert sent["from_ts"] == lo and min(b["ts"] for b in sent["bars"]) == lo
    assert len(sent["bars"]) == 72 and len({b["ts"] for b in sent["bars"]}) == 72

    # the same twin two days in is the same doubled stamp: named, one bar sent for it, the window whole
    box.posts.clear()
    mid = lo + 2 * 86400 + 5 * H
    rep.mt5.copy_rates_range = lambda s, t, d1, d2: sorted(
        real(s, t, d1, d2) + [dict(real(s, t, d1, d2)[0], time=mid + rep.calendar_offset_s(mid))],
        key=lambda r: r["time"])
    code = mr.main(["--from", "2026-03-08", "--to", "2026-03-12", "--pause", "0", "--symbols", "BTCUSD",
                    "--tfs", "1h"])
    text = capsys.readouterr().out
    assert "DOUBLED STAMP 1" in _line(text, "BTCUSD>BTC 1h") and len(box.posts) == 1
    sent = box.posts[0][1]["bars"]
    assert len({b["ts"] for b in sent}) == len(sent)


def _march_world(box, symbol="ZZREPAIRB", twin=True):
    """The BTC 15m case of 3 Dec 2026: MT5 holds the true series; the platform holds 64 bars (07:00-22:45 UTC on
    8 Mar 2026, the day of the US spring-forward) one hour LATE, and MT5 shows one bar at the doubled stamp."""
    rep = box.rep
    lo = int(datetime(2026, 3, 8, tzinfo=U).timestamp())
    change = lo + 7 * H
    box.fill(symbol, symbol, "15m", lo - 24 * H, 24 * 4 + 2 * 96, 900, platform=False)
    p = box.platform.setdefault((symbol, "15m"), {})
    for ts in box.mt5[(symbol, "15m")]:
        o, h, l, c, v = _vals(ts)
        late = change <= ts < change + 64 * 900
        o, h, l, c, v = _vals(ts - H if late else ts)
        p[ts] = {"open": o, "high": h, "low": l, "close": c, "tick_volume": v, "source": "mt5:old"}
    real = rep.mt5.copy_rates_range
    twin_raw = change + 2 * H                                       # the server wall hour that does not exist
    assert rep.server_epoch_to_utc(twin_raw) == change
    if twin:
        def with_twin(sym, tf_const, d1, d2):
            rows = real(sym, tf_const, d1, d2)
            return sorted(rows + [dict(rows[0], time=twin_raw)], key=lambda r: r["time"])

        rep.mt5.copy_rates_range = with_twin
    return lo, change


def _seed_platform_from_box(box, symbol):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        db.query(Candle).filter(Candle.symbol == symbol).delete(synchronize_session=False)
        for ts, r in box.platform[(symbol, "15m")].items():
            db.add(Candle(symbol=symbol, tf="15m", ts=datetime.fromtimestamp(ts, tz=U), open=r["open"], high=r["high"],
                          low=r["low"], close=r["close"], volume=r["tick_volume"], spread=1.5, source="mt5:old"))
        db.commit()
    finally:
        db.close()


def test_the_clock_change_day_is_repaired_the_doubled_stamp_by_the_reporters_rule(tool, capsys, user_client, api):
    """1.0.2. 3 Dec 2026, BTC 15m: the tool NARROWED the window by the whole clock-change day, so the 64 late
    rows of 8 Mar stayed late. Now only the doubled stamp is special, and it is settled as the live reporter
    settles it: its push goes in MT5 order and the platform keeps the LAST word in a batch, so of two bars on
    one UTC stamp the one with the LATER server time is what is stored (and what mt5_compare compares)."""
    mr, mc, box = tool
    write, _ro = api
    lo, change = _march_world(box)
    _seed_platform_from_box(box, "ZZREPAIRB")
    box.answer = lambda payload: _Resp(200, user_client.post(ROUTE, json=payload, headers=write).json())
    code = mr.main(["--from", "2026-03-08", "--to", "2026-03-09", "--pause", "0", "--symbols", "ZZREPAIRB",
                    "--tfs", "15m"])
    text = capsys.readouterr().out
    line = _line(text, "ZZREPAIRB 15m")
    assert code == 0 and "NARROWED" not in line and "NOT repaired" not in line, text
    assert "DOUBLED STAMP" in line and mc.iso(change) in line and "later server stamp" in line
    sent = box.posts[0][1]
    assert (sent["from_ts"], sent["to_ts"]) == (lo, lo + 2 * 86400 - 1) and sent["dry_run"] is True
    ts_sent = [b["ts"] for b in sent["bars"]]
    assert ts_sent == sorted(set(ts_sent)) and ts_sent[0] == lo and len(ts_sent) == 192     # no duplicate, no hole
    at_change = next(b for b in sent["bars"] if b["ts"] == change)
    assert (at_change["o"], at_change["h"], at_change["l"], at_change["c"]) == _vals(change)[:4]
    assert "overwrite 64" in line and "insert 0" in line and "remove 0" in line and "DRY RUN" in line, line


def test_a_window_without_a_doubled_stamp_is_planned_exactly_as_before(tool, capsys):
    """Regression: where no two MT5 bars share a UTC stamp, the tool sends MT5's closed bars of the window, whole
    window, and says nothing about doubling -- the behaviour of 1.0.1."""
    mr, mc, box = tool
    lo, change = _march_world(box, twin=False)
    for a, b in (("2026-03-08", "2026-03-08"), ("2026-03-09", "2026-03-09"), ("2026-03-08", "2026-03-09")):
        box.posts.clear()
        assert mr.main(["--from", a, "--to", b, "--pause", "0", "--symbols", "ZZREPAIRB", "--tfs", "15m"]) == 0
        text = capsys.readouterr().out
        assert "DOUBLED" not in text and "NARROWED" not in text and box.posts, text
        wlo, whi = mc.day_bounds(a, b)
        want = [x for x in mc.read_mt5(box.rep, "ZZREPAIRB", "15m", 0, mc._now(), window=(wlo, whi))["bars"]]
        sent = box.posts[0][1]
        assert (sent["from_ts"], sent["to_ts"]) == (wlo, whi)
        assert sent["bars"] == [{"ts": x["ts"], "o": x["o"], "h": x["h"], "l": x["l"], "c": x["c"], "v": x["v"]}
                                for x in want]


def test_a_refusal_from_the_platform_is_printed_and_the_run_is_not_clean(tool, capsys):
    mr, _mc, box = tool
    box.fill("XAUUSD", "GOLD", "15m", WLO - 8 * H, 300, 900)
    box.answer = lambda p: {"ok": False, "applied": False, "refused": "the set holds 3 bar(s) and the platform "
                                                                      "holds 96 in this window: under 80%"}
    assert mr.main(ARGS + ["--symbols", "XAUUSD", "--tfs", "15m"]) == 2
    text = capsys.readouterr().out
    assert "REFUSED: the set holds 3 bar(s)" in _line(text, "XAUUSD>GOLD 15m") and "VERDICT: 1 series REFUSED" in text
    for status, why in ((403, "needs a key with write scope"), (404, "has no repair route"), (500, "HTTP 500")):
        box.answer = lambda p, s=status: _Resp(s, {"detail": "x"})
        assert mr.main(ARGS + ["--symbols", "XAUUSD", "--tfs", "15m"]) == 2
        assert why in capsys.readouterr().out
    # timeframes the route does not repair are refused before anything is read
    box.posts.clear()
    box.calls.clear()
    assert mr.main(ARGS + ["--symbols", "XAUUSD", "--tfs", "15m,4h"]) == 2
    assert "--tfs takes only 1m,5m,15m,30m,1h" in capsys.readouterr().out and box.posts == [] and box.calls == []
    assert mr.main(["--from", "2026-11-10", "--to", "2026-11-09"]) == 2
    assert "--to is before --from" in capsys.readouterr().out


def test_an_apply_needs_an_admins_key_and_the_dry_run_says_which_key_it_is(user_client, api, backups):
    write, _read = api
    r = user_client.post("/api-access/keys/new", data={"label": "repair-5244-plain", "permissions": "write"},
                         follow_redirects=False)
    plain = {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    true = _bars(LO, 40)
    _seed("ZZREPAIRADM", "15m", true, shift=H)
    before = _held("ZZREPAIRADM")
    base = dict(symbol="ZZREPAIRADM", tf="15m", from_ts=LO, to_ts=LO + 40 * 900 + H, bars=true)
    dry = _post(user_client, plain, **base)
    assert dry["ok"] and dry["apply_allowed_for_this_key"] is False
    assert _post(user_client, write, **base)["apply_allowed_for_this_key"] is True
    refused = _post(user_client, plain, **base, dry_run=False, actor="someone", backup_file="fresh.sql.gz")
    assert refused["ok"] is False and "admin" in refused["refused"]
    assert _held("ZZREPAIRADM") == before
