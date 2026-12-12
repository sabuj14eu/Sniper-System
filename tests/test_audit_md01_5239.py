"""Audit MD-01 — the candle ingest refuses a bar that cannot be a bar, and
its reply counts what it refused and why.

Until now the only value check was `float()`. Bars read back from the
table as (1, 0.5, 2, -3), (1, 1, 1, NaN) and (inf, 1, 1, 1), and five
zero-low crypto bars were found live (MD-15). Both doors share
`upsert_candles_report`: `/webhooks/brain/candles` (brain secret) and
`/api/v1/heartbeat/candles` (the reporter's API key).

The bodies are sent as raw JSON text on purpose: `NaN`, `Infinity` and
`1e400` are what a sender's serializer actually emits, and the client's
own encoder would refuse to write them.
"""
import json
import time

import pytest

H = {"X-Brain-Secret": "test-brain-secret", "Content-Type": "application/json"}
TF, STEP = "15m", 900

# (name, the bar's fields as raw JSON text, the reason the reply must name)
BAD_BARS = [
    ("the audit's inverted bar", '"o": 1, "h": 0.5, "l": 2, "c": -3', "non_positive"),
    ("high below low", '"o": 1.5, "h": 1, "l": 2, "c": 1.5', "high_below_low"),
    ("open above high", '"o": 3, "h": 2, "l": 1, "c": 1.5', "outside_high_low"),
    ("close below low", '"o": 1.5, "h": 2, "l": 1, "c": 0.5', "outside_high_low"),
    ("close is NaN", '"o": 1, "h": 1, "l": 1, "c": NaN', "non_finite"),
    ("open overflows to inf", '"o": 1e400, "h": 1, "l": 1, "c": 1', "non_finite"),
    ("high is Infinity", '"o": 1, "h": Infinity, "l": 1, "c": 1', "non_finite"),
    ("low is -Infinity", '"o": 1, "h": 1, "l": -Infinity, "c": 1', "non_finite"),
    ("zero low (the MD-15 shape)", '"o": 8500, "h": 8600, "l": 0, "c": 8550', "non_positive"),
    ("all negative", '"o": -1, "h": -0.5, "l": -2, "c": -1', "non_positive"),
    ("negative volume", '"o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": -5', "bad_volume"),
    ("non-numeric volume", '"o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": "many"', "bad_volume"),
    ("NaN volume", '"o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": NaN', "bad_volume"),
    ("negative spread", '"o": 1, "h": 2, "l": 0.5, "c": 1.5, "spread": -1', "bad_spread"),
    ("non-numeric spread", '"o": 1, "h": 2, "l": 0.5, "c": 1.5, "spread": "wide"', "bad_spread"),
]
IDS = [b[0] for b in BAD_BARS]


def _base(back: int) -> int:
    """A closed bar's open time, `back` bars ago."""
    return int(time.time()) // STEP * STEP - STEP * back


def _body(symbol: str, bars: list[str]) -> str:
    return '{"symbol": "%s", "tf": "%s", "source": "md01", "candles": [%s]}' % (
        symbol, TF, ", ".join("{%s}" % b for b in bars))


def _count(symbol: str) -> int:
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        return db.query(Candle).filter_by(symbol=symbol, tf=TF).count()
    finally:
        db.close()


def _wipe(symbol: str) -> None:
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        db.query(Candle).filter_by(symbol=symbol).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


@pytest.fixture(scope="module")
def api_key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "md01", "permissions": "write"},
                         follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]      # 5.239 API-02: the key is in the page body, never in a URL


@pytest.mark.parametrize("name,fields,why", BAD_BARS, ids=IDS)
def test_the_brain_door_refuses_a_bar_that_cannot_be_a_bar(client, name, fields, why):
    sym = "MD01BRAIN"
    _wipe(sym)
    r = client.post("/webhooks/brain/candles", headers=H,
                    content=_body(sym, ['"ts": %d, %s' % (_base(40), fields)]))
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["stored"] == 0 and _count(sym) == 0, f"{name}: stored"
    assert rep["rejected_malformed"] == 1 and rep["rejected_invalid"] == 1
    assert rep["rejected_reasons"] == {why: 1}
    assert rep["rejected_examples"][0]["why"] == why and rep["rejected_examples"][0]["ts"]
    assert rep["received"] == 1


@pytest.mark.parametrize("name,fields,why", BAD_BARS, ids=IDS)
def test_the_reporter_door_refuses_the_same_bar(user_client, api_key, name, fields, why):
    sym = "MD01API"
    _wipe(sym)
    r = user_client.post("/api/v1/heartbeat/candles",
                         headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                         content=_body(sym, ['"ts": %d, %s' % (_base(40), fields)]))
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["stored"] == 0 and _count(sym) == 0, f"{name}: stored"
    assert rep["rejected_malformed"] == 1 and rep["rejected_invalid"] == 1
    assert rep["rejected_reasons"] == {why: 1}


def test_one_bad_bar_does_not_cost_the_batch_and_the_counts_add_up(client):
    """Good bars around bad ones store; every bar of the batch is accounted
    for; the old report keys are all still there under their old names."""
    sym = "MD01MIX"
    _wipe(sym)
    b = _base(60)
    bars = [
        '"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 10' % b,                 # good
        '"ts": %d, "o": 1, "h": 0.5, "l": 2, "c": 1.5' % (b + STEP),                # high below low
        '"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": NaN' % (b + 2 * STEP),            # NaN
        '"ts": %d, "o": 1, "h": 1, "l": 1, "c": 1, "v": 0' % (b + 3 * STEP),        # good: flat, volume 0
        '"ts": "garbage", "o": 1, "h": 2, "l": 0.5, "c": 1.5',                      # unparseable (the old class)
        '"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": 1.5' % (int(time.time()) + 7200),  # future
        '"ts": %d, "o": 2, "h": 2, "l": 1, "c": 1' % (b + 4 * STEP),                # good: open==high, close==low
    ]
    r = client.post("/webhooks/brain/candles", headers=H, content=_body(sym, bars))
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["ok"] is True
    assert (rep["stored"], rep["rejected_future"], rep["rejected_forming"], rep["received"]) == (3, 1, 0, 7)
    assert rep["rejected_malformed"] == 3 and rep["rejected_invalid"] == 2
    assert rep["rejected_reasons"] == {"high_below_low": 1, "non_finite": 1, "unparseable": 1}
    assert sum(rep["rejected_reasons"].values()) == rep["rejected_malformed"]
    assert [e["why"] for e in rep["rejected_examples"]] == ["high_below_low", "non_finite"]
    assert rep["stored"] + rep["rejected_future"] + rep["rejected_forming"] + rep["rejected_malformed"] == rep["received"]
    assert _count(sym) == 3
    _wipe(sym)


def test_a_clean_batch_reports_nothing_refused_and_keeps_every_old_key(client):
    sym = "MD01CLEAN"
    _wipe(sym)
    b = _base(30)
    r = client.post("/webhooks/brain/candles", headers=H, content=json.dumps({
        "symbol": sym, "tf": TF, "candles": [
            {"ts": b + i * STEP, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 0, "spread": 0} for i in range(3)]}))
    rep = r.json()
    assert rep == {"ok": True, "stored": 3, "rejected_future": 0, "rejected_forming": 0,
                   "rejected_malformed": 0, "received": 3,
                   "rejected_invalid": 0, "rejected_reasons": {}, "rejected_examples": []}
    _wipe(sym)


def test_a_refused_bar_never_alters_the_bar_already_held(client):
    """A bad re-push of a stored timestamp must leave the stored bar exactly
    as it was — refusal is not an update, and nothing held is deleted."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    sym = "MD01HELD"
    _wipe(sym)
    b = _base(30)
    good = '"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 10' % b
    assert client.post("/webhooks/brain/candles", headers=H, content=_body(sym, [good])).json()["stored"] == 1
    r = client.post("/webhooks/brain/candles", headers=H,
                    content=_body(sym, ['"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": NaN, "v": 99' % b]))
    assert r.json()["stored"] == 0 and r.json()["rejected_invalid"] == 1
    db = SessionLocal()
    try:
        row = db.query(Candle).filter_by(symbol=sym, tf=TF).one()
        assert (row.open, row.high, row.low, row.close, row.volume) == (1.0, 2.0, 0.5, 1.5, 10.0)
    finally:
        db.close()
    _wipe(sym)


def test_the_examples_name_the_bar_but_stay_short(client):
    sym = "MD01MANY"
    _wipe(sym)
    b = _base(80)
    bars = ['"ts": %d, "o": 1, "h": 2, "l": 0.5, "c": -1' % (b + i * STEP) for i in range(12)]
    rep = client.post("/webhooks/brain/candles", headers=H, content=_body(sym, bars)).json()
    assert rep["stored"] == 0 and rep["rejected_invalid"] == 12 and rep["rejected_reasons"] == {"non_positive": 12}
    assert len(rep["rejected_examples"]) == 5
    assert _count(sym) == 0
