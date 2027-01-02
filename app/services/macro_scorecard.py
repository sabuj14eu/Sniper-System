"""📊 MACRO SCORECARD — key USD data, latest vs previous vs expected, with a
deterministic "impact on USD" per row (v5.47). A DISPLAY and a read-only
fact feed. No engine reads it; the bots' live path does not either.

WHY. Shyam showed a "key data ahead of the Fed" sheet and asked whether
the bot should know more news. The platform already stores every
economic event the brain posts hourly, with expected / previous / actual
where the feed carries them. This renders that stored data the way the
sheet does — per category, latest vs previous, USD bullish or bearish by
a FIXED direction rule — and says on every row where the number came
from and how old the calendar is (Freshness Law).

THE RULE IS STATIC AND DISCLOSED. For each indicator the table says
whether a HIGHER reading is USD-positive (retail sales, payrolls, CPI,
ISM …) or USD-negative (unemployment rate, jobless claims). "Bullish" =
the latest reading moved in the USD-positive direction versus the
previous one; "Bearish" the opposite; "Neutral" unchanged; UNKNOWN when
the actual is not released or not parseable. A category verdict counts
its rows and says n. Nothing here predicts, gates or dispatches.

NOT FOR THE LIVE PATH. Macro narrative is exactly the intelligence the
V7 plan keeps OUT of the decision maker until the evidence tables show
it predicts something out of sample (Model Lab law). The AI Helper may
read it; the desk may show it; v7 and v18 do not consult it.

v5.48 — WHY THE TABLE READ "MOSTLY UNKNOWN", AND WHAT ACTUALLY FIXED IT.
Shyam reported the board as mostly UNKNOWN. Two causes, and only one of
them was ours:

1. OURS, AND FIXED HERE. The window was `event_time <= now`, so the
   board could only ever show the PAST, and an indicator with no past
   release in the window vanished into a footnote instead of getting a
   row. The feed is `ff_calendar_thisweek.json` — THIS WEEK — so early
   in the week almost nothing had released yet and most of the table was
   simply absent. Every indicator now always gets a row carrying its own
   STATE, and scheduled releases (this week, ahead of now) are shown as
   SCHEDULED with their date. That is the table being full of what the
   calendar actually holds, rather than full-looking.

2. NOT OURS, AND NOT INVENTABLE. A monthly indicator releases once a
   month; a one-week feed cannot contain 45 days of them. The store
   fills as the weeks pass, provided the hourly post keeps running. No
   display change can conjure a release that was never posted, and the
   row says NOT_IN_WINDOW rather than implying the number is missing.

A cell is never filled by inference. UNKNOWN stays UNKNOWN; what changed
is that the reader is now told WHICH kind of absence it is, because
"not released yet", "released with no figure" and "never posted to us"
have three different fixes.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent
from app.services.market_time import aware
from app.services.news_state import calendar_facts

RULE = "macro-scorecard-v6"

# Why a cell is empty. The whole point of v5.48: "UNKNOWN" was one word
# for four different situations, and they do not share a fix.
RELEASED = "RELEASED"          # actual present — the comparison is real
SCHEDULED = "SCHEDULED"        # in the calendar, ahead of now, not out yet
NO_FIGURE = "NO_FIGURE"        # release time passed, feed carried no actual
NOT_IN_WINDOW = "NOT_IN_WINDOW"  # no row at all for this indicator
STATE_NOTE = {
    RELEASED: "released; the figure is the feed's own",
    SCHEDULED: "scheduled — not released yet. Not a missing number, a future one",
    NO_FIGURE: "release time has passed and the feed carried no actual; "
               "the hourly re-post is how it arrives",
    NOT_IN_WINDOW: "no release of this indicator is stored for the window — "
                   "monthly data and a one-week feed, not a fault",
}
LOOKBACK_DAYS = 45
# The calendar the brain posts is ff_calendar_thisweek.json, so what lies
# AHEAD is as real as what lies behind — and on a Monday it is most of what
# there is. Showing only the past is what made the board look empty.
LOOKAHEAD_DAYS = 9
BULLISH, BEARISH, NEUTRAL, UNKNOWN = "USD Bullish", "USD Bearish", "USD Neutral", "UNKNOWN"
AUTHORITY = ("display + read-only feed — a fixed direction rule over stored calendar rows; "
             "no engine reads this, it gates nothing, it predicts nothing")

# (title pattern, label, higher reading is USD-positive?)
#
# v5.137 — ONE PATTERN, ONE MEASURE. The 13 Oct board showed "Core CPI
# 2.5% vs 0.2%": a y/y figure on an m/m row, because `core cpi` matched
# both ForexFactory titles and the recovery took the next row's `previous`
# from the other measure. "GDP 6.4% vs 1.5%" was the GDP Price Index on
# the GDP row; "Non-Farm Payrolls 30 Sep 162K" was ADP's row (its title
# also says Non-Farm); "Trade Balance −88.6B vs −118.8B" was the Goods
# balance. Every pattern now names its measure (m/m, y/y, q/q) or excludes
# its look-alike, and a successor row must carry the SAME measure
# (`measure_key`) before its `previous` may name this release's figure.
CATEGORIES = [
    ("Health of the consumer", [
        (r"core retail sales", "Core Retail Sales MoM", True),
        (r"^(?!.*core).*retail sales", "Retail Sales MoM", True),
        (r"consumer sentiment", "UMich Consumer Sentiment", True),
        (r"consumer confidence", "CB Consumer Confidence", True),
    ]),
    ("Labor market", [
        (r"\badp\b.*weekly|weekly.*\badp\b", "ADP Weekly", True),
        (r"\badp\b", "ADP Employment", True),
        # v5.273 — "Revised Nonfarm Productivity q/q" is another report (quarterly, in percent). The
        # old pattern took any title with "nonfarm": on 2026-12-08 the row showed the productivity
        # release's date, previous and forecast beside the payrolls figure, and voted.
        (r"^(?!.*\badp\b)(?!.*productiv).*(non-?farm|payroll)", "Non-Farm Payrolls", True),
        (r"unemployment rate", "Unemployment Rate", False),
        (r"average hourly earnings", "Avg Hourly Earnings MoM", True),
        (r"jobless claims|unemployment claims", "Initial Jobless Claims", False),
        (r"jolts", "JOLTS Job Openings", True),
    ]),
    ("Inflation", [
        # a title that names neither m/m nor y/y is read as the monthly change
        (r"^(?!.*y/y).*(core cpi|core consumer price)", "CPI Core", True),
        (r"core cpi y/y|core consumer price.*y/y", "CPI Core YoY", True),
        (r"^(?!.*core)(?!.*y/y).*(\bcpi\b|consumer price)", "CPI", True),
        (r"^(?!.*core).*(\bcpi y/y|consumer price.*y/y)", "CPI YoY", True),
        (r"core ppi|core producer price", "PPI Core", True),
        (r"^(?!.*core).*(\bppi\b|producer price)", "PPI", True),
        (r"core pce", "Core PCE", True),
        (r"^(?!.*core).*pce price", "PCE", True),
    ]),
    ("Housing market", [
        (r"nahb", "NAHB Housing Market Index", True),
        (r"existing home sales", "Existing Home Sales", True),
        (r"pending home sales", "Pending Home Sales", True),
        (r"new home sales", "New Home Sales", True),
        (r"housing starts", "Housing Starts", True),
        (r"building permits", "Building Permits", True),
    ]),
    ("Manufacturing & services", [
        (r"^(?!.*price).*\bgdp\b", "GDP", True),
        (r"ism manufacturing prices|manufacturing prices", "ISM Manufacturing Prices", True),
        (r"^(?!.*price).*ism manufacturing", "ISM Manufacturing", True),
        (r"ism services employment|services employment", "ISM Services Employment", True),
        (r"^(?!.*price)(?!.*employment).*(ism services|non-manufacturing)", "ISM Services", True),
        (r"^(?!.*goods).*trade balance", "Trade Balance", True),
        (r"industrial production", "Industrial Production", True),
        (r"^(?!.*core).*durable goods", "Durable Goods", True),
    ]),
]

_ESTIMATE_WORDS = re.compile(r"\b(prelim|preliminary|advance|advanced|final|revised|flash|second|third)\b")


def measure_key(title: str | None) -> str:
    """The MEASURE a calendar title names, estimate words removed: 'Final GDP
    q/q' and 'Advance GDP q/q' are one measure; 'CPI m/m' and 'CPI y/y' are
    two. Two rows may stand in for each other only when their keys match."""
    t = (title or "").lower()
    t = _ESTIMATE_WORDS.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def period_kind(title: str | None) -> str:
    """m/m · y/y · q/q · level — the frequency the title names, so a monthly
    change is never compared with an annual one."""
    t = (title or "").lower()
    for kind in ("m/m", "y/y", "q/q"):
        if kind in t:
            return kind
    if "mom" in t:
        return "m/m"
    if "yoy" in t:
        return "y/y"
    return "level"


_NUM = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def parse_number(v) -> float | None:
    """'1.2%' → 1.2 · '162K' → 162 · '-88.58B' → -88.58 · '' → None.
    Suffixes are stripped, not scaled: a row compares its own numbers,
    which the feed spells the same way each time."""
    if v in (None, ""):
        return None
    m = _NUM.search(str(v).replace(",", ""))
    return float(m.group(0)) if m else None


def _decimals(text) -> int | None:
    """How many decimals a calendar figure prints: '0.3%' → 1, '162K' → 0, '1.31M' → 2."""
    if text in (None, ""):
        return None
    m = _NUM.search(str(text).replace(",", ""))
    if not m:
        return None
    frac = re.split(r"[.,]", m.group(0))
    return len(frac[1]) if len(frac) > 1 else 0


def published_text(value: float, unit: str, references) -> str | None:
    """v5.272 — a figure COMPUTED from the official series, at the precision the
    calendar itself prints for this row (the finer of its previous and expected).

    The 10 Dec 2026 board read `CPI Core 0.296256% vs 0.3% → USD Bearish`. The
    release printed 0.3 %; the agency rounds the change it computes from the
    same published index. Comparing six computed digits with one published
    digit is arithmetic about rounding. Halves go up, as a release prints
    them; float noise is removed first; "-0.0" is "0.0". With no reference
    there is no precision to take, and none is invented: None."""
    from decimal import ROUND_HALF_UP, Decimal

    places = [d for d in (_decimals(r) for r in references) if d is not None]
    if not places:
        return None
    q = Decimal(1).scaleb(-max(places))
    d = Decimal(repr(round(float(value), 9))).quantize(q, rounding=ROUND_HALF_UP)
    if d == 0:
        d = abs(d)
    return f"{d}{unit}"


def direction(actual, reference, higher_is_bullish: bool) -> str:
    a, r = parse_number(actual), parse_number(reference)
    if a is None or r is None:
        return UNKNOWN
    if a == r:
        return NEUTRAL
    up = a > r
    return BULLISH if up == higher_is_bullish else BEARISH


def _match(title: str, patterns) -> tuple[str, bool] | None:
    t = (title or "").lower()
    for pat, label, higher in patterns:
        if re.search(pat, t):
            return label, higher
    return None


def _row_state(e: EconomicEvent | None, now: datetime) -> str:
    if e is None:
        return NOT_IN_WINDOW
    if e.actual not in (None, ""):
        return RELEASED
    return SCHEDULED if aware(e.event_time) > now else NO_FIGURE


def board(db: Session, now: datetime | None = None,
          lookback_days: int = LOOKBACK_DAYS,
          lookahead_days: int = LOOKAHEAD_DAYS) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    since = now - timedelta(days=lookback_days)
    until = now + timedelta(days=lookahead_days)
    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.currency == "USD",
                    EconomicEvent.event_time >= since, EconomicEvent.event_time <= until)
            .order_by(EconomicEvent.event_time.desc()).all())
    # v5.80 — WHY a figure is missing. The feed carries ONE WEEK and the
    # actual arrives only through the hourly re-post, so a release that
    # happened while the calendar post was down (INC-0014, the wiped
    # crontab) can never be filled in later. That is MISSED, a different
    # fact from "the feed carried no actual"; the page says which.
    from app.models.platform import WebhookLog

    posts = [aware(w.created_at) for w in db.query(WebhookLog)
             .filter(WebhookLog.endpoint == "/webhooks/brain/news",
                     WebhookLog.created_at >= since).all()]

    def _why_no_figure(e: EconomicEvent) -> tuple[str, str]:
        t = aware(e.event_time)
        after = [p for p in posts if t <= p <= t + timedelta(days=7)]
        if not after:
            return ("MISSED", "no calendar post was logged in the 7 days after this release — the "
                              "feed carries one week, so the figure can no longer arrive by itself "
                              "(a historical re-post would fill it)")
        return ("NO ACTUAL", f"the calendar posted {len(after)} time(s) after this release and carried "
                             f"no actual for it")

    # v5.136 — WHERE AN ACTUAL CAN COME FROM, in order, each labelled:
    # (1) the feed's own `actual` (never seen on this feed — CARRIES NONE);
    # (2) FRED, the official series behind the release, transformed to the
    #     calendar's unit (services/macro_sources);
    # (3) the NEXT release's `previous` for the same indicator — the feed
    #     names there what THIS release printed, lagged one cycle. It is not
    #     the same row's previous (that would be inventing a result).
    from app.services import macro_sources as src

    def _fred_prior(label: str, period: date) -> tuple[str | None, str]:
        """The series' value for the exact prior period of `period`, as text."""
        spec = src.SERIES.get(label) or {}
        if not spec.get("fred"):
            return None, ""
        try:
            from app.services.macro_engine import derived_series, prior_period

            hist = src.series_history(db, spec["fred"], limit=60)
            series = dict(derived_series([(o.period, o.value) for o in hist], "level", spec.get("scale", 1.0),
                                         spec.get("freq", "M")))
            want = prior_period(spec.get("freq", "M"), period)
            v = series.get(want)
            if v is None:
                return None, f"FRED:{spec['fred']} holds no {want}"
            return f"{v:g}{spec.get('unit', '')}", f"prior period {want} from FRED:{spec['fred']} (the calendar's previous is the prior estimate of the same quarter)"
        except Exception as exc:                 # noqa: BLE001
            return None, f"FRED read failed: {type(exc).__name__}"

    def _fred_actual(label: str, e: EconomicEvent) -> tuple[str | None, str, date | None]:
        spec = src.SERIES.get(label) or {}
        if not spec.get("fred"):
            return None, spec.get("why", ""), None
        try:
            from app.services.macro_engine import derived_series, ref_for

            hist = src.series_history(db, spec["fred"], limit=60)
            series = derived_series([(o.period, o.value) for o in hist],
                                    src.transform_for(e.title, spec), spec.get("scale", 1.0), spec.get("freq", "M"))
            release = aware(e.event_time).date()
            ref = ref_for(spec, release)
            usable = [(d, v) for d, v in series if d <= ref]
            if not usable:
                return None, f"FRED:{spec['fred']} holds no period ≤ {ref}", None
            d, v = usable[-1]
            if not src.same_period(spec.get("freq", "M"), d, ref):
                # v5.143 — an older period is not this release's actual
                return None, f"FRED:{spec['fred']} newest {d} is before this release's period {ref} (source lag)", None
            return f"{v:g}{spec.get('unit', '')}", f"FRED:{spec['fred']} period {d}", d
        except Exception as exc:                 # noqa: BLE001 — a missing table is a state
            return None, f"FRED read failed: {type(exc).__name__}", None

    cats = []
    for cat_name, patterns in CATEGORIES:
        # Newest RELEASED wins for the comparison; if an indicator has no
        # released row we still want to show its next scheduled one rather
        # than drop it, which is what used to empty the table.
        # v5.136 — WHICH ROW IS "LATEST". The old rule kept the LAST pending
        # row seen in a newest-first scan, i.e. the OLDEST row in the window:
        # on 13 Oct the board showed 2 Sep releases as the latest. Now, per
        # label: the newest PAST row whose figure is known (feed, FRED, or the
        # next release's `previous`); else the newest past row as NO_FIGURE;
        # else the soonest SCHEDULED row. `next_at` is the soonest future row.
        past: dict[str, list[EconomicEvent]] = {}
        future: dict[str, list[EconomicEvent]] = {}
        for e in rows:                                   # newest first
            hit = _match(e.title, patterns)
            if hit is None:
                continue
            (past if aware(e.event_time) <= now else future).setdefault(hit[0], []).append(e)

        def _resolve(label: str, cand: EconomicEvent, successor: EconomicEvent | None):
            """(actual, source, period, validated, note) for one past row, in
            source order. VALIDATED means the feed's own actual or the official
            series; the next release's `previous` is kept for inspection and
            never validated (it is lagged, and may already be revised)."""
            if cand.actual not in (None, ""):
                return cand.actual, "calendar feed", aware(cand.event_time).date(), True, ""
            v, note, period = _fred_actual(label, cand)
            if v is not None:
                return v, note, period, True, ""
            if successor is not None and successor.previous not in (None, ""):
                return (successor.previous,
                        f"next release's 'previous' ({aware(successor.event_time):%d %b}, same measure "
                        f"'{measure_key(successor.title)}'), lagged one cycle — UNVERIFIED",
                        aware(cand.event_time).date(), False, "")
            return None, None, None, False, note

        ordered = []
        for _pat, label, higher in patterns:
            e, actual, actual_source, actual_period, lag_note = None, None, None, None, ""
            validated = False
            plist = past.get(label, [])
            newer = None                                 # v5.272 — a newer release than the row shown
            for i, cand in enumerate(plist):             # newest first
                # the successor is the nearest NEWER row of the SAME measure
                successor = next((x for x in reversed(plist[:i])
                                  if measure_key(x.title) == measure_key(cand.title)), None)
                a, srcnote, period, ok, note = _resolve(label, cand, successor)
                if a is not None:
                    e, actual, actual_source, actual_period, validated = cand, a, srcnote, period, ok
                    # v5.272 — the scan fell back past a release that HAS happened and
                    # has no figure. The older print is a true fact about its own
                    # release; it is not the latest reading and may not vote as one.
                    newer = plist[0] if i > 0 else None
                    break
                if i == 0:
                    lag_note = note or ""
            if e is None:
                e = plist[0] if plist else (future[label][-1] if future.get(label) else None)
            recovered = actual if (e is not None and e.actual in (None, "")) else None
            pending = {label: future[label][-1]} if future.get(label) else {}
            state = _row_state(e, now) if actual is None else RELEASED
            why_kind, why = _why_no_figure(e) if state == NO_FIGURE else ("", "")
            if state == NO_FIGURE and lag_note:
                why += f" · {lag_note}"
            # the §6 vocabulary beside the display state
            spec = src.SERIES.get(label) or {}
            if e is None:
                release_status = src.UNKNOWN
            elif state == SCHEDULED:
                release_status = src.NOT_RELEASED
            elif actual is not None:
                release_status = src.RELEASED_WITH_ACTUAL
            elif spec.get("fred") is None and label in src.SERIES:
                release_status = src.SOURCE_UNAVAILABLE
            else:
                release_status = src.RELEASED_NO_ACTUAL
            # v5.144 — GDP's calendar previous is the prior ESTIMATE of the same
            # quarter; "vs previous" compares with the prior QUARTER from the series
            prev_ref = e.previous if e else None
            prev_note = ""
            if e is not None and spec.get("previous_is_prior_estimate") and actual_period is not None:
                prev_ref, prev_note = _fred_prior(label, actual_period)
            # v5.272 — THE FIGURE AS PUBLISHED. An actual computed from the official
            # series is compared at the calendar's own precision; `actual` keeps the
            # computed figure for every reader that calculates (the engine).
            shown = actual
            if actual is not None and validated and recovered is not None:
                num = parse_number(actual)
                pub = (published_text(num, spec.get("unit", ""), [prev_ref, e.expected])
                       if num is not None else None)
                shown = pub or actual
            superseded = newer is not None
            newer_why = ""
            if superseded:
                newer_why = lag_note or _why_no_figure(newer)[1]
            nxt = pending.get(label)
            row = {
                "label": label, "state": state, "state_note": STATE_NOTE[state],
                "release_status": release_status,
                # v5.137 — the measure and its frequency, and whether the figure
                # is VALIDATED (feed or official series) or lagged/unverified.
                "measure": measure_key(e.title) if e else None,
                "period_kind": period_kind(e.title) if e else None,
                "validated": bool(validated) if actual is not None else False,
                "why_kind": why_kind, "why": why,
                "higher_is_usd_bullish": higher,
                "title": e.title if e else None,
                "period": aware(e.event_time) if e else None,
                "impact": e.impact if e else None,
                "actual": actual,
                # v5.272 — what the release printed (the calendar's precision); equals
                # `actual` when the figure is the feed's own or no reference exists
                "actual_published": shown,
                "actual_source": (actual_source if recovered is not None
                                  else ("calendar feed" if actual is not None else None)),
                "actual_period": actual_period,
                "previous": prev_ref,
                "previous_note": prev_note,
                "prior_estimate": (e.previous if (e is not None and spec.get("previous_is_prior_estimate")) else None),
                "expected": e.expected if e else None,
                "released": state == RELEASED,
                "vs_previous": (direction(shown, prev_ref, higher)
                                if state == RELEASED else UNKNOWN),
                "vs_expected": (direction(shown, e.expected, higher)
                                if state == RELEASED else UNKNOWN),
                # v5.272 — a newer release exists and has no figure: this row is the
                # release BEFORE it. Shown and named; never counted in the verdict.
                "superseded": superseded,
                "newer_release_at": aware(newer.event_time) if superseded else None,
                "newer_release_why": newer_why,
                # the official series is behind the release shown (NO_FIGURE rows)
                "source_note": lag_note if state == NO_FIGURE else "",
                # v5.272 — the NEXT release's own consensus and previous. `expected`
                # and `previous` above belong to the release in `period`.
                "next_expected": nxt.expected if nxt is not None else None,
                "next_previous": nxt.previous if nxt is not None else None,
                "next_implies": (direction(nxt.expected, nxt.previous, higher)
                                 if nxt is not None else UNKNOWN),
                # v5.51 — THE FORWARD ROW. What the consensus implies if the
                # release lands exactly at forecast. Computable from
                # `expected` and `previous` alone, which the feed carries
                # even for rows whose `actual` never arrived — and on this
                # box that is every row. A board at 0% coverage still holds
                # 27 forecasts, and showing nothing while holding them is a
                # worse answer than showing what they imply.
                #
                # IT IS NOT A RESULT. It says what WOULD follow, not what
                # did; it is counted separately and never enters the
                # category verdict, which stays a statement about releases.
                "expected_implies": (direction(e.expected, prev_ref, higher)
                                     if e else UNKNOWN),
                "next_at": aware(pending[label].event_time) if label in pending else None,
                "source": ((actual_source if recovered is not None
                            else "calendar feed (brain hourly post), stored verbatim")
                           if e else "no stored row for this indicator"),
            }
            ordered.append(row)
        # v5.137 — only VALIDATED figures vote; an unverified (lagged) row is
        # shown with its direction but counted in `unverified`, never in n.
        # v5.272 — nor does a SUPERSEDED release: the newest one has no figure yet.
        known = [r["vs_previous"] for r in ordered
                 if r["vs_previous"] in (BULLISH, BEARISH) and r["validated"] and not r["superseded"]]
        unverified = sum(1 for r in ordered if r["released"] and not r["validated"])
        superseded_n = sum(1 for r in ordered if r["superseded"])
        bull, bear = known.count(BULLISH), known.count(BEARISH)
        verdict = (UNKNOWN if not known else BULLISH if bull > bear else BEARISH if bear > bull else NEUTRAL)
        # The forward verdict, from forecasts rather than results. Same
        # counting rule, kept in its own fields so the two can never be read
        # as one number.
        fwd = [r["expected_implies"] for r in ordered
               if r["expected_implies"] in (BULLISH, BEARISH)]
        f_bull, f_bear = fwd.count(BULLISH), fwd.count(BEARISH)
        forecast = (UNKNOWN if not fwd else BULLISH if f_bull > f_bear
                    else BEARISH if f_bear > f_bull else NEUTRAL)
        # v5.273 — the same count over releases STILL AHEAD (`next_implies`: the pending release's own
        # consensus vs its previous). `forecast*` above also counts the forecasts of releases that have
        # already printed — on the afternoon of a CPI it "forecast" that CPI. Appended keys; the old
        # ones are untouched and the page names them as settled.
        ahead = [r["next_implies"] for r in ordered if r["next_implies"] in (BULLISH, BEARISH)]
        a_bull, a_bear = ahead.count(BULLISH), ahead.count(BEARISH)
        ahead_verdict = (UNKNOWN if not ahead else BULLISH if a_bull > a_bear
                         else BEARISH if a_bear > a_bull else NEUTRAL)
        counts = {s: sum(1 for r in ordered if r["state"] == s)
                  for s in (RELEASED, SCHEDULED, NO_FIGURE, NOT_IN_WINDOW)}
        cats.append({"name": cat_name, "rows": ordered, "verdict": verdict,
                     "n": len(known), "bullish": bull, "bearish": bear,
                     "forecast": forecast, "forecast_n": len(fwd),
                     "forecast_bullish": f_bull, "forecast_bearish": f_bear,
                     "ahead": ahead_verdict, "ahead_n": len(ahead),
                     "ahead_bullish": a_bull, "ahead_bearish": a_bear,
                     "states": counts, "unverified": unverified, "superseded": superseded_n,
                     "missing": [r["label"] for r in ordered if r["state"] == NOT_IN_WINDOW]})
    return {"rule": RULE, "as_of": now, "lookback_days": lookback_days,
            "lookahead_days": lookahead_days,
            "calendar": calendar_facts(db, now), "categories": cats,
            "usd_rows": len(rows), "authority": AUTHORITY,
            "feed_actuals": src.feed_carries_actuals(db),
            "fred": src.last_receipt(db),
            "coverage": _coverage(cats),
            "direction_rule": ("Bullish = the latest reading moved in the USD-positive direction "
                               "versus the previous one for THAT indicator (higher payrolls, CPI, "
                               "ISM …; lower unemployment, claims); Neutral = unchanged; UNKNOWN = "
                               "not released or not parseable. Counted, never weighted.")}


def _coverage(cats: list[dict]) -> dict:
    """How much of the board is actually carrying a figure.

    The honest headline for a reader who sees a lot of UNKNOWN: this says
    what share of the indicators have a released number, and names the
    reason for the rest. A board that is 20% covered is not a broken page,
    it is a thin calendar — and those need different responses.
    """
    rows = [r for c in cats for r in c["rows"]]
    total = len(rows) or 1
    by_state = {s: sum(1 for r in rows if r["state"] == s)
                for s in (RELEASED, SCHEDULED, NO_FIGURE, NOT_IN_WINDOW)}
    missed = sum(1 for r in rows if r.get("why_kind") == "MISSED")     # a WHY, not a fifth state
    superseded = sum(1 for r in rows if r.get("superseded"))            # v5.272 — released, but not the latest release
    return {"missed": missed, "superseded": superseded, "indicators": len(rows), "by_state": by_state,
            "released_pct": round(by_state[RELEASED] / total * 100),
            "note": ("a monthly indicator releases once a month and the feed posts one "
                     "week at a time, so a low percentage early in a cycle is expected; "
                     "it fills as the weeks accumulate")}


def as_json(b: dict) -> dict:
    def conv(v):
        if isinstance(v, datetime):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        if isinstance(v, list):
            return [conv(x) for x in v]
        return v
    return conv(b)


# ─────────────────────────────────────────────────────────────────────────
# 🔮 THE PREDICTION (v5.48)
#
# ONE call, from the board above, by a rule fixed here and disclosed on the
# page. It is display and evidence. No engine reads it; it gates nothing; it
# reaches no executor; and it may not become a filter until the Evidence Law
# is satisfied out of sample.
#
# THE RULE, in full:
#   1. Each CATEGORY votes once — not each indicator. Five released housing
#      numbers should not outvote one payrolls print, and counting rows
#      instead of categories would let whichever category the feed happens
#      to carry most of decide the answer.
#   2. A category votes only if it has a released comparison (n >= 1).
#   3. score = (bullish categories − bearish categories) ÷ voting categories.
#   4. |score| >= MIN_EDGE → USD_UP / USD_DOWN. Below it → NEUTRAL.
#   5. Fewer than MIN_CATEGORIES voting → **UNKNOWN**. Not neutral: neutral
#      is a reading, UNKNOWN is the absence of one, and a board with two
#      categories in it cannot tell those apart.
#
# CONFIDENCE IS EVIDENCE COMPLETENESS, NOT CERTAINTY. It is the share of
# categories that carried a figure. A number that rose because the rule felt
# surer would be the thing this whole file exists not to do.
#
# WHY DXY, AND WHY IT MAY REFUSE TO SCORE. The call is about the dollar, so
# it is scored against the dollar's own stored candles. If DXY is not in the
# candle store the outcome is UNKNOWN with the reason recorded — never
# scored against an inferred price, and never quietly dropped. A refusal to
# score is part of the record.
# ─────────────────────────────────────────────────────────────────────────

PREDICTION_RULE = "macro-prediction-v1"
HORIZON_DAYS = 7
MIN_CATEGORIES = 3          # below this the board cannot support a direction
# Roughly a two-to-one lean among the categories that voted. Checked against
# the cases rather than chosen by feel: 2-1 of three scores 0.333 and fires;
# 3-2 of five scores 0.200 and does not; 4-1 of five scores 0.600 and does.
# At 0.34 — the first value tried — a clean 2-1 majority fell just under and
# the rule could only ever speak on a clean sweep, which is a rule that says
# NEUTRAL forever and looks careful while being useless.
MIN_EDGE = 0.33
DXY = "DXY"
# How much DXY must move for the call to count as right. Smaller than this is
# noise, and scoring noise as a hit is how an accuracy figure becomes a lie.
FLAT_PCT = 0.15

USD_UP, USD_DOWN, PRED_NEUTRAL, PRED_UNKNOWN = "USD_UP", "USD_DOWN", "NEUTRAL", "UNKNOWN"
HIT, MISS, FLAT, UNSCORABLE, PENDING = "HIT", "MISS", "FLAT", "UNSCORABLE", "PENDING"
EVIDENCE_FLOOR = 20         # n<20 is luck; ~100 to judge. Stated on the page.


def predict(board_now: dict) -> dict:
    """The call, derived from a board. Pure: reads nothing, writes nothing."""
    voting = [c for c in board_now["categories"] if c["n"] >= 1]
    total = len(board_now["categories"]) or 1
    bull = sum(1 for c in voting if c["verdict"] == BULLISH)
    bear = sum(1 for c in voting if c["verdict"] == BEARISH)
    confidence = round(len(voting) / total, 3)

    if len(voting) < MIN_CATEGORIES:
        return {
            "rule": PREDICTION_RULE, "direction": PRED_UNKNOWN,
            "confidence": confidence, "horizon_days": HORIZON_DAYS,
            "voting": len(voting), "bullish": bull, "bearish": bear, "score": None,
            "basis": (f"only {len(voting)} of {total} categories carry a released "
                      f"comparison; {MIN_CATEGORIES} are needed. UNKNOWN is the "
                      "answer, not NEUTRAL — an absent reading is not a flat one"),
        }
    score = round((bull - bear) / len(voting), 3)
    direction_ = (USD_UP if score >= MIN_EDGE else
                  USD_DOWN if score <= -MIN_EDGE else PRED_NEUTRAL)
    return {
        "rule": PREDICTION_RULE, "direction": direction_,
        "confidence": confidence, "horizon_days": HORIZON_DAYS,
        "voting": len(voting), "bullish": bull, "bearish": bear, "score": score,
        "basis": (f"{bull} bullish vs {bear} bearish of {len(voting)} voting categories "
                  f"→ score {score:+.2f} against an edge of ±{MIN_EDGE}; confidence is "
                  f"evidence completeness ({len(voting)}/{total} categories), not certainty"),
    }


def _dxy_close(db: Session, at: datetime) -> tuple[float | None, str]:
    """DXY's last CLOSED daily bar at or before `at`. Never interpolated."""
    from app.models.trading import Candle

    row = (db.query(Candle)
           .filter(Candle.symbol == DXY, Candle.tf == "1d", Candle.ts <= at)
           .order_by(Candle.ts.desc()).first())
    if row is None:
        return None, f"no stored {DXY} 1d candle at or before {at:%d %b %Y}"
    return row.close, f"{DXY} 1d close of {aware(row.ts):%d %b %Y}"


def record(db: Session, now: datetime | None = None) -> dict | None:
    """Write today's call, once per horizon. Returns the row's dict or None.

    Once per horizon on purpose: a rule that re-predicts on every page load
    would fill the table with the same call and make its accuracy a count of
    page views.
    """
    from app.models.trading import MacroPrediction

    now = aware(now) if now else datetime.now(timezone.utc)
    recent = (db.query(MacroPrediction)
              .filter(MacroPrediction.rule == PREDICTION_RULE,
                      MacroPrediction.made_at > now - timedelta(days=HORIZON_DAYS),
                      MacroPrediction.made_at <= now)             # v5.152: point-in-time, see macro_engine.record_calls
              .first())
    if recent is not None:
        return None
    b = board(db, now)
    call = predict(b)
    ref, ref_note = _dxy_close(db, now)
    from app.models.trading import Candle
    from app.services.macro_engine import forecast_record

    ref_row = (db.query(Candle).filter(Candle.symbol == DXY, Candle.tf == "1d", Candle.ts <= now)
               .order_by(Candle.ts.desc()).first())
    row = MacroPrediction(
        rule=PREDICTION_RULE, made_at=now,
        resolves_at=now + timedelta(days=HORIZON_DAYS),
        direction=call["direction"], confidence=call["confidence"],
        basis=call["basis"][:255],
        inputs={"score": call["score"], "voting": call["voting"],
                "bullish": call["bullish"], "bearish": call["bearish"],
                "coverage": b["coverage"], "ref_note": ref_note,
                "board_rule": b["rule"],          # v5.272 — which scorecard rule this call read
                "categories": {c["name"]: {"verdict": c["verdict"], "n": c["n"]}
                               for c in b["categories"]},
                # v5.152 — the forecast record: model version, creation time,
                # reference price + source, horizon, expiry, scoring rule
                **forecast_record(PREDICTION_RULE, now, HORIZON_DAYS, DXY, ref_row,
                                  scoring_rule=f"HIT when {DXY}'s 1d close at expiry moved ≥{FLAT_PCT}% in the call's "
                                               f"direction from the reference; FLAT inside ±{FLAT_PCT}%; MISS otherwise; "
                                               "UNSCORABLE without a stored candle or on an UNKNOWN call")},
        outcome=PENDING, ref_price=ref)
    db.add(row)
    db.commit()
    return {"id": row.id, "direction": row.direction, "made_at": row.made_at}


def score_due(db: Session, now: datetime | None = None) -> int:
    """Score every call whose horizon has closed. Returns how many."""
    from app.models.trading import MacroPrediction

    now = aware(now) if now else datetime.now(timezone.utc)
    # v5.325 — ITS OWN RULE ONLY. Until then this scorer took EVERY pending row of the table, and the macro page
    # calls it before the engine's own scorer: each call of `macro-engine-v1:<asset>` was judged here, against
    # DXY's close with the asset's own reference price, and its "UP" read as a call for a falling dollar (this
    # scorer's word is "USD_UP"). Proven by a run on 2 Jan 2027; see macro_engine.misjudged.
    due = (db.query(MacroPrediction)
           .filter(MacroPrediction.rule == PREDICTION_RULE,
                   MacroPrediction.outcome == PENDING,
                   MacroPrediction.resolves_at <= now).all())
    for row in due:
        settle, note = _dxy_close(db, aware(row.resolves_at))
        ref = row.ref_price
        if settle is None or ref in (None, 0):
            # Refusing to score IS the record. Never against a guessed price.
            row.outcome, row.outcome_note = UNSCORABLE, note[:255]
        elif row.direction in (PRED_UNKNOWN, PRED_NEUTRAL):
            row.outcome = UNSCORABLE
            row.outcome_note = (f"the call was {row.direction}; a non-directional call "
                                "has nothing to be right or wrong about")[:255]
        else:
            move = (settle - ref) / ref * 100
            if abs(move) < FLAT_PCT:
                row.outcome = FLAT
                row.outcome_note = (f"{DXY} moved {move:+.2f}%, inside the ±{FLAT_PCT}% "
                                    "noise band — neither hit nor miss")[:255]
            else:
                went_up = move > 0
                called_up = row.direction == USD_UP
                row.outcome = HIT if went_up == called_up else MISS
                row.outcome_note = f"{DXY} moved {move:+.2f}% over the horizon · {note}"[:255]
        row.settle_price = settle
        row.scored_at = now
    db.commit()
    return len(due)


def accuracy(db: Session, limit: int = 200) -> dict:
    """The scoreboard, with its n and what its n is worth."""
    from app.models.trading import MacroPrediction

    rows = (db.query(MacroPrediction)
            .filter(MacroPrediction.rule == PREDICTION_RULE)
            .order_by(MacroPrediction.made_at.desc()).limit(limit).all())
    scored = [r for r in rows if r.outcome in (HIT, MISS)]
    hits = sum(1 for r in scored if r.outcome == HIT)
    n = len(scored)
    return {
        "rule": PREDICTION_RULE, "n": n, "hits": hits, "misses": n - hits,
        "hit_rate": round(hits / n * 100) if n else None,
        "pending": sum(1 for r in rows if r.outcome == PENDING),
        "unscorable": sum(1 for r in rows if r.outcome == UNSCORABLE),
        "flat": sum(1 for r in rows if r.outcome == FLAT),
        "evidence_floor": EVIDENCE_FLOOR,
        # The label is not decoration. A hit rate over n=3 is a coin.
        "verdict": ("NOT ENOUGH EVIDENCE — n<%d is luck, not a result" % EVIDENCE_FLOOR
                    if n < EVIDENCE_FLOOR else
                    "enough to look at; ~100 before it settles anything"),
        "rows": [{"made_at": r.made_at, "direction": r.direction,
                  "confidence": r.confidence, "outcome": r.outcome,
                  "outcome_note": r.outcome_note, "resolves_at": r.resolves_at,
                  "ref_price": r.ref_price, "settle_price": r.settle_price, "scored_at": r.scored_at,
                  "record": {k: (r.inputs or {}).get(k) for k in
                             ("model_version", "reference_source", "horizon_days", "expires_at", "scoring_rule")}}
                 for r in rows[:20]],
    }
