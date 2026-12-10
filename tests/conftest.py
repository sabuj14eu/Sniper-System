import os
import sys
from pathlib import Path

# Test database + deterministic secrets, set before the app imports settings.
os.environ["BB_DATABASE_URL"] = "sqlite:///./test_brotherbot.db"
os.environ["BB_SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["BB_BRAIN_WEBHOOK_SECRET"] = "test-brain-secret"
os.environ["BB_SWEEPER_ENABLED"] = "false"
os.environ["BB_COT_PULL_IN_APP"] = "false"
os.environ["BB_NOWCAST_LIVE_IN_APP"] = "false"  # v5.275: no first-print fetch or call-writing thread under pytest
os.environ["BB_STRESS_PULL_IN_APP"] = "false"  # v5.268: no FRED fetch thread under pytest
os.environ["BB_MACRO_PULL_IN_APP"] = "false"  # v5.136: no FRED fetch thread under pytest   # v5.111: a sweep in a test must not start a real CFTC fetch thread (sqlite lock)
os.environ["BB_COOKIE_SECURE"] = "false"      # TestClient speaks http://testserver
os.environ["BB_REG_DNS_CHECK"] = "false"      # v5.224: no resolver under pytest; the DNS reader is tested on its own
os.environ["BB_REG_POW_BITS"] = "8"            # v5.224: the browser proof at a size Python solves in microseconds

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    for f in ("test_brotherbot.db",):
        if os.path.exists(f):
            os.remove(f)
    from app.main import app
    import scripts.seed as seed

    # The schema used to be created only as a SIDE EFFECT of importing
    # app.main, which calls init_db() at module level. That made fixture
    # setup depend on IMPORT ORDER: any test that imported app.main first
    # left this fixture deleting the file AFTER the schema was built, and
    # the pool still holding a connection to the now-unlinked inode. The
    # symptom was "attempt to write a readonly database" from the seeder —
    # a message that points at permissions, which were never the problem.
    # Dispose, then build explicitly. Both are idempotent, so this costs
    # nothing and removes the ordering hazard rather than documenting it.
    from app.database import engine, init_db

    engine.dispose()
    init_db()

    seed.main()
    with TestClient(app) as c:
        yield c
    if os.path.exists("test_brotherbot.db"):
        os.remove("test_brotherbot.db")


@pytest.fixture(scope="session")
def user_client(client):
    """Separate client instance so login state never leaks into `client`."""
    from app.main import app
    from app.services import ratelimit

    ratelimit.reset_all()
    c = TestClient(app)
    c.post("/login", data={"phone": "+10000000001", "password": "demo1234"})
    return c


@pytest.fixture(scope="session")
def admin_client(client):
    """Depends on `client` so the seeded DB exists even when a test module
    using only admin_client runs standalone."""
    from app.main import app

    c = TestClient(app)
    c.post("/login", data={"phone": "+10000000000", "password": "admin1234"})
    return c


def page_content(text: str) -> str:
    """A rendered page minus the volatile chrome, for assertions about
    CONTENT — specifically "this number must not be displayed".

    Every page carries the v4.3 server-anchored clock as
    `data-server-ms="<13-digit epoch>"`. That number changes each render,
    so any `"<digits>" not in page.text` assertion silently became a
    coin-flip the moment the clock shipped: `"81"` appears in a random
    13-digit number roughly one run in ten. Caught as an intermittent
    failure of test_stale_bias_never_renders_as_zone, which had nothing
    to do with stale bias.
    """
    import re

    return re.sub(r'data-server-ms="\d+"', "", text)


def registration_fields(**overrides) -> dict:
    """v5.224 — what a real browser adds to the registration form: a signed
    ticket issued long enough ago to be a person, the proof the page's script
    computes, the answer to the visible question, and EMPTY honeypots. Tests
    that register through the form merge this into their data; a test of the
    guard overrides one field to break exactly one thing."""
    import time

    from app.services import reg_guard

    t = reg_guard.issue_ticket(now=time.time() - 30)
    fields = {"ticket": t["ticket"], "pow": reg_guard.solve_pow(t["nonce"], t["pow_bits"]),
              "answer": str(t["a"] + t["b"]), "website": "", "fax_number": ""}
    fields.update(overrides)
    return fields


def clear_registration_log() -> None:
    """Every test client posts from the same address ("testclient"), and the
    guard counts posts per address per hour: a test that registers starts
    from an empty log so an earlier test's posts are not its rate limit."""
    from app.database import SessionLocal
    from app.models.platform import RegistrationAttempt

    db = SessionLocal()
    try:
        db.query(RegistrationAttempt).delete()
        db.commit()
    finally:
        db.close()
