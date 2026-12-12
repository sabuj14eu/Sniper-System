"""🚨 CANDLE TIMESTAMP AUDIT — finding a shifted parallel series (v4.41).

WHY THIS EXISTS. On 2026-08-20 the MT5 reporter's `detect_broker_offset`
read a STALE gold tick during the metals rollover break and concluded
+2h. The true offset was +3h, confirmed 25 minutes later on the same
box. Every bar pushed in that window was stamped ONE HOUR LATE.

The unique constraint is (symbol, tf, ts). A shifted timestamp does not
collide with the correct one, so the idempotent upsert — the thing that
makes re-running a backfill safe — quietly stored a SECOND PARALLEL
SERIES for the same bars instead of overwriting. Dedupe cannot save
you from this: the two copies are, to the database, different bars.

WHAT IS PROVABLE, AND WHAT IS NOT. This module only ever claims what
the data itself can show:

- **OFF-GRID (decisive)** — bars sit on a grid: every 4h bar of a
  symbol shares the same `ts % 14400`, every 1d bar the same
  `ts % 86400`, whatever the broker's offset happens to be. A one-hour
  shift is not a multiple of 4h or 1d, so a shifted 4h/1d bar lands on
  a residue no honest bar of that series uses. That is proof, and it
  needs no assumption about which offset was right.
- **SHIFTED TWIN (decisive)** — the same bar stored twice, N seconds
  apart, with identical open/high/low/close AND volume. Real market
  data does not repeat all five numbers exactly one hour later. The
  copy is the one on the wrong side of the shift; the direction is
  measured from the OFF-GRID evidence, never assumed.
- **ORPHAN (NOT provable here)** — a shifted bar whose correct twin was
  never stored (the corrupt run reached further back than any good run
  did). Nothing inside a single series distinguishes it from a real
  bar. This module REFUSES to guess at those: it reports the id window
  the corrupt run occupied and the count of unflagged rows inside it,
  and the honest remedy is to delete that symbol/tf range and
  re-backfill it from MT5, which is authoritative.

THE WORST CASE HAS NO TRACE AT ALL, AND IT IS THE COMMON ONE. Where the
shift is a whole number of bars — 3600s is 60 one-minute bars, 4
fifteen-minute bars, 1 one-hour bar — a shifted row lands exactly on
the timestamp of a REAL bar, and the idempotent upsert OVERWRITES that
bar's prices in place. No duplicate row is created; the row count does
not change; nothing is off-grid. The series looks perfect and holds a
different bar's OHLC under an honest timestamp. **No audit of a single
series can detect this**, which is why the verdict for 1m/15m/1h is
never "clean" — it is "not decidable here, re-backfill from MT5".
That is also why the reporter fix (never compute an offset from a
stale tick) is the real repair; this module is triage.

NOTHING IS DELETED WITHOUT AN EXPLICIT CALL. `purge_ids()` takes the
exact ids the report produced and nothing else — there is no "clean it
up" function that decides for itself what is wrong.
"""
from __future__ import annotations

from collections import Counter

from sqlalchemy.orm import Session

from app.models.trading import Candle, FeedDepthProbe
from app.models.user import utcnow
from app.services.market_time import aware

# One place, matching the ingest's own vocabulary.
PERIOD_S = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800,
            "1h": 3600, "4h": 14400, "1d": 86400}
# The shift a wrong whole-hour offset produces. Configurable because the
# next bad detection might be 2h, and a hardcoded 3600 would miss it.
DEFAULT_SHIFT_S = 3600
# Fewer bars than this and the "dominant residue" is not a grid, it is a
# coin flip — the audit says UNKNOWN rather than accusing the minority.
MIN_ROWS_FOR_GRID = 20


def _epoch(ts) -> int:
    return int(aware(ts).timestamp())


# ── DST: the assumption underneath every grid test in this module ──────
# The broker's server keeps NEW YORK + 7 HOURS — UTC+3 while the US is on
# summer time, UTC+2 after — and MT5 returns HISTORICAL bars in server
# wall-clock time, which carries that seasonal change. A scalar offset
# subtracted from a deep backfill is an hour wrong for every bar from the
# opposite season EVEN WHEN DETECTION SUCCEEDS.
#
# That cuts both ways, and both ways are dangerous:
#   (a) A season-aware (CORRECT) series has TWO daily grids across the
#       year — 21:00 UTC in summer, 22:00 in winter. The modal-grid test
#       calls the minority season off-grid. Correct data looks corrupt,
#       and purging it would destroy real history.
#   (b) A scalar-converted (WRONG) series flattens both seasons onto ONE
#       residue, because the same number is subtracted from both. It
#       looks immaculate to a modal test while being an hour wrong for
#       half the year. Internal consistency is not correctness.
# So season_check() below is the test that actually matters, and until a
# human reads it, purging is BLOCKED — see audit()["purge_block"].
#
# v5.213 — THE CALENDAR ITSELF WAS WRONG, AND THIS MODULE SHARED THE
# ERROR. Until 2026-11-21 "summer" here meant EUROPEAN summer time (last
# Sunday of March to last Sunday of October), because the broker was
# believed to run EET/EEST. The reporter's log shows the server changing
# on 1 November 2026, the US date. In the weeks between the two
# calendars (about three each March, one each autumn) this module called
# a bar stamped ONE HOUR LATE "right" and the correctly stamped copy
# "wrong" — a repair built on it would have deleted the right rows. The
# rule now lives in ONE place, app/services/broker_clock.py, and this
# module only asks it.
from app.services import broker_clock

TRANSITION_GUARD_S = broker_clock.GUARD_S   # ignore bars within 2h of a switch


def is_summer(ts) -> bool | None:
    """Is the broker's server on UTC+3 (True) or UTC+2 (False) at this
    instant? None near a switch, where an hour of uncertainty in the
    stamp makes the answer itself uncertain. "Summer" is the BROKER's
    summer — New York's calendar — not Europe's (v5.213)."""
    word = broker_clock.season(ts, TRANSITION_GUARD_S)
    return None if word is None else word == "summer"


def season_check(db: Session, symbol: str, tf: str) -> dict:
    """Do summer and winter bars sit on DIFFERENT grids, as they must if
    the seasonal hour was ever applied?

    This is the inverse of the modal test, and it is decisive in the
    direction that matters most: a multi-season series whose summer and
    winter bars share ONE residue was written with a scalar offset, so
    half of it is an hour wrong — and no off-grid row will ever reveal
    that, because the error is uniform."""
    period = PERIOD_S.get(tf, 0)
    out = {"symbol": symbol, "tf": tf, "state": "UNKNOWN", "note": "",
           "summer_residues": {}, "winter_residues": {}, "rows": 0}
    if not period:
        return {**out, "note": f"no period known for tf {tf!r}"}
    if 3600 % period == 0:
        # v4.47 (found the moment the first series was rebuilt): on 1m..1h
        # the seasonal hour is a whole number of bars, so a CORRECT
        # per-bar series and a scalar one share a single residue — this
        # test cannot tell them apart here, and calling that
        # SCALAR_SUSPECTED would block every fine timeframe forever.
        return {**out, "state": "NOT_DECIDABLE_TF",
                "note": (f"a one-hour seasonal change is a whole number of "
                         f"{tf} bars, so scalar and per-bar conversion "
                         f"produce the same residue — this test cannot "
                         f"distinguish them on this timeframe; the 4h/1d "
                         f"verdicts for this symbol are the evidence")}
    rows = _rows(db, symbol, tf)
    out["rows"] = len(rows)

    summer, winter = Counter(), Counter()
    for r in rows:
        season = is_summer(r.ts)
        if season is None:
            continue
        (summer if season else winter)[_epoch(r.ts) % period] += 1
    out["summer_residues"] = dict(summer.most_common(4))
    out["winter_residues"] = dict(winter.most_common(4))

    if not summer or not winter:
        return {**out, "state": "SINGLE_SEASON",
                "note": "this series does not span both broker seasons (UTC+3 and UTC+2), so "
                        "the seasonal question cannot be answered from it"}
    s_dom = summer.most_common(1)[0][0]
    w_dom = winter.most_common(1)[0][0]
    delta = (w_dom - s_dom) % period
    if delta == 0:
        return {**out, "state": "SCALAR_SUSPECTED",
                "note": (f"summer and winter bars share residue {s_dom}s. A "
                         f"season-aware series cannot do that: the broker "
                         f"clock moves an hour between them. This series was "
                         f"written with a SCALAR offset, so roughly half of "
                         f"it is an hour wrong — and it will look perfectly "
                         f"clean to every grid test, including this "
                         f"module's. Do NOT purge on grid evidence here")}
    if delta in (3600, period - 3600):
        return {**out, "state": "SEASON_AWARE",
                "note": (f"summer residue {s_dom}s, winter {w_dom}s — one "
                         f"hour apart, which is what CORRECT per-bar "
                         f"conversion produces. The grid test checks each "
                         f"season against its own grid, so these winter "
                         f"bars are ON grid, not anomalies")}
    return {**out, "state": "MIXED_GRIDS",
            "note": (f"summer residue {s_dom}s, winter {w_dom}s differ by "
                     f"{delta}s — neither 0 nor an hour. More than one "
                     f"writer or more than one bad offset is present; "
                     f"investigate before deleting anything")}


def _rows(db: Session, symbol: str, tf: str) -> list[Candle]:
    return (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.asc()).all())


def grid_check(db: Session, symbol: str, tf: str) -> dict:
    """OFF-GRID detection. Decisive only where a shift cannot land back
    on the grid — for a 3600s shift that means 4h and 1d."""
    period = PERIOD_S.get(tf, 0)
    out = {"symbol": symbol, "tf": tf, "rows": 0, "decisive": False,
           "dominant_residue": None, "offgrid": [], "state": "UNKNOWN",
           "note": ""}
    if not period:
        return {**out, "note": f"no period known for tf {tf!r}"}
    rows = _rows(db, symbol, tf)
    out["rows"] = len(rows)
    if len(rows) < MIN_ROWS_FOR_GRID:
        return {**out, "note": f"only {len(rows)} rows — too few to call a "
                               f"grid; not accusing the minority"}

    out["decisive"] = (DEFAULT_SHIFT_S % period) != 0

    # v4.47 — THE GRID TEST IS SEASON-AWARE NOW, because correct data has
    # TWO grids. The first rebuilt series (GOLD 1d, 2026-08-21) came back
    # perfect — summer 75600s, winter 79200s — and the old modal test
    # flagged all 3,047 correct winter bars as "off-grid". A series
    # qualifies for two-grid mode only when each season's dominant
    # residue covers >=90% of that season AND the two differ by exactly
    # the DST hour; a scalar series (same residue both seasons) and the
    # corrupted mixtures fall back to the modal test unchanged. The 90%
    # floor blocks the masquerade where a large shifted-winter population
    # out-votes the real winter grid.
    by_season = {"summer": [], "winter": [], None: []}
    _KEY = {True: "summer", False: "winter", None: None}
    for r in rows:
        by_season[_KEY[is_summer(r.ts)]].append(r)
    seasonal_dom = None
    if (out["decisive"] and by_season["summer"] and by_season["winter"]):
        doms = {}
        for name in ("summer", "winter"):
            c = Counter(_epoch(r.ts) % period for r in by_season[name])
            res, n = c.most_common(1)[0]
            doms[name] = res if n / len(by_season[name]) >= 0.9 else None
        if (doms["summer"] is not None and doms["winter"] is not None
                and (doms["winter"] - doms["summer"]) % period
                in (3600, period - 3600)):
            seasonal_dom = doms

    if seasonal_dom:
        out["dominant_residue"] = seasonal_dom
        offgrid = []
        for name in ("summer", "winter"):
            offgrid += [r for r in by_season[name]
                        if _epoch(r.ts) % period != seasonal_dom[name]]
        # Near a DST switch the season is uncertain: either grid is fine.
        both = set(seasonal_dom.values())
        offgrid += [r for r in by_season[None]
                    if _epoch(r.ts) % period not in both]
        offgrid.sort(key=lambda r: r.id)
        out["offgrid"] = [
            {"id": r.id, "ts": r.ts,
             "residue_delta_s": (_epoch(r.ts) % period)
             - seasonal_dom[_KEY[is_summer(r.ts)] or "summer"]}
            for r in offgrid]
        n_ok = len(rows) - len(offgrid)
        if not offgrid:
            out["state"] = "CLEAN"
            out["note"] = (f"all {len(rows)} bars sit on their season's own "
                           f"grid (summer {seasonal_dom['summer']}s, winter "
                           f"{seasonal_dom['winter']}s) — the two-grid "
                           f"shape correct per-bar conversion produces")
        else:
            out["state"] = "OFFGRID_FOUND"
            out["note"] = (f"{len(offgrid)} of {len(rows)} bars sit off BOTH "
                           f"seasonal grids (summer {seasonal_dom['summer']}s"
                           f", winter {seasonal_dom['winter']}s) that the "
                           f"other {n_ok} keep — provably mis-stamped even "
                           f"in a season-aware series")
        return out

    residues = Counter(_epoch(r.ts) % period for r in rows)
    dominant, dom_n = residues.most_common(1)[0]
    out["dominant_residue"] = dominant
    offgrid = [r for r in rows if _epoch(r.ts) % period != dominant]
    out["offgrid"] = [{"id": r.id, "ts": r.ts,
                       "residue_delta_s": (_epoch(r.ts) % period) - dominant}
                      for r in offgrid]
    if not offgrid:
        if out["decisive"]:
            out["state"] = "CLEAN"
            out["note"] = f"all {len(rows)} bars share residue {dominant}s"
        else:
            # Never say "clean" about a timeframe this test cannot judge.
            out["state"] = "NOT_DECIDABLE"
            out["note"] = (
                f"all {len(rows)} bars share residue {dominant}s, but a "
                f"{DEFAULT_SHIFT_S}s shift is a whole number of {tf} bars: a "
                f"shifted row lands on a real bar's timestamp and OVERWRITES "
                f"its prices, leaving no duplicate and no off-grid trace. "
                f"This tf cannot be cleared by any single-series audit — "
                f"re-backfill it from MT5 to be certain")
    elif not out["decisive"]:
        out["state"] = "NOT_DECISIVE"
        out["note"] = (f"{len(offgrid)} bars off the dominant residue, but a "
                       f"{DEFAULT_SHIFT_S}s shift is a whole number of {tf} "
                       f"bars — these are not proof of the shift")
    else:
        out["state"] = "OFFGRID_FOUND"
        out["note"] = (f"{len(offgrid)} of {len(rows)} bars sit off the "
                       f"{dominant}s grid this series otherwise keeps — a "
                       f"one-hour shift cannot land on a {tf} boundary, so "
                       f"these are provably mis-stamped")
    return out


def twin_check(db: Session, symbol: str, tf: str,
               shift_s: int = DEFAULT_SHIFT_S) -> dict:
    """SHIFTED TWIN detection: the same bar stored twice, `shift_s`
    apart, with all five values identical."""
    rows = _rows(db, symbol, tf)
    by_ts = {_epoch(r.ts): r for r in rows}
    pairs = []
    for epoch, row in by_ts.items():
        earlier = by_ts.get(epoch - shift_s)
        if earlier is None:
            continue
        if (row.open == earlier.open and row.high == earlier.high
                and row.low == earlier.low and row.close == earlier.close
                and float(row.volume or 0) == float(earlier.volume or 0)):
            pairs.append({"earlier_id": earlier.id, "earlier_ts": earlier.ts,
                          "later_id": row.id, "later_ts": row.ts,
                          "close": row.close})
    return {"symbol": symbol, "tf": tf, "rows": len(rows),
            "shift_s": shift_s, "pairs": pairs,
            "state": "TWINS_FOUND" if pairs else "CLEAN",
            "note": (f"{len(pairs)} bar(s) appear twice, {shift_s}s apart, "
                     f"with identical OHLC and volume — real data does not "
                     f"repeat all five numbers exactly {shift_s // 3600}h "
                     f"later") if pairs else
                    f"no identical {shift_s}s-apart duplicates"}


def shift_direction(grid_reports: list[dict]) -> dict:
    """Which copy is the corrupt one — MEASURED, not assumed. Off-grid
    residues tell us whether the bad run stamped bars LATE (+) or EARLY
    (-). Mixed evidence returns UNKNOWN and the caller must not purge
    twins on a guess."""
    deltas = {r["residue_delta_s"] for rep in grid_reports
              for r in rep.get("offgrid", []) if rep.get("decisive")}
    if not deltas:
        return {"direction": "UNKNOWN", "deltas": [],
                "note": "no decisive off-grid evidence — the direction of "
                        "the error cannot be measured, so twins must not be "
                        "purged by assumption"}
    if len(deltas) > 1:
        return {"direction": "MIXED", "deltas": sorted(deltas),
                "note": "off-grid bars disagree about the shift — more than "
                        "one bad offset may be present; investigate before "
                        "deleting anything"}
    delta = deltas.pop()
    return {"direction": "LATE" if delta > 0 else "EARLY", "deltas": [delta],
            "note": f"corrupt bars are stamped {abs(delta)}s "
                    f"{'later' if delta > 0 else 'earlier'} than the truth, "
                    f"so the {'later' if delta > 0 else 'earlier'} copy of "
                    f"each twin is the one to delete"}


BROKER_TZ_NAME = broker_clock.NAME     # New York + 7 h — the broker's own rule


def expected_residues(tf: str) -> dict:
    """Where bars LAND under correct per-bar conversion, per season.

    This is the forecast the rebuild plan needs, and it exposes a trap
    that pure grid arithmetic hides: on 4h the correct WINTER residue
    (7200s) is the same slot a summer bar shifted +1h occupies. Purging
    "off-grid" rows at any point in a rebuild therefore deletes bars a
    correct run either needs or has already written."""
    from datetime import datetime, timezone

    period = PERIOD_S.get(tf, 0)
    if not period:
        return {"tf": tf, "summer": None, "winter": None}
    res = {}
    for label, day in (("summer", datetime(2026, 6, 15)),
                       ("winter", datetime(2026, 1, 15))):
        # server midnight, as MT5 hands it back: a value whose UTC
        # rendering is the wall clock
        wall = int(day.replace(tzinfo=timezone.utc).timestamp())
        res[label] = broker_clock.wall_to_utc(wall) % period
    return {"tf": tf, "period": period, **res}


def rebuild_forecast(db: Session, symbols: list[str], tfs: list[str]) -> list:
    """For each series: what the grid SHOULD be per season, what it is,
    and which corrected slots already hold rows. Answers "what will a
    correct rebuild actually do to this table?" before anyone runs one."""
    out = []
    for symbol in symbols:
        for tf in tfs:
            exp = expected_residues(tf)
            if exp.get("summer") is None:
                continue
            sc = season_check(db, symbol, tf)
            obs_s = (max(sc["summer_residues"], key=sc["summer_residues"].get)
                     if sc["summer_residues"] else None)
            obs_w = (max(sc["winter_residues"], key=sc["winter_residues"].get)
                     if sc["winter_residues"] else None)
            occupied = sc["winter_residues"].get(exp["winter"], 0) + \
                sc["summer_residues"].get(exp["winter"], 0)
            notes = []
            if obs_w is not None and obs_w != exp["winter"]:
                notes.append(
                    f"winter bars will MOVE {obs_w}s -> {exp['winter']}s, so "
                    f"the {sc['winter_residues'].get(obs_w, 0)} rows at the "
                    f"old residue become orphans a correct run never "
                    f"overwrites")
            if exp["winter"] != exp["summer"] and occupied:
                notes.append(
                    f"the corrected winter slot ({exp['winter']}s) ALREADY "
                    f"holds {occupied} row(s) — some are last night's "
                    f"shifted copies. A rebuild overwrites the winter ones "
                    f"and leaves the summer ones behind, so deleting by "
                    f"residue before or after would hit real bars")
            depth = depth_status(db, symbol, tf)
            if not depth["safe"]:
                notes.append(f"DEPTH {depth['state']}: {depth['note']}")
            out.append({"symbol": symbol, "tf": tf,
                        "expected": {"summer": exp["summer"],
                                     "winter": exp["winter"]},
                        "observed": {"summer": obs_s, "winter": obs_w},
                        "depth": depth, "notes": notes})
    return out


def audit(db: Session, symbols: list[str], tfs: list[str] | None = None,
          shift_s: int = DEFAULT_SHIFT_S) -> dict:
    """The whole report. Read-only: it deletes nothing and decides
    nothing — it hands back ids and the arithmetic behind them."""
    tfs = tfs or ["1m", "15m", "1h", "4h", "1d"]
    grids = [grid_check(db, s, tf) for s in symbols for tf in tfs]
    twins = [twin_check(db, s, tf, shift_s) for s in symbols for tf in tfs]
    seasons = [season_check(db, s, tf) for s in symbols for tf in tfs]
    direction = shift_direction(grids)

    offgrid_ids = [r["id"] for g in grids if g["state"] == "OFFGRID_FOUND"
                   for r in g["offgrid"]]
    twin_ids: list[int] = []
    if direction["direction"] == "LATE":
        twin_ids = [p["later_id"] for t in twins for p in t["pairs"]]
    elif direction["direction"] == "EARLY":
        twin_ids = [p["earlier_id"] for t in twins for p in t["pairs"]]

    candidates = sorted(set(offgrid_ids) | set(twin_ids))
    # The id window the corrupt run occupied. Ids are monotonic with
    # insertion, so this brackets the run — but rows inside it are NOT
    # automatically corrupt (the live 60s cycle was inserting good bars
    # at the same time), which is exactly why nothing here purges by
    # window. It is reported so a human can size the orphan problem.
    window = {}
    if candidates:
        lo, hi = min(candidates), max(candidates)
        inside = (db.query(Candle).filter(Candle.id >= lo, Candle.id <= hi)
                  .count())
        window = {"first_id": lo, "last_id": hi, "rows_inside": inside,
                  "flagged_inside": len(candidates),
                  "unflagged_inside": inside - len(candidates),
                  "note": "rows in this id range that are NOT flagged are "
                          "ambiguous: some are good bars the live cycle "
                          "wrote during the bad run, some may be orphaned "
                          "shifted bars whose correct twin was never "
                          "stored. This tool refuses to guess between them "
                          "— re-backfill the affected symbol/tf instead."}
    # Which writers produced the off-grid rows? A season-aware writer and
    # a scalar writer in the same table produce exactly this picture with
    # nothing corrupt at all, and `source` tells them apart for free.
    offgrid_sources: Counter = Counter()
    offgrid_seasons: Counter = Counter()
    SOURCE_SAMPLE = 5000
    sampled = sorted(set(offgrid_ids))[:SOURCE_SAMPLE]
    source_sample_note = ""
    if len(set(offgrid_ids)) > SOURCE_SAMPLE:
        source_sample_note = (
            f"SAMPLE ONLY: the breakdown below covers the {SOURCE_SAMPLE} "
            f"lowest ids of {len(set(offgrid_ids))} off-grid rows, so the "
            f"counts are not the whole picture")
    if offgrid_ids:
        for row in (db.query(Candle).filter(Candle.id.in_(sampled)).all()):
            offgrid_sources[row.source or "(none)"] += 1
            season = is_summer(row.ts)
            offgrid_seasons["summer" if season else
                            "winter" if season is False else
                            "near-switch"] += 1

    # THE PURGE GATE. Deleting rows on grid evidence is only defensible
    # once the seasonal question has been answered for this dataset, and
    # the answer lives in `seasons` above.
    blocks = []
    if direction["direction"] == "MIXED":
        blocks.append("more than one bad offset is present (" +
                      ", ".join(f"{d:+d}s" for d in direction["deltas"]) +
                      ") — episodes must be separated before any deletion")
    # SEASON_AWARE stopped being a blocker in v4.47: the grid test now
    # checks each season against its own grid, so an off-grid row in a
    # season-aware series is off BOTH grids and genuinely provable.
    bad_seasons = [s for s in seasons
                   if s["state"] in ("SCALAR_SUSPECTED", "MIXED_GRIDS")]
    if bad_seasons:
        blocks.append(
            "the DST question is live here: " +
            "; ".join(f"{s['symbol']} {s['tf']} {s['state']}"
                      for s in bad_seasons[:6]) +
            ". Under the broker's two seasons a correct series has TWO grids and a "
            "scalar-converted one has a single wrong grid, so off-grid "
            "is not proof of corruption until this is resolved")
    if offgrid_seasons and len(offgrid_seasons) > 1:
        blocks.append(
            "off-grid rows span seasons (" +
            ", ".join(f"{k}={v}" for k, v in offgrid_seasons.most_common()) +
            ") — check whether they correlate with winter/summer before "
            "deleting; correct other-season bars look exactly like this")

    # THE BLOCK LIVES IN THE DATA, NOT IN THE CLI. If any question above
    # is unanswered, `provable_ids` is EMPTY and the ids stay parked in
    # `candidate_ids`. A report that says "blocked" while still handing
    # out a delete list is an accident waiting for a tired operator.
    provable = [] if blocks else candidates

    return {"symbols": symbols, "tfs": tfs, "shift_s": shift_s,
            "grids": grids, "twins": twins, "seasons": seasons,
            "direction": direction,
            "offgrid_ids": sorted(set(offgrid_ids)),
            "twin_ids": sorted(set(twin_ids)),
            "offgrid_sources": dict(offgrid_sources.most_common()),
            "source_sample_note": source_sample_note,
            "rebuild_forecast": rebuild_forecast(db, symbols, tfs),
            "offgrid_seasons": dict(offgrid_seasons.most_common()),
            "candidate_ids": candidates,
            "provable_ids": provable, "id_window": window,
            "purge_block": blocks,
            "verdict": ("CORRUPTION FOUND" if provable else
                        f"BLOCKED — {len(candidates)} candidate row(s), none "
                        f"safe to delete until the questions below are "
                        f"answered" if blocks and candidates else
                        "NO PROVABLE CORRUPTION")}


# A probe older than this is not evidence about today's terminal — the
# Max-bars setting may have changed, or the history may have rolled off.
DEPTH_PROBE_MAX_AGE_H = 24
# A dump smaller than this is not a dump of thousands of candle rows.
MIN_DUMP_BYTES = 4096
# How much of the dump to scan looking for the symbol, in bytes.
DUMP_SCAN_BYTES = 64 * 1024 * 1024


def depth_status(db: Session, symbol: str, tf: str) -> dict:
    """Can MT5 give back at least what the table holds?

    THE ONE FAILURE WITH NO UNDO. A wrong timestamp can be recomputed; a
    deleted bar the terminal will not serve again is gone. We already
    know the ceiling is real — XAUUSD 1d answered 0 bars with
    `Terminal: Call failed` at a 5000-bar request — while the table
    holds 11,375 SILVER dailies and 8,960 BTC dailies going back to
    2011. The platform cannot ask MetaTrader anything, so this reads
    the agent's recorded probe and refuses on absence exactly as it
    refuses on a bad answer."""
    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == tf).count())
    probe = (db.query(FeedDepthProbe)
             .filter(FeedDepthProbe.symbol == symbol, FeedDepthProbe.tf == tf)
             .order_by(FeedDepthProbe.created_at.desc()).first())
    base = {"symbol": symbol, "tf": tf, "stored_rows": rows,
            "probe": None, "state": "NO_PROBE", "safe": False,
            "note": (f"no depth probe recorded for {symbol} {tf}. The "
                     f"platform cannot ask MT5 how far back it will serve, "
                     f"so it cannot know whether these {rows} rows are "
                     f"recoverable. Run  python mt5_reporter.py depth  on "
                     f"the Windows box first.")}
    if probe is None:
        return base

    age_h = (utcnow() - aware(probe.created_at)).total_seconds() / 3600
    info = {"requested": probe.requested, "returned": probe.returned,
            "oldest_ts": aware(probe.oldest_ts) if probe.oldest_ts else None,
            "age_h": round(age_h, 1), "error": probe.error,
            "source": probe.source}
    if age_h > DEPTH_PROBE_MAX_AGE_H:
        return {**base, "probe": info, "state": "PROBE_STALE",
                "note": (f"the only depth probe for {symbol} {tf} is "
                         f"{age_h:.0f}h old. Max-bars can be changed and "
                         f"history rolls off, so a stale probe is not "
                         f"evidence about today's terminal — re-run it")}
    if probe.error:
        return {**base, "probe": info, "state": "PROBE_ERROR",
                "note": f"the probe itself failed: {probe.error}"}
    if probe.returned < rows and probe.requested and \
            probe.returned >= probe.requested:
        # v4.49 — A CENSORED PROBE MEASURES THE REQUEST, NOT THE TERMINAL.
        # Observed 2026-08-21: probes asked for 20,000 and got exactly
        # 20,000 while the table held 20,171, and the gate cried
        # TOO_SHALLOW — "wiping would destroy 171 bars" — when the real
        # answer was "nobody asked MT5 for more than 20,000". A probe
        # that returns its full request proves only "at least N". Saying
        # a series is unrecoverable on that basis is exactly the kind of
        # confident wrong number this whole module exists to prevent.
        return {**base, "probe": info, "state": "PROBE_CENSORED",
                "shortfall": rows - probe.returned,
                "note": (f"the probe asked for {probe.requested} bars and "
                         f"got exactly {probe.returned} — it hit the REQUEST "
                         f"limit, so it measured our own ceiling, not the "
                         f"terminal's. The table holds {rows}. Nothing is "
                         f"proven either way: re-run the probe with "
                         f"BB_DEPTH_PROBE_BARS above {rows} and read it "
                         f"again")}
    if probe.returned < rows:
        # A shortfall is not automatically a loss. The table also holds
        # rows we intend to DELETE, and MT5 was never going to return
        # those. GOLD 1d, measured 2026-08-21: 7,684 stored, 201 off-grid,
        # 7,483 served — 7684 − 201 = 7483 EXACTLY. Every legitimate bar
        # is recoverable and the entire gap is the corruption. So say
        # that, rather than refusing with a number that looks like data
        # loss when it is the opposite.
        shortfall = rows - probe.returned
        grid = grid_check(db, symbol, tf)
        flagged = len(grid["offgrid"]) if grid["decisive"] else 0
        out = {**base, "probe": info, "shortfall": shortfall,
               "flagged_rows": flagged, "legit_rows": rows - flagged}
        if flagged and shortfall <= flagged:
            # THE INDEPENDENT WITNESS. If the flagged rows were legitimate
            # other-season bars, the true series would be `rows` long and
            # the terminal would serve about that many. When it serves
            # EXACTLY rows-flagged, the broker does not have them because
            # they were never bars — and that is MT5 answering the DST
            # question without any grid reasoning at all. Measured on all
            # four 1d series on 2026-08-21: exact, to the row.
            exact = probe.returned == (rows - flagged)
            extra = (". The terminal's own count matches the legitimate "
                     "rows EXACTLY, which is independent confirmation — "
                     "not a grid argument — that the flagged rows are "
                     "surplus rather than other-season history"
                     if exact else "")
            return {**out, "state": "SHORTFALL_IS_FLAGGED",
                    "exact_match": exact,
                    "note": (f"MT5 returned {probe.returned} bars against "
                             f"{rows} stored — short by {shortfall}. But "
                             f"{flagged} of the stored rows are provably "
                             f"off-grid, so the legitimate count is "
                             f"{rows - flagged} and the terminal covers it. "
                             f"The gap IS the corruption, not lost "
                             f"history{extra}. Still refused by default; "
                             f"pass accept_shortfall / "
                             f"--accept-depth-shortfall once a human has "
                             f"read this line")}
        return {**out, "state": "TOO_SHALLOW",
                "note": (f"MT5 returned {probe.returned} bars but the table "
                         f"holds {rows}, of which only {flagged} are provably "
                         f"bad. Wiping would destroy at least "
                         f"{shortfall - flagged} legitimate bar(s) the "
                         f"terminal will NOT give back — permanently, with "
                         f"no fix. If the probe hit the terminal's ceiling, "
                         f"raise Tools > Options > Charts > Max bars in "
                         f"chart and re-probe; if the oldest bar it returned "
                         f"is simply where this symbol's history begins, "
                         f"then the missing bars do not exist at the broker "
                         f"and a wipe cannot be undone")}
    return {**base, "probe": info, "state": "DEEP_ENOUGH", "safe": True,
            "note": (f"MT5 served {probe.returned} bars {age_h:.0f}h ago "
                     f"against {rows} stored — the rebuild can replace what "
                     f"a wipe removes")}


def _dump_covers(dump_path: str, symbol: str) -> tuple[bool, str]:
    """Is there a real backup, and does it actually mention this symbol?
    'A file exists' is not a backup; this is the cheap version of
    checking that the right thing was dumped."""
    import os

    if not dump_path:
        return False, ("no dump path given. Take a pg_dump of these rows "
                       "FIRST and keep it until the re-audit reads clean")
    if not os.path.isfile(dump_path):
        return False, (
            f"dump file not found: {dump_path}. NOTE this code runs INSIDE "
            f"the app container — a path that exists on the host is not "
            f"visible here unless it is mounted. docker-compose mounts the "
            f"repo's ./backups directory at /backups (read-only), so write "
            f"the dump there and pass --dump-file /backups/<name>.sql")
    size = os.path.getsize(dump_path)
    if size < MIN_DUMP_BYTES:
        return False, (f"dump file is only {size} bytes — that is not a dump "
                       f"of thousands of candle rows")
    needle = symbol.encode()
    scanned = 0
    with open(dump_path, "rb") as fh:
        while scanned < DUMP_SCAN_BYTES:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            if needle in chunk:
                return True, f"{dump_path} ({size} bytes) mentions {symbol}"
            scanned += len(chunk)
            fh.seek(-min(len(needle), len(chunk)), 1)   # spans chunk edges
    return False, (f"{dump_path} exists but {symbol} does not appear in the "
                   f"first {min(scanned, DUMP_SCAN_BYTES)} bytes — is this "
                   f"the dump of the right table?")


def wipe_series(db: Session, symbol: str, tf: str, dry_run: bool = True,
                dump_path: str = "", accept_shortfall: bool = False,
                force_rebuilt: bool = False) -> dict:
    """Delete one symbol+timeframe ENTIRELY, so a corrected run can
    rewrite it from scratch.

    THIS, NOT A PURGE, IS WHAT THE REBUILD NEEDS — and the arithmetic
    says why. Under correct per-bar conversion a 4h winter bar belongs
    at residue 7200s, which is exactly where a summer bar shifted +1h is
    sitting today. So during a rebuild: the corrected winter bars
    overwrite some corrupt copies, the summer copies survive as orphans,
    and every old scalar winter bar is stranded at a residue nothing
    will ever overwrite. Three populations, one table, no rule that
    separates them. Wiping the series first is the only sequence that
    ends with one clean population.

    Refuses a blank symbol or timeframe: there is no "wipe everything"
    path here, by construction."""
    if not symbol or not tf:
        raise ValueError("wipe_series needs an explicit symbol AND timeframe "
                         "— there is no sweep-everything mode")
    q = db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
    n = q.count()

    # TWO PROOFS BEFORE ANY DELETION, both demanded by the bot box and
    # both about the same thing: a deleted bar MT5 will not re-serve is
    # gone for good. Blockers are computed even for a dry run, so the
    # dry run tells you whether the real one would be allowed.
    depth = depth_status(db, symbol, tf)
    dump_ok, dump_note = _dump_covers(dump_path, symbol)
    blocks = []
    # THE RE-PASTED COMMAND GUARD (v4.47, added the day it happened): on
    # 2026-08-21 the wipe command was run a second time from shell
    # history, minutes after the rebuild, and deleted 7,483 freshly
    # corrected rows. A series showing the two-grid seasonal shape with
    # nothing off-grid and no twins looks exactly like a series that was
    # JUST rebuilt with the fixed writer — wiping it again is almost
    # always an accident, so it needs its own explicit flag.
    if not force_rebuilt:
        sc = season_check(db, symbol, tf)
        g = grid_check(db, symbol, tf)
        tw = twin_check(db, symbol, tf)
        if (sc["state"] == "SEASON_AWARE" and g["state"] == "CLEAN"
                and not tw["pairs"]):
            blocks.append(
                "LOOKS FRESHLY REBUILT — this series already shows two "
                "seasonal grids with nothing off-grid and no twins, which "
                "is what the corrected writer produces. Wiping it again is "
                "usually a re-pasted command (it deleted 7,483 fresh GOLD "
                "1d rows on 2026-08-21). Pass --wipe-rebuilt if you truly "
                "mean to wipe it anyway")
    if not dump_ok:
        blocks.append(f"NO VERIFIED BACKUP — {dump_note}")
    # The override is NARROW on purpose: it clears the one case where the
    # arithmetic shows the shortfall is entirely rows we are deleting. It
    # is not a way past TOO_SHALLOW, where real bars would be lost.
    depth_ok = depth["safe"] or (
        accept_shortfall and depth["state"] == "SHORTFALL_IS_FLAGGED")
    if not depth_ok:
        blocks.append(f"DEPTH NOT PROVEN ({depth['state']}) — {depth['note']}")

    out = {"symbol": symbol, "tf": tf, "rows": n, "deleted": 0,
           "dry_run": dry_run, "depth": depth, "dump_note": dump_note,
           "blocked": blocks}
    if blocks:
        if dry_run:
            return out
        raise PermissionError(
            "refusing to wipe " + f"{symbol} {tf} ({n} rows): "
            + " | ".join(blocks))
    if dry_run:
        return out
    q.delete(synchronize_session=False)
    db.commit()
    return {**out, "deleted": n}


# ── v5.215 — THE PROOF A REPAIR NEEDS: IS THIS WRONG-STAMP ROW A COPY? ──
#
# After the broker's clock was understood (v5.213) and the bot side
# back-filled 4h and 1d for thirteen instruments on the corrected reporter
# (2026-11-21, 211,493 bars), every series holds its bars on the right
# stamp AND, beside them, the old rows on a wrong one: an hour early
# (winter bars converted with the summer offset), an hour late (the gap
# weeks through Europe/Athens, and the 2026-08-20 incident), or two to
# three hours late (written with no offset at all).
#
# A wrong-stamp row may be removed ONLY when it is proven to be a copy:
#   - its stamp is off the grid the broker's clock gives: by season where
#     the season is decided, and within two hours of a clock change (where
#     it is not) by the rule itself — is this a stamp the corrected
#     reporter writes? (v5.216; until then such rows were left unjudged);
#   - a row exists at one of the four distances a wrong offset produces,
#     that row IS on the right grid, and all FIVE values are identical.
# Then the bar loses nothing: the same five numbers stay, on the stamp
# the best-known rule gives. A row with no such partner, or whose partner
# holds another value, is LEFT and named — never judged here.
#
# 4h and 1d only. On 1h and below a one-hour shift lands on another bar's
# slot, so "off the grid" does not exist and this proof cannot tell a late
# bar from a right one. It refuses those timeframes rather than guess.
#
# This function only READS. The deletion is `purge_ids`, with the ids
# this function proved — it never selects its own victims.
COPY_SHIFTS_S = (3600, -3600, -7200, -10800)
COPY_PROOF_TFS = ("4h", "1d")
_FIVE = ("open", "high", "low", "close", "volume")


# v5.221 — WHAT MAY STAND IN FOR "THE SAME BAR". The default is unchanged: five identical values. Two wider
# rules exist for ONE named series at a time, on Shyam's word (DXY, 2026-11-22: "please finish this also"),
# because DXY's wrong-stamp rows have a right-stamp partner that holds the same prices and another tick
# count (43 rows), or another open or low as well (4 daily rows):
#   prices   the partner holds the same open, high, low and close; the volume may differ
#   partner  a right-stamp partner EXISTS; whatever it holds, the slot keeps a bar. The wrong-stamp row is
#            SUPERSEDED, not a copy: both rows' values are returned so they are printed before anything goes.
# A row with NO partner is never removable under any rule.
COPY_RULES = ("five", "prices", "partner")


def copy_proof(db: Session, symbol: str, tf: str, rule: str = "five") -> dict:
    """Every wrong-stamp row of one series, sorted into: a proven copy
    (its id is returned), a row whose partner holds another value, a row
    with no partner. Reads only."""
    if rule not in COPY_RULES:
        raise ValueError(f"copy_proof rule must be one of {', '.join(COPY_RULES)} (got {rule!r})")
    if not symbol or not tf:
        raise ValueError("copy_proof needs an explicit symbol AND timeframe "
                         "— there is no sweep-everything mode")
    if tf not in COPY_PROOF_TFS:
        raise ValueError(f"copy_proof reads {' and '.join(COPY_PROOF_TFS)} only: on {tf} a one-hour shift "
                         f"lands on another bar's slot, and a late bar cannot be told from a right one")
    from collections import Counter

    rows = _rows(db, symbol, tf)
    period, exp = PERIOD_S[tf], expected_residues(tf)
    by_ts = {_epoch(r.ts): r for r in rows}

    def season_of(e):
        word = is_summer(by_ts[e].ts)
        return None if word is None else ("summer" if word else "winter")

    def on_rule_grid(e):
        # v5.216 — BESIDE A CLOCK CHANGE the season is undecided, so the residue test
        # cannot speak. The rule itself still can: a stamp is one the corrected reporter
        # writes iff its server wall clock is a bar boundary AND converting that wall
        # clock back gives the same instant (the second pass through the hour that
        # occurs twice fails this, as it fails in the reporter).
        from datetime import datetime, timezone

        wall = e + broker_clock.offset_s(datetime.fromtimestamp(e, tz=timezone.utc))
        return wall % period == 0 and broker_clock.wall_to_utc(wall) == e

    def on_grid(e):
        word = season_of(e)
        return on_rule_grid(e) if word is None else e % period == exp[word]

    def five(r):
        return (r.open, r.high, r.low, r.close, float(r.volume or 0))

    right = undecided = 0
    copies, kinds, differs, examples, superseded = [], Counter(), Counter(), [], []
    for e, r in by_ts.items():
        word = season_of(e)
        if on_grid(e):
            right += 1
            continue
        beside = word is None
        label = f"{'beside a clock change' if beside else word} at {e % period}"
        partners = [(d, by_ts[e + d]) for d in COPY_SHIFTS_S if (e + d) in by_ts and on_grid(e + d)]
        same = [d for d, p in partners if five(p) == five(r)]
        if same:
            copies.append(r.id)
            kinds[f"{label}: COPY of the bar {same[0]:+d}s away"] += 1
            continue
        if rule != "five" and partners:
            same_px = [d for d, p in partners if five(p)[:4] == five(r)[:4]]
            if same_px:
                copies.append(r.id)
                kinds[f"{label}: SAME PRICES as the bar {same_px[0]:+d}s away, another volume (rule {rule})"] += 1
                continue
            if rule == "partner":
                d, p = partners[0]
                which = "+".join(name for name, a, b in zip(_FIVE, five(r), five(p)) if a != b)
                copies.append(r.id)
                kinds[f"{label}: SUPERSEDED by the bar {d:+d}s away, which holds another {which.upper()} "
                      f"(rule partner)"] += 1
                superseded.append({"ts": r.ts, "removed": five(r), "kept_ts": p.ts, "kept": five(p), "differs": which})
                continue
        if beside:
            undecided += 1          # beside a clock change AND not a proven copy: left
        if partners:
            p = partners[0][1]
            which = "+".join(name for name, a, b in zip(_FIVE, five(r), five(p)) if a != b)
            differs[which] += 1
            kinds[f"{label}: PARTNER HAS ANOTHER {which.upper()}"] += 1
        else:
            kinds[f"{label}: NO PARTNER"] += 1
        if len(examples) < 5:
            examples.append({"ts": r.ts, "close": r.close, "partner": bool(partners)})
    wrong = sum(kinds.values())
    left = wrong - len(copies)
    return {"symbol": symbol, "tf": tf, "rows": len(rows), "right": right, "undecided": undecided,
            "wrong": wrong, "copies": copies, "not_copy": left, "kinds": dict(sorted(kinds.items())),
            "differs": dict(differs), "examples": examples, "calendar": BROKER_TZ_NAME,
            "rule": rule, "superseded": superseded,
            "state": ("CLEAN" if wrong == 0 else "ALL_COPIES" if left == 0 else "SOME_NOT_COPIES")}


# ── v5.221 — a series left under a RAW BROKER NAME beside the platform's own ──────────────────────
#
# On 2026-11-10 a back-fill ran before its receiver knew three broker names (BNBUSD, DE40, DOTUSD): about
# 97,000 bars landed under the raw names. 5.199 then folded those names into BNB, GER40 and DOT, the
# back-fill ran again, and the raw-name rows have been dead copies since — no page reads them, but anything
# that lists distinct symbols shows three instruments that do not exist.
#
# WHAT MAKES A RAW-NAME ROW REMOVABLE. The ingest must fold the raw name into the canonical one TODAY
# (`canonical_symbol`), so the row can never be written again; and the canonical series must hold THE SAME
# BAR: the same timestamp and five identical values — or, on 1d and 4h only, the same five values one hour
# away, which is where the candle repair of 21–22 November left the bar after it removed the late stamp.
# A raw-name row whose bar the canonical series does not hold is the ONLY copy of that bar: it is never
# removed here, it is counted and named.
RAW_SHIFTS_S = (3600, -3600)
# v5.222 — THE ONLY COPY OF A BAR IS MOVED, NOT DELETED. The dry run on the box (2026-11-22) left 163 raw-name
# rows: every one the oldest hour of a fine-timeframe series, because the canonical back-fill ran about an
# hour after the raw one with the same depth. They are real bars of the same instrument that the canonical
# series lacks. `movable` names the ones that may take the canonical name:
#   * the canonical series has no bar on that stamp (so nothing is overwritten and the key stays unique);
#   * NOT on 1d or 4h — there a lone row may be a late-stamp bar, and the candle repair decides those;
#   * stamped while the OLD reporter's calendar (Europe) and the broker's (New York + 7 h) agreed. In the
#     weeks between the two clock changes the old stamp is an hour late, and a late bar on a fine timeframe
#     cannot be told from a right one — such a row is left under the raw name and named.
OLD_REPORTER_TZ = "Europe/Athens"


def stamp_is_calendar_safe(ts) -> bool:
    """True when the reporter that wrote before 1.12.0 and the broker's real clock give this instant the same
    offset — outside the gap weeks. Anything undecided is not safe."""
    from datetime import timezone as _tz
    from zoneinfo import ZoneInfo

    try:
        at = ts if ts.tzinfo else ts.replace(tzinfo=_tz.utc)
        old = int(at.astimezone(ZoneInfo(OLD_REPORTER_TZ)).utcoffset().total_seconds())
        return old == int(broker_clock.offset_s(at))
    except Exception:                                 # noqa: BLE001 — undecided is never "safe"
        return False


def raw_name_proof(db: Session, raw: str, canonical: str, rule: str = "five") -> dict:
    """Per timeframe: how many rows under `raw` are copies of a bar the `canonical` series holds, and the
    ids of those. Reads only. rule "prices" also accepts a canonical bar with the same four prices and
    another volume; there is no wider rule here."""
    from collections import Counter

    from app.routers.webhooks import canonical_symbol

    raw, canonical = (raw or "").strip().upper(), (canonical or "").strip().upper()
    if rule not in ("five", "prices"):
        raise ValueError("raw_name_proof rule must be five or prices")
    if not raw or not canonical or raw == canonical:
        raise ValueError("raw_name_proof needs a raw name and a different canonical name")
    folds = canonical_symbol(raw)
    if folds != canonical:
        return {"raw": raw, "canonical": canonical, "refused": (
            f"the ingest folds {raw} into {folds}, not {canonical} — "
            + ("it is not an alias at all, so rows can still arrive under it" if folds == raw else
               "name the series it really folds into")), "tfs": [], "ids": []}

    def cols(symbol, tf):
        return (db.query(Candle.id, Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close, Candle.volume)
                .filter(Candle.symbol == symbol, Candle.tf == tf).all())

    def five(r):
        return (r[2], r[3], r[4], r[5], float(r[6] or 0))

    ids, tfs, movable = [], [], []
    for (tf,) in db.query(Candle.tf).filter(Candle.symbol == raw).distinct().order_by(Candle.tf).all():
        canon = {_epoch(r[1]): five(r) for r in cols(canonical, tf)}
        kinds, only, n, can_move = Counter(), [], 0, 0
        for r in cols(raw, tf):
            n += 1
            e, v = _epoch(r[1]), five(r)
            here = canon.get(e)
            if here == v:
                kinds["copy (same stamp, five values)"] += 1
                ids.append(r[0])
            elif here is not None and rule == "prices" and here[:4] == v[:4]:
                kinds["same prices, another volume (rule prices)"] += 1
                ids.append(r[0])
            elif tf in COPY_PROOF_TFS and any(canon.get(e + d) == v for d in RAW_SHIFTS_S):
                kinds["copy of the bar one hour away (the repaired stamp)"] += 1
                ids.append(r[0])
            elif here is not None:
                which = "+".join(name for name, a, b in zip(_FIVE, v, here) if a != b)
                kinds[f"LEFT — the canonical bar holds another {which.upper()}"] += 1
            else:
                kinds["LEFT — ONLY UNDER THE RAW NAME (the canonical series has no such bar)"] += 1
                if len(only) < 3:
                    only.append(r[1])
                if tf not in COPY_PROOF_TFS and stamp_is_calendar_safe(r[1]):
                    movable.append(r[0])
                    can_move += 1
        removable = sum(v for k, v in kinds.items() if not k.startswith("LEFT"))
        tfs.append({"tf": tf, "rows": n, "canonical_rows": len(canon), "removable": removable,
                    "left": n - removable, "kinds": dict(sorted(kinds.items())), "only_examples": only,
                    "movable": can_move})
    return {"raw": raw, "canonical": canonical, "refused": "", "rule": rule, "tfs": tfs, "ids": ids,
            "movable": movable, "rows": sum(t["rows"] for t in tfs), "left": sum(t["left"] for t in tfs)}


def move_to_canonical(db: Session, ids: list[int], canonical: str) -> int:
    """Give exactly these rows the canonical name. Takes ids the proof produced (`movable`): rows that are
    the only copy of their bar and whose stamp the canonical series does not hold. If a stamp has been
    taken since the proof ran, the unique key refuses the whole batch and NOTHING is moved."""
    from sqlalchemy.exc import IntegrityError

    if not ids:
        return 0
    try:
        n = (db.query(Candle).filter(Candle.id.in_(list(ids)))
             .update({Candle.symbol: canonical}, synchronize_session=False))
        db.commit()
        return n
    except IntegrityError:
        db.rollback()
        return 0


def purge_ids(db: Session, ids: list[int]) -> int:
    """Delete exactly these rows. Takes ids the report produced — it
    never selects its own victims."""
    if not ids:
        return 0
    n = (db.query(Candle).filter(Candle.id.in_(list(ids)))
         .delete(synchronize_session=False))
    db.commit()
    return n
