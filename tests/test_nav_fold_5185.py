"""v5.185 — the dashboard's left menu: every group is a fold-away <details> (open on its own pages, closed elsewhere,
the viewer's toggles remembered in the browser only), icons without numbers, and EVERY link in the menu renders —
a menu entry that 404s or 500s is a missing page, and the sweep below fails on it."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "app" / "templates" / "dash" / "_base.html"


def nav_entries():
    src = BASE.read_text()
    return re.findall(r"\('([\w_]+)','(/[^']*)','([^']*)','([^']*)'\)", src)


def test_every_menu_link_renders_for_a_logged_in_user(user_client):
    entries = nav_entries()
    assert len(entries) >= 80
    bad = {}
    # v5.198: a link served OUTSIDE the app process is not the app's to render. /terminal/ is the SignalMesh
    # Terminal, a separate container Caddy serves under this site behind the same login (PR #97); the app
    # answers 404 for it by design. Named here with its reason, never silently skipped.
    external = {"/terminal/": "SignalMesh Terminal — served by Caddy, not by this app"}
    for key, href, icon, label in entries:
        if href in external:
            continue
        r = user_client.get(href, follow_redirects=True)
        if r.status_code != 200:
            bad[href] = r.status_code
    assert not bad, bad


def test_every_group_folds_and_opens_on_its_own_pages(user_client):
    src = BASE.read_text()
    groups = re.findall(r"\('([A-Z &]+)', \[", src)
    assert len(groups) >= 8
    dash = user_client.get("/dashboard").text
    assert dash.count("<details") == len(groups)
    assert dash.count('data-active="1" open>') == 1 and dash.count('data-active="0" >') == len(groups) - 1   # only WORKSPACE (holds /dashboard) is open
    import html

    for key, href, icon, label in nav_entries():
        assert f">{icon}</span>{html.escape(label)}</a>" in dash, (icon, label)                   # icon, then the label
    assert not re.search(r"<span class=\"w-5 text-center[^\"]*\">\d+\.</span>", dash)             # no numbers beside icons
    cards = user_client.get("/crypto-hunter/cards").text
    assert re.search(r'<details class="bb-nav-group" data-group="CRYPTO HUNTER" data-active="1" open', cards)
    assert re.search(r'<details class="bb-nav-group" data-group="CRYPTO HUNTER" data-active="0" >', dash)
    for label in ("Crypto Screener", "Crypto Cards", "Crypto Signals", "Crypto Alerts", "Crypto Performance", "Crypto Universe", "Crypto Settings", "Crypto Investment Plan",
                  "Stock Cards", "Stock Signals", "Stock Alert Settings"):
        assert label in dash
