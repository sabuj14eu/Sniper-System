"""🎛️ Trade Desk — ask any asset for its levels, on demand (v3.19).

The user's problem: the Autonomous Bot's levels appear on scheduled pages
and are easy to miss. This service answers "what are the nearest levels
for THIS asset, right now?" for any tracked symbol, in two horizons:

    INTRADAY  15m — the SAME auto-v1 candidate every other lane sees
                    (composed from the frozen DecisionSnapshot, never
                    recomputed here, so the desk can never disagree with
                    /three-lane about the same instant)
    SWING     4h  — the SAME disclosed rules applied to the higher
                    timeframe (engine swing-v1), for position-style setups

Constitutional position, unchanged: both lanes are PAPER RESEARCH. They
are not production plans, never become READY, never reach an executor.
The validated production plan remains planner.build_plan alone, and it is
shown beside these so the two can never be confused.

Every level is a stored structural level or fixed ATR arithmetic — the
desk invents nothing, and a stale feed produces NO levels (Freshness Law).
"""
from __future__ import annotations

from app.services.lane_words import V2_LANE_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.models.user import utcnow
from app.services.autonomous import MIN_RR, SL_ATR
from app.services.bar_clock import bar_age
from app.services.market_time import (TF_MINUTES, aware, closed_only,
                                      market_reference_time)
from app.services.precision import px_round
from app.services.read_cache import ttl_cache as _ttl_cache
from app.services.scanner import STALE_BARS, atr, structure_state

SWING_TF = "4h"
SWING_VERSION = "swing-v1"
SWING_LOOKBACK = 40      # bars used for the structural high/low
MIN_BARS = 60            # below this the structure read is not trustworthy

# The four horizons the desk answers for. Same disclosed rules everywhere —
# only the timeframe and the structural lookback change, so a "scalp" is
# never a different strategy, just a nearer structure (v3.20).
# 5m candles are not stored today, so SCALP reads 15m with a short lookback
# and says so; if a 5m feed ever arrives this table is the only edit.
HORIZONS = [
    {"key": "scalp", "label": "⚡ Scalp", "tf": "15m", "lookback": 12,
     "engine": "scalp-v1", "about": "~3h of structure — nearest levels, fastest decay"},
    {"key": "session", "label": "🕐 Session", "tf": "1h", "lookback": 24,
     "engine": "session-v1", "about": "~1 trading day of structure — hold through a session"},
    {"key": "swing", "label": "🟪 Swing", "tf": "4h", "lookback": SWING_LOOKBACK,
     "engine": SWING_VERSION, "about": "~1 week of structure — position horizon"},
]
MIN_BARS_BY_TF = {"5m": 60, "15m": 60, "1h": 60, "4h": 60}

# How close price must be to call an entry "reachable now" — in ATR, so it
# scales with the instrument instead of a fake universal pip distance.
AT_ZONE_ATR = 0.25
NEAR_ATR = 1.0


def distance_note(last: float | None, entry: float | None,
                  atr_val: float | None, order_type: str = "") -> dict:
    """How far price is from the entry, in ATR and percent — and, v4.36,
    WHICH SIDE it is on.

    Caught on the live desk: a BUY LIMIT at 4472.83 with price at 4532.51
    rendered "FAR · 4.32 ATR away · more than 3 ATR away — not a today
    setup" directly beside "TRIGGERED (position open)". Both statements
    came from the same card and they contradict each other.

    The cause is that `abs()` throws away the side. For a limit, the same
    magnitude means opposite things: price 4 ATR SHORT of the entry has
    not reached it and may never; price 4 ATR BEYOND it has already blown
    through — the limit filled, or is now stranded behind the market.
    "Not a today setup" is right for the first and nonsense for the
    second.

    NOTE for the evidence table: this is the LIVE display only.
    `LaneObservation.entry_dist_atr` is measured at decision time, when a
    limit's side is fixed by its direction, so `fill_rate_by_distance`
    is unaffected by this and its buckets are not contaminated.
    """
    if last is None or entry is None or not atr_val:
        return {"state": "UNKNOWN", "atr_away": None, "pct_away": None,
                "beyond": None, "side": "UNKNOWN", "side_note": "",
                "note": "no price or ATR — distance unknown"}
    diff = abs(last - entry)
    a = round(diff / atr_val, 2)
    pct = round(diff / last * 100, 3) if last else None
    ot = (order_type or "").upper()

    # ── v5.17: PASSED STOPPED MEANING "PASS" — AND IT WAS BACKWARDS ──
    #
    # v4.36 added a state called PASSED for "the limit is behind the
    # market". Two things were wrong with it and Shyam hit both.
    #
    # FIRST, the word. The check row rendered "✗ Entry reachable: PASSED
    # · 4.56 ATR away" beside "WATCH ONLY — not reachable now". PASSED
    # reads as a verdict of pass; it was meant as "passed BY". A word
    # that means the opposite of what its row concludes cannot stay.
    #
    # SECOND, and worse, the side test was inverted for its own stated
    # purpose. A BUY LIMIT sits BELOW the market by construction and
    # fills when price falls TO it, so price ABOVE a buy limit is the
    # NORMAL, still-pending state of every pullback setup this desk
    # generates — not a limit "behind the market". The old test flagged
    # exactly that normal case, which is why every lane in every paste
    # said PASSED and why AT ZONE / NEAR / APPROACHING / FAR — the
    # vocabulary the desk legend documents — was almost never reachable:
    # PASSED swallowed everything past 0.25 ATR.
    #
    # The distance state is now ONLY the disclosed distance vocabulary.
    # Which side price sits on is a SEPARATE field, because it answers a
    # separate question, and it is stated in fill terms:
    #   PENDING  — price is on the side the limit waits from
    #   THROUGH  — price has traded past the level; it would have filled
    # And the honest limit: from price alone this module CANNOT know
    # whether a limit actually filled — that is a broker fact (V7_FACT),
    # not an arithmetic one — so it no longer claims to.
    side, side_note = "NOT_APPLICABLE", ""
    if "LIMIT" in ot:
        # Fill mechanics, stated once: a BUY LIMIT sits BELOW the market
        # and fills when price falls TO it; a SELL LIMIT sits ABOVE and
        # fills when price rises to it. So price BELOW a buy limit is
        # the traded-through case, and price ABOVE it is the ordinary
        # awaiting-a-pullback case every lane here generates. The lane's
        # own invalidation text — "before the limit fills" — says the
        # same thing, and used to sit on a card labelled PASSED.
        through = (last < entry) if "BUY" in ot else (last > entry)
        side = "THROUGH" if through else "AWAITING"
        side_note = (
            "price has traded through this level — the limit would have "
            "filled" if through else
            f"price is on the side this {ot.lower()} fills FROM — the "
            f"level is still ahead of the market")

    if a <= AT_ZONE_ATR:
        state, note = "AT ZONE", "price is sitting at the level right now"
    elif a <= NEAR_ATR:
        state, note = "NEAR", "within 1 ATR — could be reached this session"
    elif a <= 3:
        state, note = "APPROACHING", "1-3 ATR away — likely needs a pullback"
    else:
        state, note = "FAR", "more than 3 ATR away — not a today setup"
    # v4.36's protection, kept and made honest. That finding was a card
    # reading "not a today setup" beside "TRIGGERED (position open)".
    # The cause is real: this distance is measured to the ENTRY LEVEL
    # and says nothing about whether an order at that level ever filled
    # — which is a broker fact (V7_FACT), not an arithmetic one. v4.36
    # tried to infer the fill from which side price was on; it cannot be
    # inferred, so the caveat is stated instead of guessed.
    if "LIMIT" in ot and state in ("APPROACHING", "FAR"):
        note += (" — measured to the ENTRY LEVEL only; whether an order "
                 "there already filled is a broker fact this distance "
                 "cannot see")
    return {"state": state, "atr_away": a, "pct_away": pct,
            # `beyond` kept for append-only compatibility, now carrying
            # the traded-through meaning rather than its inverse.
            "beyond": side == "THROUGH",
            "side": side, "side_note": side_note, "note": note}


def _rules(structure, r_high, r_low, atr_val, symbol):
    """The auto-v1 setup arithmetic, shared by both horizons so the swing
    lane can never drift from the intraday one."""
    if structure == "HH/HL":
        entry = r_low
        return ("BUY", "BUY LIMIT", entry, entry - SL_ATR * atr_val,
                r_high, r_high + atr_val)
    if structure == "LH/LL":
        entry = r_high
        return ("SELL", "SELL LIMIT", entry, entry + SL_ATR * atr_val,
                r_low, r_low - atr_val)
    return (None, None, None, None, None, None)


def tf_candidate(db: Session, symbol: str, tf: str = SWING_TF,
                 lookback: int = SWING_LOOKBACK,
                 engine: str = SWING_VERSION) -> dict:
    """One horizon's structural pullback candidate. IDENTICAL rules at every
    timeframe (v3.20) — only the bar size and the structural lookback move,
    so a scalp is a nearer structure, never a different strategy. WAIT with
    explicit reason codes whenever a gate fails; never a manufactured entry."""
    now = utcnow()
    base = {"engine": engine, "symbol": symbol, "tf": tf,
            "lookback": lookback, "ts": now.isoformat()}
    rows = (db.query(Candle).filter(Candle.symbol == symbol,
                                    Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(max(240, lookback * 6)).all())
    rows.reverse()
    rows = closed_only(rows, tf)                # a forming bar never counts
    MIN_BARS_TF = MIN_BARS_BY_TF.get(tf, MIN_BARS)
    if len(rows) < MIN_BARS_TF:
        return {**base, "decision": "WAIT", "reasons": ["NO_HISTORY"],
                "note": f"only {len(rows)} closed {tf} bars stored — "
                        f"{MIN_BARS_TF} needed before structure is trustworthy"}

    last_bar = rows[-1]
    # v5.17 — ONE bar-age computation, both anchors, shared with every
    # other consumer on the page (bar-clock-v1). `age_min` keeps its
    # exact historical value and meaning — minutes since the bar's OPEN,
    # on the market clock — so the freshness gate below is byte-for-byte
    # the decision it always was.
    _bc = bar_age(last_bar.ts, tf, market_reference_time(symbol, now),
                  stale_bars=STALE_BARS)
    age_min = _bc["gate_age_min"]
    fresh = age_min <= TF_MINUTES[tf] * STALE_BARS
    atr_val = atr(rows)
    structure = structure_state(rows)
    window = rows[-lookback:]
    r_high = px_round(max(c.high for c in window), symbol)
    r_low = px_round(min(c.low for c in window), symbol)
    last = last_bar.close

    reasons = []
    # v5.157 — RETIRED is a human fact (engineering.RETIRED_SYMBOLS, with
    # its date and evidence). A lane on a retired instrument's last bars
    # printed SELL LMT 108.465 on US10Y seven weeks after the contract
    # ended; levels are never manufactured on an instrument that no
    # longer exists. Named first, beside DATA_STALE, which is also true.
    from app.services.engineering import is_retired as _is_retired

    retired = _is_retired(symbol)
    if retired:
        reasons.append("INSTRUMENT_RETIRED")
    if not fresh:
        reasons.append("DATA_STALE")
    if not atr_val:
        reasons.append("NO_ATR")
    if structure not in ("HH/HL", "LH/LL"):
        # v5.25 — STRUCTURE_MIXED names a MEASURED mixed read; an
        # unmeasured one is STRUCTURE_UNKNOWN. Same gate, two words.
        from app.services.structure import reason_for

        reasons.append(reason_for(structure))
    common = {**base, "structure": structure, "atr": round(atr_val, 5) if atr_val else None,
              "recent_high": r_high, "recent_low": r_low,
              "last_close": px_round(last, symbol), "bars": len(rows),
              "age_min": age_min, "bar_clock": _bc,
              # v5.17 — the lane's reference price, NAMED. The Swing
              # lane divided by 2392.64 while the desk header read
              # 2382.97, and printed the number with nothing saying what
              # it was. It is this lane's own last CLOSED bar on its own
              # timeframe, which is deliberate — numerator, denominator
              # and ATR must come from one snapshot or the ratio is a
              # blend of two moments — but "deliberate" is not the same
              # as "obvious", so it now says so on the page.
              "ref_price": px_round(last, symbol),
              "ref_note": (f"this lane's own last CLOSED {tf} bar "
                           f"({_bc['span']}) — the ATR below is from the "
                           f"same bars, so the ratio comes from one "
                           f"snapshot"),
              # v5.25 — ATR VINTAGE: the closed bar the ATR was measured
              # through, named, so "4.96 ATR" can never be an old level
              # re-divided by a newer ATR without the page saying so.
              "atr_tf": tf, "atr_vintage_ts": _bc.get("open_ts"),
              "atr_vintage_close_ts": _bc.get("close_ts"),
              "atr_vintage": _bc.get("span"),
              "freshness": "LIVE" if fresh else "STALE",
              "retired": ({"since": retired[0], "why": retired[1]} if retired else None)}
    if reasons:
        return {**common, "decision": "WAIT", "reasons": reasons}

    direction, order_type, entry, sl, tp1, tp2 = _rules(
        structure, r_high, r_low, atr_val, symbol)
    risk = abs(entry - sl)
    rr1 = round(abs(tp1 - entry) / risk, 2) if risk else None
    if not rr1 or rr1 < MIN_RR:
        return {**common, "decision": "WAIT", "reasons": ["RR_TOO_LOW"],
                "rr1": rr1}
    # v4.52 (order item 3): distance at decision time, from THIS lane's
    # own close and ATR — numerator and denominator from one snapshot by
    # construction (all three numbers come from the same `rows`). The
    # auto-v1 lane has stored this since v3.21; the tf lanes now match.
    entry_dist_atr = (round(abs(last - entry) / atr_val, 2)
                      if last is not None and atr_val else None)
    return {**common, "decision": direction, "order_type": order_type,
            "entry_dist_atr": entry_dist_atr,
            "entry": px_round(entry, symbol), "sl": px_round(sl, symbol),
            "tp1": px_round(tp1, symbol), "tp2": px_round(tp2, symbol),
            "rr1": rr1, "rr2": round(abs(tp2 - entry) / risk, 2) if risk else None,
            "why": f"{structure} pullback on {tf}: {order_type} at the "
                   f"{lookback}-bar structural level, SL {SL_ATR} ATR beyond "
                   f"it, TP at the opposite structural level",
            "distance": distance_note(last, entry, atr_val, order_type)}


@_ttl_cache(60)
def _setup_class_rounds(db: Session) -> dict:
    """{(structure, side): [auto_r, ...]} over every EVALUATED round of the comparison lab, in row order.

    v5.255 — WHY THIS EXISTS. `setup_class_history` loaded every evaluated `decision_records` row as a full
    ORM object and filtered it in Python, and `desk_view` asked it once per lane that held a setup: the box's
    profile of 6 Dec 2026 shows three calls and 3.4 s on one Trade Desk load, for three numbers out of one
    table. Two columns are read here, once, and grouped; a worker keeps the answer for 60 seconds (the table
    changes when a round is evaluated, at most once a sweep — `read_cache`'s own argument). Bypassed under
    pytest like every `ttl_cache`. A round whose `auto_r` is NULL is left out, exactly as before."""
    from app.models.trading import DecisionRecord

    out: dict = {}
    for call, r in (db.query(DecisionRecord.auto_call, DecisionRecord.auto_r)
                    .filter(DecisionRecord.evaluated_at.isnot(None)).all()):
        if r is None:
            continue
        c = call or {}
        try:
            out.setdefault((c.get("structure"), c.get("decision")), []).append(r)
        except TypeError:                        # a list or dict where a word should be: it matched nothing before
            continue
    return out


def setup_class_history(db: Session, structure: str, direction: str) -> dict:
    """What this exact setup class has actually DONE, from evaluated
    records. UNKNOWN at n=0 — the desk never implies an edge it has not
    measured (Evidence Law)."""
    from app.services.stats import sample_verdict

    key = f"{structure}-{direction}"
    # v5.255 — the rounds are read ONCE and grouped (`_setup_class_rounds`), not once per lane. The same
    # rows, the same order, the same sum: only the number of reads changed.
    try:
        rs = list(_setup_class_rounds(db).get((structure, direction), ()))
    except TypeError:                            # an unhashable structure can equal no stored round
        rs = []
    n = len(rs)
    return {"key": key, "n": n,
            "expectancy": round(sum(rs) / n, 2) if n else None,
            "verdict": sample_verdict(n),
            # v5.202 — the population, NAMED (append-only keys). This number
            # was printed on every lane as that lane's own history; it is one
            # engine's rounds in another table. See `lane_history`.
            "engine": LAB_ENGINE, "population": LAB_POPULATION}


# ── v5.202 — A LANE'S HISTORY IS ITS OWN ENGINE'S HISTORY ───────────────
#
# Found by the bot side reading Shyam's desk on 2026-11-18: the Session
# (1h) lane printed "Measured history: LH/LL-SELL: n=99 · +0.02R". That
# number is `setup_class_history` above — `DecisionRecord.auto_r`, the
# auto-v1 15m rounds of the AI comparison lab, every symbol pooled, keyed
# by structure and side only. `desk_view` handed it to all four lanes, so
# the Scalp, Session and Swing lanes each showed another engine's number
# as their own. And it was not display-only, which is the half the report
# missed: `validity` picks UNPROVEN or PLAUSIBLE from that row's n, so a
# 4h lane read "PLAUSIBLE — conditions hold, sample exists" on the
# strength of 15m rounds it never produced.
#
# The per-engine truth has existed since v4.0 in `lane_observations`: one
# row per (symbol, engine, closed bar), resolved by the frozen
# `lane-resolve-v1`. So each lane now reads ITS OWN engine there. The cell
# is the same one every other table uses (resolved FILLS only: TP1 / SL /
# TIMEOUT with an R), most specific first — engine × symbol × structure ×
# side — and backs off to all symbols when the symbol's own cell is under
# the Evidence Law floor, saying which level answered. Nothing is pooled
# across engines, ever: their horizons differ (scalp 12h → swing 120h).
#
# What did NOT change: no gate, no threshold (the floor is still 20), no
# lane decision, no level, nothing recorded. The lab number is still in
# the payload under the `history` key with its population named; it is
# simply no longer called the lane's own. PAPER LANES ARE A HYPOTHESIS
# GENERATOR, NEVER A GATE AUTHORITY — the cell says so.
LAB_ENGINE = "auto-v1"
LAB_POPULATION = ("auto-v1 15m rounds of the AI comparison lab (decision_records.auto_r), "
                  "all symbols pooled, keyed by structure and side only")
LANE_HISTORY_RULE = "lane-history-v2"     # v1 until 5.210: v2 never pools a single stock
LANE_HISTORY_FLOOR = 20


def lane_history(db: Session, engine: str, symbol: str, structure: str,
                 direction: str) -> dict:
    """What THIS engine's own paper candidates of this setup class have done.
    UNKNOWN at n=0 — never an edge that was not measured. Never raises on an
    empty table; every branch returns the same keys.

    v5.206 — reads the shared `lane-cells` snapshot, never the table: on the
    box eight of these cost 22.7 s of one page (`services/lane_cells`).
    `state` says whether the cells are loaded. COMPUTING is not n=0: a cell
    that is not loaded yet says so, and no verdict is drawn from it."""
    from app.services import lane_cells
    from app.services.stats import sample_verdict

    key = f"{structure}-{direction}"
    base = {"rule": LANE_HISTORY_RULE, "key": key, "engine": engine, "symbol": symbol,
            "population": (f"this lane's own engine: resolved paper fills in lane_observations "
                           f"({engine}, lane-resolve-v1: TP1 / SL / TIMEOUT)"),
            "authority": "PAPER — a hypothesis generator, never a gate authority"}
    snap = lane_cells.read(db)
    if snap is None:
        st = lane_cells.status()
        word = st.get("state") or "COLD"
        return {**base, "state": word, "cells_age_s": None,
                "level": (f"{engine} × {symbol} × {key} — history cells {word}"
                          + (f" ({st['error']})" if st.get("error") else
                             ": computed off the page, ready within a minute of a restart")),
                "backed_off": False, "symbol_n": 0, "n": 0, "expectancy": None, "expectancy_r": None,
                "sd": None, "wins": 0, "losses": 0, "verdict": sample_verdict(0)}
    group = (snap.get("cells") or {}).get(lane_cells.cell_key(engine, structure, direction)) or {}
    own_part = group.get(symbol)
    own_n = own_part[0] if own_part else 0
    pooled_n = sum(p[0] for p in group.values())
    # v5.211 (lane-history-v2) — A SINGLE STOCK IS NEVER POOLED. The all-symbols
    # cell is FX, metals, indices and crypto: instruments with sessions, not an
    # exchange bell. Borrowing their depth for AAPL (one year of dailies) or ANT
    # (seventeen days when it was added) would print a number that is not that
    # asset's and never was. Its cell is its own; under the floor it reads
    # UNKNOWN and says how many fills it holds.
    from app.services.market_time import is_single_stock

    never_pool = is_single_stock(symbol)
    if own_n >= LANE_HISTORY_FLOOR or pooled_n == 0 or pooled_n == own_n or never_pool:
        parts, backed_off = ([own_part] if own_part else []), False
        level = f"{engine} × {symbol} × {key}" + (
            f" — n={own_n}, under {LANE_HISTORY_FLOOR}; a single stock is never pooled with other assets"
            if never_pool and own_n < LANE_HISTORY_FLOOR else "")
    else:
        parts = list(group.values())
        level = (f"{engine} × all symbols × {key} — the {symbol} cell holds "
                 f"n={own_n}, under {LANE_HISTORY_FLOOR}")
        backed_off = True
    sp = lane_cells.stats(parts)
    n = sp["n"]
    # v5.212 — the cell's word comes from its age, not from the snapshot's scheduling word
    return {**base, "state": lane_cells.cell_state(snap.get("snap_age_s")), "cells_age_s": snap.get("snap_age_s"),
            "level": level, "backed_off": backed_off, "symbol_n": own_n,
            "n": n,
            "expectancy": round(sp["mean"], 2) if n else None,
            "expectancy_r": round(sp["mean"], 3) if n else None,
            "sd": round(sp["sd"], 3) if sp["sd"] is not None else None,
            "wins": sp["wins"], "losses": sp["losses"],
            "verdict": sample_verdict(n)}


# ── v5.214 — THE SAME CELL COUNTED BY PLANS (lane-cells-v2) ─────────────
#
# `lane_history` above counts every resolved BAR. A lane holds one plan
# across consecutive bars, so its n is bars and the interval behind its v2
# word is too narrow (services/lane_cells, the v5.214 note). This is the
# same cell counted by PLANS, with a floor on the number of days the plans
# were born on. It is a SECOND reading beside the first: `lane_history`,
# its keys and its numbers are unchanged (append-only), so nothing that
# reads them changes meaning, and a reader that wants the honest count
# reads this one and says so. PAPER evidence; nothing gates on it.
LANE_PLANS_RULE = "lane-history-v3"


def lane_history_plans(db: Session, engine: str, symbol: str, structure: str,
                       direction: str) -> dict:
    """One history cell counted by plans. Same pooling rule as `lane_history`
    (own cell at 20 or more plans, else all symbols; a single stock is never
    pooled). `verdict` is evidence-verdict-v2 on the plans, held at UNKNOWN
    while the plans were born on fewer than `days_floor` distinct days.
    Never raises on an empty table; every branch returns the same keys."""
    from app.services import lane_cells
    from app.services.market_time import is_single_stock
    from app.services.verdict import ICON_V2, TONE_V2, UNKNOWN, evidence_verdict_v2

    key = f"{structure}-{direction}"
    floor_d = lane_cells.DAYS_FLOOR
    base = {"rule": LANE_PLANS_RULE, "cells_rule": lane_cells.RULE_V2, "unit": "plans", "key": key,
            "engine": engine, "symbol": symbol, "days_floor": floor_d,
            "population": (f"this lane's own engine: resolved paper fills in lane_observations ({engine}), "
                           f"ONE result per plan — a plan is one entry level in this cell and its first "
                           f"resolved fill speaks"),
            "authority": "PAPER — a hypothesis generator, never a gate authority"}
    snap = lane_cells.read_plans(db)
    if snap is None:
        word = lane_cells.plans_status().get("state") or "COLD"
        return {**base, "state": word, "cells_age_s": None, "level": f"{engine} × {symbol} × {key} — plan cells {word}",
                "backed_off": False, "symbol_n": 0, "n": 0, "bars_n": 0, "days": 0, "expectancy_r": None,
                "sd": None, "wins": 0, "losses": 0, "lo_r": None, "hi_r": None,
                "verdict": evidence_verdict_v2(None, None, 0)}
    group = (snap.get("cells") or {}).get(lane_cells.cell_key(engine, structure, direction)) or {}
    own_part = group.get(symbol)
    own_n = own_part[0] if own_part else 0
    pooled_n = sum(p[0] for p in group.values())
    never_pool = is_single_stock(symbol)
    if own_n >= LANE_HISTORY_FLOOR or pooled_n == 0 or pooled_n == own_n or never_pool:
        parts, backed_off = ([own_part] if own_part else []), False
        level = f"{engine} × {symbol} × {key}"
    else:
        parts, backed_off = list(group.values()), True
        level = f"{engine} × all symbols × {key} — the {symbol} cell holds {own_n} plan(s), under {LANE_HISTORY_FLOOR}"
    sp = lane_cells.plan_stats(parts)
    n, days = sp["n"], sp["days"]
    v = evidence_verdict_v2(sp["mean"], sp["sd"], n)
    if n >= LANE_HISTORY_FLOOR and days < floor_d:
        v = {**v, "verdict": UNKNOWN, "icon": ICON_V2[UNKNOWN], "tone": TONE_V2[UNKNOWN], "ok": None,
             "held_by": "days floor",
             "why": (f"{n} plans, but born on only {days} day(s) — under the floor of {floor_d} days: results "
                     f"from one stretch of market are not independent observations")}
    return {**base, "state": lane_cells.cell_state(snap.get("snap_age_s")), "cells_age_s": snap.get("snap_age_s"),
            "level": level, "backed_off": backed_off, "symbol_n": own_n,
            "n": n, "bars_n": sp["bars"], "days": days,
            "expectancy_r": round(sp["mean"], 3) if n else None,
            "sd": round(sp["sd"], 3) if sp["sd"] is not None else None,
            "wins": sp["wins"], "losses": sp["losses"], "lo_r": v["lo_r"], "hi_r": v["hi_r"],
            "verdict": v}


def plans_sentence(p: dict | None) -> str:
    """One line for a page or a WHY row: the plan count beside the bar count."""
    if not p:
        return ""
    if p.get("state") in ("COMPUTING", "COLD", "FAILED"):
        return f"by plans ({p['cells_rule']}): not loaded yet"
    if not p.get("n"):
        return f"by plans ({p['cells_rule']}): no resolved plan yet"
    v = p["verdict"]
    return (f"by plans ({p['cells_rule']}): {v['verdict']} {v['icon']} — {p['n']} plan(s) on {p['days']} day(s), "
            f"standing for {p['bars_n']} bar(s)"
            + (f", mean {p['expectancy_r']:+.3f}R" if p.get("expectancy_r") is not None else "")
            + f" ({v['why']})")


def history_verdicts(h: dict | None) -> tuple[dict, dict | None]:
    """(v1, v2) for one history cell — the ONE place both words are derived
    from a cell, so the WHY row on a lane and the verdict board under the
    lanes can never print different words for the same numbers.

    v1 reads the 2-dp expectancy the page prints (rendered == computed, the
    v5.25 rule, unchanged). v2 needs the spread; a cell that carries none
    (`sd` absent) has no interval and v2 is None — never v1's word under
    v2's name."""
    from app.services.verdict import evidence_verdict, evidence_verdict_v2

    h = h or {}
    n = h.get("n") or 0
    v1 = evidence_verdict(h.get("expectancy"), n)
    v2 = (evidence_verdict_v2(h.get("expectancy_r", h.get("expectancy")), h.get("sd"), n)
          if "sd" in h else None)
    return v1, v2


# ── v5.203 — THE VERDICT BOARD: V1 BESIDE V2, FOR EVERY LANE, ALWAYS ────
#
# Shyam, 2026-11-19, looking at GOLD's desk: three lanes said WAIT and one
# held a setup, so the only place v2 could be seen was the last line of one
# card's WHY block — "verdict CANNOT SEPARATE ? … · v1 beside it: POSITIVE ✓".
# "I want to see v2 card … so make new box."
#
# The WHY row exists only while a lane holds a BUY or a SELL, and shows one
# setup class. This board is the same cells for ALL FOUR engines and BOTH
# setup classes of the asset on the page, whether or not any lane holds a
# setup right now: n, expectancy, the 90% interval, v2's word, v1's word
# beside it, and what changed between them. It is `lane_history` and
# `history_verdicts` and nothing else — no new population, no new rule, no
# new threshold — so the board's row for a lane's current setup IS that
# lane's Measured history row (tested).
#
# WHAT IT IS NOT. It compares two WORDS on the same numbers. It does not
# say which rule performs better: that would need the outcomes that
# followed each word, scored out of sample, and nothing has collected
# those yet. The board says so on its face. PAPER evidence throughout: a
# hypothesis generator, never a gate authority; nothing reads this board.
VERDICT_BOARD_RULE = "verdict-board-v1"
SETUP_CLASSES = (("HH/HL", "BUY"), ("LH/LL", "SELL"))
BOARD_ENGINES = (("scalp-v1", "⚡ Scalp", "15m"), ("auto-v1", "🟩 Intraday", "15m"),
                 ("session-v1", "🕐 Session", "1h"), ("swing-v1", "🟪 Swing", "4h"))
_BOARD_TONE = {"good": "text-emerald-400", "bad": "text-rose-400", "unknown": "text-slate-400"}


# v5.248 (FIVE_CHECKS 2026-12-02 item 3) — THE LANES DO NOT SHARE GATES, AND THE BOARD NOW SAYS SO.
# The board puts four engines in one table. They are not one rule at four sizes: auto-v1 reads the frozen
# DecisionSnapshot and waits on HIGH news and on a bias that contradicts the setup; the three timeframe lanes
# (tf_candidate) have neither gate, have a 60-bar history floor and a retired-instrument gate auto-v1 lacks,
# and every lane reads a different bar window. So each row's population was admitted by different rules.
# The reason codes below are each engine's WAIT codes, declared once; tests/test_lane_gates_disclosure.py
# compares them with the codes in the engines' own source, so the disclosure cannot drift from the code.
# Display only. No gate is added, removed or moved by this table.
GATE_MEANING = {
    "DATA_STALE": "the newest closed bar is too old",
    "NEWS_HIGH": "news risk is HIGH",
    "NO_LEVELS": "no ATR or no window high / low in the snapshot",
    "NO_ATR": "no ATR on the lane's timeframe",
    "NO_HISTORY": f"under {MIN_BARS} closed bars on the lane's timeframe",
    "INSTRUMENT_RETIRED": "the instrument is retired",
    "STRUCTURE_MIXED": "structure measured and not HH/HL or LH/LL",
    "STRUCTURE_UNKNOWN": "structure not measured",
    "BIAS_CONFLICT": "the validated bias contradicts the setup's side",
    "RR_TOO_LOW": f"R:R to TP1 under {MIN_RR}",
}
AUTO_GATES = ("DATA_STALE", "NEWS_HIGH", "NO_LEVELS", "STRUCTURE_MIXED", "STRUCTURE_UNKNOWN",
              "BIAS_CONFLICT", "RR_TOO_LOW")
TF_GATES = ("NO_HISTORY", "INSTRUMENT_RETIRED", "DATA_STALE", "NO_ATR", "STRUCTURE_MIXED",
            "STRUCTURE_UNKNOWN", "RR_TOO_LOW")


def lane_gates() -> dict:
    """Which gates and which bar window each board engine has, from the constants the engines read."""
    from app.services.lane_words import AUTO_TF, AUTO_WINDOW

    by_engine = {h["engine"]: h for h in HORIZONS}
    lanes = []
    for engine, label, _tf in BOARD_ENGINES:
        if engine == "auto-v1":
            tf, bars, gates = AUTO_TF, AUTO_WINDOW, AUTO_GATES
        else:
            tf, bars, gates = by_engine[engine]["tf"], by_engine[engine]["lookback"], TF_GATES
        lanes.append({"engine": engine, "label": label, "tf": tf, "window_bars": bars,
                      "window": f"{bars} × {tf}", "gates": list(gates)})
    only_auto = [g for g in AUTO_GATES if g not in TF_GATES]
    only_tf = [g for g in TF_GATES if g not in AUTO_GATES]
    return {
        "lanes": lanes, "only_auto": only_auto, "only_tf": only_tf,
        "shared": [g for g in AUTO_GATES if g in TF_GATES], "meaning": dict(GATE_MEANING),
        "note": ("The four lanes do not share gates, so these rows are unequal populations: a setup one lane "
                 "records is a setup another lane would have refused. Compare a lane with itself over time, "
                 "not one lane's row with another's."),
    }


def _board_change(v1: dict, v2: dict) -> tuple[str, str, str]:
    """(word, tone class, sentence): what v2 does to v1's word on one cell."""
    a, b = v1["verdict"], v2["verdict"]
    if a == "UNKNOWN" and b == "UNKNOWN":
        return ("UNDER THE FLOOR", "text-slate-500",
                f"n={v2['n']} is under {v2['floor']}: neither rule speaks — luck, not evidence")
    if a == b:
        return ("SAME WORD", "text-slate-300", f"both rules say {a}: the interval excludes zero")
    if b == "CANNOT SEPARATE":
        what = "tick" if a == "POSITIVE" else "cross"
        return (f"{what.upper()} WITHDRAWN", "text-amber-300",
                f"v1 gave a {what} on the sign of the mean; the interval contains zero, so v2 "
                f"gives none")
    return ("DIFFERENT WORD", "text-amber-300", f"v1 says {a}, v2 says {b}")


def verdict_board(db: Session, symbol: str, lanes: list | None = None) -> dict:
    """Every engine × setup class for one symbol, v1 beside v2. `lanes` is
    desk_view's own list: a lane holding a setup hands over the very cell
    its WHY row printed, so the two cannot differ by a row that resolved in
    between. Never raises on an empty table."""
    held: dict = {}
    for ln in lanes or []:
        c = ln.get("c") or {}
        if c.get("decision") in ("BUY", "SELL") and ln.get("own_history"):
            held[(c.get("engine"), c.get("structure"), c["decision"])] = ln["own_history"]
    rows = []
    for engine, label, tf in BOARD_ENGINES:
        for structure, direction in SETUP_CLASSES:
            current = (engine, structure, direction) in held
            h = held.get((engine, structure, direction)) or lane_history(db, engine, symbol, structure, direction)
            v1, v2 = history_verdicts(h)
            word, tone, why = _board_change(v1, v2)
            plans = lane_history_plans(db, engine, symbol, structure, direction)
            rows.append({
                "plans": plans, "plans_class": _BOARD_TONE[plans["verdict"]["tone"]],
                "plans_line": plans_sentence(plans),
                "engine": engine, "label": label, "tf": tf, "key": h["key"],
                "structure": structure, "direction": direction, "current": current,
                "n": h["n"], "symbol_n": h["symbol_n"], "backed_off": h["backed_off"], "level": h["level"],
                "expectancy_r": h["expectancy_r"], "sd": h["sd"], "wins": h["wins"], "losses": h["losses"],
                "lo_r": v2["lo_r"], "hi_r": v2["hi_r"],
                "v1": v1, "v2": v2,
                "cells_state": h.get("state") or "FRESH", "cells_age_s": h.get("cells_age_s"),
                "v1_class": _BOARD_TONE[v1["tone"]], "v2_class": _BOARD_TONE[v2["tone"]],
                "change": word, "change_class": tone, "change_why": why})
    measured = [r for r in rows if r["n"] >= LANE_HISTORY_FLOOR]
    states = {r["cells_state"] for r in rows}
    ready = not (states & {"COMPUTING", "COLD", "FAILED"})
    ages = [r["cells_age_s"] for r in rows if r["cells_age_s"] is not None]
    age_min = (max(ages) // 60) if ages else None
    stale = ready and "STALE" in states
    if not ready:
        cells_note = ("HISTORY CELLS NOT LOADED YET (" + ", ".join(sorted(states)) + ") — they are computed off the "
                      "page after a restart; every row below reads UNKNOWN until they land. Reload in a minute.")
    elif stale:
        cells_note = (f"HISTORY CELLS ARE {age_min} MIN OLD — the background refresh is behind (they refresh about "
                      "every 10 minutes and count as fresh for 30). The numbers below are the last ones computed.")
    else:
        cells_note = ((f"history cells computed {age_min} min ago" if age_min else "history cells computed just now")
                      + " off the page (lane-cells-v1); refreshed about every 10 minutes, fresh for 30")

    def count(rule, word):
        return sum(1 for r in rows if r[rule]["verdict"] == word)

    def pcount(word):
        return sum(1 for r in rows if r["plans"]["verdict"]["verdict"] == word)

    from app.services import lane_cells as _lc

    return {
        "rule": VERDICT_BOARD_RULE, "symbol": symbol, "rows": rows,
        "lane_gates": lane_gates(),          # v5.248 — which gates each lane has (append-only, display)
        "cells_ready": ready, "cells_stale": stale, "cells_note": cells_note,
        # v5.214 — the same cells counted by PLANS, beside the bar count (append-only)
        "plans": {"rule": LANE_PLANS_RULE, "cells_rule": _lc.RULE_V2, "days_floor": _lc.DAYS_FLOOR,
                  "positive": pcount("POSITIVE"), "negative": pcount("NEGATIVE"),
                  "cannot_separate": pcount("CANNOT SEPARATE"), "unknown": pcount("UNKNOWN"),
                  "note": (f"n, the interval and the V1 / V2 columns count every resolved BAR, and a lane holds "
                           f"one plan across several bars — so those words are an UPPER BOUND on confidence. "
                           f"The BY PLANS column counts each plan once (one entry level; its first resolved "
                           f"fill speaks) and speaks only when the plans were born on {_lc.DAYS_FLOOR} or more "
                           f"days. Read that column.")},
        "summary": {
            "cells": len(rows), "measured": len(measured), "under_floor": len(rows) - len(measured),
            "backed_off": sum(1 for r in rows if r["backed_off"]),
            "v1_positive": count("v1", "POSITIVE"), "v1_negative": count("v1", "NEGATIVE"),
            "v2_positive": count("v2", "POSITIVE"), "v2_negative": count("v2", "NEGATIVE"),
            "v2_cannot_separate": count("v2", "CANNOT SEPARATE"),
            "ticks_withdrawn": sum(1 for r in rows if r["change"] == "TICK WITHDRAWN"),
            "crosses_withdrawn": sum(1 for r in rows if r["change"] == "CROSS WITHDRAWN")},
        "rules": {"v1": "evidence-verdict-v1 — n ≥ 20 and the sign of the mean",
                  "v2": "evidence-verdict-v2 — n ≥ 20 and the 90% interval of the mean excludes zero",
                  "cell": f"{LANE_HISTORY_RULE} — each engine's own resolved paper fills, never pooled across engines"},
        "not": ("a comparison of two WORDS on the same numbers — not of which rule performs better; that "
                "needs the outcomes that followed each word, scored out of sample, and nothing has collected "
                "them yet"),
        "authority": ("PAPER — a hypothesis generator, never a gate authority; nothing reads this board, "
                      "and no lane decision, level or gate depends on it")}


# ── v5.202 — A WORD BESIDE DATA_STALE, NEVER A CHANGE TO THE GATE ───────
#
# Shyam's desk at 22:42 UTC on 2026-11-18: every GOLD lane said DATA_STALE.
# Gold was inside its broker's daily break (no bar 22:00–23:00 UTC), so the
# newest 15m bar was exactly where a correct feed leaves it. The lane gate
# ages a bar on `market_reference_time`, which knows ONE closure — the FX
# weekend. The engineering board stopped arguing with the same break in
# v5.135 by LEARNING each symbol's week from its own bars (feed-clock-v1);
# the lanes never read that clock.
#
# They still do not, as a gate. The engines are frozen: DATA_STALE is the
# same decision on the same clock, written into `lane_observations` as it
# always was. What a stale lane gains is a second, separate fact for the
# reader — is this silence the market's timetable, or the feed? — measured
# by the learned clock over OPEN minutes only:
#
#   SCHEDULED BREAK  the bar is inside its limit once the symbol's learned
#                    break hours are left out — the silence is the timetable
#   NOT A BREAK      still over the limit on open-market minutes — the feed
#                    was silent while its market was open
#   BREAK UNKNOWN    under 14 days of bars: no break can be believed yet
#                    (never inferred from silence — a dead feed cannot
#                    excuse itself by staying dead)
#
# It is computed here, in the VIEW, and never inside `tf_candidate`, so no
# recorded row and no engine output gains or loses a key.
STALE_CONTEXT_RULE = "stale-context-v1"
SCHEDULED_BREAK, NOT_A_BREAK, BREAK_UNKNOWN = "SCHEDULED BREAK", "NOT A BREAK", "BREAK UNKNOWN"


def stale_context(db: Session, symbol: str, bar_open, tf: str, now=None,
                  of: str = "this lane's own bars") -> dict | None:
    """The word beside DATA_STALE for one stale bar. None when there is no
    bar to judge. Never raises: a fault is a named state on the same keys."""
    from datetime import datetime as _dt

    from app.services import feed_clock

    if bar_open is None or tf not in TF_MINUTES:
        return None
    limit = TF_MINUTES[tf] * STALE_BARS
    base = {"rule": STALE_CONTEXT_RULE, "of": of, "tf": tf, "limit_min": limit,
            "gate": "unchanged — DATA_STALE is still decided on the calendar clock",
            "open_age_min": None, "clock": None}
    try:
        if isinstance(bar_open, str):
            bar_open = _dt.fromisoformat(bar_open)
        bar_open = aware(bar_open)
        now = aware(now) if now else utcnow()
        clock = feed_clock.learn(db, symbol, now)
        if not clock.get("valid"):
            return {**base, "word": BREAK_UNKNOWN, "clock": "calendar",
                    "note": (f"{symbol}'s break hours are not learned yet ({clock.get('days', 0)} day(s) "
                             f"of {feed_clock.LEARN_TF} bars in the last {feed_clock.LOOKBACK_DAYS}; "
                             f"{feed_clock.MIN_HISTORY_DAYS} needed) — the silence is not explained, "
                             "and is not assumed to be a break")}
        open_age = feed_clock.open_minutes_between(bar_open, now, clock["open_slots"], cap=limit)
        in_break_now = feed_clock.slot_of(now) in clock["closed_slots"]
        if open_age <= limit:
            return {**base, "word": SCHEDULED_BREAK, "clock": "learned", "open_age_min": open_age,
                    "in_break_now": in_break_now,
                    "note": (f"{open_age} open-market minutes since this {tf} bar opened (limit {limit}) — "
                             f"the rest of the silence falls in hours {symbol} has printed no "
                             f"{feed_clock.LEARN_TF} bar in for {clock.get('weeks', 0)} weeks "
                             f"({feed_clock.RULE}, learned from its own bars)"
                             + ("; the market is in that break now" if in_break_now else
                                "; the market has reopened and the next closed bar clears it"))}
        return {**base, "word": NOT_A_BREAK, "clock": "learned", "open_age_min": open_age,
                "in_break_now": in_break_now,
                "note": (f"more than {limit} open-market minutes have passed since this {tf} bar "
                         f"opened ({feed_clock.RULE}) — the feed was silent while {symbol} was open")}
    except Exception as exc:                     # noqa: BLE001 — a word, never a blank lane
        return {**base, "word": BREAK_UNKNOWN, "clock": "fault",
                "note": f"the feed clock could not be read: {type(exc).__name__}"}


def validity(c: dict, *, news: str | None = None, bias: str | None = None,
             history: dict | None = None, other: dict | None = None,
             plans: dict | None = None) -> dict:
    """WHY is this candidate valid — every condition stated as a check the
    user can audit, plus the honest warnings (v3.20).

    Locked wording rule: this NEVER says a trade is good. It reports which
    disclosed conditions hold, which are weak, and what is unmeasured. The
    strongest verdict available is PLAUSIBLE, and only when the setup has a
    measured history — otherwise UNPROVEN. R:R is explicitly refused as
    evidence of quality (v3.1 rule: R:R alone is never a rank)."""
    if not c or c.get("decision") not in ("BUY", "SELL"):
        return {"verdict": "NO SETUP", "checks": [], "warnings": []}
    d, checks, warnings = c["decision"], [], []
    struct = c.get("structure")
    dist = c.get("distance") or {}
    rr = c.get("rr1")

    with_trend = (struct == "HH/HL" and d == "BUY") or (struct == "LH/LL" and d == "SELL")
    # v3.22: say it in the DIRECTION'S own words — a SELL sells a bounce,
    # it does not "buy a pullback". Wording only; no rule changed.
    pull = ("buys a pullback (dip) INTO an uptrend" if d == "BUY"
            else "sells a bounce (rally) INTO a downtrend")
    checks.append({"ok": with_trend, "label": "With the structure",
                   "detail": f"{struct} + {d} — the entry {pull}"
                   if with_trend else f"{struct} vs {d} — against the read structure"})
    # v3.23: state the TOLERANCE. "LIVE, last bar 387m old" looked wrong
    # until you know a 4h lane stays LIVE for 3 bars (720m) — same
    # STALE_BARS rule every lane has always used.
    tf_lane = c.get("tf", "15m")
    tol = TF_MINUTES.get(tf_lane, 15) * STALE_BARS
    # v5.17 — the ONE bar-age phrasing (bar-clock-v1). This row used to
    # say "last bar 21m old" while the session panel above said "6m
    # since it CLOSED" about the SAME bar: two anchors, no labels. Both
    # anchors now, always, from one computation, with the one the gate
    # actually uses named. The threshold itself is untouched.
    bc = c.get("bar_clock") or {}
    feed = str(c.get("feed_freshness") or "LIVE").upper()
    feed_bad = feed in ("STALE", "UNKNOWN")
    checks.append({"ok": c.get("freshness") != "STALE" and not feed_bad,
                   "label": "Fresh data",
                   "detail": (f"symbol 15m feed {feed}"
                              + (f" ({c.get('feed_age_min')}m since bar open)"
                                 if c.get("feed_age_min") is not None else "")
                              + f" — a {tf_lane} lane cannot be fresher than the "
                                f"symbol's finest feed, whatever its own gate says; "
                              if feed_bad else "")
                             + f"{tf_lane} candles {c.get('freshness', 'LIVE')}"
                             + (f" — {bc['phrase']}" if bc.get("phrase")
                                and bc.get("open_ts") else
                                (f", last bar {c['age_min']}m old"
                                 if c.get("age_min") is not None else ""))
                             + f" — a {tf_lane} lane counts as LIVE while the last "
                               f"CLOSED bar is under {tol}m SINCE ITS OPEN "
                               f"({STALE_BARS} bars); that open anchor is the "
                               f"gate basis on every page"
                             # v5.202 — the learned clock's word, beside the
                             # gate and never inside it (see `stale_context`)
                             + (f" · {sc['word']} ({sc['of']}): {sc['note']}"
                                if (sc := c.get("stale_context")) and sc.get("word") else "")})
    if news is not None:
        # v5.25.3 — the lane gate reads the CALENDAR-WIDE risk (any asset),
        # not symbol_news; the row used to print "symbol news", which was
        # the wrong question's name on the right number. The gate itself
        # is unchanged (changing it is a decision, docs/OPEN_ITEMS.md).
        checks.append({"ok": news != "HIGH", "label": "News window",
                       "detail": f"calendar risk {news} (lane gate input: "
                                 f"calendar-wide, any asset)"
                                 + (" — HIGH blocks every lane" if news == "HIGH" else "")})
    if bias is not None:
        conflict = (bias == "bearish" and d == "BUY") or (bias == "bullish" and d == "SELL")
        checks.append({"ok": not conflict, "label": "Validated bias",
                       # v5.232 — one phrase, two facts (found by the Terminal window reading this source):
                       # "neutral/unavailable" said NEUTRAL and NO WORD in one breath. A bias with no word is
                       # not neutral (the Freshness Law). The check's `ok` is unchanged — this is its label.
                       "detail": f"bias {bias or 'has no word — NOT VALID, which is not neutral'}"
                                 + (" — CONFLICTS with this direction" if conflict
                                    else " — no conflict with this direction")})
    checks.append({"ok": bool(rr and rr >= MIN_RR), "label": "Risk:reward",
                   "detail": f"1:{rr} (minimum {MIN_RR}) — a ratio, NOT evidence of quality"})
    reachable = dist.get("state") in ("AT ZONE", "NEAR")
    # v5.17 — the row says its own verdict first. It used to read
    # "✗ Entry reachable: PASSED · 4.56 ATR away", where PASSED meant
    # "passed BY" and read as "pass" — a word that contradicted the ✗
    # beside it and the "WATCH ONLY" underneath it.
    checks.append({"ok": reachable, "label": "Entry reachable",
                   "detail": ("REACHABLE" if reachable else "NOT REACHABLE")
                             + f" · {dist.get('state', 'UNKNOWN')}"
                             + (f" · {dist['atr_away']} ATR away"
                                if dist.get("atr_away") is not None else "")
                             + (f" · limit {dist['side']}" if dist.get("side")
                                not in (None, "NOT_APPLICABLE", "UNKNOWN") else "")
                             + " — a limit that never fills is not a trade"})
    h = history or {}
    measured = bool(h.get("n"))
    # v5.25 — the ✓/✗ on this row is the EVIDENCE VERDICT (services/
    # verdict), derived from the expectancy: a negative expectancy can
    # never wear a tick. It used to mean "a sample exists", which is a
    # different question (still printed, as the sample-size word). The
    # lane verdict below never read this row as a hard check, so no
    # decision moves.
    # v5.202 — evidence-verdict-v2 BESIDE v1 (services/verdict). When the
    # history carries the spread of its results (`sd` — `lane_history`
    # does), the row's ✓/✗ follows the INTERVAL: +0.02R over n=99 was a
    # green tick on noise. v1 is still computed, still in the payload under
    # `verdict`, and printed beside v2 so the two answers can be compared.
    # A history that carries no spread has no interval and keeps v1's tick,
    # exactly as before. v5.203: both words come from `history_verdicts`,
    # the one function the verdict board under the lanes also calls.
    evd, evd2 = history_verdicts(h)
    if not measured:
        evd2 = None
    # v5.206 — the history cells come from a snapshot; before the first
    # compute after a restart they are COMPUTING, which is not "no history"
    cells_loaded = h.get("state") not in ("COMPUTING", "COLD", "FAILED")
    lead = evd2 or evd
    where = h.get("level") or h.get("key")
    checks.append({"ok": lead["ok"] if measured else None,
                   "label": "Measured history",
                   "verdict": evd,
                   "verdict_v2": evd2,
                   # v5.214 — the same cell counted by plans (lane-cells-v2). The ✓/✗ of this row
                   # still follows the bar count (unchanged, so recorded pages stay comparable);
                   # the plan word is printed beside it and is the one to read.
                   "verdict_plans": (plans or {}).get("verdict"),
                   "plans_line": plans_sentence(plans),
                   "population": h.get("population"),
                   "detail": (f"{where}: n={h['n']}"
                              + (f" · expectancy {h['expectancy']:+}R"
                                 if h.get("expectancy") is not None else
                                 " · expectancy not scored yet")
                              + f" · {h.get('verdict') or 'sample ok'}"
                              + (f" · verdict {evd2['verdict']} {evd2['icon']} ({evd2['why']})"
                                 f" · v1 beside it: {evd['verdict']} {evd['icon']} ({evd['why']})"
                                 if evd2 else
                                 f" · verdict {evd['verdict']} {evd['icon']} ({evd['why']})")
                              + (f" · population: {h['population']}" if h.get("population") else "")
                              + (f" · THIS COUNT IS PER BAR, an upper bound — {plans_sentence(plans)}"
                                 if plans else ""))
                   if measured else
                   f"{where}: NOT LOADED YET — reload in a minute; no verdict is drawn from an unloaded cell"
                   if not cells_loaded else
                   f"{where or 'this setup class'}: n=0 — HISTORICAL EDGE UNKNOWN, "
                   + ("this engine has no resolved fill of this setup class yet"
                      + (f" · population: {h['population']}" if h.get("population") else "")
                      if h.get("rule") == LANE_HISTORY_RULE else
                      "this platform has never scored this setup class yet")})
    # The comparison-lab number, on the ONE lane whose engine it counts,
    # labelled as another table. Never a tick: it is not this row's cell.
    if other and other.get("n"):
        checks.append({"ok": None, "label": "AI-lab rounds (another table)",
                       "detail": (f"{other.get('key')}: n={other['n']}"
                                  + (f" · expectancy {other['expectancy']:+}R"
                                     if other.get("expectancy") is not None else "")
                                  + f" · {other.get('population', '')} — shown for reference; "
                                    "the row above is this lane's own cell")})

    if dist.get("state") == "FAR":
        warnings.append("The entry is more than 3 ATR away: price must travel a long "
                        "way before this even fills, and the setup may be invalid by then.")
    if rr and rr >= 4 and dist.get("state") in ("FAR", "APPROACHING"):
        warnings.append(f"R:R 1:{rr} is INFLATED BY DISTANCE — the rule puts entry at one "
                        "end of the range and TP at the other, so a far entry mechanically "
                        "produces a big ratio. It is not a sign of a better trade.")
    if not measured:
        warnings.append("No outcome sample for this setup class yet — treat the levels as a "
                        "hypothesis to observe, not an edge to size up.")

    hard_ok = all(chk["ok"] for chk in checks if chk["ok"] is not None
                  and chk["label"] in ("With the structure", "Fresh data",
                                       "News window", "Validated bias", "Risk:reward"))
    if not hard_ok:
        verdict = "CONDITIONS NOT MET"
    elif not reachable:
        verdict = "WATCH ONLY — not reachable now"
    elif not cells_loaded:
        verdict = "UNPROVEN — conditions hold, measured history not loaded yet"
    elif not measured or h["n"] < 20:
        verdict = "UNPROVEN — conditions hold, no measured history"
    else:
        verdict = "PLAUSIBLE — conditions hold, sample exists"
    return {"verdict": verdict, "checks": checks, "warnings": warnings}


# Splitting a sample three ways turns a thin sample into an invisible
# one. A cut below this floor is reported as CANNOT SEPARATE, never as a
# finding (Evidence Law: n<20 is luck).
SPLIT_FLOOR = 20

# v4.52 (order item 5): every label carries its unit and its bounds —
# the far bucket is ">3 ATR", never a bare "3 ATR" that reads as a value.
DIST_BUCKETS = [(0.0, 0.5, "≤0.5 ATR"), (0.5, 1.0, "0.5–1 ATR"),
                (1.0, 1.5, "1–1.5 ATR"), (1.5, 3.0, "1.5–3 ATR"),
                (3.0, 999.0, ">3 ATR")]


def _alignment(decision: str, bias: str) -> str:
    """WITH-TREND / AGAINST-BIAS / UNKNOWN, from the bias recorded AT BIRTH.

    Never inferred from anything later — the bias that mattered is the one
    that was true when the candidate was created, and it is already
    written on the row (write-once).
    """
    # v4.67 — AN UNKNOWN SIDE IS UNKNOWN ALIGNMENT. Without this, a row
    # (or a live context) carrying no BUY/SELL silently fell through to
    # AGAINST-BIAS, because "not BUY" is not the same claim as "SELL".
    # Caught on the live USDJPY card, which reported a cell keyed
    # `aligned=AGAINST-BIAS` for a context whose side was never known.
    # The existing tables pass BUY/SELL only, so their cells are
    # unchanged; this closes the door for every other caller.
    if decision not in ("BUY", "SELL"):
        return "UNKNOWN"
    b = (bias or "").strip().lower()
    if b in ("", "unknown", "stale", "invalid", "neutral"):
        return "UNKNOWN"
    bull = "bull" in b
    bear = "bear" in b
    if not (bull or bear):
        return "UNKNOWN"
    if (decision == "BUY" and bull) or (decision == "SELL" and bear):
        return "WITH-TREND"
    return "AGAINST-BIAS"


def distance_confounders(db: Session, engine: str | None = None) -> dict:
    """Is the far bucket measuring DISTANCE, or something else? (v4.37)

    The bot box's objection, and it is the right one to raise before any
    live gate moves. `fill_rate_by_distance` says >3 ATR fills 34% and
    pays -0.19R. But two confounders sit inside the LIMIT population:

    1. **SIDE.** A BUY LIMIT 3 ATR below price needs the market to FALL
       3 ATR; a SELL LIMIT 3 ATR above needs it to RISE 3 ATR. Same
       mechanism, different probabilities the moment there is any drift.
    2. **ALIGNMENT.** Their journal's oldest documented finding is that
       counter-trend entries are the biggest single loss driver (SELL
       bleed -406 R). If the far bucket is mostly counter-trend, then
       -0.19R at >3 ATR may be measuring COUNTER-TREND, not distance —
       and a max-distance cap would gate the wrong variable, leaving the
       real one untouched while appearing to work.

    So this cuts the same buckets three ways: pooled, by side, and by
    alignment. The question it exists to answer, stated plainly on the
    page: **does the far bucket's loss survive inside the WITH-TREND
    rows?** If it does, distance is real. If it collapses, we have
    re-derived a rule that already exists.

    Every cell carries its own n and verdict. A cell under the Evidence
    Law's floor is labelled, never read as a finding — splitting a sample
    three ways is exactly how a thin sample becomes an invisible one.
    """
    from app.models.trading import LaneObservation
    from app.services.stats import sample_verdict

    # 5.262 — the columns this reads, not the row: a full LaneObservation per lab row (its context/macro JSON
    # parsed and held) cost 12.1 MB per 1,000 rows. Same names, same WHERE, same numbers — see
    # tests/test_evidence_lab_memory_5262.py.
    L = LaneObservation
    q = (db.query(L.decision, L.bias, L.entry_dist_atr, L.outcome, L.outcome_r)
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES),
                 LaneObservation.decision != "WAIT",
                 LaneObservation.evaluated_at.isnot(None),
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()

    def cell(subset: list) -> dict:
        from app.services.evidence_integrity import sample_strength

        filled = [r for r in subset if r.outcome in ("TP1", "SL", "TIMEOUT")]
        rs = [r.outcome_r for r in subset if r.outcome_r is not None]
        return {"n": len(subset), "filled": len(filled),
                "fill_pct": round(len(filled) / len(subset) * 100)
                            if subset else None,
                "avg_r": round(sum(rs) / len(rs), 3) if rs else None,
                "verdict": sample_verdict(len(subset)),
                # informational display label only (order item 6) — the
                # Evidence-Law verdict above stays the deciding one
                "strength": sample_strength(len(subset))}

    cuts = []
    for lo, hi, label in DIST_BUCKETS:
        got = [r for r in rows if lo <= r.entry_dist_atr < hi]
        cuts.append({
            "bucket": label,
            "all": cell(got),
            "by_side": {side: cell([r for r in got if r.decision == side])
                        for side in ("BUY", "SELL")},
            "by_alignment": {
                name: cell([r for r in got
                            if _alignment(r.decision, r.bias) == name])
                for name in ("WITH-TREND", "AGAINST-BIAS", "UNKNOWN")},
        })

    # The headline comparison, computed rather than left to the eye.
    far = next((c for c in cuts if c["bucket"] == ">3 ATR"), None)
    verdict, note = "NO DATA", "no resolved candidates beyond 3 ATR yet"
    if far and far["all"]["n"]:
        pooled = far["all"]["avg_r"]
        wt = far["by_alignment"]["WITH-TREND"]
        ab = far["by_alignment"]["AGAINST-BIAS"]
        if wt["n"] < SPLIT_FLOOR:
            verdict = "CANNOT SEPARATE"
            note = (f"only {wt['n']} with-trend candidates beyond 3 ATR "
                    f"(need {SPLIT_FLOOR}). The pooled {pooled}R cannot be "
                    f"attributed to distance OR to direction yet — and "
                    f"guessing which is exactly what this cut exists to "
                    f"prevent.")
        elif wt["avg_r"] is not None and wt["avg_r"] < 0:
            verdict = "DISTANCE SURVIVES"
            note = (f"with-trend candidates beyond 3 ATR still lose "
                    f"({wt['avg_r']}R over n={wt['n']}), so the far-bucket "
                    f"result is not merely counter-trend in disguise.")
        else:
            verdict = "LIKELY COUNTER-TREND"
            note = (f"with-trend beyond 3 ATR pays {wt['avg_r']}R over "
                    f"n={wt['n']} while against-bias pays "
                    f"{ab['avg_r']}R over n={ab['n']} — the far-bucket loss "
                    f"looks like DIRECTION, not distance. A max-distance "
                    f"cap would gate the wrong variable.")
    return {"cuts": cuts, "verdict": verdict, "note": note,
            "split_floor": SPLIT_FLOOR, "engine": engine or "all engines",
            "question": "does the far bucket's loss survive inside the "
                        "with-trend rows?"}


def fill_rate_by_distance(db: Session, engine: str | None = None) -> list[dict]:
    """Does a distant limit actually fill, and does it pay? (v3.21)

    An advisor proposed hard-blocking entries beyond 1.5 ATR. The threshold
    may well be right — but adopting an unmeasured number is exactly what
    "measure before changing" forbids, and suppressing far candidates would
    destroy the only data that could ever prove it. So the platform records
    the distance on every candidate and reports, per bucket: how many were
    generated, how many actually FILLED, and what they paid in R.

    Until the sample exists this returns honest zeros — never a fake curve.

    v4.11: this reads `lane_observations` — the Phase-1 dataset — not
    `decision_records`. The old source held ~38 evaluated auto-lane rounds
    while the recorder had already stored 412 resolved candidates across
    four engines, so the desk showed INSUFFICIENT DATA on every bucket
    while the answer sat in another table.

    Engines are NOT silently pooled: their horizons differ (scalp 12h →
    swing 120h), so a pooled fill rate mixes protocols the same way mixed
    prompt versions would. The mix is reported per bucket and the caller
    can filter to one engine.
    """
    from app.models.trading import LaneObservation
    from app.services.stats import sample_verdict

    # 5.262 — the columns this reads, not the row: a full LaneObservation per lab row (its context/macro JSON
    # parsed and held) cost 12.1 MB per 1,000 rows. Same names, same WHERE, same numbers — see
    # tests/test_evidence_lab_memory_5262.py.
    L = LaneObservation
    q = (db.query(L.engine, L.entry_dist_atr, L.outcome, L.outcome_r)
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES),
                 LaneObservation.decision != "WAIT",
                 LaneObservation.evaluated_at.isnot(None),
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()
    out = []
    for lo, hi, label in DIST_BUCKETS:
        got = [r for r in rows if lo <= r.entry_dist_atr < hi]
        filled = [r for r in got if r.outcome in ("TP1", "SL", "TIMEOUT")]
        rs = [r.outcome_r for r in got if r.outcome_r is not None]
        mix: dict = {}
        for r in got:
            mix[r.engine] = mix.get(r.engine, 0) + 1
        out.append({
            "label": label, "n": len(got), "filled": len(filled),
            "fill_pct": round(len(filled) / len(got) * 100, 1) if got else None,
            "no_fill": sum(1 for r in got if r.outcome == "NO-FILL"),
            "expectancy": round(sum(rs) / len(rs), 2) if rs else None,
            "engines": dict(sorted(mix.items())),
            "verdict": sample_verdict(len(got))})
    return out


def invalidation_level(c: dict) -> dict | None:
    """When does this setup DIE before it ever fills? (v3.21)

    A structural pullback is justified by the swing that defines it. If
    price closes beyond the stop level on this lane's timeframe before the
    limit is reached, that swing is gone and the reason for the trade with
    it. Derived from the levels already computed — no new parameter, no
    guessed buffer. Display only: the platform cancels nothing."""
    if not c or c.get("decision") not in ("BUY", "SELL") or not c.get("sl"):
        return None
    side = "below" if c["decision"] == "BUY" else "above"
    return {"level": c["sl"], "side": side,
            "note": (f"if a {c.get('tf', '15m')} candle CLOSES {side} "
                     f"{c['sl']} before the limit fills, the swing that "
                     "justified this setup is broken — the plan is dead, "
                     "not waiting")}


def swing_candidate(db: Session, symbol: str) -> dict:
    """Backwards-compatible alias for the 4h horizon."""
    return tf_candidate(db, symbol, SWING_TF, SWING_LOOKBACK, SWING_VERSION)


def live_distance(cand: dict, live_price: float | None) -> dict:
    """The SAME distance formula, run against the price in the desk
    header instead of this lane's own closed bar (v5.17).

    Shyam checked the Swing lane by hand: |2569.10 − 2382.97| ÷ 38.72 =
    4.81 ATR, while the card printed 4.56. Both are right. The lane
    divides by its own last closed 4h bar (2392.64) because the ATR
    beside it comes from those same 4h bars — mixing a 15m price into a
    4h ATR is two moments in one ratio.

    The lane's own number STAYS the one that is computed and recorded:
    `entry_dist_atr` is written to LaneObservation and feeds the
    fill-rate-by-distance buckets, so changing what it measures midway
    would split a measured population across two definitions and quietly
    contaminate every bucket already stored (Evidence Law). What was
    missing was never the arithmetic — it was that a reader could not
    see which price the lane used, or what the header's price would give.
    Both now appear, labelled, side by side.

    Display only. Nothing reads this back.
    """
    out = {"atr_away": None, "differs": False, "price": live_price,
           "price_note": "desk header, last closed 15m bar"}
    entry, atr_val = cand.get("entry"), cand.get("atr")
    ref = cand.get("last_close")
    if live_price is None or entry is None or not atr_val:
        return out
    out["atr_away"] = round(abs(live_price - entry) / atr_val, 2)
    # "Differs" only when the two prices are not the same bar — a 15m
    # lane's own close IS the header price, so it never shows a second
    # number saying the same thing twice.
    out["differs"] = ref is not None and abs(float(ref) - float(live_price)) > 1e-9
    return out


PRICE_VS_ENTRY_RULE = "price-vs-entry-v1"


def price_vs_entry(cand: dict, live_price: float | None) -> dict:
    """Which side of the plan's entry the LIVE price (the desk header's) is on -- the question `distance_note`
    cannot answer, because it measures against the lane's own closed bar, where a limit is AWAITING by
    construction (the entry is the window's extreme, so the close is never beyond it). Display only.

    PAST   the price has already reached or crossed the entry: a limit placed there now would fill at once, and
           on paper (collector.resolve_detailed: SELL fills when a closed bar's high >= entry, BUY when its low
           <= entry) the plan fills on the first closed bar after birth that reached the level -- the lane
           does not re-arm it. From price alone this cannot say whether an order ever filled: a broker fact.
    AHEAD  the level is still ahead of the price (the ordinary pending state).
    `beyond_stop` / `r_if_filled` say where the price is relative to the plan's stop, in R, if it had filled at
    the entry. Frozen engines are untouched: this reads a finished candidate."""
    base = {"rule": PRICE_VS_ENTRY_RULE, "state": "NOT_APPLICABLE", "price": live_price, "entry": cand.get("entry"),
            "beyond_stop": None, "r_if_filled": None, "note": ""}
    if cand.get("decision") not in ("BUY", "SELL") or cand.get("entry") is None:
        return base
    ot = (cand.get("order_type") or f"{cand['decision']} LIMIT").upper()
    if live_price is None or "LIMIT" not in ot:
        return {**base, "state": "UNKNOWN" if live_price is None else "NOT_APPLICABLE",
                "note": "no live price" if live_price is None else ""}
    entry, sl = float(cand["entry"]), cand.get("sl")
    sell = "SELL" in ot
    past = live_price >= entry if sell else live_price <= entry
    risk = abs(entry - float(sl)) if sl is not None else 0.0
    r_now = (round((entry - live_price) / risk, 2) if sell else round((live_price - entry) / risk, 2)) if risk else None
    beyond = None
    if sl is not None:
        beyond = live_price >= float(sl) if sell else live_price <= float(sl)
    if not past:
        return {**base, "state": "AHEAD", "beyond_stop": False,
                "note": f"the entry {entry} is still ahead of the price {live_price}: the {ot.lower()} waits for it"}
    return {**base, "state": "PAST", "beyond_stop": beyond, "r_if_filled": r_now,
            "note": (f"the price {live_price} is already {'at or above' if sell else 'at or below'} the entry {entry}: "
                     f"a {ot.lower()} placed now would fill at once, and on paper this plan fills on the first "
                     f"closed bar that reached it (the lane is not re-armed). Whether an order actually filled is "
                     f"not a broker fact this page can see."
                     + (f" Had it filled at the entry it would now stand at {r_now:+.2f}R"
                        + (" -- beyond its stop." if beyond else ".") if r_now is not None else ""))}


def desk_view(db: Session, symbol: str, user_id: int | None = None) -> dict:
    """Everything the platform knows about ONE asset's levels right now:
    the production plan (authority), the intraday paper candidate, the
    swing paper candidate, and how far price sits from each entry."""
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    ds = build_decision_snapshot(db, symbol, user_id=user_id)
    intraday = autonomous_candidate(ds)
    levels = (ds["market"].get("levels") or {})
    last = ds["market"].get("last_close")
    if intraday.get("decision") in ("BUY", "SELL"):
        intraday["distance"] = distance_note(
            last, intraday.get("entry"), levels.get("atr"),
            order_type=intraday.get("order_type", ""))
    plan = ds["decision"]
    if plan.get("entry"):
        # The production plan is the card that showed "not a today setup"
        # beside "TRIGGERED (position open)" — it needs the side most.
        plan = {**plan, "distance": distance_note(
            last, plan.get("entry"), levels.get("atr"),
            order_type=plan.get("order_type", ""))}
    news = ds["news"]["risk"]
    bias = ds["market"].get("validated_bias")

    feed_state = ds["freshness"]["candles"]["state"]
    feed_age = ds["freshness"]["candles"].get("age_min")
    feed_bar_ts = ds["market"].get("last_bar_ts")       # ISO text: the newest closed 15m bar's open

    def _wrap(cand, label, about):
        has_setup = cand.get("decision") in ("BUY", "SELL")
        engine = cand.get("engine") or ""
        # v5.202 — `history` keeps its exact value (the comparison-lab cell,
        # append-only) and now names its population and whether it is this
        # lane's engine at all; `own_history` is the lane's own engine, and
        # it is what the WHY row and the UNPROVEN / PLAUSIBLE word read.
        hist = (setup_class_history(db, cand.get("structure"), cand["decision"])
                if has_setup else None)
        if hist is not None:
            hist = {**hist, "applies_to_lane": engine == LAB_ENGINE}
        own = (lane_history(db, engine, symbol, cand.get("structure"), cand["decision"])
               if has_setup and engine else None)
        # v5.25.3 — a lane cannot be fresher than its symbol's finest feed
        # (Shyam's audit #6): the 1h lane read LIVE by its own 180m gate
        # while the 15m feed was 52m behind. The lane's own gate word is
        # kept (recorded evidence); the symbol feed state rides beside it
        # and the WHY row refuses on either.
        cand = {**cand, "live_distance": live_distance(cand, last),
                "entry_state": price_vs_entry(cand, last),       # JOB 4 -- append-only, beside the old keys
                "feed_freshness": feed_state, "feed_age_min": feed_age}
        # v5.202 — the learned clock's word beside a stale gate (display;
        # the gate above is untouched). The lane's own bar when its own gate
        # is stale, else the symbol's 15m feed bar when only the feed is.
        own_stale = cand.get("freshness") == "STALE" or "DATA_STALE" in (cand.get("reasons") or [])
        if own_stale:
            sc = stale_context(db, symbol, (cand.get("bar_clock") or {}).get("open_ts")
                               or cand.get("atr_vintage_ts") or feed_bar_ts,
                               cand.get("tf") or "15m")
        elif str(feed_state).upper() == "STALE":
            sc = stale_context(db, symbol, feed_bar_ts, "15m", of="the symbol's 15m feed")
        else:
            sc = None
        if sc:
            cand["stale_context"] = sc
        own_plans = (lane_history_plans(db, engine, symbol, cand.get("structure"), cand["decision"])
                     if has_setup and engine else None)
        return {"label": label, "about": about, "c": cand, "history": hist,
                "own_history": own,
                # v5.214 — the same cell counted by plans (lane-cells-v2), beside the bar count; append-only
                "own_history_plans": own_plans,
                "own_history_plans_line": plans_sentence(own_plans),
                "invalidation": invalidation_level(cand),
                "validity": validity(cand, news=news, bias=bias, history=own if own is not None else hist,
                                     other=hist if (hist or {}).get("applies_to_lane") else None,
                                     plans=own_plans if own is not None else None)}

    intraday["freshness"] = ds["freshness"]["candles"]["state"]
    intraday["tf"] = "15m"
    # v3.23: each horizon measures distance against ITS OWN timeframe's
    # close and ATR. Showing only the 15m ATR in the header made a hand
    # check of the 1h/4h lanes impossible — every lane now carries the two
    # numbers its own distance was computed from.
    intraday.setdefault("last_close", last)
    intraday.setdefault("atr", levels.get("atr"))
    # v5.25 — the ATR vintage as a printed span, so no template ever has
    # to format the snapshot's ISO text itself (that shape 500'd /desk
    # whenever the intraday lane held a candidate).
    try:
        from datetime import datetime as _dt, timedelta as _td

        _lb = ds["market"].get("last_bar_ts")
        _lb = _dt.fromisoformat(_lb) if isinstance(_lb, str) else _lb
        intraday.setdefault("atr_tf", "15m")
        intraday.setdefault("atr_vintage_ts", _lb.isoformat() if _lb else None)
        intraday.setdefault("atr_vintage", (f"{_lb:%H:%M}–{_lb + _td(minutes=15):%H:%M} UTC"
                                            if _lb else None))
    except (TypeError, ValueError):
        intraday.setdefault("atr_vintage", None)
    lanes = [_wrap(intraday, "🟩 Intraday", "15m · 40-bar structure — the same "
                   "candidate /three-lane records")]
    for h in HORIZONS:
        if h["key"] == "scalp":
            cand = tf_candidate(db, symbol, h["tf"], h["lookback"], h["engine"])
            lanes.insert(0, _wrap(cand, h["label"], f'{h["tf"]} · {h["about"]}'))
        else:
            cand = tf_candidate(db, symbol, h["tf"], h["lookback"], h["engine"])
            lanes.append(_wrap(cand, h["label"], f'{h["tf"]} · {h["about"]}'))
    return {"symbol": symbol, "snapshot": ds, "plan": plan,
            "intraday": intraday, "swing": swing_candidate(db, symbol),
            "lanes": lanes,
            "last_close": last, "atr": levels.get("atr"),
            "freshness": {k: ds["freshness"][k]["state"] for k in ds["freshness"]},
            "news": news, "bias": bias, "fingerprint": ds.get("fingerprint"),
            # v4.57 — data-refresh safeguard: has price materially moved
            # away from the reference this snapshot was computed on?
            "drift": reference_drift(db, symbol, last, levels.get("atr"))}


# v4.57 — OPERATIONAL FRESHNESS THRESHOLD, NOT A TRADING RULE. This number
# decides when the page WARNS that its structural reference predates the
# current move; it approves nothing, blocks nothing, and touches no
# BUY/SELL/WAIT, level, SL or TP. Configurable so the operator can tune
# how nervous the banner is without anyone mistaking it for evidence
# that any distance is profitable. Env: BB_REFRESH_DRIFT_ATR.
def _drift_threshold() -> float:
    import os

    try:
        return float(os.getenv("BB_REFRESH_DRIFT_ATR", "1.0"))
    except ValueError:
        return 1.0


def reference_drift(db: Session, symbol: str, ref_price: float | None,
                    atr_val: float | None) -> dict:
    """v4.57 — did the market materially leave the price this desk view
    was computed against? Display-only (a forming bar may DISPLAY, never
    count): compares the snapshot's reference close with the newest
    stored bar of the finest feed, forming included, in units of
    ATR(15m). Every field the warning shows is recorded here; the old
    snapshot row itself is append-only and is never rewritten."""
    threshold = _drift_threshold()
    base = {"rule": "ref-drift-v1", "threshold_atr": threshold,
            "snapshot_price": ref_price, "clears_at": None,
            "event_in_window": None}
    if ref_price is None:
        return {**base, "state": "UNKNOWN",
                "reason": "no reference price in this snapshot"}
    newest = (db.query(Candle)
              .filter(Candle.symbol == symbol,
                      Candle.tf.in_(("1m", "5m", "15m")))
              .order_by(Candle.ts.desc()).first())
    if newest is None:
        return {**base, "state": "UNKNOWN",
                "reason": "no fine-timeframe bars stored"}
    if not atr_val:
        return {**base, "state": "UNKNOWN",
                "reason": "no ATR(15m) to scale the move — UNKNOWN, "
                          "never guessed"}
    cur = float(newest.close)
    delta = cur - float(ref_price)
    drift_atr = abs(delta) / float(atr_val)
    moved = drift_atr >= threshold
    # v5.24 — WHEN this clears, and WHAT sits inside the move. The banner
    # said "the page reloads itself; this clears when the reference is
    # current" — but the reference is the last CLOSED 15m bar, so no
    # reload can clear it before the next 15m close. Shyam read a 2.53
    # ATR move at 12:43 (a 20-point jump in the eleven minutes after
    # 12:30) as "everything wrong today". It was a data release landing
    # on a pre-release structure, and the desk refusing to plan on it
    # for up to fifteen minutes. Both facts are now on the banner,
    # measured: the next close time, and any calendar release inside
    # the window — named, never asserted as the cause.
    newest_ts = aware(newest.ts)
    nxt = newest_ts + timedelta(minutes=15)
    clears_at = nxt.replace(minute=(nxt.minute // 15) * 15, second=0, microsecond=0)
    event = None
    try:
        from app.models.trading import EconomicEvent

        # window: from 45 minutes before the newest bar up to NOW — a
        # release the feed has not caught up to yet is still a fact.
        win_lo = newest_ts - timedelta(minutes=45)
        rows = (db.query(EconomicEvent)
                .filter(EconomicEvent.event_time >= win_lo,
                        EconomicEvent.event_time <= utcnow() + timedelta(minutes=1),
                        EconomicEvent.impact.in_(("high", "medium")))
                .order_by(EconomicEvent.event_time.desc()).all())
        hit = next((e for e in rows
                    if symbol in (e.affected_symbols or [])), None)
        if hit is not None:
            event = {"title": hit.title, "impact": hit.impact,
                     "at": aware(hit.event_time).strftime("%H:%M")}
    except Exception:                        # noqa: BLE001 — a note, never a crash
        event = None
    return {**base, "state": "MOVED" if moved else "OK",
            "current_price": cur, "delta": round(delta, 5),
            "delta_pct": round(delta / float(ref_price) * 100, 3),
            "drift_atr": round(drift_atr, 2),
            "clears_at": clears_at, "event_in_window": event,
            "latest_bar_ts": newest_ts, "latest_bar_tf": newest.tf,
            "reason": (f"price moved {drift_atr:.2f} ATR(15m) since this "
                       f"reference was computed — operational threshold "
                       f"{threshold} ATR (BB_REFRESH_DRIFT_ATR), not a "
                       f"trading rule" if moved
                       else f"within {threshold} ATR of the reference")}


def tracked_symbols(db: Session) -> list[str]:
    """Every symbol with stored candles — the desk covers more than the
    8-asset core universe, because OIL/XRPUSD signals exist too."""
    # v5.255 — the same list, read by WALKING the symbol index: "the smallest symbol above the last one",
    # one index probe per symbol. `SELECT DISTINCT symbol` reads every row of the candle table to name about
    # thirty symbols — 4.4 s on the box (profile of 6 Dec 2026), paid by the desk, the Radar, the brain view
    # and the recorder alike. Nothing is cached, so no caller learns of a new symbol later than before; the
    # old read stays below as `_tracked_symbols_distinct`, the witness a test compares this against.
    from sqlalchemy import func

    out: list[str] = []
    cur = None
    while len(out) < _SYMBOL_WALK_CAP:
        q = db.query(func.min(Candle.symbol))
        if cur is not None:
            q = q.filter(Candle.symbol > cur)
        nxt = q.scalar()
        if nxt is None:
            return sorted(set(out))
        out.append(nxt)
        cur = nxt
    return _tracked_symbols_distinct(db)         # a walk that does not end is not trusted: the plain read answers


_SYMBOL_WALK_CAP = 2000


def _tracked_symbols_distinct(db: Session) -> list[str]:
    """The read `tracked_symbols` used until v5.255, kept as its witness and its fallback."""
    rows = db.query(Candle.symbol).distinct().all()
    return sorted({r[0] for r in rows})
