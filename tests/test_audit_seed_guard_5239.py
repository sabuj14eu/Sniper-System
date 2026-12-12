"""Audit DB-17, the code half (v5.239) — the seeder refuses production.

`scripts/seed.py` writes fabricated trades and signals. It had no guard and
was once run against production. It now refuses when the environment is
production, before anything is opened or written, and has no override.

These tests never touch a real database: the refusal is proven with the
database handles replaced by tripwires, and the non-production run goes to a
private in-memory SQLite.
"""
import inspect
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import scripts.seed as seed


def _tripwire(name):
    def boom(*a, **kw):
        raise AssertionError(f"{name} was reached in a production environment")
    return boom


def _arm(monkeypatch):
    monkeypatch.setattr(seed, "init_db", _tripwire("init_db"))
    monkeypatch.setattr(seed, "SessionLocal", _tripwire("SessionLocal"))


def _counts(client):
    from app.database import SessionLocal
    from app.models.trading import Signal, Trade
    from app.models.user import User

    db = SessionLocal()
    try:
        return tuple(db.query(m).count() for m in (User, Signal, Trade))
    finally:
        db.close()


@pytest.mark.parametrize("env", ["production", "Production", " PRODUCTION ", "prod", "live"])
def test_refuses_when_settings_say_production(client, monkeypatch, env):
    before = _counts(client)
    _arm(monkeypatch)
    monkeypatch.delenv("BB_ENV", raising=False)
    monkeypatch.setattr(seed, "get_settings",
                        lambda: SimpleNamespace(env=env, is_production=env == "production"))
    with pytest.raises(SystemExit) as exc:
        seed.main()
    assert exc.value.code not in (0, None)             # a non-zero exit for `python -m scripts.seed`
    assert "REFUSED" in str(exc.value) and "production" in str(exc.value) and "Nothing was written" in str(exc.value)
    assert _counts(client) == before


def test_refuses_when_only_the_process_env_says_production(client, monkeypatch):
    """The second witness: settings cached as development, BB_ENV production."""
    before = _counts(client)
    _arm(monkeypatch)
    monkeypatch.setenv("BB_ENV", "production")
    with pytest.raises(SystemExit) as exc:
        seed.main()
    assert "BB_ENV='production'" in str(exc.value)
    assert _counts(client) == before


def test_refuses_on_is_production_alone(monkeypatch):
    _arm(monkeypatch)
    monkeypatch.delenv("BB_ENV", raising=False)
    monkeypatch.setattr(seed, "get_settings", lambda: SimpleNamespace(env="", is_production=True))
    with pytest.raises(SystemExit):
        seed.main()


def test_there_is_no_override(client, monkeypatch):
    before = _counts(client)
    _arm(monkeypatch)
    monkeypatch.setattr(seed, "get_settings", lambda: SimpleNamespace(env="production", is_production=True))
    for name in ("SEED_FORCE", "BB_SEED_FORCE", "BB_ALLOW_SEED", "FORCE", "BB_SEED_ALLOW_PRODUCTION"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setattr(sys, "argv", ["scripts.seed", "--force", "--yes", "--production", "--i-know"])
    with pytest.raises(SystemExit):
        seed.main()
    assert _counts(client) == before
    # and none can be passed: the entry points take no argument and read no argv
    assert not inspect.signature(seed.main).parameters
    assert not inspect.signature(seed.refuse_in_production).parameters
    src = inspect.getsource(seed)
    assert "argv" not in src and "argparse" not in src
    body = src[src.index("def main()"):]
    assert body.index("refuse_in_production()") < body.index("init_db()")


def test_runs_outside_production(client, monkeypatch):
    """The suite's own seeding (conftest) ran under a non-production env…"""
    from app.config import get_settings

    assert not get_settings().is_production
    seed.refuse_in_production()                        # returns, raises nothing
    users, signals, trades = _counts(client)
    assert users >= 2                                  # the demo admin and demo user it created

    # …and a full run into a private, empty in-memory database writes the fixtures.
    from app import models  # noqa: F401
    from app.database import Base
    from app.models.trading import Signal
    from app.models.user import User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    private = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(seed, "init_db", lambda: None)
    monkeypatch.setattr(seed, "SessionLocal", private)
    seed.main()
    db = private()
    try:
        assert db.query(User).filter_by(phone="+10000000000").count() == 1
        assert db.query(Signal).count() == 80
    finally:
        db.close()
        engine.dispose()
