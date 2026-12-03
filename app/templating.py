from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.config import get_settings

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.globals["settings"] = get_settings()
templates.env.globals["app_name"] = "Brother Bot"
# v4.33: the running build, on every page. "Is it deployed?" should be a
# glance, not an investigation.
from app.version import VERSION as _VERSION  # noqa: E402

templates.env.globals["app_version"] = _VERSION


def fmt_money(value, currency: str = "$") -> str:
    """Money, rounded AT THE DISPLAY BOUNDARY — the stored value keeps its
    full precision, only the pixel is rounded. A negative reads -$42.50,
    not $-42.50: the sign belongs to the amount, not to the symbol."""
    try:
        return f"-{currency}{abs(value):,.2f}" if value < 0 else f"{currency}{value:,.2f}"
    except (TypeError, ValueError):
        return "—"


# v5.248 — a lane's entry level in words that match the code (display only; services/lane_words).
from app.services.lane_words import entry_words as _lane_entry_words  # noqa: E402

templates.env.globals["lane_entry_words"] = _lane_entry_words


templates.env.filters["money"] = fmt_money


def fmt_age(dt) -> str:
    """Humanized age of a timestamp: 42s, 4m, 3h, 21d."""
    from datetime import datetime, timezone

    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    seconds = int((datetime.now(timezone.utc) - dt).total_seconds())
    # v3.16: a timestamp in the FUTURE is clock skew, not freshness. It used
    # to render as "-1m ago", which reads like a fresh heartbeat while
    # actually meaning the sender's clock is ahead of ours.
    if seconds < -60:
        ahead = -seconds
        return (f"+{ahead}s ahead" if ahead < 60 else
                f"+{ahead // 60}m ahead" if ahead < 3600 else f"+{ahead // 3600}h ahead")
    if seconds < 0:
        seconds = 0
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def in_tz(dt, tzname: str | None) -> str:
    """HH:MM in the viewer's own timezone (v3.18). Every stored time is UTC;
    this only ADDS the local reading beside it, so 'is the app late?' is
    never a mental subtraction. Unknown zone -> empty, never a guess."""
    from datetime import timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    if dt is None or not tzname or tzname.upper() == "UTC":
        return ""
    try:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(ZoneInfo(tzname)).strftime("%H:%M")
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return ""


templates.env.filters["age"] = fmt_age
# v4.73: price formatting in templates — same px as everywhere else,
# so a template can never round a level differently than the services.
from app.services.precision import px as _px  # noqa: E402
templates.env.filters["px"] = _px
templates.env.filters["in_tz"] = in_tz


def _utcnow():
    """Template-side clock so any partial can state the current instant
    without every route having to pass it (v3.18)."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


templates.env.globals["utcnow"] = _utcnow

# Symbol-aware price formatting (P0.3): usage {{ value | px(symbol) }}.
# One decimals table for the whole platform — see services/precision.py.
from app.services.precision import px as fmt_px  # noqa: E402

templates.env.filters["px"] = fmt_px


def _server_now_ms() -> int:
    """Epoch ms at render time — the anchor for the on-page digital clock.
    The clock ticks client-side but counts from THIS server instant, so a
    wrong device clock cannot shift the displayed market time (v4.3; the
    'app late 1h44min' lesson)."""
    import time as _time

    return int(_time.time() * 1000)


templates.env.globals["server_now_ms"] = _server_now_ms

import os as _os  # noqa: E402

templates.env.globals["session_shift_h"] = int(_os.environ.get("BB_SESSION_SHIFT_HOURS", "0"))


# v5.18 — one read model for the brain's fail-soft keys, so every page
# that shows a decision row prints the same words. See services/fail_soft.
from app.services.fail_soft import fail_soft_of as _fail_soft_of  # noqa: E402

templates.env.globals["fail_soft"] = _fail_soft_of

# v5.223 — the menu asks the SAME list the server gate asks (services/access):
# a page is never drawn for a user the gate would refuse, and never hidden
# from one it would let in.
from app.services.access import home_for as _home_for, nav_allows as _nav_allows  # noqa: E402

templates.env.globals["nav_allows"] = _nav_allows
templates.env.globals["home_for"] = _home_for


def _pending_registrations():
    """How many registrations wait for a decision — for the admin menu badge
    on every admin page. None when the count could not be read (the badge
    then shows "?", never 0: silence is not "none waiting")."""
    try:
        from app.database import SessionLocal
        from app.services.user_admin import pending_count

        db = SessionLocal()
        try:
            return pending_count(db)
        finally:
            db.close()
    except Exception:                            # noqa: BLE001 — a badge never breaks a page
        return None


templates.env.globals["pending_registrations"] = _pending_registrations
