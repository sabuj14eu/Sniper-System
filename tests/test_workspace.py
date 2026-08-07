"""Workstation pages: radar, watchlist, asset analysis, macro, council,
signal performance lab, trading calendar, onboarding."""

PAGES = [
    "/radar", "/watchlist", "/macro", "/council", "/signal-analytics",
    "/calendar", "/welcome",
]


def test_workspace_pages(user_client):
    for path in PAGES:
        r = user_client.get(path)
        assert r.status_code == 200, f"{path} -> {r.status_code}"


def test_asset_page(user_client):
    r = user_client.get("/asset/GOLD")
    assert r.status_code == 200 and "Brother Brain" in r.text
    assert user_client.get("/asset/NOPESYMBOL").status_code == 404


def test_overview_has_radar_and_four_truths(user_client):
    r = user_client.get("/dashboard")
    assert "Market Radar" in r.text
    for truth in ("Market truth", "Brain truth", "Execution truth", "Account truth"):
        assert truth in r.text


def test_signal_analytics_filters(user_client):
    r = user_client.get("/signal-analytics?symbol=GOLD&direction=BUY")
    assert r.status_code == 200 and "By grade" in r.text


def test_calendar_day_drilldown(user_client):
    r = user_client.get("/calendar")
    assert r.status_code == 200 and "Trading Calendar" in r.text
    r = user_client.get("/calendar?day=1")
    assert r.status_code == 200


def test_risk_center_gauges(user_client):
    r = user_client.get("/risk")
    assert "Daily loss" in r.text and "Consecutive losses" in r.text


def test_admin_owns_executor_accounts(client):
    from app.database import SessionLocal
    from app.models.trading import MT5Account
    from app.models.user import User

    db = SessionLocal()
    admin = db.query(User).filter_by(role="superadmin").first()
    logins = {a.login for a in db.query(MT5Account).filter_by(user_id=admin.id).all()}
    db.close()
    assert {"52901228", "52834417"} <= logins
