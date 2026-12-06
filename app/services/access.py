"""🚪 PAGE ACCESS — which pages an approved, non-admin user may open (v5.223).

WHY THIS EXISTS. Until 5.222 every registered account could open every user
page and press every button on it: start a soak, run a factory search, reset
the AI budget, mint an API key with write scope. The menu was the only thing
between a stranger and those routes, and a menu is not a gate. Shyam,
2026-11-23: "all page not should have access for user. user need terminal,
desk" — and, the same hour, the v7 desk.

THE RULE. One list, read in two places: `deps.current_user` refuses a path
that is not on it (server side, before the handler runs), and the dashboard
menu draws only what is on it. A page cannot be in the menu and refused, or
out of the menu and open.

  admin / superadmin ........ every user page (the admin area has its own gate)
  access_level == "full" .... every user page, never the admin area
  access_level == "standard"  the list below, nothing else

The list is an ALLOW list: a route added tomorrow is closed to standard
users until someone writes it here. It holds read pages and the user's own
account pages; it holds no button that spends, records, trains or starts
anything shared.

The Terminal is a separate application: it accepts a visitor when this
platform answers 200 on `/chart/levels.json` for their session cookie, so the
two chart JSON routes are what "Terminal" means on this list.

NOT A TRADING GATE. Nothing here reads a signal or a level.
"""
from __future__ import annotations

RULE = "page-access-v1"

# (path, also everything under it?) — GET
_GET_EXACT = {
    "/desk", "/desk/legend", "/desk/macro", "/desk/news-state",   # Trade Desk and its read-only sub-pages
    "/desk/context", "/desk/evidence",                            # v5.255: the same read-only sections /desk drew until 5.254, on their own pages
    "/v7",                                                        # v7 Desk
    "/live", "/feed", "/signals",                                 # Live, Signal Feed, Signal History
    "/chart", "/chart/candles.json", "/chart/levels.json",        # Chart; the Terminal's sign-in probe and forming bar
    "/profile", "/security", "/telegram", "/support",             # the user's own account
}
_GET_PREFIX = ("/signals/", "/support/")

_POST_EXACT = {
    "/profile/save",
    "/security/password", "/security/2fa/start", "/security/2fa/confirm", "/security/2fa/disable",
    "/telegram/save", "/telegram/events", "/telegram/test",
    "/support/new",
    "/notifications/read-all",
}
_POST_PREFIX = ("/security/sessions/", "/support/")

# The Terminal lives outside this app (Caddy/nginx serve /terminal/); it is on
# the menu for everyone it would accept.
_EXTERNAL = ("/terminal/",)

STANDARD_HOME = "/desk"


def standard_allows(method: str, path: str) -> bool:
    """True when a STANDARD user may send `method` to `path`."""
    path = path.rstrip("/") or "/"
    method = (method or "GET").upper()
    if method in ("GET", "HEAD"):
        return path in _GET_EXACT or path.startswith(_GET_PREFIX)
    if method == "POST":
        return path in _POST_EXACT or path.startswith(_POST_PREFIX)
    return False


def may_open(user, method: str, path: str) -> bool:
    """The one question the session gate asks about a path."""
    if user is None:
        return False
    if user.has_full_access:
        return True
    return standard_allows(method, path)


def nav_allows(user, href: str) -> bool:
    """The same list, asked by the menu."""
    if user is None:
        return False
    if user.has_full_access or href.startswith(_EXTERNAL):
        return True
    return standard_allows("GET", href)


def home_for(user) -> str:
    """Where a signed-in user lands when no page was asked for."""
    if user.is_admin:
        return "/admin"
    return "/dashboard" if user.has_full_access else STANDARD_HOME
