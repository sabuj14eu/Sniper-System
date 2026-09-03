"""v5.20 — the picture obeys the same ordering as the caption.

After v5.19 the BTC chart caption read "broker position > management >
entry signal > expired plan" while the canvas drew the expired SELL
plan's four lines with axis labels and nothing for the live BUY
position. Also caught here: a v5.17 regression — the far-candidate
paint still compared against the retired PASSED state.
"""
import pathlib

from tests.test_position_direction_519 import _candles, _expired_sell_signal, _open


def test_position_lines_are_built_from_the_position_only():
    from app.routers.chart import _position_lines

    mgmt = {"positions": [{
        "position": {"side": "BUY", "ticket": "1873768255", "origin": "ORPHAN"},
        "levels": {"entry": 75000.0, "tp1": 78000.0,
                   "shadow_action": {"candidate_sl": 77630.0}},
        "invalidation": {"hard": 72380.2, "hard_source": "V7_FACT"}}]}
    lines = {l["kind"]: l for l in _position_lines(mgmt, "BTC")}
    assert set(lines) == {"pos_entry", "pos_stop", "pos_tp", "pos_shadow"}
    assert lines["pos_stop"]["value"] == 72380.2
    assert "BROKER STOP #1873768255 BUY · V7_FACT" == lines["pos_stop"]["label"]
    assert "never sent" in lines["pos_shadow"]["label"]
    # no stop ⇒ no stop line; nothing is invented
    mgmt["positions"][0]["invalidation"] = {}
    assert "pos_stop" not in {l["kind"] for l in _position_lines(mgmt, "BTC")}
    assert _position_lines(None, "BTC") == []


def test_the_chart_page_carries_the_position_lines_and_names_the_old_plan(client, user_client):
    # The canvas and its legend live in the bridge-dependent branch, so
    # the branch is ENTERED (v5.14's lesson) by configuring a bridge for
    # the duration of the render, then clearing it for the tests after.
    from tests.test_chart_bridge import H, _clear_creds

    _candles(client, "PLR")
    _expired_sell_signal(client, "PLR", "PLR-SELL-OLD")
    _open("PLR", "BUY", "L-1", sl=4300.0)
    _clear_creds()
    assert client.post("/webhooks/brain/bridge-config", headers=H, json={
        "url": "http://164.0.0.1:5001/", "key": "a-48-char-looking-secret",
        "note": "v5.20 render test"}).status_code == 200
    try:
        r = user_client.get("/chart?symbol=PLR")
        assert r.status_code == 200, r.text[:400]
        body = r.text
        assert "BROKER STOP #L-1 BUY" in body          # POSL reached the page
        assert "var POSL = [" in body and '"pos_stop"' in body
        assert "solid red" in body and "BROKER STOP (V7_FACT)" in body
        assert "OLD PLAN SL (expired)" in body
    finally:
        _clear_creds()


def test_expired_plan_axis_labels_say_old_and_far_candidates_draw_dashed():
    src = pathlib.Path("app/templates/dash/chart.html").read_text()
    assert "(STALE ? 'OLD ' : '')" in src
    assert "' HIST'" not in src
    # the v5.17 retirement of PASSED must not leave a far candidate solid
    assert "== 'PASSED'" not in src
    assert "in ('APPROACHING', 'FAR')" in src
    # position lines are drawn AFTER the expired plan and the bot candidate
    assert src.index("POSL.forEach(function (l) {\n      if (off.indexOf(l)") > src.index("LINES.forEach(function (l) {\n      if (off.indexOf(l)")
    assert src.index("POSL.forEach(function (l) {\n      if (off.indexOf(l)") > src.index("BOTL.forEach(function (l) {\n      if (Math.abs")


def test_zoom_and_pan_are_a_window_over_the_same_bars(user_client):
    """v5.21 — display only. The window changes what is drawn, never
    what is loaded, and NOW (last bar, levels) is outside the window."""
    src = pathlib.Path("app/templates/dash/chart.html").read_text()
    assert "function visible()" in src
    assert "var lastBar = bars[bars.length - 1];   // NOW" in src
    assert "vb.forEach(function (b, i) {" in src
    assert "cv.addEventListener('wheel'" in src and "dblclick" in src
    # the fetch is unchanged: same 180 bars, no new data path
    assert "&n=180'" in src
    r = user_client.get("/chart?symbol=GOLD")
    assert r.status_code == 200
