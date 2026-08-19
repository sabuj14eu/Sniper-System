"""v4.21 — the live chart bridge is a WINDOW, not a pipe into the tables.

Two dangers, both real and both cheap to prevent structurally:

1. A forming candle reaching a statistic. The bot box's feed repaints its
   last bar by design; if any of that ever gets stored or counted, every
   number downstream is quietly wrong and nothing looks broken. Prevented
   by construction — the bridge module imports no model and no session —
   and proved here, including a proof that the proof is not theatre.

2. A second reader of the live feed. Two callers of one repainting feed is
   how a page shows one trade twice with two different states (the bot box
   made exactly this argument about emitters). One module may import the
   bridge; that is asserted, not trusted.

The rest is Freshness Law: down is DOWN, old is STALE, undated stays
UNKNOWN, and the configured key never appears in anything a human reads.
"""
from pathlib import Path

import pytest

# Any way a module can write to the database, or reach the ORM at all.
FORBIDDEN_IN_BRIDGE_PATH = (
    "db.add", "db.commit", "db.merge", "db.execute", "db.bulk",
    "SessionLocal", "get_db", "Candle(", "from app.models.trading",
    "from app.database",
)
BRIDGE_PATH_FILES = ("app/services/bridge.py", "app/routers/chart.py")
BRIDGE_OWNER = "app/routers/chart.py"    # the only module allowed to import it


def _executable_source(path: Path) -> str:
    """Source with comments and docstrings removed — a guard must fire on
    CODE, never on a file that merely documents the rule it enforces."""
    text = path.read_text()
    no_comments = "\n".join(ln for ln in text.splitlines()
                            if not ln.strip().startswith("#"))
    return "".join(no_comments.split('"""')[::2])


# ---------------------------------------------------------------- structure

def test_the_live_feed_has_no_write_path_at_all():
    offenders = {}
    for rel in BRIDGE_PATH_FILES:
        src = _executable_source(Path(rel))
        hit = [p for p in FORBIDDEN_IN_BRIDGE_PATH if p in src]
        if hit:
            offenders[rel] = hit
    assert not offenders, (
        f"the live chart path can reach the database: {offenders}. A "
        f"repainting candle must be physically unable to become a stored "
        f"row or a statistic — keep this path read-only by construction.")


def test_only_one_module_may_read_the_live_feed():
    importers = []
    for path in Path("app").rglob("*.py"):
        rel = path.as_posix()
        if rel in ("app/services/bridge.py", BRIDGE_OWNER):
            continue
        src = _executable_source(path)
        if "services.bridge" in src or "services import bridge" in src:
            importers.append(rel)
    assert not importers, (
        f"{importers} import the live chart bridge. Only {BRIDGE_OWNER} may. "
        f"Analytics reads STORED CLOSED candles; a second reader of a "
        f"repainting feed is a duplicate-and-disagree bug waiting to happen.")


def test_live_is_requested_in_exactly_one_place():
    """`live=1` is opt-in on the bot box side and must stay opt-in here:
    one function, one call site, named for the chart."""
    src = _executable_source(Path("app/services/bridge.py"))
    assert src.count('"live": 1') == 1
    assert src.count("def fetch_") == 1, (
        "add a second fetch function only with a name that says what it is "
        "for — do not widen fetch_chart_candles into a general client.")


def test_the_structural_guards_actually_catch_a_bypass(tmp_path):
    """Proof these are not theatre: a plausible 'just cache the bars'
    bypass, and a plausible 'analytics wants live too' import, are both
    detected; a file that only DOCUMENTS the rules is not an offender."""
    sneaky = tmp_path / "cache_them.py"
    sneaky.write_text(
        "from app.database import SessionLocal\n"
        "from app.models.trading import Candle\n"
        "def cache(rows):\n"
        "    db = SessionLocal()\n"
        "    for r in rows:\n"
        "        db.add(Candle(**r))\n"
        "    db.commit()\n")
    src = _executable_source(sneaky)
    assert [p for p in FORBIDDEN_IN_BRIDGE_PATH if p in src]

    second_reader = tmp_path / "analytics.py"
    second_reader.write_text("from app.services import bridge\n"
                             "def stat(s):\n"
                             "    return bridge.fetch_chart_candles(s)\n")
    src = _executable_source(second_reader)
    assert "services import bridge" in src

    innocent = tmp_path / "notes.py"
    innocent.write_text('"""Never db.add a forming candle from the bridge."""\n'
                        "# SessionLocal is not used on this path\n"
                        "VALUE = 1\n")
    src = _executable_source(innocent)
    assert not [p for p in FORBIDDEN_IN_BRIDGE_PATH if p in src]


# ----------------------------------------------------------------- behaviour

def _settings(url="", key="", **kw):
    from app.config import Settings

    return Settings(bridge_url=url, bridge_key=key, **kw)


def _reply(rows, **extra):
    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"candles": rows, **extra}

    return Resp()


def _bars(n, newest_age_s, step_s=60):
    """n bars ending `newest_age_s` seconds ago, oldest first."""
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc) - timedelta(seconds=newest_age_s)
    return [{"ts": (now - timedelta(seconds=step_s * (n - 1 - i))).isoformat(),
             "o": 100 + i, "h": 101 + i, "l": 99 + i, "c": 100.5 + i, "v": 10}
            for i in range(n)]


def test_no_url_means_not_configured_and_no_call_is_made(monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings", lambda: _settings())
    import httpx

    def explode(*a, **k):
        raise AssertionError("a call was made with no bridge configured")

    monkeypatch.setattr(httpx, "get", explode)
    out = bridge.fetch_chart_candles("BTC", "1", 50)
    assert out["state"] == "NOT_CONFIGURED" and out["candles"] == []


def test_a_fresh_reply_is_live_and_repaint_flags_pass_through(monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    rows = _bars(20, newest_age_s=5)
    rows[-1]["forming"] = True
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        rows, forming_last=True, closed_only=False, bid=1.1, ask=1.2, spread=0.1))

    out = bridge.fetch_chart_candles("BTC", "1", 20)
    assert out["state"] == "LIVE"
    # The bridge declares its own repainting; we neither add nor remove it.
    assert out["forming_last"] is True and out["closed_only"] is False
    assert out["candles"][-1]["forming"] is True
    assert out["candles"] == rows          # verbatim, not reshaped
    assert out["bid"] == 1.1 and out["spread"] == 0.1
    assert out["age_s"] is not None and out["age_s"] < 60


def test_old_bars_are_stale_not_current(monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    monkeypatch.setattr(httpx, "get",
                        lambda *a, **k: _reply(_bars(10, newest_age_s=3600)))
    out = bridge.fetch_chart_candles("BTC", "1", 10)
    assert out["state"] == "STALE"
    assert "stale after" in out["error"] and out["candles"]      # data still shown, labelled


def test_undated_bars_stay_unknown_rather_than_assumed_fresh(monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        [{"o": 1, "h": 2, "l": 0, "c": 1.5}]))
    out = bridge.fetch_chart_candles("BTC", "1", 5)
    assert out["state"] == "UNDATED" and out["age_s"] is None


def test_an_unreachable_bridge_is_a_state_not_a_crash(monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", boom)
    out = bridge.fetch_chart_candles("BTC", "1", 10)
    assert out["state"] == "DOWN" and "ConnectError" in out["error"]
    assert out["candles"] == []


def test_a_rejected_key_is_named_not_buried_in_a_generic_failure(monkeypatch):
    """The bot box authenticates `live=1` only. A 401 on this path can mean
    exactly one thing, and a wrong key is the likeliest first-deploy
    failure — so it is a state of its own, saying which of the two cases
    it is, and never showing the key."""
    from app.services import bridge

    import httpx

    class Resp:
        status_code = 401

        def raise_for_status(self):
            raise httpx.HTTPStatusError("401 Unauthorized", request=None,
                                        response=self)

        def json(self):
            return {}

    monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp())

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    out = bridge.fetch_chart_candles("BTC", "1", 10)
    assert out["state"] == "UNAUTHORIZED" and "not set" in out["error"]

    secret = "a-real-looking-bridge-key"
    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001", key=secret))
    out = bridge.fetch_chart_candles("BTC", "1", 10)
    assert out["state"] == "UNAUTHORIZED"
    assert "set but not accepted" in out["error"]
    assert secret not in out["error"]
    # Closed bars are deliberately NOT gated on their side; say so, so
    # nobody debugs the wrong feed.
    assert "Closed bars are unaffected" in out["error"]


def test_the_bridge_key_never_reaches_an_error_message(monkeypatch):
    """Iron Rule 4. An error string is rendered on a page — a secret that
    leaks into one is a secret in a screenshot."""
    from app.services import bridge

    secret = "super-secret-bridge-key-value"
    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001", key=secret))
    import httpx

    def boom(*a, **k):
        raise RuntimeError(f"auth failed for key {secret}")

    monkeypatch.setattr(httpx, "get", boom)
    out = bridge.fetch_chart_candles("BTC", "1", 10)
    assert secret not in out["error"] and "***" in out["error"]


def test_the_key_is_sent_as_a_header_only_when_configured(monkeypatch):
    from app.services import bridge

    seen = {}
    import httpx

    monkeypatch.setattr(httpx, "get", lambda url, **k: seen.update(k) or
                        _reply(_bars(3, newest_age_s=5)))

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    bridge.fetch_chart_candles("BTC", "1", 3)
    assert seen["headers"] == {}                       # nothing invented

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001", key="k1"))
    bridge.fetch_chart_candles("BTC", "1", 3)
    assert seen["headers"] == {"X-Bridge-Key": "k1"}
    assert seen["params"]["live"] == 1                 # chart path asks for the forming bar


@pytest.mark.parametrize("symbol,tf", [("BTC", "7"), ("BTC", "1h"),
                                       ("../etc/passwd", "1"), ("", "1")])
def test_our_own_bad_input_is_refused_before_the_network(monkeypatch, symbol, tf):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("bad input reached the network")))
    with pytest.raises(bridge.BridgeError):
        bridge.fetch_chart_candles(symbol, tf, 10)


# --------------------------------------------------------------------- route

def test_the_proxy_route_needs_a_session(client):
    r = client.get("/chart/candles.json?symbol=BTC&tf=1&n=10",
                   follow_redirects=False)
    assert r.status_code in (302, 303, 401, 403)


def test_the_proxy_serves_json_and_reports_state(user_client, monkeypatch):
    from app.services import bridge

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        _bars(5, newest_age_s=3), forming_last=True, closed_only=False))
    body = user_client.get("/chart/candles.json?symbol=BTC&tf=1&n=5").json()
    assert body["state"] == "LIVE" and len(body["candles"]) == 5
    assert body["forming_last"] is True
    assert isinstance(body["last_ts"], str)     # serialized for the browser


def test_a_bad_timeframe_is_a_400_not_a_blank_chart(user_client):
    r = user_client.get("/chart/candles.json?symbol=BTC&tf=7&n=5")
    assert r.status_code == 400 and r.json()["state"] == "BAD_REQUEST"


def test_the_transport_page_renders_every_state(user_client, monkeypatch):
    from app.services import bridge

    # Not configured — honest, and nothing is called.
    monkeypatch.setattr(bridge, "get_settings", lambda: _settings())
    page = user_client.get("/live-bridge")
    assert page.status_code == 200 and "NOT CONFIGURED" in page.text

    # Live, with the forming-bar warning actually shown.
    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    rows = _bars(6, newest_age_s=2)
    rows[-1]["forming"] = True
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        rows, forming_last=True, closed_only=False))
    page = user_client.get("/live-bridge?symbol=BTC&tf=1&n=6")
    assert page.status_code == 200
    assert "LIVE" in page.text and "FORMING" in page.text
    assert "excluded from every stored table" in page.text

    # Down — named, with the reason, not an empty panel.
    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", boom)
    page = user_client.get("/live-bridge?symbol=BTC&tf=1&n=6")
    assert "DOWN" in page.text and "ConnectError" in page.text


def test_the_live_feed_stored_nothing(user_client, monkeypatch):
    """The whole point, asserted at runtime as well as structurally: after
    serving live bars for a symbol, our candle table is untouched."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services import bridge

    db = SessionLocal()
    before = db.query(Candle).count()
    db.close()

    monkeypatch.setattr(bridge, "get_settings",
                        lambda: _settings(url="http://box:5001"))
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        _bars(200, newest_age_s=1), forming_last=True, closed_only=False))
    assert user_client.get("/chart/candles.json?symbol=BTC&tf=1&n=200").status_code == 200
    user_client.get("/live-bridge?symbol=BTC&tf=1&n=200")

    db = SessionLocal()
    after = db.query(Candle).count()
    db.close()
    assert after == before
