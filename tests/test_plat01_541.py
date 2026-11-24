"""v5.41 — PLAT01: a stale UNIQUE index is code ahead of its migration.

Production /register returned 500 for every new user: the per-bot
bot_settings migration's DROP named a constraint, the unique INDEX
ix_bot_settings_user_id survived, and the two-row provisioning
(v18 + v7) the model allows was refused by the database. Three organs:
the guard sees a stray unique index (DOWN, with the DROP); the register
form says what happened instead of a 500; a script writes the v7 rows the
migration's INSERT never could.
"""
import os

from sqlalchemy import text

from tests.test_schema_guard_526 import _fresh_engine


def test_a_stray_unique_index_is_down_with_the_drop():
    from app.services.schema_guard import DOWN, MATCH, check_schema

    eng, path = _fresh_engine()
    try:
        assert check_schema(eng)["state"] == MATCH
        with eng.begin() as cx:                       # production's exact shape: same NAME, unique
            cx.execute(text("DROP INDEX ix_bot_settings_user_id"))
            cx.execute(text("CREATE UNIQUE INDEX ix_bot_settings_user_id ON bot_settings (user_id)"))
        r = check_schema(eng)
        assert r["state"] == DOWN
        assert r["stray_unique"] == ["bot_settings.ix_bot_settings_user_id (user_id)"]
        assert "DROP INDEX IF EXISTS ix_bot_settings_user_id;" in r["ddl"]
        with eng.begin() as cx:                       # the ceremony: drop, recreate non-unique
            cx.execute(text("DROP INDEX ix_bot_settings_user_id"))
            cx.execute(text("CREATE INDEX ix_bot_settings_user_id ON bot_settings (user_id)"))
        assert check_schema(eng)["state"] == MATCH
    finally:
        eng.dispose()
        os.remove(path)


def test_register_refused_by_a_constraint_is_an_error_message_not_a_500(client):
    from app.database import engine

    # The seeded table already holds two rows per user, so the stray index is
    # reproduced for NEW users only (a partial unique index) — the refusal
    # the second provisioning row meets is the same one production met.
    with engine.begin() as cx:
        top = cx.execute(text("SELECT COALESCE(MAX(user_id), 0) FROM bot_settings")).scalar()
        cx.execute(text(f"CREATE UNIQUE INDEX plat01_stray ON bot_settings (user_id) WHERE user_id > {top}"))
    try:
        from tests.conftest import clear_registration_log, registration_fields

        clear_registration_log()
        r = client.post("/register", data={
            "email": "plat01@example.com", "password": "plat01pass", "name": "Plat01",
            "accept_terms": "on", "accept_risk": "on", **registration_fields()})
        assert r.status_code == 200
        assert "database refused it" in r.text
        assert "Nothing" in r.text
    finally:
        with engine.begin() as cx:
            cx.execute(text("DROP INDEX plat01_stray"))
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    try:
        assert db.query(User).filter_by(email="plat01@example.com").first() is None   # nothing created
    finally:
        db.close()


def test_backfill_writes_only_the_missing_v7_rows(client):
    from app.database import SessionLocal
    from app.models.trading import BotSettings
    from app.models.user import User
    from scripts.backfill_v7_settings import run

    db = SessionLocal()
    try:
        uid = db.query(User).filter_by(phone="+10000000001").first().id
        row = db.query(BotSettings).filter_by(user_id=uid, bot="v7").first()
        assert row is not None
        db.delete(row)
        db.commit()
        dry = run(db)
        assert uid in dry["missing"] and dry["after"] is None
        assert db.query(BotSettings).filter_by(user_id=uid, bot="v7").first() is None
        done = run(db, apply=True)
        assert done["after"]["v7"] == done["before"].get("v7", 0) + len(done["missing"])
        assert db.query(BotSettings).filter_by(user_id=uid, bot="v7").first() is not None
        assert run(db, apply=True)["missing"] == []                                 # idempotent
    finally:
        db.close()
