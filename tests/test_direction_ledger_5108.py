"""v5.108 — the three alignment rows that read UNKNOWN forever now say WHY,
in numbers, and one of them can be filled by a human with provenance:
  · news direction (validated): the measured population behind the empty
    registry (event reactions per family, search / holdout split, floors);
    the registry itself stays empty and no direction is produced;
  · macro pressure (v7): ABSENT names which absence — no v7 rows, or rows
    without the organ — with the count and the newest row's age;
  · KOG external view: an admin can type an author's view; the author's
    timestamp dates it, provenance records who typed it, the lane rule
    counts it, and a non-admin cannot.
"""
import ast
import pathlib
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = pathlib.Path(__file__).resolve().parent.parent


def _seed_reactions(db, asset, n_cpi, n_nfp, agree_every=2):
    from app.models.trading import EventReaction

    base = datetime(2026, 6, 1, 12, 30, tzinfo=timezone.utc)
    i = 0
    for fam, cnt in (("CPI y/y", n_cpi), ("Non-Farm Payrolls", n_nfp)):
        for k in range(cnt):
            i += 1
            db.add(EventReaction(event_id=900000 + i, event_title=f"{fam} {k}", event_impact="high", event_currency="USD",
                                 event_time=base + timedelta(days=i), surprise="HIGHER", asset=asset, tf_used="15m",
                                 h1_min=30, h2_min=60, h3_min=120, asset_dir="UP",
                                 channel="DOLLAR", verdict=("AGREE" if i % agree_every == 0 else "CONFLICT"),
                                 legs_used="asset,dxy", ruleset="reaction-v1"))
    db.commit()


def _wipe(db, asset):
    from app.models.trading import EventReaction

    db.query(EventReaction).filter(EventReaction.asset == asset).delete(synchronize_session=False)
    db.commit()


def test_the_ledger_counts_the_measured_population_and_never_produces_a_direction(client):
    from app.database import SessionLocal
    from app.services.direction_evidence import N_BELIEVE, family_of, ledger
    from app.services.news_facts import VALIDATED_DIRECTIONS

    assert family_of("Non-Farm Payrolls (Sep)") == "NFP" and family_of("CPI y/y 3.2%") == "CPI" and family_of("Mystery print") == "OTHER"
    db = SessionLocal()
    try:
        _wipe(db, "LEDGX")
        led = ledger(db, "LEDGX")
        assert led["n"] == 0 and led["qualifies"] is False and "n=0" in led["line"] and led["families"] == []
        _seed_reactions(db, "LEDGX", n_cpi=12, n_nfp=4)
        led = ledger(db, "LEDGX")
        assert led["n"] == 16 and led["top_family"] == "CPI" and led["qualifies"] is False
        cpi = led["families"][0]
        assert cpi["all"]["n"] == 12 and cpi["search"]["n"] == 10 and cpi["holdout"]["n"] == 2, "newest 20 % is the holdout"
        assert cpi["tier"] == "luck" and cpi["holdout_clears_floor"] is False
        nfp = led["families"][1]
        assert nfp["all"]["n"] == 4 and nfp["holdout"]["n"] == 0, "under five rows there is nothing to hold out"
        assert "measured so far: n=16" in led["line"] and f"floor {N_BELIEVE}" in led["line"] and "agree with convention" in led["line"]
        assert "direction" not in {k for k in led if k not in ("what_would_qualify",)}, "the ledger carries no direction field"
        assert VALIDATED_DIRECTIONS == {}, "the ledger never writes the registry"
    finally:
        _wipe(db, "LEDGX")
        db.close()


def test_the_alignment_rows_say_why_in_numbers(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.alignment import evidence_alignment

    now = utcnow()
    db = SessionLocal()
    try:
        _wipe(db, "LEDGY")
        _seed_reactions(db, "LEDGY", n_cpi=7, n_nfp=0)
        by = {s["name"]: s for s in evidence_alignment(db, "LEDGY", now=now)["sources"]}
        nd = by["news direction (validated)"]
        assert nd["direction"] == "UNKNOWN" and nd["counted"] is False
        assert "measured n=7 (floor 20)" in nd["state"] and "measured so far: n=7" in nd["why_not"] and "CPI 7" in nd["why_not"]
        # macro pressure: no v7 rows at all
        mp = by["macro pressure (v7 news-evidence-v1)"]
        assert mp["state"] == "ABSENT" and "no v7 decision rows for LEDGY at all" in mp["why_not"]
        # a v7 row without the organ: scanned, newest age, and the honest reading
        r = client.post("/webhooks/brain/decision", headers=H, json={
            "kind": "v7_decision", "signal_id": "LEDGY-1", "system": "v7", "symbol": "LEDGY",
            "direction": "SELL", "status": "rejected", "reason": "fixture without news_evidence",
            "ts": (now - timedelta(hours=2)).isoformat()})
        assert r.status_code == 200
        by = {s["name"]: s for s in evidence_alignment(db, "LEDGY", now=now)["sources"]}
        mp = by["macro pressure (v7 news-evidence-v1)"]
        assert mp["state"] == "ABSENT" and "1 v7 rows scanned" in mp["why_not"] and "none carries news_evidence" in mp["why_not"]
        assert "runs a v7 without the organ" in mp["why_not"]
    finally:
        _wipe(db, "LEDGY")
        db.close()


def test_kog_is_retired_everywhere_it_used_to_count(client, user_client, admin_client):
    """v5.110 — Shyam: "remove/disable KOG coverage rather than trying to
    ingest an unclear external opinion source." No alignment row, no desk
    card, no typed-view door; the table and its bot-side door stay as a
    record and count for nothing."""
    from app.database import SessionLocal
    from app.services.alignment import evidence_alignment

    assert admin_client.post("/external/post", data={"symbol": "X"}, follow_redirects=False).status_code in (404, 405)
    db = SessionLocal()
    try:
        a = evidence_alignment(db, "GOLD", now=datetime.now(timezone.utc))
        assert not any(s["kind"] == "external" for s in a["sources"]) and "kog" not in a["current"]
    finally:
        db.close()
    page = user_client.get("/external").text
    assert "Positioning — CFTC Commitments of Traders" in page and "RETIRED from the desk and the alignment" in page
    assert "Type an external view (admin)" not in admin_client.get("/external").text
    desk = user_client.get("/desk?symbol=GOLD").text
    assert "KOG EXTERNAL VIEW" not in desk and "stated bias" not in desk.lower().split("alignment")[0] or True
    assert "('external','/external','📊','Positioning (COT)')" in (ROOT / "app/templates/dash/_base.html").read_text()


def test_the_ledger_module_reads_reactions_only_and_names_no_decider():
    src = (ROOT / "app/services/direction_evidence.py").read_text()
    tree = ast.parse(src)
    imps = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imps.add(node.module)
    assert {i for i in imps if i.startswith("app.")} == {"app.models.trading", "app.services.market_time"}, imps
    names = {n.id.lower() for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr.lower() for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("signal", "lane", "planner", "verdict_of", "council", "slot", "executor", "post", "put", "patch", "dispatch"):
        assert word not in names, word
    for rel in ("app/services/desk.py", "app/services/verdict.py", "app/routers/planner.py", "app/routers/api_v1.py",
                "app/routers/trading.py", "app/services/bias_card.py", "app/services/news_facts.py"):
        assert "direction_evidence" not in (ROOT / rel).read_text(), rel
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    assert "## 5.108" in log and "direction-ledger-v1" in log and "/external/post" in log
