"""📊 CFTC COMMITMENTS OF TRADERS — positioning as DATA (v5.109, rule `cot-v1`).

Shyam, 2026-10-03: "kog report should come from the COT Report (Commitment
of Traders), published weekly by the CFTC … the Disaggregated Report
(separates physical producers from speculative hedge funds) … COMEX Gold
or Silver." So the external page carries the COT rows beside the external
views, and the alignment card's CURRENT EVIDENCE line says what the latest
report counted.

WHAT IT IS. Every Friday the CFTC publishes how many contracts each class
of trader held on the preceding Tuesday. Two datasets are read from the
CFTC's public API (Socrata): the DISAGGREGATED futures-only report for the
COMEX metals (producer/merchant · swap dealers · managed money · other
reportables) and the TRADERS IN FINANCIAL FUTURES report for the CME
crypto contracts (dealer · asset manager · leveraged funds · other). The
row stores open interest and the long/short of the speculative class
(managed money / leveraged funds) and of the commercial class
(producer-merchant / asset manager), the API row verbatim, and the URL.

WHAT IT IS NOT — the law this module keeps. POSITIONING IS NOT A
DIRECTION. "Managed money net long and rising = bullish" and "record net
long = reversal due" are both conventions, and neither has been measured
on this system's data (Evidence Law: n>=20 to believe, ~100 to judge).
So this module renders NUMBERS and their week-on-week change, labels them
DATA, and emits no BULLISH / BEARISH word. It is CURRENT EVIDENCE on the
alignment card (what is happening), never a counted source. No lane,
planner, council, slot or executor imports it (tested). v5.202, on
Shyam's delegation of 2026-11-18: NOTHING THAT CAN REACH AN EXECUTOR
READS IT; THE RESEARCH LAYER RECORDS IT — the board is also handed out
verbatim by `GET /api/v1/positioning/cot`, as non-voting context.

FRESHNESS. The cadence is weekly: a report whose Tuesday is more than
FRESH_DAYS old is STALE (the next Friday has passed without a newer row —
the pull failed or the CFTC skipped a week, a holiday does that); none is
UNKNOWN. The pull runs on the app's sweeper every CHECK_EVERY_H hours and
never overlaps; a failed fetch is a line in the pull state and on the page,
never a silent absence.

FIELD NAMES ARE THE CFTC'S, AS DOCUMENTED, AND UNVERIFIED FROM THE BUILD
BOX (its network policy refuses cftc.gov). The parser therefore reads
each figure from a short list of candidate keys and reports which keys
it could NOT find, so the first live pull on the server says exactly
what the API calls them instead of storing zeros. A figure not found is
None, never 0.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import CotReport
from app.services.market_time import aware

log = logging.getLogger("brotherbot.cot")

RULE = "cot-v1"
SOURCE = "CFTC Commitments of Traders"
LABEL = "POSITIONING DATA — NOT A VIEW, NOT A DIRECTION"
FRESH_DAYS = 10            # a Tuesday older than this with no newer row: the Friday release was missed
HISTORY_WEEKS = 260        # ~5 years per contract fetched for the percentile context
PERCENTILE_WINDOW = 156    # the percentile is ranked over the last ~3 years of stored weeks
N_BELIEVE = 20             # Evidence Law: a percentile over fewer weeks than this is labelled too few
CHECK_EVERY_H = 12         # weekly data: the sweeper asks twice a day, the API is asked only when a newer week may exist
FETCH_TIMEOUT_S = 20
WEEKS_SHOWN = 8
UNKNOWN = "UNKNOWN"

# the CFTC's public datasets (Socrata): disaggregated futures-only (metals), traders in financial futures (crypto)
# Socrata dataset ids, in the order tried: Shyam's list first (2026-10-03), the
# futures-only twins second. Whichever answers with rows is recorded in the pull state.
DATASET_IDS = {"disagg": ("kh3c-gbw2", "72hh-3qpy"), "tff": ("gqe7-ih5q", "gpe5-46if")}
SOCRATA = "https://publicreporting.cftc.gov/resource/{id}.json"
def _keys(stem: str, side: str) -> tuple:
    """The CFTC spells some columns with `_all` and some without (seen live
    2026-10-03: `m_money_positions_long_all` answers, `prod_merc_positions_long_all`
    does not). Both spellings are candidates; the first present wins."""
    return (f"{stem}_positions_{side}_all", f"{stem}_positions_{side}", f"{stem}__positions_{side}_all", f"{stem}__positions_{side}")


# the CFTC's OWN trader categories per report, preserved as named — never merged, never invented
CATEGORIES = {
    "disagg": (("producer/merchant", "prod_merc"), ("swap dealers", "swap"), ("managed money", "m_money"),
               ("other reportables", "other_rept"), ("nonreportable", "nonrept")),
    "tff": (("dealer/intermediary", "dealer"), ("asset manager/institutional", "asset_mgr"), ("leveraged funds", "lev_money"),
            ("other reportables", "other_rept"), ("nonreportable", "nonrept")),
}
DATASETS = {
    "disagg": {"url": SOCRATA.format(id=DATASET_IDS["disagg"][0]),
               "spec_class": "managed money", "comm_class": "producer/merchant",
               "spec_long": _keys("m_money", "long"), "spec_short": _keys("m_money", "short"),
               "comm_long": _keys("prod_merc", "long"), "comm_short": _keys("prod_merc", "short"),
               "markets": {"GOLD": ("GOLD - COMMODITY EXCHANGE",), "SILVER": ("SILVER - COMMODITY EXCHANGE",)}},
    "tff": {"url": SOCRATA.format(id=DATASET_IDS["tff"][0]),
            "spec_class": "leveraged funds", "comm_class": "asset manager/institutional",
            "spec_long": _keys("lev_money", "long"), "spec_short": _keys("lev_money", "short"),
            "comm_long": _keys("asset_mgr", "long"), "comm_short": _keys("asset_mgr", "short"),
            "markets": {"BTC": ("BITCOIN - CHICAGO MERCANTILE",), "ETH": ("ETHER - CHICAGO MERCANTILE", "ETHER CASH SETTLED - CHICAGO MERCANTILE")}},
}
# the CFTC publishes at 15:30 Eastern on the Friday after the Tuesday report date (holiday weeks shift)
PUBLISH_DAYS_AFTER = 3
PUBLISH_HOUR_ET = 15
PUBLISH_MINUTE_ET = 30
_COMMON = {"market": ("market_and_exchange_names", "market_and_exchange_name"),
           "date": ("report_date_as_yyyy_mm_dd", "report_date"),
           "code": ("cftc_contract_market_code", "contract_market_code"),
           "oi": ("open_interest_all",)}
INSTRUMENTS = ("GOLD", "SILVER", "BTC", "ETH")
_NOT_THIS = ("MICRO", "MINI", "E-MINI", "NANO")


def _pick(row: dict, keys: tuple) -> tuple:
    for k in keys:
        if k in row and row[k] not in (None, ""):
            return row[k], k
    return None, None


def _int(v):
    try:
        return int(float(str(v).replace(",", ""))) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def instrument_of(dataset: str, market_name: str) -> str:
    m = (market_name or "").upper()
    if any(w in m for w in _NOT_THIS):
        return ""
    for inst, prefixes in DATASETS.get(dataset, {}).get("markets", {}).items():
        if any(m.startswith(p) for p in prefixes):
            return inst
    return ""


def parse_rows(dataset: str, rows: list[dict]) -> tuple[list[dict], list[str]]:
    """API rows -> our rows, for the contracts we track. Returns (parsed,
    notes); a figure whose key is absent is None and the key is named in
    the notes, so the live field names surface instead of zeros."""
    spec = DATASETS[dataset]
    out, notes, missing = [], [], set()
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        market, _ = _pick(r, _COMMON["market"])
        inst = instrument_of(dataset, str(market or ""))
        if not inst:
            continue
        date_raw, _ = _pick(r, _COMMON["date"])
        try:
            report_date = aware(datetime.fromisoformat(str(date_raw)[:19]))
        except (TypeError, ValueError):
            notes.append(f"{inst}: unreadable report date {date_raw!r} — row skipped")
            continue
        fig = {}
        for name, keys in (("open_interest", _COMMON["oi"]), ("spec_long", spec["spec_long"]), ("spec_short", spec["spec_short"]),
                           ("comm_long", spec["comm_long"]), ("comm_short", spec["comm_short"])):
            v, k = _pick(r, keys)
            fig[name] = _int(v)
            if k is None:
                missing.add(f"{name} ({' / '.join(keys)})")
        code, _ = _pick(r, _COMMON["code"])
        out.append({"dataset": dataset, "instrument": inst, "market_name": str(market)[:120], "contract_code": str(code or "")[:16],
                    "report_date": report_date, **fig, "spec_class": spec["spec_class"], "comm_class": spec["comm_class"],
                    "source_url": spec["url"], "raw": r})
    if missing:
        notes.append(f"{dataset}: keys not found in the API rows — " + "; ".join(sorted(missing)) + " (figures left UNKNOWN)")
    return out, notes


def _http_get(url: str, params: dict) -> tuple[int, object]:
    """One GET; (status, json-or-text). Injectable for tests."""
    import httpx

    r = httpx.get(url, params=params, timeout=FETCH_TIMEOUT_S, follow_redirects=True,
                  headers={"user-agent": "signalmesh-cot/1.1", "accept": "application/json"})
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, r.text[:200]


def _keyword(inst: str) -> str:
    return {"GOLD": "GOLD", "SILVER": "SILVER", "BTC": "BITCOIN", "ETH": "ETHER"}.get(inst, inst)


def fetch_dataset(dataset: str, limit: int = HISTORY_WEEKS, get=None) -> tuple[list[dict], str, list[dict]]:
    """Rows for the tracked markets of one dataset, with a DIAGNOSTIC per
    attempt so an empty page can say why. Order of attempts, per dataset id:
      1. `$where` with starts_with on the market name (server-side filter, years of history);
      2. `$where` with upper(...) like (older SoQL);
      3. no filter, the newest rows, filtered here — and the market names SEEN that contain
         the keyword are recorded, so a naming mismatch is visible instead of silent.
    An error is a word; one market failing never hides another."""
    get = get or _http_get
    spec = DATASETS[dataset]
    diags: list[dict] = []
    for ds_id in DATASET_IDS[dataset]:
        url = SOCRATA.format(id=ds_id)
        rows_all: list[dict] = []
        errs: list[str] = []
        for inst, prefixes in spec["markets"].items():
            got = None
            attempts = [
                ("starts_with", " OR ".join(f"starts_with(market_and_exchange_names, '{p}')" for p in prefixes)),
                ("like", " OR ".join(f"upper(market_and_exchange_names) like '{p}%'" for p in prefixes)),
            ]
            for name, where in attempts:
                params = {"$limit": str(limit), "$order": "report_date_as_yyyy_mm_dd DESC", "$where": where}
                try:
                    status, data = get(url, params)
                except Exception as exc:         # noqa: BLE001
                    diags.append({"dataset": dataset, "id": ds_id, "instrument": inst, "attempt": name, "error": type(exc).__name__})
                    errs.append(f"{inst}: {type(exc).__name__}")
                    break                        # the host did not answer: the other strategy will not either
                if status == 200 and isinstance(data, list):
                    diags.append({"dataset": dataset, "id": ds_id, "instrument": inst, "attempt": name, "http": status, "rows": len(data)})
                    if data:
                        got = data
                        break
                    continue                     # 200 with no rows: try the next strategy
                diags.append({"dataset": dataset, "id": ds_id, "instrument": inst, "attempt": name, "http": status,
                              "error": (data if isinstance(data, str) else str(data))[:120]})
            if got is None:
                # last resort: the newest rows unfiltered, filtered here, with the names seen on record
                params = {"$limit": "3000", "$order": "report_date_as_yyyy_mm_dd DESC"}
                try:
                    status, data = get(url, params)
                except Exception as exc:         # noqa: BLE001
                    status, data = 0, type(exc).__name__
                if status == 200 and isinstance(data, list):
                    kw = _keyword(inst)
                    seen = sorted({str(r.get("market_and_exchange_names") or "") for r in data if kw in str(r.get("market_and_exchange_names") or "").upper()})[:8]
                    mine = [r for r in data if instrument_of(dataset, str(r.get("market_and_exchange_names") or "")) == inst]
                    diags.append({"dataset": dataset, "id": ds_id, "instrument": inst, "attempt": "unfiltered", "http": status,
                                  "rows": len(data), "matched": len(mine), "names_seen": seen})
                    if mine:
                        got = mine
                    else:
                        errs.append(f"{inst}: no market named like {spec['markets'][inst][0]!r} among {len(data)} rows"
                                    + (f" (seen: {'; '.join(seen)})" if seen else ""))
                else:
                    diags.append({"dataset": dataset, "id": ds_id, "instrument": inst, "attempt": "unfiltered", "http": status,
                                  "error": str(data)[:120]})
                    errs.append(f"{inst}: HTTP {status}" if status else f"{inst}: {data}")
            if got:
                rows_all.extend(got)
        if rows_all:
            return rows_all, ("; ".join(errs) if errs else ""), diags
    return [], ("; ".join(errs) if errs else "no rows from any dataset id"), diags


def store(db: Session, parsed: list[dict], ingest: str = "app pull", now: datetime | None = None) -> dict:
    """Append-only per (dataset, contract, week): a known week is a duplicate, never rewritten."""
    now = aware(now) if now else datetime.now(timezone.utc)
    stored = dup = 0
    for p in parsed:
        exists = (db.query(CotReport).filter(CotReport.dataset == p["dataset"], CotReport.contract_code == p["contract_code"],
                                             CotReport.report_date == p["report_date"]).first())
        if exists:
            dup += 1
            continue
        db.add(CotReport(**{k: v for k, v in p.items()}, ingest=ingest[:32], fetched_at=now, rule=RULE))
        stored += 1
    db.commit()
    return {"stored": stored, "duplicate": dup}


def pull_all(db: Session, now: datetime | None = None, fetch=None, trigger: str = "sweeper") -> dict:
    """One pull, synchronous; never raises. `fetch` is injectable for tests.
    The result carries every attempt's diagnostic, so the page can say
    what was asked, what answered and what matched."""
    from app.models.platform import WebhookLog

    now = aware(now) if now else datetime.now(timezone.utc)
    fetch = fetch or fetch_dataset
    _state["last_started"] = now                 # a direct (admin) pull is a pull: the state says so
    out = {"rule": RULE, "as_of": now, "trigger": trigger, "raw_rows": 0, "rows": 0, "stored": 0, "duplicate": 0,
           "failed": [], "notes": [], "diagnostics": []}
    try:
        for ds in DATASETS:
            got = fetch(ds)
            rows, err, diags = (got if len(got) == 3 else (got[0], got[1], []))
            out["diagnostics"] += diags
            out["raw_rows"] += len(rows)
            if err:
                out["failed"].append(f"{ds}: {err}")
            if not rows:
                continue
            parsed, notes = parse_rows(ds, rows)
            out["rows"] += len(parsed)
            out["notes"] += notes
            if rows and not parsed:
                out["notes"].append(f"{ds}: {len(rows)} rows fetched, none matched a tracked market name")
            res = store(db, parsed, now=now)
            out["stored"] += res["stored"]
            out["duplicate"] += res["duplicate"]
        out["finished_at"] = datetime.now(timezone.utc)
        db.add(WebhookLog(source="app", endpoint="/cot/pull",
                          payload={k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in out.items()}))
        db.commit()
        if out["failed"] and not out["rows"]:
            log.warning("cot pull: nothing stored (%s) — a dead pipe or a name mismatch, not a quiet market", out["failed"])
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        out["fault"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        out["finished_at"] = datetime.now(timezone.utc)
        log.warning("cot pull fault: %s", out["fault"])
    _state["last_result"] = out
    _state["last_finished"] = out.get("finished_at")
    return out


_lock = threading.Lock()
_state: dict = {"last_started": None, "last_finished": None, "running": False, "last_result": None}


def newest_report_date(db: Session) -> datetime | None:
    r = db.query(CotReport).order_by(CotReport.report_date.desc()).first()
    return aware(r.report_date) if r else None


def _run_in_thread():
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _state["last_result"] = pull_all(db)
    finally:
        db.close()
        with _lock:
            _state["running"] = False


def maybe_pull(now: datetime | None = None, run: bool = True) -> str:
    from app.config import get_settings

    if not getattr(get_settings(), "cot_pull_in_app", True):
        return "disabled"
    now = aware(now) if now else datetime.now(timezone.utc)
    with _lock:
        if _state["running"]:
            return "running"
        last = _state["last_started"]
        if last is not None and now - last < timedelta(hours=CHECK_EVERY_H):
            return "skipped"
        _state["last_started"] = now
        _state["running"] = True
    if run:
        threading.Thread(target=_run_in_thread, name="cot-pull", daemon=True).start()
    else:
        with _lock:
            _state["running"] = False
    return "started"


def last_pull(db: Session | None) -> dict | None:
    """The newest pull RECORD (webhook_logs, endpoint /cot/pull): the truth
    across every worker process. In-memory state is this worker's only."""
    if db is None:
        return _state["last_result"]
    from app.models.platform import WebhookLog

    row = (db.query(WebhookLog).filter(WebhookLog.endpoint == "/cot/pull")
             .order_by(WebhookLog.id.desc()).first())
    if row is None:
        return _state["last_result"]
    res = dict(row.payload or {})
    res["recorded_at"] = aware(row.created_at)
    return res


def status(now: datetime | None = None, db: Session | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    res = last_pull(db)
    last = None
    if res:
        try:
            last = aware(datetime.fromisoformat(str(res.get("as_of")))) if isinstance(res.get("as_of"), str) else aware(res.get("as_of"))
        except (TypeError, ValueError):
            last = res.get("recorded_at")
    due = (last + timedelta(hours=CHECK_EVERY_H)) if last else now
    return {"rule": RULE, "every_h": CHECK_EVERY_H, "running": _state["running"], "last_started": last,
            "last_result": res, "next_due": due, "ids": {k: list(v) for k, v in DATASET_IDS.items()},
            "summary": _summary(res, last, now)}


def _summary(res, last, now) -> str:
    if last is None and not res:
        return "no pull recorded yet — the sweeper starts one within a minute of the app starting"
    if _state["running"]:
        return f"pull running in this worker (started {int((now - last).total_seconds()) if last else '?'}s ago)"
    if not res:
        return f"started {last.isoformat(timespec='minutes')}, no result recorded"
    if res.get("fault"):
        return f"FAULT: {res['fault']}"
    bits = [f"fetched {res.get('raw_rows', 0)} rows", f"matched {res.get('rows', 0)}", f"stored {res.get('stored', 0)}",
            f"duplicate {res.get('duplicate', 0)}"]
    if res.get("failed"):
        bits.append("failed: " + " | ".join(res["failed"])[:400])
    if res.get("notes"):
        bits.append("notes: " + " | ".join(res["notes"])[:400])
    return f"last pull {last.isoformat(timespec='minutes')} UTC ({res.get('trigger', '?')}): " + " · ".join(bits)


# ── the view ──────────────────────────────────────────────────────────
def freshness(report_date: datetime | None, now: datetime) -> dict:
    if report_date is None:
        return {"state": UNKNOWN, "age_days": None, "note": "no COT row stored — nothing is known about positioning"}
    age = (now - aware(report_date)).days
    state = "FRESH" if age <= FRESH_DAYS else "STALE"
    note = (f"positions as of Tuesday {aware(report_date).date()} ({age}d ago), published the Friday after"
            if state == "FRESH" else
            f"newest row is {age}d old — a Friday release was missed (pull failed, or the CFTC skipped the week); not current positioning")
    return {"state": state, "age_days": age, "note": note}


def _fmt(n) -> str:
    return UNKNOWN if n is None else f"{n:,}"


def _signed(n) -> str:
    return UNKNOWN if n is None else f"{n:+,}"


def _net(a, b):
    return (a - b) if a is not None and b is not None else None


def percentile(value, population: list) -> dict:
    """Where `value` sits among the stored weeks: share of weeks at or below
    it, with n said first (Evidence Law: under N_BELIEVE weeks it is labelled
    too few). Context, never a threshold."""
    pop = [v for v in population if v is not None]
    n = len(pop)
    if value is None or n == 0:
        return {"pct": None, "n": n, "label": UNKNOWN}
    at_or_below = sum(1 for v in pop if v <= value)
    pct = round(100.0 * at_or_below / n)
    return {"pct": pct, "n": n, "label": (f"{pct}th percentile of {n} weeks" + (" — too few weeks to lean on" if n < N_BELIEVE else ""))}


def categories_of(dataset: str, raw: dict, prev_raw: dict | None) -> list[dict]:
    """Every trader category the CFTC reports for this dataset, read from the
    verbatim row: long, short, NET = LONG - SHORT, CHANGE = net - previous
    net. A category whose keys are absent stays UNKNOWN (None); nothing is
    invented, nothing is merged."""
    out = []
    for name, stem in CATEGORIES.get(dataset, ()):
        lo, _ = _pick(raw or {}, _keys(stem, "long"))
        sh, _ = _pick(raw or {}, _keys(stem, "short"))
        plo, _ = _pick(prev_raw or {}, _keys(stem, "long"))
        psh, _ = _pick(prev_raw or {}, _keys(stem, "short"))
        lo, sh, plo, psh = _int(lo), _int(sh), _int(plo), _int(psh)
        net, pnet = _net(lo, sh), _net(plo, psh)
        out.append({"name": name, "stem": stem, "long": lo, "short": sh, "net": net, "net_change": _net(net, pnet),
                    "present": lo is not None or sh is not None})
    return out


def scheduled_publication(report_date: datetime) -> datetime:
    """The CFTC schedule: 15:30 Eastern on the Friday after the Tuesday. A
    derived, labelled time — holiday weeks publish later, and the API carries
    no publication stamp of its own."""
    from zoneinfo import ZoneInfo

    et = ZoneInfo("America/New_York")
    d = (aware(report_date) + timedelta(days=PUBLISH_DAYS_AFTER)).astimezone(et)
    return d.replace(hour=PUBLISH_HOUR_ET, minute=PUBLISH_MINUTE_ET, second=0, microsecond=0).astimezone(timezone.utc)


def _figure(r, column: str, keys: tuple):
    """ONE READER FOR ONE FIGURE (v5.114). The verbatim API row is read
    first, through every key spelling; the stored column is the fallback.
    Why: the first live pull (5.111) stored producer/merchant columns as
    NULL because of the key spelling, and the store is append-only, so the
    5.112 re-pull marked those weeks duplicates and never filled them. The
    table read the raw row and showed -21,263; the quick read and the
    one-line card read the column and said UNKNOWN. Two readers of one fact
    disagreed on one page. Now every figure comes through the same door
    the table uses, and the column exists for the reader that has no raw."""
    raw = r.raw if isinstance(getattr(r, "raw", None), dict) else {}
    v = _int(_pick(raw, keys)[0])
    return v if v is not None else getattr(r, column, None)


def _figures(r, spec: dict) -> dict:
    """The five figures of a stored week, all read the same way."""
    if r is None:
        return {"oi": None, "sl": None, "ss": None, "cl": None, "cs": None}
    return {"oi": _figure(r, "open_interest", _COMMON["oi"]),
            "sl": _figure(r, "spec_long", spec["spec_long"]), "ss": _figure(r, "spec_short", spec["spec_short"]),
            "cl": _figure(r, "comm_long", spec["comm_long"]), "cs": _figure(r, "comm_short", spec["comm_short"])}


def history(db: Session, instrument: str, weeks: int = WEEKS_SHOWN) -> list[dict]:
    """Newest first. Per week: open interest, each trader CATEGORY (speculative
    and commercial) with long / short / net / change in net, and the
    speculative net's percentile over the stored history. Changes are
    computed from OUR stored rows (two witnesses: the API's own change
    column stays in `raw`, never trusted alone). Every figure is read by
    `_figure` — the same reader the category table uses (v5.114)."""
    rows = (db.query(CotReport).filter(CotReport.instrument == instrument.upper())
              .order_by(CotReport.report_date.desc()).limit(max(weeks + 1, PERCENTILE_WINDOW)).all())
    figs = [_figures(r, DATASETS.get(r.dataset, DATASETS["disagg"])) for r in rows]
    nets = [_net(f["sl"], f["ss"]) for f in figs[:PERCENTILE_WINDOW]]
    out = []
    for i, r in enumerate(rows[:weeks]):
        prev = rows[i + 1] if i + 1 < len(rows) else None
        f, pf = figs[i], (figs[i + 1] if prev else _figures(None, {}))
        net, pnet = _net(f["sl"], f["ss"]), _net(pf["sl"], pf["ss"])
        cnet = _net(f["cl"], f["cs"])
        now_utc = datetime.now(timezone.utc)
        out.append({"report_date": aware(r.report_date), "open_interest": f["oi"],
                    "oi_change": _net(f["oi"], pf["oi"]) if prev else None,
                    "categories": categories_of(r.dataset, r.raw if isinstance(r.raw, dict) else {},
                                                prev.raw if prev and isinstance(prev.raw, dict) else None),
                    "published_at": scheduled_publication(r.report_date), "published_note": "scheduled: CFTC Friday 15:30 ET (holiday weeks later)",
                    "fetched_at": aware(r.fetched_at) if r.fetched_at else None,
                    "report_age_days": (now_utc - aware(r.report_date)).days,
                    "dataset_id": (r.source_url.rsplit("/", 1)[-1].replace(".json", "") if r.source_url else ""),
                    "spec_long": f["sl"], "spec_short": f["ss"], "spec_net": net, "spec_net_change": _net(net, pnet),
                    "comm_long": f["cl"], "comm_short": f["cs"], "comm_net": cnet,
                    "spec_pct": percentile(net, nets[i:]),
                    "spec_class": r.spec_class, "comm_class": r.comm_class, "market_name": r.market_name,
                    "contract_code": r.contract_code, "ingest": r.ingest, "source_url": r.source_url, "dataset": r.dataset})
    return out


# ── QUICK READ: the same numbers as four plain sentences (v5.113) ──────
# Shyam, 2026-10-03: "maybe need one card for human easy quick review from
# this data so do not need to read all small data." Each sentence is a FACT
# with its number and a band word from a fixed DESCRIPTIVE vocabulary. The
# bands are display conventions, stated here and never validated as
# anything: a percentile above 90 is called EXTREME HIGH because 90 % of the
# stored weeks were lower — that is arithmetic, not a forecast. No sentence
# says bullish, bearish, risk-on, buy or sell; SIGNAL STATUS stays NONE.
# v5.114 (Shyam's review): the "11.6x more longs than shorts" ratio left
# the card — true arithmetic, but it reads more dramatic than the net and
# the percentile it duplicates; HEDGERS names the measured side with its
# number (NET SHORT -21,263), the same reader the table uses.
BAND_EXTREME = 90          # percentile at or above: EXTREME HIGH (at or below 100 - this: EXTREME LOW)
BAND_UPPER = 75            # at or above: UPPER (at or below 100 - this: LOWER); between: MID-RANGE
STREAK_MIN_WEEKS = 2       # a direction of change is called a streak from this many consecutive weeks


def _band(pct: int | None, n: int) -> str:
    if pct is None:
        return UNKNOWN
    if n < N_BELIEVE:
        return f"band not stated — only {n} weeks stored"
    if pct >= BAND_EXTREME:
        return "EXTREME HIGH"
    if pct <= 100 - BAND_EXTREME:
        return "EXTREME LOW"
    if pct >= BAND_UPPER:
        return "UPPER"
    if pct <= 100 - BAND_UPPER:
        return "LOWER"
    return "MID-RANGE"


def _streak(rows: list[dict]) -> dict:
    """Consecutive weeks of the speculative net moving the same way, newest
    first, with the total change over the streak. Descriptive only."""
    changes = [r["spec_net_change"] for r in rows]
    if not changes or changes[0] is None or changes[0] == 0:
        return {"word": "STEADY" if changes and changes[0] == 0 else UNKNOWN, "weeks": 0, "total": None}
    sign = 1 if changes[0] > 0 else -1
    weeks, total = 0, 0
    for c in changes:
        if c is None or c == 0 or (c > 0) != (sign > 0):
            break
        weeks += 1
        total += c
    word = ("BUILDING" if sign > 0 else "REDUCING") if weeks >= STREAK_MIN_WEEKS else ("ADDED THIS WEEK" if sign > 0 else "TRIMMED THIS WEEK")
    return {"word": word, "weeks": weeks, "total": total}


def _side(net) -> str:
    """The measured side of a net: NET LONG / NET SHORT / FLAT / UNKNOWN.
    A position, never a view — NET SHORT is what the hedgers hold, not a
    word about where price goes."""
    return UNKNOWN if net is None else ("NET LONG" if net > 0 else ("NET SHORT" if net < 0 else "FLAT"))


def quick_read(rows: list[dict], freshness_state: str) -> dict:
    """Four sentences for a human, from the stored numbers. Never a direction."""
    if not rows:
        return {"lines": ["UNKNOWN — no report stored"], "bands": {}, "signal_status": "NONE", "alignment_contribution": 0}
    r = rows[0]
    spec, comm = r["spec_class"], r["comm_class"]
    net, lo, sh = r["spec_net"], r["spec_long"], r["spec_short"]
    side = _side(net)
    streak = _streak(rows)
    pct = r["spec_pct"]
    band = _band(pct["pct"], pct["n"])
    lines = [
        f"POSITION: {spec} is {side} {_signed(net)} contracts ({_fmt(lo)} long vs {_fmt(sh)} short).",
        (f"TREND: {streak['word']}" + (f" for {streak['weeks']} weeks ({_signed(streak['total'])} over the streak)" if streak["weeks"] >= STREAK_MIN_WEEKS
                                       else (f" ({_signed(r['spec_net_change'])} week-on-week)" if r["spec_net_change"] is not None else " — first stored week, no change to show")) + "."),
        (f"CONTEXT: {band} — the net is at the {pct['pct']}th percentile of {pct['n']} stored weeks" + (
            f" (at or above the {BAND_EXTREME}th is EXTREME HIGH, at or below the {100 - BAND_EXTREME}th is EXTREME LOW — arithmetic on the stored distribution, not a forecast)." if pct["pct"] is not None else ".")),
        f"HEDGERS: {comm} {_side(r['comm_net'])}{(' ' + _signed(r['comm_net'])) if r['comm_net'] is not None else ''} · open interest {_fmt(r['open_interest'])} ({_signed(r['oi_change'])} w/w).",
    ]
    return {"lines": lines, "bands": {"position": side, "trend": streak["word"], "context": band},
            "data_status": f"{freshness_state} REPORT", "market_age_days": r["report_age_days"],
            "signal_status": "NONE", "alignment_contribution": 0,
            "not": "these words describe the stored numbers; none of them is bullish, bearish, risk-on, a buy or a sell, and none reaches a lane, a gate or an order"}


def board(db: Session, symbol: str = "", now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    insts = [symbol.upper()] if symbol and symbol.upper() in INSTRUMENTS else list(INSTRUMENTS)
    per = []
    for inst in insts:
        h = history(db, inst)
        fr = freshness(h[0]["report_date"] if h else None, now)
        per.append({"instrument": inst, "rows": h, "freshness": fr, "line": line(db, inst, now),
                    "quick": quick_read(h, fr["state"])})
    return {"rule": RULE, "source": SOURCE, "label": LABEL, "instruments": per, "status": status(now, db), "now": now,
            "fields": ("instrument / contract", "report date", "publication (scheduled)", "trader category", "long", "short",
                       "net", "week-on-week net change", "open interest", "historical percentile", "source dataset",
                       "source URL", "ingestion timestamp", "report age"),
            "alignment_contribution": 0,
            "authority": ("weekly positioning counts from the CFTC, shown as numbers with their week-on-week change; "
                          "no direction is read from them here, nothing that can reach an executor reads them (the "
                          "research layer records them as non-voting context), and they count for nothing on "
                          "the alignment — context, never a signal"),
            "cftc_url": "https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm"}


def line(db: Session, instrument: str, now: datetime | None = None) -> str:
    """One line for the alignment card's CURRENT EVIDENCE block. Numbers,
    their change, the freshness — never a direction word."""
    now = aware(now) if now else datetime.now(timezone.utc)
    inst = instrument.upper()
    if inst not in INSTRUMENTS:
        return f"COT: no CFTC contract tracked for {inst} — UNKNOWN"
    h = history(db, inst, weeks=2)
    if not h:
        return f"COT {inst}: UNKNOWN — no report stored (pull pending or failed)"
    r = h[0]
    fr = freshness(r["report_date"], now)
    q = quick_read(history(db, inst, weeks=WEEKS_SHOWN), fr["state"])["bands"]
    return (f"COT {inst} as of {r['report_date'].date()} · DATA STATUS {fr['state']} REPORT · MARKET AGE {r['report_age_days']} DAYS · "
            f"QUICK READ {q.get('position', UNKNOWN)} · {q.get('trend', UNKNOWN)} · {q.get('context', UNKNOWN)} · "
            f"SIGNAL STATUS NONE · alignment contribution 0 · {r['spec_class']} net {_signed(r['spec_net'])} "
            f"(w/w {_signed(r['spec_net_change'])}, {r['spec_pct']['label']}) · {r['comm_class']} {_side(r['comm_net'])}{(' ' + _signed(r['comm_net'])) if r['comm_net'] is not None else ''} · "
            f"OI {_fmt(r['open_interest'])} (w/w {_signed(r['oi_change'])}) · NET = LONG - SHORT; CHANGE = net - previous net; "
            f"the percentile is historical position context — descriptive only, never a direction")
