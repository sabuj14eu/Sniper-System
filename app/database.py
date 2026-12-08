import asyncio

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings

settings = get_settings()

_CONNECT_ARGS = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=_CONNECT_ARGS)

# v5.267 — A SESSION USED ON THE EVENT LOOP NEVER WAITS FOR THE WORKER THREADS' POOL.
# About thirty routes are `async def` and query in their body (the EA telemetry doors, the brain's mirror doors), so
# their queries run ON the event loop. With the pool above empty, such a query waited for a connection — and the
# threads give connections back in a request's teardown, which the waiting loop itself must schedule. Nothing moved
# until the 30 s pool timeout, and the next door post did it again (8 Dec 2026, 18:20–18:27 UTC; reproduced, see
# docs/CHANGELOG.md 5.267). A bigger pool does not cure a circular wait and no pool number is changed here: a
# transaction that BEGINS on the loop takes its connection from this second engine, which has no pool (open, use,
# close), so it cannot wait on what the threads hold. Thread sessions use `engine` exactly as before.
loop_engine = create_engine(settings.database_url, connect_args=_CONNECT_ARGS, poolclass=NullPool)

_BIND_KEY = "_bb_bind_for_this_transaction"


def _on_event_loop() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


class _Session(Session):
    """The app's session. Its engine is chosen where a transaction begins, once per transaction: on the event loop
    `loop_engine`, anywhere else the pooled `engine`. One transaction never spans two connections."""

    def get_bind(self, mapper=None, **kw):
        # Kept from the FIRST ask, not from the first ask inside a transaction: `execute` asks for the bind before
        # it begins the transaction, so a choice kept only "when in a transaction" was made twice for one
        # transaction — once on the loop, once in a thread — and the transaction held two connections (measured
        # while writing this, 8 Dec 2026). Forgotten when the outermost transaction ends (the listener below).
        bind = self.__dict__.get(_BIND_KEY)
        if bind is None:
            bind = self.__dict__[_BIND_KEY] = loop_engine if _on_event_loop() else super().get_bind(mapper, **kw)
        return bind

    def close(self):
        super().close()
        self.__dict__.pop(_BIND_KEY, None)       # a closed session that is used again chooses again


@event.listens_for(_Session, "after_transaction_end")
def _forget_the_bind(session, transaction):
    if transaction.parent is None:               # the outermost transaction ended (not a savepoint)
        session.__dict__.pop(_BIND_KEY, None)


SessionLocal = sessionmaker(bind=engine, class_=_Session, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Import all model modules so metadata is complete before create_all.
    from app import models  # noqa: F401

    # v5.225 — FOUR workers run this at the same second. `create_all` asks "does the table exist?" and then
    # creates it; when a release adds a table (5.224: registration_attempts) two workers both hear "no", both
    # CREATE, and PostgreSQL refuses the slower one on its own catalogue (pg_type_typname_nsp_index /
    # pg_class_relname_nsp_index). That worker died at import and was restarted by its master — three
    # tracebacks in the 5.224 deploy log and nothing else, but a worker must not die of losing a race. The
    # loser asks again: by then the table is there and the second pass creates nothing. A second failure is
    # not a race and is raised as it is.
    from sqlalchemy.exc import DBAPIError

    try:
        Base.metadata.create_all(bind=engine)
    except DBAPIError:
        Base.metadata.create_all(bind=engine)
