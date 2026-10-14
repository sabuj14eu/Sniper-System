"""📚 MACRO SOURCES (macro-sources-v1, v5.136) — where an ACTUAL comes from.

THE ROOT CAUSE OF "0 RELEASED OF 29" (OPEN_ITEMS 2026-10-13). The only
calendar the platform receives is ForexFactory's `ff_calendar_thisweek.json`,
posted hourly by the brain. That file carries `title, country, date, impact,
forecast, previous` — and NO `actual`. The platform's v2.9 belief that "the
actual arrives via the hourly re-post after release" was never true of
this feed: in 45 days and 219 USD rows not one actual arrived, and the
brain's `build_events` maps an `actual` key the feed never sends. The
scorecard could count NO_FIGURE forever; nothing upstream could fill it.
Measured, not assumed: `feed_carries_actuals(db)` below counts stored rows
with an actual and says CARRIES NONE when the count is zero over the whole
store, so the page can name the fault as the source's, not the parser's.

TWO WAYS AN ACTUAL CAN BE RECOVERED, BOTH LABELLED:
1. **FRED** (Federal Reserve Economic Data, St. Louis Fed): the official
   series behind the release — PAYEMS for payrolls, UNRATE, CPIAUCSL,
   PCEPILFE, HOUST … — fetched as CSV from `fredgraph.csv?id=…` (public,
   no key). Each observation is stored with its period, the value, when it
   was first seen and when it was last confirmed; a later fetch that shows
   a DIFFERENT value for the same period appends a new row (REVISED), the
   earlier one is never edited. Provenance on every number: `FRED:<id>`.
   What FRED does not carry (ISM, NAHB, Conference Board, NAR pending
   sales: proprietary) is SOURCE_UNAVAILABLE by name, never guessed.
2. **The next release's `previous`** (built in `macro_scorecard`): the
   calendar's next row for the same indicator names, in its `previous`
   field, what THIS release printed (as of that date, possibly revised).
   Lagged by one cycle, labelled as such. It is not the same row's
   `previous` — substituting that would be inventing a result — it is a
   later fact about this release.

CONSENSUS FORECASTS have no free authoritative history. The calendar's
`forecast` is stored as it arrives and kept; a release whose row never
carried one reads FORECAST_UNAVAILABLE. The surprise history therefore
accumulates from the day this shipped, and its n is printed.

THE FETCH runs in the sweeper's own thread (like `cot.maybe_pull`), at most
every PULL_EVERY_H per series, with a hard timeout; it never blocks a page.
A series that fails to fetch is SOURCE_UNAVAILABLE with the HTTP word; a
CSV that does not parse is PARSE_ERROR. Both are recorded on the receipt
row so the page can age the source (Freshness Law).

NOT FOR THE LIVE PATH. Nothing here reaches v7, v18 or an executor.
"""
from __future__ import annotations

import csv
import io
import logging
import threading
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

log = logging.getLogger("brotherbot.macro_sources")

RULE = "macro-sources-v1"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FETCH_TIMEOUT_S = 45          # v5.137: 20 s timed out on every series on the box
FETCH_RETRIES = 2             # … then once more after 3 s, once more after 9 s
PULL_EVERY_H = 6
CHUNK = 10                    # series per pull: a pull is minutes, not an hour
CIRCUIT_FAILS = 3             # consecutive timeouts on one host → stop asking it this pull
REVISION_WINDOW_D = 400       # incremental fetch re-reads this far back, so revisions are seen
RECEIPT_ENDPOINT = "/macro/sources"       # WebhookLog receipt, source "app"
HEALTH_KEY = "macro_sources:health"       # system_settings: per-series last OK / last error
BLS_API = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
TREASURY_CSV = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                "daily-treasury-rates.csv/{year}/all")

# States a figure can be in (contract §6 of the engine spec; the old
# scorecard words are kept as aliases wherever they already appear).
NOT_RELEASED = "NOT_RELEASED"
RELEASED_WITH_ACTUAL = "RELEASED_WITH_ACTUAL"
RELEASED_NO_ACTUAL = "RELEASED_NO_ACTUAL"
PARSE_ERROR = "PARSE_ERROR"
SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
REVISED = "REVISED"
STALE = "STALE"
SOURCE_LAG = "SOURCE_LAG"        # v5.143 — the series has not reached the release's period; the older print is NOT this release's actual
UNKNOWN = "UNKNOWN"
FORECAST_UNAVAILABLE = "FORECAST_UNAVAILABLE"

# ── THE SERIES REGISTRY ─────────────────────────────────────────────────
# label (as the scorecard names the indicator) → how the official series
# becomes the calendar's number. `transform`: level · diff (change vs the
# prior period, the way payrolls are quoted) · pct (% change vs the prior
# period) · pct12 (% change vs 12 periods earlier, y/y). `scale` turns FRED's
# unit into the calendar's (thousands → K or M). A title saying y/y or m/m
# overrides the default transform (see `transform_for`). `freq`: M · W · Q
# · D — the release cadence the staleness clock uses. `fred` None means
# the series is proprietary: the actual is SOURCE_UNAVAILABLE by name.
SERIES: dict[str, dict] = {
    # labour
    "Non-Farm Payrolls":        {"fred": "PAYEMS", "transform": "diff", "scale": 1.0, "unit": "K", "freq": "M", "bls": "CES0000000001", "pub_days": 10},
    "Unemployment Rate":        {"fred": "UNRATE", "transform": "level", "scale": 1.0, "unit": "%", "freq": "M", "bls": "LNS14000000", "pub_days": 10},
    "Avg Hourly Earnings MoM":  {"fred": "CES0500000003", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "bls": "CES0500000003", "pub_days": 10},
    "Initial Jobless Claims":   {"fred": "ICSA", "transform": "level", "scale": 0.001, "unit": "K", "freq": "W"},
    "ADP Employment":           {"fred": "ADPMNUSNERSA", "transform": "diff", "scale": 0.001, "unit": "K", "freq": "M", "pub_days": 10},
    "ADP Weekly":               {"fred": None, "why": "ADP's weekly preliminary estimate has no official series"},
    "JOLTS Job Openings":       {"fred": "JTSJOL", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M", "pub_days": 42,
                                 "lag_days": 20},      # prints ~5 weeks after the month: a Sept 30 / Oct 7 release is AUGUST
    # inflation
    "CPI":                      {"fred": "CPIAUCSL", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "bls": "CUSR0000SA0", "pub_days": 18},
    "CPI YoY":                  {"fred": "CPIAUCNS", "transform": "pct12", "scale": 1.0, "unit": "%", "freq": "M", "bls": "CUUR0000SA0", "pub_days": 18,
                                 "revised": False},    # the NSA index is never revised: a gap is period or transform, not a revision
    "CPI Core":                 {"fred": "CPILFESL", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "bls": "CUSR0000SA0L1E", "pub_days": 18},
    "CPI Core YoY":             {"fred": "CPILFENS", "transform": "pct12", "scale": 1.0, "unit": "%", "freq": "M", "bls": "CUUR0000SA0L1E", "pub_days": 18,
                                 "revised": False},
    "PPI":                      {"fred": "PPIFIS", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 18},
    "PPI Core":                 {"fred": "PPIFES", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 18},
    "Core PCE":                 {"fred": "PCEPILFE", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 33},
    "PCE":                      {"fred": "PCEPI", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 33},
    # consumer
    "Retail Sales MoM":         {"fred": "RSAFS", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 20},
    "Core Retail Sales MoM":    {"fred": "RSFSXMV", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 20},
    "UMich Consumer Sentiment": {"fred": "UMCSENT", "transform": "level", "scale": 1.0, "unit": "", "freq": "M", "pub_days": 0,
                                 "lag_days": -31},     # the preliminary and final prints describe the RELEASE month; FRED carries the final, a month later
    "CB Consumer Confidence":   {"fred": None, "why": "Conference Board — proprietary, not on FRED"},
    # housing
    "NAHB Housing Market Index": {"fred": None, "why": "NAHB — proprietary, not on FRED"},
    "Existing Home Sales":      {"fred": "EXHOSLUSM495S", "transform": "level", "scale": 1e-6, "unit": "M", "freq": "M", "pub_days": 26},
    "Pending Home Sales":       {"fred": None, "why": "NAR pending sales — proprietary, not on FRED"},
    "New Home Sales":           {"fred": "HSN1F", "transform": "level", "scale": 1.0, "unit": "K", "freq": "M", "pub_days": 28},
    "Housing Starts":           {"fred": "HOUST", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M", "pub_days": 22},
    "Building Permits":         {"fred": "PERMIT", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M", "pub_days": 22},
    # activity
    "GDP":                      {"fred": "A191RL1Q225SBEA", "transform": "level", "scale": 1.0, "unit": "%", "freq": "Q", "pub_days": 32,
                                 "previous_is_prior_estimate": True},   # ForexFactory's previous = the earlier estimate of the SAME quarter; "vs previous" must read the prior QUARTER (v5.144)
    "ISM Manufacturing":        {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Manufacturing Prices": {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Services":             {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Services Employment":  {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "Trade Balance":            {"fred": "BOPGSTB", "transform": "level", "scale": 0.001, "unit": "B", "freq": "M", "pub_days": 42,
                                 "lag_days": 20},      # prints ~5 weeks after the month: an Oct 6 release is AUGUST
    "Industrial Production":    {"fred": "INDPRO", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 20},
    "Durable Goods":            {"fred": "DGORDER", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M", "pub_days": 30},
}

# Financial-conditions series the engine reads directly (no calendar row).
FINANCIAL: dict[str, dict] = {
    "US10Y":      {"fred": "DGS10", "freq": "D", "unit": "%", "what": "10-year Treasury yield", "treasury": ("daily_treasury_yield_curve", "10 yr")},
    "REAL10Y":    {"fred": "DFII10", "freq": "D", "unit": "%", "what": "10-year TIPS real yield", "treasury": ("daily_treasury_real_yield_curve", "10 yr")},
    "BREAKEVEN10": {"fred": "T10YIE", "freq": "D", "unit": "%", "what": "10-year breakeven inflation"},
    "FEDFUNDS":   {"fred": "DFF", "freq": "D", "unit": "%", "what": "effective federal funds rate"},
    "FEDTARGET":  {"fred": "DFEDTARU", "freq": "D", "unit": "%", "what": "fed funds target, upper bound"},
    "NFCI":       {"fred": "NFCI", "freq": "W", "unit": "idx", "what": "Chicago Fed National Financial Conditions Index (0 = average; above = tighter)"},
    "WTI":        {"fred": "DCOILWTICO", "freq": "D", "unit": "$", "what": "WTI crude, spot",
                   "fresh_days": 12},   # EIA posts the daily price to FRED once a week: 8 days old is its normal state, not staleness
    "USD_BROAD":  {"fred": "DTWEXBGS", "freq": "D", "unit": "idx", "what": "trade-weighted broad dollar index"},
}

HISTORY_YEARS = {"D": 3, "W": 6, "M": 15, "Q": 25}


def all_fred_ids() -> list[tuple[str, str, str]]:
    """(fred id, freq, label) for every series with a source."""
    out, seen = [], set()
    for label, spec in SERIES.items():
        if spec.get("fred") and spec["fred"] not in seen:
            seen.add(spec["fred"])
            out.append((spec["fred"], spec.get("freq", "M"), label))
    for key, spec in FINANCIAL.items():
        if spec["fred"] not in seen:
            seen.add(spec["fred"])
            out.append((spec["fred"], spec.get("freq", "D"), key))
    return out


def transform_for(title: str | None, spec: dict) -> str:
    """The calendar title overrides the default: 'y/y' means twelve periods,
    'm/m' and 'q/q' one. A title that says neither keeps the registry's."""
    t = (title or "").lower()
    base = spec.get("transform", "level")
    if "y/y" in t or "yoy" in t:
        return "pct12" if base in ("pct", "pct12", "level") and spec.get("unit") == "%" else base
    if "m/m" in t or "q/q" in t or "mom" in t:
        return "pct" if base == "pct12" else base
    return base


# ── FETCH ────────────────────────────────────────────────────────────────

def request_headers(url: str) -> dict:
    """v5.138 — FRED's edge STALLS a request carrying a custom user agent:
    measured inside the app container on 2026-10-14 — `signalmesh-macro/1.0`
    (5.136) and `Mozilla/5.0 (compatible; signalmesh-macro/1.1)` (5.137)
    both ReadTimeout at 45 s, while urllib's default, `curl/8.5.0` and
    httpx's own default answer in 0.1–0.2 s. So FRED gets NO custom header
    (the stock client identity); the other hosts keep the browser-shaped
    agent that answered for them."""
    if "fred.stlouisfed.org" in url:
        return {}
    return {"user-agent": "Mozilla/5.0 (compatible; signalmesh-macro/1.1)",
            "accept": "text/csv,application/json;q=0.9,*/*;q=0.8"}


def _http_get(url: str, params: dict) -> tuple[int, str]:
    """One GET; (status, text). Injectable for tests."""
    import httpx

    r = httpx.get(url, params=params, timeout=FETCH_TIMEOUT_S, follow_redirects=True,
                  headers=request_headers(url))
    return r.status_code, r.text


def _get_with_retry(get, url: str, params: dict, sleep=None) -> tuple[int, str, str]:
    """(status, text, error). Retries FETCH_RETRIES times with 3 s / 9 s
    backoff on a transport error or a 5xx/429; never on a 4xx."""
    import time as _time

    sleep = sleep or _time.sleep
    err = ""
    for attempt in range(FETCH_RETRIES + 1):
        try:
            status, text = get(url, params)
        except Exception as exc:                   # noqa: BLE001 — a state, never a crash
            status, text, err = 0, "", f"{type(exc).__name__}: {str(exc)[:100]}"
        else:
            if status == 200:
                return status, text, ""
            err = f"HTTP {status}"
            if 400 <= status < 500 and status != 429:
                return status, text, err
        if attempt < FETCH_RETRIES:
            sleep(3 * (3 ** attempt))
    return status, text, err + (f" after {FETCH_RETRIES + 1} attempts" if err else "")


def parse_fred_csv(text: str) -> tuple[list[tuple[date, float]], str]:
    """`observation_date,SERIES` (or the older `DATE,SERIES`) → [(date, value)].
    '.' is FRED's missing marker and is skipped. Returns (rows, error)."""
    try:
        reader = csv.reader(io.StringIO(text))
        header = next(reader, None)
        if not header or len(header) < 2 or header[0].strip().lower() not in ("observation_date", "date"):
            return [], f"unexpected header {header!r}"
        out = []
        for row in reader:
            if len(row) < 2:
                continue
            d, v = row[0].strip(), row[1].strip()
            if v in ("", "."):
                continue
            try:
                out.append((date.fromisoformat(d), float(v)))
            except ValueError:
                return [], f"unparseable row {row!r}"
        return out, ""
    except Exception as exc:                       # noqa: BLE001 — a state, never a crash
        return [], f"{type(exc).__name__}: {str(exc)[:120]}"


def fetch_series(fred_id: str, get=None, since: date | None = None, sleep=None
                 ) -> tuple[list[tuple[date, float]], str, str]:
    """(rows, state, note). state ∈ OK · SOURCE_UNAVAILABLE · PARSE_ERROR.
    `since` asks FRED for observations from that date (`cosd`) — the
    incremental read: a series already stored is re-read only over its
    revision window, never its whole history."""
    get = get or _http_get
    params = {"id": fred_id}
    if since is not None:
        params["cosd"] = since.isoformat()
    status, text, err = _get_with_retry(get, FRED_CSV, params, sleep=sleep)
    if err:
        return [], SOURCE_UNAVAILABLE, err
    rows, perr = parse_fred_csv(text)
    if perr:
        return [], PARSE_ERROR, perr
    return rows, "OK", f"{len(rows)} observations" + (f" since {since}" if since else "")


# ── APPROVED FALLBACKS ──────────────────────────────────────────────────
# BLS public API v1 (no key, 25 queries a day, the last three years): the
# publisher itself for CPI, payrolls, unemployment and earnings. Treasury's
# own daily yield-curve CSV for the nominal and REAL 10-year. Each is used
# only when FRED did not answer, is stored under the SAME series id with
# source=BLS / TREASURY, and is said on the row.
_BLS_MONTH = {f"M{m:02d}": m for m in range(1, 13)}


def parse_bls_json(text: str) -> tuple[list[tuple[date, float]], str]:
    import json as _json

    try:
        doc = _json.loads(text)
        if doc.get("status") != "REQUEST_SUCCEEDED":
            return [], f"BLS status {doc.get('status')}: {'; '.join(doc.get('message') or [])[:120]}"
        out = []
        for series in doc.get("Results", {}).get("series", []):
            for item in series.get("data", []):
                m = _BLS_MONTH.get(item.get("period", ""))
                if m is None:
                    continue                       # annual averages (M13) and quarters are not months
                try:
                    v = float(item["value"])
                except (TypeError, ValueError):
                    continue                       # BLS prints "-" for a month not yet available
                out.append((date(int(item["year"]), m, 1), v))
        return sorted(set(out)), ""
    except Exception as exc:                       # noqa: BLE001
        return [], f"{type(exc).__name__}: {str(exc)[:120]}"


def fetch_bls(bls_id: str, get=None, sleep=None) -> tuple[list[tuple[date, float]], str, str]:
    get = get or _http_get
    status, text, err = _get_with_retry(get, BLS_API + bls_id, {}, sleep=sleep)
    if err:
        return [], SOURCE_UNAVAILABLE, f"BLS {err}"
    rows, perr = parse_bls_json(text)
    if perr:
        return [], PARSE_ERROR, f"BLS {perr}"
    return rows, "OK", f"BLS {len(rows)} observations"


def parse_treasury_csv(text: str, column: str) -> tuple[list[tuple[date, float]], str]:
    """Treasury's daily-rates CSV: `Date,1 Mo,…,10 Yr,…` (nominal) or
    `Date,5 YR,7 YR,10 YR,…` (real). Column matched case-insensitively."""
    try:
        reader = csv.reader(io.StringIO(text))
        header = next(reader, None)
        if not header or header[0].strip().lower() != "date":
            return [], f"unexpected header {header!r}"
        cols = [h.strip().lower() for h in header]
        if column.lower() not in cols:
            return [], f"column {column!r} not in {header[:6]}…"
        idx = cols.index(column.lower())
        out = []
        for row in reader:
            if len(row) <= idx or not row[idx].strip():
                continue
            try:
                d = datetime.strptime(row[0].strip(), "%m/%d/%Y").date()
                out.append((d, float(row[idx])))
            except ValueError:
                return [], f"unparseable row {row[:2]!r}"
        return sorted(out), ""
    except Exception as exc:                       # noqa: BLE001
        return [], f"{type(exc).__name__}: {str(exc)[:120]}"


def fetch_treasury(kind: str, column: str, year: int, get=None, sleep=None
                   ) -> tuple[list[tuple[date, float]], str, str]:
    get = get or _http_get
    url = TREASURY_CSV.format(year=year)
    status, text, err = _get_with_retry(get, url, {"type": kind, "field_tdr_date_value": str(year),
                                                   "page": "", "_format": "csv"}, sleep=sleep)
    if err:
        return [], SOURCE_UNAVAILABLE, f"Treasury {err}"
    rows, perr = parse_treasury_csv(text, column)
    if perr:
        return [], PARSE_ERROR, f"Treasury {perr}"
    return rows, "OK", f"Treasury {len(rows)} observations ({year})"


# ── STORE (append-only; a changed value is a new row) ───────────────────

def store_series(db: Session, fred_id: str, rows: list[tuple[date, float]],
                 now: datetime | None = None, keep_years: int = 15, source: str = "FRED") -> dict:
    """Insert observations the store lacks; append a REVISED row where the
    value for a period changed; confirm (touch `last_seen_at`) the rest.
    Never edits a value in place."""
    from app.models.trading import MacroObservation

    now = now or datetime.now(timezone.utc)
    since = now.date() - timedelta(days=365 * keep_years)
    rows = [(d, v) for d, v in rows if d >= since]
    have = (db.query(MacroObservation)
            .filter(MacroObservation.series == fred_id, MacroObservation.period >= since)
            .order_by(MacroObservation.period.asc(), MacroObservation.first_seen_at.asc()).all())
    newest: dict[date, MacroObservation] = {}
    for o in have:
        newest[o.period] = o                      # ascending first_seen: the last wins
    new = revised = confirmed = 0
    for d, v in rows:
        cur = newest.get(d)
        if cur is None:
            db.add(MacroObservation(series=fred_id, period=d, value=v, source=source,
                                    first_seen_at=now, last_seen_at=now, revision_of=None))
            new += 1
        elif abs(cur.value - v) > 1e-9:
            db.add(MacroObservation(series=fred_id, period=d, value=v, source=source,
                                    first_seen_at=now, last_seen_at=now, revision_of=cur.id))
            revised += 1
        else:
            cur.last_seen_at = now
            confirmed += 1
    return {"series": fred_id, "new": new, "revised": revised, "confirmed": confirmed}


def newest_period(db: Session, series: str) -> date | None:
    from sqlalchemy import func

    from app.models.trading import MacroObservation

    return db.query(func.max(MacroObservation.period)).filter(MacroObservation.series == series).scalar()


def _health_read(db: Session) -> dict:
    from app.models.platform import SystemSetting

    row = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
    if row and row.value:
        try:
            import json as _json

            return _json.loads(row.value)
        except ValueError:
            return {}
    return {}


def _health_write(db: Session, health: dict) -> None:
    import json as _json

    from app.models.platform import SystemSetting

    row = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
    if row is None:
        row = SystemSetting(key=HEALTH_KEY)
        db.add(row)
    row.value = _json.dumps(health)[:60000]


def _fallback_for(fred_id: str) -> tuple[str, dict] | None:
    for spec in SERIES.values():
        if spec.get("fred") == fred_id and spec.get("bls"):
            return "BLS", {"bls": spec["bls"]}
    for spec in FINANCIAL.values():
        if spec.get("fred") == fred_id and spec.get("treasury"):
            return "TREASURY", {"kind": spec["treasury"][0], "column": spec["treasury"][1]}
    return None


def pull_all(db: Session, now: datetime | None = None, get=None,
             only: list[str] | None = None, sleep=None, chunk: int | None = None) -> dict:
    """Fetch and store the registered series — the least-recently-OK ones
    first, at most `chunk` per pull — and write one receipt naming each
    series' state. Incremental: a series with stored history is re-read
    from REVISION_WINDOW_D before its newest period. A host that times out
    CIRCUIT_FAILS times in a row is not asked again this pull; the
    approved fallback (BLS / Treasury) is tried where one exists."""
    from app.models.platform import WebhookLog

    now = now or datetime.now(timezone.utc)
    health = _health_read(db)
    todo = [(f, fr, lb) for f, fr, lb in all_fred_ids() if not only or f in only]
    # least recently OK first, so a chunked pull rotates through everything
    todo.sort(key=lambda t: health.get(t[0], {}).get("ok_at") or "")
    if chunk is None:
        chunk = CHUNK if not only else len(todo)
    todo = todo[:chunk]
    results: dict[str, dict] = {}
    ok = 0
    fred_fail_streak = 0
    for fred_id, freq, label in todo:
        rec = {"label": label, "state": "", "note": "", "source": ""}
        rows: list = []
        since = None
        prev = newest_period(db, fred_id)
        if prev is not None:
            since = prev - timedelta(days=REVISION_WINDOW_D)
        if fred_fail_streak < CIRCUIT_FAILS:
            rows, state, note = fetch_series(fred_id, get=get, since=since, sleep=sleep)
            rec.update(state=state, note=note, source="FRED")
            fred_fail_streak = 0 if state == "OK" else fred_fail_streak + 1
        else:
            rec.update(state=SOURCE_UNAVAILABLE, source="FRED",
                       note=f"circuit open: {CIRCUIT_FAILS} FRED failures in a row this pull")
        if rec["state"] != "OK":
            fb = _fallback_for(fred_id)
            if fb is not None:
                kind, spec = fb
                if kind == "BLS":
                    rows, state, note = fetch_bls(spec["bls"], get=get, sleep=sleep)
                else:
                    rows, state, note = fetch_treasury(spec["kind"], spec["column"], now.year, get=get, sleep=sleep)
                    if state == "OK" and now.month <= 2:
                        more, st2, _ = fetch_treasury(spec["kind"], spec["column"], now.year - 1, get=get, sleep=sleep)
                        if st2 == "OK":
                            rows = sorted(set(more + rows))
                rec["note"] = f"FRED {rec['note']}; fallback {note}"
                rec["state"], rec["source"] = state, kind
        if rec["state"] == "OK":
            rec.update(store_series(db, fred_id, rows, now, keep_years=HISTORY_YEARS.get(freq, 15),
                                    source=rec["source"]))
            ok += 1
            health[fred_id] = {"ok_at": now.isoformat(), "source": rec["source"], "error": ""}
        else:
            health[fred_id] = {**health.get(fred_id, {}), "error": f"{rec['state']}: {rec['note']}"[:200],
                               "failed_at": now.isoformat()}
        results[fred_id] = rec
    _health_write(db, health)
    receipt = {"rule": RULE, "series": len(results), "ok": ok,
               "chunk": chunk, "registered": len(all_fred_ids()),
               "failed": {k: f"{v['state']}: {v['note']}"[:160] for k, v in results.items()
                          if v["state"] != "OK"},
               "fallbacks": {k: v["source"] for k, v in results.items()
                             if v["state"] == "OK" and v["source"] != "FRED"},
               "new": sum(v.get("new", 0) for v in results.values()),
               "revised": sum(v.get("revised", 0) for v in results.values())}
    db.add(WebhookLog(source="app", endpoint=RECEIPT_ENDPOINT, payload=receipt, status_code=200 if ok else 503))
    db.commit()
    log.info("macro sources pulled: %s/%s ok (%s registered), %s new, %s revised", ok, len(results),
             receipt["registered"], receipt["new"], receipt["revised"])
    return {"results": results, "receipt": receipt}


# ── SCHEDULING (the cot.maybe_pull pattern: own thread, hard cadence) ────

_lock = threading.Lock()
_state = {"last_started": None, "last_result": None, "running": False}


def _run_in_thread():
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _state["last_result"] = pull_all(db)
    except Exception:                              # noqa: BLE001
        log.exception("macro sources pull failed")
    finally:
        db.close()
        with _lock:
            _state["running"] = False


def maybe_pull(now: datetime | None = None, run: bool = True) -> str:
    from app.config import get_settings

    if not getattr(get_settings(), "macro_pull_in_app", True):
        return "disabled"
    now = now or datetime.now(timezone.utc)
    with _lock:
        if _state["running"]:
            return "running"
        last = _state["last_started"]
        # a chunked pull covers CHUNK series; until every registered series has
        # been OK once, pull again after 20 minutes rather than six hours
        res = _state.get("last_result") or {}
        rc = res.get("receipt") or {}
        every = timedelta(minutes=20) if rc and rc.get("ok", 0) < rc.get("registered", 0) else timedelta(hours=PULL_EVERY_H)
        if last is not None and now - last < every:
            return "skipped"
        _state["last_started"] = now
        _state["running"] = True
    if run:
        threading.Thread(target=_run_in_thread, name="macro-pull", daemon=True).start()
    else:
        with _lock:
            _state["running"] = False
    return "started"


# ── READ MODELS ──────────────────────────────────────────────────────────

def source_health(db: Session, now: datetime | None = None) -> dict:
    """Per registered series: when it was last OK, from which source, and
    the last error — SOURCE HEALTH, shown apart from economic conditions."""
    now = now or datetime.now(timezone.utc)
    health = _health_read(db)
    rows = []
    ok_n = 0
    for fred_id, freq, label in all_fred_ids():
        h = health.get(fred_id, {})
        ok_at = h.get("ok_at")
        age_h = None
        if ok_at:
            try:
                age_h = round((now - datetime.fromisoformat(ok_at)).total_seconds() / 3600, 1)
            except ValueError:
                age_h = None
        state = ("NEVER" if not ok_at else
                 "STALE" if age_h is not None and age_h > {"D": 48, "W": 24 * 10, "M": 24 * 45, "Q": 24 * 120}.get(freq, 24 * 45) else "OK")
        if state == "OK":
            ok_n += 1
        rows.append({"series": fred_id, "label": label, "freq": freq, "state": state, "ok_at": ok_at,
                     "age_h": age_h, "source": h.get("source", ""), "error": h.get("error", "")})
    return {"rows": rows, "ok": ok_n, "total": len(rows),
            "word": ("NEVER PULLED" if not any(r["ok_at"] for r in rows) else
                     "OK" if ok_n == len(rows) else "PARTIAL" if ok_n else "SOURCE_UNAVAILABLE")}


def last_receipt(db: Session) -> dict:
    """When the sources were last pulled and how that went — the source's
    own clock, separate from the calendar's."""
    from app.models.platform import WebhookLog

    row = (db.query(WebhookLog).filter(WebhookLog.endpoint == RECEIPT_ENDPOINT)
           .order_by(WebhookLog.id.desc()).first())
    if row is None:
        return {"state": "NEVER PULLED", "at": None, "age_h": None, "receipt": None,
                "note": "no FRED pull has run on this box yet — the sweeper pulls every "
                        f"{PULL_EVERY_H} h; `python -m scripts.macro_pull` runs one by hand"}
    at = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
    age_h = round((datetime.now(timezone.utc) - at).total_seconds() / 3600, 1)
    rc = row.payload if isinstance(row.payload, dict) else {}
    failed = rc.get("failed") or {}
    state = ("SOURCE_UNAVAILABLE" if rc.get("ok", 0) == 0 else
             "PARTIAL" if failed else "OK")
    return {"state": state, "at": at, "age_h": age_h, "receipt": rc,
            "note": (f"last pull {age_h} h ago: {rc.get('ok', 0)}/{rc.get('series', 0)} series OK"
                     + (f" (chunk of {rc.get('registered')})" if rc.get("registered") else "")
                     + (f"; fallbacks: {', '.join(f'{k}←{v}' for k, v in list((rc.get('fallbacks') or {}).items())[:4])}"
                        if rc.get("fallbacks") else "")
                     + (f"; failed: {', '.join(f'{k} ({v})' for k, v in list(failed.items())[:4])}" if failed else ""))}


def series_history(db: Session, fred_id: str, limit: int = 400) -> list:
    """Newest value per period (revisions resolved to the latest seen),
    oldest first — the vintage the engine reads today."""
    from app.models.trading import MacroObservation

    rows = (db.query(MacroObservation).filter(MacroObservation.series == fred_id)
            .order_by(MacroObservation.period.desc(), MacroObservation.first_seen_at.desc())
            .limit(limit * 3).all())
    seen: dict[date, MacroObservation] = {}
    for o in rows:                                 # newest first_seen wins per period
        seen.setdefault(o.period, o)
    out = sorted(seen.values(), key=lambda o: o.period)
    return out[-limit:]


# v5.151 — POINT-IN-TIME. Publication lag the platform assumes for a period
# whose release the calendar does not name: conservative (later, never
# earlier), so a backtest cannot see a figure before it could have existed.
# Every US monthly release for month P is public within ~5 weeks of P's end
# (ISM on day 1, PCE on day ~30; Trade Balance and JOLTS a week later —
# their registry `lag_days` is added). Quarterly advance GDP ~4 weeks, the
# final ~13 weeks: 100 days keeps the latest estimate honest.
PUB_LAG_DAYS = {"D": 1, "W": 6, "M": 31, "Q": 100}


def release_times(db: Session, label: str) -> dict[date, datetime]:
    """period → the calendar's release time for that period, for one label
    (the same title→label→reference-period mapping the audit uses)."""
    from app.models.trading import EconomicEvent
    from app.services.macro_engine import ref_for
    from app.services.macro_scorecard import CATEGORIES, _match

    spec = SERIES.get(label) or {}
    out: dict[date, datetime] = {}
    if not spec.get("fred"):
        return out
    for e in (db.query(EconomicEvent).filter(EconomicEvent.currency == "USD")
              .order_by(EconomicEvent.event_time.asc()).limit(2000).all()):
        for _cat, patterns in CATEGORIES:
            hit = _match(e.title, patterns)
            if hit and hit[0] == label:
                ref = ref_for(spec, e.event_time.date())
                key = ref.replace(day=1) if spec.get("freq") in ("M", "Q") else ref
                if spec.get("freq") == "Q":
                    key = key.replace(month=((key.month - 1) // 3) * 3 + 1)
                out.setdefault(key, e.event_time)       # the FIRST release of that period wins
                break
    return out


def _period_key(freq: str, period: date) -> date:
    if freq == "Q":
        return period.replace(day=1, month=((period.month - 1) // 3) * 3 + 1)
    if freq == "M":
        return period.replace(day=1)
    return period


def series_as_of(db: Session, fred_id: str, as_of: datetime, limit: int = 400,
                 label: str | None = None, known_releases: dict | None = None) -> tuple[list, dict]:
    """The vintage KNOWN at `as_of`, oldest first, with a note saying how.

    Per period: the newest vintage first seen at or before `as_of`. When
    every vintage was first seen later (the platform's first pull was
    2026-10-13, so every earlier period's first vintage carries that
    stamp), the EARLIEST vintage is usable from the period's official
    release time — the calendar's, else period end plus a conservative
    lag — because the figure existed publicly from then, even though the
    platform had not fetched it. That vintage may already carry revisions
    published before the first pull: said in the note, never hidden.
    A period that lies after `as_of` is an incorrect timestamp and is
    never returned. Revisions first seen after `as_of` are invisible."""
    from app.models.trading import MacroObservation

    as_of = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
    spec = SERIES.get(label or "") or next((sp for sp in SERIES.values() if sp.get("fred") == fred_id), {})
    freq = spec.get("freq", "M")
    rel = release_times(db, label) if label else {}
    if known_releases:
        rel = {**rel, **known_releases}        # the row the engine is evaluating names its own release
    rows = (db.query(MacroObservation).filter(MacroObservation.series == fred_id)
            .order_by(MacroObservation.period.desc(), MacroObservation.first_seen_at.asc())
            .limit(limit * 4).all())
    by: dict[date, list] = {}
    for o in rows:
        by.setdefault(o.period, []).append(o)
    chosen, note = [], {"known_at_time": 0, "release_timed": 0, "hidden_revisions": 0, "future_periods": 0}
    for period, vints in by.items():
        if period > as_of.date():
            note["future_periods"] += 1
            continue
        vints.sort(key=lambda o: aware_dt(o.first_seen_at))
        seen = [o for o in vints if aware_dt(o.first_seen_at) <= as_of]
        if seen:
            chosen.append(seen[-1])
            note["known_at_time"] += 1
            note["hidden_revisions"] += len(vints) - len(seen)
            continue
        key = _period_key(freq, period)
        released = rel.get(key)
        if released is None:
            end = (period.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1) if freq in ("M", "Q") else period
            if freq == "Q":
                end = (key + timedelta(days=93)).replace(day=1) - timedelta(days=1)
            if spec.get("pub_days") is not None:
                lag = int(spec["pub_days"])            # the series' own publication lag (registry)
            else:
                extra = max(int(spec.get("lag_days", 0) or 0), 0)
                lag = PUB_LAG_DAYS.get(freq, 31) + (extra + 7 if extra else 0)
            released = datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc) + timedelta(days=lag)
        if aware_dt(released) <= as_of:
            chosen.append(vints[0])
            note["release_timed"] += 1
    chosen.sort(key=lambda o: o.period)
    note["basis"] = ("vintages first seen by the platform at or before the decision time; earlier periods by "
                     "their release time (first stored vintage, which may already include revisions published "
                     "before the platform's first pull)")
    return chosen[-limit:], note


def aware_dt(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def revisions(db: Session, fred_id: str, period: date) -> list:
    """Every value ever stored for one period, oldest first — the revision
    history, as it was seen here (first-seen vintages, not ALFRED's)."""
    from app.models.trading import MacroObservation

    return (db.query(MacroObservation)
            .filter(MacroObservation.series == fred_id, MacroObservation.period == period)
            .order_by(MacroObservation.first_seen_at.asc()).all())


def feed_carries_actuals(db: Session) -> dict:
    """Does the calendar feed EVER carry an actual? Counted over the whole
    store, so the page can say CARRIES NONE instead of blaming a parser."""
    from sqlalchemy import func

    from app.models.trading import EconomicEvent

    total = db.query(func.count(EconomicEvent.id)).filter(EconomicEvent.currency == "USD").scalar() or 0
    with_actual = (db.query(func.count(EconomicEvent.id))
                   .filter(EconomicEvent.currency == "USD", EconomicEvent.actual.isnot(None),
                           EconomicEvent.actual != "").scalar() or 0)
    if total == 0:
        return {"state": UNKNOWN, "total": 0, "with_actual": 0,
                "note": "no USD calendar rows stored"}
    if with_actual == 0:
        return {"state": "CARRIES NONE", "total": total, "with_actual": 0,
                "note": (f"{total} USD rows stored and not one carries an actual: the "
                         "ForexFactory this-week JSON has no actual field. Actuals come "
                         "from FRED and from the next release's 'previous', both labelled")}
    return {"state": "CARRIES SOME", "total": total, "with_actual": with_actual,
            "note": f"{with_actual} of {total} USD rows carry an actual from the feed"}


# ── FIVE STATUSES, KEPT APART (v5.141, Shyam's P0) ──────────────────────
# "31/31 OK" said the source answered; it said nothing about whether the
# stored observation is economically current. These are five questions:
#   SOURCE HEALTH        can the source be reached (an OK inside two cadences)
#   RETRIEVAL HEALTH     did the latest request for this series succeed
#   OBSERVATION FRESHNESS how old is the newest stored period, against the
#                        series' own publication cycle (FRESH_DAYS)
#   RELEASE FRESHNESS    has the calendar already shown a newer release of
#                        this indicator than the period we hold
#   DATA VALIDITY        does the series agree with the calendar's originally
#                        published figure in the calendar's unit (the
#                        alignment audit: AGREES / REVISION / NOT COMPARABLE /
#                        UNIT MISMATCH / UNRESOLVED)
FRESH_DAYS = {"D": 7, "W": 21, "M": 75, "Q": 215}   # one cycle plus the publication lag
ALIGNMENT_KEY = "macro_engine:alignment"
REVISION_TOL = {"%": 0.35, "K": 60.0, "M": 0.12, "B": 8.0, "": 3.0}   # the usual revision range, per unit
VALID_CAUSES = ("AGREES", "REVISION", "NOT COMPARABLE (PRIOR ESTIMATE)", "NOT COMPARABLE (SOURCE LAG)", "NOT AUDITED")
INVALID_CAUSES = ("UNIT MISMATCH", "SIGN MISMATCH", "UNRESOLVED")


def _alignment_read(db: Session) -> dict:
    import json as _json

    from app.models.platform import SystemSetting

    row = db.query(SystemSetting).filter_by(key=ALIGNMENT_KEY).first()
    if row and row.value:
        try:
            return _json.loads(row.value)
        except ValueError:
            return {}
    return {}


def _same_period(freq: str, stamp: date, ref: date) -> bool:
    """Does the series stamp fall inside the reference period (the month,
    quarter or week the newest release was FOR)?"""
    if freq == "M":
        return (stamp.year, stamp.month) == (ref.year, ref.month)
    if freq == "Q":
        return stamp.year == ref.year and (stamp.month - 1) // 3 == (ref.month - 1) // 3
    return 0 <= (ref - stamp).days <= 7 or 0 <= (stamp - ref).days <= 7


same_period = _same_period


def alignment_audit(db: Session, now: datetime | None = None, store: bool = True) -> dict:
    """Per indicator with a calendar twin: the calendar's originally published
    `previous` (kept as published) beside the official series' value for the
    EXACT prior period, in the calendar's unit, with the CAUSE of any
    difference named by rule — never "revision" by default."""
    from app.models.trading import EconomicEvent
    from app.services.macro_engine import derived_series, prior_period, ref_for
    from app.services.macro_scorecard import CATEGORIES, _match, parse_number

    now = now or datetime.now(timezone.utc)
    rows = (db.query(EconomicEvent).filter(EconomicEvent.currency == "USD", EconomicEvent.event_time <= now)
            .order_by(EconomicEvent.event_time.desc()).limit(500).all())
    out: dict[str, dict] = {}
    for e in rows:
        label = None
        for _cat, patterns in CATEGORIES:
            hit = _match(e.title, patterns)
            if hit:
                label = hit[0]
                break
        if not label or label in out:
            continue
        spec = SERIES.get(label) or {}
        rec = {"label": label, "title": e.title, "release_at": e.event_time.isoformat(),
               "calendar_previous": e.previous, "series_value": None, "series_period": None,
               "unit": spec.get("unit", ""), "cause": "NOT AUDITED", "valid": True, "evidence": ""}
        if not spec.get("fred"):
            rec["cause"], rec["evidence"] = "NOT AUDITED", spec.get("why", "no official series")
            out[label] = rec
            continue
        if e.previous in (None, ""):
            rec["evidence"] = "the calendar row carries no previous"
            out[label] = rec
            continue
        if label == "GDP":
            rec["cause"], rec["evidence"] = "NOT COMPARABLE (PRIOR ESTIMATE)", \
                "ForexFactory's previous for GDP is the prior estimate of the same quarter; no vintage holds it"
            out[label] = rec
            continue
        hist = series_history(db, spec["fred"], limit=60)
        series = derived_series([(o.period, o.value) for o in hist], transform_for(e.title, spec), spec.get("scale", 1.0),
                                spec.get("freq", "M"))
        ref = ref_for(spec, e.event_time.date())
        usable = [(d, v) for d, v in series if d <= ref]
        cal_prev = parse_number(e.previous)
        if not usable or cal_prev is None:
            rec["cause"], rec["evidence"] = "NOT COMPARABLE (SOURCE LAG)", f"no period ≤ {ref} stored"
            rec["valid"] = True
            out[label] = rec
            continue
        newest = usable[-1][0]
        if not _same_period(spec.get("freq", "M"), newest, ref):
            # the series has not reached the period this release was FOR: its
            # newest value is the one the calendar calls "previous" or older,
            # so the two figures describe different periods and compare nothing
            rec["cause"] = "NOT COMPARABLE (SOURCE LAG)"
            rec["evidence"] = f"series newest {newest} is before the reference period {ref}: the source lags the calendar"
            out[label] = rec
            continue
        want = prior_period(spec.get("freq", "M"), newest)
        hit = [(d, v) for d, v in usable if d == want]
        if not hit:
            rec["cause"] = "NOT COMPARABLE (SOURCE LAG)"
            rec["evidence"] = f"series lacks {want} (newest {newest}): the prior period is not stored"
            out[label] = rec
            continue
        d, v = hit[0]
        rec["series_value"], rec["series_period"] = round(v, 4), d.isoformat()
        diff = v - cal_prev
        tol = max(abs(cal_prev) * 0.02, 0.05)
        unit = spec.get("unit", "")
        if abs(diff) <= tol:
            rec["cause"], rec["evidence"] = "AGREES", f"|{v:.4g} − {cal_prev:g}| ≤ {tol:.3g}"
        elif spec.get("revised", True) is False:
            # v5.142 — a series that is never revised cannot differ by revision:
            # the gap is a period or a transform fault, and it is excluded until named
            rec["cause"], rec["valid"] = "UNRESOLVED", False
            rec["evidence"] = (f"originally published {cal_prev:g}{unit}, series {v:.4g}{unit} ({diff:+.3g}): this series "
                               "is never revised, so the gap is period or transform, not a revision — excluded from surprises")
        elif cal_prev != 0 and v != 0 and (cal_prev > 0) != (v > 0) and abs(diff) > 2 * tol:
            rec["cause"], rec["valid"] = "SIGN MISMATCH", False
            rec["evidence"] = f"calendar {cal_prev:g} vs series {v:.4g}: opposite signs — definition or transform"
        elif cal_prev != 0 and v != 0 and (abs(v / cal_prev) >= 50 or abs(cal_prev / v) >= 50):
            rec["cause"], rec["valid"] = "UNIT MISMATCH", False
            rec["evidence"] = f"ratio {abs(v / cal_prev):.3g}: a scale (K/M/persons) or transform (level vs change) error"
        elif abs(diff) <= REVISION_TOL.get(unit, 3.0):
            rec["cause"] = "REVISION"
            rec["evidence"] = (f"originally published {cal_prev:g}{unit}, current vintage {v:.4g}{unit} "
                               f"({diff:+.3g}): inside the usual revision range for this unit")
        else:
            rec["cause"], rec["valid"] = "UNRESOLVED", False
            rec["evidence"] = (f"originally published {cal_prev:g}{unit}, series {v:.4g}{unit} ({diff:+.3g}): beyond the "
                               "usual revision range — definition, period or transform to be checked; excluded from surprises")
        out[label] = rec
    if store:
        import json as _json

        from app.models.platform import SystemSetting

        row = db.query(SystemSetting).filter_by(key=ALIGNMENT_KEY).first()
        if row is None:
            row = SystemSetting(key=ALIGNMENT_KEY)
            db.add(row)
        row.value = _json.dumps({"as_of": now.isoformat(), "labels": out})[:120000]
        db.commit()
    return out


def alignment_state(db: Session) -> dict:
    """The stored audit, label → record (cause, valid, evidence)."""
    return (_alignment_read(db) or {}).get("labels", {})


def series_status(db: Session, now: datetime | None = None) -> dict:
    """The five statuses for every registered series."""
    from app.models.trading import EconomicEvent
    from app.services.macro_engine import ref_for
    from app.services.macro_scorecard import CATEGORIES, _match

    now = now or datetime.now(timezone.utc)
    health = _health_read(db)
    align = alignment_state(db)
    specs = {sp["fred"]: sp for sp in list(SERIES.values()) + list(FINANCIAL.values()) if sp.get("fred")}
    # the newest PAST calendar release per label
    newest_release: dict[str, date] = {}
    for e in (db.query(EconomicEvent).filter(EconomicEvent.currency == "USD", EconomicEvent.event_time <= now)
              .order_by(EconomicEvent.event_time.desc()).limit(500).all()):
        for _cat, patterns in CATEGORIES:
            hit = _match(e.title, patterns)
            if hit and hit[0] not in newest_release:
                newest_release[hit[0]] = e.event_time.date()
                break
    rows = []
    counts = {"source": 0, "retrieval": 0, "observation": 0, "release": 0, "validity": 0}
    for fred_id, freq, label in all_fred_ids():
        h = health.get(fred_id, {})
        ok_at = h.get("ok_at")
        failed_at = h.get("failed_at")
        age_h = None
        if ok_at:
            try:
                age_h = (now - datetime.fromisoformat(ok_at)).total_seconds() / 3600
            except ValueError:
                age_h = None
        source = "REACHABLE" if age_h is not None and age_h <= 2 * PULL_EVERY_H else ("UNREACHABLE" if ok_at else "NEVER")
        retrieval = "OK"
        if failed_at and (not ok_at or failed_at > ok_at):
            retrieval = f"FAILED: {h.get('error', '')[:80]}"
        hist = series_history(db, fred_id, limit=2)
        newest = hist[-1].period if hist else None
        obs_age = (now.date() - newest).days if newest else None
        spec = specs.get(fred_id, {})
        fresh_limit = int(spec.get("fresh_days") or FRESH_DAYS.get(freq, 75))
        obs = ("NONE" if newest is None else
               "FRESH" if obs_age <= fresh_limit else "STALE")
        rel_word, rel_note = "NO CALENDAR TWIN", ""
        if label in newest_release and newest is not None:
            want = ref_for(spec, newest_release[label])
            # v5.142 — compared as PERIODS, not dates: a quarter is stamped by
            # its first day (2026-04-01 IS Q2), a week by its Saturday (the
            # Oct 3 week is what an Oct 8 claims release prints)
            if _same_period(freq, newest, want) or newest > want:
                rel_word, rel_note = "CURRENT", f"newest stored {newest} covers the latest release ({newest_release[label]})"
            else:
                rel_word = "NEWER RELEASE EXISTS"
                rel_note = (f"the calendar shows a {label} release on {newest_release[label]} describing "
                            f"{want.strftime('%Y-%m') if freq in ('M', 'Q') else want}; we hold {newest} — "
                            "the source has not published it to us yet")
        a = align.get(label)
        validity = a["cause"] if a else "NOT AUDITED"
        valid = bool(a["valid"]) if a else True
        rows.append({"series": fred_id, "label": label, "freq": freq,
                     "source": source, "source_ok_at": ok_at, "source_via": h.get("source", ""),
                     "retrieval": retrieval,
                     "observation": obs, "newest_period": newest.isoformat() if newest else None, "obs_age_d": obs_age,
                     "release": rel_word, "release_note": rel_note,
                     "validity": validity, "valid": valid, "validity_evidence": (a or {}).get("evidence", "")})
        counts["source"] += source == "REACHABLE"
        counts["retrieval"] += retrieval == "OK"
        counts["observation"] += obs == "FRESH"
        counts["release"] += rel_word in ("CURRENT", "NO CALENDAR TWIN")
        counts["validity"] += valid
    return {"rows": rows, "total": len(rows), "counts": counts, "as_of": now,
            "note": ("five questions, five answers: a source that answers is not an observation that is "
                     "current, and a current observation is not a valid one until it agrees with what was published")}
