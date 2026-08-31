"""📡 LIVE CHART BRIDGE — the only door to the bot box's candle feed (v4.21).

WHY THIS EXISTS. The bot box serves a live candle feed on plain HTTP
(`GET /candles?symbol=&tf=&n=&live=1`). The dashboard is HTTPS, so a
browser will not fetch it: the request is blocked as mixed content before
it leaves the page. The fix is a server-side proxy — browser → this
platform over HTTPS → bridge over HTTP — which also means the bridge never
has to be exposed to the public internet with a certificate.

READ-ONLY BY CONSTRUCTION, not by intention:
- This module imports NO model and NO database session. There is no code
  path from a bridge reply to a stored row, so a forming candle physically
  cannot become a statistic. `tests/test_chart_bridge.py` asserts that and
  proves the assertion catches a real bypass.
- Only `fetch_chart_candles` exists, and it always asks for `live=1`. The
  analytics path keeps reading STORED CLOSED candles from our own tables,
  exactly as before. If some future lane wants closed bars from the bridge,
  it must add a differently-named function and argue for it — it cannot
  quietly reuse this one.

REPAINT FIREWALL. The last row of a live reply is a FORMING candle: its
high, low and close still move. The bridge self-declares this
(`forming: true` on the row, `forming_last` / `closed_only` on the
payload) and we pass those flags through verbatim so the display can mark
the bar. Nothing here rounds, resamples or "cleans" the numbers.

FRESHNESS LAW. A bridge that is unreachable is DOWN, not empty; a bridge
answering with old bars is STALE, not current. Both are states with a
timestamp and a reason, never a blank chart that looks like a calm market.

SECRETS. `BB_BRIDGE_KEY` is sent as the `X-Bridge-Key` header when set and
is never logged, echoed in an error, or rendered (Iron Rule 4). Errors
returned to the page are scrubbed of the configured URL's credentials.

AUTH SCOPE (bot box decision, 2026-08-19). The bridge authenticates the
`live=1` path ONLY. A pre-deploy grep on their side found closed-bar
`/candles` is read by the trading bot itself (`bot.py fetch_atr`, live ATR
when Pine omits it), by `analyst_eye`, and by their status dashboard —
none of which carry a key, and `fetch_atr` **fails safe to None**, so
gating closed bars would have silently changed how the bot sizes and skips
trades with no error anywhere. Correct call, and the right shape of
caution. It does not affect this proxy: we always send `live=1` and always
send the key when it is configured. A 401 here therefore means exactly one
thing — our key is missing or wrong — and gets its own state rather than
being buried in a generic failure.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone

log = logging.getLogger("brotherbot.bridge")

# The bridge's own vocabulary (its spec, rev 2). Anything else is refused
# here rather than forwarded, so a typo is a 400 on our side instead of an
# unexplained empty chart.
ALLOWED_TF = ("1", "5", "15", "30", "60", "240", "1440")
TF_MINUTES = {"1": 1, "5": 5, "15": 15, "30": 30, "60": 60, "240": 240, "1440": 1440}
MAX_N = 5000
DEFAULT_N = 200
SYMBOL_RE = re.compile(r"^[A-Z0-9._-]{1,16}$")

# A chart request must not hold a worker hostage: the bridge is a small
# Flask app on a Windows box and a hung socket there must not become a
# hung page here.
TIMEOUT_S = 6.0

# How far behind "now" the newest bar may sit before the feed is STALE.
# Generous enough for a quiet minute on a thin instrument, tight enough
# that a dead feed is named within one refresh.
STALE_TF_MULTIPLE = 3
STALE_FLOOR_S = 180


class BridgeError(RuntimeError):
    """Bad input from OUR side (unknown timeframe, malformed symbol). A
    dead bridge is not this — that is a STATE, reported as data."""


def _scrub(text: str, key: str = "") -> str:
    """Never let the key reach a page or a log line, whatever library put
    it into an exception string."""
    out = str(text)
    if key:
        out = out.replace(key, "***")
    return out[:300]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row_time(row) -> object:
    """A bar's timestamp under either name. The bridge sends `time`
    (epoch seconds); the written spec said `ts`. Accept both rather than
    betting on one."""
    if not isinstance(row, dict):
        return None
    return row.get("ts", row.get("time"))


def _as_utc(value) -> datetime | None:
    """The bridge normalizes times to UTC and may send epoch seconds or an
    ISO string. Anything else is treated as absent — an unparseable
    timestamp must not silently become 'now'."""
    if value in (None, "", 0):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    try:
        txt = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(txt)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# v4.98 — BROKER ALIASES, measured by the bot session: the bridge serves
# USTEC and answers 400 for "US100" forever, because US100 is a DISPLAY
# name only. The brain already resolves this caller-side; so do we. The
# platform keeps its canonical name everywhere (storage, pages, stats)
# and translates ONLY on the outbound request — one direction, one
# place, so a broker's vocabulary can never leak into the evidence.
BROKER_TICKER = {
    "US100": "USTEC",
}


def broker_ticker(symbol: str) -> str:
    return BROKER_TICKER.get((symbol or "").strip().upper(),
                             (symbol or "").strip().upper())


def validate(symbol: str, tf: str, n: int) -> tuple[str, str, int]:
    sym = (symbol or "").strip().upper()
    if not SYMBOL_RE.match(sym):
        raise BridgeError(f"bad symbol {symbol!r}")
    tf = str(tf or "").strip()
    if tf not in ALLOWED_TF:
        raise BridgeError(f"timeframe {tf!r} is not one of {', '.join(ALLOWED_TF)}")
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise BridgeError(f"bad bar count {n!r}") from None
    return sym, tf, max(1, min(MAX_N, n))


def fetch_chart_candles(symbol: str, tf: str = "1", n: int = DEFAULT_N,
                        *, url: str = "", key: str = "") -> dict:
    """Fetch bars for the CHART, forming bar included (`live=1`).

    Credentials are INJECTED, never read here: this module has no config
    and no database, so it cannot be the place a secret leaks from and
    cannot be the place a candle gets stored. `services/bridge_config.py`
    resolves provisioned-then-env and the chart router passes the result.

    Display only. The reply is never stored, never aggregated and never
    read by a statistic — see the module docstring and the guard tests.

    Returns a state dict; it does not raise for a dead bridge, because
    "the feed is down" is information the page must show, not an error
    that blanks it. It DOES raise BridgeError for our own bad input.
    """
    import httpx

    sym, tf, n = validate(symbol, tf, n)
    url = (url or "").strip().rstrip("/")
    key = (key or "").strip()
    base = {"symbol": sym, "tf": tf, "requested": n, "fetched_at": _now(),
            "candles": [], "forming_last": False, "closed_only": True,
            "bid": None, "ask": None, "spread": None,
            "last_ts": None, "age_s": None, "error": "",
            "source": "bot box bridge · live=1 · display only"}
    if not url:
        return {**base, "state": "NOT_CONFIGURED",
                "error": "no chart feed address configured — the bot box has "
                         "not provisioned one and BB_BRIDGE_URL is empty"}

    headers = {"X-Bridge-Key": key} if key else {}
    t0 = time.time()
    try:
        resp = httpx.get(f"{url}/candles", headers=headers,
                         params={"symbol": broker_ticker(sym), "tf": tf,
                                 "n": n, "live": 1},
                         timeout=TIMEOUT_S)
        resp.raise_for_status()
        body = resp.json()
    except Exception as exc:                      # noqa: BLE001 - state, not crash
        ms = int((time.time() - t0) * 1000)
        code = getattr(getattr(exc, "response", None), "status_code", None)
        if code in (401, 403):
            # The bot box authenticates `live=1` ONLY (their deliberate
            # scope decision — closed bars are read by the trading bot's
            # own ATR fetch, which fails safe to None, so gating those
            # would have changed sizing silently). So a 401 here means one
            # thing and it is worth naming: our key is missing or wrong.
            # The key itself is never shown, logged, or hinted at.
            log.warning("chart bridge rejected our key for %s %s (HTTP %s)",
                        sym, tf, code)
            return {**base, "state": "UNAUTHORIZED", "took_ms": ms,
                    "error": f"the bridge rejected our key (HTTP {code}) — "
                             f"the key is "
                             f"{'not set' if not key else 'set but not accepted'}. "
                             f"Closed bars are unaffected; only the forming-bar "
                             f"feed is authenticated."}
        log.warning("chart bridge unreachable for %s %s: %s", sym, tf,
                    _scrub(exc, key))
        return {**base, "state": "DOWN", "took_ms": ms,
                "error": f"{type(exc).__name__}: {_scrub(exc, key)}"}

    if not isinstance(body, dict):
        return {**base, "state": "DOWN",
                "error": f"bridge returned {type(body).__name__}, expected an object"}

    # v4.32: the bridge names its array "rows" and its timestamps "time".
    # The first build read "candles"/"ts" — the names from the written
    # spec, not from the wire — so 180 perfectly good bars were discarded
    # every call and the page reported EMPTY. Read BOTH, and if neither
    # is present say which keys actually arrived, so the next rename is a
    # named fault instead of an empty chart.
    rows = body.get("candles")
    if not isinstance(rows, list):
        rows = body.get("rows")
    if not isinstance(rows, list):
        return {**base, "state": "DOWN",
                "error": "bridge reply has no candle array — expected "
                         f"'candles' or 'rows', got keys: "
                         f"{sorted(body.keys())[:12]}"}
    last_ts = _as_utc(_row_time(rows[-1]) if rows else None)
    age = int((_now() - last_ts).total_seconds()) if last_ts else None
    limit = max(STALE_FLOOR_S, TF_MINUTES[tf] * 60 * STALE_TF_MULTIPLE)

    if not rows:
        state = "EMPTY"
    elif age is None:
        # Bars with no usable timestamp cannot be aged. UNKNOWN stays
        # UNKNOWN (Freshness Law) — it is not quietly called fresh.
        state = "UNDATED"
    elif age > limit:
        state = "STALE"
    else:
        state = "LIVE"

    return {**base,
            "state": state,
            "candles": rows,
            # Verbatim from the bridge: it declares its own repainting.
            "forming_last": bool(body.get("forming_last", False)),
            "closed_only": bool(body.get("closed_only", True)),
            "bid": body.get("bid"), "ask": body.get("ask"),
            "spread": body.get("spread"),
            "last_ts": last_ts, "age_s": age, "stale_after_s": limit,
            "took_ms": int((time.time() - t0) * 1000),
            "error": "" if state in ("LIVE", "UNDATED") else
                     {"EMPTY": "bridge answered with no bars for this symbol/timeframe",
                      "STALE": f"newest bar is {age}s old (stale after {limit}s)"}[state]}
