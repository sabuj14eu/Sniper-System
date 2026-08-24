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
import re
from pathlib import Path

import pytest

# Any way a module can WRITE to the database, or touch the trading models.
# This is the rule that actually protects the tables, and it applies to the
# whole live path.
# v4.27 narrowed once more, and again on purpose: the chart router now
# READS the signal mirror to draw entry/SL/TP lines, which is display and
# is fine. What must stay impossible is a WRITE, and any contact at all
# with the Candle model — that is the one the repainting feed must never
# reach. Banning the bare word "Candle" is TIGHTER than the old blanket
# model ban for the thing that actually matters, and honest about the
# thing that does not.
FORBIDDEN_IN_BRIDGE_PATH = (
    "db.add", "db.commit", "db.merge", "db.bulk", "Candle",
)
# The transport module is held to a STRICTER rule: no database surface of
# any kind, not even a read. v4.23 narrowed the router's rule (it now reads
# the provisioned bridge key, which needs a session) and that narrowing is
# only safe because the module doing the fetching still cannot see a
# database at all. Recorded rather than quietly relaxed.
FORBIDDEN_IN_TRANSPORT = FORBIDDEN_IN_BRIDGE_PATH + (
    "SessionLocal", "get_db", "from app.database", "from app.models",
    "Session",
)
# v4.28 adds the stored-candle fallback layer. It READS the candle table
# (that is its whole job) so it cannot carry the "no Candle contact" rule
# — but it must never WRITE, which is the rule that actually protects the
# tables from the repainting feed.
BRIDGE_PATH_FILES = ("app/services/bridge.py", "app/routers/chart.py")
NO_WRITE_FILES = BRIDGE_PATH_FILES + ("app/services/chart_history.py",)
WRITES = ("db.add", "db.commit", "db.merge", "db.bulk", "db.delete")
TRANSPORT_FILE = "app/services/bridge.py"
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
        f"the live chart path can write to the database: {offenders}. A "
        f"repainting candle must be physically unable to become a stored "
        f"row or a statistic — keep this path read-only by construction.")


def test_no_module_on_the_chart_path_can_write(client):
    """The invariant that matters, stated once for every file on the path
    including the stored-candle reader: a live, repainting bar must have
    no route into any table. Reading is display; writing is the danger."""
    offenders = {}
    for rel in NO_WRITE_FILES:
        src = _executable_source(Path(rel))
        hit = [p for p in WRITES if p in src]
        if hit:
            offenders[rel] = hit
    assert not offenders, (
        f"a chart-path module can write: {offenders}. The fallback layer "
        f"reads stored candles and returns dicts — it must never persist.")


def test_the_transport_module_cannot_see_a_database_at_all():
    """The router reads one config row, so it holds a session. The module
    that actually fetches candles must not — that asymmetry is what makes
    the router's weaker rule safe, so it is asserted, not assumed."""
    src = _executable_source(Path(TRANSPORT_FILE))
    hit = [p for p in FORBIDDEN_IN_TRANSPORT if p in src]
    assert not hit, (
        f"{TRANSPORT_FILE} gained database surface: {hit}. Credentials are "
        f"INJECTED into fetch_chart_candles — keep the fetcher pure, so "
        f"'this code cannot store a candle' stays a fact and not a habit.")


def test_only_one_module_may_read_the_live_feed():
    importers = []
    for path in Path("app").rglob("*.py"):
        rel = path.as_posix()
        if rel in ("app/services/bridge.py", BRIDGE_OWNER):
            continue
        src = _executable_source(path)
        # Precise: `services.bridge_config` is a DIFFERENT module (it holds
        # no candle path) and must not trip this guard, while
        # `services.bridge` in any form must.
        if re.search(r"services\.bridge(?![\w])", src) or \
                re.search(r"services import bridge(?![\w])", src):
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
    assert re.search(r"services import bridge(?![\w])", src)

    # …and the sibling config module is NOT an offender (the guard used to
    # be a substring check, which would have banned its own credential
    # resolver by accident).
    sibling = tmp_path / "uses_config.py"
    sibling.write_text("from app.services.bridge_config import resolve\n")
    src = _executable_source(sibling)
    assert not re.search(r"services\.bridge(?![\w])", src)

    innocent = tmp_path / "notes.py"
    innocent.write_text('"""Never db.add a forming candle from the bridge."""\n'
                        "# SessionLocal is not used on this path\n"
                        "VALUE = 1\n")
    src = _executable_source(innocent)
    assert not [p for p in FORBIDDEN_IN_BRIDGE_PATH if p in src]


# ----------------------------------------------------------------- behaviour
#
# v4.23: credentials are INJECTED, not read inside the transport module —
# so these tests pass a url/key directly, exactly as the router does.

BOX = "http://box:5001"


def _reply(rows, **extra):
    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"candles": rows, **extra}

    return Resp()


def _unauthorized():
    import httpx

    class Resp:
        status_code = 401

        def raise_for_status(self):
            raise httpx.HTTPStatusError("401 Unauthorized", request=None,
                                        response=self)

        def json(self):
            return {}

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

    import httpx

    def explode(*a, **k):
        raise AssertionError("a call was made with no bridge configured")

    monkeypatch.setattr(httpx, "get", explode)
    out = bridge.fetch_chart_candles("BTC", "1", 50, url="", key="")
    assert out["state"] == "NOT_CONFIGURED" and out["candles"] == []


def test_a_fresh_reply_is_live_and_repaint_flags_pass_through(monkeypatch):
    from app.services import bridge

    rows = _bars(20, newest_age_s=5)
    rows[-1]["forming"] = True
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        rows, forming_last=True, closed_only=False, bid=1.1, ask=1.2, spread=0.1))

    out = bridge.fetch_chart_candles("BTC", "1", 20, url=BOX)
    assert out["state"] == "LIVE"
    # The bridge declares its own repainting; we neither add nor remove it.
    assert out["forming_last"] is True and out["closed_only"] is False
    assert out["candles"][-1]["forming"] is True
    assert out["candles"] == rows          # verbatim, not reshaped
    assert out["bid"] == 1.1 and out["spread"] == 0.1
    assert out["age_s"] is not None and out["age_s"] < 60


def test_old_bars_are_stale_not_current(monkeypatch):
    from app.services import bridge

    import httpx

    monkeypatch.setattr(httpx, "get",
                        lambda *a, **k: _reply(_bars(10, newest_age_s=3600)))
    out = bridge.fetch_chart_candles("BTC", "1", 10, url=BOX)
    assert out["state"] == "STALE"
    assert "stale after" in out["error"] and out["candles"]   # shown, labelled


def test_undated_bars_stay_unknown_rather_than_assumed_fresh(monkeypatch):
    from app.services import bridge

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        [{"o": 1, "h": 2, "l": 0, "c": 1.5}]))
    out = bridge.fetch_chart_candles("BTC", "1", 5, url=BOX)
    assert out["state"] == "UNDATED" and out["age_s"] is None


def test_an_unreachable_bridge_is_a_state_not_a_crash(monkeypatch):
    from app.services import bridge

    import httpx

    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", boom)
    out = bridge.fetch_chart_candles("BTC", "1", 10, url=BOX)
    assert out["state"] == "DOWN" and "ConnectError" in out["error"]
    assert out["candles"] == []


def test_a_rejected_key_is_named_not_buried_in_a_generic_failure(monkeypatch):
    """The bot box authenticates `live=1` only. A 401 on this path can mean
    exactly one thing, and a wrong key is the likeliest first-deploy
    failure — so it is a state of its own, saying which of the two cases
    it is, and never showing the key."""
    from app.services import bridge

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _unauthorized())

    out = bridge.fetch_chart_candles("BTC", "1", 10, url=BOX, key="")
    assert out["state"] == "UNAUTHORIZED" and "not set" in out["error"]

    secret = "a-real-looking-bridge-key"
    out = bridge.fetch_chart_candles("BTC", "1", 10, url=BOX, key=secret)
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
    import httpx

    def boom(*a, **k):
        raise RuntimeError(f"auth failed for key {secret}")

    monkeypatch.setattr(httpx, "get", boom)
    out = bridge.fetch_chart_candles("BTC", "1", 10, url=BOX, key=secret)
    assert secret not in out["error"] and "***" in out["error"]


def test_the_key_is_sent_as_a_header_only_when_configured(monkeypatch):
    from app.services import bridge

    seen = {}
    import httpx

    monkeypatch.setattr(httpx, "get", lambda url, **k: seen.update(k) or
                        _reply(_bars(3, newest_age_s=5)))

    bridge.fetch_chart_candles("BTC", "1", 3, url=BOX)
    assert seen["headers"] == {}                       # nothing invented

    bridge.fetch_chart_candles("BTC", "1", 3, url=BOX, key="k1")
    assert seen["headers"] == {"X-Bridge-Key": "k1"}
    assert seen["params"]["live"] == 1     # chart path asks for the forming bar


@pytest.mark.parametrize("symbol,tf", [("BTC", "7"), ("BTC", "1h"),
                                       ("../etc/passwd", "1"), ("", "1")])
def test_our_own_bad_input_is_refused_before_the_network(monkeypatch, symbol, tf):
    from app.services import bridge

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("bad input reached the network")))
    with pytest.raises(bridge.BridgeError):
        bridge.fetch_chart_candles(symbol, tf, 10, url=BOX)


# ------------------------------------------------- provisioned credentials
#
# User decision: "take key from system automatic. if i put then always
# mistake." The key travels the authenticated channel that already exists;
# nobody types it, so nobody mistypes it.

H = {"X-Brain-Secret": "test-brain-secret"}


def _clear_creds():
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import bridge_config as bc

    db = SessionLocal()
    for name in (bc.SETTING_URL, bc.SETTING_KEY, bc.SETTING_META):
        db.query(SystemSetting).filter_by(key=name).delete()
    db.commit()
    db.close()


def test_the_bot_box_provisions_the_key_and_nobody_types_it(client):
    from app.database import SessionLocal
    from app.services import bridge_config as bc

    _clear_creds()
    r = client.post("/webhooks/brain/bridge-config", headers=H, json={
        "url": "http://164.0.0.1:5001/", "key": "a-48-char-looking-secret",
        "note": "shipped with the live=1 gate"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["key_set"] is True
    # The reply carries a FINGERPRINT, never the secret.
    assert body["fingerprint"] == bc.fingerprint("a-48-char-looking-secret")
    assert "a-48-char-looking-secret" not in r.text

    db = SessionLocal()
    creds = bc.resolve(db)
    assert creds["key"] == "a-48-char-looking-secret"
    assert creds["url"] == "http://164.0.0.1:5001"      # trailing slash trimmed
    assert creds["key_source"] == "provisioned"
    st = bc.status(db)
    db.close()
    assert st["key_set"] and st["provisioned_at"]
    assert "a-48-char-looking-secret" not in str(st)     # never in the read model


def test_the_stored_key_is_encrypted_at_rest(client):
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import bridge_config as bc

    _clear_creds()
    client.post("/webhooks/brain/bridge-config", headers=H,
                json={"url": "http://box:5001", "key": "plain-text-canary"})
    db = SessionLocal()
    row = db.query(SystemSetting).filter_by(key=bc.SETTING_KEY).one()
    db.close()
    assert "plain-text-canary" not in row.value


def test_provisioning_needs_the_brain_secret(client):
    _clear_creds()
    r = client.post("/webhooks/brain/bridge-config",
                    json={"url": "http://evil:5001", "key": "attacker"})
    assert r.status_code == 401


def test_provisioned_beats_env_and_an_empty_key_clears_it(client, monkeypatch):
    from app.database import SessionLocal
    from app.services import bridge_config as bc
    from app.config import Settings

    _clear_creds()
    monkeypatch.setattr(bc, "get_settings",
                        lambda: Settings(bridge_url="http://from-env:5001",
                                         bridge_key="env-key"))
    db = SessionLocal()
    assert bc.resolve(db)["key_source"] == "env"        # fallback still works

    bc.provision(db, "http://provisioned:5001", "db-key")
    r = bc.resolve(db)
    assert r["key"] == "db-key" and r["url"] == "http://provisioned:5001"
    assert r["key_source"] == "provisioned"

    # An empty key CLEARS the stored one rather than storing an empty
    # secret; env is then the honest fallback again.
    bc.provision(db, "", "")
    r = bc.resolve(db)
    assert r["key"] == "env-key" and r["key_source"] == "env"
    assert r["url"] == "http://provisioned:5001"        # url not clobbered
    db.close()
    _clear_creds()


def test_an_undecryptable_key_is_no_key_not_a_crash(client, monkeypatch):
    """A rotated BB_SECRET_KEY with no old key kept must degrade to
    UNAUTHORIZED, not a 500 on every chart request."""
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import bridge_config as bc

    _clear_creds()
    db = SessionLocal()
    bc.provision(db, "http://box:5001", "will-be-unreadable")
    row = db.query(SystemSetting).filter_by(key=bc.SETTING_KEY).one()
    row.value = "bm90LWEtdmFsaWQtdG9rZW4tYXQtYWxsLW5vcGU="   # valid b64, bad MAC
    db.commit()
    out = bc.resolve(db)
    db.close()
    assert out["key"] == "" and out["key_source"] == "none"
    _clear_creds()


# --------------------------------------------------------------------- route

def test_the_proxy_route_needs_a_session(client):
    r = client.get("/chart/candles.json?symbol=BTC&tf=1&n=10",
                   follow_redirects=False)
    assert r.status_code in (302, 303, 401, 403)


def test_the_proxy_serves_json_and_reports_state(user_client, client, monkeypatch):
    _clear_creds()
    client.post("/webhooks/brain/bridge-config", headers=H,
                json={"url": BOX, "key": "route-key"})
    import httpx

    seen = {}
    monkeypatch.setattr(httpx, "get", lambda url, **k: seen.update(k) or _reply(
        _bars(5, newest_age_s=3), forming_last=True, closed_only=False))
    body = user_client.get("/chart/candles.json?symbol=BTC&tf=1&n=5").json()
    assert body["state"] == "LIVE" and len(body["candles"]) == 5
    assert body["forming_last"] is True
    assert isinstance(body["last_ts"], str)     # serialized for the browser
    # The provisioned key really is what goes on the wire.
    assert seen["headers"] == {"X-Bridge-Key": "route-key"}
    _clear_creds()


def test_a_bad_timeframe_is_a_400_not_a_blank_chart(user_client):
    r = user_client.get("/chart/candles.json?symbol=BTC&tf=7&n=5")
    assert r.status_code == 400 and r.json()["state"] == "BAD_REQUEST"


def test_the_transport_page_renders_every_state(user_client, client, monkeypatch):
    import httpx

    # Not configured — honest, and nothing is called.
    _clear_creds()
    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("called with nothing configured")))
    page = user_client.get("/live-bridge")
    assert page.status_code == 200 and "NOT CONFIGURED" in page.text

    client.post("/webhooks/brain/bridge-config", headers=H,
                json={"url": BOX, "key": "page-key", "note": "one ceremony"})

    # Live, with the forming-bar warning actually shown.
    rows = _bars(6, newest_age_s=2)
    rows[-1]["forming"] = True
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        rows, forming_last=True, closed_only=False))
    page = user_client.get("/live-bridge?symbol=BTC&tf=1&n=6")
    assert page.status_code == 200
    assert "LIVE" in page.text and "FORMING" in page.text
    assert "excluded from every stored table" in page.text
    # Provenance is shown as a FINGERPRINT; the key itself never is.
    from app.services import bridge_config as bc

    assert bc.fingerprint("page-key") in page.text
    assert "page-key" not in page.text
    assert "sent by the bot box" in page.text

    # Rejected key — named as auth, not as a network fault.
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _unauthorized())
    page = user_client.get("/live-bridge?symbol=BTC&tf=1&n=6")
    assert "UNAUTHORIZED" in page.text and "page-key" not in page.text

    # Down — named, with the reason, not an empty panel.
    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", boom)
    page = user_client.get("/live-bridge?symbol=BTC&tf=1&n=6")
    assert "DOWN" in page.text and "ConnectError" in page.text
    _clear_creds()


def test_the_live_feed_stored_nothing(user_client, client, monkeypatch):
    """The whole point, asserted at runtime as well as structurally: after
    serving live bars for a symbol, our candle table is untouched."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    _clear_creds()
    client.post("/webhooks/brain/bridge-config", headers=H,
                json={"url": BOX, "key": "k"})
    db = SessionLocal()
    before = db.query(Candle).count()
    db.close()

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        _bars(200, newest_age_s=1), forming_last=True, closed_only=False))
    assert user_client.get("/chart/candles.json?symbol=BTC&tf=1&n=200").status_code == 200
    user_client.get("/live-bridge?symbol=BTC&tf=1&n=200")

    db = SessionLocal()
    after = db.query(Candle).count()
    db.close()
    assert after == before
    _clear_creds()


# --------------------------------------------------------------- the chart
#
# v4.27. The work order's rule, which the page must obey structurally and
# not by good intentions: a TP is a LEVEL, not a forecast, and an ACTION
# never renders without its WHY and its INVALIDATION. The safest way not
# to have the position-management panel yet is to render no action at all
# — and that is asserted, so nobody half-ships it later.

def _chart_ready(client):
    """Provision the bridge, or /chart renders NOT CONFIGURED and every
    assertion below passes against a page that never drew anything —
    a vacuous test is worse than no test."""
    client.post("/webhooks/brain/bridge-config", headers=H,
                json={"url": BOX, "key": "chart-key"})


def _signal(**kw):
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    db.query(Signal).filter_by(signal_id=kw["signal_id"]).delete()
    db.add(Signal(**kw))
    db.commit()
    db.close()


def test_the_chart_draws_the_levels_the_brain_sent(user_client, client, monkeypatch):
    _chart_ready(client)
    _signal(signal_id="CH-1", system="v18", symbol="CHGOLD", direction="BUY",
            entry=4000.0, sl=3980.0, tp1=4030.0, tp2=4060.0, rr=1.5,
            grade="A", status="approved", reason="HH/HL reclaim above VWAP")
    body = user_client.get("/chart/levels.json?symbol=CHGOLD").json()
    assert body["has"] is True
    assert [l["value"] for l in body["lines"]] == [4000.0, 3980.0, 4030.0, 4060.0]
    assert [l["kind"] for l in body["lines"]] == ["entry", "sl", "tp", "tp"]
    # Provenance travels with the numbers: a line with no source is an
    # opinion wearing a chart's authority.
    assert body["signal_id"] == "CH-1" and body["system"] == "v18"
    assert body["direction"] == "BUY" and body["status"] == "approved"
    assert body["why"] == "HH/HL reclaim above VWAP"

    page = user_client.get("/chart?symbol=CHGOLD&tf=15")
    assert page.status_code == 200
    assert "4030.00" in page.text and "3980.00" in page.text   # GOLD-like 2dp
    assert "a TP is a level, not a forecast" in page.text


def test_a_tp_is_never_labelled_as_a_forecast(user_client, client):
    """Vocabulary guard. The failure this prevents is gradual: someone
    renames TP1 to "Target" in a hurry and the page starts making a claim
    about the future that nobody decided to make.

    Note the ban is on the PHRASE, negated or not — and it caught the
    first draft of this very page, whose disclaimer read "nothing here
    says price will reach it". True, but it put forecast vocabulary on
    the page one deleted word away from asserting it. Reworded rather
    than exempted."""
    _chart_ready(client)
    _signal(signal_id="CH-2", system="v7", symbol="CHNAS", direction="SELL",
            entry=20000.0, sl=20100.0, tp1=19850.0, status="approved",
            reason="lower high into supply")
    page = user_client.get("/chart?symbol=CHNAS&tf=15").text
    lowered = page.lower()
    for word in ("target price", "will reach", "expected to hit",
                 "forecast to", "projection"):
        assert word not in lowered, f"the chart implies a forecast: {word!r}"


def test_an_action_never_renders_without_why_and_invalidation(user_client, client):
    """v4.29: the panel exists now, so the guard graduates WITH it — in the
    same commit, as docs/OPEN_ITEMS.md required, because loosening it
    separately would have deleted the rule while looking like housekeeping.

    The old form ("no action renders at all") is replaced by the real
    rule: an action may render ONLY inside the management panel, built by
    mgmt._envelope — which refuses an action without why and hard
    invalidation. Proven at the source in tests/test_mgmt_panel.py; here
    the page-level consequence: a signal-only chart (no open position)
    still renders no action vocabulary anywhere."""
    _chart_ready(client)
    _signal(signal_id="CH-3", system="v7", symbol="CHSILV", direction="BUY",
            entry=60.0, sl=59.0, tp1=62.0, status="approved", reason="")
    page = user_client.get("/chart?symbol=CHSILV&tf=15").text
    lowered = page.lower()
    # No open position on CHSILV -> the panel is empty -> no instruction.
    for verb in (">hold<", ">exit<", ">exit_warning<", ">protect<",
                 ">move_sl<", ">trail<", "recommend"):
        assert verb not in lowered, f"an action rendered with no position: {verb!r}"


def test_a_symbol_with_no_signal_still_charts_price(user_client, client):
    """No signal is not an error — the map is useful without the trade."""
    _chart_ready(client)
    body = user_client.get("/chart/levels.json?symbol=CHEMPTY").json()
    assert body["has"] is False and body["lines"] == []
    assert "price only" in body["note"]
    page = user_client.get("/chart?symbol=CHEMPTY&tf=15")
    assert page.status_code == 200


def test_the_chart_only_offers_timeframes_the_bridge_serves(user_client, client):
    """A tf the feed refuses would render an empty chart with no reason.
    An unknown one falls back rather than 400ing the whole page."""
    _chart_ready(client)
    page = user_client.get("/chart?symbol=CHGOLD&tf=7")
    assert page.status_code == 200
    assert 'tf=15"' in page.text or "tf=15&" in page.text


def test_closed_signals_do_not_leave_stale_levels_on_the_chart(user_client):
    """FRESHNESS LAW. A finished trade's lines drawn over live price is
    the chart telling you about a position you no longer hold."""
    _signal(signal_id="CH-4", system="v7", symbol="CHDONE", direction="BUY",
            entry=100.0, sl=99.0, tp1=102.0, status="closed", reason="done")
    body = user_client.get("/chart/levels.json?symbol=CHDONE").json()
    assert body["has"] is False


def test_the_chart_falls_back_to_stored_candles_when_the_feed_is_empty(user_client, client, monkeypatch):
    """The blank-chart bug, pinned. The bridge answered EMPTY six minutes
    after the metals rollover and the page drew nothing — while a full
    history for the same symbol sat in our own tables.

    Fallback, never a blend: the reply must come wholly from one source
    and must SAY which, because a delayed chart presented as live is
    worse than a blank one."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow
    from datetime import timedelta

    _chart_ready(client)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "CHFALL").delete()
    now = utcnow().replace(second=0, microsecond=0)
    for i in range(40):
        ts = now - timedelta(minutes=15 * (40 - i))
        db.add(Candle(symbol="CHFALL", tf="15m", ts=ts, open=100 + i,
                      high=100.5 + i, low=99.5 + i, close=100.2 + i, volume=9))
    db.commit()
    db.close()

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply([]))   # feed EMPTY
    body = user_client.get("/chart/candles.json?symbol=CHFALL&tf=15&n=50").json()

    assert body["feed"] == "stored" and body["state"] == "STORED"
    assert len(body["candles"]) == 40
    assert body["live_state"] == "EMPTY"          # says WHY it fell back
    # Stored bars are closed bars: the fallback layer never invents a
    # forming one of its own.
    assert body["forming_last"] is False
    assert all(c["forming"] is False for c in body["candles"])

    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "CHFALL").delete()
    db.commit()
    db.close()


def test_a_live_feed_with_bars_is_never_replaced_by_stored_ones(user_client, client, monkeypatch):
    """Fallback only on EMPTY. A working feed must win, or the chart
    silently prefers older data whenever both exist."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow
    from datetime import timedelta

    _chart_ready(client)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "CHBOTH").delete()
    now = utcnow().replace(second=0, microsecond=0)
    for i in range(5):
        db.add(Candle(symbol="CHBOTH", tf="15m",
                      ts=now - timedelta(minutes=15 * (5 - i)),
                      open=1, high=2, low=0.5, close=1.5, volume=1))
    db.commit()
    db.close()

    import httpx

    live = _bars(7, newest_age_s=30, step_s=900)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        live, forming_last=True, closed_only=False))
    body = user_client.get("/chart/candles.json?symbol=CHBOTH&tf=15&n=50").json()
    assert body["feed"] == "live" and len(body["candles"]) == 7

    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "CHBOTH").delete()
    db.commit()
    db.close()


def test_no_feed_and_no_history_stays_honest(user_client, client, monkeypatch):
    """Neither source has anything: the page must say so, not pretend."""
    _chart_ready(client)
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply([]))
    body = user_client.get("/chart/candles.json?symbol=CHNONE&tf=15&n=50").json()
    assert body["candles"] == [] and body["feed"] == "live"
    assert body["state"] == "EMPTY"


def test_an_expired_plan_is_not_drawn_as_a_current_one(user_client, client):
    """FRESHNESS LAW, caught live on 2026-08-20: a signal from 08-17 19:45
    was still drawing entry/SL/TP as though it were today's plan, three
    days later, because the filter looked at STATUS and never at TIME.
    "approved" is not a timestamp.

    Past the 12h plan lifecycle the levels stay visible — they are real
    history and useful context — but are labelled expired with their age
    and greyed, never presented as a current plan."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow

    _chart_ready(client)
    db = SessionLocal()
    db.query(Signal).filter_by(signal_id="CH-STALE").delete()
    db.add(Signal(signal_id="CH-STALE", system="v18", symbol="CHOLD",
                  direction="BUY", entry=4419.44, sl=4407.29, tp1=4446.88,
                  tp2=4497.48, grade="B", rr=2.33, status="approved",
                  reason="", created_at=utcnow() - timedelta(hours=72)))
    db.commit()
    db.close()

    body = user_client.get("/chart/levels.json?symbol=CHOLD").json()
    assert body["has"] is True                 # still shown as history
    assert body["stale"] is True and body["age_h"] >= 71
    assert "EXPIRED PLAN" in body["note"]
    assert "not a current opportunity" in body["note"]

    page = user_client.get("/chart?symbol=CHOLD&tf=15").text
    assert "EXPIRED PLAN" in page and "(expired)" in page
    # Colour is read before text: an expired stop must not still be red.
    assert "var STALE = true" in page

    db = SessionLocal()
    db.query(Signal).filter_by(signal_id="CH-STALE").delete()
    db.commit()
    db.close()


def test_a_fresh_plan_is_still_drawn_normally(user_client, client):
    """The other half — the fix must not grey out a live plan."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow

    _chart_ready(client)
    db = SessionLocal()
    db.query(Signal).filter_by(signal_id="CH-FRESH").delete()
    db.add(Signal(signal_id="CH-FRESH", system="v7", symbol="CHNEW",
                  direction="SELL", entry=100.0, sl=101.0, tp1=98.0,
                  status="approved", reason="fresh",
                  created_at=utcnow() - timedelta(hours=2)))
    db.commit()
    db.close()

    body = user_client.get("/chart/levels.json?symbol=CHNEW").json()
    assert body["stale"] is False and "EXPIRED" not in body["note"]
    page = user_client.get("/chart?symbol=CHNEW&tf=15").text
    assert "var STALE = false" in page and "(expired)" not in page

    db = SessionLocal()
    db.query(Signal).filter_by(signal_id="CH-FRESH").delete()
    db.commit()
    db.close()


# ------------------------------------------------- the wire, not the spec
#
# v4.32. The bridge's ACTUAL payload, copied from a live curl:
#   {"ask":…,"bid":…,"closed_only":true,"count":180,"forming_last":false,
#    "rows":[{"close":…,"high":…,"low":…,"open":…,"time":1787061600,…}]}
# It says "rows"/"time"; the written spec said "candles"/"ts". The first
# build read the spec, so 180 good bars were discarded on every call and
# the page reported EMPTY — a feed that was working perfectly the whole
# time. Build to the wire.

def _wire_reply(rows, **extra):
    """The bridge's real shape, not the documented one."""
    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"ask": 4482.68, "bid": 4482.58, "count": len(rows),
                    "closed_only": False, "forming_last": True,
                    "rows": rows, **extra}

    return Resp()


def _wire_bars(n, newest_age_s, step_s=900):
    import time as _t

    end = int(_t.time()) - newest_age_s
    return [{"open": 4390.0 + i, "high": 4406.5 + i, "low": 4391.1 + i,
             "close": 4393.3 + i, "time": end - step_s * (n - 1 - i),
             "volume": 18687} for i in range(n)]


def test_the_bridges_actual_payload_shape_is_read(monkeypatch):
    """rows/time/open — the names on the wire."""
    from app.services import bridge

    import httpx

    rows = _wire_bars(180, newest_age_s=30)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _wire_reply(rows))
    out = bridge.fetch_chart_candles("GOLD", "15", 180, url=BOX, key="k")

    assert out["state"] == "LIVE", out["error"]
    assert len(out["candles"]) == 180
    assert out["age_s"] is not None and out["age_s"] < 120
    assert out["bid"] == 4482.58 and out["ask"] == 4482.68
    assert out["forming_last"] is True
    # Rows pass through verbatim — we read them, we do not reshape them.
    assert out["candles"][0]["open"] == 4390.0


def test_a_reply_with_no_recognised_array_names_the_keys_it_got(monkeypatch):
    """The next rename must be a NAMED fault, not another silent EMPTY."""
    from app.services import bridge

    import httpx

    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"ask": 1.0, "bid": 1.0, "bars_v2": [{"time": 1}]}

    monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp())
    out = bridge.fetch_chart_candles("GOLD", "15", 10, url=BOX, key="k")
    assert out["state"] == "DOWN"
    assert "no candle array" in out["error"] and "bars_v2" in out["error"]


def test_both_row_shapes_are_accepted(monkeypatch):
    """The documented shape must keep working — the fix widens, never
    swaps, so a bridge that later matches its own spec still renders."""
    from app.services import bridge

    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _reply(
        _bars(5, newest_age_s=20), forming_last=True))
    out = bridge.fetch_chart_candles("GOLD", "15", 5, url=BOX, key="k")
    assert out["state"] == "LIVE" and len(out["candles"]) == 5


def test_the_symbol_picker_offers_the_tracked_list_on_both_pages(user_client, client):
    """v4.35: /desk had a symbol list; /chart and /live-bridge had a bare
    text box, so the only way to change symbol was to know the name and
    type it. A datalist gives the list AND keeps free entry — the bridge
    can serve symbols we have not stored yet, and a hard <select> would
    lock those out."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow
    from datetime import timedelta

    _chart_ready(client)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "PICKME").delete()
    now = utcnow()
    for i in range(3):
        db.add(Candle(symbol="PICKME", tf="15m",
                      ts=now - timedelta(minutes=15 * (3 - i)),
                      open=1, high=2, low=0.5, close=1.5, volume=1))
    db.commit()
    db.close()

    for url in ("/chart?symbol=GOLD&tf=15", "/live-bridge?symbol=GOLD&tf=15"):
        page = user_client.get(url).text
        assert 'list="bb-symbols"' in page, f"{url} has no symbol list"
        assert '<datalist id="bb-symbols">' in page
        assert '<option value="PICKME">' in page, f"{url} list is not populated"

    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "PICKME").delete()
    db.commit()
    db.close()


def test_the_chart_page_polls_levels_not_just_candles(user_client):
    """v4.54 — the page refreshed candles every 15s while LINES was
    baked at page load: /chart/levels.json existed since v4.27 and
    nothing called it, so a new signal, a status change or the 12h TTL
    crossing never reached an open tab. The page must poll the levels
    route and reload on a REAL change (the fingerprint, not age_h —
    age changes every request and would loop)."""
    page = user_client.get("/chart?symbol=GOLD").text
    assert "/chart/levels.json" in page
    assert "levelsFp" in page
    assert "location.reload" in page


def test_open_tabs_do_not_sit_stale_forever(user_client):
    """v4.54 — server-rendered panels (mgmt, NY, the whole desk) are
    snapshots as of page load; a tab left open must re-render on a
    timer, guarded so it never fires mid-input or in a hidden tab."""
    chart = user_client.get("/chart?symbol=GOLD").text
    assert chart.count("location.reload") >= 2   # levels change + 5m sweep
    desk = user_client.get("/desk").text
    assert "location.reload" in desk
    assert "document.hidden" in desk             # visibility-guarded
    assert "INPUT|SELECT|TEXTAREA" in desk       # input-guarded


def test_the_chart_draws_the_structural_ladder(user_client, client):
    """v4.62 — with no live signal the chart drew price on a blank map
    while the desk knew the levels. The ladder (one level engine, one
    truth) now rides the page as thin dotted context lines, and its
    absence is named, never blank."""
    import time
    H2 = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    rows = [{"ts": end - (61 - i) * 900, "o": 100 + i * 0.1,
             "h": 101 + i * 0.1, "l": 99 + i * 0.1,
             "c": 100 + i * 0.1, "v": 5} for i in range(60)]
    assert client.post("/webhooks/brain/candles", headers=H2,
                       json={"symbol": "CHLAD", "tf": "15m",
                             "candles": rows}).status_code == 200
    page = user_client.get("/chart?symbol=CHLAD").text
    assert "var LADDER = [" in page
    assert "structural level ladder" in page
    # a symbol with no candles names the absence instead of guessing
    page2 = user_client.get("/chart?symbol=CHNOLAD").text
    assert "no structural ladder" in page2


def test_the_chart_carries_a_live_bot_state(user_client, client):
    """v4.63 — a signal is an event; a bot state is a continuously
    changing interpretation. The chart renders the desk's intraday
    candidate as the LIVE state (BIAS / SETUP / ACTION separated,
    PAPER-labelled), a per-bar verdict timeline from the lane
    observations, and Pine/brain as optional context whose absence
    never makes the bot look dead."""
    import time
    H3 = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    rows = [{"ts": end - (61 - i) * 900, "o": 100 + i * 0.1,
             "h": 101 + i * 0.1, "l": 99 + i * 0.1,
             "c": 100 + i * 0.1, "v": 5} for i in range(60)]
    assert client.post("/webhooks/brain/candles", headers=H3,
                       json={"symbol": "CHBOT", "tf": "15m",
                             "candles": rows}).status_code == 200
    page = user_client.get("/chart?symbol=CHBOT").text
    assert "BOT STATE — LIVE" in page
    assert "PAPER — research, never executable" in page
    assert "BIAS" in page and "SETUP" in page and "ACTION" in page
    assert "var BOTL = " in page                  # live levels reach the canvas
    assert "state timeline" in page
    assert "no active signal · the bot state stands on its own" in page


def test_bot_state_speaks_the_conditional_vocabulary(user_client, client):
    """v4.64 — the bot shows the CONDITION that makes a level valid, in
    one fixed vocabulary, from a machine-readable struct restating the
    lane's own deterministic life rule — never an invented condition.
    Stage headline + confirmation + WHY all conclude with one action."""
    import time
    H4 = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    rows = [{"ts": end - (61 - i) * 900, "o": 100 + i * 0.1,
             "h": 101 + i * 0.1, "l": 99 + i * 0.1,
             "c": 100 + i * 0.1, "v": 5} for i in range(60)]
    assert client.post("/webhooks/brain/candles", headers=H4,
                       json={"symbol": "CHCONF", "tf": "15m",
                             "candles": rows}).status_code == 200

    from app.database import SessionLocal
    from app.routers.chart import _bot_state

    db = SessionLocal()
    try:
        bot = _bot_state(db, "CHCONF")
    finally:
        db.close()
    assert "fault" not in bot
    assert bot["stage"] in ("NO SETUP", "DEVELOPING", "READY")
    cf = bot["confirmation"]
    assert cf["status"] in ("WAITING", "CONFIRMED", "NOT CONFIRMED", "FAILED")
    assert cf["text"]                              # never blank
    if bot["stage"] in ("DEVELOPING", "READY"):
        # machine-readable restatement of the lane's own rule:
        assert cf["type"] == "PULLBACK_TO_LEVEL"
        assert cf["trigger_price"] == bot["candidate"]["entry"]
        assert cf["invalidation_price"] == bot["candidate"]["sl"]
        assert "kills the setup" in cf["text"]

    page = user_client.get("/chart?symbol=CHCONF").text
    assert "CONFIRMATION" in page                  # on the chart AND panel
    assert "→ " in page                            # WHY concludes with action
    for word in ("NO SETUP", "DEVELOPING", "READY"):
        pass                                       # vocabulary is fixed:
    assert bot["action"] in (
        "WAIT", "WAIT FOR ENTRY",
        "BUY SETUP VALID (paper — you place every order)",
        "SELL SETUP VALID (paper — you place every order)",
        "DECISION BLOCKED — DATA FRESHNESS")
