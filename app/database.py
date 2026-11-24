from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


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
