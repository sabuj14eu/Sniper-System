"""📐 EVENT → MACRO → ASSET REACTION RECORDER (v4.24).

WHAT THIS IS FOR. Today's gold session (roughly 4356 → 4500 on hawkish
FOMC minutes) posed a question the platform could not answer: was that
move dollar-driven, rate-driven, both, or neither? A bot that reads the
news and shorts gold on "hawkish" gets destroyed by exactly that day. But
"news hawkish + price bullish → freeze shorts" is a rule with n=1 behind
it, and shipping it now would be trading a story.

So this records the measurement and nothing else. For every past economic
event with news coverage, once the window has fully closed, it writes one
immutable row per affected asset: where the asset, the dollar and the
10-year were before, where they were after, which direction each moved,
and which channel — if any — explains the asset's move.

NOTHING HERE DECIDES ANYTHING. No FREEZE / HOLD / FLIP, no gate, no
signal, no size. Promotion path is unchanged and unweakened: n>=20-30,
then a validation split, and only then does anyone discuss using it
(V7 plan Phases 1-2, Evidence Law).

THE YIELD LEG IS OPTIONAL BY DESIGN — the bot box's condition, and the
correct one. If `US10Y` answers, it is recorded; if it does not, the leg
is UNKNOWN with a reason, the recorder carries on with dollar + asset,
and the yield value is NEVER inferred from the dollar. Zero dependency.

NO LOOK-AHEAD. A row is written only after the last horizon's bar has
CLOSED, and only from stored closed candles. The live bridge feed cannot
reach this module (it repaints; see services/bridge.py) — this reads our
own tables, exactly like every other statistic.

THE ROLL HAZARD, named because it is invisible. The macro instruments are
DATED contracts: `UST10Y_U6` is September 2026. When a contract rolls the
old symbol simply stops printing bars — no error, no gap warning. A dead
feed is indistinguishable from a quiet market, and a quiet market would
be recorded as "FLAT", which is a lie that would then be averaged into a
statistic. So a leg with no bars in its window is UNKNOWN with a roll
note; it is never FLAT by default.
"""
from __future__ import annotations

import logging
import re
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, EventReaction
from app.models.user import utcnow
from app.services.market_time import aware, closed_only
from app.services.scanner import atr

log = logging.getLogger("brotherbot.reaction")

RULESET = "reaction-v1"
# v5.159 — a leg whose direction was converted from the note price (exact
# inverse) counts beside a leg measured on the yield itself; NOTE_PRICE
# (5.157, excluded) remains a stored state on rows written before 5.159.
CONVERTED = "CONVERTED"
LEG_COUNTS = ("OK", CONVERTED)

# The macro legs, by our canonical name. What instrument each maps to on
# the terminal is the bot box's business (US10Y -> UST10Y_U6 today); we
# only ever see the canonical symbol.
DXY = "DXY"
Y10 = "US10Y"

# Horizons, in minutes, by the finest stored timeframe. 5-minute horizons
# are only honest if 5m bars exist — with 15m storage the first
# measurable point IS 15 minutes, and claiming T+5 from a 15m bar would
# be inventing precision we do not have.
HORIZONS_BY_TF = {"5m": (5, 15, 30), "15m": (15, 30, 60)}
PREFERRED_TFS = ("5m", "15m")

# A move smaller than this fraction of ATR is FLAT, not a direction.
# Without a deadband every row reads UP or DOWN and noise becomes signal.
DEADBAND_ATR = 0.25

# Settle margin past the final horizon before a row may be written, so a
# late-arriving candle cannot change a measurement after the fact.
SETTLE_MIN = 10

# Which assets are expected to move OPPOSITE each macro leg. This is a
# stated convention, versioned with the ruleset, not a discovered fact —
# the whole point of the table is to test whether it holds. An asset with
# no stated convention yields UNKNOWN rather than a guess.
INVERSE_TO_DXY = {"GOLD", "SILVER", "US100", "US30", "US500", "EURUSD", "BTC", "ETH"}
INVERSE_TO_Y10 = {"GOLD", "SILVER", "US100", "US30", "US500", "BTC", "ETH"}

MACRO_SYMBOLS = (DXY, Y10)
# The recorder measures assets, not the macro legs themselves.
NOT_AN_ASSET = set(MACRO_SYMBOLS) | {"VIX", "OIL"}

_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")


def _to_float(text) -> float | None:
    """Feed values arrive as '3.2%', '250K', '-1.5'. Parse the number and
    the magnitude suffix; anything unparseable is UNKNOWN, never zero."""
    if text in (None, ""):
        return None
    s = str(text).strip()
    m = _NUM.search(s)
    if not m:
        return None
    try:
        val = float(m.group(0).replace(",", "."))
    except ValueError:
        return None
    tail = s[m.end():].strip().upper()
    for suffix, mult in (("K", 1e3), ("M", 1e6), ("B", 1e9), ("T", 1e12)):
        if tail.startswith(suffix):
            return val * mult
    return val


def surprise_of(event: EconomicEvent) -> tuple[str, str]:
    """HIGHER / LOWER / INLINE / UNKNOWN — the *number*, not an
    interpretation. Whether higher is hawkish depends on the indicator
    (higher jobless claims are dovish), so this deliberately stops short
    of saying so. The reaction columns carry what the market did; that is
    the part we can observe."""
    actual, expected = _to_float(event.actual), _to_float(event.expected)
    if actual is None or expected is None:
        missing = "actual" if actual is None else "expected"
        return "UNKNOWN", f"no {missing} value on the feed"
    note = f"actual {event.actual} vs expected {event.expected}"
    if actual > expected:
        return "HIGHER", note
    if actual < expected:
        return "LOWER", note
    return "INLINE", note


def _finest_tf(db: Session, symbol: str) -> str | None:
    for tf in PREFERRED_TFS:
        if db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf).first():
            return tf
    return None


def _series(db: Session, symbol: str, tf: str, start, end) -> list[Candle]:
    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == tf,
                    Candle.ts >= start, Candle.ts <= end)
            .order_by(Candle.ts.asc()).all())
    return closed_only(rows, tf)


def _price_at(rows: list[Candle], when) -> float | None:
    """Close of the last bar that had CLOSED at `when`. No interpolation,
    no nearest-neighbour reaching forward — that would be look-ahead."""
    prior = [c for c in rows if aware(c.ts) <= when]
    return prior[-1].close if prior else None


def _direction(base: float | None, later: float | None,
               deadband: float | None) -> str:
    if base is None or later is None:
        return "UNKNOWN"
    delta = later - base
    band = deadband if deadband and deadband > 0 else abs(base) * 0.0005
    if delta > band:
        return "UP"
    if delta < -band:
        return "DOWN"
    return "FLAT"


def _leg(db: Session, symbol: str, tf: str, when, h_min: int) -> dict:
    """Measure one macro leg. Absence is a named state, never a zero and
    never a FLAT — a rolled contract must not be averaged in as calm."""
    start = when - timedelta(minutes=max(240, h_min * 8))
    rows = _series(db, symbol, tf, start, when + timedelta(minutes=h_min + 5))
    if not rows:
        return {"state": "UNKNOWN", "base": None, "after": None, "dir": "UNKNOWN",
                "note": f"no stored {tf} bars for {symbol} around this event — "
                        f"feed absent, or the dated contract rolled "
                        f"(a rolled contract stops printing without error)"}
    base = _price_at(rows, when)
    after = _price_at(rows, when + timedelta(minutes=h_min))
    if base is None or after is None or base == after and len(rows) < 3:
        return {"state": "PARTIAL", "base": base, "after": after,
                "dir": "UNKNOWN",
                "note": f"{symbol}: incomplete {tf} coverage across the window"}
    band = atr([c for c in rows if aware(c.ts) <= when]) or None
    pdir = _direction(base, after, (band or 0) * DEADBAND_ATR)
    # v5.157 — ONE NAME, ONE INSTRUMENT (series-identity-v1). The US10Y
    # bars the reporter stored were the broker's T-NOTE PRICE, which moves
    # INVERSELY to the yield this leg means (C10). Measured with the
    # yield's sign they graded AGREE as CONFLICT.
    # v5.159 — Shyam's decision (2026-10-16 01:05Z): CONVERT. A direction is
    # exactly invertible (note price UP ⇔ yield DOWN; FLAT stays FLAT), so the
    # leg counts, under its own state word, with the prices kept as evidence
    # and the conversion written on the row. A return or a level is NOT
    # converted anywhere — only the direction.
    from app.services.series_identity import split as _id_split

    _ident = _id_split(symbol, rows)
    if _ident["excluded_n"]:
        ydir = {"UP": "DOWN", "DOWN": "UP"}.get(pdir, pdir)
        return {"state": CONVERTED, "base": base, "after": after, "dir": ydir,
                "note": (f"{symbol} bars here are the retired T-note PRICE ({base:g}→{after:g}, price {pdir}); "
                         f"yield direction {ydir} = its exact inverse — CONVERTED by explicit decision "
                         f"(Shyam 2026-10-16), series-identity-v1")[:160]}
    return {"state": "OK", "base": base, "after": after, "dir": pdir, "note": ""}


def _agreement(asset_dir: str, leg_dir: str, inverse: bool) -> str:
    """Did the asset move the way this leg's stated convention expects?"""
    if asset_dir in ("UNKNOWN", "FLAT") or leg_dir in ("UNKNOWN", "FLAT"):
        return "NEUTRAL"
    expected = ("UP" if leg_dir == "DOWN" else "DOWN") if inverse else leg_dir
    return "AGREE" if asset_dir == expected else "CONFLICT"


def _classify(asset: str, asset_dir: str, dxy: dict, y10: dict) -> tuple:
    """Which channel explains the move, from the legs actually present."""
    d_ag = (_agreement(asset_dir, dxy["dir"], asset in INVERSE_TO_DXY)
            if dxy["state"] in LEG_COUNTS and asset in INVERSE_TO_DXY else "UNKNOWN")
    y_ag = (_agreement(asset_dir, y10["dir"], asset in INVERSE_TO_Y10)
            if y10["state"] in LEG_COUNTS and asset in INVERSE_TO_Y10 else "UNKNOWN")
    used = [n for n, a in (("DXY", d_ag), ("US10Y", y_ag)) if a != "UNKNOWN"]

    if not used:
        return "UNKNOWN", "UNKNOWN", ""
    if asset_dir in ("FLAT", "UNKNOWN"):
        return "NO MOVE", "NEUTRAL", "+".join(used)

    agrees = [n for n, a in (("DXY", d_ag), ("US10Y", y_ag)) if a == "AGREE"]
    conflicts = [n for n, a in (("DXY", d_ag), ("US10Y", y_ag)) if a == "CONFLICT"]
    if len(agrees) == 2:
        channel = "DOLLAR+RATE"
    elif agrees == ["DXY"]:
        channel = "DOLLAR"
    elif agrees == ["US10Y"]:
        channel = "RATE"
    else:
        # Neither channel accounts for it. NOT "geopolitical" — that would
        # be naming a cause we never observed.
        channel = "UNEXPLAINED"
    verdict = ("MIXED" if agrees and conflicts
               else "AGREE" if agrees
               else "CONFLICT" if conflicts else "NEUTRAL")
    return channel, verdict, "+".join(used)


def measure_event(db: Session, event: EconomicEvent, asset: str,
                  now=None) -> EventReaction | None:
    """Measure one (event, asset) pair. Returns None when the window has
    not closed yet or the asset itself has no coverage — a missing ASSET
    is not recordable at all, unlike a missing macro leg."""
    now = now or utcnow()
    when = aware(event.event_time)
    tf = _finest_tf(db, asset)
    if not tf:
        return None
    h1, h2, h3 = HORIZONS_BY_TF[tf]
    if now < when + timedelta(minutes=h3 + SETTLE_MIN):
        return None                      # no look-ahead: window still open

    rows = _series(db, asset, tf, when - timedelta(minutes=h3 * 8),
                   when + timedelta(minutes=h3 + 5))
    base = _price_at(rows, when)
    if base is None:
        return None                      # nothing to measure against
    pre = [c for c in rows if aware(c.ts) <= when]
    a_atr = atr(pre)
    band = (a_atr or 0) * DEADBAND_ATR
    a1 = _price_at(rows, when + timedelta(minutes=h1))
    a2 = _price_at(rows, when + timedelta(minutes=h2))
    a3 = _price_at(rows, when + timedelta(minutes=h3))
    asset_dir = _direction(base, a2, band)      # h2 is the headline horizon

    dxy = _leg(db, DXY, tf, when, h2)
    y10 = _leg(db, Y10, tf, when, h2)
    channel, verdict, used = _classify(asset, asset_dir, dxy, y10)
    surprise, note = surprise_of(event)

    return EventReaction(
        event_id=event.id, event_title=(event.title or "")[:255],
        event_impact=event.impact or "", event_currency=event.currency or "",
        event_time=when, surprise=surprise, surprise_note=note[:120],
        asset=asset, tf_used=tf, h1_min=h1, h2_min=h2, h3_min=h3,
        asset_base=base, asset_h1=a1, asset_h2=a2, asset_h3=a3,
        asset_atr=a_atr, asset_dir=asset_dir,
        dxy_base=dxy["base"], dxy_h2=dxy["after"], dxy_dir=dxy["dir"],
        dxy_state=dxy["state"], dxy_note=dxy["note"][:160],
        y10_base=y10["base"], y10_h2=y10["after"], y10_dir=y10["dir"],
        y10_state=y10["state"], y10_note=y10["note"][:160],
        channel=channel, verdict=verdict, legs_used=used, ruleset=RULESET,
    )


def _upgraded_legs(stored: EventReaction, fresh: EventReaction) -> list[str]:
    """Which macro legs the new measurement can fill that the stored one
    could not. Nothing else counts as an upgrade — a leg that was OK stays
    as it was measured, whatever a later pass would say."""
    out = []
    for leg in ("dxy", "y10"):
        if (getattr(stored, f"{leg}_state") not in LEG_COUNTS
                and getattr(fresh, f"{leg}_state") in LEG_COUNTS):
            out.append(leg.upper())          # v5.159: NOTE_PRICE → CONVERTED is an upgrade too
    # v5.157 — the reverse case, once: a stored row whose yield leg read OK
    # on T-note PRICE bars (its own y10_base says so — ~108, not ~4) is
    # superseded by a row that names the leg NOTE_PRICE. The old row stays
    # visible as history; the read model counts the newest per (event,
    # asset). Terminates: a fresh row is never OK on the same bars again.
    from app.services.series_identity import NOTE_PRICE, bar_kind

    if (stored.y10_state == "OK" and bar_kind(Y10, stored.y10_base) == NOTE_PRICE
            and fresh.y10_state in (NOTE_PRICE, CONVERTED)):
        out.append(f"Y10 (OK on note-price bars → {fresh.y10_state})")
    return out


# v5.228 — THE RECORDER ASKS BEFORE IT MEASURES. Until now every sweep ran `measure_event` for every (event, asset)
# of the last thirty days — four or five reads of the candle table each — and only THEN looked at the stored row
# and, almost always, wrote nothing. On the box (24 Nov) that was 204 s of a 332 s sweep, every round, in a thread
# of one of the four workers: late lane resolution, slow pages on that worker, and a 15-second bias read on the
# other side that was only luck away from timing out.
#
# What may be skipped is decided by `_upgraded_legs` itself, read backwards. A stored row is superseded ONLY when
#   (a) a macro leg it holds as not-counted (UNKNOWN, PARTIAL, NOTE_PRICE) measures as counted (OK, CONVERTED) now, or
#   (b) its yield leg reads OK on note-price bars and measures as CONVERTED now.
# Each needs something on the STORED side — `_legs_that_could_change` — and each needs the fresh leg to come back
# counted, which `_leg` can only do when the macro symbol has at least one bar around the event. So a stored row
# whose candidate legs have NO bar in the window any timeframe could read cannot be superseded by any measurement,
# and it is not measured. Everything else — a pair never recorded, a row whose missing leg now has bars — goes
# through `measure_event` exactly as before, and `_upgraded_legs` still has the last word.
#
# WHAT IS WRITTEN DOES NOT CHANGE: same rows, same values, same rule (`reaction-v1` is not renamed, because no
# measurement differs). One difference in TIME, said plainly: the macro bars are read once at the start of the
# pass, so a bar that arrives while the pass is running upgrades its row on the NEXT sweep (a minute later), not
# this one. `tests/test_reaction_skip_5228.py` holds the implication for every combination of states and runs
# the old loop beside the new one on the same tables.
LEG_WINDOW_BEFORE_MIN = 240                    # `_leg`: max(240, h2 * 8) is 240 for both timeframes (h2 = 15 or 30)
LEG_WINDOW_AFTER_MIN = max(h[1] for h in HORIZONS_BY_TF.values()) + 5      # `_leg`: when + h2 + 5, the widest


def _legs_that_could_change(stored: EventReaction) -> list[str]:
    """The macro symbols whose fresh measurement COULD supersede this stored row — the stored-side half of
    `_upgraded_legs`. Empty means no measurement of any kind can supersede it."""
    from app.services.series_identity import NOTE_PRICE, bar_kind

    out = []
    if stored.dxy_state not in LEG_COUNTS:
        out.append(DXY)
    if stored.y10_state not in LEG_COUNTS or (stored.y10_state == "OK" and bar_kind(Y10, stored.y10_base) == NOTE_PRICE):
        out.append(Y10)
    return out


def _macro_bar_times(db: Session, since, until) -> dict[str, list]:
    """Every stored bar time of each macro leg, on the timeframes the recorder reads, sorted — ONE read per leg
    for the whole pass. Times only; no price leaves this function."""
    out = {}
    for sym in MACRO_SYMBOLS:
        rows = (db.query(Candle.ts).filter(Candle.symbol == sym, Candle.tf.in_(PREFERRED_TFS),
                                           Candle.ts >= since, Candle.ts <= until).all())
        out[sym] = sorted(aware(ts) for (ts,) in rows)
    return out


def _has_bar_near(times: list, when) -> bool:
    """Is there any bar inside the widest window `_leg` reads around `when`? A superset of what any one
    timeframe's read would return, so "no" is certain and "yes" only means: measure and see."""
    from bisect import bisect_left

    lo = when - timedelta(minutes=LEG_WINDOW_BEFORE_MIN)
    hi = when + timedelta(minutes=LEG_WINDOW_AFTER_MIN)
    i = bisect_left(times, lo)
    return i < len(times) and times[i] <= hi


def _newest_stored(db: Session, event_ids: list[int]) -> dict:
    """{(event_id, asset): the newest stored row} for these events — ONE read for the whole pass (v5.231).

    5.228 stopped measuring what nothing can change, and the box then showed where the rest of the time was: of
    1,699 pairs it measured 11 and skipped 1,688 — and still asked the database 1,699 separate times which row was
    stored (W8, 24 Nov: 7.7 s for the pass with 0.1 s of measuring; 39 to 68 s inside a sweep). The same rows, the
    same choice — the newest by `created_at`, as `.order_by(created_at.desc()).first()` chose it — read together."""
    out: dict = {}
    for i in range(0, len(event_ids), 500):
        rows = (db.query(EventReaction)
                .filter(EventReaction.event_id.in_(event_ids[i:i + 500]), EventReaction.ruleset == RULESET)
                .order_by(EventReaction.created_at.desc(), EventReaction.id.desc()).all())
        for r in rows:
            out.setdefault((r.event_id, r.asset), r)          # the first seen is the newest
    return out


def record_reactions(db: Session, lookback_days: int = 30, now=None) -> int:
    """Write rows for every past event whose window has closed.

    Idempotent, with ONE deliberate exception. The normal case is skip:
    an already-measured (event, asset) is never re-measured, because
    re-measuring is rewriting history.

    The exception is the blind period. Rows recorded before a macro feed
    existed carry `UNKNOWN` legs — and once the feed backfills bars
    covering that same window, the leg becomes genuinely measurable. A row
    that says UNKNOWN while the data sits in the table is not honest
    history, it is a stale answer; and left alone it would drag the
    coverage counters down forever and delay n>=20-30 for no reason.

    So when a stored row has a non-OK macro leg that is now OK, a NEW row
    is written. The old one is never edited (the immutability guard would
    refuse) and never deleted — the read model shows the newest per
    (event, asset) and marks the earlier one superseded, so the blind
    measurement stays visible as part of the record. This terminates:
    an upgrade requires a leg to move from non-OK to OK, which can happen
    at most twice per row.

    v5.228 — a stored row that no measurement could supersede is not
    measured at all (see the block above this function).
    """
    now = now or utcnow()
    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.event_time <= now,
                      EconomicEvent.event_time >= now - timedelta(days=lookback_days))
              .order_by(EconomicEvent.event_time.asc()).all())
    macro_times = _macro_bar_times(
        db, now - timedelta(days=lookback_days, minutes=LEG_WINDOW_BEFORE_MIN),
        now + timedelta(minutes=LEG_WINDOW_AFTER_MIN)) if events else {}
    newest = _newest_stored(db, [ev.id for ev in events])
    written = 0
    for ev in events:
        for asset in (ev.affected_symbols or []):
            if asset in NOT_AN_ASSET:
                continue
            stored = newest.get((ev.id, asset))
            if stored is not None and not any(
                    _has_bar_near(macro_times.get(sym, []), aware(ev.event_time))
                    for sym in _legs_that_could_change(stored)):
                continue                         # nothing could supersede it: not measured
            row = measure_event(db, ev, asset, now=now)
            if row is None:
                continue
            if stored is not None:
                gained = _upgraded_legs(stored, row)
                if not gained:
                    continue
                log.info("re-measuring %s @ event %s: %s became available "
                         "after the blind period", asset, ev.id, gained)
            # THE WRITE ASKS THE TABLE, NOT THE SNAPSHOT. `newest` was read at the start of the pass: another
            # pass (the minute sweep beside the page's Record button) may have written this pair since, and the
            # same measurement stored twice is a duplicate, not history (1,017 on the box, 3 Dec 2026). One
            # indexed read, only when a row is about to be written; the rule is unchanged — a row is written
            # only when nothing is stored or `_upgraded_legs` says it supersedes what is.
            live = (db.query(EventReaction)
                    .filter(EventReaction.event_id == ev.id, EventReaction.asset == asset,
                            EventReaction.ruleset == RULESET)
                    .order_by(EventReaction.created_at.desc(), EventReaction.id.desc()).first())
            if live is not None and live is not stored and not _upgraded_legs(live, row):
                newest[(ev.id, asset)] = live
                continue
            db.add(row)
            db.flush()                           # visible to the read above for the rest of this pass
            newest[(ev.id, asset)] = row         # an asset named twice in one event's list is one row
            written += 1
    if written:
        db.commit()
        log.info("event reaction recorder wrote %d rows (%s)", written, RULESET)
    return written


# A macro feed that simply stops is the one silent failure prefix
# aliasing does NOT fix. Because `DXY_U6` and `DXY_Z6` both land on `DXY`,
# a contract roll costs nothing — but a dead reporter, or a contract
# delisted with no successor, looks identical to a quiet market from the
# table's side. So the newest bar's age is checked and named.
MACRO_STALE_MIN = 120


def macro_feed_health(db: Session, now=None) -> list[dict]:
    """Is each macro leg actually still printing? LIVE / STALE / ABSENT,
    with the weekend accounted for so a closed market is not reported as
    a broken feed."""
    from app.services.market_time import market_status

    now = now or utcnow()
    out = []
    for sym in MACRO_SYMBOLS:
        row = (db.query(Candle).filter(Candle.symbol == sym)
               .order_by(Candle.ts.desc()).first())
        market = market_status(sym, now)
        if row is None:
            out.append({"symbol": sym, "state": "ABSENT", "last": None,
                        "age_min": None, "market_open": market["open"],
                        "note": "no bars ever stored — the reporter is not "
                                "sending this symbol yet"})
            continue
        age = int((now - aware(row.ts)).total_seconds() // 60)
        if not market["open"]:
            state, note = "CLOSED", "market closed — absence is expected here"
        elif age > MACRO_STALE_MIN:
            state = "STALE"
            note = (f"newest bar is {age} minutes old while the market is "
                    f"open — the reporter stopped, or the contract was "
                    f"delisted with no successor. This is NOT a quiet market.")
        else:
            state, note = "LIVE", ""
        # v5.157 — the newest bar is named for what it is: a daily par-yield
        # bar is not an intraday leg, and a 15m T-note PRICE bar is not the
        # yield. The state above is the feed's; the kind rides beside it.
        from app.services.series_identity import NOTE_PRICE, YIELD, bar_kind, is_yield_symbol

        kind = bar_kind(sym, row.close, row.source)
        if is_yield_symbol(sym):
            if kind == NOTE_PRICE:
                note = (note + " · " if note else "") + (
                    f"newest bar ({row.tf}, close {float(row.close):g}) is the retired T-note PRICE, not the "
                    f"yield — no event reaction can measure a {sym} leg from it (series-identity-v1)")
            elif kind == YIELD and row.tf == "1d":
                note = (note + " · " if note else "") + (
                    f"newest bar is the DAILY par-yield bar — context only; the reaction leg reads "
                    f"{'/'.join(PREFERRED_TFS)} bars and {sym} has no intraday yield feed")
        out.append({"symbol": sym, "state": state, "last": aware(row.ts),
                    "age_min": age, "market_open": market["open"], "note": note,
                    "tf": row.tf, "kind": kind})
    return out


# Evidence Law thresholds, stated here so the page and the tests agree.
N_LUCK = 20        # below this, the table is an anecdote
N_JUDGE = 30       # the bot box's agreed bar before promotion is discussed


def reaction_stats(db: Session, asset: str = "") -> dict:
    """Read model. Deliberately reports the SAMPLE before anything else:
    the honest answer at n=3 is 'not enough evidence', and a page that
    leads with a percentage invites the exact mistake this table exists
    to prevent."""
    q = db.query(EventReaction).filter(EventReaction.ruleset == RULESET)
    if asset:
        q = q.filter(EventReaction.asset == asset)
    rows = q.order_by(EventReaction.event_time.desc(),
                      EventReaction.created_at.desc()).all()
    # Newest measurement per (event, asset) is CURRENT; an earlier one is
    # a superseded blind-period row. It stays in the table and stays
    # visible — but counting both would inflate n with the same event
    # measured twice, which is exactly the kind of quiet double-count the
    # Evidence Law exists to stop.
    current, seen = [], set()
    for r in rows:
        key = (r.event_id, r.asset)
        r.superseded = key in seen
        seen.add(key)
        if not r.superseded:
            current.append(r)
    # v5.158 — a current row whose yield leg read OK on T-note PRICE bars
    # (its own y10_base ~108 says so) carries a verdict built on the inverse
    # sign. Until the recorder re-measures it (lookback wider than the
    # sweeper's 30 days: see CHANGELOG 5.158), it is counted apart and never
    # graded; nothing on the row is edited.
    from app.services.series_identity import NOTE_PRICE, bar_kind

    for r in current:
        r.y10_invalid = (r.y10_state == "OK" and bar_kind(Y10, r.y10_base) == NOTE_PRICE)
    invalid = [r for r in current if r.y10_invalid]
    graded = [r for r in current if r.verdict in ("AGREE", "CONFLICT", "MIXED") and not r.y10_invalid]
    n = len(graded)
    by_channel: dict[str, int] = {}
    for r in graded:
        by_channel[r.channel] = by_channel.get(r.channel, 0) + 1
    y10_ok = sum(1 for r in current if r.y10_state in LEG_COUNTS and not r.y10_invalid)
    dxy_ok = sum(1 for r in current if r.dxy_state in LEG_COUNTS)
    y10_note_price = sum(1 for r in current if r.y10_state == "NOTE_PRICE")
    y10_converted = sum(1 for r in current if r.y10_state == CONVERTED)
    return {
        "rows": rows, "n_total": len(current), "n_graded": n,
        "n_superseded": len(rows) - len(current),
        "by_channel": dict(sorted(by_channel.items(), key=lambda kv: -kv[1])),
        "agree": sum(1 for r in graded if r.verdict == "AGREE"),
        "conflict": sum(1 for r in graded if r.verdict == "CONFLICT"),
        "mixed": sum(1 for r in graded if r.verdict == "MIXED"),
        "dxy_coverage": dxy_ok, "y10_coverage": y10_ok,
        # v5.157 — rows whose US10Y leg was the retired T-note PRICE, named apart
        "y10_note_price": y10_note_price,
        # v5.159 — rows whose yield leg is the exact inverse of the note-price move (counted)
        "y10_converted": y10_converted,
        # v5.158 — rows still graded on that leg, awaiting re-measure; never counted
        "y10_invalid": len(invalid),
        "y10_invalid_note": (f"{len(invalid)} row(s) carry a yield leg measured on T-note PRICE bars "
                             f"(the inverse sign) — excluded from the grade until re-measured "
                             f"(record_reactions with a lookback that reaches them)" if invalid else ""),
        "n_luck": N_LUCK, "n_judge": N_JUDGE,
        "enough": n >= N_JUDGE,
        "verdict": ("NOT ENOUGH EVIDENCE" if n < N_LUCK
                    else "LOW SAMPLE" if n < N_JUDGE
                    else "READY TO TEST"),
        "ruleset": RULESET,
        "feeds": macro_feed_health(db),
    }
