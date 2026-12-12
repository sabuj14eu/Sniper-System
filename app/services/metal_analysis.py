"""🥇 METAL ANALYSIS — the NRTR Gold/Silver EA as a DATA WITNESS (v5.105,
rule `metal-analysis-v1`).

Shyam, 2026-09-30: "make one page to show the NRTR data, only metal, so I
can see it from the app and next we can analyse … this data only for
analysis, not another trade signal." This module is that page's read
model and nothing else.

WHAT IT IS. `NRTR_QML_MetalScalper.mq5` (the EA on a DEMO MT5 on the
Windows box) POSTs one snapshot of what its own panel shows — candles
with ages measured on ITS clock, the M15 context, the M5 regime and
structure with the EA's own reason words, the M1 trigger and forecast,
the banner verdict and gates, its plan rows, its account view and its
record — to `POST /webhooks/metal/telemetry`. The platform stores the
snapshot VERBATIM under its own receipt clock and this module reads the
newest one back as rows of (label, value) for the page. Every value is
the EA's OBSERVED state and is labelled so.

WHAT IT IS NOT — the hard boundary, enforced by tests over the import
graph and the source text, never promised here:
  · not a signal: nothing here creates, confirms or modifies a trade
    signal, a level, an entry, a stop or a target of the platform's own;
  · not a gate: no lane, planner, council, slot, structural panel,
    alignment, bias card or executor path imports this module, and this
    module imports none of them;
  · not a threshold: it holds no threshold of the platform's, moves none;
  · not cross-asset: a GOLD snapshot says nothing about SILVER or
    anything else, and no macro relationship is inferred from it.

FRESHNESS (Freshness Law). Age is measured on the PLATFORM's clock from
`received_at`; a snapshot older than 3 heartbeats (floor 180 s) is STALE.
The EA also says whether ITS candles were fresh (`fresh`, `data_reason`)
— when it says no, the page says STALE with the EA's reason even if the
snapshot itself is seconds old. No snapshot at all is UNKNOWN, and every
row then reads UNKNOWN: **a missing snapshot is never a neutral reading
and never a direction.**

TWO CLOCKS (a clock needs two witnesses). The EA sends `ts_server` (the
broker clock) and `ts_gmt` (the PC's GMT clock). The platform compares
`ts_gmt` to its own receipt time and shows the skew instead of inferring
anything from one stamp; bar stamps are shown as the raw server stamps
the EA sent, labelled "server", never converted. Candle ages arrive
already computed on the EA's clock (`*_age_sec`), so no cross-clock
subtraction happens here.

THE ACCOUNT IS WHAT THE EA SAYS IT IS (5.264). This page was written for a
DEMO witness and said "DEMO" in a fixed header. Counted on the box on 8 Dec
2026 14:33 UTC: the three NRTR EAs (the MT5_real terminal) had 332,126 kept
snapshots saying `account_mode: real`, the newest seconds old; the newest
`demo` snapshot was from 10 Oct 2026 (132 kept, none for metals) — under a
header that still read DEMO, with the truth in a small red note beneath it.
Shyam's decision of 8 Dec 2026: that terminal keeps running on real money
and is shown as LIVE. So the header, the label, the "observed from" words
and the witness sentence are all read from the newest snapshot's own
`account_mode` (`account_words`): real -> LIVE — REAL MONEY, demo -> DEMO,
not stated -> NOT STATED, no snapshot -> NOT KNOWN, never a guess. Nothing
else changed: the page is
still analysis only and still reaches no signal, lane, gate or executor.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.trading import MetalTelemetry
from app.services.market_time import aware

RULE = "metal-analysis-v1"
SOURCE = "NRTR_QML_MetalScalper"
LABEL = "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL"      # the DEMO wording, and the door's unchanged answer
OBSERVED = "OBSERVED FROM DEMO EA"


def account_words(account_mode: str | None, has_row: bool = True) -> dict:
    """5.264 — every word a page prints about the EA's account, from the EA's own `account_mode`.
    `real` is LIVE — REAL MONEY; `demo` is DEMO; a snapshot that does not say is NOT STATED; no snapshot at
    all is NOT KNOWN. One word never carries two facts: nothing here is inferred from a server name, a
    balance or the absence of a flag."""
    mode = (account_mode or "").strip().lower()
    if not has_row:
        mode, word, observed, on = "", "ACCOUNT NOT KNOWN", "OBSERVED FROM EA (ACCOUNT NOT KNOWN)", "an MT5 whose account is <b>NOT KNOWN</b> (no snapshot received)"
    elif mode == "real":
        word, observed, on = "LIVE — REAL MONEY", "OBSERVED FROM LIVE EA (REAL MONEY)", "a <b>LIVE, real-money</b> MT5"
    elif mode == "demo":
        word, observed, on = "DEMO", OBSERVED, "a <b>DEMO</b> MT5"
    else:
        mode, word, observed, on = "", "ACCOUNT MODE NOT STATED", "OBSERVED FROM EA (ACCOUNT MODE NOT STATED)", "an MT5 whose account mode the EA <b>did not state</b>"
    return {"mode": mode, "word": word, "live": mode == "real", "observed": observed, "on": on,
            "label": f"ANALYSIS ONLY — {word} — NOT A TRADE SIGNAL",
            "whose": {"real": "a LIVE (real-money) EA's", "demo": "a DEMO EA's"}.get(mode, "an EA's")}
SYMBOLS = ("GOLD", "SILVER")

FRESH, STALE, UNKNOWN = "FRESH", "STALE", "UNKNOWN"
STALE_FACTOR = 3          # heartbeats
STALE_FLOOR_SEC = 180
SKEW_WARN_SEC = 120
RETENTION_DAYS = 14       # heartbeats kept per symbol for later analysis; older rows pruned on ingest
MAX_PAYLOAD_BYTES = 64_000

_METAL_OF = {"GOLD": "GOLD", "SILVER": "SILVER", "XAU": "GOLD", "XAG": "SILVER"}


def canonical_metal(payload: dict) -> str:
    """GOLD | SILVER | '' — from the EA's own `metal` word first, else from
    the broker symbol (XAUUSD.m, #XAGUSD, GOLD…). Never a guess: anything
    else is '' and the door refuses it."""
    m = str(payload.get("metal") or "").upper()
    if m in ("GOLD", "SILVER"):
        return m
    s = str(payload.get("symbol") or "").upper()
    for key, val in _METAL_OF.items():
        if key in s:
            return val
    return ""


def store(db: Session, payload: dict, received_at: datetime) -> dict:
    """Store one snapshot VERBATIM and report what was stored (the receiver
    says what it kept — a push is not delivered until it does). Raises
    ValueError for a payload that is not analysis telemetry."""
    if not isinstance(payload, dict):
        raise ValueError("body must be a JSON object")
    if str(payload.get("kind") or "") != "telemetry":
        raise ValueError("kind must be 'telemetry' — this door stores analysis snapshots only")
    if str(payload.get("mode") or "") != "ANALYSIS_ONLY":
        raise ValueError("mode must be 'ANALYSIS_ONLY' — nothing else is accepted here")
    symbol = canonical_metal(payload)
    if not symbol:
        raise ValueError("symbol must be a metal (GOLD / XAUUSD or SILVER / XAGUSD)")
    return store_row(db, payload, received_at, symbol, RULE)


def check_envelope(payload: dict) -> None:
    """The part of the door every asset class shares: a JSON object that
    says it is ANALYSIS_ONLY telemetry, and nothing else."""
    if not isinstance(payload, dict):
        raise ValueError("body must be a JSON object")
    if str(payload.get("kind") or "") != "telemetry":
        raise ValueError("kind must be 'telemetry' — this door stores analysis snapshots only")
    if str(payload.get("mode") or "") != "ANALYSIS_ONLY":
        raise ValueError("mode must be 'ANALYSIS_ONLY' — nothing else is accepted here")


def store_row(db: Session, payload: dict, received_at: datetime, symbol: str, rule: str) -> dict:
    """Write one verbatim snapshot under `symbol` / `rule` (v5.107: shared
    by the metal and the crypto doors; the symbol namespaces never meet)
    and prune that symbol's rows past retention. Reports what it kept."""
    if len(json.dumps(payload)) > MAX_PAYLOAD_BYTES:
        raise ValueError("payload too large")
    received_at = aware(received_at)
    ts_gmt = _int(payload.get("ts_gmt"))
    row = MetalTelemetry(
        symbol=symbol, broker_symbol=str(payload.get("symbol") or "")[:32],
        source=str(payload.get("source") or SOURCE)[:64], ea_version=str(payload.get("ea_version") or "")[:16],
        account_mode=str(payload.get("account_mode") or "")[:8].lower(), mode="ANALYSIS_ONLY",
        received_at=received_at, ts_server=_int(payload.get("ts_server")), ts_gmt=ts_gmt,
        ea_fresh=(bool(payload["fresh"]) if isinstance(payload.get("fresh"), bool) else None),
        payload=payload, rule=rule,
    )
    db.add(row)
    db.flush()
    cutoff = received_at.timestamp() - RETENTION_DAYS * 86400
    pruned = (db.query(MetalTelemetry)
                .filter(MetalTelemetry.symbol == symbol,
                        MetalTelemetry.received_at < datetime.fromtimestamp(cutoff, tz=timezone.utc))
                .delete(synchronize_session=False))
    skew = (int(received_at.timestamp()) - ts_gmt) if ts_gmt is not None else None
    return {"stored": 1, "symbol": symbol, "received_at": received_at.isoformat(),
            "account_mode": row.account_mode, "skew_sec": skew, "pruned": int(pruned or 0),
            # `label` is what this door has answered since 5.105 and the sender is an EA whose source this side has
            # not read: its value stays (append-only). 5.264 adds the account's own word beside it.
            "mode": "ANALYSIS_ONLY", "label": LABEL, "account_word": account_words(row.account_mode)["word"],
            "rule": rule}


def latest_row(db: Session, symbol: str) -> MetalTelemetry | None:
    return (db.query(MetalTelemetry).filter(MetalTelemetry.symbol == symbol.upper())
              .order_by(MetalTelemetry.received_at.desc(), MetalTelemetry.id.desc()).first())


def count_rows(db: Session, symbol: str) -> int:
    return db.query(MetalTelemetry).filter(MetalTelemetry.symbol == symbol.upper()).count()


# ── the view ──────────────────────────────────────────────────────────
def _int(v):
    try:
        return int(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def _sec(d, key, unit=""):
    """A value for a row: UNKNOWN when the key is absent or null — never a
    default direction, never zero for 'absent'. An EXPLICITLY empty value
    (the EA said "" or []) is a fact — "none" — not silence."""
    if not isinstance(d, dict) or key not in d or d[key] is None:
        return UNKNOWN
    v = d[key]
    if v == "" or v == []:
        return "none"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    if isinstance(v, float):
        v = f"{v:.12g}"          # 12 significant digits: a BTC level keeps its cents (86624.07, not 86624.1)
    return f"{v}{unit}"


def _server_stamp(epoch) -> str:
    e = _int(epoch)
    if e is None:
        return UNKNOWN
    return datetime.fromtimestamp(e, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S") + " server"


def _age_word(sec) -> str:
    s = _int(sec)
    if s is None:
        return UNKNOWN
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m {s % 60}s"
    return f"{s // 3600}h {(s % 3600) // 60}m"


def _rows(pairs) -> list[dict]:
    return [{"k": k, "v": v} for k, v in pairs]


def _spike_dir(v) -> str:
    d = _int(v)
    if d is None:
        return UNKNOWN
    return "UP" if d > 0 else ("DOWN" if d < 0 else "none")


def _pct(v) -> str:
    try:
        return UNKNOWN if v is None else f"{round(float(v) * 100)}%"
    except (TypeError, ValueError):
        return UNKNOWN


def _exit_warning(p: dict) -> str:
    """The EA flashes EXIT WARNING when a position sits in the direction of
    a spike that has given half of itself back. The platform only repeats
    the EA's banner word: it is the EA's warning, never the platform's."""
    banner = str((p.get("observed") or {}).get("verdict") or "")
    if "EXIT WARNING" in banner:
        return "yes — " + banner
    if "spike_dir" not in p:
        return UNKNOWN
    return "no"


# ── the EA's own ASSET LAYER (metal 1.9+, crypto 1.3+, forex 1.0+): its clock,
#    the higher timeframes with their BOS / CHoCH, the witnesses it reads, its
#    vote per direction, its news guard on the MT5 calendar, its session /
#    week state, its smart exit and its portfolio view. Every row is the EA's
#    OWN word repeated (UNKNOWN on an older EA that did not send the key);
#    nothing here is read by anything but the page, and no number here is a
#    level, a limit or a rule of the platform's. ──────────────────────────
def _hhmm(minutes) -> str:
    m = _int(minutes)
    if m is None:
        return UNKNOWN
    m %= 1440
    return f"{m // 60:02d}:{m % 60:02d} server"


def _signed(v) -> str:
    n = _int(v)
    return UNKNOWN if n is None else f"{n:+d}"


def _witness_word(d) -> str:
    """One witness as the EA reports it. An empty symbol = the broker serves
    no such instrument; an empty direction = NO DATA. Both vote nothing on
    the EA, and the platform repeats that, never fills it."""
    if not isinstance(d, dict) or "dir" not in d:
        return UNKNOWN
    sym, kind, dirw = str(d.get("symbol") or ""), str(d.get("kind") or ""), str(d.get("dir") or "")
    if not sym:
        return "none - the broker serves no such symbol (votes nothing on the EA)"
    head = sym + (f" ({kind})" if kind else "")
    return f"{head} · M15 NRTR {dirw}" if dirw else f"{head} · NO DATA (votes nothing on the EA)"


def _tilt_word(v) -> str:
    t = _int(v)
    if t is None:
        return UNKNOWN
    return "BUY lean" if t > 0 else ("SELL lean" if t < 0 else "none")


def _event_rows(news) -> list:
    """The calendar events the EA carried (its own window, at most 12):
    currency + name → server stamp · importance · top tier · impact word."""
    evs = news.get("events") if isinstance(news, dict) else None
    if not isinstance(evs, list):
        return [("events (EA window)", UNKNOWN)]
    if not evs:
        return [("events (EA window)", "none in the EA's window")]
    rows = []
    for e in evs[:12]:
        if not isinstance(e, dict):
            continue
        imp = _int(e.get("importance"))
        impw = {3: "HIGH", 2: "MEDIUM", 1: "LOW", 0: "none"}.get(imp, UNKNOWN if imp is None else str(imp))
        top = " · TOP TIER" if e.get("top_tier") is True else ""
        impact = _int(e.get("impact"))
        impactw = {1: "positive", -1: "negative", 0: "n/a or not released"}.get(impact, UNKNOWN)
        rows.append((f"{_sec(e, 'ccy')} {_sec(e, 'name')}",
                     f"{_server_stamp(e.get('time_server'))} · {impw}{top} · impact {impactw}"))
    return rows or [("events (EA window)", "none readable")]


def _layer_sections(p: dict) -> list[dict]:
    htf, wit, vote, news = (p.get("htf") or {}), (p.get("witnesses") or {}), (p.get("macro") or {}), (p.get("news") or {})
    ses, sx, pf = (p.get("session") or {}), (p.get("smart_exit") or {}), (p.get("portfolio") or {})
    h4, h1 = ((htf.get("h4") or {}) if isinstance(htf, dict) else {}), ((htf.get("h1") or {}) if isinstance(htf, dict) else {})
    order = ("dxy", "lead", "bond", "oil", "gold")
    wkeys = ([k for k in order if k in wit] + [k for k in wit if k not in order]) if isinstance(wit, dict) else []
    wrows = [(("BTC lead" if k == "lead" else k.upper()), _witness_word(wit.get(k))) for k in wkeys] or [("witnesses", UNKNOWN)]
    ses_rows = [("session now (EA clock)", _sec(ses, "now"))]
    if isinstance(ses, dict) and "home" in ses:
        ses_rows += [("home session(s) of the pair", _sec(ses, "home")), ("home session open now", _sec(ses, "home_open")),
                     ("home-only (EA input)", _sec(ses, "home_gated"))]
    if isinstance(ses, dict) and "tilt" in ses:
        ses_rows += [("session tilt (EA)", _tilt_word(ses.get("tilt"))), ("tilt enforced (EA input)", _sec(ses, "tilt_gated"))]
    ses_rows += [("rollover window", _sec(ses, "rollover")), ("week edge (Friday close / week open)", _sec(ses, "week_edge")),
                 ("week word", _sec(ses, "week_text")), ("day of week (server)", _sec(ses, "dow")), ("EA clock text", _sec(ses, "clock"))]
    pf_rows = [("open across charts / max", f"{_sec(pf, 'positions')} / {_sec(pf, 'max')}")]
    if isinstance(pf, dict) and "exposure" in pf:
        pf_rows += [("same-currency exposure", _sec(pf, "exposure")), ("max per currency (EA input)", _sec(pf, "max_ccy_exposure"))]
    return [
        {"key": "clock", "title": "CLOCK (EA 1.9+ / 1.3+ / forex)",
         "note": "the EA's own session clock: sessions defined where they live, converted with the broker's live GMT offset + DST — shown, never used here",
         "rows": _rows([("clock mode", _sec(p, "clock")), ("broker offset vs GMT (EA)", _sec(p, "clock_offset_min", " min")),
                        ("US DST / EU DST (EA)", f"{_sec(p, 'ny_dst')} / {_sec(p, 'eu_dst')}"),
                        ("NY open / close", f"{_hhmm(p.get('ny_open_min'))} / {_hhmm(p.get('ny_close_min'))}"),
                        ("London open", _hhmm(p.get("london_open_min"))), ("Asia open", _hhmm(p.get("asia_open_min"))),
                        ("rollover", _hhmm(p.get("rollover_min")))])},
        {"key": "htf", "title": "H4 / H1 CONTEXT + STRUCTURE (BOS / CHoCH)",
         "note": "the EA's higher-timeframe read: EMA200 + NRTR context, confirmed structure and the latest break (BOS continues, CHoCH turns) — its words",
         "rows": _rows([("H4 loaded", _sec(h4, "ok")), ("H4 context", _sec(h4, "context")), ("H4 structure", _sec(h4, "structure")),
                        ("H4 last break", _sec(h4, "last_break")), ("H4 bars", _sec(h4, "bars")),
                        ("H1 loaded", _sec(h1, "ok")), ("H1 context", _sec(h1, "context")), ("H1 structure", _sec(h1, "structure")),
                        ("H1 last break", _sec(h1, "last_break")), ("H1 bars", _sec(h1, "bars")),
                        ("M5 last break", _sec(htf, "m5_last_break"))])},
        {"key": "witnesses", "title": "WITNESSES (EA reads)",
         "note": "M15 NRTR direction of each witness the EA resolved at its broker; NO DATA votes nothing — nothing is invented on either side",
         "rows": _rows(wrows)},
        {"key": "vote", "title": "MACRO VOTE (EA)",
         "note": "the EA's vote per direction from its witnesses, news read and H4 / H1; a vote against at the block level stops its own entries unless its own structure is A+ — the EA's rule, not the platform's",
         "rows": _rows([("BUY vote", _signed(vote.get("buy_vote"))), ("BUY voters", _sec(vote, "buy_voters")),
                        ("SELL vote", _signed(vote.get("sell_vote"))), ("SELL voters", _sec(vote, "sell_voters")),
                        ("vote enforced (EA input)", _sec(vote, "gate")), ("block level (EA input)", _sec(vote, "block_level"))])},
        {"key": "news", "title": "NEWS GUARD (MT5 calendar, EA)",
         "note": "CLEAR / GUARD / UNKNOWN / OFF / N-A as the EA says it; UNKNOWN = the calendar answered nothing = the EA does not trade blind",
         "rows": _rows([("state", _sec(news, "state")), ("EA news text", _sec(news, "text")), ("blocking now", _sec(news, "block")),
                        ("calendar unknown", _sec(news, "unknown")), ("events cached", _sec(news, "events_cached")),
                        ("calendar read at", _server_stamp(news.get("read_at_server")) if isinstance(news, dict) else UNKNOWN),
                        ("window before / after", f"{_sec(news, 'before_min')} / {_sec(news, 'after_min')} min")] + _event_rows(news))},
        {"key": "session", "title": "SESSION / WEEK (EA clock)",
         "note": "where the EA thinks the day and the week are; the tilt is the operator's hypothesis, recorded so it can be judged on n >= 100, never assumed",
         "rows": _rows(ses_rows)},
        {"key": "smart_exit", "title": "SMART EXIT (EA management)",
         "note": "the EA's own management rules: bank on a flip in profit, cut on a flip under water, bank on an M1 turn, lock the SL — its inputs and its last action",
         "rows": _rows([("on", _sec(sx, "on")), ("flip: bank at (R)", _sec(sx, "flip_profit_r")), ("flip: cut under water", _sec(sx, "flip_cut_loss")),
                        ("M1 turn: bank at (R)", _sec(sx, "m1_profit_r")), ("lock SL at (R) / to (R)", f"{_sec(sx, 'lock_at_r')} / {_sec(sx, 'lock_r')}"),
                        ("last action", _sec(sx, "last"))])},
        {"key": "portfolio", "title": "PORTFOLIO (EA, across its charts)",
         "note": "what the EA counts of its own magic across every chart it runs on",
         "rows": _rows(pf_rows)},
    ]


def quality(row: MetalTelemetry | None, now: datetime) -> dict:
    """FRESH | STALE | UNKNOWN on the platform's clock, then the EA's own
    word about its candles, then the clock skew between the two witnesses."""
    if row is None:
        return {"state": UNKNOWN, "age_sec": None, "age": UNKNOWN, "limit_sec": None,
                "reason": "no telemetry received — nothing is known; UNKNOWN is not neutral",
                "received_at": None, "ea_fresh": None, "ea_reason": "", "skew_sec": None, "notes": []}
    p = row.payload or {}
    age = int((aware(now) - aware(row.received_at)).total_seconds())
    hb = _int(p.get("heartbeat_sec")) or 60
    limit = max(STALE_FLOOR_SEC, STALE_FACTOR * hb)
    notes: list[str] = []
    state = FRESH if age <= limit else STALE
    reason = (f"last snapshot {_age_word(age)} ago (limit {limit}s = {STALE_FACTOR} heartbeats of {hb}s)"
              if state == FRESH else
              f"last snapshot {_age_word(age)} ago, past the {limit}s limit — the EA or its terminal has gone quiet")
    ea_reason = str(p.get("data_reason") or "")
    if row.ea_fresh is False:
        state = STALE
        reason = f"the EA reports its candles are not fresh: {ea_reason or 'no reason given'}"
    elif row.ea_fresh is None:
        notes.append("the EA did not say whether its candles were fresh (no `fresh` key)")
    skew = None
    if row.ts_gmt is not None:
        skew = int(aware(row.received_at).timestamp()) - int(row.ts_gmt)
        if abs(skew) > SKEW_WARN_SEC:
            notes.append(f"CLOCK SKEW {skew:+d}s between the EA's GMT clock and the platform's receipt clock — "
                         "two witnesses disagree; ages below are the EA's own and are not corrected here")
    else:
        notes.append("the EA sent no GMT clock — only one clock witness; no offset is inferred")
    if (row.account_mode or "") == "real":
        notes.append("REAL ACCOUNT IS REPORTING — real money, LIVE by the owner's decision of 8 Dec 2026; every "
                     "figure below is a real account's; nothing here becomes a signal either way")
    elif (row.account_mode or "") != "demo":
        notes.append("account mode not stated by the EA")
    return {"state": state, "age_sec": age, "age": _age_word(age), "limit_sec": limit, "reason": reason,
            "received_at": aware(row.received_at), "ea_fresh": row.ea_fresh, "ea_reason": ea_reason,
            "skew_sec": skew, "notes": notes}


def _plans(p: dict, observed: str = OBSERVED) -> list[dict]:
    out = []
    for pl in (p.get("plans") or [])[:12]:
        if not isinstance(pl, dict):
            continue
        out.append({
            "slot": _sec(pl, "slot"), "kind": _sec(pl, "kind"), "tf": _sec(pl, "tf"), "side": _sec(pl, "side"),
            "order": _sec(pl, "order"), "status": _sec(pl, "status"), "entry": _sec(pl, "entry"), "sl": _sec(pl, "sl"),
            "tp1": _sec(pl, "tp1"), "tp2": _sec(pl, "tp2"), "placed": _sec(pl, "placed"),
            "made_at": _server_stamp(pl.get("made_at_server")), "signal_id": _sec(pl, "signal_id"),
            "provenance": observed,
        })
    return out


def view(row: MetalTelemetry | None, symbol: str, now: datetime) -> dict:
    """The page's read model for one metal. Never raises on a malformed
    payload: a missing section is UNKNOWN in every row."""
    p = (row.payload if row is not None and isinstance(row.payload, dict) else {}) or {}
    q = quality(row, now)
    acct = account_words(row.account_mode if row is not None else None, has_row=row is not None)
    c, m15, m5, m1 = (p.get("candles") or {}), (p.get("m15") or {}), (p.get("m5") or {}), (p.get("m1") or {})
    ob, sr, rd, ny, acc, rec = ((p.get("observed") or {}), (p.get("scalp_row") or {}), (p.get("radar") or {}),
                                (p.get("ny") or {}), (p.get("account") or {}), (p.get("record") or {}))
    sections = [
        {"key": "m15", "title": "M15 CONTEXT", "note": "the EA's context read — shades its panel, feeds its forecast, never gates (its words)",
         "rows": _rows([("context", _sec(m15, "context")), ("NRTR direction", _sec(m15, "nrtr_dir")),
                        ("NRTR level", _sec(m15, "nrtr_level")), (f"EMA {_sec(m15, 'ema_slow_period')}", _sec(m15, "ema_slow")),
                        ("close", _sec(m15, "close")), ("closed bar", _server_stamp(m15.get("closed_server"))),
                        ("age (EA clock)", _age_word(c.get("m15_age_sec")))])},
        {"key": "m5", "title": "M5 REGIME / STRUCTURE", "note": "BULL / BEAR / CHOP-UNKNOWN with the EA's own reason words",
         "rows": _rows([("regime", _sec(m5, "regime")), ("structure", _sec(m5, "structure")),
                        ("structure state", _sec(m5, "structure_state")), ("lookback", _sec(m5, "lookback", " bars each side")),
                        ("NRTR direction", _sec(m5, "nrtr_dir")), ("NRTR level", _sec(m5, "nrtr_level")),
                        ("reasons", _sec(m5, "reasons")), ("resistance above", _sec(m5, "res_above")),
                        ("support below", _sec(m5, "sup_below")), ("close", _sec(m5, "close")),
                        ("closed bar", _server_stamp(m5.get("closed_server"))), ("age (EA clock)", _age_word(c.get("m5_age_sec")))])},
        {"key": "m1", "title": "M1 TRIGGER / FORECAST", "note": "the EA's trigger state and its next-bar arrow; a hit rate near 50% is a coin",
         "rows": _rows([("NRTR direction", _sec(m1, "nrtr_dir")), ("NRTR level", _sec(m1, "nrtr_level")),
                        ("trigger", _sec(m1, "trigger")), ("reasons", _sec(m1, "reasons")),
                        ("forecast next bar", _sec(m1, "forecast_next")), ("forecast score", _sec(m1, "forecast_score")),
                        ("forecast resolved / hits", f"{_sec(m1, 'forecast_resolved')} / {_sec(m1, 'forecast_hits')}"),
                        ("forecast evidence", _sec(m1, "forecast_evidence")), (f"EMA {_sec(m1, 'ema_fast_period')}", _sec(m1, "ema_fast")),
                        ("close", _sec(m1, "close")), ("closed bar", _server_stamp(m1.get("closed_server"))),
                        ("age (EA clock)", _age_word(c.get("m1_age_sec")))])},
        {"key": "candles", "title": "ATR / CANDLE STATE", "note": "closed candles only; ages measured by the EA on its own clock before they left the terminal",
         "rows": _rows([("candle state", _sec(c, "state")), ("EA says fresh", "yes" if q["ea_fresh"] is True else ("no" if q["ea_fresh"] is False else UNKNOWN)),
                        ("EA data reason", q["ea_reason"] or ("—" if q["ea_fresh"] else UNKNOWN)),
                        (f"ATR{_sec(c, 'atr_period')} M5", _sec(c, "atr5")), ("ATR M1", _sec(c, "atr1")), ("ATR M15", _sec(c, "atr15")),
                        ("bid / ask", f"{_sec(c, 'bid')} / {_sec(c, 'ask')}"), ("spread", _sec(c, "spread_pts", " pts")),
                        ("M1 closed", _server_stamp(c.get("m1_closed_server"))), ("M5 closed", _server_stamp(c.get("m5_closed_server"))),
                        ("M15 closed", _server_stamp(c.get("m15_closed_server")))])},
        {"key": "volatility", "title": "VOLATILITY REGIME / SPIKE GUARD (EA 1.7+)",
         "note": "the EA's own ATR(M5)-against-its-average class and its spike read; gates NEW entries on the EA only — UNKNOWN before EA 1.7",
         "rows": _rows([("regime (EA)", _sec(p, "vol_regime")), ("ATR5 / its 24h average", _sec(p, "vol_ratio", "x")),
                        ("spike direction", _spike_dir(p.get("spike_dir"))), ("spike size", _sec(p, "spike_atr", " ATR")),
                        ("spike vs a normal hour", _sec(p, "spike_x", "x")), ("spike given back", _pct(p.get("spike_retrace"))),
                        ("EA exit warning", _exit_warning(p))])},
        *_layer_sections(p),
        {"key": "observed", "title": "OBSERVED EA STATE", "note": _sec(ob, "label") if ob else "the EA's own banner and gates — not a SignalMesh recommendation",
         "rows": _rows([("EA banner", _sec(ob, "verdict")), ("EA near", _sec(ob, "near") if ob.get("near") else "nothing near"),
                        ("EA final state", _sec(ob, "final")), ("EA final reason", _sec(ob, "final_reason")),
                        ("EA gate words", _sec(ob, "gate") if ob.get("gate") else ("none" if ob else UNKNOWN)),
                        ("algo trading", _sec(ob, "algo_trading")), ("auto scalp / pending auto", f"{_sec(ob, 'auto_scalp')} / {_sec(ob, 'pending_auto')}"),
                        ("allow real (EA input)", _sec(ob, "allow_real")),
                        ("scalp row", f"{_sec(sr, 'side')} · entry {_sec(sr, 'entry')} · SL {_sec(sr, 'sl')} · TP {_sec(sr, 'tp')} · lot {_sec(sr, 'lot')} · {_sec(sr, 'state')}"),
                        ("radar up", f"{_sec(rd.get('up'), 'state')} · score {_sec(rd.get('up'), 'score')} · {_sec(rd.get('up'), 'pressure')} · level {_sec(rd.get('up'), 'level')}"),
                        ("radar down", f"{_sec(rd.get('down'), 'state')} · score {_sec(rd.get('down'), 'score')} · {_sec(rd.get('down'), 'pressure')} · level {_sec(rd.get('down'), 'level')}"),
                        ("NY trap high / low side", f"{_sec(ny, 'high_side')} / {_sec(ny, 'low_side')}")])},
        {"key": "status", "title": "EA / MT5 STATUS", "note": "what the EA sees of its own account — no identity, no credentials",
         "rows": _rows([("account mode", (row.account_mode or UNKNOWN).upper() if row else UNKNOWN),
                        ("EA version", (row.ea_version or UNKNOWN) if row else UNKNOWN), ("magic", _sec(p, "magic")),
                        ("broker symbol", (row.broker_symbol or UNKNOWN) if row else UNKNOWN),
                        ("EA server clock", _server_stamp(p.get("ts_server"))), ("EA GMT clock", _server_stamp(p.get("ts_gmt")).replace(" server", " GMT") if p.get("ts_gmt") is not None else UNKNOWN),
                        ("server offset (EA)", _sec(p, "server_offset_sec", "s")), ("heartbeat", _sec(p, "heartbeat_sec", "s")),
                        ("balance / floating / day P&L", f"{_sec(acc, 'balance')} / {_sec(acc, 'floating')} / {_sec(acc, 'day_pnl')}"),
                        ("open / pending (EA's)", f"{_sec(acc, 'open_positions')} / {_sec(acc, 'pending_orders')}"),
                        ("manual positions / orders", f"{_sec(acc, 'manual_positions')} / {_sec(acc, 'manual_orders')}"),
                        ("trades today", _sec(acc, "trades_today")), ("risk % / money (EA input)", f"{_sec(acc, 'risk_pct')} / {_sec(acc, 'risk_money')}"),
                        ("last trade", _sec(acc, "last_trade"))])},
        {"key": "record", "title": "EA RECORD (its loaded history)", "note": "done / won / lost per engine, with the EA's own evidence label — the account's own record, never validated here",
         "rows": _rows([(k, f"{_sec(rec.get(k), 'done')} done · {_sec(rec.get(k), 'won')} won · {_sec(rec.get(k), 'lost')} lost · {_sec(rec.get(k), 'evidence')}")
                        for k in ("scalp", "qml", "pullback", "ny_trap", "radar")])},
    ]
    return {
        "rule": RULE, "label": acct["label"], "observed": acct["observed"], "account": acct, "source": SOURCE,
        "symbol": symbol,
        "broker_symbol": (row.broker_symbol if row else ""), "quality": q, "has_data": row is not None,
        "received_at": (aware(row.received_at) if row else None), "sections": sections,
        "plans": _plans(p, acct["observed"]),
        "raw_json": json.dumps(p, indent=1, sort_keys=True) if p else "",
    }


SWING_SLOTS = ("QML M15", "PULLBACK M15")


def swing_cards(db: Session, now: datetime, rules: tuple[str, ...] = ()) -> list[dict]:
    """v5.107 — Shyam: "make one swing card for every asset, buy or sell or
    2, with your live data, not SignalMesh data, so I will compare next."
    One card per asset the EA reports (newest snapshot per symbol, every
    rule unless narrowed), carrying ONLY the EA's own M15 swing plans —
    the QML M15 and PULLBACK M15 slots, at most two, each BUY or SELL with
    the EA's entry / SL / TP1 / TP2 / status — under the snapshot's
    freshness. These are the EA's levels, OBSERVED FROM DEMO EA, never the
    platform's: the lanes do not read them and this card does not read the
    lanes, so the two can be compared by a human and never merged."""
    q = db.query(MetalTelemetry)
    if rules:
        q = q.filter(MetalTelemetry.rule.in_(rules))
    newest: dict[str, MetalTelemetry] = {}
    for r in q.order_by(MetalTelemetry.received_at.desc(), MetalTelemetry.id.desc()).limit(5000).all():
        newest.setdefault(r.symbol, r)
    cards = []
    for sym in sorted(newest):
        row = newest[sym]
        p = row.payload if isinstance(row.payload, dict) else {}
        acct = account_words(row.account_mode)
        swings = [pl for pl in _plans(p, acct["observed"]) if pl["slot"] in SWING_SLOTS or pl["tf"] == "M15"][:2]
        cards.append({"symbol": sym, "broker_symbol": row.broker_symbol or "", "rule": row.rule,
                      "asset_class": {"crypto-analysis-v1": "crypto", "forex-analysis-v1": "forex"}.get(row.rule, "metal"),
                      "quality": quality(row, now), "plans": swings,
                      "m15_context": _sec(p.get("m15") or {}, "context"), "m5_regime": _sec(p.get("m5") or {}, "regime"),
                      "vol_regime": _sec(p, "vol_regime"), "provenance": acct["observed"], "account": acct})
    return cards


def board(db: Session, selected: str = "", now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    selected = selected.upper() if selected.upper() in SYMBOLS else SYMBOLS[0]
    views = {s: view(latest_row(db, s), s, now) for s in SYMBOLS}
    acct = views[selected]["account"]
    return {"rule": RULE, "label": acct["label"], "account": acct, "source": SOURCE, "symbols": list(SYMBOLS),
            "selected": selected,
            "view": views[selected], "views": views,
            "counts": {s: count_rows(db, s) for s in SYMBOLS}, "now": now,
            "swing_cards": swing_cards(db, now),
            "title": "🥇 METAL ANALYSIS", "path": "/metal", "door": "/webhooks/metal/telemetry",
            "witness": f"The NRTR Gold/Silver EA on {acct['on']}",
            "tabs": [{"symbol": s, "label": f"{'XAUUSD' if s == 'GOLD' else 'XAGUSD'} · {s}"} for s in SYMBOLS],
            "authority": (f"{acct['whose']} own observed state, stored verbatim and displayed — it creates, confirms "
                          "and modifies nothing: no signal, no level, no gate, no threshold; the lanes, council, "
                          "planner and executor never read it")}
