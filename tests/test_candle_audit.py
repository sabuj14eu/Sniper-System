"""v4.41 Candle timestamp audit — the 2026-08-20 offset incident.

A purge tool is only as safe as its refusals, so these tests weight
false POSITIVES as heavily as misses:
- it finds a planted one-hour-shifted series on 4h/1d (decisive);
- it finds identical-OHLC twins one hour apart;
- it does NOT accuse a clean series;
- it does NOT call 1h/15m/1m off-grid rows proof, because a one-hour
  shift lands back on those grids;
- with no decisive evidence it returns direction UNKNOWN and purges NO
  twins — refusing to guess which copy is the bad one;
- purge deletes exactly the flagged ids and leaves the correct bars.
"""
from datetime import datetime, timedelta, timezone

from app.models.trading import Candle

# A Friday well in the past, and a broker grid that is NOT UTC-aligned
# (offset +3h, so the 4h grid sits on 01:00/05:00/... UTC) — the audit
# must learn the grid from the data, never assume midnight.
BASE = int(datetime(2026, 6, 5, 1, 0, tzinfo=timezone.utc).timestamp())
HOUR = 3600


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, tz=timezone.utc)


def _add(db, symbol, tf, epoch, price, vol=100.0):
    row = Candle(symbol=symbol, tf=tf, ts=_at(epoch), open=price,
                 high=price + 1, low=price - 1, close=price + 0.5,
                 volume=vol, source="test")
    db.add(row)
    return row


def _series(db, symbol, tf, step, n=40, start=BASE):
    """A clean series on a consistent, non-midnight grid."""
    rows = [_add(db, symbol, tf, start + i * step, 4000.0 + i) for i in range(n)]
    db.commit()
    return rows


def test_offgrid_shift_is_found_on_4h(client):
    """The decisive case: a one-hour shift cannot land on a 4h boundary."""
    from app.database import SessionLocal
    from app.services.candle_audit import grid_check

    db = SessionLocal()
    try:
        clean = _series(db, "AUD4H", "4h", 4 * HOUR, n=40)
        # The corrupt run re-pushed the last 5 bars stamped one hour late.
        bad = [_add(db, "AUD4H", "4h", int(r.ts.timestamp()) + HOUR,
                    r.open) for r in clean[-5:]]
        db.commit()
        bad_ids = {r.id for r in bad}
        g = grid_check(db, "AUD4H", "4h")
    finally:
        db.close()
    assert g["state"] == "OFFGRID_FOUND" and g["decisive"] is True
    assert {r["id"] for r in g["offgrid"]} == bad_ids
    assert all(r["residue_delta_s"] == HOUR for r in g["offgrid"])


def test_clean_series_is_not_accused(client):
    from app.database import SessionLocal
    from app.services.candle_audit import audit, grid_check

    db = SessionLocal()
    try:
        _series(db, "AUDCLEAN", "4h", 4 * HOUR, n=40)
        g = grid_check(db, "AUDCLEAN", "4h")
        rep = audit(db, ["AUDCLEAN"], ["4h"])
    finally:
        db.close()
    assert g["state"] == "CLEAN" and g["offgrid"] == []
    assert rep["verdict"] == "NO PROVABLE CORRUPTION"
    assert rep["provable_ids"] == []


def test_one_hour_shift_on_1h_is_never_called_clean(client):
    """A shift that lands back on the grid is invisible to this test, so
    the audit must NOT report 'clean' — it reports not-decidable and
    names re-backfill as the only certainty."""
    from app.database import SessionLocal
    from app.services.candle_audit import grid_check

    db = SessionLocal()
    try:
        _series(db, "AUD1H", "1h", HOUR, n=40)
        g = grid_check(db, "AUD1H", "1h")
    finally:
        db.close()
    assert g["decisive"] is False
    assert g["state"] == "NOT_DECIDABLE"
    assert "OVERWRITES" in g["note"] and "re-backfill" in g["note"]


def test_silent_overwrite_leaves_no_trace_and_is_admitted(client):
    """THE WORST CASE, documented in a test so nobody re-discovers it in
    production: on a contiguous 1h series the shifted bar lands on a
    real timestamp and overwrites its prices. Row count unchanged, no
    duplicate, nothing off-grid — the audit must find nothing AND must
    not call the series clean."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit

    db = SessionLocal()
    try:
        clean = _series(db, "AUDOVER", "1h", HOUR, n=40)
        before = len(clean)
        # Bar 10's prices, written onto bar 11's timestamp — exactly what
        # the upsert did with a one-hour-late stamp.
        victim = db.query(Candle).filter(
            Candle.symbol == "AUDOVER",
            Candle.ts == _at(int(clean[10].ts.timestamp()) + HOUR)).one()
        victim.open, victim.high = clean[10].open, clean[10].high
        victim.low, victim.close = clean[10].low, clean[10].close
        db.commit()
        after = db.query(Candle).filter(Candle.symbol == "AUDOVER").count()
        rep = audit(db, ["AUDOVER"], ["1h"])
    finally:
        db.close()
    assert after == before, "an overwrite changes no row count — that is why it hides"
    assert rep["provable_ids"] == []
    assert all(g["state"] == "NOT_DECIDABLE" for g in rep["grids"])


def test_twins_found_and_direction_measured_then_later_copy_purged(client):
    """End to end on the real shape of the incident: 4h gives decisive
    direction, and the twins on every timeframe are purged on the side
    that evidence — not assumption — identifies."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit, purge_ids

    db = SessionLocal()
    try:
        clean4 = _series(db, "AUDMIX", "4h", 4 * HOUR, n=40)
        bad4 = [_add(db, "AUDMIX", "4h", int(r.ts.timestamp()) + HOUR, r.open)
                for r in clean4[-3:]]
        # A 1h series WITH GAPS (a weekend, or where the good run's
        # coverage ended) — the only place a 1h twin can exist, because
        # on a contiguous series the shifted copy overwrites instead.
        clean1 = [_add(db, "AUDMIX", "1h", BASE + i * HOUR, 4000.0 + i)
                  for i in range(40) if i % 5 != 4]
        db.commit()
        bad1 = []
        for r in [c for c in clean1 if (int(c.ts.timestamp()) - BASE)
                  // HOUR % 5 == 3]:
            dup = Candle(symbol="AUDMIX", tf="1h",
                         ts=_at(int(r.ts.timestamp()) + HOUR),
                         open=r.open, high=r.high, low=r.low, close=r.close,
                         volume=r.volume, source="test")
            db.add(dup)
            bad1.append(dup)
        db.commit()
        assert bad1, "the gapped series must leave slots for twins"
        bad_ids = {r.id for r in bad4} | {r.id for r in bad1}
        good_ids = {r.id for r in clean4} | {r.id for r in clean1}

        rep = audit(db, ["AUDMIX"], ["4h", "1h"])
        assert rep["direction"]["direction"] == "LATE"
        assert rep["verdict"] == "CORRUPTION FOUND"
        # Every planted bad row is flagged; no good row is.
        assert bad_ids <= set(rep["provable_ids"])
        assert not (good_ids & set(rep["provable_ids"]))

        deleted = purge_ids(db, rep["provable_ids"])
        assert deleted == len(rep["provable_ids"])
        after = audit(db, ["AUDMIX"], ["4h", "1h"])
        assert after["verdict"] == "NO PROVABLE CORRUPTION"
        # And the correct series survived intact.
        left = {r.id for r in db.query(Candle).filter(
            Candle.symbol == "AUDMIX").all()}
        assert good_ids <= left and not (bad_ids & left)
    finally:
        db.close()


def test_twins_are_never_purged_without_measured_direction(client):
    """THE SAFETY TEST. Twins alone do not say which copy is wrong. With
    no decisive off-grid evidence the audit must return UNKNOWN and
    flag NOTHING — deleting the wrong half would destroy real data."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit

    db = SessionLocal()
    try:
        clean = [_add(db, "AUDNODIR", "1h", BASE + i * HOUR, 4000.0 + i)
                 for i in range(40) if i % 5 != 4]
        db.commit()
        for r in [c for c in clean if (int(c.ts.timestamp()) - BASE)
                  // HOUR % 5 == 3]:
            db.add(Candle(symbol="AUDNODIR", tf="1h",
                          ts=_at(int(r.ts.timestamp()) + HOUR),
                          open=r.open, high=r.high, low=r.low,
                          close=r.close, volume=r.volume, source="test"))
        db.commit()
        rep = audit(db, ["AUDNODIR"], ["1h"])   # 1h only: no decisive tf
    finally:
        db.close()
    assert any(t["pairs"] for t in rep["twins"]), "twins should be reported"
    assert rep["direction"]["direction"] == "UNKNOWN"
    assert rep["twin_ids"] == [] and rep["provable_ids"] == []
    assert rep["verdict"] == "NO PROVABLE CORRUPTION"
    assert "must not be purged by assumption" in rep["direction"]["note"]


def test_thin_series_is_unknown_not_accused(client):
    """Under the row floor a 'dominant' residue is a coin flip."""
    from app.database import SessionLocal
    from app.services.candle_audit import grid_check

    db = SessionLocal()
    try:
        _series(db, "AUDTHIN", "1d", 86400, n=5)
        g = grid_check(db, "AUDTHIN", "1d")
    finally:
        db.close()
    assert g["state"] == "UNKNOWN" and g["offgrid"] == []
    assert "too few to call a grid" in g["note"]


def test_every_delete_path_is_explicitly_scoped():
    """Structural, and it EARNED its keep: this test failed the moment
    wipe_series added a second delete path, which is exactly what it is
    for. Two deletes are allowed and no more — one takes an explicit id
    list the report produced, one takes an explicit symbol AND
    timeframe. Neither can select its own victims, and there is no
    sweep-everything path for a tired operator to reach."""
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "app" / "services"
           / "candle_audit.py").read_text()
    assert src.count(".delete(") == 2, (
        "a new delete path appeared — every delete in this module must be "
        "explicitly scoped, and this test must be updated deliberately, "
        "never loosened to make it pass")
    assert "def purge_ids(db: Session, ids: list[int])" in src
    assert "def wipe_series(db: Session, symbol: str, tf: str" in src
    # The wipe refuses a blank target rather than interpreting it as "all".
    assert "there is no sweep-everything mode" in src


# ── DST: the assumption the whole grid test rests on (bot box, 21 Aug) ──
# The broker keeps New York + 7 h (v5.213; believed EET/EEST until then). MT5
# returns history in server wall-clock, so a
# CORRECT series has two daily grids across the year and a scalar-
# converted one has a single wrong grid. Correct data can look corrupt;
# corrupt data can look immaculate. These tests pin both directions.

JAN = int(datetime(2026, 1, 5, 22, 0, tzinfo=timezone.utc).timestamp())
# The scalar case: winter bars stamped at the SUMMER hour, because one
# number was subtracted from both seasons. Same residue, hour wrong.
JAN_SCALAR = int(datetime(2026, 1, 5, 21, 0, tzinfo=timezone.utc).timestamp())
JUL = int(datetime(2026, 7, 6, 21, 0, tzinfo=timezone.utc).timestamp())
DAY = 86400


def test_scalar_conversion_is_caught_even_though_the_grid_looks_perfect(client):
    """THE DANGEROUS CASE. Every daily bar at 21:00 UTC, winter and
    summer alike — which is what subtracting one number from both
    seasons produces. The modal grid test sees nothing wrong; the
    seasonal test must call it out, because half of it is an hour off."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit, grid_check, season_check

    db = SessionLocal()
    try:
        for i in range(40):                       # winter, stamped 21:00
            _add(db, "DSTSCALAR", "1d", JAN_SCALAR + i * DAY, 100.0 + i)
        for i in range(40):                       # summer, stamped 21:00
            _add(db, "DSTSCALAR", "1d", JUL + i * DAY, 200.0 + i)
        db.commit()
        g = grid_check(db, "DSTSCALAR", "1d")
        sc = season_check(db, "DSTSCALAR", "1d")
        rep = audit(db, ["DSTSCALAR"], ["1d"])
    finally:
        db.close()
    assert g["state"] == "CLEAN", "the grid test is fooled — that is the point"
    assert sc["state"] == "SCALAR_SUSPECTED"
    assert "half of it is an hour wrong" in sc["note"]
    # And a clean grid must not be reported as a clean dataset.
    assert rep["purge_block"], "a live DST question must block the purge"


def test_season_aware_series_is_recognised_not_condemned(client):
    """Winter dailies an hour later than summer ones is what CORRECT
    per-bar conversion looks like. v4.47 upgraded the protection from a
    block to STRUCTURE: the grid test checks each season against its
    own grid, so the winter bars are simply ON grid — never flagged,
    nothing to block, and the whole series reads clean. (The first
    production rebuild exposed the old behaviour: all 3,047 correct
    winter bars flagged as off-grid.)"""
    from app.database import SessionLocal
    from app.services.candle_audit import audit, grid_check, season_check

    db = SessionLocal()
    try:
        for i in range(40):                        # winter at 22:00 UTC
            _add(db, "DSTAWARE", "1d", JAN + i * DAY, 100.0 + i)
        for i in range(40):                        # summer at 21:00 UTC
            _add(db, "DSTAWARE", "1d", JUL + i * DAY, 200.0 + i)
        db.commit()
        sc = season_check(db, "DSTAWARE", "1d")
        g = grid_check(db, "DSTAWARE", "1d")
        rep = audit(db, ["DSTAWARE"], ["1d"])
    finally:
        db.close()
    assert sc["state"] == "SEASON_AWARE"
    assert "ON grid, not anomalies" in sc["note"]
    assert g["state"] == "CLEAN" and g["offgrid"] == []
    assert "season's own grid" in g["note"]
    assert rep["verdict"] == "NO PROVABLE CORRUPTION"
    assert rep["purge_block"] == []


def test_offgrid_in_a_season_aware_series_is_provable(client):
    """The payoff of the two-grid test: a stray bar off BOTH seasonal
    grids in an otherwise-correct series is now provable and purgeable —
    the post-rebuild cleanup path."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit

    db = SessionLocal()
    try:
        for i in range(40):
            _add(db, "DSTSTRAY", "1d", JAN + i * DAY, 100.0 + i)
        for i in range(40):
            _add(db, "DSTSTRAY", "1d", JUL + i * DAY, 200.0 + i)
        stray = _add(db, "DSTSTRAY", "1d", JUL + 45 * DAY + 2 * HOUR, 9.0)
        db.commit()
        stray_id = stray.id
        rep = audit(db, ["DSTSTRAY"], ["1d"])
    finally:
        db.close()
    assert rep["offgrid_ids"] == [stray_id]
    assert rep["purge_block"] == []
    assert rep["provable_ids"] == [stray_id]


def test_scalar_masquerade_does_not_reach_two_grid_mode(client):
    """A scalar series whose shifted-winter copies nearly out-vote the
    real winter grid must NOT be read as season-aware — the 90%%
    dominance floor keeps it in modal mode where the copies are flagged."""
    from app.database import SessionLocal
    from app.services.candle_audit import grid_check

    db = SessionLocal()
    try:
        for i in range(40):                        # scalar winter at 21:00
            _add(db, "DSTMASQ", "1d", JAN_SCALAR + i * DAY, 100.0 + i)
        for i in range(40):                        # summer at 21:00
            _add(db, "DSTMASQ", "1d", JUL + i * DAY, 200.0 + i)
        for i in range(30):                        # shifted winter copies
            _add(db, "DSTMASQ", "1d", JAN_SCALAR + i * DAY + HOUR, 100.0 + i)
        db.commit()
        g = grid_check(db, "DSTMASQ", "1d")
    finally:
        db.close()
    assert g["state"] == "OFFGRID_FOUND"
    assert isinstance(g["dominant_residue"], int), "modal mode, not seasonal"
    assert len(g["offgrid"]) == 30


def test_single_season_series_admits_it_cannot_answer(client):
    from app.database import SessionLocal
    from app.services.candle_audit import season_check

    db = SessionLocal()
    try:
        for i in range(30):
            _add(db, "DSTONE", "1d", JUL + i * DAY, 100.0 + i)
        db.commit()
        sc = season_check(db, "DSTONE", "1d")
    finally:
        db.close()
    assert sc["state"] == "SINGLE_SEASON"
    assert "cannot be answered" in sc["note"]


def test_dst_boundary_arithmetic():
    """v5.213 — the broker's seasons are NEW YORK's (second Sunday of
    March, first Sunday of November), not Europe's. This test used to
    pin the last Sundays of March and October; the reporter's own log of
    2026-11-01 says otherwise (app/services/broker_clock.py)."""
    from app.services.candle_audit import is_summer

    assert is_summer(datetime(2026, 7, 1, tzinfo=timezone.utc)) is True
    assert is_summer(datetime(2026, 1, 1, tzinfo=timezone.utc)) is False
    # THE WEEKS BETWEEN THE TWO CALENDARS: Europe is on winter time, the
    # broker is still at UTC+3. The old rule answered False here.
    assert is_summer(datetime(2026, 10, 28, 12, tzinfo=timezone.utc)) is True
    assert is_summer(datetime(2026, 3, 17, 12, tzinfo=timezone.utc)) is True
    assert is_summer(datetime(2026, 3, 3, 12, tzinfo=timezone.utc)) is False
    assert is_summer(datetime(2026, 11, 2, 12, tzinfo=timezone.utc)) is False
    # Within two hours of the switch: no answer, rather than a wrong one.
    assert is_summer(datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc)) is None
    assert is_summer(datetime(2026, 3, 8, 7, 30, tzinfo=timezone.utc)) is None
    # The European switch is an ordinary moment now.
    assert is_summer(datetime(2026, 10, 25, 1, 30, tzinfo=timezone.utc)) is True


def test_mixed_offsets_block_the_purge_entirely(client):
    """Production shows GOLD dailies at 00:00 UTC (a +0 offset — the old
    'Assuming 0' fallback) beside 4h rows at +3600 (a +2 offset). Two
    episodes in one dataset: nothing may be deleted until they are
    separated."""
    from app.database import SessionLocal
    from app.services.candle_audit import audit

    db = SessionLocal()
    try:
        clean = _series(db, "TWOBAD", "4h", 4 * HOUR, n=40)
        _add(db, "TWOBAD", "4h", int(clean[-1].ts.timestamp()) + HOUR, 1.0)
        _add(db, "TWOBAD", "4h", int(clean[-2].ts.timestamp()) + 2 * HOUR, 2.0)
        db.commit()
        rep = audit(db, ["TWOBAD"], ["4h"])
    finally:
        db.close()
    assert rep["direction"]["direction"] == "MIXED"
    assert rep["provable_ids"] == [], "MIXED must flag nothing as provable"
    assert any("more than one bad offset" in b for b in rep["purge_block"])


def test_cli_refuses_to_purge_while_a_question_is_open(client, monkeypatch,
                                                       capsys):
    """The gate must hold at the COMMAND, because that is what a tired
    operator types at 2am. Blocked report + --purge --yes must delete
    nothing and exit non-zero."""
    import sys

    from app.database import SessionLocal
    from app.models.trading import Candle
    from scripts import audit_candle_offsets as cli

    db = SessionLocal()
    try:
        # A SCALAR series (both seasons on one grid) with planted
        # off-grid copies: candidates exist and the DST question is
        # live, so the purge must refuse. (v4.47: a SEASON_AWARE series
        # no longer blocks — it reads clean structurally — so the gate
        # is exercised on the case that still needs it.)
        for i in range(40):                        # winter at 21:00 UTC
            _add(db, "CLIGATE", "1d", JAN_SCALAR + i * DAY, 100.0 + i)
        for i in range(40):                        # summer at 21:00 UTC
            _add(db, "CLIGATE", "1d", JUL + i * DAY, 200.0 + i)
        for i in range(5):                         # shifted copies
            _add(db, "CLIGATE", "1d", JUL + i * DAY + HOUR, 200.0 + i)
        db.commit()
        before = db.query(Candle).filter(Candle.symbol == "CLIGATE").count()
    finally:
        db.close()

    monkeypatch.setattr(sys, "argv",
                        ["audit", "--symbols", "CLIGATE", "--tfs", "1d",
                         "--purge", "--yes"])
    rc = cli.main()
    out = capsys.readouterr().out
    assert rc == 2, "a blocked purge must exit non-zero"
    assert "REFUSING TO PURGE" in out and "PURGE BLOCKED" in out
    assert "SCALAR_SUSPECTED" in out

    db = SessionLocal()
    try:
        after = db.query(Candle).filter(Candle.symbol == "CLIGATE").count()
    finally:
        db.close()
    assert after == before, "nothing may be deleted while a question is open"


def test_wipe_refuses_without_a_backup_and_without_proven_depth(
        client, tmp_path):
    """THE NO-UNDO GATE (bot box, 21 Aug). A wrong timestamp can be
    recomputed; a bar MT5 will not re-serve is gone forever. So a wipe
    needs two proofs — a dump that actually mentions the symbol, and a
    recent probe showing the terminal serves at least what the table
    holds. Every refusal below is one Shyam could otherwise hit at 2am.
    """
    import pytest

    from app.database import SessionLocal
    from app.models.trading import Candle, FeedDepthProbe
    from app.models.user import utcnow
    from app.services.candle_audit import wipe_series

    db = SessionLocal()
    try:
        _series(db, "WIPEME", "1d", DAY, n=30, start=JUL)
        _series(db, "WIPEME", "4h", 4 * HOUR, n=30)
        _series(db, "KEEPME", "1d", DAY, n=30, start=JUL)

        # No sweep-everything path to typo into.
        with pytest.raises(ValueError):
            wipe_series(db, "", "1d")
        with pytest.raises(ValueError):
            wipe_series(db, "WIPEME", "")

        # Nothing proven at all: dry run REPORTS the blockers…
        dry = wipe_series(db, "WIPEME", "1d")
        assert dry["deleted"] == 0 and len(dry["blocked"]) == 2
        assert any("NO VERIFIED BACKUP" in b for b in dry["blocked"])
        assert any("DEPTH NOT PROVEN" in b for b in dry["blocked"])
        # …and the real thing REFUSES rather than reporting.
        with pytest.raises(PermissionError):
            wipe_series(db, "WIPEME", "1d", dry_run=False)
        assert db.query(Candle).filter(Candle.symbol == "WIPEME",
                                       Candle.tf == "1d").count() == 30

        # A file is not a backup: too small, then wrong table.
        tiny = tmp_path / "tiny.sql"
        tiny.write_text("COPY candles ...")
        assert any("not a dump" in b for b in
                   wipe_series(db, "WIPEME", "1d",
                               dump_path=str(tiny))["blocked"])
        wrong = tmp_path / "wrong.sql"
        wrong.write_text("KEEPME\n" + "x" * 9000)
        assert any("does not appear" in b for b in
                   wipe_series(db, "WIPEME", "1d",
                               dump_path=str(wrong))["blocked"])

        good_dump = tmp_path / "candles.sql"
        good_dump.write_text("COPY candles ...\nWIPEME\t1d\t...\n"
                             + "x" * 9000)

        # A probe that is too SHALLOW is the whole point: 12 < 30 rows.
        db.add(FeedDepthProbe(symbol="WIPEME", tf="1d", requested=20000,
                              returned=12, source="mt5:test"))
        db.commit()
        blocked = wipe_series(db, "WIPEME", "1d",
                              dump_path=str(good_dump))["blocked"]
        assert len(blocked) == 1 and "TOO_SHALLOW" in blocked[0]
        # The message names how many LEGITIMATE bars are at risk, not the
        # raw shortfall — rows we intend to delete are not a loss.
        assert "at least 18 legitimate bar(s)" in blocked[0]

        # A probe deep enough but STALE is not evidence about today's
        # terminal. Its own symbol, because depth_status reads the NEWEST
        # probe — as it should, a fresh shallow reading outranks an old
        # deep one.
        _series(db, "WIPESTALE", "1d", DAY, n=30, start=JUL)
        db.add(FeedDepthProbe(symbol="WIPESTALE", tf="1d", requested=20000,
                              returned=5000, source="mt5:test",
                              created_at=utcnow() - timedelta(days=3)))
        db.commit()
        stale_dump = tmp_path / "stale.sql"
        stale_dump.write_text("COPY candles ...\nWIPESTALE\t1d\n"
                              + "x" * 9000)
        blocked = wipe_series(db, "WIPESTALE", "1d",
                              dump_path=str(stale_dump))["blocked"]
        assert len(blocked) == 1 and "PROBE_STALE" in blocked[0]

        # Both proofs in hand: it finally runs, and stays scoped.
        db.add(FeedDepthProbe(symbol="WIPEME", tf="1d", requested=20000,
                              returned=5000, source="mt5:test"))
        db.commit()
        ok = wipe_series(db, "WIPEME", "1d", dry_run=False,
                         dump_path=str(good_dump))
        assert ok["deleted"] == 30 and ok["blocked"] == []
        assert db.query(Candle).filter(Candle.symbol == "WIPEME",
                                       Candle.tf == "1d").count() == 0
        # The other timeframe and the other symbol are untouched.
        assert db.query(Candle).filter(Candle.symbol == "WIPEME",
                                       Candle.tf == "4h").count() == 30
        assert db.query(Candle).filter(Candle.symbol == "KEEPME").count() == 30
    finally:
        db.close()


def test_depth_probe_absence_is_a_refusal_not_a_default(client):
    """No probe must never read as 'fine' — the platform cannot ask MT5
    anything, and silence is the least safe thing to assume."""
    from app.database import SessionLocal
    from app.services.candle_audit import depth_status

    db = SessionLocal()
    try:
        _series(db, "NOPROBE", "1d", DAY, n=25, start=JUL)
        st = depth_status(db, "NOPROBE", "1d")
    finally:
        db.close()
    assert st["state"] == "NO_PROBE" and st["safe"] is False
    assert st["stored_rows"] == 25
    assert "mt5_reporter.py depth" in st["note"]


def test_depth_probe_lands_on_the_door_the_reporter_actually_knocks_on(
        client, user_client):
    """v4.44 REGRESSION. v4.43 put this endpoint on /webhooks/brain/*,
    which authenticates with X-Brain-Secret — a header the reporter does
    not send, because it authenticates with its API key like every other
    heartbeat. The probe's POST 401'd and the audit went on reporting
    NO_PROBE: the endpoint existed, the caller was refused, and the only
    symptom was an absence somewhere else.

    So the test uses the SAME credential the agent uses, and checks the
    probe actually changes the wipe gate from NO_PROBE to DEEP_ENOUGH.
    """
    from app.database import SessionLocal
    from app.services.candle_audit import depth_status

    db = SessionLocal()
    try:
        _series(db, "DEPTHOK", "1d", DAY, n=25, start=JUL)
    finally:
        db.close()

    r = user_client.post("/api-access/keys/new",
                         data={"label": "depth", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]

    resp = user_client.post(
        "/api/v1/heartbeat/feed-depth",
        headers={"Authorization": f"Bearer {key}"},
        json={"source": "mt5:test", "probes": [
            {"symbol": "DEPTHOK", "tf": "1d", "requested": 20000,
             "returned": 9000, "oldest_ts": 1180000000,
             "newest_ts": 1780000000, "error": ""}]})
    assert resp.status_code == 200, resp.text
    assert resp.json()["stored"] == 1

    db = SessionLocal()
    try:
        st = depth_status(db, "DEPTHOK", "1d")
    finally:
        db.close()
    assert st["state"] == "DEEP_ENOUGH" and st["safe"] is True
    assert st["probe"]["returned"] == 9000

    # And the wrong door is GONE — behaviourally, not by reading the
    # routing table: one surface, not two half-working ones.
    gone = client.post("/webhooks/brain/feed-depth",
                       headers={"X-Brain-Secret": "test-brain-secret"},
                       json={"source": "x", "probes": []})
    assert gone.status_code == 404


def test_depth_probe_canonicalises_the_broker_name(client, user_client):
    """The agent probes XAUUSD; the table stores GOLD. If the probe were
    filed under the raw name it would gate nothing at all."""
    from app.database import SessionLocal
    from app.services.candle_audit import depth_status

    r = user_client.post("/api-access/keys/new",
                         data={"label": "depth2", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    resp = user_client.post(
        "/api/v1/heartbeat/feed-depth",
        headers={"Authorization": f"Bearer {key}"},
        json={"source": "mt5:test", "probes": [
            {"symbol": "XAUUSD", "tf": "4h", "requested": 20000,
             "returned": 20000}]})
    assert resp.status_code == 200
    assert resp.json()["probes"][0]["symbol"] == "GOLD"

    db = SessionLocal()
    try:
        assert depth_status(db, "GOLD", "4h")["probe"]["returned"] == 20000
    finally:
        db.close()


def test_shortfall_that_is_entirely_corruption_is_named_not_feared(
        client, tmp_path):
    """MEASURED ON PRODUCTION, 2026-08-21. GOLD 1d: 7,684 stored, 201
    off-grid, MT5 serves 7,483 — and 7684 − 201 = 7483 exactly. Every
    legitimate bar is recoverable and the entire gap IS the corruption.
    Reporting that as 'would destroy 201 bars' would be the opposite of
    the truth, so the state says so — while still refusing until a human
    passes the narrow override."""
    from app.database import SessionLocal
    from app.models.trading import Candle, FeedDepthProbe
    from app.services.candle_audit import depth_status, wipe_series

    db = SessionLocal()
    try:
        clean = _series(db, "SHORTOK", "1d", DAY, n=40, start=JUL)
        # 5 provably off-grid rows, exactly like the incident's phantoms.
        for r in clean[:5]:
            _add(db, "SHORTOK", "1d", int(r.ts.timestamp()) + HOUR, 9.0)
        db.commit()
        # 45 stored, 5 flagged, MT5 serves the 40 legitimate ones.
        db.add(FeedDepthProbe(symbol="SHORTOK", tf="1d", requested=20000,
                              returned=40, source="mt5:test"))
        db.commit()
        st = depth_status(db, "SHORTOK", "1d")
        assert st["stored_rows"] == 45 and st["flagged_rows"] == 5
        assert st["shortfall"] == 5 and st["legit_rows"] == 40
        assert st["state"] == "SHORTFALL_IS_FLAGGED" and st["safe"] is False
        assert "The gap IS the corruption" in st["note"]

        dump = tmp_path / "d.sql"
        dump.write_text("COPY candles\nSHORTOK\t1d\n" + "x" * 9000)
        # Refused by default…
        assert wipe_series(db, "SHORTOK", "1d",
                           dump_path=str(dump))["blocked"]
        # …and allowed by the narrow override.
        ok = wipe_series(db, "SHORTOK", "1d", dry_run=False,
                         dump_path=str(dump), accept_shortfall=True)
        assert ok["blocked"] == [] and ok["deleted"] == 45
        assert db.query(Candle).filter(Candle.symbol == "SHORTOK").count() == 0
    finally:
        db.close()


def test_the_override_cannot_rescue_a_real_shortfall(client, tmp_path):
    """THE LINE THAT MATTERS. If the missing bars are NOT accounted for
    by flagged rows, they are real history the terminal will not give
    back — and accept_shortfall must do nothing at all."""
    from app.database import SessionLocal
    from app.models.trading import Candle, FeedDepthProbe
    from app.services.candle_audit import depth_status, wipe_series

    db = SessionLocal()
    try:
        clean = _series(db, "SHORTBAD", "1d", DAY, n=40, start=JUL)
        for r in clean[:2]:
            _add(db, "SHORTBAD", "1d", int(r.ts.timestamp()) + HOUR, 9.0)
        db.commit()
        # 42 stored, 2 flagged, MT5 serves only 30: ten real bars at risk.
        db.add(FeedDepthProbe(symbol="SHORTBAD", tf="1d", requested=20000,
                              returned=30, source="mt5:test"))
        db.commit()
        st = depth_status(db, "SHORTBAD", "1d")
        assert st["state"] == "TOO_SHALLOW"
        assert "at least 10 legitimate bar(s)" in st["note"]

        dump = tmp_path / "d2.sql"
        dump.write_text("COPY candles\nSHORTBAD\t1d\n" + "x" * 9000)
        blocked = wipe_series(db, "SHORTBAD", "1d", dump_path=str(dump),
                              accept_shortfall=True)["blocked"]
        assert blocked and "TOO_SHALLOW" in blocked[0], (
            "the override must be narrow: it clears a shortfall that is "
            "provably corruption, never one that is real history")
        import pytest

        with pytest.raises(PermissionError):
            wipe_series(db, "SHORTBAD", "1d", dry_run=False,
                        dump_path=str(dump), accept_shortfall=True)
        assert db.query(Candle).filter(
            Candle.symbol == "SHORTBAD").count() == 42
    finally:
        db.close()


def test_exact_depth_match_is_independent_evidence(client):
    """MEASURED ON ALL FOUR 1d SERIES, 2026-08-21. If the flagged rows
    were legitimate other-season bars, MT5 would serve about `stored`.
    It served exactly `stored - flagged` every time. That is the broker
    itself confirming the rows are surplus — no grid argument involved —
    and it is the evidence that answers 'off-grid rows span seasons'."""
    from app.database import SessionLocal
    from app.models.trading import FeedDepthProbe
    from app.services.candle_audit import depth_status

    db = SessionLocal()
    try:
        clean = _series(db, "EXACTM", "1d", DAY, n=40, start=JUL)
        for r in clean[:6]:
            _add(db, "EXACTM", "1d", int(r.ts.timestamp()) + HOUR, 9.0)
        db.commit()
        db.add(FeedDepthProbe(symbol="EXACTM", tf="1d", requested=20000,
                              returned=40, source="mt5:test"))   # == 46 - 6
        db.commit()
        exact = depth_status(db, "EXACTM", "1d")

        # Covered but NOT exact: 46 stored, 6 flagged, legit 40, MT5
        # serves 42 — inside the flagged gap, so still safe, but the
        # counts do not line up to the row.
        near = _series(db, "NEAREXACT", "1d", DAY, n=40, start=JUL)
        for r in near[:6]:
            _add(db, "NEAREXACT", "1d", int(r.ts.timestamp()) + HOUR, 9.0)
        db.commit()
        db.add(FeedDepthProbe(symbol="NEAREXACT", tf="1d", requested=20000,
                              returned=42, source="mt5:test"))
        db.commit()
        inexact = depth_status(db, "NEAREXACT", "1d")
    finally:
        db.close()

    assert exact["state"] == "SHORTFALL_IS_FLAGGED"
    assert exact["exact_match"] is True
    assert "independent confirmation" in exact["note"]

    # Covered, but NOT exact: still safe to proceed, and the stronger
    # claim is withheld rather than stretched to fit.
    assert inexact["state"] == "SHORTFALL_IS_FLAGGED"
    assert inexact["exact_match"] is False
    assert "independent confirmation" not in inexact["note"]


def test_wipe_refuses_a_freshly_rebuilt_series(client, tmp_path):
    """REPLAY OF 2026-08-21 13:0x. The wipe command was re-run from
    shell history minutes after the rebuild and deleted 7,483 freshly
    corrected rows. A series showing the two-grid seasonal shape with
    nothing off-grid and no twins must refuse a wipe unless
    --wipe-rebuilt is passed explicitly."""
    import pytest

    from app.database import SessionLocal
    from app.models.trading import Candle, FeedDepthProbe
    from app.services.candle_audit import wipe_series

    db = SessionLocal()
    try:
        for i in range(40):                        # winter at 22:00 UTC
            _add(db, "REPASTE", "1d", JAN + i * DAY, 100.0 + i)
        for i in range(40):                        # summer at 21:00 UTC
            _add(db, "REPASTE", "1d", JUL + i * DAY, 200.0 + i)
        db.add(FeedDepthProbe(symbol="REPASTE", tf="1d", requested=20000,
                              returned=100, source="mt5:test"))
        db.commit()
        dump = tmp_path / "d.sql"
        dump.write_text("COPY candles\nREPASTE\t1d\n" + "x" * 9000)

        # Both original proofs in hand — and it still refuses.
        res = wipe_series(db, "REPASTE", "1d", dump_path=str(dump))
        assert any("LOOKS FRESHLY REBUILT" in b for b in res["blocked"])
        with pytest.raises(PermissionError):
            wipe_series(db, "REPASTE", "1d", dry_run=False,
                        dump_path=str(dump))
        assert db.query(Candle).filter(
            Candle.symbol == "REPASTE").count() == 80

        # The explicit flag is the only way through.
        ok = wipe_series(db, "REPASTE", "1d", dry_run=False,
                         dump_path=str(dump), force_rebuilt=True)
        assert ok["deleted"] == 80
    finally:
        db.close()


def test_losing_the_upsert_race_does_not_kill_the_batch(client, monkeypatch):
    """OBSERVED LIVE 2026-08-21 14:42. The live 60s cycle and a deep
    backfill upserted the same bar concurrently; both SELECTed nothing,
    both INSERTed, and the loser's unique-violation crashed the whole
    450-candle batch as a 500. The race is simulated by making the
    lookup miss once while the row exists — the recovery path must
    update the winner's row and keep the batch alive."""
    import time as _time

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.routers import webhooks as wh

    base = int(_time.time()) // 900 * 900 - 900 * 50
    bars = [{"ts": base + i * 900, "o": 1.0, "h": 2.0, "l": 0.5,
             "c": 1.5, "v": 10} for i in range(3)]

    db = SessionLocal()
    try:
        # The "winner" already inserted bar 0 with different prices.
        wh.upsert_candles_report(db, "RACE", "15m", [dict(bars[0], c=9.9)],
                                 source="winner")
        db.commit()

        real = wh._find_candle
        missed = {"n": 0}

        def lying_lookup(dbs, symbol, tf, ts):
            # Miss exactly once, on the contested bar — the race.
            if missed["n"] == 0 and int(ts.timestamp()) == base:
                missed["n"] += 1
                return None
            return real(dbs, symbol, tf, ts)

        monkeypatch.setattr(wh, "_find_candle", lying_lookup)
        rep = wh.upsert_candles_report(db, "RACE", "15m", bars,
                                       source="backfill")
        db.commit()
    finally:
        db.close()

    assert rep["stored"] == 3, "the batch must survive the lost race"
    db = SessionLocal()
    try:
        row = db.query(Candle).filter_by(symbol="RACE", tf="15m").order_by(
            Candle.ts.asc()).first()
        assert row.close == 1.5 and row.source == "backfill", (
            "the loser's values must land on the winner's row")
        assert db.query(Candle).filter_by(symbol="RACE",
                                          tf="15m").count() == 3
    finally:
        db.close()


def test_a_probe_that_returns_its_full_request_is_censored_not_shallow(client):
    """OBSERVED 2026-08-21. Probes asked for 20,000 and got exactly
    20,000 while tables held 20,171 — and the gate announced
    'wiping would destroy 171 legitimate bars'. False: nobody had asked
    MT5 for more than 20,000. A full-request return proves only 'at
    least N', so the honest state is CENSORED with instructions, never
    a loss claim. The distinction matters: TOO_SHALLOW says the history
    does not exist, CENSORED says we did not look far enough."""
    from app.database import SessionLocal
    from app.models.trading import FeedDepthProbe
    from app.services.candle_audit import depth_status

    db = SessionLocal()
    try:
        _series(db, "CENSOR", "1d", DAY, n=50, start=JUL)
        db.add(FeedDepthProbe(symbol="CENSOR", tf="1d", requested=40,
                              returned=40, source="mt5:test"))
        db.commit()
        censored = depth_status(db, "CENSOR", "1d")

        # Same shortfall, but the probe asked for MORE than it got: the
        # terminal really is the limit, and that claim stands.
        _series(db, "GENUINE", "1d", DAY, n=50, start=JUL)
        db.add(FeedDepthProbe(symbol="GENUINE", tf="1d", requested=20000,
                              returned=40, source="mt5:test"))
        db.commit()
        genuine = depth_status(db, "GENUINE", "1d")
    finally:
        db.close()

    assert censored["state"] == "PROBE_CENSORED" and censored["safe"] is False
    assert "measured our own ceiling" in censored["note"]
    assert "BB_DEPTH_PROBE_BARS above 50" in censored["note"]
    assert "destroy" not in censored["note"], "must not claim data loss"

    assert genuine["state"] == "TOO_SHALLOW"
    assert "legitimate bar(s)" in genuine["note"]


def test_one_refusal_does_not_abort_the_whole_sweep(client, tmp_path,
                                                    monkeypatch, capsys):
    """REPLAY OF 2026-08-21 17:00. A --yes sweep wiped four SILVER
    timeframes, hit the freshly-rebuilt guard on the fifth, raised, and
    left BTC ENTIRELY UNTOUCHED — a half-done rebuild that read like a
    finished command. The refusal was right; aborting the loop was not.
    The sweep must continue, report REFUSED, and exit non-zero."""
    import sys

    from app.database import SessionLocal
    from app.models.trading import Candle, FeedDepthProbe
    from scripts import audit_candle_offsets as cli

    db = SessionLocal()
    try:
        # SWEEPA 1d: freshly-rebuilt shape -> will be refused.
        for i in range(40):
            _add(db, "SWEEPA", "1d", JAN + i * DAY, 100.0 + i)
        for i in range(40):
            _add(db, "SWEEPA", "1d", JUL + i * DAY, 200.0 + i)
        # SWEEPB 1d: ordinary scalar series -> must still be wiped.
        _series(db, "SWEEPB", "1d", DAY, n=30, start=JUL)
        for sym in ("SWEEPA", "SWEEPB"):
            db.add(FeedDepthProbe(symbol=sym, tf="1d", requested=99999,
                                  returned=9000, source="mt5:test"))
        db.commit()
    finally:
        db.close()

    dump = tmp_path / "sweep.sql"
    dump.write_text("COPY candles\nSWEEPA\t1d\nSWEEPB\t1d\n" + "x" * 9000)
    monkeypatch.setattr(sys, "argv",
                        ["audit", "--symbols", "SWEEPA,SWEEPB", "--tfs", "1d",
                         "--wipe", "--yes", "--dump-file", str(dump)])
    rc = cli.main()
    out = capsys.readouterr().out

    assert rc == 2, "a refused series must still fail the exit code"
    assert "REFUSED" in out and "LOOKS FRESHLY REBUILT" in out
    assert "re-read this list before assuming" in out

    db = SessionLocal()
    try:
        # The protected one survived; the one AFTER it was still done.
        assert db.query(Candle).filter_by(symbol="SWEEPA").count() == 80
        assert db.query(Candle).filter_by(symbol="SWEEPB").count() == 0
    finally:
        db.close()
