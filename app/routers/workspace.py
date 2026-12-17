"""Trader workstation pages: Market Radar, per-asset analysis, Macro & News,
AI Council, Signal Performance Lab, Trading Calendar, Watchlist, onboarding.

All read from data the platform already mirrors (MarketBias, Signal +
SignalEvent, EconomicEvent, Trade, heartbeats) — nothing here creates or
dispatches trading decisions (Iron Rule 1)."""
from __future__ import annotations

from app.services.lane_words import V2_LANE_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from calendar import monthrange
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.platform import TelegramSettings
from app.models.trading import (
    BotSettings,
    BrainArtifact,
    Candle,
    DecisionEvent,
    EconomicEvent,
    MarketBias,
    MT5Account,
    RiskLimits,
    Signal,
    SymbolSetting,
    Trade,
)
from app.models.user import User, utcnow
from app.templating import templates

router = APIRouter(tags=["workspace"])

MACRO_SYMBOLS = ["DXY", "US10Y", "OIL", "VIX"]
# v4.72: past this, a calendar with only old rows is a dead feed (UNKNOWN).
NEWS_FEED_MAX_AGE_H = 72


def _page(request: Request, name: str, user: User, active: str, **ctx):
    return templates.TemplateResponse(request, f"dash/{name}.html", {"user": user, "active": active, **ctx})


from app.services.market_time import current_session  # noqa: E402  (one session truth)
from app.services import early_move as _early_move  # noqa: E402,F401  (registers the early-move snapshot with the app)
from app.services.brain_view import sender_tag as _sender_tag  # noqa: E402  (one sender vocabulary)


def latest_signals_by_symbol(db: Session, symbols: list[str]) -> dict[str, Signal]:
    """The newest BRAIN row per symbol (v5.255, brain-door-v1). The Radar's column is headed "Brain Truth — latest
    decision"; until 5.254 this took the newest row of ANY sender, so an NRTR EA row (hundreds a day) or the MT5
    EA's own journal line stood there as the brain's decision — the fault 5.234 fixed in the brain view and
    5.254 in the planner, still here. A `v18` row, or an EA18 row the brain decided; nothing else."""
    from app.services.brain_door import newest_brain_signals

    return newest_brain_signals(db, symbols)


def regime_of(bias: MarketBias | None) -> str:
    if bias is None:
        return "—"
    if bias.trend == "neutral":
        return "RANGE"
    return f"{'BULL' if bias.trend == 'bullish' else 'BEAR'} TREND"


SIGNAL_FRESH_HOURS = 12  # an approved signal older than this displays as EXPIRED


def signal_lifecycle(sig: Signal | None, has_open_position: bool = False) -> str:
    """Display lifecycle: candidate → approved → active → executed → closed,
    or rejected / expired. Market Truth and Brain Truth stay separate — this
    is Brain Truth only."""
    if sig is None:
        return ""
    age_h = (utcnow() - _sig_ts(sig)).total_seconds() / 3600
    if sig.status == "pending":
        return "CANDIDATE"
    if sig.status in ("rejected", "cancelled"):
        return sig.status.upper()
    if sig.outcome in ("win", "loss", "be"):
        return "CLOSED"
    if sig.status == "executed" or has_open_position:
        return "EXECUTED"
    if sig.status == "approved":
        return "ACTIVE" if age_h < SIGNAL_FRESH_HOURS else "EXPIRED"
    return sig.status.upper()


def _sig_ts(sig: Signal) -> datetime:
    return sig.created_at if sig.created_at.tzinfo else sig.created_at.replace(tzinfo=timezone.utc)


def radar_rows(db: Session, symbols: list[str], user_id: int | None = None) -> list[dict]:
    """Market Truth (zone from bias), Brain Truth (latest decision + age +
    lifecycle) and Execution Truth (your open position) — separate columns,
    never merged. The radar plans; it never shoots."""
    biases = {b.symbol: b for b in db.query(MarketBias).filter(MarketBias.symbol.in_(symbols)).all()}
    latest = latest_signals_by_symbol(db, symbols)
    open_symbols: set[str] = set()
    if user_id:
        open_symbols = {
            t.symbol for t in db.query(Trade).filter_by(user_id=user_id, status="open").all()
        }
    from app.services.scanner import bias_freshness
    from app.services.scanner import build_snapshot as scanner_build_snapshot

    rows = []
    for sym in symbols:
        # FRESHNESS LAW: a stale bias renders as STALE, never as a zone.
        b_raw = biases.get(sym)
        b, stale_h = bias_freshness(b_raw, sym)
        sig = latest.get(sym)
        zone = "STALE" if stale_h else "WAIT"
        if b and b.trend != "neutral":
            zone = "BUY ZONE" if b.trend == "bullish" else "SELL ZONE"
        lifecycle = signal_lifecycle(sig, sym in open_symbols)
        # Honest contradiction flag: fresh approved decision against a
        # non-matching FRESH market zone is exposed, never reconciled away.
        # (Stale bias = market truth UNKNOWN — no agreement claim either way.)
        conflict = bool(
            b and sig and lifecycle == "ACTIVE"
            and ((sig.direction == "BUY" and zone != "BUY ZONE")
                 or (sig.direction == "SELL" and zone != "SELL ZONE"))
        )
        # v3.10: the brain's BIAS and the platform's own candle-derived
        # market state are two different streams. A stale bias must stay
        # STALE (Freshness Law) — but the row must not look dead when the
        # candles are live and the Autonomous Bot is finding setups on
        # them. Both are shown, each labelled with its own source.
        snap = scanner_build_snapshot(db, sym, "15m")
        # v5.22 — RETIRED is a human fact (engineering.RETIRED_SYMBOLS),
        # carried on the row so the Radar can say it instead of STALE Nd
        # forever. Never inferred from the silence itself.
        from app.services.engineering import is_retired
        from app.services.market_facts import bias_fact, zone_view
        from app.services.structure import canonical

        # v5.25 — the ONE bias fact (same gate, same timestamp column)
        # and the structure-aware zone (item 13, option A): MIXED or
        # UNKNOWN structure never renders a directional zone. `zone`
        # keeps its bias-only value for the conflict flag (append-only).
        bf = bias_fact(db, sym)
        zv = zone_view(bf, snap.get("structure"))

        rows.append({
            "symbol": sym, "bias": b, "bias_raw": b_raw, "stale_h": stale_h,
            "bias_fact": bf, "zone_view": zv,
            "structure": canonical(snap.get("structure")),
            "retired": is_retired(sym),
            "signal": sig,
            # v5.255 — whose alert the brain decided: TradingView's, the session caller's, or EA18's
            "signal_sender": (_sender_tag(sig.system, sig.signal_id, sig.raw_payload) if sig else ""),
            "market": {"structure": snap.get("structure"),
                       "fresh": bool(snap.get("candle_fresh")),
                       "age_min": snap.get("candle_age_min"),
                       "count": snap.get("candle_count") or 0,
                       # v5.25.3 — NO_DATA (no candles stored) and STALE
                       # (candles stored, feed behind or broker break) are
                       # two facts; "NO DATA" wore both on the Radar.
                       "state": ("LIVE" if snap.get("candle_fresh") else
                                 "STALE" if (snap.get("candle_count") or 0) else "NO_DATA"),
                       "vwap_dist_atr": snap.get("vwap_dist_atr")},
            "regime": regime_of(b) if not stale_h else "STALE",
            # v3.11: prefer the market engine's trend_strength — it is
            # recomputed at push time, so it shares the row's as_of. A
            # legacy confidence that was NOT re-sent must not sit beside a
            # fresh trend pretending to be current.
            "score": (round(b.trend_strength) if b and b.trend_strength is not None
                      else round(b.confidence) if b and b.confidence else None),
            "score_src": ("trend_strength" if b and b.trend_strength is not None
                          else "confidence" if b and b.confidence else None),
            "source": (b.source or "") if b else "",
            "council": ({"decision": b.council_decision, "as_of": b.council_as_of}
                        if b and b.council_decision else None),
            "zone": zone,
            "lifecycle": lifecycle,
            "conflict": conflict,
            "position": "OPEN" if sym in open_symbols else "",
            # v4.65 RADAR HYGIENE — a feed with NO DATA, or a bias 11+
            # days stale, is a GRAVEYARD row: still shown (never hidden),
            # but in its own strip so the living radar isn't buried.
            # v5.25.3 — a STALE feed is not a dead one: the graveyard is
            # for no candles at all or an 11d+ silent bias. GOLD, SILVER,
            # US30, US100 sat in it during their daily broker break.
            "dead": bool((stale_h or 0) >= 264
                         or not (snap.get("candle_count") or 0)),
        })
    # v4.65 — the Adaptive Decision chip (SHADOW), one bulk pass: the
    # symbol × current-session cell from the platform lane population.
    # Explains, gates nothing; UNKNOWN stays UNKNOWN with its n.
    try:
        from app.models.trading import LaneObservation
        from app.services.adaptive_profile import profile_verdict

        # v4.75 PERF — same column-row trim as symbol_card: the radar
        # scans every non-WAIT observation for every symbol per render.
        obs = (db.query(LaneObservation.symbol, LaneObservation.decision,
                        LaneObservation.bias, LaneObservation.session,
                        LaneObservation.entry_dist_atr, LaneObservation.news,
                        LaneObservation.outcome, LaneObservation.outcome_r)
               .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES), LaneObservation.symbol.in_(symbols),
                       LaneObservation.decision != "WAIT").all())
        by_sym: dict[str, list] = {}
        for o in obs:
            by_sym.setdefault(o.symbol, []).append(o)
        ses = current_session()
        for r in rows:
            ctx = {"side": "UNKNOWN", "aligned": "UNKNOWN",
                   "session": ses, "dist": "UNKNOWN", "news": "UNKNOWN"}
            # v4.70 — the radar shows the CELL, never an entry verdict.
            # ALLOW/CAUTION/BLOCK answer "should I take THIS setup", and
            # the radar has no setup context: it was rendering ALLOW for
            # a symbol that already held an open position — the same
            # contradiction v4.67 removed from /chart. The cell is a
            # measurement and is honest on its own.
            r["adaptive"] = {"verdict": profile_verdict(
                by_sym.get(r["symbol"], []), ctx)}
    except Exception:                            # noqa: BLE001
        for r in rows:
            r.setdefault("adaptive", {"verdict": {"cell": "UNKNOWN", "n": 0}})
    rows.sort(key=lambda r: (not r["dead"], r["market"]["fresh"],
                             r["score"] or 0), reverse=True)
    return rows


BANNER_CURRENCY = "USD"


def next_high_impact(db: Session) -> EconomicEvent | None:
    """v5.156 — the page-level banner is USD's: on 2026-10-14 20:56Z /macro
    read "Elevated news risk: Unemployment Rate at 00:30 UTC" for the
    AUSTRALIAN print (affects AUDUSD only) above a USD scorecard. Every
    tracked asset's own calendar risk is read per symbol by
    `news_state` (affected_symbols); this banner names the next
    high-impact release in the page's currency, nothing else."""
    return (
        db.query(EconomicEvent)
        .filter(EconomicEvent.event_time >= utcnow(), EconomicEvent.impact == "high",
                EconomicEvent.currency == BANNER_CURRENCY)
        .order_by(EconomicEvent.event_time).first()
    )


def news_risk(db: Session) -> tuple[str, EconomicEvent | None]:
    """FRESHNESS LAW: a missing calendar is UNKNOWN risk, never LOW.
    An empty feed proves nothing about the world.

    v4.72: neither does a DEAD one. The empty-table guard alone let a
    feed that stopped posting read LOW forever off its leftover rows —
    on a big news day, with the calendar showing nothing, every page
    said LOW. A calendar whose newest event_time is older than
    NEWS_FEED_MAX_AGE_H with nothing upcoming is a dead feed: UNKNOWN,
    never "no high-impact news scheduled"."""
    newest = db.query(func.max(EconomicEvent.event_time)).scalar()
    if newest is None:
        return "UNKNOWN", None
    newest = newest if newest.tzinfo else newest.replace(tzinfo=timezone.utc)
    if (utcnow() - newest).total_seconds() > NEWS_FEED_MAX_AGE_H * 3600:
        return "UNKNOWN", None
    ev = next_high_impact(db)
    if ev:
        ts = ev.event_time if ev.event_time.tzinfo else ev.event_time.replace(tzinfo=timezone.utc)
        minutes = (ts - utcnow()).total_seconds() / 60
        if minutes <= 60:
            return "HIGH", ev
        if minutes <= 240:
            return "ELEVATED", ev
    return "LOW", ev


# --- Market Radar ----------------------------------------------------------


@router.get("/radar")
def radar(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # 5.246 (Shyam, 2 Dec: "this page do not have all assets") — the Radar listed only the symbols the
    # brain had pushed a bias for. A symbol the platform holds candles for is a tracked market too: it
    # gets a row that says "no brain bias" and still shows the platform's own live structure. Nothing is
    # inferred for it: no zone, no score.
    from app.services.desk import tracked_symbols

    biased = [b.symbol for b in db.query(MarketBias).all()]
    symbols = sorted(set(biased) | set(tracked_symbols(db))) or ["GOLD", "SILVER", "US100", "EURUSD"]
    tradeable = [s for s in symbols if s not in MACRO_SYMBOLS]
    return _page(request, "radar", user, "radar", rows=radar_rows(db, tradeable, user.id),
                 session=current_session(), risk_level=news_risk(db)[0])


# --- Asset Radar (v5.289, early-move-v1) ------------------------------------
# Read-only. The radar is a snapshot the sweeper computes; neither route computes on the request path once a
# snapshot exists, and neither writes or sends.


@router.get("/early-move")
def early_move_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.services import early_move

    return _page(request, "early_move", user, "early_move", radar=early_move.view(db), em=early_move)


@router.get("/early-move.json")
def early_move_strip(db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.services import early_move

    return early_move.strip(db)


# --- Watchlist -------------------------------------------------------------


@router.get("/watchlist")
def watchlist(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    enabled = [s.symbol for s in db.query(SymbolSetting).filter_by(user_id=user.id, enabled=True).all()]
    return _page(request, "watchlist", user, "watchlist", rows=radar_rows(db, enabled, user.id),
                 session=current_session())


# --- Asset analysis --------------------------------------------------------


@router.get("/asset/{symbol}")
def asset(symbol: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.services.scanner import bias_freshness

    symbol = symbol.upper()
    bias_raw = db.query(MarketBias).filter_by(symbol=symbol).first()
    signals = (
        db.query(Signal).filter_by(symbol=symbol)
        .order_by(Signal.created_at.desc()).limit(12).all()
    )
    if bias_raw is None and not signals:
        raise HTTPException(404, "No data for this symbol yet")
    # FRESHNESS LAW: a stale bias is INVALID — the header must say STALE,
    # never show a 16-day-old trend/score as if it were current.
    bias, bias_stale_h = bias_freshness(bias_raw, symbol)
    latest = signals[0] if signals else None
    decided = [s for s in signals if s.outcome in ("win", "loss")]
    wins = sum(1 for s in decided if s.outcome == "win")
    open_trades = db.query(Trade).filter_by(user_id=user.id, symbol=symbol, status="open").all()
    news = (
        db.query(EconomicEvent).filter(EconomicEvent.event_time >= utcnow())
        .order_by(EconomicEvent.event_time).limit(10).all()
    )
    news = [e for e in news if symbol in (e.affected_symbols or [])][:4]
    # Macro context passes the same freshness gate — stale DXY is not BEARISH.
    macro, macro_stale = {}, {}
    for b in db.query(MarketBias).filter(MarketBias.symbol.in_(MACRO_SYMBOLS)).all():
        fresh_b, st = bias_freshness(b, b.symbol)
        macro[b.symbol] = fresh_b
        if st:
            macro_stale[b.symbol] = st
    # Two lanes, one Pine signal: BSv18 (analysis arm) + BSv7 (mechanical
    # arm) are intentionally paired posts. v3.12: use the CANONICAL grouping
    # (pine_signal_id, else the deterministic symbol+direction+entry window
    # join) — pair_signals only joined on pine_signal_id, so legacy rows
    # predating that field split into two while the table header promised
    # one row. Same dedup as /trading, /funnel and /grades.
    from app.services.fingerprint import fingerprint
    from app.services.opportunity import group_signals

    pairs = [{"pine_id": o["pine_id"], "id_kind": o["id_kind"], "rep": o["canonical"],
              "v18": o["lanes"].get("v18"), "v7": o["lanes"].get("v7"),
              "other": [s for k, s in o["lanes"].items() if k not in ("v18", "v7")],
              "disagreement": o["disagreement"], "members": o["members"]}
             for o in group_signals(signals)]

    return _page(request, "asset", user, "radar", symbol=symbol, bias=bias,
                 bias_raw=bias_raw, bias_stale_h=bias_stale_h,
                 regime=regime_of(bias) if not bias_stale_h else "STALE",
                 signals=signals, pairs=pairs, fp=fingerprint,
                 latest=latest, open_trades=open_trades, news=news,
                 macro=macro, macro_stale=macro_stale, session=current_session(),
                 win_rate=round(wins / len(decided) * 100) if decided else None, decided=len(decided))


# --- Macro & News ----------------------------------------------------------


@router.get("/macro")
def macro(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # v4.72: this was the last page reading MarketBias RAW. A 4-day-old
    # SILVER row rendered "NEUTRAL 41%" as if current — the exact trap
    # bias_freshness exists for. Every row now carries its verdict, and
    # the alignment number pools FRESH rows only (a stale opinion must
    # not vote).
    from app.services.scanner import bias_freshness

    from app.services.engineering import is_retired
    from app.services.market_facts import bias_authority, bias_meaning
    from app.services.market_time import aware as _aw
    from app.models.user import utcnow as _now

    all_bias = []
    for b in db.query(MarketBias).all():
        fresh, stale_h = bias_freshness(b, b.symbol)
        all_bias.append({"symbol": b.symbol, "trend": b.trend,
                         "confidence": b.confidence, "stale_h": stale_h,
                         # v5.22 — a retired row is named, not counted stale
                         "retired": is_retired(b.symbol),
                         # v5.150 — who said it and what the number is (source →
                         # timestamp → freshness → authority → meaning)
                         "source": b.source or "", "authority": bias_authority(b.source),
                         "meaning": bias_meaning(b.source),
                         "age_h": (round((_now() - _aw(b.updated_at)).total_seconds() / 3600, 1)
                                   if b.updated_at else None)})
    macro_rows = [b for b in all_bias if b["symbol"] in MACRO_SYMBOLS]
    asset_rows = [b for b in all_bias if b["symbol"] not in MACRO_SYMBOLS]
    directional = [b for b in all_bias if b["trend"] != "neutral" and not b["stale_h"]]
    stale_count = sum(1 for b in all_bias if b["stale_h"] and not b["retired"])
    alignment = round(sum(b["confidence"] for b in directional) / len(directional)) if directional else 0
    events = (
        db.query(EconomicEvent).filter(EconomicEvent.event_time >= utcnow() - timedelta(hours=6))
        .order_by(EconomicEvent.event_time).limit(20).all()
    )
    now = utcnow()
    event_rows = []
    for e in events:
        ts = e.event_time if e.event_time.tzinfo else e.event_time.replace(tzinfo=timezone.utc)
        minutes = int((ts - now).total_seconds() // 60)
        event_rows.append({"e": e, "minutes": minutes if minutes > 0 else None})
    risk, next_ev = news_risk(db)
    # v5.130 — an empty calendar must say WHY it is empty: the newest stored
    # event and the last receipt on /webhooks/brain/news separate "the
    # week's feed has run out" (Friday night; the brain re-posts
    # ForexFactory's this-week file) from "the brain's push timer is dead".
    from app.models.platform import WebhookLog

    newest = db.query(EconomicEvent).order_by(EconomicEvent.event_time.desc()).first()
    last_push = (db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/news")
                 .order_by(WebhookLog.id.desc()).first())

    def _age_h(ts):
        if ts is None:
            return None
        ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return round((now - ts).total_seconds() / 3600, 1)

    cal = {"newest_event_at": newest.event_time if newest else None,
           "newest_event_age_h": _age_h(newest.event_time) if newest else None,
           "last_push_at": last_push.created_at if last_push else None,
           "last_push_age_h": _age_h(last_push.created_at) if last_push else None,
           "last_push_status": last_push.status_code if last_push else None}
    cal["word"] = ("NEVER HEARD" if last_push is None else
                   "PUSHER SILENT" if (cal["last_push_age_h"] or 0) > 3 else
                   "WEEKLY FEED SPENT" if not event_rows and newest is not None else
                   "HEARD")
    # v5.48 — the macro scorecard moved here, onto Macro & News, where a
    # reader already comes for exactly this question. /desk/macro redirects.
    # Reads are display-only; `record` writes at most one call per horizon
    # and `score_due` only fills outcomes whose window has already closed.
    from app.services import macro_scorecard as ms

    b = ms.board(db)
    try:
        ms.score_due(db)
        ms.record(db)
    except Exception:
        # A page must render even if the recorder cannot write. The board
        # above is the display; the prediction is evidence-keeping, and a
        # failure to keep evidence must never blank the page that shows it.
        db.rollback()
    # v5.136 — MACRO ENGINE V1, from the shared snapshot; its own calls are
    # recorded once per horizon per asset and scored after it, exactly like
    # the scorecard's USD call. A write failure never blanks the page.
    from app.services import macro_engine as me
    from app.services.macro_engine_snapshot import engine_context

    engine = engine_context(db)
    try:
        me.score_due(db)
        if engine.get("snap_ready"):
            me.record_calls(db, engine)
    except Exception:
        db.rollback()
    # v5.275 — OUR NUMBER BEFORE THE RELEASE (Shyam's word, 10 Dec 2026). The page only READS: the calls are
    # written by the sweeper's pass. A fault here is said in the section's place and never blanks the page.
    try:
        from app.services import macro_nowcast_live as nowcast_live

        nowcast = nowcast_live.panel(db)
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        nowcast = {"fault": f"our-number section unavailable ({type(exc).__name__})", "rows": []}
    return _page(request, "macro", user, "macro", macro_rows=macro_rows, asset_rows=asset_rows,
                 alignment=alignment, stale_count=stale_count,
                 events=event_rows, risk=risk, next_ev=next_ev, cal=cal,
                 b=b, call=ms.predict(b), accuracy=ms.accuracy(db), engine=engine, nowcast=nowcast)


# --- AI Council ------------------------------------------------------------


@router.get("/council")
def council(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    signals = (
        db.query(Signal).filter(Signal.council_votes.isnot(None))
        .order_by(Signal.created_at.desc()).limit(30).all()
    )
    # Per-member approval aggregate when the brain sends member breakdowns.
    member_stats: dict[str, dict] = defaultdict(lambda: {"votes": 0, "approve": 0})
    for s in signals:
        for name, vote in (s.council_votes.get("members") or {}).items():
            member_stats[name]["votes"] += 1
            if str(vote).lower() in ("approve", "buy", "sell", "yes", "true"):
                member_stats[name]["approve"] += 1
    from app.models.platform import SystemSetting

    ai_settings = {
        row.key: row.value
        for row in db.query(SystemSetting).filter(SystemSetting.key.like("ai_%")).all()
    }
    approved = sum(1 for s in signals if s.status in ("approved", "executed"))
    return _page(request, "council", user, "council", signals=signals,
                 member_stats=dict(member_stats), ai_settings=ai_settings,
                 approved=approved, total=len(signals))


# --- Signal Performance Lab ------------------------------------------------


@router.get("/signal-analytics")
def signal_analytics(
    request: Request,
    symbol: str = "",
    grade: str = "",
    direction: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    q = db.query(Signal).filter(Signal.outcome.in_(["win", "loss", "be"]))
    if symbol:
        q = q.filter(Signal.symbol == symbol.upper())
    if grade:
        q = q.filter(Signal.grade == grade)
    if direction:
        q = q.filter(Signal.direction == direction.upper())
    decided = q.all()

    def bucket(key_fn):
        groups: dict[str, dict] = defaultdict(lambda: {"total": 0, "wins": 0, "rr": []})
        for s in decided:
            g = groups[key_fn(s) or "—"]
            g["total"] += 1
            if s.outcome == "win":
                g["wins"] += 1
            if s.rr:
                g["rr"].append(s.rr)
        return {
            k: {"total": v["total"], "wins": v["wins"],
                "wr": round(v["wins"] / v["total"] * 100) if v["total"] else 0,
                "avg_rr": round(sum(v["rr"]) / len(v["rr"]), 2) if v["rr"] else None}
            for k, v in sorted(groups.items(), key=lambda kv: kv[1]["total"], reverse=True)
        }

    wins = sum(1 for s in decided if s.outcome == "win")
    all_symbols = [r[0] for r in db.query(Signal.symbol).distinct().all()]
    all_grades = [r[0] for r in db.query(Signal.grade).filter(Signal.grade != "").distinct().all()]
    return _page(request, "signal_analytics", user, "signal_analytics",
                 total=len(decided), wins=wins,
                 wr=round(wins / len(decided) * 100) if decided else 0,
                 by_grade=bucket(lambda s: s.grade), by_symbol=bucket(lambda s: s.symbol),
                 by_direction=bucket(lambda s: s.direction), by_system=bucket(lambda s: s.system),
                 symbol=symbol.upper(), grade=grade, direction=direction.upper(),
                 all_symbols=all_symbols, all_grades=all_grades)


# --- Trading Calendar ------------------------------------------------------


@router.get("/calendar")
def trading_calendar(
    request: Request,
    month: str = "",
    day: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    now = utcnow()
    try:
        year, mon = (int(x) for x in month.split("-")) if month else (now.year, now.month)
    except ValueError:
        year, mon = now.year, now.month
    start = datetime(year, mon, 1, tzinfo=timezone.utc)
    days_in_month = monthrange(year, mon)[1]
    end = start + timedelta(days=days_in_month)
    trades = (
        db.query(Trade)
        .filter(Trade.user_id == user.id, Trade.status == "closed",
                Trade.close_time >= start, Trade.close_time < end)
        .all()
    )
    daily: dict[int, dict] = defaultdict(lambda: {"pnl": 0.0, "count": 0})
    for t in trades:
        ct = t.close_time if t.close_time.tzinfo else t.close_time.replace(tzinfo=timezone.utc)
        daily[ct.day]["pnl"] += t.net_profit
        daily[ct.day]["count"] += 1
    weeks: list[list[dict | None]] = []
    week: list[dict | None] = [None] * start.weekday()
    for d in range(1, days_in_month + 1):
        week.append({"day": d, **daily.get(d, {"pnl": 0.0, "count": 0})})
        if len(week) == 7:
            weeks.append(week)
            week = []
    if week:
        weeks.append(week + [None] * (7 - len(week)))

    day_trades = []
    if day:
        try:
            day_n = int(day)
            day_trades = [t for t in trades
                          if (t.close_time if t.close_time.tzinfo else t.close_time.replace(tzinfo=timezone.utc)).day == day_n]
        except ValueError:
            pass
    prev_m = (start - timedelta(days=1)).strftime("%Y-%m")
    next_m = end.strftime("%Y-%m")
    return _page(request, "calendar", user, "calendar", weeks=weeks, year=year, mon=mon,
                 month_label=start.strftime("%B %Y"), prev_m=prev_m, next_m=next_m,
                 month_pnl=round(sum(v["pnl"] for v in daily.values()), 2),
                 day=day, day_trades=day_trades)


# --- Decision Lab ----------------------------------------------------------


@router.get("/decision-lab")
def decision_lab(
    request: Request,
    system: str = "",
    status: str = "",
    symbol: str = "",
    session: str = "",
    page: int = 1,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    q = db.query(DecisionEvent)
    if system:
        q = q.filter(DecisionEvent.system == system)
    if status:
        q = q.filter(DecisionEvent.status == status)
    if symbol:
        q = q.filter(DecisionEvent.symbol == symbol.upper())
    if session:
        q = q.filter(DecisionEvent.session == session)
    total = q.count()
    rows = q.order_by(DecisionEvent.created_at.desc()).offset((page - 1) * 50).limit(50).all()

    status_counts = dict(
        db.query(DecisionEvent.status, func.count()).group_by(DecisionEvent.status).all()
    )
    negative = ("rejected", "blocked", "filtered", "skipped", "paused")
    reason_counts = defaultdict(int)
    for (reason,) in (db.query(DecisionEvent.reason)
                      .filter(DecisionEvent.status.in_(negative), DecisionEvent.reason != "")
                      .order_by(DecisionEvent.id.desc()).limit(500).all()):
        reason_counts[reason[:80]] += 1
    top_reasons = sorted(reason_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]

    all_symbols = [r[0] for r in db.query(DecisionEvent.symbol).distinct().all()]
    all_sessions = [r[0] for r in db.query(DecisionEvent.session)
                    .filter(DecisionEvent.session != "").distinct().all()]
    return _page(request, "decision_lab", user, "decision_lab", rows=rows, total=total,
                 page=page, pages=max(1, -(-total // 50)), status_counts=status_counts,
                 top_reasons=top_reasons, system=system, status=status, symbol=symbol.upper(),
                 session_f=session, all_symbols=all_symbols, all_sessions=all_sessions)


# --- Research artifacts (scorecards / backtests from the brain) -------------


MIN_LEADERBOARD_TRADES = 100  # Evidence Law at backtest scale: ~100 to judge


def _strategy_leaderboard(db: Session, user_id: int) -> list[dict]:
    """Latest run per strategy/name, ranked by ROBUSTNESS — OOS profit
    factor, drawdown, overfit verdict, Monte Carlo tail — NEVER raw return.
    Insufficient evidence is flagged, not hidden."""
    from app.models.trading import BacktestRun

    runs = (db.query(BacktestRun).filter_by(user_id=user_id)
            .order_by(BacktestRun.id.desc()).limit(300).all())
    latest: dict = {}
    for run in runs:  # newest first -> first seen per key IS the latest
        latest.setdefault(run.strategy_id or f"name:{run.name}", run)
    rows = []
    for run in latest.values():
        res, wf, mc = run.result or {}, run.walkforward or {}, run.montecarlo or {}
        segs = {s.get("label"): s for s in wf.get("segments", [])}
        oos = segs.get("OUT-OF-SAMPLE", {})
        oos_pf, oos_wr = oos.get("profit_factor"), oos.get("win_rate")
        trades = res.get("trades") or 0
        overfit = bool(wf.get("overfit_warning"))
        low_sample = trades < MIN_LEADERBOARD_TRADES
        if oos_pf is None or (isinstance(oos_pf, float) and oos_pf != oos_pf):
            verdict, color, why = "NO OOS", "red", "no out-of-sample result"
        elif overfit:
            verdict, color, why = "OVERFIT?", "red", "train vs OOS divergence"
        elif oos_pf < 1.0:
            verdict, color, why = "NO EDGE", "red", f"OOS PF {oos_pf} < 1.0"
        elif low_sample:
            verdict, color, why = "LOW SAMPLE", "yellow", \
                f"{trades} trades < {MIN_LEADERBOARD_TRADES} — luck not judged out"
        elif oos_pf >= 1.1:
            verdict, color, why = "ROBUST", "green", "OOS PF ≥ 1.1 on sufficient sample"
        else:
            verdict, color, why = "MARGINAL", "yellow", "OOS PF between 1.0 and 1.1"
        rows.append({
            "run": run, "name": run.name, "symbol": run.symbol, "tf": run.tf,
            "oos_pf": oos_pf, "oos_wr": oos_wr, "trades": trades,
            "max_dd": res.get("max_dd_pct"), "expectancy": res.get("avg_r"),
            "mc_p5": mc.get("p5_return_pct"), "overfit": overfit,
            "verdict": verdict, "color": color, "why": why,
        })
    order = {"green": 0, "yellow": 1, "red": 2}
    rows.sort(key=lambda r: (order[r["color"]],
                             -(r["oos_pf"] if isinstance(r["oos_pf"], (int, float)) else -999)))
    return rows


@router.get("/research")
def research(request: Request, kind: str = "", db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    q = db.query(BrainArtifact)
    if kind:
        q = q.filter_by(kind=kind)
    artifacts = q.order_by(BrainArtifact.created_at.desc()).limit(50).all()
    kinds = [r[0] for r in db.query(BrainArtifact.kind).distinct().all()]
    leaderboard = _strategy_leaderboard(db, user.id)
    return _page(request, "research", user, "research", artifacts=artifacts, kinds=kinds,
                 kind=kind, leaderboard=leaderboard)


@router.get("/research/{artifact_id}")
def research_detail(artifact_id: int, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    import json

    artifact = db.get(BrainArtifact, artifact_id)
    if artifact is None:
        raise HTTPException(404)
    return _page(request, "research_detail", user, "research", a=artifact,
                 pretty=json.dumps(artifact.payload, indent=2))


# --- Candle data (real ingested market data only) ---------------------------


@router.get("/asset/{symbol}/candles.json")
def asset_candles(symbol: str, tf: str = "15m", limit: int = 120,
                  db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = (
        db.query(Candle).filter_by(symbol=symbol.upper(), tf=tf)
        .order_by(Candle.ts.desc()).limit(min(limit, 500)).all()
    )
    rows.reverse()
    return {
        "symbol": symbol.upper(), "tf": tf,
        "candles": [
            {"t": int((c.ts if c.ts.tzinfo else c.ts.replace(tzinfo=timezone.utc)).timestamp() * 1000),
             "o": c.open, "h": c.high, "l": c.low, "c": c.close, "v": c.volume}
            for c in rows
        ],
    }


# --- Onboarding ------------------------------------------------------------


@router.get("/welcome")
def welcome(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    accounts = db.query(MT5Account).filter_by(user_id=user.id).count()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    bot = db.query(BotSettings).filter_by(user_id=user.id).first()
    limits = db.query(RiskLimits).filter_by(user_id=user.id).first()
    online = db.query(MT5Account).filter_by(user_id=user.id).all()
    steps = [
        {"n": 1, "title": "Connect MT5", "done": accounts > 0, "href": "/mt5",
         "desc": "Register your account (investor password) and run the reporter agent on your VPS."},
        {"n": 2, "title": "Choose markets", "done": True, "href": "/symbols",
         "desc": "Enable the symbols the bot may trade — GOLD, SILVER, US100 are on by default."},
        {"n": 3, "title": "Set your risk", "done": limits is not None, "href": "/risk",
         "desc": "Daily loss limit, max lots, emergency-stop flag (a platform record). Risk is never widened silently."},
        {"n": 4, "title": "Connect Telegram", "done": bool(tg and tg.verified), "href": "/telegram",
         "desc": "Real-time entries, exits, TP/SL and system alerts to your phone."},
        {"n": 5, "title": "Run demo", "done": any(a.is_online for a in online), "href": "/vps",
         "desc": "Heartbeats arriving = account online. All accounts stay demo until the journal earns live."},
        {"n": 6, "title": "Go live", "done": bool(bot and bot.trading_mode == "live"), "href": "/bot",
         "desc": "Evidence Law: n≥20 minimum, judge nothing before ~100 trades."},
    ]
    return _page(request, "welcome", user, "welcome", steps=steps,
                 done=sum(1 for s in steps if s["done"]))
