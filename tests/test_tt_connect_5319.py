"""5.319 — connecting a new account to the Trading Terminal is made easy. Page only.

Shyam, 31 Dec 2026: "Also need to make easy way new account connect."

The way itself existed (the form of the Account Manager; the password locked in the browser; the execution service makes
the account's own MetaTrader and logs in). Tried on a stand it worked, and three things were clumsy, which is what
changed:

* seven fields stood side by side: now THREE are typed (login, password, server) and the rest is filled in under "More";
* after Connect the page said "watch the Connection column": now the steps are shown one by one where the button is;
* the terminal had no way to the form but a small link: its account chooser now ends with "+ connect another account…".

What is held here:

* a step is ticked only from what accounts.json says; "NOT KNOWN", "never", STALE and OFFLINE are never a tick;
* a refused login prints the service's own words and says which button repairs it;
* the new page code sends nothing and reads nothing by itself: the form's own submit is the only sender, as before;
* a plain password is still refused by the platform; no Python, no table, no service file changes in this release.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TT = ROOT / "app" / "templates" / "dash" / "tt"
NODE = shutil.which("node")


def _page() -> str:
    return (TT / "accounts.html").read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    """One two-space-indented function of the page's script, word for word."""
    m = re.search(r"^  function " + re.escape(name) + r"\(.*?^  }$", src, re.M | re.S)
    assert m, name
    return m.group(0)


def _steps(account: dict) -> dict:
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    src = _page()
    tone = re.search(r"^  var MODE_TONE = .*$", src, re.M)
    assert tone
    prog = "\n".join([tone.group(0), _fn(src, "known"), _fn(src, "dash"), _fn(src, "ageWords"), _fn(src, "connectSteps"),
                      "console.log(JSON.stringify(connectSteps(" + json.dumps(account) + ")));"])
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _acc(**over) -> dict:
    """An account as accounts.json gives it one second after Connect was pressed (see core.account_dict)."""
    a = {"id": 7, "label": "second demo", "broker": "IC Markets EU", "server": "ICMarketsEU-Demo", "login": "75419", "claimed_type": "demo",
         "desired": "connected", "conn_status": "never", "conn_detail": "", "link": "NEVER", "link_age_s": None, "mode": "NOT KNOWN",
         "can_trade": False, "cannot_trade_reason": "The broker has not said whether this account is DEMO.", "needs_reconcile": False,
         "has_secret": True, "bridge_id": 1, "bridge_name": "windows-box-1", "bridge_online": True, "simulated": False, "currency": None,
         "last_sync_at": None}
    a.update(over)
    return a


def _states(r: dict) -> list:
    return [s[0] for s in r["steps"]]


# ---------------------------------------------------------------- the steps say only what was reported

def test_right_after_connect_nothing_the_service_has_not_reported_is_ticked():
    r = _steps(_acc())
    assert _states(r) == ["ok", "ok", "wait", "wait"] and r["done"] is False and r["failed"] is False
    assert "Logging in at the broker" in r["steps"][2][1]
    assert r["steps"][3][1] == "DEMO or REAL: NOT KNOWN until the broker has answered."


def test_the_platforms_words_not_known_are_not_a_mode_and_never_get_a_tick():
    """Found on the stand: the first draft printed a tick beside "The broker says this account is NOT KNOWN"."""
    r = _steps(_acc(conn_status="connected", link="LIVE", link_age_s=1, mode="NOT KNOWN"))
    assert _states(r)[3] == "wait" and r["done"] is False
    assert not any("says this account is NOT KNOWN" in s[1] for s in r["steps"])


def test_connected_live_and_demo_is_done_and_says_whether_orders_can_be_placed():
    r = _steps(_acc(conn_status="connected", link="LIVE", link_age_s=2, mode="DEMO", can_trade=False,
                    cannot_trade_reason="Order sending is switched off on this server."))
    assert _states(r) == ["ok", "ok", "ok", "ok"] and r["done"] is True and r["failed"] is False
    assert r["steps"][2][1] == "The broker accepted the login. Last report 2 s ago."
    assert r["steps"][3][1] == "The broker says this account is DEMO."
    assert r["steps"][3][2] == "No orders: Order sending is switched off on this server."
    assert _steps(_acc(conn_status="connected", link="LIVE", link_age_s=2, mode="DEMO", can_trade=True))["steps"][3][2] == "Orders can be placed."


@pytest.mark.parametrize("link", ["STALE", "OFFLINE", "NEVER"])
def test_a_status_word_connected_without_a_live_link_is_not_done(link):
    r = _steps(_acc(conn_status="connected", link=link, link_age_s=400, mode="DEMO"))
    assert _states(r)[2] == "unknown" and r["done"] is False
    assert link in r["steps"][2][1]


def test_a_refused_login_prints_the_services_own_words_and_names_the_button_that_repairs_it():
    words = "initialize failed: (-6, 'Terminal: Authorization failed') (next try in 30 s)"
    r = _steps(_acc(conn_status="login_failed", conn_detail=words, link="NEVER"))
    assert _states(r)[2] == "bad" and r["failed"] is True and r["done"] is False
    assert r["steps"][2][1] == "The broker REFUSED the login: " + words
    assert "New password" in r["steps"][2][2] and "Remove" in r["steps"][2][2]


def test_an_offline_service_is_waiting_and_the_login_is_said_not_to_have_started():
    r = _steps(_acc(bridge_online=False))
    assert _states(r)[1] == "wait" and "OFFLINE" in r["steps"][1][1]
    assert r["steps"][2][1] == "The login has not started: no report from the execution service yet."
    assert _steps(_acc(bridge_online=None))["steps"][1] == ["unknown", "Whether the execution service is online is NOT KNOWN."]


def test_a_real_account_is_named_real_without_a_green_tick_and_says_no_orders():
    r = _steps(_acc(conn_status="connected", link="LIVE", link_age_s=1, mode="REAL", can_trade=False,
                    cannot_trade_reason="The broker says this account is REAL. Live trading is not built."))
    assert r["steps"][3][0] == "unknown" and r["steps"][3][1] == "The broker says this account is REAL."
    assert r["steps"][3][2].startswith("No orders: ")


@pytest.mark.parametrize("status, word", [("no_terminal", "has no MetaTrader"), ("seal_failed", "could not open the locked password"),
                                          ("lost", '"lost"'), ("error", '"error"')])
def test_the_services_other_failures_are_printed_with_its_detail(status, word):
    r = _steps(_acc(conn_status=status, conn_detail="its own words"))
    assert _states(r)[2] == "bad" and word in r["steps"][2][1] and r["steps"][2][1].endswith(": its own words")


def test_a_status_this_page_does_not_know_is_printed_as_it_is_and_is_not_done():
    r = _steps(_acc(conn_status="something_new", link="LIVE", mode="DEMO"))
    assert r["steps"][2] == ["unknown", 'The service reports "something new".'] and r["done"] is False


def test_an_account_not_asked_to_connect_and_one_without_a_password_say_so():
    assert _steps(_acc(desired="disconnected"))["steps"][2][0] == "wait"
    r = _steps(_acc(has_secret=False))
    assert r["steps"][0][0] == "bad" and r["failed"] is True


# ---------------------------------------------------------------- the form

def test_three_fields_are_typed_and_the_rest_sits_under_more():
    page = _page()
    more_a, more_b = page.index('<details id="tt-more"'), page.index("</details>", page.index('<details id="tt-more"'))
    for ident in ("tt-login", "tt-password", "tt-server"):
        assert page.index(f'id="{ident}"') < more_a, ident
    for ident in ("tt-broker", "tt-label", "tt-bridge"):
        assert more_a < page.index(f'id="{ident}"') < more_b, ident
    assert more_a < page.index('name="tt-claimed" value="demo" checked') < more_b
    assert page.index('id="tt-add-btn"') > more_b
    for ident in ("connect", "tt-more-say", "tt-server-own", "tt-steps", "tt-add-msg", "tt-server-list", "tt-server-note", "tt-bridge-note", "tt-live-note"):
        assert page.count(f'id="{ident}"') == 1, ident


def test_a_field_under_more_that_stops_the_form_opens_more_and_a_choice_of_service_is_never_folded_away():
    page = _page()
    assert "if (focus && $('tt-more').contains(focus)) $('tt-more').open = true;" in page
    assert "if (usable.length > 1 && !sel.value) $('tt-more').open = true;" in page


def test_the_new_page_code_sends_nothing_and_reads_nothing():
    page = _page()
    for name in ("connectSteps", "drawSteps", "drawOwnServers", "moreSay"):
        body = _fn(page, name)
        for word in ("fetch(", "post(", "XMLHttpRequest", "sendBeacon", "localStorage", "password"):
            if word == "password" and name == "connectSteps":
                continue                                # its words speak ABOUT the password; it is handed no password
            assert word not in body, f"{name} holds {word}"
    assert "a.password" not in _fn(page, "connectSteps") and "pwEl" not in _fn(page, "connectSteps")
    assert page.count("post('/accounts/add'") == 1
    assert page.count("fetch(") == 3                    # the page's one `post` helper, servers.json, accounts.json: the three of 5.318


def test_an_own_server_button_only_types_the_server():
    body = _fn(_page(), "drawOwnServers")
    assert "b.addEventListener('click', function () { $('tt-server').value = srv; });" in body
    assert "b.type = 'button'" in body                  # never a submit


def test_the_password_still_leaves_the_page_before_anything_is_sent_and_a_failure_starts_no_steps():
    page = _page()
    sub = page[page.index("$('tt-add').addEventListener('submit'"):]
    assert sub.index("pwEl.value = '';") < sub.index("lockTo(bridge, login, server, password)") < sub.index("post('/accounts/add'")
    ok = sub[sub.index("}).then(function (res) {"):sub.index("}).catch(function (e) {")]
    assert "S.watch = {id: a.id, t0: Date.now(), first: a, seen: false}; drawSteps();" in ok
    bad = sub[sub.index("}).catch(function (e) {"):sub.index("}).then(function () { btn.disabled = false;")]
    assert "S.watch = null; drawSteps();" in bad and "tableSay(" in bad


# ---------------------------------------------------------------- the terminal's chooser

def test_the_terminals_account_chooser_ends_with_the_way_to_the_form_and_it_only_opens_a_page():
    js = (TT / "_tt_panels.js").read_text(encoding="utf-8")
    assert ".concat([['+', '+ connect another account…']])" in js
    line = next(ln for ln in js.splitlines() if "sel.addEventListener('change'" in ln)
    assert "if (v === '+') { location.href = P + '/accounts#connect'; return; }" in line
    assert line.index("if (v === '+')") < line.index("return; }")
    nxt = js.splitlines()[js.splitlines().index(line) + 1]
    assert "setAccount(CFG.accounts[i].id)" in nxt and "String(CFG.accounts[i].id) === v" in nxt      # '+' is no account id: ids are numbers
    assert "location.hash === '#connect'" in _page() and "$('tt-login').focus()" in _page()


# ---------------------------------------------------------------- the platform is as it was

def test_no_python_of_the_module_changed_and_a_plain_password_is_still_refused(client, admin_client):
    from tests._tt_fake import HDR, PREFIX, enrol, switch_on

    switch_on(admin_client, execution=False)
    try:
        fb, bid = enrol(admin_client, "connect bridge 5319")
        r = admin_client.post(PREFIX + "/accounts/add", headers=HDR,
                              json={"login": "75419", "server": "ICMarketsEU-Demo", "broker": "IC Markets EU", "bridge_id": bid, "password": "x"})
        assert r.status_code == 400 and "plain password" in r.json()["error"]
        page = admin_client.get(PREFIX + "/accounts")
        assert page.status_code == 200
        assert 'id="connect"' in page.text and "function connectSteps(a)" in page.text and 'id="tt-steps"' in page.text
    finally:
        admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": False}, headers=HDR)
