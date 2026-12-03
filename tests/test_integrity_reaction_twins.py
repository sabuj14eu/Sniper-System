"""`event_reactions` — the same measurement stored twice (1,017 duplicate (event, asset, ruleset) on the box).

A second row for one (event, asset, ruleset) is BY DESIGN when a macro leg became measurable after the blind
period: the recorder never edits a row, it writes a newer one and the read model takes the newest. What is NOT by
design is the same measurement written twice: an asset named twice in one event's list, or two passes that both
read "nothing stored" before either wrote. The writer now asks the database, not its pass-start snapshot, right
before it writes; and `scripts/dedupe_reaction_twins.py` (dry run by default) tells an exact copy from history.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.platform import QuarantinedRow
from app.models.trading import EconomicEvent, EventReaction
from tests.test_event_reaction import _clean, _event, _mk_candles, _pre

NOW = datetime(2019, 3, 13, 12, 0, tzinfo=timezone.utc)      # a Wednesday no seed and no other test writes into
ACTOR = "pytest-owner"


@pytest.fixture
def db(client):
    s = SessionLocal()
    _clean(s, "RXT_A", "RXT_B")
    yield s
    _clean(s, "RXT_A", "RXT_B")
    s.query(EconomicEvent).filter(EconomicEvent.title.like("RXT-%")).delete(synchronize_session=False)
    s.commit()
    s.close()


@pytest.fixture
def dump(tmp_path):
    p = tmp_path / "backup.sql.gz"
    p.write_bytes(os.urandom(20_000))
    return str(p)


def _measurable(db, asset, when):
    _pre(db, asset, when, 30)
    _mk_candles(db, asset, when, 8, step=2.0)


def _rows(db, asset):
    db.expire_all()
    return db.query(EventReaction).filter_by(asset=asset).order_by(EventReaction.id).all()


def test_an_asset_named_twice_in_one_event_is_measured_into_one_row(db):
    from app.services import reaction as rx

    when = NOW - timedelta(days=1)
    _measurable(db, "RXT_A", when)
    _event(db, "RX-twin list", when, ["RXT_A", "RXT_A"])
    rx.record_reactions(db, now=NOW)
    assert len(_rows(db, "RXT_A")) == 1


def test_a_pass_whose_snapshot_is_stale_does_not_write_the_same_measurement_again(db, monkeypatch):
    """Two passes at once (the minute sweep and the page's Record button): the second read "nothing stored" before
    the first committed. The snapshot is taken at the start of a pass; the write must ask the table."""
    from app.services import reaction as rx

    when = NOW - timedelta(days=1)
    _measurable(db, "RXT_A", when)
    _event(db, "RX-twin race", when, ["RXT_A"])
    assert rx.record_reactions(db, now=NOW) == 1
    monkeypatch.setattr(rx, "_newest_stored", lambda _db, _ids: {})          # the other pass's view: nothing yet
    assert rx.record_reactions(db, now=NOW) == 0
    assert len(_rows(db, "RXT_A")) == 1


def _copy(db, row, **changes):
    cols = {c.name: getattr(row, c.name) for c in EventReaction.__table__.columns if c.name not in ("id", "created_at")}
    cols.update(changes)
    twin = EventReaction(**cols, created_at=row.created_at + timedelta(minutes=changes.pop("_later", 5)))
    db.add(twin)
    db.commit()
    return twin.id


def test_the_tool_archives_exact_copies_and_leaves_superseded_history(db, dump, capsys):
    from app.services import reaction as rx
    from scripts import dedupe_reaction_twins as tool

    when = NOW - timedelta(days=1)
    for asset in ("RXT_A", "RXT_B"):
        _measurable(db, asset, when)
    ev = _event(db, "RX-twin tool", when, ["RXT_A", "RXT_B"])
    assert rx.record_reactions(db, now=NOW) == 2
    a, b = _rows(db, "RXT_A")[0], _rows(db, "RXT_B")[0]
    copy1, copy2 = _copy(db, a), _copy(db, a)                                    # the same measurement, three times
    newer = _copy(db, b, dxy_state="OK", dxy_dir="DOWN", dxy_base=105.0, dxy_h2=104.0)   # a leg measured later: history
    args = ["--event-id", str(ev.id)]

    assert tool.main(args) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "exact copies that would be archived: 2" in out
    assert "superseded history (by design, never touched): 1" in out
    assert len(_rows(db, "RXT_A")) == 3

    base = [*args, "--apply", "--yes", "--actor", ACTOR, "--backup-file", dump]
    assert tool.main([*base, "--expect", "5"]) == 2 and len(_rows(db, "RXT_A")) == 3
    capsys.readouterr()
    assert tool.main([*base, "--expect", "2"]) == 0
    out = capsys.readouterr().out
    batch = out.split("batch ")[1].split()[0]
    assert [r.id for r in _rows(db, "RXT_A")] == [a.id]                          # the first written stays
    assert [r.id for r in _rows(db, "RXT_B")] == [b.id, newer]                   # history is not a duplicate
    held = db.query(QuarantinedRow).filter_by(batch=batch).all()
    assert {(q.source_table, q.source_pk) for q in held} == {("event_reactions", copy1), ("event_reactions", copy2)}

    from scripts import quarantine_seed

    assert quarantine_seed.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert [r.id for r in _rows(db, "RXT_A")] == [a.id, copy1, copy2]


def test_the_calendar_writer_does_not_store_one_event_twice_in_a_batch(client, db):
    """`economic_events` has no unique key; the writer's own check must hold inside one posted batch too."""
    item = {"title": "RXT-batch CPI", "currency": "USD", "impact": "high", "event_time": "2019-03-12T12:30:00+00:00"}
    r = client.post("/webhooks/brain/news", headers={"X-Brain-Secret": "test-brain-secret"},
                    json={"events": [item, dict(item)]})
    assert r.status_code == 200, r.text
    assert db.query(EconomicEvent).filter_by(title="RXT-batch CPI").count() == 1


def test_a_re_post_updates_the_row_at_that_time_and_never_retimes_a_neighbour_onto_it(client, db):
    """Two rows of one title ten minutes apart (the feed moved a release and both were stored). A re-post of the
    later one used to take whichever row the database returned first, and could retime the EARLIER row onto the
    later one's minute: two rows, one key."""
    from datetime import datetime as dt

    a = _event(db, "RXT-neighbour", dt(2019, 3, 12, 12, 30, tzinfo=timezone.utc), ["RXT_A"])
    b = _event(db, "RXT-neighbour", dt(2019, 3, 12, 12, 40, tzinfo=timezone.utc), ["RXT_A"])
    r = client.post("/webhooks/brain/news", headers={"X-Brain-Secret": "test-brain-secret"},
                    json=[{"title": "RXT-neighbour", "currency": "USD", "event_time": "2019-03-12T12:40:00+00:00",
                           "actual": "3.1%"}])
    assert r.status_code == 200, r.text
    db.expire_all()
    rows = {e.id: e for e in db.query(EconomicEvent).filter_by(title="RXT-neighbour").all()}
    assert rows[b.id].actual == "3.1%" and rows[a.id].actual is None
    assert rows[a.id].event_time.minute == 30 and rows[b.id].event_time.minute == 40
