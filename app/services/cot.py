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
planner, council, slot or executor imports it (tested).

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
CHECK_EVERY_H = 12         # weekly data: the sweeper asks twice a day, the API is asked only when a newer week may exist
FETCH_TIMEOUT_S = 20
WEEKS_SHOWN = 8
UNKNOWN = "UNKNOWN"

# the CFTC's public datasets (Socrata): disaggregated futures-only (metals), traders in financial futures (crypto)
DATASETS = {
    "disagg": {"url": "https://publicreporting.cftc.gov/resource/72hh-3qpy.json",
               "spec_class": "managed money", "comm_class": "producer/merchant",
               "spec_long": ("m_money_positions_long_all",), "spec_short": ("m_money_positions_short_all",),
               "comm_long": ("prod_merc_positions_long_all",), "comm_short": ("prod_merc_positions_short_all",),
               "markets": {"GOLD": ("GOLD - COMMODITY EXCHANGE",), "SILVER": ("SILVER - COMMODITY EXCHANGE",)}},
    "tff": {"url": "https://publicreporting.cftc.gov/resource/gpe5-46if.json",
            "spec_class": "leveraged funds", "comm_class": "asset manager",
            "spec_long": ("lev_money_positions_long_all",), "spec_short": ("lev_money_positions_short_all",),
            "comm_long": ("asset_mgr_positions_long_all",), "comm_short": ("asset_mgr_positions_short_all",),
            "markets": {"BTC": ("BITCOIN - CHICAGO MERCANTILE",), "ETH": ("ETHER - CHICAGO MERCANTILE", "ETHER CASH SETTLED - CHICAGO MERCANTILE")}},
}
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


def fetch_dataset(dataset: str, limit: int = 400) -> tuple[list[dict], str]:
    """The newest rows of one dataset (every market; we filter after). One
    GET with a hard timeout; an error is a word, never an exception."""
    import httpx

    spec = DATASETS[dataset]
    params = {"$limit": str(limit), "$order": "report_date_as_yyyy_mm_dd DESC"}
    try:
        r = httpx.get(spec["url"], params=params, timeout=FETCH_TIMEOUT_S, follow_redirects=True,
                      headers={"user-agent": "signalmesh-cot/1.0", "accept": "application/json"})
        if r.status_code != 200:
            return [], f"HTTP {r.status_code}"
        data = r.json()
        if not isinstance(data, list):
            return [], "not a JSON list"
        return data, ""
    except Exception as exc:                     # noqa: BLE001
        return [], type(exc).__name__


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


def pull_all(db: Session, now: datetime | None = None, fetch=None) -> dict:
    """One pull, synchronous; never raises. `fetch` is injectable for tests."""
    from app.models.platform import WebhookLog

    now = aware(now) if now else datetime.now(timezone.utc)
    fetch = fetch or fetch_dataset
    out = {"rule": RULE, "as_of": now, "rows": 0, "stored": 0, "duplicate": 0, "failed": [], "notes": []}
    try:
        for ds in DATASETS:
            rows, err = fetch(ds)
            if err:
                out["failed"].append(f"{ds}: {err}")
                continue
            parsed, notes = parse_rows(ds, rows)
            out["rows"] += len(parsed)
            out["notes"] += notes
            res = store(db, parsed, now=now)
            out["stored"] += res["stored"]
            out["duplicate"] += res["duplicate"]
        db.add(WebhookLog(source="app", endpoint="/cot/pull", payload={k: (v if k != "as_of" else v.isoformat()) for k, v in out.items()}))
        db.commit()
        if out["failed"] and not out["rows"]:
            log.warning("cot pull: every dataset failed (%s) — a dead pipe, not a quiet market", out["failed"])
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        out["fault"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        log.warning("cot pull fault: %s", out["fault"])
    return out


_lock = threading.Lock()
_state: dict = {"last_started": None, "running": False, "last_result": None}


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


def status() -> dict:
    return {"rule": RULE, "every_h": CHECK_EVERY_H, **_state}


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


def history(db: Session, instrument: str, weeks: int = WEEKS_SHOWN) -> list[dict]:
    """Newest first, with week-on-week changes computed from OUR stored rows
    (two witnesses: the API's own change column is kept in `raw`, never trusted alone)."""
    rows = (db.query(CotReport).filter(CotReport.instrument == instrument.upper())
              .order_by(CotReport.report_date.desc()).limit(weeks + 1).all())
    out = []
    for i, r in enumerate(rows[:weeks]):
        prev = rows[i + 1] if i + 1 < len(rows) else None
        net = (r.spec_long - r.spec_short) if r.spec_long is not None and r.spec_short is not None else None
        pnet = (prev.spec_long - prev.spec_short) if prev and prev.spec_long is not None and prev.spec_short is not None else None
        cnet = (r.comm_long - r.comm_short) if r.comm_long is not None and r.comm_short is not None else None
        out.append({"report_date": aware(r.report_date), "open_interest": r.open_interest,
                    "oi_change": (r.open_interest - prev.open_interest) if prev and r.open_interest is not None and prev.open_interest is not None else None,
                    "spec_long": r.spec_long, "spec_short": r.spec_short, "spec_net": net,
                    "spec_net_change": (net - pnet) if net is not None and pnet is not None else None,
                    "comm_long": r.comm_long, "comm_short": r.comm_short, "comm_net": cnet,
                    "spec_class": r.spec_class, "comm_class": r.comm_class, "market_name": r.market_name,
                    "contract_code": r.contract_code, "ingest": r.ingest, "source_url": r.source_url, "dataset": r.dataset})
    return out


def board(db: Session, symbol: str = "", now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    insts = [symbol.upper()] if symbol and symbol.upper() in INSTRUMENTS else list(INSTRUMENTS)
    per = []
    for inst in insts:
        h = history(db, inst)
        per.append({"instrument": inst, "rows": h, "freshness": freshness(h[0]["report_date"] if h else None, now),
                    "line": line(db, inst, now)})
    return {"rule": RULE, "source": SOURCE, "label": LABEL, "instruments": per, "status": status(), "now": now,
            "authority": ("weekly positioning counts from the CFTC, shown as numbers with their week-on-week change; "
                          "no direction is read from them here, no engine reads them, and they count for nothing on "
                          "the alignment — context for a human, never a signal"),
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
    return (f"COT {inst} as of {r['report_date'].date()} ({fr['state']}): {r['spec_class']} net {_signed(r['spec_net'])} "
            f"({_signed(r['spec_net_change'])} w/w) · {r['comm_class']} net {_signed(r['comm_net'])} · OI {_fmt(r['open_interest'])} "
            f"({_signed(r['oi_change'])} w/w) · positioning is DATA, not a direction")
