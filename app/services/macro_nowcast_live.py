"""🔭 MACRO NOWCAST — LIVE (macro-nowcast-live-v1, v5.275): our number, written BEFORE the release.

Shyam's word, 10 Dec 2026: "build honest this number showing in system then i can see. It should not need
100% correct but i want to see." The 6 Nov spec held the number back until a row showed skill (P2 shadow →
P3 column); no row did. This is his decision to SEE it anyway — so the number is shown UNPROVEN, beside the
market's forecast and "same as last time", with the 6 Nov test's verdict on the same rule next to it.

WHAT IT IS. For each of the nine indicators the frozen FAMILY of `macro_nowcast` names, and each of that
indicator's variants, ONE call per release: the least-squares fit of 5.195 on FIRST PRINTS, unchanged, same
config hash — so the offline test's rows are a record of these very rules. Nothing is tuned here.

LAWS, enforced here:
- BEFORE OR NOT AT ALL. A call is written only when the calendar holds the release, the release is at least
  LEAD_HOURS away, and every input was published by today. A call is never re-made (the table's unique key).
- THE PERIOD MUST BE THE ONE THE CALENDAR MEANS. The target is the period after the newest stored first
  print. If the calendar's next release does not fall where that period's release must fall, a release is
  missing from the store and the "forecast" would be of a number already published: refused, said.
- SCORED ONCE, FROM THE FIRST PRINT. Never from a revised value.
- NO SIDE WITHOUT A SURPRISE HISTORY. Above/below the market needs the indicator's own surprise spread;
  until SIDE_MIN_N scored calls carry a consensus the side is UNKNOWN and says why. The number is still shown.
- Iron Rule 1: display and evidence only. Nothing here imports an order path; the scorecard, the macro
  engine, the desk, the Evidence Board and the quick view do not read these rows (tested).
"""
from __future__ import annotations

import logging
import statistics
import threading
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent, MacroFirstPrint, MacroNowcast
from app.services.macro_nowcast import (CONFIG_HASH, FAMILY, MIN_FIT, VARIANTS, Print, _row, _shift_month,
                                        fetch_first_prints, inputs_for, ols, predict, prints_of, report,
                                        store_first_prints, transformed)
from app.services.macro_sources import SERIES

log = logging.getLogger("brotherbot.macro_nowcast_live")

RULE = "macro-nowcast-live-v1"
LEAD_HOURS = 12          # a call is made at least this long before the release, or not at all
LOOKAHEAD_DAYS = 45      # how far ahead the calendar is searched for the release
MONTH_SLACK_DAYS = 10    # a monthly release may slip this far past its registry lag (holidays, shutdowns)
WEEK_MAX_DAYS = 8        # weekly claims: the week ends Saturday, the print is the Thursday after
SIDE_MIN_N = 12          # scored calls with a consensus before above/below the market is said
RUN_EVERY_H = 6
EVIDENCE_FLOOR = 20

MADE, WAITING, NOT_IN_CAL, TOO_LATE, STALE, NO_PRINTS, TOO_FEW, READY = (
    "CALL MADE", "WAITING FOR AN INPUT", "NOT IN THE CALENDAR", "TOO LATE", "FIRST PRINTS ARE STALE",
    "NO FIRST PRINTS STORED", "TOO FEW RELEASES TO FIT", "READY TO BE WRITTEN")
# v5.276 — the PREVIEW (Shyam's word, 10 Dec 2026: "i did not see anything"). A row with no written call
# still shows the number the rule gives today. It is computed on every read, written nowhere and never
# judged; it is refused when the release it would preview has already happened or is overdue.
PREVIEW = "PREVIEW — NOT WRITTEN"
RELEASED_WAIT = "RELEASED — WAITING FOR ITS FIRST PRINT"
OVERDUE = "RELEASE OVERDUE — FIRST PRINTS ARE STALE"
PRECISION_LOOKBACK_DAYS = 120

AUTHORITY = ("Our own number for each release, written before it prints and judged after — UNPROVEN: the "
             "6 Nov 2026 test found no rule here that beats \"same as last time\" reliably, and it is shown by "
             "Shyam's word of 10 Dec 2026 so that the gap to the real figure can be seen. It is not a signal, "
             "not a position and not advice; nothing in the system reads it. n<20 is luck; ~100 to judge.")


def _utc(dt: datetime | None) -> datetime:
    dt = dt or datetime.now(timezone.utc)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ── which release, which period ───────────────────────────────────────────────────────────────
def next_period(last: date, freq: str) -> date:
    return last + timedelta(days=7) if freq == "W" else _shift_month(last, 1)


def release_fits(period: date, freq: str, release_day: date, pub_days: int | None) -> bool:
    """Does a release on `release_day` belong to `period`? Monthly: after the month ends and within the
    series' registry lag plus slack. Weekly: within WEEK_MAX_DAYS of the week's end."""
    if freq == "W":
        return period < release_day <= period + timedelta(days=WEEK_MAX_DAYS)
    end = _shift_month(period, 1) - timedelta(days=1)
    return end < release_day <= end + timedelta(days=int(pub_days if pub_days is not None else 31) + MONTH_SLACK_DAYS)


def _label_rows(db: Session, label: str, since: datetime, until: datetime, newest_first: bool = False) -> list[EconomicEvent]:
    """USD calendar rows the scorecard's own patterns file under `label`, inside (since, until]."""
    from app.services.macro_scorecard import CATEGORIES, _match

    q = db.query(EconomicEvent).filter(EconomicEvent.currency == "USD", EconomicEvent.event_time > since,
                                       EconomicEvent.event_time <= until)
    q = q.order_by(EconomicEvent.event_time.desc() if newest_first else EconomicEvent.event_time.asc())
    out = []
    for e in q.all():
        for _cat, patterns in CATEGORIES:
            hit = _match(e.title, patterns)
            if hit is not None:
                if hit[0] == label:
                    out.append(e)
                break                      # the row belongs to one indicator only
    return out


def calendar_release(db: Session, label: str, now: datetime) -> EconomicEvent | None:
    """The soonest future USD calendar row the scorecard's own patterns file under `label`."""
    rows = _label_rows(db, label, now, now + timedelta(days=LOOKAHEAD_DAYS))
    return rows[0] if rows else None


def calendar_past_rows(db: Session, label: str, now: datetime) -> list[EconomicEvent]:
    """This indicator's calendar rows whose time has passed, newest first."""
    return _label_rows(db, label, now - timedelta(days=PRECISION_LOOKBACK_DAYS), now, newest_first=True)


def overdue(period: date, freq: str, today: date, pub_days: int | None) -> bool:
    """Is the release of `period` later than it can be? Then the store is behind, whatever the calendar holds."""
    if freq == "W":
        return today > period + timedelta(days=WEEK_MAX_DAYS)
    end = _shift_month(period, 1) - timedelta(days=1)
    return today > end + timedelta(days=int(pub_days if pub_days is not None else 31) + MONTH_SLACK_DAYS)


def variants_of(label: str) -> list[str]:
    spec = FAMILY[label]
    return [v for v in VARIANTS if inputs_for(v, spec) is not None]


def shown_variant(label: str) -> str:
    """Declared before any live result: the leading rule where the family names one, else persistence."""
    return "leading" if FAMILY[label].get("leading") else "persist"


# ── units ─────────────────────────────────────────────────────────────────────────────────────
def to_raw(label: str, calendar_text) -> float | None:
    """A calendar figure ('92K', '1.31M', '0.3%') in the series' own unit — the unit the stored rows use."""
    from app.services.macro_scorecard import parse_number

    v = parse_number(calendar_text)
    scale = float((SERIES.get(label) or {}).get("scale") or 1.0)
    return None if v is None else v / scale


def display(label: str, raw: float | None, references) -> str | None:
    """A stored value in the calendar's unit, at the precision the calendar prints for this row. With no
    reference there is no precision to take: two decimals, and the text says they are not the calendar's."""
    from app.services.macro_scorecard import published_text

    if raw is None:
        return None
    spec = SERIES.get(label) or {}
    unit, v = spec.get("unit") or "", raw * float(spec.get("scale") or 1.0)
    return published_text(v, unit, references or []) or f"{v:.2f}{unit} (precision not from the calendar)"


# ── the call ──────────────────────────────────────────────────────────────────────────────────
def _surprise_delta(db: Session, label: str) -> tuple[float | None, int]:
    """0.25 × the spread of this indicator's own (consensus − first print), from scored live calls."""
    from app.services.macro_nowcast import NOISE_MULT

    rows = (db.query(MacroNowcast.for_period, MacroNowcast.consensus, MacroNowcast.actual)
            .filter(MacroNowcast.kind == "live", MacroNowcast.indicator == label, MacroNowcast.config_hash == CONFIG_HASH,
                    MacroNowcast.actual.isnot(None), MacroNowcast.consensus.isnot(None)).all())
    by_period = {p: c - a for p, c, a in rows}
    if len(by_period) < SIDE_MIN_N:
        return None, len(by_period)
    return NOISE_MULT * statistics.pstdev(by_period.values()), len(by_period)


def fit_now(db: Session, label: str, variant: str, targets: list[Print], period: date, today: date) -> dict:
    """The number the rule gives for `period` from what was published on or before `today`. Writes nothing.
    state OK with value, n_fit, inputs and the two baselines; else the state and the reason."""
    spec = FAMILY[label]
    freq = spec["freq"]
    ins = inputs_for(variant, spec)
    cache = {(sid, tr): transformed(prints_of(db, sid), tr) for sid, tr, _ in ins}
    pseudo = Print(period, float("nan"), today + timedelta(days=1))   # inputs published on or before today
    x_now = _row(ins, cache, freq, pseudo)
    if x_now is None:
        missing = [f"{sid} ({tr}, lag {lag})" for sid, tr, lag in ins
                   if _row([(sid, tr, lag)], cache, freq, pseudo) is None]
        return {"state": WAITING, "why": "not published yet for this period: " + ", ".join(missing)}
    X, y = [], []
    for u in targets:
        row = _row(ins, cache, freq, u)
        if row is not None:
            X.append(row)
            y.append(u.value)
    coef = ols(X, y) if len(y) >= MIN_FIT else None
    if coef is None:
        return {"state": TOO_FEW, "why": f"{len(y)} usable releases; the fit needs {MIN_FIT}"}
    return {"state": "OK", "why": "", "value": predict(coef, x_now), "n_fit": len(y),
            "inputs": {f"{sid}:{tr}:L{lag}": v for (sid, tr, lag), v in zip(ins, x_now)},
            "persistence": targets[-1].value,
            "trailing12": sum(u.value for u in targets[-12:]) / len(targets[-12:])}


def preview(db: Session, label: str, variant: str, now: datetime) -> dict:
    """What the rule gives TODAY for the next period, for a row with no written call. Never stored, never
    judged. Refused when the calendar shows this period's release has passed (its first print is simply not
    in the store yet) or when the release is overdue — a preview of a published number is not a forecast."""
    spec = FAMILY[label]
    freq = spec["freq"]
    targets = transformed(prints_of(db, spec["target"][0]), spec["target"][1])
    if not targets:
        return {"state": NO_PRINTS, "why": f"no first print of {spec['target'][0]} is stored"}
    period = next_period(targets[-1].period, freq)
    pub_days = (SERIES.get(label) or {}).get("pub_days")
    past = calendar_past_rows(db, label, now)
    for e in past:
        at = _utc(e.event_time)
        if release_fits(period, freq, at.date(), pub_days):
            return {"state": RELEASED_WAIT, "period": period,
                    "why": f"the calendar shows this release on {at:%d %b %H:%M} UTC; its first print has not "
                           f"reached the store yet, so no preview of a number already published"}
    if overdue(period, freq, now.date(), pub_days):
        return {"state": OVERDUE, "period": period,
                "why": f"the release of {period:%Y-%m-%d} is overdue and the calendar holds no row for it; the "
                       f"newest first print stored is {targets[-1].period:%Y-%m-%d} — no preview on a stale store"}
    fit = fit_now(db, label, variant, targets, period, now.date())
    if fit["state"] != "OK":
        return {**fit, "period": period}
    refs = [past[0].expected, past[0].previous] if past else []
    return {**fit, "state": PREVIEW, "period": period, "refs": refs}


def _cell(label: str, variant: str, state: str, why: str = "", **more) -> dict:
    return {"indicator": label, "variant": variant, "state": state, "why": why, **more}


def make_calls(db: Session, now: datetime | None = None, write: bool = True) -> dict:
    """One pass over the family. Writes a row only for a call that can honestly be called a forecast; every
    other cell is returned with its state and reason and writes nothing. `write=False` is the page's read:
    it says where each cell stands and never makes a call (a cell that could be written reads READY)."""
    now = _utc(now)
    today = now.date()
    cells = []
    for label, spec in FAMILY.items():
        tgt_id, tgt_tr = spec["target"]
        freq = spec["freq"]
        targets = transformed(prints_of(db, tgt_id), tgt_tr)
        if not targets:
            cells += [_cell(label, v, NO_PRINTS, f"no first print of {tgt_id} is stored") for v in variants_of(label)]
            continue
        period = next_period(targets[-1].period, freq)
        ev = calendar_release(db, label, now)
        newest = f"{targets[-1].period:%Y-%m} (published {targets[-1].released_on})"
        for variant in variants_of(label):
            base = {"for_period": period}
            have = db.query(MacroNowcast).filter(
                MacroNowcast.kind == "live", MacroNowcast.indicator == label, MacroNowcast.variant == variant,
                MacroNowcast.for_period == period, MacroNowcast.config_hash == CONFIG_HASH).first()
            if have is not None:
                cells.append(_cell(label, variant, MADE, f"made {have.made_at:%d %b %H:%M} UTC", **base))
                continue
            if ev is None:
                cells.append(_cell(label, variant, NOT_IN_CAL,
                                   f"the calendar holds no future release of this indicator in the next {LOOKAHEAD_DAYS} days", **base))
                continue
            rel = _utc(ev.event_time)
            if not release_fits(period, freq, rel.date(), (SERIES.get(label) or {}).get("pub_days")):
                cells.append(_cell(label, variant, STALE,
                                   f"the calendar's next release is {rel:%d %b %Y}, which is not where the release of "
                                   f"{period:%Y-%m-%d} falls; the newest first print stored is {newest} — a release "
                                   f"is missing from the store, so no call", **base))
                continue
            if rel - now < timedelta(hours=LEAD_HOURS):
                cells.append(_cell(label, variant, TOO_LATE,
                                   f"the release is {rel:%d %b %H:%M} UTC; a call is made at least {LEAD_HOURS} h "
                                   f"before it or not at all", **base))
                continue
            fit = fit_now(db, label, variant, targets, period, today)
            if fit["state"] != "OK":
                cells.append(_cell(label, variant, fit["state"], fit["why"], **base))
                continue
            if not write:
                cells.append(_cell(label, variant, READY, "every input is in; the next pass (every "
                                   f"{RUN_EVERY_H} h) writes the call", **base))
                continue
            value = fit["value"]
            consensus = to_raw(label, ev.expected)
            delta, n_sur = _surprise_delta(db, label)
            if consensus is None:
                side, note = "UNKNOWN", "side not taken: the calendar carries no forecast for this release"
            elif delta is None:
                side, note = "UNKNOWN", (f"side not taken: {n_sur} scored calls carry a surprise; "
                                         f"{SIDE_MIN_N} are needed for the noise band")
            else:
                side = "ABOVE" if value > consensus + delta else "BELOW" if value < consensus - delta else "NO CALL"
                note = f"noise band ±{delta:.4g} around the market's forecast"
            inputs = dict(fit["inputs"])
            inputs["_release"] = {"title": ev.title, "at": rel.isoformat(), "expected": ev.expected, "previous": ev.previous}
            db.add(MacroNowcast(kind="live", segment="", indicator=label, variant=variant, config_hash=CONFIG_HASH,
                                for_period=period, release_at=rel.date(), made_as_of=today, made_at=now,
                                inputs=inputs, n_fit=fit["n_fit"], value=value, consensus=consensus, side=side,
                                baselines={"persistence": fit["persistence"], "trailing12": fit["trailing12"]},
                                note=note[:255]))
            db.commit()
            cells.append(_cell(label, variant, MADE, f"made {now:%d %b %H:%M} UTC", new=True, **base))
    return {"rule": RULE, "config_hash": CONFIG_HASH, "as_of": now, "cells": cells,
            "new": sum(1 for c in cells if c.get("new"))}


def score_due(db: Session, now: datetime | None = None) -> int:
    """Fill the outcome of every live call whose period has its FIRST PRINT in the store. Once."""
    now = _utc(now)
    open_rows = db.query(MacroNowcast).filter(MacroNowcast.kind == "live", MacroNowcast.actual.is_(None)).all()
    cache: dict[str, dict[date, float]] = {}
    n = 0
    for r in open_rows:
        spec = FAMILY.get(r.indicator)
        if spec is None:
            continue
        if r.indicator not in cache:
            cache[r.indicator] = {t.period: t.value for t in transformed(prints_of(db, spec["target"][0]), spec["target"][1])}
        actual = cache[r.indicator].get(r.for_period)
        if actual is None:
            continue
        r.actual, r.scored_at = actual, now
        if r.value is not None:
            r.error = r.value - actual
        if r.side in ("ABOVE", "BELOW") and r.consensus is not None:
            r.side_hit = (actual > r.consensus) if r.side == "ABOVE" else (actual < r.consensus)
        n += 1
    if n:
        db.commit()
    return n


def refresh_first_prints(db: Session, get=None) -> dict:
    """Pull the first prints every variant needs. No key → NOT RUNNABLE, said; nothing is defaulted."""
    from app.config import get_settings

    key = getattr(get_settings(), "fred_api_key", "") or ""
    if not key:
        return {"state": "NOT RUNNABLE: BB_FRED_API_KEY is not set — first prints are not refreshed", "series": []}
    need = set()
    for label, spec in FAMILY.items():
        need.add(spec["target"][0])
        for v in variants_of(label):
            need.update(sid for sid, _, _ in inputs_for(v, spec))
    out = []
    for sid in sorted(need):
        rows, status = fetch_first_prints(sid, key, get=get)
        rec = {"series": sid, "status": status}
        if rows:
            rec.update(store_first_prints(db, sid, rows))
        out.append(rec)
    ok = sum(1 for r in out if r["status"] == "OK")
    return {"state": f"{ok} of {len(out)} series refreshed", "series": out}


def run_once(db: Session, now: datetime | None = None, get=None) -> dict:
    """Refresh → score what has printed → make what can be made. The order matters: a release that has
    printed must be in the store before the next period is chosen."""
    now = _utc(now)
    refresh = refresh_first_prints(db, get=get)
    scored = score_due(db, now)
    made = make_calls(db, now)
    return {"refresh": refresh["state"], "scored": scored, "new_calls": made["new"],
            "cells": [{k: (str(v) if isinstance(v, date) else v) for k, v in c.items()} for c in made["cells"]]}


# ── read models ───────────────────────────────────────────────────────────────────────────────
def record_of(db: Session, label: str, variant: str) -> dict:
    """The live record of one rule: our miss beside the market's and beside "same as last time"."""
    rows = (db.query(MacroNowcast)
            .filter(MacroNowcast.kind == "live", MacroNowcast.indicator == label, MacroNowcast.variant == variant,
                    MacroNowcast.config_hash == CONFIG_HASH, MacroNowcast.actual.isnot(None),
                    MacroNowcast.value.isnot(None)).order_by(MacroNowcast.for_period.asc()).all())
    n = len(rows)
    label_n = ("UNPROVEN (n<%d is luck)" % EVIDENCE_FLOOR) if n < EVIDENCE_FLOOR else ("EARLY" if n < 100 else "JUDGEABLE")
    out = {"n": n, "label": label_n, "with_consensus": 0, "mae": None, "mae_same_as_last": None,
           "mae_consensus": None, "closer_than_consensus": None, "closer_than_same_as_last": None}
    if not n:
        return out
    out["mae"] = sum(abs(r.value - r.actual) for r in rows) / n
    pers = [r for r in rows if (r.baselines or {}).get("persistence") is not None]
    if pers:
        out["mae_same_as_last"] = sum(abs(r.baselines["persistence"] - r.actual) for r in pers) / len(pers)
        out["closer_than_same_as_last"] = sum(1 for r in pers if abs(r.value - r.actual) < abs(r.baselines["persistence"] - r.actual))
    cons = [r for r in rows if r.consensus is not None]
    out["with_consensus"] = len(cons)
    if cons:
        out["mae_consensus"] = sum(abs(r.consensus - r.actual) for r in cons) / len(cons)
        out["closer_than_consensus"] = sum(1 for r in cons if abs(r.value - r.actual) < abs(r.consensus - r.actual))
    return out


def _test_verdict(db: Session, label: str, variant: str) -> str:
    """What the offline test of 6 Nov said about this very rule (same config hash), from its stored rows."""
    parts = []
    for seg in ("search", "holdout"):
        rows = db.query(MacroNowcast).filter(
            MacroNowcast.kind == "backtest", MacroNowcast.segment == seg, MacroNowcast.indicator == label,
            MacroNowcast.variant == variant, MacroNowcast.config_hash == CONFIG_HASH).all()
        if rows:
            parts.append(f"{seg}: {report(rows)['verdict']}")
    return " · ".join(parts) if parts else "the offline test's rows for this rule are not in this database"


def definition_of(label: str) -> str:
    """WHAT the number measures. The frozen family works on first prints only, so a CHANGE is measured from
    the previous period's first print — not from its revised figure, which is what the headline and the
    market's forecast use. One word ("payrolls") must not carry both."""
    tr = FAMILY[label]["target"][1]
    if tr == "level":
        return "the figure as first published"
    return ("the change from the previous period's FIRST print to this period's first print; the headline "
            "(and the market's forecast) measures from the previous period's REVISED figure, so the two "
            "differ by that revision" + (" — for payrolls often tens of thousands" if tr == "diff" else ""))


def _period_text(p: date, freq: str) -> str:
    return f"week ending {p:%d %b %Y}" if freq == "W" else f"{p:%b %Y}"


def _row_view(db: Session, label: str, cells: dict, now: datetime) -> dict:
    spec = FAMILY[label]
    freq, shown = spec["freq"], shown_variant(label)
    unit = (SERIES.get(label) or {}).get("unit") or ""
    newest_made = {}
    for v in variants_of(label):
        r = (db.query(MacroNowcast).filter(MacroNowcast.kind == "live", MacroNowcast.indicator == label,
                                           MacroNowcast.variant == v, MacroNowcast.config_hash == CONFIG_HASH)
             .order_by(MacroNowcast.for_period.desc()).first())
        if r is not None:
            newest_made[v] = r
    # the open call: the shown variant when it is made for the newest period; else persistence, named
    open_rows = {v: r for v, r in newest_made.items() if r.actual is None}
    variant, note = shown, ""
    if shown not in open_rows and "persist" in open_rows:
        variant = "persist"
        c = cells.get((label, shown))
        if shown != "persist":
            note = (f"the {shown} rule is waiting — {c['state'].lower()}: {c['why']}" if c
                    else f"the {shown} rule has made no call for this release")
    elif not open_rows and shown not in newest_made and "persist" in newest_made:
        # no open call: the record shown is the rule that has one
        variant, note = "persist", f"the {shown} rule has no judged call yet; the persistence rule's record is shown"
    r = open_rows.get(variant)
    pv = None
    if r is None and (cells.get((label, shown)) or {}).get("state") not in (STALE, NO_PRINTS):
        # no written call for this release: what the rule gives today, the shown rule first, else persistence
        first = preview(db, label, shown, now)
        if first["state"] == PREVIEW or shown == "persist":
            pv, variant, note = first, shown, ""
        else:
            second = preview(db, label, "persist", now)
            if second["state"] == PREVIEW:
                pv, variant = second, "persist"
                note = f"the {shown} rule is waiting — {first['state'].lower()}: {first['why']}"
            else:
                pv, variant, note = first, shown, ""
    cell = cells.get((label, variant)) or {}
    out = {"label": label, "unit": unit, "variant": variant, "variant_note": note, "ours": None, "market": None,
           "same_as_last": None, "average_12": None, "period": None, "release_at": None, "made_at": None,
           "gap_to_market": None, "side": None, "side_note": "", "inputs": [], "preview": False,
           "definition": definition_of(label), "same_measure": FAMILY[label]["target"][1] == "level",
           "state": cell.get("state") or NO_PRINTS, "why": cell.get("why") or "",
           "test_verdict": _test_verdict(db, label, variant), "record": record_of(db, label, variant), "history": [],
           "records": {v: record_of(db, label, v)["n"] for v in variants_of(label)}}
    if r is not None:
        rel = (r.inputs or {}).get("_release") or {}
        refs = [rel.get("expected"), rel.get("previous")]
        out.update(state=MADE, why=f"made {r.made_at:%d %b %H:%M} UTC, {r.n_fit} releases in the fit",
                   ours=display(label, r.value, refs), market=rel.get("expected") or None,
                   same_as_last=display(label, (r.baselines or {}).get("persistence"), refs),
                   average_12=display(label, (r.baselines or {}).get("trailing12"), refs),
                   period=_period_text(r.for_period, freq), release_at=rel.get("at") or str(r.release_at),
                   made_at=r.made_at, side=r.side, side_note=r.note,
                   inputs=[{"input": k, "value": v} for k, v in (r.inputs or {}).items() if not k.startswith("_")])
        if r.consensus is not None and r.value is not None:
            d = r.value - r.consensus
            gap = display(label, abs(d), refs)
            zero = display(label, 0.0, refs)
            out["gap_to_market"] = ("the same as the market's forecast, at the calendar's precision" if gap == zero
                                    else f"{gap} {'above' if d > 0 else 'below'} the market's forecast")
    elif pv is not None and pv["state"] == PREVIEW:
        refs = pv["refs"]
        out.update(state=PREVIEW, preview=True,
                   why=(f"computed now from figures published up to {now:%d %b}; not written, not judged. The call "
                        f"is written when the calendar shows this release ({cell.get('why') or 'not yet'})"),
                   ours=display(label, pv["value"], refs), same_as_last=display(label, pv["persistence"], refs),
                   average_12=display(label, pv["trailing12"], refs), period=_period_text(pv["period"], freq),
                   inputs=[{"input": k, "value": v} for k, v in pv["inputs"].items()])
    elif pv is not None and pv["state"] in (RELEASED_WAIT, OVERDUE):
        out.update(state=pv["state"], why=pv["why"], period=_period_text(pv["period"], freq))
    elif cell.get("for_period"):
        out["period"] = _period_text(cell["for_period"], freq)
    done = (db.query(MacroNowcast)
            .filter(MacroNowcast.kind == "live", MacroNowcast.indicator == label, MacroNowcast.variant == variant,
                    MacroNowcast.config_hash == CONFIG_HASH, MacroNowcast.actual.isnot(None))
            .order_by(MacroNowcast.for_period.desc()).limit(6).all())
    for h in done:
        rel = (h.inputs or {}).get("_release") or {}
        refs = [rel.get("expected"), rel.get("previous")]
        closer = None
        if h.value is not None and h.consensus is not None:
            a, b = abs(h.value - h.actual), abs(h.consensus - h.actual)
            closer = "ours" if a < b else "the market" if b < a else "level"
        out["history"].append({"period": _period_text(h.for_period, freq), "ours": display(label, h.value, refs),
                               "market": rel.get("expected") or None, "actual": display(label, h.actual, refs),
                               "same_as_last": display(label, (h.baselines or {}).get("persistence"), refs),
                               "closer": closer})
    return out


def panel(db: Session, now: datetime | None = None) -> dict:
    """What the /macro page shows. Reads only; the calls are written by the sweeper's pass."""
    from app.config import get_settings
    from sqlalchemy import func

    now = _utc(now)
    cells = {(c["indicator"], c["variant"]): c for c in make_calls(db, now, write=False)["cells"]}
    rows = [_row_view(db, label, cells, now) for label in FAMILY]
    newest_fetch = db.query(func.max(MacroFirstPrint.fetched_at)).scalar()
    key = bool(getattr(get_settings(), "fred_api_key", "") or "")
    from app.services.macro_scorecard import CATEGORIES

    all_labels = [lab for _c, pats in CATEGORIES for _p, lab, _h in pats]
    return {"rule": RULE, "config_hash": CONFIG_HASH, "as_of": now, "authority": AUTHORITY, "rows": rows,
            "made": sum(1 for r in rows if r["state"] == MADE),
            "previews": sum(1 for r in rows if r["preview"]),
            "first_prints": {"newest_fetch": newest_fetch, "key_set": key,
                             "note": "" if key else "BB_FRED_API_KEY is not set: first prints are not refreshed, "
                                                    "so no new call can be made and none can be judged"},
            "no_rule": {"n": len([lab for lab in all_labels if lab not in FAMILY]), "of": len(all_labels),
                        "why": "no rule was declared for these rows on 6 Nov (proprietary series such as ISM "
                               "have no official history to fit; the rest were not in the family)"},
            "how_to_read": ("Our number = a straight-line fit on the figures as FIRST published, using only what "
                            "was published before the call. Market = the calendar's forecast. Same as last = the "
                            "previous first print. After the release: who was closer. A row marked PREVIEW "
                            "is the number the rule gives today, before the calendar shows the release: it is "
                            "recomputed on every page load, written nowhere and never judged.")}


# ── the sweeper's job ─────────────────────────────────────────────────────────────────────────
_lock = threading.Lock()
_state: dict = {"last_started": None, "running": False, "last_result": None}


def _run_in_thread() -> None:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _state["last_result"] = run_once(db)
    except Exception:                              # noqa: BLE001
        log.exception("live nowcast pass failed")
    finally:
        db.close()
        with _lock:
            _state["running"] = False


def maybe_run(now: datetime | None = None, run: bool = True) -> str:
    from app.config import get_settings

    if not getattr(get_settings(), "nowcast_live_in_app", True):
        return "disabled"
    now = _utc(now)
    with _lock:
        if _state["running"]:
            return "running"
        last = _state["last_started"]
        if last is not None and now - last < timedelta(hours=RUN_EVERY_H):
            return "skipped"
        _state["last_started"] = now
        _state["running"] = True
    if run:
        threading.Thread(target=_run_in_thread, name="nowcast-live", daemon=True).start()
    else:
        with _lock:
            _state["running"] = False
    return "started"
