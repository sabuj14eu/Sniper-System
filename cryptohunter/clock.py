"""Time for a market that never closes.

Crypto trades 24/7, so there is no exchange calendar here and no "session
close". What there is:
- timeframes on a fixed UTC grid (4h · 1h · 15m · 5m), with a candle
  CLOSED only when its close time is at or before `now`;
- configurable UTC SESSION windows (reporting labels, not gates);
- TWO CLOCK WITNESSES (CLAUDE.md): the exchange's serverTime beside the
  box clock. A skew larger than the limit means every freshness number
  is suspect, and the cycle REFUSES to judge rather than guess.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
DEFAULT_SESSIONS = [
    {"name": "ASIA", "start": "00:00", "end": "08:00"},
    {"name": "LONDON", "start": "08:00", "end": "13:00"},
    {"name": "NEW_YORK", "start": "13:00", "end": "21:00"},
    {"name": "LATE", "start": "21:00", "end": "24:00"},
]


def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def tf_minutes(tf: str) -> int:
    try:
        return TF_MINUTES[tf]
    except KeyError:
        raise ValueError(f"unknown timeframe {tf}")


def floor_to_tf(ts: datetime, tf: str) -> datetime:
    """The open time of the candle containing `ts` on the UTC grid."""
    t = aware(ts).astimezone(timezone.utc)
    m = tf_minutes(tf)
    epoch_min = int(t.timestamp() // 60)
    return datetime.fromtimestamp((epoch_min - epoch_min % m) * 60, tz=timezone.utc)


def candle_close(open_time: datetime, tf: str) -> datetime:
    return aware(open_time) + timedelta(minutes=tf_minutes(tf))


def is_closed(open_time: datetime, tf: str, now: datetime) -> bool:
    return candle_close(open_time, tf) <= aware(now)


def last_closed_open(now: datetime, tf: str) -> datetime:
    """Open time of the newest candle that is CLOSED at `now`."""
    cur = floor_to_tf(now, tf)          # the forming candle
    return cur - timedelta(minutes=tf_minutes(tf))


def on_grid(open_time: datetime, tf: str) -> bool:
    return floor_to_tf(open_time, tf) == aware(open_time).astimezone(timezone.utc)


def utc_day(now: datetime) -> date:
    return aware(now).astimezone(timezone.utc).date()


def _hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def session_of(now: datetime, sessions: list[dict] | None = None) -> dict:
    """The configured UTC window `now` falls in — a label for reports, never a gate."""
    sessions = sessions or DEFAULT_SESSIONS
    t = aware(now).astimezone(timezone.utc)
    mins = t.hour * 60 + t.minute
    for s in sessions:
        a, b = _hm(s["start"]), _hm(s["end"])
        if a <= mins < b:
            return {"name": s["name"], "start": s["start"], "end": s["end"], "utc_day": t.date().isoformat()}
    return {"name": "UNSCHEDULED", "start": "", "end": "", "utc_day": t.date().isoformat()}


def in_trading_window(now: datetime, windows: list[dict] | None) -> tuple[bool, str]:
    """Configurable alert windows (UTC). Empty = always. A setup outside a window is recorded, never alerted."""
    if not windows:
        return True, "no trading window configured — always"
    t = aware(now).astimezone(timezone.utc)
    mins = t.hour * 60 + t.minute
    for w in windows:
        if _hm(w["start"]) <= mins < _hm(w["end"]):
            return True, f"inside window {w.get('name', '')} {w['start']}–{w['end']} UTC"
    return False, "outside every configured trading window (UTC)"


@dataclass(frozen=True)
class ClockWitness:
    state: str                 # OK | SKEW | UNKNOWN
    local_at: datetime
    server_time: datetime | None
    skew_s: float | None
    limit_s: float
    reason: str = ""

    def as_dict(self) -> dict:
        return {"rule": "two-clock-witnesses-v1", "state": self.state, "local_at": self.local_at.isoformat(),
                "server_time": self.server_time.isoformat() if self.server_time else None,
                "skew_s": self.skew_s, "limit_s": self.limit_s, "reason": self.reason}


def two_clock_witnesses(local_at: datetime, server_time: datetime | None, limit_s: float = 5.0) -> ClockWitness:
    """The box clock and the exchange clock must agree within `limit_s`; otherwise every age computed from
    the box clock is suspect and the run is SKIPPED — a single clock cannot tell 'late data' from 'wrong clock'."""
    local_at = aware(local_at)
    if server_time is None:
        return ClockWitness("UNKNOWN", local_at, None, None, limit_s, "exchange serverTime unavailable — one clock is not a clock")
    skew = round((aware(server_time) - local_at).total_seconds(), 3)
    if abs(skew) > limit_s:
        return ClockWitness("SKEW", local_at, aware(server_time), skew, limit_s,
                            f"box clock and exchange clock differ by {skew} s (limit {limit_s}) — ages cannot be trusted")
    return ClockWitness("OK", local_at, aware(server_time), skew, limit_s, "")
