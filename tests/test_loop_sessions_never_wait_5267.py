"""5.267 — A SESSION USED ON THE EVENT LOOP NEVER WAITS FOR THE WORKER THREADS' POOL.

About thirty routes are `async def` and query the database right in their body — the EA telemetry doors, the brain's
mirror doors among them. Such a query runs ON the event loop. When the worker's pool (5 + 10) is empty it waited for
a connection; but the worker threads give a connection back in a request's teardown, and the teardown is scheduled by
the very loop that is waiting. Nothing can move until the pool's 30 s timeout — and the next door post does it again.
Reproduced on a throwaway Postgres (docs/CHANGELOG.md 5.267): sixty ordinary requests take 2 s; the same sixty with
thirty door posts among them were still unanswered after 120 s.

The cure is not a bigger pool (the wait is circular at any size) and not a shorter timeout. A session whose
transaction BEGINS on the loop gets its connection from a second engine with no pool at all (`NullPool`: open, use,
close), so it can never wait on connections the threads hold. A session in a worker thread uses the pool exactly as
before. The choice is made once per transaction, so one transaction never spans two connections.
"""
from __future__ import annotations

import asyncio

from sqlalchemy import text
from sqlalchemy.pool import NullPool


def _bind_of(db):
    db.execute(text("select 1"))
    return db.get_bind()


def test_a_thread_session_uses_the_pool_exactly_as_before(client):
    from app.database import SessionLocal, engine

    db = SessionLocal()
    try:
        assert _bind_of(db) is engine
    finally:
        db.close()


def test_a_session_used_on_the_event_loop_uses_the_engine_without_a_pool(client):
    from app.database import SessionLocal, engine, loop_engine

    assert isinstance(loop_engine.pool, NullPool)
    assert not isinstance(engine.pool, NullPool)
    assert str(loop_engine.url) == str(engine.url) and loop_engine.dialect.name == engine.dialect.name

    async def on_loop():
        db = SessionLocal()
        try:
            return _bind_of(db)
        finally:
            db.close()

    assert asyncio.run(on_loop()) is loop_engine


def test_the_choice_holds_for_the_whole_transaction_and_is_made_again_after_it(client):
    """Begun on the loop, continued in a thread: still ONE connection, so a write is never split across two.

    Measured through the pool's own count, with ONE query per step and no helper that asks for the bind: `execute`
    asks for the bind BEFORE it begins the transaction, and a first version of this change chose twice."""
    from app.database import SessionLocal, engine, loop_engine

    db = SessionLocal()
    before = engine.pool.checkedout()

    async def one_query_on_the_loop():
        db.execute(text("select 1"))

    try:
        asyncio.run(one_query_on_the_loop())
        assert db.in_transaction() and engine.pool.checkedout() == before      # not from the pool
        db.execute(text("select 1"))                                           # same transaction, in a thread
        assert engine.pool.checkedout() == before, "one transaction took a second connection"
        assert db.get_bind() is loop_engine
        db.commit()
        db.execute(text("select 1"))                                           # a NEW transaction, in a thread
        assert engine.pool.checkedout() == before + 1 and db.get_bind() is engine
        db.rollback()
        asyncio.run(one_query_on_the_loop())
        assert engine.pool.checkedout() == before and db.get_bind() is loop_engine
    finally:
        db.close()
    assert engine.pool.checkedout() == before


def test_a_closed_session_used_again_chooses_again(client):
    from app.database import SessionLocal, engine, loop_engine

    db = SessionLocal()

    async def one_query_on_the_loop():
        db.execute(text("select 1"))

    try:
        asyncio.run(one_query_on_the_loop())
        assert db.get_bind() is loop_engine
        db.close()
        db.execute(text("select 1"))
        assert db.get_bind() is engine
    finally:
        db.close()


def test_what_a_loop_session_writes_a_thread_session_reads(client):
    """Two engines, one database: nothing is hidden from the other side after commit."""
    from app.database import SessionLocal
    from app.models.platform import SystemSetting

    key = "test_5267_loop_write"

    async def write():
        db = SessionLocal()
        try:
            db.add(SystemSetting(key=key, value="x"))
            db.commit()
        finally:
            db.close()

    asyncio.run(write())
    db = SessionLocal()
    try:
        row = db.query(SystemSetting).filter_by(key=key).first()
        assert row is not None and row.value == "x"
        db.delete(row)
        db.commit()
    finally:
        db.close()


def test_the_session_still_reports_the_pooled_engine_as_its_bind_attribute(client):
    """`db.bind.dialect.name` is read in the code (admin, stock hunter); it must keep answering."""
    from app.database import SessionLocal, engine

    db = SessionLocal()
    try:
        assert db.bind is engine
    finally:
        db.close()
