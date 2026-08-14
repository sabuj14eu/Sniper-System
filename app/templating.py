from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.config import get_settings

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.globals["settings"] = get_settings()
templates.env.globals["app_name"] = "Brother Bot"


def fmt_money(value, currency: str = "$") -> str:
    try:
        return f"{currency}{value:,.2f}"
    except (TypeError, ValueError):
        return "—"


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


templates.env.filters["age"] = fmt_age

# Symbol-aware price formatting (P0.3): usage {{ value | px(symbol) }}.
# One decimals table for the whole platform — see services/precision.py.
from app.services.precision import px as fmt_px  # noqa: E402

templates.env.filters["px"] = fmt_px
