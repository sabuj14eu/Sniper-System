"""The standing OUTSIDE witness: `mt5_compare.py --report` -> POST /api/v1/heartbeat/compare-report ->
the Engineering check `mt5_outside_witness`.

WHY. Every other Engineering check compares the platform with itself. For weeks every 1m..30m candle of
the clock-mismatch weeks sat one hour late and the board stayed green, because a uniformly shifted series
is self-consistent. The only outside witness is the MT5 comparison, and it was run by hand.

Pinned here:
- without --report the tool sends nothing but GET, exactly as before; with it, ONE POST of counts, no bars;
- the route takes a write-scope key, stores one append-only row and answers what it stored;
- the check's states are told apart and none is inferred: MATCH and fresh is GREEN; DIFFERENCES FOUND is
  RED with its counts; NOT COMPARABLE, STALE, a tool the platform does not serve, and a report that
  contradicts itself are each their own non-green state; no report ever is NEVER REPORTED (UNKNOWN);
- the engineering page renders each of those branches.
"""
from __future__ import annotations

import hashlib
import re
import types
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_mt5_compare_5242 import (COMPARE_PATH, KEY, NOW, World, _Resp, _standard,  # noqa: F401
                                         lab)

U = timezone.utc
ROUTE = "/api/v1/heartbeat/compare-report"
NAME = "mt5_outside_witness"
ARGS = ["--tick-wait", "0", "--pause", "0", "--no-named-windows"]
COUNT_KEYS = ("series", "match", "differences", "not_compared", "bars_compared", "identical",
              "missing", "extra", "different", "shifted")
SERVED = hashlib.sha256(COMPARE_PATH.read_bytes()).hexdigest()


# ── 1. the tool ─────────────────────────────────────────────────────────

class Box:
    """Records every POST the tool makes and answers as the platform would."""

    def __init__(self, status=200):
        self.status, self.posts = status, []

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        if self.status != 200:
            return _Resp(self.status, {"detail": "refused"})
        return _Resp(200, {"ok": True, "stored": 41, "tool_sha256_is_served": True})


def _world(lab, status=200):
    mc, rep, make = lab
    world = _standard(make())
    box = Box(status)
    rep.session_http = types.SimpleNamespace(get=world.get, post=box.post,
                                             headers={"Authorization": "Bearer " + KEY})
    return mc, rep, world, box


def test_without_the_flag_the_tool_sends_nothing_but_get(lab, capsys):
    mc, rep, world, box = _world(lab)
    assert mc.main(ARGS + ["--tfs", "1m,15m"]) == 0
    assert box.posts == [] and set(world.verbs) == {"GET"}
    assert "report:" not in capsys.readouterr().out


def test_with_the_flag_it_posts_one_summary_of_counts_and_no_bars(lab, capsys):
    mc, rep, world, box = _world(lab)
    assert mc.main(ARGS + ["--tfs", "1m,15m", "--report"]) == 0
    out = capsys.readouterr().out
    assert len(box.posts) == 1
    url, p = box.posts[0]
    assert url == "https://platform.test" + ROUTE
    assert p["tool"] == "mt5_compare" and p["tool_version"] == mc.COMPARE_VERSION
    assert p["tool_sha256"] == SERVED and p["mt5_login"] == "52834417"
    assert p["verdict"] == "MATCH" and p["clock_status"] == "AGREE" and p["exit_code"] == 0
    assert p["windows"] == ["newest"]
    assert (p["series"], p["match"], p["differences"], p["not_compared"]) == (6, 6, 0, 0)
    assert p["bars_compared"] == p["identical"] == 1800
    assert (p["missing"], p["extra"], p["different"], p["shifted"]) == (0, 0, 0, 0)
    for k in ("started_utc", "finished_utc"):
        assert datetime.fromisoformat(p[k]).tzinfo is not None
    # ONLY the summary: every value is a number, a short string or a short list of short strings
    for k, v in p.items():
        assert isinstance(v, (int, float, str, list)), k
        if isinstance(v, list):
            assert len(v) <= 40 and all(isinstance(x, str) and len(x) <= 120 for x in v), k
    assert not {"bars", "candles", "rows", "offenders"} & set(p) and p["bars_asked"] == 300
    assert len(str(p)) < 2500 and KEY not in str(p) and KEY not in out
    assert "report: STORED by the platform as #41" in out


def test_the_report_carries_the_counts_of_a_run_that_found_differences(lab, capsys):
    mc, rep, world, box = _world(lab)
    gone = sorted(world.platform[("GOLD", "15m")])[-10]
    del world.platform[("GOLD", "15m")][gone]
    assert mc.main(ARGS + ["--tfs", "1m,15m", "--report"]) == 1
    p = box.posts[0][1]
    assert p["verdict"] == "DIFFERENCES FOUND" and p["exit_code"] == 1
    assert (p["series"], p["match"], p["differences"], p["missing"]) == (6, 5, 1, 1)
    assert p["verdict_text"].startswith("DIFFERENCES FOUND: 1 of 6 series differ")


def test_a_run_that_could_not_attach_reports_not_comparable_and_names_no_login(lab, capsys, monkeypatch):
    mc, rep, world, box = _world(lab)
    monkeypatch.setattr(mc, "terminal_running", lambda path: False)
    assert mc.main(ARGS + ["--report"]) == 2
    p = box.posts[0][1]
    assert p["verdict"] == "NOT COMPARABLE" and p["mt5_login"] == "" and p["series"] == 0
    assert p["clock_status"] == "CANNOT MEASURE"


def test_a_refused_report_is_said_and_does_not_change_the_verdict(lab, capsys):
    mc, rep, world, box = _world(lab, status=403)
    assert mc.main(ARGS + ["--tfs", "1m,15m", "--report"]) == 0
    out = capsys.readouterr().out
    assert "report: NOT STORED" in out and "HTTP 403" in out and "write" in out


def test_past_days_adds_one_rolling_window_after_the_newest_bars(lab, capsys):
    mc, rep, world, box = _world(lab)
    assert mc.main(ARGS + ["--tfs", "15m", "--bars", "100", "--past-days", "2", "--report"]) == 0
    out = capsys.readouterr().out
    assert "== WINDOW: past 2 days 2026-11-23..2026-11-24" in out
    p = box.posts[0][1]
    assert p["windows"] == ["newest", "past 2 days 2026-11-23..2026-11-24"]
    assert p["series"] == 6 and p["verdict"] == "MATCH"


def test_the_file_holds_one_post_and_it_is_the_report():
    src = COMPARE_PATH.read_text(encoding="utf-8")
    assert len(re.findall(r"\.post\s*\(", src)) == 1
    assert "rep.session_http.post(rep.PLATFORM_URL + REPORT_PATH" in src
    for verb in ("put", "patch", "delete", "request"):
        assert not re.search(r"\.%s\s*\(" % verb, src), verb
    assert max(src.encode("utf-8")) < 128
    doc = src.split('"""')[1]
    assert "--report" in doc and "ONE POST" in doc


# ── 2. the route ────────────────────────────────────────────────────────

def _payload(**over):
    p = {"tool": "mt5_compare", "tool_version": "1.1.1", "tool_sha256": SERVED,
         "reporter_version": "1.12.1", "reporter_sha256": "ab" * 32, "mt5_login": "52834417",
         "windows": ["newest", "past 7 days 2026-11-25..2026-12-01"], "symbols": ["XAUUSD", "BTCUSD"],
         "tfs": ["1m", "15m"], "bars_asked": 300, "tolerance_points": 0.5,
         "series": 8, "match": 8, "differences": 0, "not_compared": 0, "bars_compared": 9000,
         "identical": 9000, "missing": 0, "extra": 0, "different": 0, "shifted": 0,
         "clock_status": "AGREE", "verdict": "MATCH",
         "verdict_text": "MATCH: 8 series, every compared bar identical to within 0.5 point",
         "exit_code": 0, "started_utc": "2026-12-02T03:10:00+00:00", "finished_utc": "2026-12-02T03:19:30+00:00"}
    p.update(over)
    return p


@pytest.fixture(scope="module")
def keys(user_client, admin_client):
    def key(c, label, perm):
        r = c.post("/api-access/keys/new", data={"label": label, "permissions": perm}, follow_redirects=False)
        return {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}

    yield {"admin": key(admin_client, "witness-admin", "write"), "user": key(user_client, "witness-user", "write"),
           "read": key(user_client, "witness-ro", "read")}
    # the keys made here go, and the rows they wrote: an admin holding a write key changes what the key-rotation
    # test (test_security_pass_599) sees as "the first user with a write key"
    from app.database import SessionLocal
    from app.models.platform import ApiKey

    _wipe()
    db = SessionLocal()
    try:
        db.query(ApiKey).filter(ApiKey.label.like("witness-%")).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _rows():
    from app.database import SessionLocal
    from app.models.platform import CompareReport

    db = SessionLocal()
    try:
        return db.query(CompareReport).order_by(CompareReport.id.asc()).all()
    finally:
        db.close()


def _wipe():
    from app.database import SessionLocal
    from app.models.platform import CompareReport, EngineeringCheck, Incident

    db = SessionLocal()
    try:
        db.query(CompareReport).delete()
        db.query(Incident).filter(Incident.check_name == NAME).delete()
        db.query(EngineeringCheck).filter(EngineeringCheck.name == NAME).delete()
        db.commit()
    finally:
        db.close()


def test_the_route_needs_a_write_key_and_stores_one_row_that_it_reads_back(client, keys):
    _wipe()
    assert client.post(ROUTE, json=_payload()).status_code == 401
    assert client.post(ROUTE, json=_payload(), headers=keys["read"]).status_code == 403
    assert _rows() == []
    r = client.post(ROUTE, json=_payload(bars_of_gold=[{"open": 1.0}]), headers=keys["admin"])
    assert r.status_code == 200, r.text
    body = r.json()
    rows = _rows()
    assert len(rows) == 1 and body["ok"] is True and body["stored"] == rows[0].id
    row = rows[0]
    assert body["tool_sha256_is_served"] is True and body["served_sha256"] == SERVED
    assert body["judged_by_the_board"] is True and row.by_admin is True
    assert (row.mt5_login, row.verdict, row.clock_status, row.tool_version) == ("52834417", "MATCH", "AGREE", "1.1.1")
    assert (row.series, row.n_match, row.bars_compared, row.identical) == (8, 8, 9000, 9000)
    assert row.windows == ["newest", "past 7 days 2026-11-25..2026-12-01"]
    assert row.finished_at.replace(tzinfo=U) == datetime(2026, 12, 2, 3, 19, 30, tzinfo=U)
    assert row.received_at is not None
    # no column can hold a bar, and what the sender added beyond the summary is not kept anywhere
    from app.models.platform import CompareReport

    cols = {c.name for c in CompareReport.__table__.columns}
    assert not {"bars", "candles", "rows", "payload", "raw_payload"} & cols
    # a plain user's write key is stored and said NOT to be judged
    r = client.post(ROUTE, json=_payload(verdict="MATCH"), headers=keys["user"])
    assert r.json()["judged_by_the_board"] is False and _rows()[-1].by_admin is False
    # counts are counts
    assert client.post(ROUTE, json=_payload(series=-1), headers=keys["admin"]).status_code == 422
    assert client.post(ROUTE, json=_payload(tool="something_else"), headers=keys["admin"]).status_code == 422
    assert len(_rows()) == 2


def test_no_route_updates_or_deletes_a_report():
    from app.routers import api_v1

    hits = [r for r in api_v1.router.routes if "compare-report" in getattr(r, "path", "")]
    assert [(r.path, sorted(r.methods)) for r in hits] == [(ROUTE, ["POST"])]
    import inspect

    src = inspect.getsource(api_v1.compare_report_ingest)
    assert src.count("db.add(") == 1 and "db.delete" not in src and ".update(" not in src


# ── 3. the check ────────────────────────────────────────────────────────

T = datetime(2031, 3, 5, 12, 0, tzinfo=U)                 # the check's "now" in these tests


def _seed(age_h=2.0, by_admin=True, **over):
    from app.database import SessionLocal
    from app.models.platform import CompareReport

    f = dict(user_id=1, by_admin=by_admin, tool_version="1.1.1", tool_sha256=SERVED, served_sha256=SERVED,
             mt5_login="52834417", windows=["newest", "past 7 days"], series=8, n_match=8, n_differences=0,
             n_not_compared=0, bars_compared=9000, identical=9000, missing=0, extra=0, different=0, shifted=0,
             clock_status="AGREE", verdict="MATCH", verdict_text="MATCH: 8 series", exit_code=0,
             received_at=T - timedelta(hours=age_h), finished_at=T - timedelta(hours=age_h, minutes=1))
    f.update(over)
    db = SessionLocal()
    try:
        db.add(CompareReport(**f))
        db.commit()
    finally:
        db.close()


def _check():
    from app.database import SessionLocal
    from app.services.engineering import check_mt5_outside_witness

    db = SessionLocal()
    try:
        return check_mt5_outside_witness(db, now=T)
    finally:
        db.close()


DIFF = dict(verdict="DIFFERENCES FOUND", verdict_text="DIFFERENCES FOUND: 3 of 8 series differ", exit_code=1,
            n_match=5, n_differences=3, identical=8280, missing=2, extra=3, different=4, shifted=711)
NOTC = dict(verdict="NOT COMPARABLE", exit_code=2, series=0, n_match=0, bars_compared=0, identical=0,
            clock_status="CANNOT MEASURE",
            verdict_text="NOT COMPARABLE: MT5 not attached: initialize failed -- is the terminal running?")


def test_it_is_registered_beside_the_other_checks(client):
    from app.services.engineering import CHECKS, WITNESS_STALE_H, check_mt5_outside_witness

    assert CHECKS[NAME] is check_mt5_outside_witness and WITNESS_STALE_H == 26


def test_no_report_ever_is_never_reported_and_neither_green_nor_red(client):
    _wipe()
    status, detail, specs = _check()
    assert status == "UNKNOWN" and detail.startswith("NEVER REPORTED") and specs == []
    # a plain user's report does not make the board speak
    _seed(by_admin=False)
    status, detail, specs = _check()
    assert status == "UNKNOWN" and detail.startswith("NEVER REPORTED") and specs == []
    assert "1 report(s) sent with a key whose owner is not an admin" in detail


def test_a_fresh_match_by_the_served_tool_is_green_and_says_how_much_was_compared(client):
    _wipe()
    _seed()
    status, detail, specs = _check()
    assert (status, specs) == ("GREEN", [])
    assert detail.startswith("MATCH") and "MT5 52834417" in detail
    assert "8 series" in detail and "9000 bars compared" in detail and "clock AGREE" in detail
    assert "2.0 h ago" in detail and "1.1.1" in detail


def test_differences_found_is_red_with_the_counts(client):
    _wipe()
    _seed(age_h=30)                                       # an older match does not outvote the newest report
    _seed(**DIFF)
    status, detail, specs = _check()
    assert status == "RED" and detail.startswith("DIFFERENCES FOUND")
    for part in ("3 of 8 series differ", "MISSING 2", "EXTRA 3", "DIFFERENT 4", "SHIFTED 711"):
        assert part in detail, part
    assert len(specs) == 1 and specs[0]["service"] == "mt5:52834417" and "SHIFTED 711" in specs[0]["evidence"]


def test_not_comparable_is_its_own_state_and_never_a_match_or_a_difference(client):
    _wipe()
    _seed(**NOTC)
    status, detail, specs = _check()
    assert status == "AMBER" and detail.startswith("NOT COMPARABLE")
    assert "initialize failed" in detail and "DIFFERENCES FOUND" not in detail and len(specs) == 1


def test_a_report_older_than_the_window_is_stale_whatever_it_said(client):
    _wipe()
    _seed(age_h=25.9)
    assert _check()[0] == "GREEN"
    _wipe()
    _seed(age_h=26.5)
    status, detail, specs = _check()
    assert status == "AMBER" and detail.startswith("STALE") and "26.5 h" in detail and "limit 26 h" in detail
    assert "its last word was MATCH" in detail and len(specs) == 1
    _wipe()
    _seed(age_h=80, **DIFF)                               # an old red is not a current red
    status, detail, _specs = _check()
    assert status == "AMBER" and detail.startswith("STALE") and "its last word was DIFFERENCES FOUND" in detail


def test_a_match_by_a_tool_the_platform_does_not_serve_is_flagged_not_green(client):
    _wipe()
    _seed(tool_sha256="cd" * 32)
    status, detail, specs = _check()
    assert status == "AMBER" and detail.startswith("TOOL NOT RECOGNISED")
    assert ("cd" * 32)[:12] in detail and SERVED[:12] in detail and len(specs) == 1
    # and on a red report the flag rides along; the red stays red
    _wipe()
    _seed(tool_sha256="cd" * 32, **DIFF)
    status, detail, _specs = _check()
    assert status == "RED" and "tool sha256 is NOT the one this deployment serves" in detail


def test_a_match_that_contradicts_its_own_counts_is_not_believed(client):
    for over in (dict(n_not_compared=1), dict(shifted=4), dict(clock_status="CANNOT MEASURE"),
                 dict(series=0, n_match=0, bars_compared=0, identical=0), dict(identical=8999)):
        _wipe()
        _seed(**over)
        status, detail, _specs = _check()
        assert status == "AMBER" and detail.startswith("INCONSISTENT REPORT"), over
    _wipe()
    _seed(verdict="MATCH ONLY AT A LOOSENED TOLERANCE", exit_code=3)
    assert _check()[1].startswith("LOOSENED TOLERANCE") and _check()[0] == "AMBER"
    _wipe()
    _seed(verdict="SOMETHING NEW")
    assert _check()[1].startswith("UNREADABLE VERDICT") and _check()[0] == "AMBER"


def test_each_terminal_is_judged_by_its_own_newest_report_and_the_worst_decides(client):
    _wipe()
    _seed(mt5_login="52834417")
    _seed(mt5_login="52901228", age_h=40)
    status, detail, _specs = _check()
    assert status == "AMBER" and "MT5 52834417: MATCH" in detail and "MT5 52901228: STALE" in detail
    _seed(mt5_login="52901228", **DIFF)
    status, detail, _specs = _check()
    assert status == "RED" and "MT5 52834417: MATCH" in detail and "MT5 52901228: DIFFERENCES FOUND" in detail


def test_the_check_reads_and_never_writes(client):
    import inspect

    from app.services import engineering

    src = inspect.getsource(engineering.check_mt5_outside_witness) + inspect.getsource(engineering.outside_witness)
    for word in ("db.add", "db.delete", ".commit(", "requests", "httpx", "urlopen"):
        assert word not in src, word


# ── 4. the page ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("seed,icon,word", [
    (None, "⚪", "NEVER REPORTED"),
    ({}, "\U0001f7e2", "MATCH — MT5 52834417"),
    (DIFF, "\U0001f534", "DIFFERENCES FOUND — MT5 52834417"),
    (NOTC, "\U0001f7e1", "NOT COMPARABLE — MT5 52834417"),
    ({"age_h": 30}, "\U0001f7e1", "STALE — MT5 52834417"),
    ({"tool_sha256": "cd" * 32}, "\U0001f7e1", "TOOL NOT RECOGNISED — MT5 52834417"),
])
def test_the_engineering_page_renders_each_state(admin_client, monkeypatch, seed, icon, word):
    from app.database import SessionLocal
    from app.services import engineering

    _wipe()
    if seed is not None:
        _seed(**seed)
    monkeypatch.setitem(engineering.CHECKS, NAME, lambda db: engineering.check_mt5_outside_witness(db, now=T))
    db = SessionLocal()
    try:
        out = engineering.run_checks(db, only=NAME)
    finally:
        db.close()
    html = admin_client.get("/admin/engineering").text
    row = next(tr for tr in html.split("<tr>") if ">%s<" % NAME in tr)
    assert icon in row and word in row, (out, row[:600])
    _wipe()
