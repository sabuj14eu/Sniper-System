"""🏛 MACRO ENGINE V1 (macro-engine-v1, v5.136) — a data-driven read of the
US economy in the Federal Reserve's analytical STYLE: many indicators, each
compared with its own history, its own forecast and its previous reading;
grouped into the questions the Fed asks (inflation, labour, growth, demand,
activity, policy, financial conditions); and then translated — by weights
that are printed, configurable and NOT claimed to be validated — into a
macro context for the dollar, gold, silver and the Nasdaq.

WHAT IT IS NOT. Not the Fed's model (undisclosed; nothing here claims
equivalence). Not a signal: no engine reads it, it gates nothing, it
reaches no executor (Iron Rule 1; tested). Not a rule-book of bullish /
bearish words: every number is a measured z-score against the series' own
distribution, and every verdict prints the contributions that made it,
including the ones that disagree.

THE ONE LAW THAT SHAPES THE CODE: PARTIAL IS A RESULT. A missing input
lowers completeness and confidence for the component it belongs to; it
never blanks a sibling. UNKNOWN is said per indicator, per component and
per layer, and it is not contagious. A thin sample is printed as thin
(PRELIMINARY), never used to refuse an answer the data supports.

FIVE LAYERS, KEPT APART ON THE PAGE, because an 80/100 score is not an
80% probability:
  data completeness · economic assessment · market confirmation ·
  historical predictive performance · statistical confidence.

HOW A NUMBER BECOMES A SCORE (the formulas, stated once):
- Each indicator is read in the CALENDAR's unit (m/m %, K, M, %, index),
  from the calendar row when it carries an actual, else from the official
  series (FRED) transformed per `macro_sources.SERIES`, else from the next
  release's `previous`; the source is printed on the row.
- A FLOW series (payroll change, CPI m/m, retail m/m …) is scored by
  where the latest print sits in its own trailing distribution:
      z = (latest − mean₃₆) / sd₃₆          (36 periods, ≥ 8 to compute)
  A STOCK series (unemployment rate, claims, openings, sentiment, housing
  levels) is scored by its recent CHANGE in the same way:
      z = (Δ₃ − mean(Δ₃)₃₆) / sd(Δ₃)₃₆       (3-period change)
- SURPRISE is actual − consensus, standardised by the sd of this
  indicator's own historical surprises when ≥ 6 are stored, else by the
  series' own sd of changes (said on the row). TREND is the 3-period
  momentum and the 12-period average, with a rate of change.
- An indicator's SIGN says what "more of it" means for its component
  (+1: more inflation pressure / stronger labour / more growth; −1 for
  unemployment and claims). Contribution = sign × clamp(z, −3, 3).
- CORRELATED indicators are one vote: contributions are averaged inside
  their correlation group (CPI & Core CPI; PCE & Core PCE; PPI & Core
  PPI; payrolls & ADP …) before groups are weighted. Weights are
  importance ranks (3 = first-tier: core PCE, payrolls, core CPI; 1 =
  secondary) and are printed.
- component score = 33.3 × Σ(w·contribution) / Σw over AVAILABLE groups,
  clamped to ±100; `completeness` = Σw(available) / Σw(all).
- CONTEXT WEIGHTS (the Fed's binding mandate side): when |inflation| ≥ 50
  its weight in the policy and USD assessments is ×1.5; when labour ≤ −50
  labour's is ×1.5. Printed when applied.
- ASSET assessment = Σ w·score over available components / Σ|w| of the
  available ones (a partial sum is renormalised, and its completeness is
  printed). Defaults in ASSET_WEIGHTS; an admin override lives in
  system_settings `macro_engine:weights` (JSON), logged like any setting.

NOT FOR THE LIVE PATH. v7 and v18 do not consult this; it may never gate
until the Evidence Law is satisfied out of sample (Model Lab law).
"""
from __future__ import annotations

import json
import logging
import math
from datetime import date, datetime, timedelta, timezone
from statistics import mean, pstdev

from sqlalchemy.orm import Session

from app.services import macro_sources as src
from app.services.market_time import aware

log = logging.getLogger("brotherbot.macro_engine")

RULE = "macro-engine-v1"  # v5.137: alignment, validation, PRELIMINARY labels — same rule, corrected inputs
HISTORY_N = 36            # periods in the trailing distribution
MIN_HISTORY = 8           # fewer than this: the z-score is UNKNOWN, the value still shown
SURPRISE_MIN_N = 6        # fewer stored surprises than this: scale by the series' own sd
Z_CLAMP = 3.0
SCALE = 100.0 / 3.0       # z of ±3 → ±100
STRONG = 50.0             # |component| at which the context weight applies
CONTEXT_BOOST = 1.5
PRELIMINARY_N = 20        # the Evidence Law floor: below it a track record is luck
PRELIM_MIN_COMPONENTS = 3 # an asset read on fewer components is PRELIMINARY — UNVALIDATED
PRELIM_MIN_COMPLETENESS = 0.5
HORIZON_DAYS = 7
ASSETS = ("USD", "GOLD", "SILVER", "US100")

SUPPORTIVE, HEADWIND, BALANCED, UNKNOWN = "SUPPORTIVE", "HEADWIND", "BALANCED", "UNKNOWN"

# ── THE INDICATOR TABLE ──────────────────────────────────────────────────
# label → component, kind (flow: the print is already a change · stock: a
# level whose change is read), sign (what MORE means for the component),
# weight (importance rank), group (correlated indicators share one vote).
INDICATORS: dict[str, dict] = {
    # inflation pressure (+ = more)
    "Core PCE":                 {"component": "inflation", "kind": "flow", "sign": +1, "weight": 3, "group": "pce"},
    "PCE":                      {"component": "inflation", "kind": "flow", "sign": +1, "weight": 2, "group": "pce"},
    "CPI Core":                 {"component": "inflation", "kind": "flow", "sign": +1, "weight": 3, "group": "cpi"},
    "CPI":                      {"component": "inflation", "kind": "flow", "sign": +1, "weight": 2, "group": "cpi"},
    "CPI Core YoY":             {"component": "inflation", "kind": "flow", "sign": +1, "weight": 3, "group": "cpi"},
    "CPI YoY":                  {"component": "inflation", "kind": "flow", "sign": +1, "weight": 2, "group": "cpi"},
    "ADP Weekly":               {"component": "labour", "kind": "flow", "sign": +1, "weight": 1, "group": "payrolls"},
    "PPI Core":                 {"component": "inflation", "kind": "flow", "sign": +1, "weight": 1, "group": "ppi"},
    "PPI":                      {"component": "inflation", "kind": "flow", "sign": +1, "weight": 1, "group": "ppi"},
    "ISM Manufacturing Prices": {"component": "inflation", "kind": "stock", "sign": +1, "weight": 1, "group": "ism_prices"},
    "Avg Hourly Earnings MoM":  {"component": "inflation", "kind": "flow", "sign": +1, "weight": 1, "group": "wages"},
    # labour strength (+ = stronger)
    "Non-Farm Payrolls":        {"component": "labour", "kind": "flow", "sign": +1, "weight": 3, "group": "payrolls"},
    "ADP Employment":           {"component": "labour", "kind": "flow", "sign": +1, "weight": 1, "group": "payrolls"},
    "Unemployment Rate":        {"component": "labour", "kind": "stock", "sign": -1, "weight": 3, "group": "unemployment"},
    "Initial Jobless Claims":   {"component": "labour", "kind": "stock", "sign": -1, "weight": 2, "group": "claims"},
    "JOLTS Job Openings":       {"component": "labour", "kind": "stock", "sign": +1, "weight": 1, "group": "openings"},
    "ISM Services Employment":  {"component": "labour", "kind": "stock", "sign": +1, "weight": 1, "group": "ism_emp"},
    # growth momentum (+ = faster)
    "GDP":                      {"component": "growth", "kind": "flow", "sign": +1, "weight": 3, "group": "gdp"},
    "Industrial Production":    {"component": "growth", "kind": "flow", "sign": +1, "weight": 2, "group": "ip"},
    "Durable Goods":            {"component": "growth", "kind": "flow", "sign": +1, "weight": 1, "group": "durables"},
    "Trade Balance":            {"component": "growth", "kind": "stock", "sign": +1, "weight": 1, "group": "trade"},
    # consumer demand (+ = stronger)
    "Retail Sales MoM":         {"component": "consumer", "kind": "flow", "sign": +1, "weight": 2, "group": "retail"},
    "Core Retail Sales MoM":    {"component": "consumer", "kind": "flow", "sign": +1, "weight": 3, "group": "retail"},
    "UMich Consumer Sentiment": {"component": "consumer", "kind": "stock", "sign": +1, "weight": 1, "group": "sentiment"},
    "CB Consumer Confidence":   {"component": "consumer", "kind": "stock", "sign": +1, "weight": 1, "group": "sentiment"},
    # manufacturing & services activity (+ = expanding)
    "ISM Manufacturing":        {"component": "activity", "kind": "stock", "sign": +1, "weight": 3, "group": "ism_mfg"},
    "ISM Services":             {"component": "activity", "kind": "stock", "sign": +1, "weight": 3, "group": "ism_svc"},
    "NAHB Housing Market Index": {"component": "activity", "kind": "stock", "sign": +1, "weight": 1, "group": "housing_sent"},
    "Housing Starts":           {"component": "activity", "kind": "stock", "sign": +1, "weight": 1, "group": "housing"},
    "Building Permits":         {"component": "activity", "kind": "stock", "sign": +1, "weight": 1, "group": "housing"},
    "New Home Sales":           {"component": "activity", "kind": "stock", "sign": +1, "weight": 1, "group": "home_sales"},
    "Existing Home Sales":      {"component": "activity", "kind": "stock", "sign": +1, "weight": 1, "group": "home_sales"},
    "Pending Home Sales":       {"component": "activity", "kind": "flow", "sign": +1, "weight": 1, "group": "home_sales"},
}

COMPONENTS = {
    "inflation": "INFLATION PRESSURE",
    "labour": "LABOUR STRENGTH",
    "growth": "GROWTH MOMENTUM",
    "consumer": "CONSUMER DEMAND",
    "activity": "MANUFACTURING & SERVICES",
    "fed": "FED POLICY PRESSURE",
    "usd": "USD STRENGTH",
    "yields": "TREASURY & REAL YIELDS",
    "financial": "FINANCIAL CONDITIONS",
    "energy": "ENERGY",
}

# Default asset weights: what a component's score means for each asset.
# Positive = more of the component supports the asset. DEFAULTS, printed on
# the page, NOT validated by evidence — the validation layer measures them.
ASSET_WEIGHTS: dict[str, dict[str, float]] = {
    "USD":    {"inflation": +0.20, "labour": +0.20, "growth": +0.10, "consumer": +0.05,
               "activity": +0.05, "fed": +0.25, "yields": +0.10, "financial": +0.05},
    "GOLD":   {"yields": -0.35, "usd": -0.25, "fed": -0.15, "inflation": +0.10,
               "financial": -0.05, "energy": +0.05, "growth": -0.05},
    "SILVER": {"yields": -0.30, "usd": -0.25, "fed": -0.10, "inflation": +0.05,
               "growth": +0.10, "activity": +0.10, "energy": +0.05, "financial": -0.05},
    "US100":  {"growth": +0.20, "consumer": +0.10, "yields": -0.25, "fed": -0.20,
               "financial": -0.15, "inflation": -0.05, "usd": -0.05},
}
WEIGHTS_KEY = "macro_engine:weights"


# ── small maths ───────────────────────────────────────────────────────────

def _clamp(z: float, lim: float = Z_CLAMP) -> float:
    return max(-lim, min(lim, z))


def zscore(values: list[float], latest: float) -> tuple[float | None, dict]:
    """Where `latest` sits in the trailing distribution of `values`
    (the periods BEFORE it). None with the reason when the sample is thin
    or flat."""
    hist = [v for v in values if v is not None][-HISTORY_N:]
    if len(hist) < MIN_HISTORY:
        return None, {"n": len(hist), "why": f"{len(hist)} periods of history, {MIN_HISTORY} needed"}
    m, sd = mean(hist), pstdev(hist)
    if sd <= 1e-12:
        return None, {"n": len(hist), "why": "flat history (sd 0)"}
    return (latest - m) / sd, {"n": len(hist), "mean": m, "sd": sd}


def derived_series(values: list[tuple[date, float]], transform: str, scale: float,
                   freq: str = "M") -> list[tuple[date, float]]:
    """FRED's raw series → the calendar's quote (per `macro_sources`).

    v5.143 — BY PERIOD, NEVER BY POSITION. The NSA CPI index has no October
    2025 row (the shutdown month was never published), and "12 rows back"
    across that gap was 13 months back: 3.52 % printed where the published
    y/y was 3.4 %. A change is computed against the exact prior period and
    a y/y against the same month a year earlier; a period whose base is
    missing has no derived value, which is the honest answer."""
    by: dict[date, float] = {d: v for d, v in values}
    out = []
    for d, v in values:
        if transform == "level":
            out.append((d, v * scale))
            continue
        if transform == "pct12":
            base_d = d.replace(year=d.year - 1)
        else:
            base_d = prior_period(freq, d)
        base = by.get(base_d)
        if base is None:
            continue
        if transform == "diff":
            out.append((d, (v - base) * scale))
        elif transform in ("pct", "pct12") and base:
            out.append((d, (v / base - 1.0) * 100.0))
    return out


def ref_for(spec: dict, release: date) -> date:
    """`reference_period` with the series' own frequency and lag."""
    return reference_period(spec.get("freq", "M"), release, int(spec.get("lag_days", 0) or 0))


def prior_period(freq: str, period: date) -> date:
    """The period one cycle before `period`, in the series' own stamps."""
    if freq == "M":
        return (period.replace(day=1) - timedelta(days=1)).replace(day=1)
    if freq == "Q":
        return (period.replace(day=1) - timedelta(days=1)).replace(day=1, month=((period.month - 4) % 12) + 1,
                                                                   year=period.year - (1 if period.month <= 3 else 0))
    if freq == "W":
        return period - timedelta(days=7)
    return period - timedelta(days=1)


def reference_period(freq: str, release: date, lag_days: int = 0) -> date:
    """The latest period a release on `release` can be FOR. Monthly data
    describes the month before the release month; quarterly the quarter
    that ended before it; weekly the week ending before the release day.

    v5.142 — `lag_days` is the series' own publication lag, from its
    registry entry: Trade Balance and JOLTS print ~5 weeks after the month
    (an October 6th release is AUGUST's figure), UMich's preliminary print
    describes the release month itself. The month is taken from
    `release − lag_days`, then the month before it; a negative lag moves
    forward. One global rule was wrong for three series — see OPEN_ITEMS
    2026-10-14 13:30Z."""
    if freq == "M":
        anchor = release - timedelta(days=lag_days)
        return anchor.replace(day=1) - timedelta(days=1)
    if freq == "Q":
        # a quarter's figure releases ≥ 4 weeks after the quarter ends, and
        # the FINAL estimate ~13 weeks after; the NEXT quarter's start date is
        # then only ~12 weeks back. 100 days keeps the right quarter for all
        # three estimates (advance/prelim/final) and excludes the next.
        return release - timedelta(days=100)
    return release - timedelta(days=1)


# ── one indicator ─────────────────────────────────────────────────────────

def _parse(v):
    from app.services.macro_scorecard import parse_number

    return parse_number(v)


def indicator_facts(db: Session, label: str, row: dict | None, now: datetime,
                    surprise_history: list[float] | None = None, alignment: dict | None = None) -> dict:
    """Everything the engine knows about one indicator, with provenance on
    each number. Never raises; every branch returns the same keys."""
    spec = src.SERIES.get(label, {})
    meta = INDICATORS.get(label, {})
    out = {"label": label, "component": meta.get("component"), "kind": meta.get("kind", "flow"),
           "sign": meta.get("sign", +1), "weight": meta.get("weight", 1), "group": meta.get("group", label),
           "unit": spec.get("unit", ""), "release_at": None, "title": None,
           "actual": None, "actual_source": None, "actual_period": None,
           "previous": None, "previous_source": None, "revision": None, "revision_note": "",
           "consensus": None, "consensus_state": src.FORECAST_UNAVAILABLE,
           "surprise": None, "surprise_z": None, "surprise_scale": "", "surprise_n": 0,
           "change": None, "change_z": None,
           "trend": {"m3": None, "m12": None, "roc": None, "word": UNKNOWN},
           "z": None, "z_note": "", "contribution": None,
           "state": UNKNOWN, "freshness": UNKNOWN, "quality": 0.0,
           "interpretation": "", "implication": "", "history_n": 0,
           "validated": False, "unverified_actual": None, "measure": None, "period_kind": None,
           "lagged_actual": None, "lagged_period": None, "prior_estimate": None}
    # the calendar row (the scorecard's own reading of the feed)
    release: date | None = None
    if row:
        out["title"] = row.get("title")
        out["release_at"] = row.get("period")
        if row.get("period"):
            release = aware(row["period"]).date()
        if row.get("expected") not in (None, ""):
            c = _parse(row["expected"])
            if c is not None:
                out["consensus"], out["consensus_state"] = c, "CALENDAR"
        if row.get("previous") not in (None, ""):
            p = _parse(row["previous"])
            if p is not None:
                if spec.get("previous_is_prior_estimate"):
                    # v5.144 — GDP: the calendar's previous is the earlier estimate
                    # of the SAME quarter. 2.2 vs 1.5 was read as growth
                    # accelerating; it is a revision. The comparison period is the
                    # prior quarter from the series (set below); the estimate is
                    # kept beside it, named.
                    out["prior_estimate"] = p
                else:
                    out["previous"], out["previous_source"] = p, "calendar"
        out["measure"], out["period_kind"] = row.get("measure"), row.get("period_kind")
        a = _parse(row.get("actual")) if row.get("actual") not in (None, "") else None
        if a is not None and not row.get("validated", True):
            # v5.137 — a lagged, unverified figure (the next release's previous)
            # is RETAINED for inspection and EXCLUDED from every calculation
            out["unverified_actual"] = a
            out["state"] = "UNVERIFIED"
            a = None
        if a is not None:
            out["actual"], out["actual_source"] = a, row.get("actual_source") or "calendar"
            out["actual_period"] = release
            out["state"] = src.RELEASED_WITH_ACTUAL
            out["validated"] = True
        elif row.get("state") == "SCHEDULED":
            out["state"] = src.NOT_RELEASED
        elif row.get("state") == "NO_FIGURE":
            out["state"] = src.RELEASED_NO_ACTUAL
    # the official series
    series: list[tuple[date, float]] = []
    if spec.get("fred"):
        # v5.151 — POINT-IN-TIME: the vintage known at `now`, never today's
        known = ({src._period_key(spec.get("freq", "M"), ref_for(spec, release)): aware(row["period"])}
                 if (release is not None and row and row.get("period")) else None)
        hist, pit = src.series_as_of(db, spec["fred"], now, limit=HISTORY_N + 24, label=label, known_releases=known)
        out["pit"] = pit
        raw = [(o.period, o.value) for o in hist]
        series = derived_series(raw, src.transform_for(out["title"], spec), spec.get("scale", 1.0),
                                spec.get("freq", "M"))
        out["history_n"] = len(series)
        if series:
            ref = ref_for(spec, release) if release else series[-1][0]
            usable = [(d, v) for d, v in series if d <= ref]
            # v5.143 — FRESHNESS LAW at the engine's own door. The newest print
            # ≤ the reference period is this release's actual ONLY when it IS the
            # reference period. On 2026-10-14 the September CPI printed at 12:30
            # and FRED had not published it yet; the August print was read as
            # the actual, four rows said "RELEASED", and the inflation score
            # moved on a stale number. Now the older print is shown as
            # `lagged_actual` with its period, the state is SOURCE_LAG (the
            # series is fresh by its cadence but behind this release) or STALE
            # (older than its cadence), nothing is validated and no z is read.
            if usable and release is not None and not src.same_period(spec.get("freq", "M"), usable[-1][0], ref):
                ld, lv = usable[-1]
                out["lagged_actual"], out["lagged_period"] = lv, ld.isoformat()
                age_d = (now.date() - series[-1][0]).days
                limit = int(spec.get("fresh_days") or src.FRESH_DAYS.get(spec.get("freq", "M"), 75))
                out["freshness"] = "STALE" if age_d > limit else "FRESH"
                out["state"] = src.STALE if out["freshness"] == "STALE" else src.SOURCE_LAG
                out["validated"] = False
                out["z_note"] = (f"FRED:{spec['fred']} newest {ld} is before this release's period {ref}: "
                                 f"the {lv:g}{out['unit']} print belongs to {ld}, not to this release — nothing is read from it")
                usable = []
            if usable:
                d, v = usable[-1]
                if out["actual"] is None and (release is None or release <= now.date()):
                    out["actual"], out["actual_source"] = v, f"FRED:{spec['fred']}"
                    out["actual_period"] = d
                    out["state"] = src.RELEASED_WITH_ACTUAL
                    out["validated"] = True
                    # revisions of the reference period as seen here
                    revs = [r for r in src.revisions(db, spec["fred"], d) if src.aware_dt(r.first_seen_at) <= now]
                    if len(revs) > 1:
                        out["state"] = src.REVISED
                        out["revision_note"] = (f"{len(revs)} vintages seen for {d}: "
                                                + " → ".join(f"{r.value:g}" for r in revs))
                # v5.140 — the previous reading is the EXACT prior period (UMich on
                # FRED lags a month; "the row before" was July beside a September
                # calendar). Absent → no comparison, never a different month.
                prior = prior_period(spec.get("freq", "M"), d)
                prev_hit = [(pd_, pv) for pd_, pv in usable if pd_ == prior]
                if prev_hit:
                    pd_, pv = prev_hit[0]
                    if out["previous"] is None:
                        out["previous"], out["previous_source"] = pv, f"FRED:{spec['fred']}"
                    elif abs(pv - out["previous"]) > 1e-6 and out["previous_source"] == "calendar":
                        out["revision"] = round(pv - out["previous"], 4)
                        out["revision_note"] = (f"the calendar's previous {out['previous']:g} now reads "
                                                f"{pv:g} on FRED for {pd_} ({out['revision']:+g}): revised")
                # freshness of the source: how far the newest period is behind
                # now — ONE rule for the whole platform (v5.143: the engine used
                # its own table, Q 150 d, while the five statuses used 215 d, so
                # GDP was "stale" here and FRESH there; one word, one fact)
                age_d = (now.date() - series[-1][0]).days
                limit = int(spec.get("fresh_days") or src.FRESH_DAYS.get(spec.get("freq", "M"), 75))
                out["freshness"] = "STALE" if age_d > limit else "FRESH"
                if out["freshness"] == "STALE" and out["state"] == src.RELEASED_WITH_ACTUAL:
                    out["state"] = src.STALE
                # the trailing distribution (periods before the reference)
                values = [v for _, v in usable]
                latest = values[-1]
                note: dict = {}
                if meta.get("kind") == "stock":
                    changes = [values[i] - values[i - 3] for i in range(3, len(values))]
                    if changes:
                        z, note = zscore(changes[:-1], changes[-1])
                        out["change"] = round(changes[-1], 4)
                        out["change_z"], out["z"], out["z_note"] = z, z, note.get("why", "3-period change vs its own history")
                else:
                    z, note = zscore(values[:-1], latest)
                    out["z"], out["z_note"] = z, note.get("why", "latest print vs its own trailing distribution")
                    if len(values) >= 2:
                        out["change"] = round(latest - values[-2], 4)
                        cz, _ = zscore([values[i] - values[i - 1] for i in range(1, len(values) - 1)],
                                       latest - values[-2])
                        out["change_z"] = cz
                # trend: 3-period momentum, 12-period mean, rate of change
                if len(values) >= 6:
                    m3, p3 = mean(values[-3:]), mean(values[-6:-3])
                    out["trend"]["m3"] = round(m3, 4)
                    out["trend"]["roc"] = round(m3 - p3, 4)
                if len(values) >= 12:
                    out["trend"]["m12"] = round(mean(values[-12:]), 4)
                roc = out["trend"]["roc"]
                sd = note.get("sd") if isinstance(note, dict) else None
                if roc is not None and sd:
                    out["trend"]["word"] = ("RISING" if roc > 0.25 * sd else
                                            "FALLING" if roc < -0.25 * sd else "FLAT")
    elif spec.get("fred") is None and label in src.SERIES and out["actual"] is None:
        if out["state"] in (UNKNOWN, src.RELEASED_NO_ACTUAL, "UNVERIFIED") and out["unverified_actual"] is None:
            out["state"] = src.SOURCE_UNAVAILABLE
            out["z_note"] = spec.get("why", "no official series")
    # change vs previous from the calendar pair when the series gave none
    if out["change"] is None and out["actual"] is not None and out["previous"] is not None:
        out["change"] = round(out["actual"] - out["previous"], 4)
    # surprise
    if out["actual"] is not None and out["consensus"] is not None:
        s = out["actual"] - out["consensus"]
        out["surprise"] = round(s, 4)
        hist = [x for x in (surprise_history or []) if x is not None]
        if len(hist) >= SURPRISE_MIN_N and pstdev(hist) > 1e-12:
            out["surprise_z"] = _clamp(s / pstdev(hist))
            out["surprise_scale"], out["surprise_n"] = "sd of this indicator's stored surprises", len(hist)
        elif series and len(series) >= MIN_HISTORY:
            vals = [v for _, v in series]
            sd = pstdev([vals[i] - vals[i - 1] for i in range(1, len(vals))])
            if sd > 1e-12:
                out["surprise_z"] = _clamp(s / sd)
                out["surprise_scale"] = f"sd of the series' own changes (only {len(hist)} stored surprises)"
                out["surprise_n"] = len(hist)
    # v5.141 — an UNRESOLVED alignment (unit/sign mismatch or a difference beyond
    # the usual revision range between the calendar's published figure and the
    # series) keeps the numbers for inspection and EXCLUDES them from surprise,
    # z and score until a human resolves it
    al = (alignment or {}).get(label)
    if al and not al.get("valid", True):
        out["state"] = "ALIGNMENT UNRESOLVED"
        out["validated"] = False
        out["z"], out["surprise_z"], out["change_z"] = None, None, None
        out["z_note"] = f"{al.get('cause')}: {al.get('evidence', '')[:120]}"
    # v5.143 — a STALE print is shown, never scored (Freshness Law: stale
    # data must never become a valid positive signal)
    if out["state"] in (src.STALE, src.SOURCE_LAG):
        out["validated"] = False
        out["z"], out["surprise_z"], out["change_z"], out["surprise"] = None, None, None, None
    # contribution, interpretation, implication
    if out["z"] is not None:
        out["contribution"] = round(out["sign"] * _clamp(out["z"]), 3)
    out["quality"] = round(0.4 * (out["actual"] is not None) + 0.2 * (out["consensus"] is not None)
                           + 0.2 * (out["z"] is not None) + 0.2 * (out["freshness"] == "FRESH"), 2)
    # v5.151 — DECISION ELIGIBILITY is its own word: a figure may be
    # retrieved, fresh, released and valid and still not be one the engine
    # may score (preliminary, lagged, unresolved). One word, one fact.
    if out["contribution"] is not None and out["validated"] and out["freshness"] == "FRESH":
        out["eligibility"] = "ELIGIBLE"
    else:
        why = (out["state"] if out["state"] not in (src.RELEASED_WITH_ACTUAL, src.REVISED)
               else "STALE" if out["freshness"] != "FRESH" else "no z (history too short)" if out["z"] is None
               else "not validated")
        out["eligibility"] = f"NOT ELIGIBLE: {why}"
    out["interpretation"] = _interpret(out)
    out["implication"] = _implication(out)
    return out


_COMPONENT_WORDS = {
    "inflation": ("inflation pressure", "rising", "easing"),
    "labour": ("the labour market", "strengthening", "softening"),
    "growth": ("growth", "accelerating", "slowing"),
    "consumer": ("consumer demand", "firming", "fading"),
    "activity": ("activity", "expanding", "contracting"),
}


def _interpret(f: dict) -> str:
    if f["actual"] is None:
        if f.get("unverified_actual") is not None:
            return (f"{f['unverified_actual']:g}{f['unit']} is the NEXT release's 'previous' — lagged, "
                    "unverified, shown for inspection and excluded from every calculation")
        if f.get("lagged_actual") is not None:
            return (f"released; the official series has not published this period yet — its newest print "
                    f"{f['lagged_actual']:g}{f['unit']} is for {f.get('lagged_period')}, shown for inspection, "
                    f"not this release's actual, excluded from every calculation"
                    + (" (series STALE by its own cadence)" if f["state"] == src.STALE else ""))
        return {src.NOT_RELEASED: "not released yet",
                src.SOURCE_UNAVAILABLE: f"no official source for the actual ({f.get('z_note') or 'proprietary'})",
                src.RELEASED_NO_ACTUAL: "released; the feed carried no figure and no series covers it"}.get(
                    f["state"], "no reading")
    what, up, down = _COMPONENT_WORDS.get(f["component"], ("the series", "up", "down"))
    parts = [f"{f['actual']:g}{f['unit']}"]
    if f["previous"] is not None:
        parts.append(f"vs previous {f['previous']:g}{f['unit']}")
    if f["consensus"] is not None and f["surprise"] is not None:
        parts.append(f"vs consensus {f['consensus']:g}{f['unit']} (surprise {f['surprise']:+g}"
                     + (f", z {f['surprise_z']:+.1f}" if f["surprise_z"] is not None else "") + ")")
    if f["z"] is not None:
        where = ("well above" if f["z"] > 1 else "above" if f["z"] > 0.25 else
                 "near" if f["z"] >= -0.25 else "below" if f["z"] >= -1 else "well below")
        parts.append(f"{where} its own {HISTORY_N}-period norm (z {f['z']:+.2f})")
        direction = up if f["sign"] * f["z"] > 0.25 else down if f["sign"] * f["z"] < -0.25 else "steady"
        parts.append(f"→ {what} {direction}")
    else:
        parts.append(f"(no z-score: {f['z_note'] or 'insufficient history'})")
    if f["trend"]["word"] != UNKNOWN:
        parts.append(f"trend {f['trend']['word'].lower()}")
    if f["revision_note"]:
        parts.append(f["revision_note"])
    return " · ".join(parts)


def _implication(f: dict) -> str:
    """Conventional market reading, by component — a convention, not a law."""
    if f["contribution"] is None:
        return ""
    c = f["contribution"]
    if abs(c) < 0.25:
        return "neutral for USD, gold and equities by convention"
    conv = {
        "inflation": ("USD+ via rate expectations; real yields up → gold/US100 headwind",
                      "USD− via easier policy expectations; gold/US100 supportive"),
        "labour": ("USD+ (Fed can stay restrictive); gold headwind", "USD− (easing bias); gold supportive"),
        "growth": ("USD+ and US100+ (earnings); gold mildly negative", "USD− and US100−; gold mildly supportive"),
        "consumer": ("USD+ and US100+", "USD− and US100−"),
        "activity": ("USD+ and US100+ (cyclical); silver industrial demand +", "USD− and US100−; silver −"),
    }.get(f["component"], ("", ""))
    return conv[0] if c > 0 else conv[1]


# ── components ────────────────────────────────────────────────────────────

def component_score(facts: list[dict], key: str) -> dict:
    """One score from the indicators of one component: grouped (one vote per
    correlation group), importance-weighted, partial over what is available."""
    mine = [f for f in facts if f["component"] == key]
    groups: dict[str, list[dict]] = {}
    for f in mine:
        groups.setdefault(f["group"], []).append(f)
    total_w = sum(max(f["weight"] for f in g) for g in groups.values()) or 1
    used_w, acc, contribs, missing = 0.0, 0.0, [], []
    for name, g in groups.items():
        w = max(f["weight"] for f in g)
        have = [f for f in g if f["contribution"] is not None]
        if not have:
            missing.append({"group": name, "labels": [f["label"] for f in g],
                            "why": "; ".join(sorted({f["state"] for f in g}))})
            continue
        c = mean(f["contribution"] for f in have)
        used_w += w
        acc += w * c
        contribs.append({"group": name, "weight": w, "contribution": round(c, 3),
                         "labels": [f["label"] for f in have],
                         "z": [round(f["z"], 2) for f in have],
                         "note": "averaged: correlated measures count once" if len(have) > 1 else ""})
    if not contribs:
        return {"key": key, "name": COMPONENTS[key], "score": None, "state": UNKNOWN,
                "completeness": 0.0, "n_groups": 0, "n_total": len(groups),
                "n_validated": 0, "stale": [f["label"] for f in mine if f.get("freshness") == "STALE"],
                "contributions": [], "conflicts": [], "missing": missing,
                "why": "no indicator in this component carries a scoreable reading"}
    score = max(-100.0, min(100.0, SCALE * acc / used_w))
    sign = 1 if score > 0 else -1
    conflicts = [c for c in contribs if c["contribution"] * sign < 0]
    contribs.sort(key=lambda c: -abs(c["weight"] * c["contribution"]))
    n_validated = sum(1 for f in mine if f.get("validated") and f["contribution"] is not None)
    stale = [f["label"] for f in mine if f.get("freshness") == "STALE"]
    return {"key": key, "name": COMPONENTS[key], "score": round(score, 1),
            "state": "MEASURED" if len(contribs) >= 2 else "PRELIMINARY",
            "completeness": round(used_w / total_w, 2), "n_groups": len(contribs), "n_total": len(groups),
            "n_validated": n_validated, "stale": stale,
            "contributions": contribs, "conflicts": conflicts, "missing": missing,
            "why": (f"{len(contribs)} of {len(groups)} indicator groups scoreable; "
                    f"weighted mean contribution {acc / used_w:+.2f} z → {score:+.0f}/100"
                    + (f"; {len(conflicts)} group(s) disagree" if conflicts else ""))}


# ── the financial side (no calendar row: read the series and the candles) ──

def _fin_series(db: Session, key: str, n: int = 400) -> list[tuple[date, float]]:
    spec = src.FINANCIAL[key]
    return [(o.period, o.value) for o in src.series_history(db, spec["fred"], limit=n)]


def _candle_closes(db: Session, symbol: str, n: int = 300) -> list[tuple[date, float]]:
    from app.models.trading import Candle

    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d")
            .order_by(Candle.ts.desc()).limit(n).all())
    return [(aware(c.ts).date(), c.close) for c in reversed(rows)]


def _momentum(series: list[tuple[date, float]], lag: int, pct: bool) -> tuple[float | None, float | None, dict]:
    """(change over `lag` observations, its z vs the trailing year of such
    changes, note). pct: change in %, else in the series' unit."""
    vals = [v for _, v in series]
    if len(vals) < lag + MIN_HISTORY:
        return None, None, {"why": f"{len(vals)} observations, {lag + MIN_HISTORY} needed"}
    def ch(i):
        return (vals[i] / vals[i - lag] - 1) * 100 if pct else vals[i] - vals[i - lag]
    changes = [ch(i) for i in range(lag, len(vals)) if (not pct) or vals[i - lag]]
    z, note = zscore(changes[:-1][-250:], changes[-1])
    return round(changes[-1], 4), z, note


def financial_components(db: Session, now: datetime) -> tuple[dict, dict]:
    """fed · usd · yields · financial · energy, each partial-safe."""
    out: dict[str, dict] = {}
    raw: dict[str, dict] = {}

    def comp(key, inputs: list[dict], why: str):
        have = [i for i in inputs if i.get("contribution") is not None]
        if not have:
            out[key] = {"key": key, "name": COMPONENTS[key], "score": None, "state": UNKNOWN,
                        "completeness": 0.0, "contributions": [], "conflicts": [],
                        "missing": [i for i in inputs], "why": "no input available: " + why}
            return
        tw = sum(i["weight"] for i in inputs) or 1
        uw = sum(i["weight"] for i in have)
        acc = sum(i["weight"] * i["contribution"] for i in have)
        score = max(-100.0, min(100.0, SCALE * acc / uw))
        sign = 1 if score > 0 else -1
        out[key] = {"key": key, "name": COMPONENTS[key], "score": round(score, 1),
                    "state": "MEASURED" if len(have) >= 2 else "PRELIMINARY",
                    "completeness": round(uw / tw, 2),
                    "contributions": sorted(have, key=lambda i: -abs(i["weight"] * i["contribution"])),
                    "conflicts": [i for i in have if i["contribution"] * sign < 0],
                    "missing": [i for i in inputs if i.get("contribution") is None],
                    "why": why}

    # ── yields: 10y change (20 obs ≈ 4 weeks), real 10y change, real level
    y10 = _fin_series(db, "US10Y")
    r10 = _fin_series(db, "REAL10Y")
    be = _fin_series(db, "BREAKEVEN10")
    inputs = []
    for name, s, w in (("10y yield, 4-week change", y10, 1), ("10y REAL yield, 4-week change", r10, 2)):
        c, z, note = _momentum(s, 20, pct=False)
        inputs.append({"label": name, "value": c, "unit": "pp", "z": z, "weight": w,
                       "contribution": round(_clamp(z), 3) if z is not None else None,
                       "note": note.get("why", ""), "as_of": s[-1][0].isoformat() if s else None})
    if r10:
        lvl = [v for _, v in r10][-250:]
        z, note = zscore(lvl[:-1], lvl[-1])
        inputs.append({"label": "10y REAL yield, level vs 1y", "value": r10[-1][1], "unit": "%", "z": z,
                       "weight": 2, "contribution": round(_clamp(z), 3) if z is not None else None,
                       "note": note.get("why", ""), "as_of": r10[-1][0].isoformat()})
    raw["yields"] = {"us10y": y10[-1] if y10 else None, "real10y": r10[-1] if r10 else None,
                     "breakeven10": be[-1] if be else None}
    comp("yields", inputs, "positive = yields and real yields rising (tighter): USD+, gold−, US100−")

    # ── USD: DXY candles 20d/60d momentum (own data first), broad dollar fallback
    dxy = _candle_closes(db, "DXY")
    source = "DXY 1d candles (own store)"
    if len(dxy) < 40:
        dxy = _fin_series(db, "USD_BROAD")
        source = "FRED DTWEXBGS (broad dollar) — DXY candles absent"
    inputs = []
    for lag, w in ((20, 2), (60, 1)):
        c, z, note = _momentum(dxy, lag, pct=True)
        inputs.append({"label": f"dollar, {lag}-day change", "value": c, "unit": "%", "z": z, "weight": w,
                       "contribution": round(_clamp(z), 3) if z is not None else None,
                       "note": note.get("why", ""), "as_of": dxy[-1][0].isoformat() if dxy else None})
    raw["usd"] = {"source": source, "last": dxy[-1] if dxy else None}
    comp("usd", inputs, f"positive = dollar strengthening ({source})")

    # ── Fed policy pressure: inflation gap to the 2% objective (core PCE y/y),
    #    unemployment 3-month change (inverted), policy direction over 6 months
    inputs = []
    pce = src.series_history(db, src.SERIES["Core PCE"]["fred"], limit=40)
    pce_yy = derived_series([(o.period, o.value) for o in pce], "pct12", 1.0, "M")
    if pce_yy:
        gap = pce_yy[-1][1] - 2.0
        inputs.append({"label": "core PCE y/y minus the 2% objective", "value": round(pce_yy[-1][1], 2),
                       "unit": "%", "z": None, "weight": 3, "contribution": round(_clamp(gap / 1.0), 3),
                       "note": "the 2% objective is the Fed's stated target; 1 pp of gap = 1 unit",
                       "as_of": pce_yy[-1][0].isoformat()})
    un = src.series_history(db, src.SERIES["Unemployment Rate"]["fred"], limit=40)
    if len(un) >= 4:
        d3 = un[-1].value - un[-4].value
        inputs.append({"label": "unemployment rate, 3-month change (inverted)", "value": round(d3, 2),
                       "unit": "pp", "z": None, "weight": 2, "contribution": round(_clamp(-d3 / 0.3), 3),
                       "note": "+0.3 pp in three months = one unit of easing pressure (a scale, not a law)",
                       "as_of": un[-1].period.isoformat()})
    tgt = _fin_series(db, "FEDTARGET")
    if len(tgt) >= 130:
        d6 = tgt[-1][1] - tgt[-130][1]
        word = "hiking" if d6 > 0.1 else "cutting" if d6 < -0.1 else "on hold"
        inputs.append({"label": f"policy rate, 6-month path ({word}, {d6:+.2f} pp)", "value": round(d6, 2),
                       "unit": "pp", "z": None, "weight": 2,
                       "contribution": round(_clamp(d6 / 0.5), 3),
                       "note": "the direction the Fed has actually moved, from the target rate series",
                       "as_of": tgt[-1][0].isoformat()})
    raw["fed"] = {"target_upper": tgt[-1] if tgt else None, "core_pce_yy": pce_yy[-1] if pce_yy else None}
    comp("fed", inputs, "positive = pressure toward tighter policy (hawkish); negative = toward easing")

    # ── financial conditions: NFCI level (0 = average; + tighter) and 4-week change
    nf = _fin_series(db, "NFCI", n=300)
    inputs = []
    if nf:
        inputs.append({"label": "NFCI level (0 = average since 1971)", "value": round(nf[-1][1], 3), "unit": "idx",
                       "z": None, "weight": 2, "contribution": round(_clamp(nf[-1][1] / 0.5), 3),
                       "note": "Chicago Fed's own scale: +0.5 is clearly tight", "as_of": nf[-1][0].isoformat()})
        c, z, note = _momentum(nf, 4, pct=False)
        inputs.append({"label": "NFCI, 4-week change", "value": c, "unit": "idx", "z": z, "weight": 1,
                       "contribution": round(_clamp(z), 3) if z is not None else None,
                       "note": note.get("why", ""), "as_of": nf[-1][0].isoformat()})
    comp("financial", inputs, "positive = conditions tightening (credit, leverage, risk): USD+, US100−")

    # ── energy: WTI 20-day change (own OIL candles first)
    oil = _candle_closes(db, "OIL")
    osrc = "OIL 1d candles (own store)"
    if len(oil) < 40:
        oil = _fin_series(db, "WTI")
        osrc = "FRED DCOILWTICO — OIL candles absent"
    inputs = []
    c, z, note = _momentum(oil, 20, pct=True)
    inputs.append({"label": "crude oil, 20-day change", "value": c, "unit": "%", "z": z, "weight": 1,
                   "contribution": round(_clamp(z), 3) if z is not None else None,
                   "note": note.get("why", ""), "as_of": oil[-1][0].isoformat() if oil else None})
    raw["energy"] = {"source": osrc}
    comp("energy", inputs, f"positive = energy prices rising, an inflation and geopolitical-risk proxy ({osrc}); "
                           "geopolitical risk itself is NOT MEASURED here")
    return out, raw


# ── assets ────────────────────────────────────────────────────────────────

def weights(db: Session | None) -> tuple[dict, str]:
    """The defaults, or the admin override in system_settings (JSON)."""
    if db is not None:
        from app.models.platform import SystemSetting

        row = db.query(SystemSetting).filter_by(key=WEIGHTS_KEY).first()
        if row and row.value:
            try:
                w = json.loads(row.value)
                if isinstance(w, dict) and all(isinstance(v, dict) for v in w.values()):
                    return {**ASSET_WEIGHTS, **w}, "system_settings override"
            except ValueError:
                pass
    return ASSET_WEIGHTS, "defaults (not validated by evidence; see the validation layer)"


def context_weights(components: dict) -> dict[str, float]:
    """The binding side of the mandate weighs more: inflation when it is
    strong either way, labour when it is weak. Printed when applied."""
    boost = {}
    infl = components.get("inflation", {}).get("score")
    lab = components.get("labour", {}).get("score")
    if infl is not None and abs(infl) >= STRONG:
        boost["inflation"] = CONTEXT_BOOST
    if lab is not None and lab <= -STRONG:
        boost["labour"] = CONTEXT_BOOST
    return boost


def asset_assessment(asset: str, components: dict, w: dict, boost: dict) -> dict:
    aw = w.get(asset, {})
    total = sum(abs(v) for v in aw.values()) or 1
    used, acc, rows = 0.0, 0.0, []
    for key, wt in aw.items():
        comp = components.get(key)
        if not comp or comp.get("score") is None:
            rows.append({"component": key, "name": COMPONENTS.get(key, key), "weight": wt,
                         "score": None, "effect": None, "note": comp.get("why", "unavailable") if comp else "not computed"})
            continue
        b = boost.get(key, 1.0) if asset in ("USD",) or key in ("fed",) else 1.0
        eff = wt * b * comp["score"]
        used += abs(wt * b)
        acc += eff
        rows.append({"component": key, "name": COMPONENTS.get(key, key), "weight": wt,
                     "score": comp["score"], "effect": round(eff, 1),
                     "note": (f"context ×{b}" if b != 1.0 else "")})
    base = {"asset": asset, "rows": rows, "n_available": 0, "n_components": len(rows),
            "preliminary": True, "validated_inputs": 0, "stale_inputs": [], "missing": [],
            "raw_weighted_sum": None}
    if used == 0:
        return {**base, "score": None, "word": UNKNOWN, "completeness": 0.0,
                "drivers": [], "conflicts": [], "missing": [r["name"] for r in rows],
                "why": "no component available for this asset"}
    score = max(-100.0, min(100.0, acc / used))
    word = SUPPORTIVE if score >= 15 else HEADWIND if score <= -15 else BALANCED
    have = [r for r in rows if r["effect"] is not None]
    completeness = round(sum(abs(r["weight"]) for r in have) / total, 2)
    # v5.137 — an assessment on one or two components, or on under half the
    # weight, is PRELIMINARY — UNVALIDATED: shown, never recorded as a call
    preliminary = len(have) < PRELIM_MIN_COMPONENTS or completeness < PRELIM_MIN_COMPLETENESS
    sign = 1 if score > 0 else -1
    drivers = sorted(have, key=lambda r: -abs(r["effect"]))[:3]
    conflicts = [r for r in have if r["effect"] * sign < 0 and abs(r["effect"]) >= 2]
    comp_in = [components[r["component"]] for r in have]
    validated_inputs = sum(c.get("n_validated", c.get("n_groups", 0)) for c in comp_in)
    stale = sorted({lbl for c in comp_in for lbl in c.get("stale", [])})
    return {**base, "score": round(score, 1), "word": word, "preliminary": preliminary,
            "label": f"{word} · PRELIMINARY — UNVALIDATED" if preliminary else word,
            "completeness": completeness, "n_available": len(have),
            "validated_inputs": validated_inputs, "stale_inputs": stale,
            "missing": [r["name"] for r in rows if r["effect"] is None],
            "raw_weighted_sum": round(acc, 1),
            "drivers": drivers, "conflicts": conflicts,
            "why": (f"{len(have)} of {len(rows)} components available ({completeness * 100:.0f}% of weight); "
                    f"weighted sum {acc:+.1f} renormalised over the available weight → {score:+.0f}/100 → {word}"
                    + (f"; {len(conflicts)} component(s) pull the other way" if conflicts else "")
                    + ("; PRELIMINARY — UNVALIDATED: fewer than "
                       f"{PRELIM_MIN_COMPONENTS} components or under {PRELIM_MIN_COMPLETENESS * 100:.0f}% of weight"
                       if preliminary else ""))}


# ── validation layers ─────────────────────────────────────────────────────

def market_confirmation(assets: dict, components: dict, db: Session) -> dict:
    """Does the market's own recent move agree with the assessment? A
    CONFIRMS is not proof — it is the market and the macro read saying
    the same thing at the same time."""
    out = {}
    for asset, symbol in (("USD", "DXY"), ("GOLD", "GOLD"), ("SILVER", "SILVER"), ("US100", "US100")):
        a = assets.get(asset, {})
        closes = _candle_closes(db, symbol, n=80)
        c, z, note = _momentum(closes, 20, pct=True)
        if a.get("score") is None or c is None:
            out[asset] = {"state": UNKNOWN, "move_20d_pct": c, "note": note.get("why", "assessment unavailable")}
            continue
        if abs(a["score"]) < 15 or abs(c) < 0.5:
            out[asset] = {"state": "NEUTRAL", "move_20d_pct": c, "note": "assessment balanced or market flat"}
            continue
        agree = (a["score"] > 0) == (c > 0)
        out[asset] = {"state": "CONFIRMS" if agree else "CONFLICTS", "move_20d_pct": c,
                      "note": f"{symbol} moved {c:+.1f}% over 20 days; assessment {a['word']}"}
    return out


EVENT_RISK_H = 24


def event_risk(db: Session, now: datetime, calendar: dict | None = None, hours: int = EVENT_RISK_H) -> dict:
    """v5.152 — the next high-impact USD releases inside `hours`. Shown
    APART from the context: a release ahead is a reason to know the
    context may be overturned, never a direction. By the Freshness Law a
    calendar that never posted, or whose last post is older than a day,
    makes the answer UNKNOWN — not "none"."""
    from app.models.trading import EconomicEvent

    cal = calendar or {}
    if not cal.get("last_post_at") or (cal.get("age_min") is not None and cal["age_min"] > 24 * 60):
        return {"state": UNKNOWN, "events": [], "hours": hours,
                "why": "the calendar feed has not posted inside a day — a missing calendar is UNKNOWN, not low risk"}
    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.currency == "USD", EconomicEvent.impact == "high",
                    EconomicEvent.event_time > now, EconomicEvent.event_time <= now + timedelta(hours=hours))
            .order_by(EconomicEvent.event_time.asc()).all())
    seen, events = set(), []
    for e in rows:
        key = (e.title, aware(e.event_time))
        if key in seen:
            continue                                   # one release, however many feed rows
        seen.add(key)
        events.append({"title": e.title, "at": aware(e.event_time).isoformat(),
                       "in_h": round((aware(e.event_time) - now).total_seconds() / 3600, 1),
                       "consensus": e.expected, "previous": e.previous})
    return {"state": f"{len(events)} HIGH-IMPACT USD RELEASE(S) INSIDE {hours} H" if events else f"NONE KNOWN INSIDE {hours} H",
            "events": events, "hours": hours,
            "why": "a release ahead can overturn this context; it is not a direction for any setup"}


def agreement(a: dict) -> dict:
    """v5.152 — per asset: which available components pull WITH the
    context, which AGAINST, which are MISSING; a word for the three
    lists. Never a direction for a setup, by construction."""
    rows = a.get("rows") or []
    have = [r for r in rows if r.get("effect") is not None]
    sign = 1 if (a.get("score") or 0) > 0 else -1 if (a.get("score") or 0) < 0 else 0
    with_ = [r["name"] for r in have if sign and r["effect"] * sign > 0]
    against = [r["name"] for r in have if sign and r["effect"] * sign < 0]
    missing = [r["name"] for r in rows if r.get("effect") is None]
    if a.get("word") == UNKNOWN or not have:
        word = UNKNOWN
    elif not sign:
        word = "BALANCED"
    elif against and (sum(abs(r["effect"]) for r in have if r["name"] in against)
                      >= sum(abs(r["effect"]) for r in have if r["name"] in with_)):
        word = "CONFLICT"                          # the pull against is at least as heavy as the pull with
    elif against:
        word = "MIXED"
    else:
        word = "AGREE"
    return {"word": word, "with": with_, "against": against, "missing": missing,
            "note": "context only — not a direction for any setup; the desk's setup cards do not read it"}


def _eligibility(facts: list[dict]) -> dict:
    """v5.151 — how many indicators the engine may score right now, and
    why the rest may not: separate from source, retrieval, freshness,
    release and validity, which are the series' statuses, not the
    decision's."""
    from collections import Counter

    reasons = Counter(f.get("eligibility", "NOT ELIGIBLE: unknown") for f in facts
                      if not str(f.get("eligibility", "")).startswith("ELIGIBLE"))
    eligible = sum(1 for f in facts if str(f.get("eligibility", "")).startswith("ELIGIBLE"))
    return {"eligible": eligible, "total": len(facts), "reasons": dict(reasons.most_common()),
            "note": "ELIGIBLE = released, validated, fresh and carrying a z; anything else is shown, never scored"}


def track_record(db: Session) -> dict:
    """The recorded engine calls, scored after their horizon — per asset,
    with n and the Evidence Law word."""
    from app.models.trading import MacroPrediction

    out = {}
    for asset in ASSETS:
        rows = (db.query(MacroPrediction).filter(MacroPrediction.rule == f"{RULE}:{asset}")
                .order_by(MacroPrediction.made_at.desc()).limit(300).all())
        # v5.325 — a row the dollar call's scorer judged (see `misjudged`) is counted nowhere until it is re-scored
        wrong = [r for r in rows if misjudged(r)]
        rows = [r for r in rows if not misjudged(r)]
        scored = [r for r in rows if r.outcome in ("HIT", "MISS")]
        hits = sum(1 for r in scored if r.outcome == "HIT")
        n = len(scored)
        out[asset] = {"n": n, "hits": hits, "hit_rate": round(hits / n * 100) if n else None,
                      "misjudged": len(wrong),
                      "pending": sum(1 for r in rows if r.outcome == "PENDING"),
                      "unscorable": sum(1 for r in rows if r.outcome == "UNSCORABLE"),
                      "flat": sum(1 for r in rows if r.outcome == "FLAT"),
                      "status": ("NO RECORD" if n == 0 else
                                 f"PRELIMINARY (n={n} < {PRELIMINARY_N})" if n < PRELIMINARY_N else
                                 f"MEASURED (n={n}; ~100 to judge)"),
                      "wilson": _wilson(hits, n)}
    return out


# v5.325 — THE WRONG JUDGE. Until 5.325 `macro_scorecard.score_due` took every pending row of `macro_predictions`,
# and the macro page runs it BEFORE this module's own `score_due`. An engine call it took was judged against DXY's
# close with the asset's own reference price (GOLD at 2000 against a DXY of 100 reads "-95 %"), and the engine's
# word "UP" was read as a call for a falling dollar. Such a row is known by the other scorer's own sentences in
# `outcome_note`; this module never writes any of them.
_OTHER_JUDGE = ("over the horizon", "noise band", "non-directional call", "1d close of", "1d candle at or before")


def misjudged(row) -> bool:
    """True for an engine call whose outcome was written by the dollar call's scorer."""
    if not str(getattr(row, "rule", "") or "").startswith(f"{RULE}:") or row.outcome in (None, "PENDING"):
        return False
    note = row.outcome_note or ""
    return any(s in note for s in _OTHER_JUDGE)


def rescore_misjudged(db: Session, apply: bool = False, flat_pct: float | None = None) -> dict:
    """Judge every misjudged engine call again by THIS module's own rule, from its stored reference price and the
    asset's own stored daily close at its expiry. Dry run by default: it lists what would change and writes nothing.
    `apply=True` rewrites outcome fields of real rows — Shyam's word first, and a fresh backup."""
    from app.models.trading import Candle, MacroPrediction

    band = FLAT_PCT if flat_pct is None else flat_pct
    rows = [r for r in db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{RULE}:%"))
            .order_by(MacroPrediction.made_at.asc()).all() if misjudged(r)]
    changes = []
    for row in rows:
        symbol = (row.inputs or {}).get("symbol") or "DXY"
        settle = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d",
                                          Candle.ts <= aware(row.resolves_at))
                  .order_by(Candle.ts.desc()).first())
        if row.direction in ("NEUTRAL", "UNKNOWN"):
            new, note = "UNSCORABLE", f"the call was {row.direction}: nothing to be right about"
        elif settle is None or row.ref_price in (None, 0):
            new, note = "UNSCORABLE", f"no stored {symbol} 1d candle to settle against"
        else:
            move = (settle.close - row.ref_price) / row.ref_price * 100
            if abs(move) < band:
                new, note = "FLAT", f"{symbol} moved {move:+.2f}%, inside ±{band}%"
            else:
                new = "HIT" if (move > 0) == (row.direction == "UP") else "MISS"
                note = f"{symbol} moved {move:+.2f}% over {HORIZON_DAYS} days"
        changes.append({"id": row.id, "rule": row.rule, "made_at": aware(row.made_at).isoformat(),
                        "direction": row.direction, "was": row.outcome, "now": new, "note": note})
        if apply:
            row.outcome, row.outcome_note = new, (note + " · re-scored 5.325")[:255]
            row.settle_price = settle.close if settle else None
    if apply and rows:
        db.commit()
    return {"rows": len(rows), "changed": sum(1 for c in changes if c["was"] != c["now"]),
            "applied": bool(apply and rows), "changes": changes}


def _wilson(k: int, n: int, z: float = 1.96) -> dict | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"low": round((centre - half) * 100), "high": round((centre + half) * 100)}


# ── the board ─────────────────────────────────────────────────────────────

def surprise_histories(db: Session, now: datetime) -> dict[str, list[float]]:
    """Per indicator: every stored (actual − forecast) the calendar carried
    with both fields. Grows from the day the sources shipped."""
    from app.models.trading import EconomicEvent
    from app.services.macro_scorecard import CATEGORIES, _match, parse_number

    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.currency == "USD", EconomicEvent.event_time <= now,
                    EconomicEvent.actual.isnot(None), EconomicEvent.expected.isnot(None)).all())
    out: dict[str, list[float]] = {}
    for e in rows:
        for _cat, patterns in CATEGORIES:
            hit = _match(e.title, patterns)
            if hit:
                a, c = parse_number(e.actual), parse_number(e.expected)
                if a is not None and c is not None:
                    out.setdefault(hit[0], []).append(a - c)
                break
    return out


def board(db: Session, now: datetime | None = None) -> dict:
    """The whole engine, computed once. Never raises on a missing input."""
    from app.services import macro_scorecard as ms

    now = aware(now) if now else datetime.now(timezone.utc)
    score = ms.board(db, now)
    rows_by_label = {r["label"]: r for c in score["categories"] for r in c["rows"]}
    histories = surprise_histories(db, now)
    try:
        alignment = src.alignment_audit(db, now)
    except Exception:                              # noqa: BLE001 — an audit that fails excludes nothing and says so
        log.exception("alignment audit failed")
        alignment = {}
    facts = []
    for label in INDICATORS:
        try:
            facts.append(indicator_facts(db, label, rows_by_label.get(label), now, histories.get(label), alignment))
        except Exception as exc:                   # noqa: BLE001 — one bad series never blanks the rest
            log.exception("indicator %s failed", label)
            facts.append({"label": label, "state": "FAULT", "component": INDICATORS[label]["component"],
                          "kind": INDICATORS[label]["kind"], "sign": INDICATORS[label]["sign"],
                          "weight": INDICATORS[label]["weight"], "group": INDICATORS[label]["group"],
                          "unit": "", "release_at": None, "title": None, "actual": None,
                          "actual_source": None, "actual_period": None, "previous": None,
                          "previous_source": None, "revision": None, "revision_note": "",
                          "consensus": None, "consensus_state": src.FORECAST_UNAVAILABLE,
                          "surprise": None, "surprise_z": None, "surprise_scale": "", "surprise_n": 0,
                          "change": None, "change_z": None,
                          "trend": {"m3": None, "m12": None, "roc": None, "word": UNKNOWN},
                          "z": None, "z_note": "", "contribution": None, "freshness": UNKNOWN,
                          "quality": 0.0, "implication": "", "history_n": 0,
                          "interpretation": f"FAULT: {type(exc).__name__}: {str(exc)[:80]}"})
    components = {k: component_score(facts, k) for k in ("inflation", "labour", "growth", "consumer", "activity")}
    try:
        fin, raw = financial_components(db, now)
    except Exception as exc:                       # noqa: BLE001
        log.exception("financial components failed")
        fin, raw = {}, {"fault": f"{type(exc).__name__}: {str(exc)[:80]}"}
        for k in ("fed", "usd", "yields", "financial", "energy"):
            fin[k] = {"key": k, "name": COMPONENTS[k], "score": None, "state": "FAULT",
                      "completeness": 0.0, "contributions": [], "conflicts": [], "missing": [],
                      "why": raw["fault"]}
    components.update(fin)
    w, w_source = weights(db)
    boost = context_weights(components)
    assets = {a: asset_assessment(a, components, w, boost) for a in ASSETS}
    for a in assets.values():
        a["agreement"] = agreement(a)
    confirmation = market_confirmation(assets, components, db)
    record = track_record(db)
    with_actual = [f for f in facts if f["actual"] is not None]
    unverified = [f for f in facts if f.get("unverified_actual") is not None]
    scoreable = [f for f in facts if f["contribution"] is not None]
    completeness = round(len(with_actual) / len(facts) * 100) if facts else 0
    sample = sum(len(v) for v in histories.values())
    n_track = sum(v["n"] for v in record.values())
    confidence = _confidence(completeness, len(scoreable), len(facts), n_track)
    try:
        risk = event_risk(db, now, score["calendar"])
    except Exception as exc:                       # noqa: BLE001
        log.exception("event risk failed")
        risk = {"state": UNKNOWN, "events": [], "hours": EVENT_RISK_H, "why": f"FAULT: {type(exc).__name__}"}
    return {
        "rule": RULE, "as_of": now,
        "sources": {"calendar": score["calendar"], "fred": src.last_receipt(db),
                    "health": src.source_health(db, now),
                    "status": _serial(src.series_status(db, now)),
                    "alignment": alignment,
                    "feed_actuals": src.feed_carries_actuals(db), "raw": _serial(raw)},
        "indicators": facts, "components": components, "context_weights": boost,
        "weights": w, "weights_source": w_source, "assets": assets,
        "confirmation": confirmation, "track_record": record,
        "eligibility": _eligibility(facts),
        "layers": {
            "data_completeness": {"pct": completeness, "with_actual": len(with_actual),
                                  "scoreable": len(scoreable), "indicators": len(facts),
                                  "unverified": len(unverified),
                                  "note": ("share of tracked indicators carrying a VALIDATED actual (feed or "
                                           "official series); lagged calendar figures are counted apart")},
            "economic_assessment": {k: v.get("score") for k, v in components.items()},
            "market_confirmation": confirmation,
            "historical_performance": record,
            "statistical_confidence": {"surprise_samples": sample, "track_record_n": n_track,
                                       "note": ("surprise distributions use stored calendar forecasts; "
                                                "the track record is the recorded calls scored after 7 days. "
                                                f"n<{PRELIMINARY_N} is PRELIMINARY by the Evidence Law")},
        },
        # v5.152 — two statuses stand apart; the one "confidence" word is kept
        # only for callers that still read it and says so
        "statuses": {
            "data_completeness": {"pct": completeness, "with_actual": len(with_actual), "indicators": len(facts),
                                  "eligible": sum(1 for f in facts if str(f.get("eligibility", "")).startswith("ELIGIBLE")),
                                  "word": ("NONE" if completeness == 0 else "LOW" if completeness < 40
                                           else "PARTIAL" if completeness < 70 else "HIGH"),
                                  "note": "how much of the data the engine has — says nothing about whether its calls are right"},
            "predictive_validation": {"n": n_track, "per_asset": {k: v["status"] for k, v in record.items()},
                                      "word": ("NO RECORD" if n_track == 0 else "PRELIMINARY" if n_track < PRELIMINARY_N
                                               else "MEASURED"),
                                      "note": "whether the recorded calls were right, with n — says nothing about data completeness"},
        },
        "event_risk": risk,
        "confidence": {**confidence, "deprecated": "v5.152: read statuses.data_completeness and statuses.predictive_validation; one word cannot carry two facts"},
        "authority": ("analytical context only — read-only; no engine reads it, it gates nothing, "
                      "it reaches no executor; weights are defaults until the validation layer says otherwise"),
    }


def _confidence(completeness: int, scoreable: int, total: int, n_track: int) -> dict:
    """An evidence-based word. It is NOT a probability."""
    if scoreable == 0:
        return {"word": UNKNOWN, "why": ("no indicator is scoreable yet (no official series stored: run the "
                                         "FRED pull). A score is a weighted reading of the data, never a probability")}
    if completeness < 40 or scoreable < 6:
        word = "LOW"
    elif completeness < 70 or n_track < PRELIMINARY_N:
        word = "MODERATE"
    else:
        word = "HIGHER"
    return {"word": word,
            "why": (f"data completeness {completeness}% · {scoreable}/{total} indicators scoreable · "
                    f"track record n={n_track} ({'below' if n_track < PRELIMINARY_N else 'at or above'} the "
                    f"{PRELIMINARY_N} floor). A score is a weighted reading of the data, never a probability")}


def _serial(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _serial(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_serial(x) for x in v]
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def as_json(b: dict) -> dict:
    return _serial(b)


# ── recording and scoring the engine's own calls (the validation layer) ──

def record_calls(db: Session, b: dict | None = None, now: datetime | None = None) -> int:
    """One MacroPrediction per asset per horizon, from the board, with the
    asset's own 1d close as the reference. Never re-predicts inside a
    horizon (an accuracy that counts page views would be no accuracy)."""
    from app.models.trading import Candle, MacroPrediction

    now = aware(now) if now else datetime.now(timezone.utc)
    b = b or board(db, now)
    written = 0
    for asset, symbol in (("USD", "DXY"), ("GOLD", "GOLD"), ("SILVER", "SILVER"), ("US100", "US100")):
        rule = f"{RULE}:{asset}"
        # v5.152 — "inside the horizon" is measured from `now`, not from the
        # table's newest row: a row made AFTER `now` (a replay at an earlier
        # clock) is not a reason to skip, by the point-in-time law
        recent = (db.query(MacroPrediction)
                  .filter(MacroPrediction.rule == rule,
                          MacroPrediction.made_at > now - timedelta(days=HORIZON_DAYS),
                          MacroPrediction.made_at <= now).first())
        if recent is not None:
            continue
        a = b["assets"][asset]
        if a.get("preliminary", False) and a.get("word") != UNKNOWN:
            continue                               # PRELIMINARY — UNVALIDATED is never a call
        direction = ("UP" if a["word"] == SUPPORTIVE else "DOWN" if a["word"] == HEADWIND
                     else "NEUTRAL" if a["word"] == BALANCED else "UNKNOWN")
        ref = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d", Candle.ts <= now)
               .order_by(Candle.ts.desc()).first())
        db.add(MacroPrediction(
            rule=rule, made_at=now, resolves_at=now + timedelta(days=HORIZON_DAYS),
            direction=direction, confidence=a.get("completeness") or 0.0,
            basis=(a.get("why") or "")[:255],
            inputs={"score": a.get("score"), "components": b["layers"]["economic_assessment"],
                    "completeness": b["layers"]["data_completeness"]["pct"],
                    "symbol": symbol, "ref_note": f"{symbol} 1d close" if ref else f"no {symbol} 1d candle",
                    **forecast_record(RULE, now, HORIZON_DAYS, symbol, ref,
                                      scoring_rule=f"HIT when {symbol}'s 1d close at expiry moved ≥{FLAT_PCT}% in the call's "
                                                   f"direction from the reference; FLAT inside ±{FLAT_PCT}%; MISS otherwise; "
                                                   "UNSCORABLE without a stored candle")},
            outcome="PENDING", ref_price=ref.close if ref else None))
        written += 1
    if written:
        db.commit()
    return written


FLAT_PCT = 0.15


def forecast_record(model: str, made_at: datetime, horizon_days: int, symbol: str, ref, scoring_rule: str) -> dict:
    """v5.152 — the fields every forecast must carry to be auditable later:
    model version, creation time, reference price with its source and
    time, horizon, expiry, the scoring rule in words. The outcome is
    written on the same row when scored."""
    from app.version import VERSION

    return {"model_version": f"{model}@{VERSION}", "made_at": aware(made_at).isoformat(),
            "reference_price": getattr(ref, "close", None) if ref is not None else None,
            "reference_source": (f"{symbol} 1d close of {aware(ref.ts):%Y-%m-%d}" if ref is not None else f"no {symbol} 1d candle"),
            "horizon_days": horizon_days, "expires_at": (aware(made_at) + timedelta(days=horizon_days)).isoformat(),
            "scoring_rule": scoring_rule}


def score_due(db: Session, now: datetime | None = None, flat_pct: float = FLAT_PCT) -> int:
    """Score every engine call whose horizon closed, against the asset's own
    stored 1d close. UNSCORABLE when there is no candle — never inferred."""
    from app.models.trading import Candle, MacroPrediction

    now = aware(now) if now else datetime.now(timezone.utc)
    due = (db.query(MacroPrediction)
           .filter(MacroPrediction.rule.like(f"{RULE}:%"), MacroPrediction.outcome == "PENDING",
                   MacroPrediction.resolves_at <= now).all())
    for row in due:
        symbol = (row.inputs or {}).get("symbol") or "DXY"
        settle = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d",
                                          Candle.ts <= aware(row.resolves_at))
                  .order_by(Candle.ts.desc()).first())
        if row.direction in ("NEUTRAL", "UNKNOWN"):
            row.outcome, row.outcome_note = "UNSCORABLE", f"the call was {row.direction}: nothing to be right about"
        elif settle is None or row.ref_price in (None, 0):
            row.outcome, row.outcome_note = "UNSCORABLE", f"no stored {symbol} 1d candle to settle against"[:255]
        else:
            move = (settle.close - row.ref_price) / row.ref_price * 100
            if abs(move) < flat_pct:
                row.outcome, row.outcome_note = "FLAT", f"{symbol} moved {move:+.2f}%, inside ±{flat_pct}%"
            else:
                row.outcome = "HIT" if (move > 0) == (row.direction == "UP") else "MISS"
                row.outcome_note = f"{symbol} moved {move:+.2f}% over {HORIZON_DAYS} days"[:255]
        row.settle_price = settle.close if settle else None
        row.scored_at = now
    if due:
        db.commit()
    return len(due)
