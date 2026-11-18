"""📖 THE DESK LEGEND, AS A REGISTRY — every documented state, rendered
once (v5.25, the legend audit).

WHY THIS EXISTS. The desk's "How to read this desk" block documented a
vocabulary — AT ZONE / NEAR / APPROACHING / FAR — that the code could
almost never produce: v4.36's inverted side test swallowed everything
past 0.25 ATR under a state called PASSED, and nobody noticed for
thirteen versions because the legend and the labels were never read
against each other. Then three more screen-vs-legend disagreements in
four days (v5.16 EMA, v5.17 PASSED, v5.19 POSITION OPEN). A legend that
nothing tests is a spec nobody checks.

WHAT THIS IS. One registry of every vocabulary the desk can show: for
each state, the meaning, the question it answers, the read model that
produces it, and a SPECIMEN — and wherever the read model is a pure
function, the specimen is produced BY CALLING IT, so the registry cannot
document a state the code cannot reach. `/desk/legend` renders every
specimen through the SAME macros the live desk uses
(`dash/_desk_macros.html`), and `tests/test_legend_audit_525.py` asserts:

  1. every registered state is reachable (pure functions here; DB-backed
     read models through fixtures in the test);
  2. every registered state RENDERS on /desk/legend — not grepped, rendered;
  3. every ALL-CAPS literal the desk templates compare against is either
     a registered state or an explicitly listed non-state;
  4. retired literals (PASSED) appear nowhere under app/.

NOT A GATE. Nothing here decides anything; it describes the pixels. No
engine reads this module.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

RULE = "legend-audit-v1"

_TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "dash"
# The desk and the file its chips live in. chart.html shares the distance
# vocabulary (the v5.20 regression lived there) but carries the whole
# Market Map's as well, so it is checked separately, for the distance
# subset only (see tests/test_legend_audit_525.py).
SCANNED_TEMPLATES = ("desk.html", "_desk_macros.html")
CHART_TEMPLATE = "chart.html"

# Vocabulary values that were RETIRED and must never come back anywhere
# under app/ — templates and JavaScript included (the v5.20 lesson: a
# rename is not done until every reader is found).
RETIRED_LITERALS = ("PASSED",)
# Files where a retired WORD legitimately survives as a DIFFERENT
# vocabulary. Named, with the reason, so the scan stays app-wide.
RETIRED_EXEMPT = {
    "services/market_memory.py": "PASSED there is the AI grounding verdict "
                                 "(GROUNDED → PASSED / REJECTED → FAILED), "
                                 "not the retired distance state",
}

# ALL-CAPS literals the scanned templates carry that are NOT states.
# Listed explicitly, with the reason, so the completeness check stays
# reviewable instead of silently permissive.
NOT_STATES = {
    "V7": "position origin label — registered under 'origin'",
    "V18": "position origin label — registered under 'origin'",
    "V7_FACT": "provenance tag: a broker fact, not a state",
    "DESK": "provenance tag: desk-derived, not a state",
    "BUY": "direction word (an entry engine's), not a state",
    "UP": "a measured side on a sided NY state, registered with it",
    "PRODUCTION": "card badge: which engine owns the card",
    "UNVALIDATED": "evidence label on every mgmt rule until Phase 2",
    "AT WRITING": "suffix on the brief's data chip once it is historical",
    "CONDITIONS": "prefix match on the verdict CONDITIONS NOT MET",
    "PLAUSIBLE": "prefix match on the verdict PLAUSIBLE — …",
    "NOT_CONFIGURED": "AI grounding verdict shown when no key is set",
}


# ── specimens from PURE read models ──────────────────────────────────

def _distance_specimens() -> list[dict]:
    from app.services.desk import distance_note

    rows = [
        ("AT ZONE", distance_note(4000.0, 4000.5, 10.0, "BUY LIMIT"),
         "price is within 0.25 ATR of the entry level right now"),
        ("NEAR", distance_note(4000.0, 3992.0, 10.0, "BUY LIMIT"),
         "within 1 ATR — could be reached this session"),
        ("APPROACHING", distance_note(4000.0, 3975.0, 10.0, "BUY LIMIT"),
         "1-3 ATR away — likely needs a pullback"),
        ("FAR", distance_note(4000.0, 3600.0, 10.0, "BUY LIMIT"),
         "more than 3 ATR away — not a today setup"),
        ("UNKNOWN", distance_note(None, 4000.0, 10.0, "BUY LIMIT"),
         "an input is missing (price, entry or ATR) — never a guessed distance"),
    ]
    return [{"value": v, "specimen": s, "meaning": m} for v, s, m in rows]


def _side_specimens() -> list[dict]:
    from app.services.desk import distance_note

    return [
        {"value": "AWAITING",
         "specimen": distance_note(4000.0, 3992.0, 10.0, "BUY LIMIT"),
         "meaning": "price is on the side this limit fills FROM — the level "
                    "is still ahead of the market (a BUY LIMIT sits below)"},
        {"value": "THROUGH",
         "specimen": distance_note(3985.0, 3992.0, 10.0, "BUY LIMIT"),
         "meaning": "price has traded past the level — the limit would "
                    "have filled; whether it DID is a broker fact this "
                    "distance cannot see"},
        {"value": "NOT_APPLICABLE",
         "specimen": distance_note(4000.0, 3992.0, 10.0, ""),
         "meaning": "no limit order type — the side question does not arise"},
    ]


def _verdict_specimens() -> list[dict]:
    from app.services.desk import distance_note, validity

    def cand(**over):
        c = {"decision": "BUY", "structure": "HH/HL", "tf": "15m",
             "freshness": "LIVE", "age_min": 3, "rr1": 2.1,
             "distance": distance_note(4000.0, 3992.0, 10.0, "BUY LIMIT")}
        c.update(over)
        return c

    hist = {"key": "HH/HL-BUY", "n": 25, "expectancy": 0.12, "verdict": ""}
    none = {"key": "HH/HL-BUY", "n": 0, "expectancy": None,
            "verdict": "INSUFFICIENT DATA"}
    return [
        {"value": "PLAUSIBLE — conditions hold, sample exists",
         "specimen": validity(cand(), news="LOW", bias="bullish", history=hist),
         "meaning": "every disclosed condition holds AND the setup class "
                    "has a measured sample (n≥20) — the strongest verdict "
                    "this desk can give; it never says the trade is good"},
        {"value": "UNPROVEN — conditions hold, no measured history",
         "specimen": validity(cand(), news="LOW", bias="bullish", history=none),
         "meaning": "conditions hold but this setup class has never been "
                    "scored — a hypothesis to observe, not an edge"},
        {"value": "WATCH ONLY — not reachable now",
         "specimen": validity(cand(distance=distance_note(4000.0, 3600.0, 10.0,
                                                         "BUY LIMIT"), rr1=5.0),
                              news="LOW", bias="bullish", history=hist),
         "meaning": "conditions hold but the entry is beyond NEAR — a limit "
                    "that never fills is not a trade (a big R:R here is "
                    "flagged as INFLATED BY DISTANCE)"},
        {"value": "CONDITIONS NOT MET",
         "specimen": validity(cand(), news="HIGH", bias="bullish", history=hist),
         "meaning": "a hard condition fails (structure, freshness, news, "
                    "bias or R:R) — the levels are shown, the setup is not valid"},
        {"value": "NO SETUP",
         "specimen": validity({"decision": "WAIT", "reasons": ["STRUCTURE_MIXED"]}),
         "meaning": "the lane produced no BUY/SELL — there is nothing to check"},
    ]


# Reason codes a lane can WAIT on. tf lanes (desk.tf_candidate) and the
# shared-snapshot intraday lane (autonomous.decide) have their own sets;
# the test asserts this list equals the literals in both modules.
LANE_REASONS = {
    "NO_HISTORY": "fewer closed bars stored than the timeframe's floor — "
                  "structure is not trustworthy yet (the 200-candle floor "
                  "never lowers)",
    "INSTRUMENT_RETIRED": "the instrument no longer exists — a human-recorded "
                          "retirement (engineering.RETIRED_SYMBOLS, dated, with "
                          "its evidence); its last bars are history, never a "
                          "level (v5.157)",
    "DATA_STALE": "the last CLOSED bar is beyond STALE_BARS × the timeframe "
                  "since its OPEN on the market clock — stale candles "
                  "produce no levels at all (Freshness Law)",
    "NO_ATR": "no ATR could be computed — distance and stops would be "
              "unscaled, so nothing is planned",
    "STRUCTURE_MIXED": "a MEASURED mixed read — swings compared and neither "
                       "HH/HL nor LH/LL; no pullback direction is disclosed",
    "STRUCTURE_UNKNOWN": "the structure could not be measured (too few "
                         "confirmed swings) — UNKNOWN is never MIXED and never "
                         "a direction (structure-v1, box window v5.25)",
    "RR_TOO_LOW": "the disclosed levels give less than the minimum R:R",
    "NEWS_HIGH": "symbol news is HIGH — HIGH blocks every lane",
    "NO_LEVELS": "the shared snapshot carries no structural levels",
    "BIAS_CONFLICT": "the validated bias points against this direction",
}


def _lane_reason_specimens() -> list[dict]:
    return [{"value": k, "meaning": v,
             "specimen": {"decision": "WAIT", "reasons": [k],
                          "note": f"specimen — a lane blocked by {k}"}}
            for k, v in LANE_REASONS.items()]


def _stale_context_specimens() -> list[dict]:
    """v5.202 — the learned clock's word beside DATA_STALE (stale-context-v1).
    Rendered through the lane's own WAIT block, because that is where it
    appears: the reason stays DATA_STALE and the lane stays WAIT."""
    rows = [
        ("SCHEDULED BREAK",
         "30 open-market minutes since this 15m bar opened (limit 45) — the rest of the silence falls in "
         "hours GOLD has printed no 15m bar in for 4 weeks (feed-clock-v1, learned from its own bars); "
         "the market is in that break now",
         "the bar is inside its limit once the symbol's own learned break hours are left out — the "
         "silence is the market's timetable, not the feed. The lane is still WAIT"),
        ("NOT A BREAK",
         "more than 45 open-market minutes have passed since this 15m bar opened (feed-clock-v1) — the "
         "feed was silent while GOLD was open",
         "still over the limit on open-market minutes: no break explains it. A feed that dies inside a "
         "break reads this as soon as the reopened market has run past the limit"),
        ("BREAK UNKNOWN",
         "GOLD's break hours are not learned yet (6 day(s) of 15m bars in the last 28; 14 needed) — the "
         "silence is not explained, and is not assumed to be a break",
         "under two weeks of bars no break is believed — never inferred from silence, so a dead feed "
         "cannot excuse itself by staying dead"),
    ]
    return [{"value": word, "meaning": meaning,
             "specimen": {"decision": "WAIT", "reasons": ["DATA_STALE"],
                          "stale_context": {"rule": "stale-context-v1", "word": word, "note": note}}}
            for word, note, meaning in rows]


def _feed_specimens() -> list[dict]:
    base = {"rule": "feed-diag-v1", "symbol": "GOLD", "tf": "15m",
            "peers_total": 9, "peers_behind": 0, "peers_current": 9,
            "behind_after_min": 30, "cohort_example": [], "note": ""}
    rows = [
        ("LIVE", "newest closed 15m bar is 4m past its close (behind only after 30m)",
         "the newest closed bar is inside the window — no box renders; "
         "absence of a diagnosis is the normal case", {}),
        ("MARKET_CLOSED", "GOLD's market is closed — weekend",
         "a closed market cannot print a newer bar; this age is expected "
         "and is not a feed fault", {"note": "a closed market cannot print a "
                                            "newer bar; this age is expected and "
                                            "is not a feed fault."}),
        ("SYMBOL_ONLY", "8 of 9 tracked 15m feeds are current — GOLD alone is behind",
         "this symbol alone is behind; stored candles CANNOT separate a "
         "stopped feed from a broker session break, so neither is claimed",
         {"peers_current": 8, "peers_behind": 1,
          "note": "stored candles cannot separate a stopped feed for this "
                  "symbol from a broker session break on it. Both look "
                  "exactly like this; neither is claimed here."}),
        ("FEED_WIDE", "7 of 9 tracked 15m feeds are behind too, 6 of them stopped within one bar of GOLD",
         "the whole feed is behind — the platform stopped receiving; "
         "check the reporter before reading anything into the price",
         {"peers_current": 2, "peers_behind": 7,
          "cohort_example": ["SILVER", "US100", "EURUSD"],
          "note": "this is not this symbol's fault — the platform stopped "
                  "receiving. Check the reporter before reading anything "
                  "into the price."}),
        ("NEVER_POSTED", "no 15m candles stored for GOLD at all",
         "nobody has ever sent a bar — not the same fact as stopped",
         {"note": "never posted is not the same fact as stopped — this "
                  "symbol has no history to be behind."}),
        ("CANNOT_SEPARATE", "only 2 comparable 15m peer(s) with data in 7d — too few to tell a platform-wide stop from this symbol's own",
         "too few live peers to answer the cohort question — undiagnosed "
         "rather than guessed; a first-class outcome",
         {"peers_total": 2, "peers_current": 1, "peers_behind": 1,
          "note": "the cohort is the evidence; without one this stays "
                  "undiagnosed rather than guessed."}),
        ("FAULT", "could not read candle coverage: OperationalError: …",
         "the diagnosis itself could not run — named, never a blank panel", {}),
    ]
    return [{"value": v, "meaning": m, "specimen": {**base, "state": v, "detail": d, **x}}
            for v, d, m, x in rows]


def _headline_kind_specimens() -> list[dict]:
    """v5.50 — WHICH KIND OF CLAIM the headline beside the asset is.

    The distinction the geopolitical arm turns on. Severity decides what is
    SHOWN, because importance is not the same as certainty — but the reader
    must always be able to see which of the two they are looking at.
    """
    return [
        {"value": "FIGURE",
         "specimen": {"kind": "FIGURE", "title": "Core CPI m/m", "impact": "HIGH",
                      "bias": "BEARISH", "authority": "a released figure compared "
                      "against its own previous — arithmetic, the stronger claim"},
         "meaning": "a released economic figure compared against its own previous "
                    "by a fixed per-indicator rule. ARITHMETIC: the number either "
                    "moved that way or it did not"},
        {"value": "HEADLINE",
         "specimen": {"kind": "HEADLINE", "title": "Iran issues Code 100, its "
                      "highest armed forces alert", "impact": "HIGH",
                      "category": "CONFLICT", "bias": "BULLISH",
                      "authority": "a keyword match over a headline — an "
                      "INFERENCE, weaker than a released figure"},
         "meaning": "a geopolitical headline matched on keywords. An INFERENCE: it "
                    "cannot read a sentence, only spot a word, and 'agree ceasefire' "
                    "shares its words with 'strikes'. Shown above a lesser FIGURE "
                    "when it is more severe, never because it is more certain — and "
                    "the released number is then listed beneath it, not hidden"},
    ]


def _headline_bias_specimens() -> list[dict]:
    """v5.49 — the asset headline's bias vocabulary.

    Three states and two of them are absences, which is the point: a
    scheduled release and an unmapped symbol are not the same silence, and
    neither is a flat market.
    """
    base = {"rule": "asset-headline-v1", "symbol": "GOLD", "present": True,
            "title": "Core CPI m/m", "impact": "HIGH", "minutes": -35,
            "released": True, "usd": "USD Bullish", "bias": "BEARISH",
            "why": "0.4 vs 0.2 previous → USD Bullish; GOLD is stated INVERSE "
                   "to the dollar, so the bias flips"}
    return [
        {"value": "BEARISH", "specimen": base,
         "meaning": "the released figure moved the dollar's way and this asset "
                    "is stated INVERSE to the dollar, so its bias flips. A "
                    "stated convention (reaction.INVERSE_TO_DXY), not a "
                    "measured fact"},
        {"value": "BULLISH",
         "specimen": {**base, "usd": "USD Bearish", "bias": "BULLISH",
                      "why": "0.1 vs 0.3 previous → USD Bearish; GOLD is stated "
                             "INVERSE to the dollar, so the bias flips"},
         "meaning": "the mirror image — the dollar weakened on the release and "
                    "this asset is inverse to it"},
        {"value": "UNKNOWN",
         "specimen": {**base, "released": False, "minutes": 95,
                      "usd": "UNKNOWN", "bias": "UNKNOWN",
                      "why": "not released yet — a scheduled event has no "
                             "figure, so it carries no bias"},
         "meaning": "no bias is taken. Three different reasons reach it and "
                    "each says which: not released yet, no stated direction "
                    "rule for that indicator, or no event maps to this symbol "
                    "at all. NEVER shown because the market looks calm — the "
                    "feed is the economic calendar only, and geopolitical news "
                    "cannot appear here at all"},
    ]


def _trend_specimens() -> list[dict]:
    base = {"tf": "15m", "state": "OK", "reason": "", "bars": 260,
            "ema200": 4012.3, "price": 4030.1, "dist_pct": 0.44,
            "slope": "rising", "label": "UP", "label_state": "TREND",
            "label_reason": "", "age_s": 300}
    return [
        {"value": "TREND", "specimen": base,
         "meaning": "a real trend label (UP / DOWN / MIXED) from 200+ closed "
                    "bars that are fresh on the market clock"},
        {"value": "NO_DATA",
         "specimen": {**base, "state": "UNKNOWN", "bars": 140, "ema200": None,
                      "label": "UNKNOWN", "label_state": "NO_DATA",
                      "reason": "insufficient history (140/200 bars)",
                      "label_reason": "no EMA200 exists yet — 140 of 200 closed bars stored"},
         "meaning": "no EMA200 exists — fewer than 200 closed bars on that "
                    "timeframe; an EMA200 from less is a different number "
                    "wearing the same label, so none is computed at all"},
        {"value": "WITHHELD",
         "specimen": {**base, "state": "STALE", "label": "UNKNOWN",
                      "label_state": "WITHHELD", "age_s": 5 * 3600,
                      "reason": "newest closed bar is 5h old on the market "
                                "clock — this described the market then, not now",
                      "label_reason": "the EMA200 and slope below are real and "
                                      "were computed from 260 closed bars — the "
                                      "TREND LABEL is withheld because those "
                                      "bars are stale, not because they are missing"},
         "meaning": "the EMA200 and slope are real; only the trend LABEL is "
                    "held back because the bars are stale — a stale slope "
                    "must never be read as a live trend"},
    ]


def _outlook_row(now, *, hours_left=80, scenarios=None):
    from app.models.trading import Outlook

    return Outlook(symbol="GOLD", horizon="weekly",
                   thesis="specimen thesis — a range with two named edges",
                   source="specimen author", rule="outlook-v1",
                   evidence="UNVALIDATED",
                   created_at=now - timedelta(hours=40),
                   valid_until=now + timedelta(hours=hours_left),
                   scenarios=scenarios if scenarios is not None else [
                       {"when": "above", "level": 4050.0,
                        "reading": "range break — continuation"},
                       {"when": "below", "level": 3950.0,
                        "reading": "range failure — reversal"}])


def _outlook_specimens() -> list[dict]:
    from app.services.outlook import _render

    now = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc)
    note = "last CLOSED 15m bar"
    active = _render(_outlook_row(now), "weekly", 4000.0, note, now)
    trig = _render(_outlook_row(now), "weekly", 4080.0, note, now)
    unk = _render(_outlook_row(now), "weekly", None, "no closed bar", now)
    expired = _render(_outlook_row(now, hours_left=-30), "weekly", 4000.0, note, now)
    absent = _render(None, "weekly", 4000.0, note, now)
    mismatch = {"present": False, "horizon": "weekly", "state": "MISMATCH",
                "note": "OUTLOOK IDENTITY MISMATCH — asked for GOLD, storage "
                        "returned DXY (outlook id 7); refusing to display "
                        "another asset's outlook"}
    return [
        {"value": "ACTIVE · INTACT", "state": "ACTIVE", "condition": "INTACT",
         "specimen": active,
         "meaning": "inside its validity window (a CLOCK fact) and no leg "
                    "has been crossed (a PRICE fact) — two questions, "
                    "two answers"},
        {"value": "ACTIVE · TRIGGERED", "state": "ACTIVE", "condition": "TRIGGERED",
         "specimen": trig,
         "meaning": "still inside its window, but a level has been crossed — "
                    "ACTIVE does not mean the levels still hold"},
        {"value": "ACTIVE · UNKNOWN", "state": "ACTIVE", "condition": "UNKNOWN",
         "specimen": unk,
         "meaning": "inside its window with no closed price to judge the "
                    "levels against — recorded, not graded; never "
                    "guessed INTACT"},
        {"value": "EXPIRED", "state": "EXPIRED", "condition": expired["condition"],
         "specimen": expired,
         "meaning": "the newest row lapsed and nothing replaced it — the "
                    "standing view is a GAP, never the lapsed opinion "
                    "carried forward"},
        {"value": "ABSENT", "state": "ABSENT", "condition": None,
         "specimen": absent,
         "meaning": "no outlook recorded for this horizon — the desk never "
                    "invents one"},
        {"value": "MISMATCH", "state": "MISMATCH", "condition": None,
         "specimen": mismatch,
         "meaning": "storage returned another asset's outlook — fail closed, "
                    "loudly; DXY is a context input, never a fallback"},
    ]


def _price_at_writing_specimens() -> list[dict]:
    return [
        {"value": "MEASURED",
         "specimen": {"state": "MEASURED", "price": 3988.4,
                      "note": "1d close of 01 Sep — the bar covering the writing moment"},
         "meaning": "measured from stored candles at the moment the outlook "
                    "was written — never a back-filled column"},
        {"value": "UNKNOWN",
         "specimen": {"state": "UNKNOWN", "price": None,
                      "note": "no stored bar covers that moment"},
         "meaning": "no stored bar covers that moment — UNKNOWN, not invented"},
    ]


def _source_kind_specimens() -> list[dict]:
    return [
        {"value": "AUTO", "specimen": {"source_kind": "AUTO", "source": "bot box auto-weekly-v1"},
         "meaning": "an auto-generated thesis — must never read as Shyam's own view"},
        {"value": "HUMAN", "specimen": {"source_kind": "HUMAN", "source": "Shyam"},
         "meaning": "a named human author"},
        {"value": "UNKNOWN", "specimen": {"source_kind": "UNKNOWN", "source": ""},
         "meaning": "the post carried no source — unknown, not assumed human"},
    ]


def _leg_specimens() -> list[dict]:
    from app.services.outlook import _grade_leg

    day = timedelta(days=1)
    t0 = datetime(2026, 8, 24, tzinfo=timezone.utc)
    bars = [SimpleNamespace(ts=t0 + i * day, close=c)
            for i, c in enumerate((3990.0, 4005.0, 4020.0, 4061.0, 4030.0))]
    leg_up = {"when": "above", "level": 4050.0, "reading": "range break"}
    leg_dn = {"when": "below", "level": 3900.0, "reading": "range failure"}
    return [
        {"value": "TRIGGERED", "specimen": _grade_leg(leg_up, bars, 7),
         "meaning": "a CLOSED 1d bar inside the window crossed the level"},
        {"value": "NOT TRIGGERED", "specimen": _grade_leg(leg_dn, bars, 7),
         "meaning": "no 1d close crossed it AND ≥60% of the window is stored — "
                    "a negative proven from a full series"},
        {"value": "UNKNOWN", "specimen": _grade_leg(leg_dn, bars[:2], 7),
         "meaning": "the window is gapped (or the leg malformed) — absence of a "
                    "crossing cannot be proven, so nothing is claimed"},
    ]


def _spread_specimens() -> list[dict]:
    return [
        {"value": "LIVE",
         "specimen": {"spread": 0.23, "points": 23, "state": "LIVE",
                      "age_min": 2.0, "source": "mt5_tick_sampler"},
         "meaning": "a sample younger than SPREAD_MAX_AGE_MIN, with its age and source"},
        {"value": "STALE",
         "specimen": {"spread": None, "state": "STALE", "age_min": 47.0,
                      "note": "last sample 47m old (limit 10m) — recorded as UNKNOWN"},
         "meaning": "the last sample is too old — an old spread is not a "
                    "small spread; it is recorded as UNKNOWN"},
        {"value": "UNKNOWN",
         "specimen": {"spread": None, "state": "UNKNOWN",
                      "note": "bot box has not shipped a spread for this symbol"},
         "meaning": "no sample has ever been posted — UNKNOWN, never tight"},
    ]


def _spread_history_specimens() -> list[dict]:
    at = datetime(2026, 9, 2, 15, 0, tzinfo=timezone.utc)
    base = {"rule": "spread-history-v1", "symbol": "NVDA", "days": 7, "by": "tier"}
    return [
        {"value": "MEASURED",
         "specimen": {**base, "state": "MEASURED", "n": 53,
                      "buckets": [{"bucket": "REGULAR", "n": 41, "median": 0.02,
                                   "min": 0.01, "max": 0.04, "newest": 0.02, "newest_at": at},
                                  {"bucket": "AFTER_MARKET", "n": 12, "median": 0.05,
                                   "min": 0.03, "max": 0.09, "newest": 0.05, "newest_at": at}],
                      "note": "53 sample(s) in 7d, bucketed by New York liquidity tier AT THE SAMPLE MOMENT"},
         "meaning": "samples exist in the window — regular and after-hours "
                    "side by side, each bucket its own measurement"},
        {"value": "NO_HISTORY",
         "specimen": {**base, "state": "NO_HISTORY", "n": 0, "buckets": [],
                      "note": "no spread samples stored in the window — UNKNOWN, not tight"},
         "meaning": "no samples in the window — UNKNOWN stays the honest fallback"},
    ]


def _freshness_specimens() -> list[dict]:
    from app.services.freshness import from_age

    return [
        {"value": "LIVE", "specimen": from_age(12.0, 45.0, "candle").as_dict(),
         "meaning": "inside its freshness window — usable"},
        {"value": "STALE", "specimen": from_age(90.0, 45.0, "candle").as_dict(),
         "meaning": "exists but too old — INVALID for decisions, never neutral"},
        {"value": "UNKNOWN", "specimen": from_age(None, 45.0, "candle").as_dict(),
         "meaning": "no data at all — proves nothing (missing news ≠ calm)"},
        {"value": "INVALID",
         "specimen": {"state": "INVALID", "age_min": 3.0, "limit_min": 45.0,
                      "detail": "present but failed validation"},
         "meaning": "present but failed validation"},
    ]


def _market_specimens() -> list[dict]:
    from app.services.market_time import market_status

    wed = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc)
    sat = datetime(2026, 9, 5, 12, 0, tzinfo=timezone.utc)
    return [
        {"value": "OPEN · 24/5", "specimen": market_status("GOLD", wed),
         "meaning": "inside the trading week — a pending order can fill"},
        {"value": "OPEN · 24/7", "specimen": market_status("BTCUSD", sat),
         "meaning": "crypto — trades through the weekend"},
        {"value": "CLOSED", "specimen": market_status("GOLD", sat),
         "meaning": "weekend — the levels are the last data the market printed "
                    "(fresh on the MARKET clock, not the wall clock); nothing "
                    "can fill before reopen"},
    ]


def _drift_specimens() -> list[dict]:
    clears = datetime(2026, 9, 2, 12, 45, tzinfo=timezone.utc)
    base = {"rule": "ref-drift-v1", "threshold_atr": 1.0,
            "snapshot_price": 4000.0, "clears_at": clears,
            "event_in_window": None, "current_price": 4004.0,
            "delta": 4.0, "delta_pct": 0.1, "drift_atr": 0.4,
            "latest_bar_ts": clears - timedelta(minutes=15), "latest_bar_tf": "15m"}
    return [
        {"value": "OK", "specimen": {**base, "state": "OK",
                                     "reason": "within 1.0 ATR of the reference"},
         "meaning": "the market is within the operational threshold of the "
                    "reference this view was computed against"},
        {"value": "MOVED",
         "specimen": {**base, "state": "MOVED", "current_price": 4025.3,
                      "delta": 25.3, "delta_pct": 0.63, "drift_atr": 2.53,
                      "reason": "price moved 2.53 ATR(15m) since this reference "
                                "was computed — operational threshold 1.0 ATR "
                                "(BB_REFRESH_DRIFT_ATR), not a trading rule"},
         "meaning": "the structural reference predates the current move — every "
                    "card says DECISION BLOCKED until the next 15m close; no "
                    "verdict, level or stop changes, and it is not a gate"},
        {"value": "UNKNOWN",
         "specimen": {**base, "state": "UNKNOWN", "clears_at": None,
                      "reason": "no reference price in this snapshot"},
         "meaning": "no reference price, no fine bars or no ATR to scale with — "
                    "UNKNOWN, never guessed"},
    ]


def _ny_specimens() -> list[dict]:
    from app.services.mgmt import NY_STATES, _SIDED_STATES

    meaning = {
        "WAIT": "before the NY open — the pre-NY range is forming",
        "WATCH": "NY open, range set, nothing has broken yet",
        "BREAKOUT_DEVELOPING": "a 15m close beyond the range edge, not yet confirmed",
        "BREAKOUT_CONFIRMED": "a confirmed close beyond the edge — side and level named",
        "FAILED_BREAKOUT": "the break closed back inside the range",
        "RETEST": "price returned to the broken edge",
        "CONTINUATION": "the break held and extended",
        "REVERSAL": "the opposite edge broke after a break",
        "HIGH_NEWS_RISK": "a high-impact event inside the window — the lane stands down",
        "NO_TRADE": "the session produced no tradeable state",
        "FAULT": "the state could not be computed — named, never a blank panel",
    }
    out = []
    for st in NY_STATES:
        sided = st in _SIDED_STATES
        out.append({"value": st, "meaning": meaning.get(st, ""),
                    "specimen": {"state": st, "side": "UP" if sided else None,
                                 "level": 4012.5 if sided else None,
                                 "expired": False}})
    return out


def _position_state_specimens() -> list[dict]:
    from app.services.mgmt import POSITION_STATES

    meaning = {
        "ENTRY": "just opened — no management event yet",
        "IN_PROFIT": "price has moved in the position's favour",
        "BREAKEVEN": "the stop can sit at entry",
        "TP1": "the first target has been reached",
        "TRAIL": "trailing behind structure",
        "TP2": "the second target has been reached",
        "CLOSED": "the broker reports it closed",
        "WARNING": "price is approaching the hard invalidation",
        "BREAKOUT_FAILURE": "the move that justified the entry failed",
        "EXIT": "the rules say leave — advice only, nothing here acts",
        "NO_STOP": "the row carries no stop — no invalidation exists to manage against",
        "TREND_CONTINUING": "runner: structure continues (shadow only)",
        "TREND_WEAKENING": "runner: structure weakening (shadow only)",
        "TREND_REVERSAL": "runner: structure reversal confirmed (shadow only)",
        "STOP_THROUGH": "price CLOSED beyond the broker stop — either the ticket "
                        "is already closed and the platform was not told, or the "
                        "stop is not where the row says; verify in MT5, nothing "
                        "here can",
    }
    return [{"value": st, "meaning": meaning.get(st, ""),
             "specimen": {"state": st}} for st in POSITION_STATES]


def _action_specimens() -> list[dict]:
    from app.services.mgmt import MGMT_ACTIONS

    meaning = {
        "HOLD": "nothing to do", "PROTECT": "move the stop to protect",
        "MOVE_SL": "move the stop to a named level", "TP1": "take the first target",
        "TRAIL": "trail the stop", "EXIT_WARNING": "the hard invalidation is close",
        "EXIT": "leave", "TRAIL_STRUCTURE": "runner: trail behind structure",
        "PROTECT_TIGHT": "runner: tighten protection",
        "EXIT_RUNNER": "runner: structure reversal — exit the runner",
    }
    return [{"value": a, "meaning": meaning.get(a, "") + " — every action is ADVICE "
             "journaled UNVALIDATED; no Desk→MT5 path exists",
             "specimen": a} for a in MGMT_ACTIONS]


def _origin_specimens() -> list[dict]:
    return [
        {"value": "V7", "specimen": "V7", "meaning": "attributed to a v7 signal by signal_id"},
        {"value": "V18", "specimen": "V18", "meaning": "attributed to a v18 council decision by signal_id"},
        {"value": "ORPHAN", "specimen": "ORPHAN",
         "meaning": "no signal attribution — manual or unknown; the origin is "
                    "never guessed from symbol and direction"},
    ]


def _position_card_specimens() -> list[dict]:
    from app.services.position_state import card_for_side, position_state

    def pos(side, ticket, origin="V7"):
        return {"position": {"side": side, "ticket": ticket, "origin": origin}}

    none = position_state([])
    buy = position_state([pos("BUY", "1")])
    hedged = position_state([pos("BUY", "1"), pos("SELL", "2")])
    multi = position_state([pos("SELL", "1"), pos("SELL", "2")])
    unknown = position_state([pos("?", "1", "ORPHAN")])
    return [
        {"value": "NONE", "state": none["state"], "specimen": card_for_side("BUY", none),
         "meaning": "no broker position — entry logic applies (no card renders)"},
        {"value": "POSITION OPEN", "state": buy["state"],
         "specimen": card_for_side("BUY", buy),
         "meaning": "a real position of THIS side is open — the entry question is closed"},
        {"value": "ENTRY CLOSED", "state": buy["state"],
         "specimen": card_for_side("SELL", buy),
         "meaning": "the OTHER side is open — this side's entry is closed too; "
                    "a trade here would be a hedge, a management decision"},
        {"value": "POSITIONS OPEN", "state": hedged["state"],
         "specimen": card_for_side("BUY", hedged),
         "meaning": "hedged — both directions open; each leg is managed on its own"},
        {"value": "POSITION OPEN ×n", "state": multi["state"],
         "specimen": card_for_side("SELL", multi),
         "meaning": "several positions of one side — the count is shown, never netted"},
        {"value": "POSITION OPEN — SIDE UNKNOWN", "state": unknown["state"],
         "specimen": card_for_side("BUY", unknown),
         "meaning": "the broker reported a position without a side — stale or "
                    "mismatched data, named; the side is never inferred"},
    ]


def _fail_soft_specimens() -> list[dict]:
    from app.services.fail_soft import fail_soft_of

    used = fail_soft_of({"status": "approved", "fail_soft": True,
                         "fail_soft_reason": "council API error", "fail_soft_count": 1})
    return [
        {"value": "TRADED WITHOUT COUNCIL", "specimen": used,
         "meaning": "the brain approved on Pine trust because the council API "
                    "was down — a bounded exception to Iron Rule 1 (max "
                    "FAILSOFT_MAX_PER_DAY, then fail closed); named on every row"},
        {"value": "(not used)", "specimen": fail_soft_of({"status": "approved",
                                                          "fail_soft": False}),
         "meaning": "the ordinary row — renders nothing; absence never becomes "
                    "a 'council-verified' badge"},
    ]


def _brief_specimens() -> list[dict]:
    from app.routers.intel import _brief_age

    now = datetime.now(timezone.utc)
    live = SimpleNamespace(generated_at=now - timedelta(minutes=5), kind="NEWYORK",
                           session="NEWYORK", price=4000.0, data_state="LIVE")
    old = SimpleNamespace(generated_at=now - timedelta(hours=8, minutes=46),
                          kind="NEWYORK", session="NEWYORK", price=3941.0,
                          data_state="LIVE")
    return [
        {"value": "LIVE", "specimen": {"age": _brief_age(live), "brief": live},
         "meaning": "written inside the candle-freshness window — speaks for now"},
        {"value": "HISTORICAL", "specimen": {"age": _brief_age(old), "brief": old},
         "meaning": "older than the platform's own candle-freshness window — "
                    "a frozen snapshot; the band shows brief price vs desk "
                    "price so the difference reads as the market moving"},
    ]


def _bar_clock_specimens() -> list[dict]:
    from app.services.bar_clock import bar_age

    ref = datetime(2026, 9, 2, 22, 21, tzinfo=timezone.utc)
    return [
        {"value": "fresh", "specimen": bar_age(ref - timedelta(minutes=21), "15m", ref, 3),
         "meaning": "since-open age is within STALE_BARS × the timeframe — the "
                    "gate basis is SINCE OPEN on every page"},
        {"value": "stale", "specimen": bar_age(ref - timedelta(minutes=50), "15m", ref, 3),
         "meaning": "since-open age beyond the window — STALE even though "
                    "'since close' reads a bar shorter"},
        {"value": "no bar", "specimen": bar_age(None, "15m", ref, 3),
         "meaning": "no bar at all — no age is invented"},
    ]


def _news_specimens() -> list[dict]:
    q = {"calendar_risk": "how close is the next HIGH-impact event on ANY asset?",
         "symbol_news": "does that event affect THIS symbol, and how close?",
         "event_window": "strongest impact class recorded in ±24h for this symbol, released events included"}
    vocab = {"calendar_risk": ("HIGH", "ELEVATED", "LOW", "UNKNOWN"),
             "symbol_news": ("HIGH", "ELEVATED", "LOW", "UNKNOWN"),
             "event_window": ("HIGH", "MEDIUM", "LOW", "NONE_RECORDED", "UNKNOWN")}
    out = []
    for dim, values in vocab.items():
        for v in values:
            out.append({"value": f"{dim} {v}", "meaning": (
                "UNKNOWN is never LOW — an empty or dead calendar proves nothing"
                if v == "UNKNOWN" else "the value this dimension carries for its own question"),
                "specimen": {"dim": dim, "label": dim.replace("_", " "), "value": v,
                             "question": q[dim], "scope": "specimen",
                             "detail": f"specimen — {dim} reads {v}",
                             "alarming": v in ("HIGH", "ELEVATED", "UNKNOWN"),
                             "note": ("this is the dimension the planner's NEWS gate reads"
                                      if dim == "symbol_news" else "")}})
    return out


# ── the registry ─────────────────────────────────────────────────────

def registry() -> list[dict]:
    """Every documented vocabulary, each state with a specimen. Never
    raises: a group whose specimen builder fails becomes a FAULT row, so
    the legend page can never blank a panel."""
    spec = [
        ("distance", "Distance to entry", "how far is price from the entry level, in this lane's own ATR?",
         "desk.distance_note", "desk-distance", "distance", _distance_specimens,
         "AT ZONE ≤0.25 ATR · NEAR ≤1 ATR · APPROACHING ≤3 ATR · FAR beyond that. "
         "Measured to the ENTRY LEVEL only; whether an order there filled is a broker fact."),
        ("side", "Limit side", "which side of the limit is price on, in fill terms?",
         "desk.distance_note", "desk-distance", "distance_compact", _side_specimens,
         "a separate question from distance (v5.17): a BUY LIMIT sits BELOW the market and fills when price falls TO it."),
        ("verdict", "WHY verdict", "which disclosed conditions hold, and is there a measured sample?",
         "desk.validity", "auto-v1 validity", "why", _verdict_specimens,
         "the WHY block never says a trade is good — PLAUSIBLE is the ceiling, and only with a sample."),
        ("lane_reason", "Lane WAIT reasons", "why did this lane produce no levels?",
         "desk.tf_candidate / autonomous.decide", "auto-v1", "lane_wait", _lane_reason_specimens,
         "levels are never manufactured to fill the box; every WAIT names its gate."),
        ("stale_context", "Stale lane — break or feed?", "is this lane's silence the market's timetable, or the feed?",
         "desk.stale_context", "stale-context-v1", "lane_wait", _stale_context_specimens,
         "a word BESIDE the DATA_STALE gate, measured by the learned feed clock over open-market minutes only; "
         "the gate is unchanged, the engines and the recorder never read it (v5.202)."),
        ("feed", "Feed diagnosis", "is this symbol behind ALONE, or is the whole feed behind with it?",
         "feed_diag.feed_diagnosis", "feed-diag-v1", "feed", _feed_specimens,
         "decided from the cohort of every other tracked feed; never concludes retired or not-expected from silence."),
        ("headline_kind", "Asset headline claim kind", "is this line a released figure or a matched headline?",
         "news_lens.headline_for", "asset-headline-v1", "headline_kind", _headline_kind_specimens,
         "severity decides what is SHOWN because importance is not certainty; `kind` says which kind of "
         "claim it is. A FIGURE is arithmetic; a HEADLINE is an inference over keywords."),
        ("headline_bias", "Asset headline bias", "what does this asset's own headline imply for it?",
         "news_lens.asset_headline", "asset-headline-v1", "headline_bias", _headline_bias_specimens,
         "per-symbol by construction — no fallback to a global event, because a fallback prints the "
         "same headline beside all twenty markets. Economic calendar only: geopolitical news is not "
         "in the feed and silence here is not a quiet world."),
        ("trend", "Trend context label_state", "does a trend label exist, and if not, why not?",
         "trend_context.ema200_context", "trend-ctx-v1", "trend", _trend_specimens,
         "two different absences, never one word: no EMA200 (under 200 bars) vs trend WITHHELD (stale bars)."),
        ("outlook", "Outlook state × condition", "is the outlook inside its window (clock), and have its levels held (price)?",
         "outlook._render / outlook.board", "outlook-v1", "outlook", _outlook_specimens,
         "ACTIVE is a clock state; INTACT / TRIGGERED / UNKNOWN is the price answer. An expired outlook with no successor is a GAP."),
        ("price_at_writing", "Price at writing", "what did price read when this outlook was written?",
         "outlook.price_at", "outlook-v1", "paw", _price_at_writing_specimens,
         "measured from stored candles, never a back-filled column."),
        ("source_kind", "Outlook authorship", "who wrote this thesis?",
         "outlook.board", "outlook-v1", "source_kind", _source_kind_specimens,
         "an auto-generated thesis must never read as Shyam's own view."),
        ("leg", "Scorecard leg verdict", "did a CLOSED 1d bar inside the window cross this level?",
         "outlook._grade_leg", "outlook-score-v1", "leg", _leg_specimens,
         "a window under 60% stored refuses the negative; no leg is ever blank."),
        ("spread", "Spread", "how wide was the spread at the last sample, and how old is that sample?",
         "collector.current_spread", "spread-v1", "spread", _spread_specimens,
         "an old sample is UNKNOWN, never a tight spread (SPREAD_MAX_AGE_MIN)."),
        ("spread_history", "Spread history", "what did the spread read in each liquidity tier / session over the window?",
         "spread_history.spread_history", "spread-history-v1", "spread_history", _spread_history_specimens,
         "one row per sample, bucketed at the sample moment; the chip beside it is only the newest sample."),
        ("freshness", "Freshness (candles · bias)", "is this data stream inside its freshness window?",
         "freshness.from_age", "freshness-v1", "freshness", _freshness_specimens,
         "one vocabulary for every stream; STALE is INVALID for decisions, never neutral."),
        ("market", "Market status", "can this market FILL an order right now?",
         "market_time.market_status", "market-clock", "market", _market_specimens,
         "weekend: FX/metals/indices closed, crypto stays open — approximate; exact minutes are broker-dependent."),
        ("drift", "Reference drift", "did the market leave the price this view was computed against?",
         "desk.reference_drift", "ref-drift-v1", "drift", _drift_specimens,
         "operational threshold BB_REFRESH_DRIFT_ATR — a data-refresh safeguard, NOT a gate; it clears only at the next 15m close."),
        ("ny", "New York lane state", "what did the market DO around the NY open, from closed 15m bars?",
         "mgmt.ny_state", "ny-v1", "ny", _ny_specimens,
         "judged live, never journaled as advice; UNVALIDATED until the desk_messages replay."),
        ("position", "Position card", "is a broker position open on this symbol, and on which side?",
         "position_state.position_state / card_for_side", "position-state-v1", "position", _position_card_specimens,
         "CURRENT BROKER POSITION > MANAGEMENT STATE > ENTRY SIGNAL > EXPIRED PLAN; a side is never inferred."),
        ("position_lifecycle", "Position lifecycle state", "where is this open position in its life?",
         "mgmt.assess_position", "mgmt-v1", "pos_state", _position_state_specimens,
         "computed fresh each render from the broker row and closed bars; the journal records, the panel shows."),
        ("action", "Management action", "what do the management rules advise for this position?",
         "mgmt.assess_position", "mgmt-v1", "action", _action_specimens,
         "advice only, journaled UNVALIDATED; the entry engine's words WAIT/BUY/SELL/REJECT never appear here."),
        ("origin", "Position origin", "which system does this broker position belong to?",
         "mgmt._origin", "mgmt-v1", "origin", _origin_specimens,
         "attribution by signal_id only; ORPHAN is a named fact, never a guess."),
        ("fail_soft", "Fail-soft", "did the council actually see this approval?",
         "fail_soft.fail_soft_of", "fail-soft (brain policy)", "fail_soft", _fail_soft_specimens,
         "the policy is the brain's; the platform names it on every decision row."),
        ("brief", "Brief age", "is this brief a reading of the market NOW, or a frozen snapshot?",
         "intel._brief_age", "brief-age (STALE_BARS × 15m)", "brief", _brief_specimens,
         "a brief is written once per session block, so by design it is historical most of its life."),
        ("bar_clock", "Bar clock", "how old is the newest closed bar, measured from which anchor?",
         "bar_clock.bar_age", "bar-clock-v1", "bar_clock", _bar_clock_specimens,
         "both anchors, always; the gate basis is SINCE OPEN and did not move."),
        ("news", "News lens", "three questions, not three opinions — which one is this value answering?",
         "news_lens.news_lens", "news-lens-v1", "news", _news_specimens,
         "different words across the three dimensions is the normal case; only symbol_news is a gate input."),
    ]
    out = []
    for key, title, question, source, rule, render, build, note in spec:
        try:
            states = build()
            fault = ""
        except Exception as exc:                 # noqa: BLE001 — a row, never a blank
            states, fault = [], f"{type(exc).__name__}: {str(exc)[:140]}"
        out.append({"key": key, "title": title, "question": question,
                    "source": source, "rule": rule, "render": render,
                    "note": note, "states": states, "fault": fault})
    return out


def documented_values() -> dict[str, set[str]]:
    """The state literals the registry documents, per group — what the
    templates are allowed to compare against."""
    vals: dict[str, set[str]] = {}
    for g in registry():
        s = set()
        for st in g["states"]:
            s.add(st["value"])
            for k in ("state", "condition"):
                if st.get(k):
                    s.add(st[k])
        vals[g["key"]] = s
    return vals


_LITERAL = re.compile(r"'([A-Z][A-Z0-9_]*(?: [A-Z0-9_]+)*)'")


def template_literals(names=SCANNED_TEMPLATES) -> dict[str, set[str]]:
    """Every ALL-CAPS single-quoted literal in the scanned templates, per
    file. These are the words the pixels branch on."""
    out = {}
    for name in names:
        text = (_TEMPLATES / name).read_text(encoding="utf-8")
        out[name] = set(_LITERAL.findall(text))
    return out


def audit() -> dict:
    """Documented vs rendered vs compared. Three sets a reader can check
    on the page and a test can assert on."""
    docs = documented_values()
    documented = set().union(*docs.values()) if docs else set()
    # Composite display values ("ACTIVE · INTACT", "OPEN · 24/5") are
    # registry labels, not template literals; their parts are registered
    # under state/condition above.
    lits = template_literals()
    compared = set().union(*lits.values()) if lits else set()
    unregistered = sorted(w for w in compared
                          if w not in documented and w not in NOT_STATES)
    retired_hits = _retired_hits()
    n_states = sum(len(g["states"]) for g in registry())
    return {"rule": RULE, "groups": len(docs), "states": n_states,
            "documented": sorted(documented), "compared": sorted(compared),
            "unregistered": unregistered, "not_states": NOT_STATES,
            "retired": RETIRED_LITERALS, "retired_hits": retired_hits,
            "scanned": list(SCANNED_TEMPLATES),
            "chart_distance": sorted(chart_distance_literals()),
            "chart_distance_ok": chart_distance_literals() <= docs.get("distance", set()),
            "ok": (not unregistered and not retired_hits
                   and chart_distance_literals() <= docs.get("distance", set()))}


def _retired_hits() -> list[str]:
    """Files under app/ that still carry a retired literal as a quoted
    word (templates, JavaScript and Python alike)."""
    root = Path(__file__).resolve().parents[1]
    hits = []
    for path in root.rglob("*"):
        if path.suffix not in (".py", ".html", ".js") or path.name == "legend.py":
            continue
        rel = str(path.relative_to(root))
        if rel in RETIRED_EXEMPT:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lit in RETIRED_LITERALS:
            if re.search(rf"['\"]{re.escape(lit)}['\"]", text):
                hits.append(f"{rel}: {lit}")
    return sorted(hits)


def chart_distance_literals() -> set[str]:
    """The distance-vocabulary words chart.html compares against — the
    v5.20 regression: a retired state survived in a template comparison
    for three versions because only .py was grepped."""
    text = (_TEMPLATES / CHART_TEMPLATE).read_text(encoding="utf-8")
    m = re.search(r"bdist\.get\('state'\) in \(([^)]*)\)", text)
    return set(re.findall(r"'([A-Z ]+)'", m.group(1))) if m else set()
