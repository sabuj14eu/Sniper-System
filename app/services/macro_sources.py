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
FETCH_TIMEOUT_S = 20
PULL_EVERY_H = 6
RECEIPT_ENDPOINT = "/macro/sources"       # WebhookLog receipt, source "app"

# States a figure can be in (contract §6 of the engine spec; the old
# scorecard words are kept as aliases wherever they already appear).
NOT_RELEASED = "NOT_RELEASED"
RELEASED_WITH_ACTUAL = "RELEASED_WITH_ACTUAL"
RELEASED_NO_ACTUAL = "RELEASED_NO_ACTUAL"
PARSE_ERROR = "PARSE_ERROR"
SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
REVISED = "REVISED"
STALE = "STALE"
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
    "Non-Farm Payrolls":        {"fred": "PAYEMS", "transform": "diff", "scale": 1.0, "unit": "K", "freq": "M"},
    "Unemployment Rate":        {"fred": "UNRATE", "transform": "level", "scale": 1.0, "unit": "%", "freq": "M"},
    "Avg Hourly Earnings MoM":  {"fred": "CES0500000003", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "Initial Jobless Claims":   {"fred": "ICSA", "transform": "level", "scale": 0.001, "unit": "K", "freq": "W"},
    "ADP Employment":           {"fred": "ADPMNUSNERSA", "transform": "diff", "scale": 1.0, "unit": "K", "freq": "M"},
    "JOLTS Job Openings":       {"fred": "JTSJOL", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M"},
    # inflation
    "CPI":                      {"fred": "CPIAUCSL", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "CPI Core":                 {"fred": "CPILFESL", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "PPI":                      {"fred": "PPIFIS", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "PPI Core":                 {"fred": "PPIFES", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "Core PCE":                 {"fred": "PCEPILFE", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "PCE":                      {"fred": "PCEPI", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    # consumer
    "Retail Sales MoM":         {"fred": "RSAFS", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "Core Retail Sales MoM":    {"fred": "RSFSXMV", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "UMich Consumer Sentiment": {"fred": "UMCSENT", "transform": "level", "scale": 1.0, "unit": "", "freq": "M"},
    "CB Consumer Confidence":   {"fred": None, "why": "Conference Board — proprietary, not on FRED"},
    # housing
    "NAHB Housing Market Index": {"fred": None, "why": "NAHB — proprietary, not on FRED"},
    "Existing Home Sales":      {"fred": "EXHOSLUSM495S", "transform": "level", "scale": 1e-6, "unit": "M", "freq": "M"},
    "Pending Home Sales":       {"fred": None, "why": "NAR pending sales — proprietary, not on FRED"},
    "New Home Sales":           {"fred": "HSN1F", "transform": "level", "scale": 1.0, "unit": "K", "freq": "M"},
    "Housing Starts":           {"fred": "HOUST", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M"},
    "Building Permits":         {"fred": "PERMIT", "transform": "level", "scale": 0.001, "unit": "M", "freq": "M"},
    # activity
    "GDP":                      {"fred": "A191RL1Q225SBEA", "transform": "level", "scale": 1.0, "unit": "%", "freq": "Q"},
    "ISM Manufacturing":        {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Manufacturing Prices": {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Services":             {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "ISM Services Employment":  {"fred": None, "why": "ISM — proprietary, not on FRED"},
    "Trade Balance":            {"fred": "BOPGSTB", "transform": "level", "scale": 0.001, "unit": "B", "freq": "M"},
    "Industrial Production":    {"fred": "INDPRO", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
    "Durable Goods":            {"fred": "DGORDER", "transform": "pct", "scale": 1.0, "unit": "%", "freq": "M"},
}

# Financial-conditions series the engine reads directly (no calendar row).
FINANCIAL: dict[str, dict] = {
    "US10Y":      {"fred": "DGS10", "freq": "D", "unit": "%", "what": "10-year Treasury yield"},
    "REAL10Y":    {"fred": "DFII10", "freq": "D", "unit": "%", "what": "10-year TIPS real yield"},
    "BREAKEVEN10": {"fred": "T10YIE", "freq": "D", "unit": "%", "what": "10-year breakeven inflation"},
    "FEDFUNDS":   {"fred": "DFF", "freq": "D", "unit": "%", "what": "effective federal funds rate"},
    "FEDTARGET":  {"fred": "DFEDTARU", "freq": "D", "unit": "%", "what": "fed funds target, upper bound"},
    "NFCI":       {"fred": "NFCI", "freq": "W", "unit": "idx", "what": "Chicago Fed National Financial Conditions Index (0 = average; above = tighter)"},
    "WTI":        {"fred": "DCOILWTICO", "freq": "D", "unit": "$", "what": "WTI crude, spot"},
    "USD_BROAD":  {"fred": "DTWEXBGS", "freq": "D", "unit": "idx", "what": "trade-weighted broad dollar index"},
}

HISTORY_YEARS = {"D": 3, "W": 6, "M": 15, "Q": 25}


def all_fred_ids() -> list[tuple[str, str, str]]:
    """(fred id, freq, label) for every series with a source."""
    out = []
    for label, spec in SERIES.items():
        if spec.get("fred"):
            out.append((spec["fred"], spec.get("freq", "M"), label))
    for key, spec in FINANCIAL.items():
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

def _http_get(url: str, params: dict) -> tuple[int, str]:
    """One GET; (status, text). Injectable for tests."""
    import httpx

    r = httpx.get(url, params=params, timeout=FETCH_TIMEOUT_S, follow_redirects=True,
                  headers={"user-agent": "signalmesh-macro/1.0", "accept": "text/csv"})
    return r.status_code, r.text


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


def fetch_series(fred_id: str, get=None) -> tuple[list[tuple[date, float]], str, str]:
    """(rows, state, note). state ∈ OK · SOURCE_UNAVAILABLE · PARSE_ERROR."""
    get = get or _http_get
    try:
        status, text = get(FRED_CSV, {"id": fred_id})
    except Exception as exc:                       # noqa: BLE001
        return [], SOURCE_UNAVAILABLE, f"{type(exc).__name__}: {str(exc)[:120]}"
    if status != 200:
        return [], SOURCE_UNAVAILABLE, f"HTTP {status}"
    rows, err = parse_fred_csv(text)
    if err:
        return [], PARSE_ERROR, err
    return rows, "OK", f"{len(rows)} observations"


# ── STORE (append-only; a changed value is a new row) ───────────────────

def store_series(db: Session, fred_id: str, rows: list[tuple[date, float]],
                 now: datetime | None = None, keep_years: int = 15) -> dict:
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
            db.add(MacroObservation(series=fred_id, period=d, value=v, source="FRED",
                                    first_seen_at=now, last_seen_at=now, revision_of=None))
            new += 1
        elif abs(cur.value - v) > 1e-9:
            db.add(MacroObservation(series=fred_id, period=d, value=v, source="FRED",
                                    first_seen_at=now, last_seen_at=now, revision_of=cur.id))
            revised += 1
        else:
            cur.last_seen_at = now
            confirmed += 1
    return {"series": fred_id, "new": new, "revised": revised, "confirmed": confirmed}


def pull_all(db: Session, now: datetime | None = None, get=None,
             only: list[str] | None = None) -> dict:
    """Fetch and store every registered series. One receipt row per pull,
    naming each series' state, so the page can age the source."""
    from app.models.platform import WebhookLog

    now = now or datetime.now(timezone.utc)
    results: dict[str, dict] = {}
    ok = 0
    for fred_id, freq, label in all_fred_ids():
        if only and fred_id not in only:
            continue
        rows, state, note = fetch_series(fred_id, get=get)
        rec = {"state": state, "note": note, "label": label}
        if state == "OK":
            rec.update(store_series(db, fred_id, rows, now,
                                    keep_years=HISTORY_YEARS.get(freq, 15)))
            ok += 1
        results[fred_id] = rec
    receipt = {"rule": RULE, "series": len(results), "ok": ok,
               "failed": {k: f"{v['state']}: {v['note']}" for k, v in results.items()
                          if v["state"] != "OK"},
               "new": sum(v.get("new", 0) for v in results.values()),
               "revised": sum(v.get("revised", 0) for v in results.values())}
    db.add(WebhookLog(source="app", endpoint=RECEIPT_ENDPOINT, payload=receipt, status_code=200 if ok else 503))
    db.commit()
    log.info("macro sources pulled: %s/%s ok, %s new, %s revised", ok, len(results),
             receipt["new"], receipt["revised"])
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
        if last is not None and now - last < timedelta(hours=PULL_EVERY_H):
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
