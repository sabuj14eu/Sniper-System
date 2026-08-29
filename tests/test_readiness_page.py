"""v4.83 — 🛫 the weekly Autonomy Readiness page.

Laws it must obey: the platform AUTHORS NOTHING (verbatim render, tone
from the report's own emoji, counts of its own words); history is
append-only; a missed week renders OVERDUE loudly; absence renders as a
fact with the instruction for filling it.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import BrainArtifact
from app.models.user import utcnow

REPORT = """# AUTONOMY READINESS — 2026-08-30
VERDICT: 🟡 SHADOW ONLY — MORE EVIDENCE REQUIRED
data integrity PASS: clean
entry engine PASS: built, tested, dry-run live
management replay NOT RUN: Monday work
execution safety DEVELOPING: US30 probe pending
"""


def _push(db, title, text, days_old=0.0):
    db.add(BrainArtifact(kind="doc", system="v7", title=title,
                         payload={"title": title,
                                  "path": f"docs/{title}",
                                  "markdown": text},
                         created_at=utcnow() - timedelta(days=days_old)))


def test_readiness_board_renders_verbatim_and_counts_own_words(user_client):
    db = SessionLocal()
    try:
        db.query(BrainArtifact).filter(
            BrainArtifact.title.contains("AUTONOMY_READINESS")).delete(
            synchronize_session=False)
        _push(db, "AUTONOMY_READINESS_2026-08-23.md",
              REPORT.replace("🟡", "🔴"), days_old=7)
        _push(db, "AUTONOMY_READINESS_2026-08-30.md", REPORT, days_old=0)
        db.commit()
        from app.services.readiness import board

        r = board(db)
        assert r["present"] and not r["overdue"]
        c = r["current"]
        assert "🟡" in c["verdict"] and c["tone"] == "yellow"
        assert c["counts"]["PASS"] == 2
        assert c["counts"]["NOT RUN"] == 1
        assert c["counts"]["DEVELOPING"] == 1
        # history keeps last week, with ITS own tone
        assert len(r["history"]) == 1 and r["history"][0]["tone"] == "red"
        page = user_client.get("/readiness").text
        assert "SHADOW ONLY" in page and "never a re-grade" in page
        assert "previous weeks" in page
    finally:
        db.query(BrainArtifact).filter(
            BrainArtifact.title.contains("AUTONOMY_READINESS")).delete(
            synchronize_session=False)
        db.commit()
        db.close()


def test_missed_week_is_loud_and_absence_is_a_fact(user_client):
    db = SessionLocal()
    try:
        from app.services.readiness import board

        r = board(db)
        assert not r["present"] and "never invents" in r["note"]
        page = user_client.get("/readiness").text
        assert "no readiness report has been pushed yet" in page

        _push(db, "AUTONOMY_READINESS_old.md", REPORT, days_old=12)
        db.commit()
        r = board(db)
        assert r["overdue"] and "ceremony has been missed" in r["overdue_note"]
        page = user_client.get("/readiness").text
        assert "⛔" in page
    finally:
        db.query(BrainArtifact).filter(
            BrainArtifact.title.contains("AUTONOMY_READINESS")).delete(
            synchronize_session=False)
        db.commit()
        db.close()
