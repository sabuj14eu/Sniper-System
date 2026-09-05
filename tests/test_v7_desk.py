"""v4.14 — the v7 Desk: a mirror, and nothing but a mirror.

The user asked for this page three times. Its whole value is that it
shows what v7 SAID, so these tests pin the mirror property: the platform
computes nothing, absent means UNKNOWN, silence is nameable, and the
page can never reach the bot.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _clear(db):
    from app.models.trading import BrainArtifact, DecisionEvent

    db.query(BrainArtifact).filter(BrainArtifact.kind.in_(
        ("v7_heartbeat", "v7_status", "v7_state"))).delete(synchronize_session=False)
    db.query(DecisionEvent).filter_by(system="v7").delete(synchronize_session=False)
    db.commit()


def test_no_v7_feed_says_so_and_explains_how_to_switch_it_on(user_client):
    """An empty page must TEACH, not just be blank: v7 does not post here
    until PLATFORM_URL/PLATFORM_SECRET are set on the bot box, and the
    page says exactly that instead of looking broken.

    (Asserted against the template, because the shared test database
    already carries v7 rows from other modules — the empty branch cannot
    be produced there without deleting another test's fixtures.)"""
    from pathlib import Path

    tpl = Path("app/templates/dash/v7.html").read_text()
    assert "{% if not v.symbols %}" in tpl               # the branch exists
    assert "The v7 feed is not switched on yet" in tpl
    assert "PLATFORM_SECRET" in tpl and "INTEGRATION_V7.md" in tpl
    assert "honest state, not an error" in tpl
    assert user_client.get("/v7").status_code == 200


def test_a_missing_heartbeat_is_unknown_never_healthy():
    from app.database import SessionLocal
    from app.services.v7_view import status

    db = SessionLocal()
    _clear(db)
    st = status(db)
    assert st["state"] == "UNKNOWN"
    assert st["equity"] is None and st["open_slots"] is None
    assert "not the same as healthy" in st["note"]
    db.close()


def test_the_heartbeat_names_live_paused_stale_and_down(client):
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services.v7_view import DOWN_AFTER_S, STALE_AFTER_S, status

    db = SessionLocal()
    _clear(db)

    def post(**p):
        client.post("/webhooks/brain/artifact", headers=H,
                    json={"kind": "v7_status", "generated_at": utcnow().isoformat(), **p})

    post(equity=1000.0, open_slots="1/4", bridge="OK")
    st = status(db)
    assert st["state"] == "LIVE" and st["equity"] == 1000.0 and st["bridge"] == "OK"

    _clear(db)
    post(paused="ai_budget", equity=1000.0)
    st = status(db)
    assert st["state"] == "PAUSED" and st["paused"] == "ai_budget"
    assert "not looking" in st["note"]          # the distinction that matters

    row = (db.query(BrainArtifact).filter_by(kind="v7_status")
           .order_by(BrainArtifact.created_at.desc()).first())
    row.generated_at = utcnow() - timedelta(seconds=STALE_AFTER_S + 30)
    db.commit()
    assert status(db)["state"] == "STALE"       # a pause does not outrank staleness
    row.generated_at = utcnow() - timedelta(seconds=DOWN_AFTER_S + 30)
    db.commit()
    assert status(db)["state"] == "DOWN"
    _clear(db)
    db.close()


def test_the_live_emitters_heartbeat_kind_and_field_names_resolve(client):
    """v7's real emitter (core/v7_status.py on the bot box) posts
    kind="v7_heartbeat" with hard_stopped / bridge_ok / balance /
    total_wins / open_slots-as-dict. The card must read THOSE names —
    this pins the wire contract from the bot side, not our guess."""
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.v7_view import status

    db = SessionLocal()
    _clear(db)
    client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "generated_at": utcnow().isoformat(),
        "system": "v7", "paused": False, "hard_stopped": False,
        "consecutive_losses": 1, "total_trades": 170,
        "total_wins": 81, "total_losses": 89,
        "day_pnl": 12.1, "week_pnl": -3.4, "balance": 6698.2,
        "bridge_ok": True,
        "open_slots": {"metals": {"symbol": "SILVER", "ticket": 42,
                                  "side": "BUY", "mae": 0.2, "mfe": 0.5},
                       "crypto": None, "forex": None, "other": None}})
    st = status(db)
    assert st["state"] == "LIVE"
    assert st["equity"] == 6698.2          # balance is v7's word for it
    assert st["bridge"] == "OK"            # bridge_ok=True, displayed
    assert st["record"] == "W81 / L89"     # composed from v7's own counters
    assert "1/4" in st["open_slots"] and "SILVER" in st["open_slots"]
    assert st["kill"] is None              # hard_stopped=False is not a kill

    # hard_stopped=True is v7's kill switch and must outrank PAUSED
    _clear(db)
    client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "generated_at": utcnow().isoformat(),
        "hard_stopped": True, "bridge_ok": False})
    st = status(db)
    assert st["state"] == "KILLED" and st["kill"] == "hard_stopped"
    assert st["bridge"] == "DOWN"          # False must not render UNKNOWN
    _clear(db)
    db.close()


def test_a_row_without_a_symbol_is_not_a_market(client):
    """A stray record with symbol 'NONE' once produced a literal NONE card
    on the page. Placeholder symbols are not markets."""
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent
    from app.services.v7_view import symbols

    db = SessionLocal()
    db.add(DecisionEvent(system="v7", symbol="NONE", status="rejected"))
    db.commit()
    assert "NONE" not in symbols(db)
    db.query(DecisionEvent).filter_by(system="v7", symbol="NONE").delete()
    db.commit()
    db.close()


def test_the_page_shows_v7s_verdict_and_the_gate_that_stopped_it(user_client, client):
    from app.database import SessionLocal
    from app.services.v7_view import desk, gate_distribution

    db = SessionLocal()
    _clear(db)
    db.close()
    for body in (
        {"system": "v7", "symbol": "ETHEREUM", "direction": "SELL",
         "status": "rejected", "reason": "GATE-RR R:R 0.82 below minimum 1.0"},
        {"system": "v7", "symbol": "GOLD", "direction": "BUY",
         "status": "blocked", "reason": "GATE-SLOT metals slot held"},
        {"system": "v7", "symbol": "SILVER", "direction": "BUY",
         "status": "executed", "reason": "PASSED"},
    ):
        assert client.post("/webhooks/brain/decision", headers=H,
                           json=body).status_code == 200

    db = SessionLocal()
    d = desk(db)
    # ETHEREUM must have canonicalized to ETH on ingest (v4.13)
    assert "ETH" in d["symbols"] and "ETHEREUM" not in d["symbols"]
    stance = {c["symbol"]: c["stance"] for c in d["cards"]}
    assert stance["SILVER"] == "TRADE" and stance["ETH"] == "NO TRADE"
    gates = {g["gate"] for g in gate_distribution(db)}
    assert any("GATE-RR" in g for g in gates)
    assert not any("PASSED" in g for g in gates)     # a pass is not a gate
    db.close()

    page = user_client.get("/v7").text
    assert "GATE-RR" in page and "Why v7 did NOT trade" in page
    # counts only: the page must not imply a frequent gate is a wrong one
    assert "A frequent gate is not thereby a wrong" in page


def test_the_v7_page_computes_nothing_and_cannot_reach_the_bot():
    """The mirror property, checked as source: no engine call, no order
    path. If a future session wants v7 levels recomputed, it has to break
    this test on purpose."""
    from pathlib import Path

    src = Path("app/services/v7_view.py").read_text()
    code = "".join("\n".join(
        ln for ln in src.splitlines() if not ln.strip().startswith("#")
    ).split('"""')[::2])
    for forbidden in ("tf_candidate", "autonomous_candidate", "build_plan",
                      "scenarios_for", "place_order", "dispatch", "requests.",
                      "httpx"):
        assert forbidden not in code, forbidden


def test_the_page_survives_a_live_broker_order(user_client, client):
    """Caught by the full suite: the template read `t.entry` and the Trade
    column is `entry_price`, so /v7 threw a 500 the moment the user had an
    open order on a v7 symbol — the exact moment the page matters most.
    Jinja's undefined error only fires when the branch is reached, which
    is why the page looked fine in isolation."""
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent, Trade
    from app.models.user import User

    db = SessionLocal()
    user = db.query(User).filter_by(phone="+10000000001").first()
    db.query(Trade).filter_by(symbol="V7LIVE").delete()
    db.query(DecisionEvent).filter_by(symbol="V7LIVE").delete()
    db.add(DecisionEvent(system="v7", symbol="V7LIVE", direction="BUY",
                         status="executed", reason="PASSED"))
    db.add(Trade(user_id=user.id, symbol="V7LIVE", direction="BUY", lots=0.01,
                 entry_price=100.0, sl=95.0, tp=110.0, status="open"))
    db.commit()
    db.close()

    r = user_client.get("/v7")
    assert r.status_code == 200
    assert "broker truth" in r.text and "V7LIVE" in r.text

    db = SessionLocal()
    db.query(Trade).filter_by(symbol="V7LIVE").delete()
    db.query(DecisionEvent).filter_by(symbol="V7LIVE").delete()
    db.commit()
    db.close()


def test_the_page_is_in_the_sidebar(user_client):
    """The user asked three times and could not find it — the link being
    in the WORKSPACE group is part of the feature, not decoration."""
    body = user_client.get("/desk").text
    assert 'href="/v7"' in body and "v7 Desk" in body


# --- v4.16: reconciliation + the nightly evidence report -------------------

def _post_hb(client, **payload):
    from app.models.user import utcnow

    assert client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "generated_at": utcnow().isoformat(),
        **payload}).status_code == 200


def test_a_missing_reconciliation_is_unknown_not_all_clear(client):
    """The bot box asked for this explicitly, and the Freshness Law says it
    anyway: no evidence of a problem is not evidence of no problem."""
    from app.database import SessionLocal
    from app.services.v7_view import reconciliation, status

    db = SessionLocal()
    _clear(db)
    _post_hb(client, balance=1000.0, bridge_ok=True)
    rc = reconciliation(status(db))
    assert rc["state"] == "UNKNOWN" and rc["rows"] == []
    assert "NOT the same as all clear" in rc["note"]
    _clear(db)
    db.close()


def test_reconciliation_renders_v7s_own_labels_verbatim(client):
    """The two live oddities this was built for: US30 showing a REJECT
    beside two SELLs (MIXED_OWNERSHIP — one is v7's, one is not) and
    SILVER showing a BUY verdict beside a pending SELL LIMIT
    (NOT_PLACED_BY_V7 — v7's bridge sends DEAL only, it cannot place a
    pending). The platform states v7's label; it decides nothing."""
    from app.database import SessionLocal
    from app.services.v7_view import reconciliation, status

    db = SessionLocal()
    _clear(db)
    _post_hb(client, balance=1000.0, reconciliation=[
        {"symbol": "US30", "label": "MIXED_OWNERSHIP",
         "why": "one position is v7's, one is not; v7 holds at most one per class",
         "v7_stance": "REJECT", "v7_gate": "GATE-SLOT",
         "positions": [{"side": "SELL", "ticket": 111, "owner": "v7"},
                       {"side": "SELL", "ticket": 222, "owner": "manual"}]},
        {"symbol": "SILVER", "label": "NOT_PLACED_BY_V7",
         "why": "v7's bridge sends TRADE_ACTION_DEAL only and cannot place a pending",
         "v7_stance": "BUY", "positions": [{"side": "SELL LIMIT", "ticket": 333}]},
        {"symbol": "GOLD", "label": "CONSISTENT", "why": "", "positions": []},
    ])
    rc = reconciliation(status(db))
    assert rc["state"] == "OK" and len(rc["rows"]) == 3
    by = {r["symbol"]: r for r in rc["rows"]}
    assert by["US30"]["label"] == "MIXED_OWNERSHIP" and by["US30"]["tone"] == "info"
    assert by["SILVER"]["label"] == "NOT_PLACED_BY_V7"
    assert "cannot place a pending" in by["SILVER"]["why"]     # v7's words
    assert by["GOLD"]["tone"] == "ok"
    assert rc["counts"]["MIXED_OWNERSHIP"] == 1

    # an unrecognised label still renders rather than vanishing
    _clear(db)
    _post_hb(client, reconciliation=[{"symbol": "X", "label": "SOMETHING_NEW"}])
    rc = reconciliation(status(db))
    assert rc["rows"][0]["label"] == "SOMETHING_NEW"
    _clear(db)
    db.close()


def test_the_evidence_report_is_displayed_as_sent_never_recomputed(client):
    """The bot box's request, verbatim: 'display them as sent and don't
    recompute or re-threshold anything.' Every verdict comes from v7's own
    VALIDATE half of a 70/30 split."""
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services.v7_view import evidence

    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="v7_evidence").delete()
    db.commit()
    assert evidence(db)["state"] == "NONE"

    client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_evidence", "generated_at": utcnow().isoformat(),
        "gates": [{"gate": "GATE-AI-FILTER", "killed": 40, "resolved": 12,
                   "validate": {"n": 12, "win_rate": 0.25, "pf": 0.4,
                                "expectancy_r": -0.31},
                   "verdict": "UNPROVEN"}],
        "by_session": [{"key": "LONDON", "n": 31, "win_rate": 0.55, "pf": 1.4,
                        "expectancy_r": 0.18, "provisional": False,
                        "verdict": "STRONG"}],
        "by_symbol": [{"key": "GOLD", "n": 9, "win_rate": 0.33, "pf": 0.6,
                       "expectancy_r": -0.2, "provisional": True,
                       "verdict": "UNPROVEN"}],
        "excursions": {"median_stop_headroom_r": 0.42},
    })
    e = evidence(db)
    assert e["state"] == "OK"
    # values arrive untouched — no rounding, no re-derivation, no re-labelling
    assert e["gates"][0]["validate"]["win_rate"] == 0.25
    assert e["gates"][0]["verdict"] == "UNPROVEN"
    assert e["by_symbol"][0]["provisional"] is True
    assert e["excursions"]["median_stop_headroom_r"] == 0.42
    assert "never recomputed" in e["note"]
    db.query(BrainArtifact).filter_by(kind="v7_evidence").delete()
    db.commit()
    db.close()


def test_the_service_never_computes_a_win_rate_of_its_own():
    """Structural guard for 'display as sent': the module may READ these
    keys but must never build one. A second calculation here would be a
    second, quietly different truth about the same trades."""
    from pathlib import Path

    src = Path("app/services/v7_view.py").read_text()
    code = "".join("\n".join(
        ln for ln in src.splitlines() if not ln.strip().startswith("#")
    ).split('"""')[::2])
    for forbidden in ("win_rate =", "win_rate=", "pf =", "expectancy_r =",
                      "/ len(", "sum("):
        assert forbidden not in code, forbidden


# --- v4.17: setup edge, rendered as sent -----------------------------------

def _post_evidence(client, **payload):
    from app.models.user import utcnow

    assert client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_evidence", "generated_at": utcnow().isoformat(),
        **payload}).status_code == 200


def _fresh_evidence(db):
    from app.models.trading import BrainArtifact

    db.query(BrainArtifact).filter_by(kind="v7_evidence").delete()
    db.commit()


def test_setup_edge_absent_and_unavailable_are_different_states(client):
    """`{"state": "UNAVAILABLE"}` must show as that state — an empty table
    reads as 'measured, found nothing', which is the opposite."""
    from app.database import SessionLocal
    from app.services.v7_view import evidence

    db = SessionLocal()
    _fresh_evidence(db)
    _post_evidence(client, gates=[])
    se = evidence(db)["setup_edge"]
    assert se["state"] == "ABSENT" and "UNKNOWN, not absent" in se["note"]

    _fresh_evidence(db)
    _post_evidence(client, setup_edge={"state": "UNAVAILABLE"})
    se = evidence(db)["setup_edge"]
    assert se["state"] == "UNAVAILABLE" and se["families"] == []
    assert "not an empty result" in se["note"]
    _fresh_evidence(db)
    db.close()


def test_setup_edge_rows_and_verdicts_pass_through_untouched(client, user_client):
    """No label is ever upgraded, and coverage is shown with the warning
    that low coverage means NOT MEASURED rather than 'no edge'."""
    from app.database import SessionLocal
    from app.services.v7_view import evidence

    db = SessionLocal()
    _fresh_evidence(db)
    _post_evidence(client, setup_edge={
        "min_n": 20,
        "note": "VALIDATE half only",
        "families": [{
            "name": "session_grade", "title": "Session × grade",
            "dims": ["session", "grade"], "coverage_pct": 18,
            "hidden_thin": 4, "truncated": True,
            "proven": 0, "scored": 2, "uncovered": 37,
            "rows": [
                {"key": "LONDON|A", "parts": {"session": "LONDON", "grade": "A"},
                 "n": 24, "win_rate": 0.58, "pf": 1.6, "expectancy_r": 0.21,
                 "avg_win_r": 1.9, "avg_loss_r": -1.0,
                 "provisional": False, "verdict": "STRONG"},
                {"key": "ASIA|B", "parts": {"session": "ASIA", "grade": "B"},
                 "n": 6, "win_rate": 0.17, "pf": 0.3, "expectancy_r": -0.55,
                 "avg_win_r": 1.2, "avg_loss_r": -1.0,
                 "provisional": True, "verdict": "UNPROVEN"},
            ]}]})
    se = evidence(db)["setup_edge"]
    assert se["state"] == "OK" and se["min_n"] == 20
    fam = se["families"][0]
    assert fam["coverage_pct"] == 18 and fam["truncated"] is True
    assert fam["hidden_thin"] == 4 and fam["uncovered"] == 37
    rows = {r["key"]: r for r in fam["rows"]}
    # untouched: same numbers, same labels, no promotion of UNPROVEN
    assert rows["LONDON|A"]["win_rate"] == 0.58
    assert rows["ASIA|B"]["verdict"] == "UNPROVEN"
    assert rows["ASIA|B"]["provisional"] is True
    assert "NOT MEASURED" in se["caveat"] and "no edge" in se["caveat"]
    db.close()

    page = user_client.get("/v7").text
    assert "Setup edge" in page and "coverage 18%" in page
    assert "NOT MEASURED for the rest" in page       # the coverage warning
    assert "LONDON|A" in page and "PROVISIONAL" in page
    assert "thin row(s) hidden by v7" in page and "truncated by v7" in page

    db = SessionLocal()
    _fresh_evidence(db)
    db.close()


def test_a_down_bridge_makes_the_guard_money_unknown_and_names_the_account_state(client):
    """v5.25.4 — bot-side finding: EquityGuard money is fabricated while the
    bridge is down; the desk shows UNKNOWN, surfaces the bridge's reason,
    and calls the account a configured label until a login is measured."""
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services.v7_view import STATUS_KINDS, status

    db = SessionLocal()
    db.add(BrainArtifact(kind=list(STATUS_KINDS)[0], generated_at=utcnow(),
                         payload={"bridge_ok": False, "msg": "mt5 disconnected",
                                  "balance": 1000.0, "day_pnl": 12.5,
                                  "week_pnl": 40.0, "peak_balance": 1000.0}))
    db.commit()
    st = status(db)
    assert st["bridge"] == "DOWN" and st["bridge_down"] is True
    assert st["money_state"] == "UNKNOWN"
    assert st["equity"] is None and st["day_pnl"] is None and st["week_pnl"] is None
    assert st["bridge_msg"] == "mt5 disconnected"
    assert st["account"]["state"].startswith("CONFIGURED LABEL")
    db.add(BrainArtifact(kind=list(STATUS_KINDS)[0], generated_at=utcnow(),
                         payload={"bridge_ok": True, "balance": 5990.0,
                                  "account_login": "52834417", "trade_mode": "demo"}))
    db.commit()
    st = status(db)
    assert st["money_state"] == "MEASURED" and st["equity"] == 5990.0
    assert st["account"]["state"] == "MEASURED" and st["account"]["login"] == "52834417"
    db.close()
