"""🪪 SOURCE CARDS (v5.217, rule `source-cards-v1`) — `/sources`: one page, one card per trade source,
its name and its win rate beside its break-even. Read-only.

WHY THIS EXISTS. Shyam, 2026-11-21: "I want one page: make card — trade source name and win rate." He had
read two true sentences on two screens ("the four desk lanes are paper"; "28 % win rate") and asked how both
can hold. They hold because one name ("auto") is two things: the PAPER lane `auto-v1` on this platform, and
v7's own engine `auto-live-v1`, which places real orders on the demo account. The answer existed in three
repositories and on no screen (`MESSAGE_TO_UI_SIDE_2026-11-21_SOURCE_CARDS.md`, bot side). This page is it.

WHAT A CARD IS. One CELL, never a pool:
  GROUP A — places orders on a demo account. A v7 cell is `route × sensor` (and `route × engine` inside
            `independent_bot`), read from v7's own decision row; the brain's cell is its council's account.
  GROUP B — paper. One card per desk lane engine, counted by PLANS (the plan of `lane-cells-v2`: one entry
            level inside engine × structure × side × symbol; the plan's first resolved fill speaks).
  GROUP C — not a source. Said once so the question does not come back.

HOW A TRADE REACHES ITS CARD (rule `v7-ticket-join-v1`, Shyam's yes of 2026-11-21 for THIS page).
A v7 trade is joined to the v7 decision row whose `order_id` IS the trade's MT5 ticket, and takes that
row's `route`, `engine` and `sensor_system`. Nothing else joins: no symbol, no direction, no time window.
The broker comment is a second, independent key: where a trade carries one and it does not match the
joined row, that is a CONFLICT and the trade joins NOTHING. A trade with no such row is UNMATCHED: it is
kept, listed on the page with its ticket, and sits in no card's statistics. The join is done at read
time. It writes nothing: `trades.signal_id` and attribution-v1 are untouched (that is its own release),
so no other page's number moves because this one exists.
A brain trade is joined by the link attribution-v1 already stored (`trades.signal_id`, key
`<executor_account>:<ticket>`); a trade on that account with no link is UNMATCHED the same way.

WHAT IT MUST NEVER DO. Add two cells together; print a total, a rank or a "best"; colour a result; show
a number that is not from a stored row; say 0 where it does not know (UNKNOWN is a value here, 0 is
another); set a gate, arm an engine or reach a bot. There is no form on the page and no route but one GET.
Money (GROUP A) and R (GROUP B) are never on one scale.
"""
from __future__ import annotations

from app.services.lane_words import V2_LANE_ENGINES      # JOB 4: v1 readers never read v2-lane rows

import hashlib
from datetime import datetime, timezone

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.services import snapshots as S
from app.services.lane_cells import DAYS_FLOOR, FILLED
from app.services.stats import JUDGE_N, LOW_SAMPLE_N, wilson_ci

RULE = "source-cards-v1"
JOIN_RULE = "v7-ticket-join-v1"
TTL_S = 600

# Identity labels, not statistics. Each is checked against what the rows say where a row can say it.
V18_LOGIN = "52901228"            # the council's executor account (v18 mirror: `executor_account`)
V7_LOGIN = "52834417"             # v7's account; the heartbeat's `account_login` outranks this label
MT5_SENSOR_LOGIN = "53081172"     # the twin EA's own terminal (it senses there; it does not trade there)
REAL_LOGIN = "13132434"           # GROUP C — the real account; not measured by this system

UNKNOWN = "UNKNOWN"
PAPER = "PAPER"
UNPROVEN, EARLY, JUDGEABLE = "UNPROVEN", "EARLY", "JUDGEABLE"
EVIDENCE_LAW = (f"Evidence Law: under {LOW_SAMPLE_N} closed is {UNPROVEN} (the counts only) · "
                f"{LOW_SAMPLE_N}–{JUDGE_N - 1} is {EARLY} (not judged) · {JUDGE_N} or more is {JUDGEABLE}")

ROUTE_COUNCIL_DIRECT = "council"          # the brain's own dispatch to its own executor (not a v7 route)
SENSOR_PINE, SENSOR_MT5, SENSOR_AUTOLIVE = "BSv18", "BSmt5", "AUTOLIVE"
SENSOR_SESSION_CALLER = "session_caller"
ENGINE_AUTOLIVE = "auto-live-v1"
# v5.219 — a second engine behind the same door (bot side, 2026-11-21, Shyam's decision): v7 trades the
# desk lanes' own plan on the demo account. Same route (independent_bot), another engine, another stop:
# its own card, never pooled with auto-live-v1.
ENGINE_LANELIVE, SENSOR_LANELIVE = "lane-live-v3", "LANELIVE"
INDEPENDENT_SLOTS = {ENGINE_AUTOLIVE: "A3", ENGINE_LANELIVE: "A7"}
# Which demo engines trade a paper lane's idea — printed on the lane's card so nobody reads one record
# as the other.
LIVE_TWINS = {"scalp-v1": (ENGINE_LANELIVE,), "auto-v1": (ENGINE_AUTOLIVE, ENGINE_LANELIVE)}
# THE GATE'S WORD IS NOT THE ENGINE'S WORD. The heartbeat's `independent_engines` lists the engines the
# source gate lets through (REGISTERED). Whether an engine is ARMED or runs DRY is a second .env switch
# on the bot box (AUTO_LIVE_ARM, LANE_LIVE_ARM) that the heartbeat does not carry. 5.217 printed ARMED
# for "registered": one word, two facts. The page now reads the arm from the heartbeat when it is there
# (`engine_arm`: {engine: "armed" | "dry"}, asked of the bot side, append-only) and otherwise prints
# what was DECLARED, with who said it and when, marked NOT MEASURED — and withdraws a declared pause
# the moment a decision row from that engine arrives after it (a dry engine posts nothing).
ARM_KEY = "engine_arm"
# 5.265 — THE GATE'S WORD IS NOT THE PULLBACK SWITCH'S WORD EITHER. Card A4 (v7 trading Pine's raw mirror) needs
# two facts: `source_gate=pine` (the door is open) AND Pine's sender in v7's PULLBACK switch. On 8 Dec 2026 the
# switch was empty in the running bot from 05:04 to 13:18 UTC and the card said ARMED all that time, because it
# read the gate alone. The bot now sends the switch as `pullback_systems` (v7 main 6becc8f, live 15:11:18 UTC,
# bot notes D and E of 8 Dec): a sorted list of upper-cased senders; [] = nobody's; "UNKNOWN" = the bot could
# not read it; key absent = a bot older than the key — "UNKNOWN, not OFF and not ARMED" (their words). `paused`
# beside an armed switch means "on, but stopped by the pause".
PULLBACK_KEY, PAUSE_KEY = "pullback_systems", "paused"
NOT_REPORTED = "NOT REPORTED"          # the key is not in the heartbeat at all — never a default value
DECLARED_ARM = {
    ENGINE_AUTOLIVE: {"word": "PAUSED", "at": "2026-11-21T22:40:00+00:00",
                      "source": "the bot side's record of Shyam's paste on the box (AUTO_LIVE_ARM=0): the "
                                "engine runs dry and places nothing"},
    ENGINE_LANELIVE: {"word": "ARMED", "at": "2026-11-21T22:40:00+00:00",
                      "source": "the bot side's record of Shyam's paste on the box (LANE_LIVE_ARM=1): it "
                                "places demo orders from the next market open"},
}
REGISTERED_ONLY = "REGISTERED — ARM NOT REPORTED"

# What is inside a card's number, and what kind of record it is — the two things a win rate cannot say.
COSTS_A = ("net of commission and swap, at the prices the demo broker filled — spread and slippage are "
           "already inside every result")
RECORD_A = ("a forward record: real orders on a DEMO account, each decided before its outcome — not a "
            "backtest; demo fills are not real-money fills")
COSTS_B = ("gross R as the lane's resolver scored it — NO spread, NO commission, NO slippage taken off, "
           "and no broker ever filled it")
RECORD_B = ("a forward PAPER record: each plan is written when its bar closes and scored later by fixed "
            "rules — not a backtest, and not a trade")

# What v7's own journal said about the stop on the day this page was asked for. The platform does not
# store a stop in ATR per trade, so these two figures are QUOTED with their source and date, never
# computed here; the card prints them as a quotation beside its own live count.
AUTOLIVE_QUOTE = {
    "source": "v7's own journal (learning/trades.jsonl), read on the box by the bot side",
    "date": "2026-11-21",
    "asked_stop_atr": "1.00", "placed_stop_atr": "2.90",
    "rr_placed": "1.72", "rr_design": "5.06",
    "journal": "60 closed, 17 wins (28.3 %), net −436.10",
}
# What the lane engine is and is NOT, in the bot side's own words (lane_live.py and its message of
# 2026-11-21 ~22:40 UTC). Quoted with source and date; the platform checks none of it yet.
LANELIVE_QUOTE = {
    "source": "the bot side (lane_live.py, and its message relayed by Shyam)", "date": "2026-11-21",
    "what": ("the desk lanes' own arithmetic on closed 15m bars (scalp-v1: the last 12 bars' range; auto-v1: "
             "the last 40) — stop 1.0 ATR beyond the level, target the far end of the range; the stop is placed "
             "verbatim (sl_method engine_verbatim)"),
    "not_paper": ("it enters at MARKET after the touching bar closes (its entry is that bar's close; the lane's "
                  "level travels beside it as `level`), and it has no 12 h / 24 h horizon — a paper plan fills at "
                  "the level with a limit and is closed at its horizon"),
    "gate": "a candidate against a FRESH bias on the platform's desk is refused; an unknown bias blocks nothing",
}

# What the box printed when the join was first counted (read-only, platform 5.212). A dated witness,
# printed beside the page's own live count so a later disagreement is visible, never used as a number.
JOIN_WITNESS = {"at": "2026-11-21 01:10 UTC", "expected": 121, "matched": 118, "unmatched": 3,
                "source": "Shyam's paste on the box, docs/OPEN_ITEMS.md entry of that time"}


# ── small pure helpers ───────────────────────────────────────────────

def _aware(ts):
    if ts is None:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _iso(ts) -> str | None:
    """UTC, whatever zone the database session hands back — a month or a day cut on this string is UTC."""
    ts = _aware(ts)
    return ts.astimezone(timezone.utc).isoformat() if ts is not None else None


def _parse(s) -> datetime | None:
    if not s:
        return None
    try:
        return _aware(datetime.fromisoformat(str(s)))
    except ValueError:
        return None


def evidence_word(n: int) -> str:
    """Shyam's three words, from the count alone."""
    return UNPROVEN if n < LOW_SAMPLE_N else EARLY if n < JUDGE_N else JUDGEABLE


def break_even(avg_win, avg_loss) -> float | None:
    """The win rate at which this payoff earns nothing, in percent. From the cell's own average win and
    average loss (money or R). None — UNKNOWN — when the cell has no win or no loss to take one from."""
    if avg_win is None or avg_loss is None or avg_win <= 0 or avg_loss >= 0:
        return None
    return round(-avg_loss / (avg_win - avg_loss) * 100, 1)


def reading(n: int, ci, be) -> str:
    """One neutral sentence that puts the interval beside the break-even. It never says good or bad."""
    if n == 0:
        return "nothing closed — nothing is known in either direction"
    if n < LOW_SAMPLE_N:
        return f"under {LOW_SAMPLE_N} — the counts only; no reading is given"
    if ci is None or be is None:
        return "break-even is UNKNOWN for this cell, so the win rate cannot be read against it"
    if ci[1] < be:
        word = "the whole interval sits BELOW the break-even"
    elif ci[0] > be:
        word = "the whole interval sits ABOVE the break-even"
    else:
        word = "the interval CONTAINS the break-even — the two cannot be separated"
    return word + ("" if n >= JUDGE_N else f" ({EARLY}: under {JUDGE_N}, not judged)")


def outcome_stats(values: list[float], unit: str) -> dict:
    """Every figure a card prints, from one list of results (net money per closed trade, or R per
    evaluated plan). A win is a result above zero; a loss below; exactly zero is FLAT and is neither.
    Nothing here is 0 when it is not known: an empty list gives UNKNOWN (None) for every rate."""
    n = len(values)
    wins = [v for v in values if v > 0]
    losses = [v for v in values if v < 0]
    out = {"unit": unit, "n": n, "wins": len(wins), "losses": len(losses), "flat": n - len(wins) - len(losses),
           "win_rate": None, "ci": None, "avg_win": None, "avg_loss": None, "break_even": None, "net": None,
           "per": None, "evidence": evidence_word(n)}
    if n == 0:
        return {**out, "reading": reading(0, None, None)}
    out["win_rate"] = round(len(wins) / n * 100, 1)
    out["ci"] = list(wilson_ci(len(wins), n))
    out["avg_win"] = round(sum(wins) / len(wins), 2) if wins else None
    out["avg_loss"] = round(sum(losses) / len(losses), 2) if losses else None
    out["break_even"] = break_even(out["avg_win"], out["avg_loss"])
    out["net"] = round(sum(values), 2)
    out["per"] = round(sum(values) / n, 2)
    out["reading"] = reading(n, out["ci"], out["break_even"])
    return out


# v5.218 — ONE SHAPE FOR EVERY CARD. 5.217 built the session caller's card by hand beside the shared
# builders and left out one key (`per`); the template formatted it as a number and the whole page
# answered 500 on the box, where session-caller rows exist — and on no test, where none did. A card
# is now COMPLETED against this shape wherever it is built and again where it is served, so a key a
# builder forgets prints UNKNOWN and can never take the page down. A test holds every card's keys equal.
CARD_EXTRAS = {"id": "", "slot": "", "group": "", "name": "", "extra": False, "technical": "", "born": UNKNOWN,
               "decides": UNKNOWN, "login": "", "arm": "", "route": "", "engine": "", "sensor": "",
               "costs": UNKNOWN, "record": UNKNOWN, "currency": "", "first": None, "last": None,
               "open_now": 0, "other_status": 0, "trades": 0, "decisions": None, "sensor_rows": None,
               "symbols": [], "proposed": None, "last_written": None, "days": None, "days_floor": DAYS_FLOOR,
               "bars": None, "evidence_why": "", "cuts": [], "twin_note": ""}


ACCOUNT_SHAPE = {"login": "", "rows": 0, "names": [], "currency": "", "trade_mode": None,
                 "login_source": UNKNOWN, "label_differs": False}


def complete(card: dict) -> dict:
    """The card with every key the page reads. What the builder gave wins; what it did not is UNKNOWN."""
    return {**outcome_stats([], card.get("unit") or "R"), **CARD_EXTRAS, **card}


def expected_comments(signal_id: str) -> set[str]:
    """The broker comment v7's bridge stamps for a signal id — `BS_` + md5(…)[:8] — under the spellings
    this platform has seen the id arrive in. Counted on the box 2026-11-21: all 81 commented trades equal
    `BS_` + md5(`BS_` + the mirrored signal_id)[:8]; v7's own source hashes the id as its executor holds it."""
    from app.services.routes import spellings

    out: set[str] = set()
    for s in spellings(signal_id):
        for text in (s, "BS_" + s):
            out.add("BS_" + hashlib.md5(text.encode()).hexdigest()[:8])
    return out


# ── the join ─────────────────────────────────────────────────────────

def merge_order_rows(rows: list[dict]) -> dict:
    """Every v7 decision row that carries ONE order_id, folded to the cell it names. A row that says
    nothing (route absent, sensor absent) does not disagree with a row that speaks; two rows that NAME
    different routes, engines or sensors do, and that order joins nothing."""
    def named(key, absent):
        return sorted({r[key] for r in rows if r[key] not in absent})

    routes, engines, sensors = named("route", (UNKNOWN,)), named("engine", ("", "UNSTATED")), named("sensor", (UNKNOWN,))
    conflict = ""
    for what, got in (("route", routes), ("engine", engines), ("sensor", sensors)):
        if len(got) > 1:
            conflict = f"its v7 rows name two {what}s ({' and '.join(got)})"
            break
    return {"route": routes[0] if routes else UNKNOWN,
            "engine": engines[0] if engines else "",
            "sensor": sensors[0] if sensors else UNKNOWN,
            "signal_ids": sorted({r["signal_ref"] for r in rows if r["signal_ref"]}),
            "comments": sorted({r["broker_comment"] for r in rows if r["broker_comment"]}),
            # v5.219 — what a lane engine's row says of its own plan (append-only keys); the first row
            # that speaks is the decision, a later row (a close) that is silent takes nothing away
            "alignment": next((r["alignment"] for r in rows if r.get("alignment")), ""),
            "lane": next((r["lane"] for r in rows if r.get("lane")), ""),
            "rows": len(rows), "conflict": conflict}


def join_v7_trade(trade: dict, orders: dict[str, dict]) -> dict:
    """ONE trade of v7's account → {"cell": (route, engine, sensor)} or {"why": …} (unmatched). Ticket
    first and only; the comment may only CONFIRM or REFUSE, never join by itself."""
    ticket = str(trade.get("ticket") or "").strip()
    if not ticket:
        return {"why": "the trade row carries no ticket — there is no key to join on"}
    o = orders.get(ticket)
    if o is None:
        return {"why": "no v7 decision row carries this ticket as its order_id"}
    if o["conflict"]:
        return {"why": f"CONFLICT — {o['conflict']}; joined to nothing"}
    comment = str(trade.get("comment") or "").strip()
    check = "no comment on the trade"
    if comment:
        expected = set(o["comments"])
        for sid in o["signal_ids"]:
            expected |= expected_comments(sid)
        if comment in expected:
            check = "comment agrees"
        elif not o["signal_ids"] and not o["comments"]:
            check = "comment not checkable (the v7 row carries no signal id)"
        else:
            return {"why": (f"CONFLICT — the ticket names a v7 row whose signal id does not give the "
                            f"trade's broker comment {comment!r}; two keys disagree, joined to nothing")}
    engine = (o["engine"] or "UNSTATED") if o["route"] == "independent_bot" else ""
    return {"cell": (o["route"], engine, o["sensor"]),
            "comment_check": check, "signal_ids": o["signal_ids"],
            "alignment": o.get("alignment", ""), "lane": o.get("lane", "")}


def dedupe_by_ticket(trades: list[dict]) -> tuple[list[dict], int]:
    """One MT5 login can be stored under two account rows (52901228 is: "V18-AI" and "copy"), and the
    same ticket then exists twice. One ticket is one trade: the closed copy is kept, then the one
    touched last. Rows with no ticket are never merged. Returns (trades, copies_set_aside)."""
    best: dict[str, dict] = {}
    loose, dropped = [], 0

    def rank(t):
        return (1 if t["status"] == "closed" else 0, t.get("updated") or t.get("closed") or t.get("opened") or "", t["id"])

    for t in trades:
        if not t["ticket"]:
            loose.append(t)
            continue
        cur = best.get(t["ticket"])
        if cur is None:
            best[t["ticket"]] = t
        else:
            dropped += 1
            if rank(t) > rank(cur):
                best[t["ticket"]] = t
    return sorted(list(best.values()) + loose, key=lambda t: (t.get("opened") or "", t["id"])), dropped


def trade_block(trades: list[dict], currency: str) -> dict:
    """A cell's figures from its trades. CLOSED trades are the sample; open ones are counted apart."""
    closed = [t for t in trades if t["status"] == "closed"]
    st = outcome_stats([t["net"] for t in closed], "money")
    opened = sorted(t["opened"] for t in closed if t["opened"])
    ended = sorted(t["closed"] for t in closed if t["closed"])
    return {**st, "currency": currency or UNKNOWN,
            "first": opened[0] if opened else None, "last": ended[-1] if ended else None,
            "open_now": sum(1 for t in trades if t["status"] in ("open", "pending")),
            "other_status": sum(1 for t in trades if t["status"] not in ("closed", "open", "pending")),
            "trades": len(trades)}


ALIGNMENTS = ("WITH-TREND", "AGAINST-BIAS", "UNKNOWN")


def trade_cuts(trades: list[dict]) -> list[dict]:
    """A cell's CLOSED trades cut three ways, n in every cell (EVIDENCE AUTHORITY: a split sample is a
    smaller sample — each line carries its own count and its own Evidence word, and a line under 20 is
    counts only). The alignment is the one v7 wrote on the decision row; a row that carries none is NOT
    RECORDED, never guessed from the trade's side."""
    closed = [t for t in trades if t["status"] == "closed"]

    def table(title, key, fixed=()):
        groups: dict[str, list[float]] = {}
        for t in closed:
            groups.setdefault(key(t), []).append(t["net"])
        labels = list(fixed) + sorted(k for k in groups if k not in fixed)
        return {"title": title, "rows": [{"label": k, **outcome_stats(groups.get(k, []), "money")} for k in labels]}

    return [
        table("by alignment — the bias v7 recorded on its own decision row",
              lambda t: t.get("alignment") if t.get("alignment") in ALIGNMENTS else "NOT RECORDED", ALIGNMENTS),
        table("by calendar month (UTC, the trade's open)", lambda t: (t.get("opened") or "")[:7] or UNKNOWN),
        table("by lane × symbol × side",
              lambda t: f"{t.get('lane') or 'lane not recorded'} · {t['symbol']} · {t['direction']}"),
    ]


# ── GROUP A — the loaders ────────────────────────────────────────────

def _account_trades(db: Session, login: str) -> tuple[list[dict], dict]:
    from app.models.trading import MT5Account, Trade

    accounts = db.query(MT5Account).filter(MT5Account.login == login).order_by(MT5Account.id).all()
    info = {"login": login, "rows": len(accounts), "names": [a.account_name or f"row {a.id}" for a in accounts],
            "currency": next((a.currency for a in accounts if a.currency), ""),
            "trade_mode": next((a.trade_mode for a in accounts if a.trade_mode is not None), None)}
    if not accounts:
        return [], info
    out = []
    for t in db.query(Trade).filter(Trade.account_id.in_([a.id for a in accounts])).order_by(Trade.id).all():
        out.append({"id": t.id, "ticket": str(t.ticket or "").strip(), "symbol": t.symbol, "direction": t.direction,
                    "status": t.status, "net": round((t.profit or 0.0) + (t.commission or 0.0) + (t.swap or 0.0), 2),
                    "opened": _iso(t.open_time), "closed": _iso(t.close_time), "updated": _iso(t.updated_at),
                    "comment": str(t.comment or "").strip(), "signal_row": t.signal_id})
    return out, info


def _v7_rows(db: Session) -> tuple[dict[str, dict], dict]:
    """ONE pass over v7's mirrored decision rows: (a) order_id → the cell its rows name; (b) per cell,
    how many rows the bot mirrored, how many it traded, and the source gate's refusals BY MODE — the
    control sample of a refused door, never an error count."""
    from app.models.trading import DecisionEvent
    from app.services.routes import TRADED, _refusal_kind, engine_of, route_of, sensor_of

    by_order: dict[str, list[dict]] = {}
    cells: dict[tuple, dict] = {}
    q = (db.query(DecisionEvent.id, DecisionEvent.status, DecisionEvent.reason, DecisionEvent.signal_ref,
                  DecisionEvent.raw_payload, DecisionEvent.event_time, DecisionEvent.created_at)
         .filter(DecisionEvent.system == "v7").order_by(DecisionEvent.id.asc()).yield_per(2000))
    for _id, status, reason, signal_ref, payload, event_time, created_at in q:
        p = payload if isinstance(payload, dict) else {}
        route = route_of(p)
        engine = engine_of(p) if route == "independent_bot" else ""
        sensor = sensor_of(p)
        when = _iso(event_time or created_at)
        c = cells.setdefault((route, engine, sensor), {"rows": 0, "traded": 0, "refused_by_mode": 0,
                                                       "first": None, "last": None, "traded_last": None,
                                                       "refused_first": None, "refused_last": None})
        c["rows"] += 1
        c["first"] = c["first"] or when
        c["last"] = when or c["last"]
        if status in TRADED:
            c["traded"] += 1
            c["traded_last"] = when or c["traded_last"]
        if _refusal_kind(reason) == "mode":
            c["refused_by_mode"] += 1
            c["refused_first"] = c["refused_first"] or when
            c["refused_last"] = when or c["refused_last"]
        oid = p.get("order_id")
        if oid not in (None, "", 0):
            by_order.setdefault(str(oid).strip(), []).append({
                "route": route, "engine": engine_of(p) if p.get("engine") not in (None, "") else "",
                "sensor": sensor, "signal_ref": str(signal_ref or p.get("signal_id") or "").strip(),
                "broker_comment": str(p.get("broker_comment") or "").strip(),
                "alignment": str(p.get("alignment") or "").strip().upper(),
                "lane": str(p.get("lane") or "").strip().lower()})
    return {oid: merge_order_rows(rows) for oid, rows in by_order.items()}, cells


def _v18_signal_cells(db: Session, signal_rows: list[int]) -> dict[int, dict]:
    """The stored link of a brain trade → which sensor's alert the council judged. The arm is the
    signal's own `system` (the ingest's normaliser names the MT5 sensor before anything else)."""
    from app.models.trading import Signal
    from app.routers.webhooks import normalize_system
    from app.services.routes import _is_session_caller

    out: dict[int, dict] = {}
    ids = sorted(set(signal_rows))
    for i in range(0, len(ids), 500):
        for s in db.query(Signal).filter(Signal.id.in_(ids[i:i + 500])).all():
            arm = normalize_system(s.system)
            rp = s.raw_payload or {}
            sensor = (SENSOR_MT5 if arm == "mt5" else SENSOR_SESSION_CALLER if _is_session_caller(rp)
                      else SENSOR_PINE if arm == "v18" else "")
            out[s.id] = {"arm": arm, "sensor": sensor, "signal_id": s.signal_id}
    return out


def _mt5_sensor_rows(db: Session) -> dict:
    """What the MT5 EA sensor (BSmt5) has posted: a count and two times. Zero rows is a fact
    (NEVER POSTED), shown on a card of its own — a door that exists and is silent."""
    from app.models.trading import Signal

    n, first, last = (db.query(func.count(Signal.id), func.min(Signal.created_at), func.max(Signal.created_at))
                      .filter(Signal.system == "mt5").one())
    accounts = set()
    if n:
        for (rp,) in db.query(Signal.raw_payload).filter(Signal.system == "mt5").order_by(Signal.id.desc()).limit(200):
            if isinstance(rp, dict) and rp.get("account"):
                accounts.add(str(rp["account"]))
    return {"signals": int(n or 0), "first": _iso(first), "last": _iso(last), "accounts": sorted(accounts)}


# ── GROUP A — the cards ──────────────────────────────────────────────

SLOTS = (
    {"id": "A1", "name": "Brain council (v18)", "arm": "v18", "route": ROUTE_COUNCIL_DIRECT, "engine": "",
     "sensor": SENSOR_PINE, "born": "a TradingView Pine alert (sensor BSv18)",
     "decides": "the v18 brain's six-agent council"},
    {"id": "A2", "name": "v7 · council forward", "arm": "v7", "route": "council_forward", "engine": "",
     "sensor": SENSOR_PINE, "born": "the same Pine alert, forwarded by the brain only after its council approved it",
     "decides": "v7's own gates"},
    {"id": "A3", "name": "v7 · own engine (auto-live-v1)", "arm": "v7", "route": "independent_bot",
     "engine": ENGINE_AUTOLIVE, "sensor": SENSOR_AUTOLIVE, "born": "v7's own engine inside the bot (sensor AUTOLIVE)",
     "decides": "v7's own gates"},
    {"id": "A4", "name": "v7 · raw Pine mirror", "arm": "v7", "route": "pine_mirror", "engine": "",
     "sensor": SENSOR_PINE, "born": "a Pine alert, mirrored to v7 by nginx without the council",
     "decides": "v7's own gates — when the source gate lets this door through"},
    {"id": "A5", "name": "v7 · route not recorded", "arm": "v7", "route": UNKNOWN, "engine": "",
     "sensor": UNKNOWN, "born": "not recorded — these trades were decided before v7 wrote a route on its rows",
     "decides": "not recorded"},
    {"id": "A6", "name": "MT5 EA sensor (BSmt5)", "arm": "", "route": "", "engine": "",
     "sensor": SENSOR_MT5, "born": f"the twin EA on terminal {MT5_SENSOR_LOGIN} (it senses there; it places nothing there)",
     "decides": "whichever arm judged the row — the card says which, per cell"},
    {"id": "A7", "name": "v7 · lane engine (lane-live-v3)", "arm": "v7", "route": "independent_bot",
     "engine": ENGINE_LANELIVE, "sensor": SENSOR_LANELIVE, "cuts": True,
     "born": "v7's lane engine inside the bot: the desk lane's own plan on closed 15m bars (sensor LANELIVE, no Pine)",
     "decides": "v7's own gates — plus the engine's own cell list and bias gate, both refuse-only"},
)


def _slot_of(arm: str, route: str, engine: str, sensor: str) -> tuple[str, bool]:
    """(slot id, is the slot's own cell). The sensor outranks the door: a BSmt5-born row is never
    counted with a Pine-born one, whichever route carried it."""
    s = (sensor or "").lower()
    if s == SENSOR_MT5.lower():
        return "A6", True
    if arm == "v18":
        return "A1", s == SENSOR_PINE.lower()
    if route == "council_forward":
        return "A2", s == SENSOR_PINE.lower()
    if route == "independent_bot":
        # one card per ENGINE; an engine this page has no name for is a second cell beside A3, under its own name
        return INDEPENDENT_SLOTS.get(engine, "A3"), engine in INDEPENDENT_SLOTS
    if route == "pine_mirror":
        return "A4", s == SENSOR_PINE.lower()
    if route == UNKNOWN:
        return "A5", s in ("", UNKNOWN.lower())
    return "A5", False                         # a route word this reader does not know: its own card, by A5


def _tech(arm: str, route: str, engine: str, sensor: str) -> str:
    if arm == "v18":
        return f"council × {sensor or UNKNOWN}"
    if route == "independent_bot":
        return f"independent_bot × engine {engine or 'UNSTATED'} × {sensor or UNKNOWN}"
    return f"{'route absent' if route == UNKNOWN else route} × {'sensor absent' if sensor == UNKNOWN else sensor}"


def build_group_a(v7_trades: list[dict], v7_info: dict, v18_trades: list[dict], v18_info: dict,
                  orders: dict[str, dict], v7_cells: dict, v18_signals: dict[int, dict], mt5: dict) -> dict:
    """Pure: the stored rows in, the cards and the two ledgers out. No clock is read here."""
    buckets: dict[tuple, list[dict]] = {}
    ledgers = []

    # v7's account: the ticket join
    v7_trades, v7_copies = dedupe_by_ticket(v7_trades)
    unmatched, checks = [], {"comment agrees": 0, "no comment on the trade": 0}
    for t in v7_trades:
        j = join_v7_trade(t, orders)
        if "cell" not in j:
            unmatched.append({**t, "why": j["why"]})
            continue
        checks[j["comment_check"]] = checks.get(j["comment_check"], 0) + 1
        route, engine, sensor = j["cell"]
        # inside independent_bot the cell is the ENGINE; the sensor word is listed, not a second cut
        key = ("v7", v7_info["login"], route, engine, sensor if route != "independent_bot" else "*")
        buckets.setdefault(key, []).append({**t, "sensor_word": sensor, "alignment": j["alignment"],
                                            "lane": j["lane"]})
    # v5.220 — the same join, per ticket, for `GET /api/v1/trades` (`sender_lookup`). What the row did not
    # say (route absent, sensor absent) is null, never a default.
    said = lambda v: None if v in ("", UNKNOWN, "UNSTATED", "*") else v          # noqa: E731
    senders = {"login": v7_info["login"],
               "joined": {t["ticket"]: {"sensor_system": said(t["sensor_word"]), "route": said(route),
                                        "engine": said(engine)}
                          for (_arm, _login, route, engine, _sensor), trades in buckets.items() for t in trades},
               "unjoined": sorted(t["ticket"] for t in unmatched if t["ticket"])}
    ledgers.append({"login": v7_info["login"], "arm": "v7", "rule": JOIN_RULE, "account": v7_info,
                    "key": "v7 decision row order_id = trades.ticket; the broker comment may only confirm or refuse",
                    "expected": len(v7_trades), "matched": len(v7_trades) - len(unmatched),
                    "unmatched": unmatched, "copies_set_aside": v7_copies, "comment_checks": checks,
                    "witness": JOIN_WITNESS})

    # the council's account: the link attribution-v1 already stored
    v18_trades, v18_copies = dedupe_by_ticket(v18_trades)
    unmatched18 = []
    for t in v18_trades:
        s = v18_signals.get(t["signal_row"]) if t["signal_row"] else None
        if s is None:
            unmatched18.append({**t, "why": ("no stored link to a council decision (attribution-v1, key "
                                             "executor_account:ticket)" if not t["signal_row"] else
                                             "its stored link names a signal row that no longer exists")})
        elif s["arm"] not in ("v18", "mt5"):
            unmatched18.append({**t, "why": (f"CONFLICT — on the council's account, but its stored link names a "
                                             f"{s['arm']} signal ({s['signal_id']}); joined to nothing")})
        else:
            buckets.setdefault(("v18", v18_info["login"], ROUTE_COUNCIL_DIRECT, "", s["sensor"] or UNKNOWN),
                               []).append({**t, "sensor_word": s["sensor"] or UNKNOWN})
    ledgers.append({"login": v18_info["login"], "arm": "v18", "rule": "attribution-v1", "account": v18_info,
                    "key": "the brain's decision mirror: executor_account:ticket → trades.signal_id (stored link)",
                    "expected": len(v18_trades), "matched": len(v18_trades) - len(unmatched18),
                    "unmatched": unmatched18, "copies_set_aside": v18_copies, "comment_checks": {}, "witness": None})

    info_of = {"v7": v7_info, "v18": v18_info}
    slot_by_id = {s["id"]: s for s in SLOTS}
    by_slot: dict[str, list[dict]] = {s["id"]: [] for s in SLOTS}
    for (arm, login, route, engine, sensor), trades in buckets.items():
        words = sorted({t["sensor_word"] for t in trades})
        shown_sensor = sensor if sensor != "*" else (words[0] if len(words) == 1 else " / ".join(words))
        slot, own = _slot_of(arm, route, engine, "" if sensor == "*" else sensor)
        by_slot[slot].append({"own": own, "arm": arm, "login": login, "route": route, "engine": engine,
                              "sensor": shown_sensor, "technical": _tech(arm, route, engine, shown_sensor),
                              "cuts": trade_cuts(trades) if slot_by_id[slot].get("cuts") else [],
                              **trade_block(trades, info_of[arm]["currency"])})

    def facts_for(route, engine, sensor):
        """v7's mirrored decision rows for one cell (rows, traded, refusals by mode)."""
        acc = {"rows": 0, "traded": 0, "refused_by_mode": 0, "first": None, "last": None, "traded_last": None,
               "refused_first": None, "refused_last": None}
        for (r, e, s), c in v7_cells.items():
            if r != route or (route == "independent_bot" and e != engine) or (
                    route != "independent_bot" and sensor not in ("*", s)):
                continue
            for k in ("rows", "traded", "refused_by_mode"):
                acc[k] += c[k]
            for k, pick in (("first", min), ("refused_first", min), ("last", max), ("refused_last", max),
                            ("traded_last", max)):
                got = [x for x in (acc[k], c.get(k)) if x]
                acc[k] = pick(got) if got else None
        return acc

    cards = []
    for slot in SLOTS:
        cells = sorted(by_slot[slot["id"]], key=lambda c: (not c["own"], c["technical"]))
        if not any(c["own"] for c in cells):
            # the named card always appears: an empty door is a fact, not a missing row
            login = (v18_info["login"] if slot["arm"] == "v18" else v7_info["login"] if slot["arm"] == "v7" else "")
            cells.insert(0, {"own": True, "arm": slot["arm"], "login": login, "route": slot["route"],
                             "engine": slot["engine"], "sensor": slot["sensor"],
                             "technical": (_tech(slot["arm"], slot["route"], slot["engine"], slot["sensor"])
                                           if slot["arm"] else f"any door × {SENSOR_MT5}"),
                             "cuts": trade_cuts([]) if slot.get("cuts") else [],
                             **trade_block([], info_of[slot["arm"]]["currency"] if slot["arm"] else "")})
        for c in cells:
            card = {"id": slot["id"], "slot": slot["id"], "group": "A", "name": slot["name"],
                    "extra": not c["own"], "born": slot["born"], "decides": slot["decides"],
                    "costs": COSTS_A, "record": RECORD_A,
                    **{k: v for k, v in c.items() if k != "own"}}       # `own` is `extra`, said once
            if c["route"] == "independent_bot" and not c["own"]:
                card["name"] = f"v7 · engine {c['engine'] or 'UNSTATED'}"     # never another engine's name
            if c["arm"] == "v7":
                card["decisions"] = facts_for(c["route"], c["engine"], c["sensor"])
            if slot["id"] == "A6":
                card["sensor_rows"] = mt5
                if c["arm"] == "v18":
                    card["decides"] = "the v18 brain's six-agent council"
                elif c["arm"] == "v7":
                    card["decides"] = "v7's own gates"
            cards.append(complete(card))
    return {"cards": cards, "ledgers": ledgers, "senders": senders}


# ── GROUP B — paper, by plans ────────────────────────────────────────

def _plan_rows(db: Session):
    """The plan of `lane-cells-v2`, row by row: one ENTRY level inside engine × structure × side ×
    symbol; the plan's FIRST resolved fill is its result. Same filter, same key, same join as
    `lane_cells.compute_plans` (a test holds the two equal) — read here per plan because a break-even
    needs the winning and the losing R apart, which the shared snapshot's sums do not carry."""
    from app.models.trading import LaneObservation as L

    filled = (L.engine.notin_(V2_LANE_ENGINES), L.decision.in_(("BUY", "SELL")), L.outcome.in_(FILLED), L.outcome_r.isnot(None))
    plan = (db.query(L.engine.label("engine"), L.symbol.label("symbol"), L.structure.label("structure"),
                     L.decision.label("decision"), L.entry.label("entry"),
                     func.min(L.bar_ts).label("first_ts"), func.count(L.id).label("bars"))
            .filter(*filled).group_by(L.engine, L.symbol, L.structure, L.decision, L.entry).subquery())
    return (db.query(plan.c.engine, plan.c.symbol, L.outcome_r, plan.c.first_ts, plan.c.bars)
            .join(L, and_(L.engine == plan.c.engine, L.symbol == plan.c.symbol, L.bar_ts == plan.c.first_ts))
            .all())


def _plans_proposed(db: Session) -> dict[str, int]:
    """Per engine, how many distinct plans the lane ever proposed (filled or not)."""
    from app.models.trading import LaneObservation as L

    plan = (db.query(L.engine.label("engine")).filter(L.engine.notin_(V2_LANE_ENGINES), L.decision.in_(("BUY", "SELL")))
            .group_by(L.engine, L.symbol, L.structure, L.decision, L.entry).subquery())
    return {e: int(n) for e, n in db.query(plan.c.engine, func.count()).group_by(plan.c.engine).all()}


def plan_block(rows: list[tuple]) -> dict:
    """A paper cell's figures from its plans: rows are (R, first bar time, bars the plan stood for)."""
    st = outcome_stats([float(r) for r, _ts, _b in rows], "R")
    times = sorted(_iso(ts) for _r, ts, _b in rows if ts is not None)
    days = len({_aware(ts).date() for _r, ts, _b in rows if ts is not None})
    word = st["evidence"]
    why = ""
    if st["n"] >= LOW_SAMPLE_N and days < DAYS_FLOOR:
        # lane-cells-v2's own floor: plans of one afternoon are not independent of each other
        word, why = UNPROVEN, (f"{st['n']} plans but born on only {days} day(s) — under the {DAYS_FLOOR}-day floor "
                               f"of lane-cells-v2, so the count does not speak yet")
        st["reading"] = f"under the {DAYS_FLOOR}-day floor — the counts only; no reading is given"
    if st["n"] >= LOW_SAMPLE_N and not why:
        st["reading"] += " — on PAPER and before any cost"
    return {**st, "evidence": word, "evidence_why": why, "days": days, "days_floor": DAYS_FLOOR,
            "bars": sum(int(b or 0) for _r, _ts, b in rows),
            "first": times[0] if times else None, "last": times[-1] if times else None}


def build_group_b(plan_rows: list[tuple], proposed: dict[str, int], last_written: dict[str, str | None],
                  session_caller: dict | None) -> dict:
    """Pure. plan_rows are (engine, symbol, R, first bar time, bars)."""
    from app.services.desk import BOARD_ENGINES

    per: dict[str, dict[str, list]] = {}
    for engine, symbol, r, ts, bars in plan_rows:
        per.setdefault(engine, {}).setdefault(symbol, []).append((r, ts, bars))
    cards = []
    known = [e for e, _l, _tf in BOARD_ENGINES]
    extra = sorted(e for e in per if e not in known)
    labels = {e: (label, tf) for e, label, tf in BOARD_ENGINES}
    for i, engine in enumerate(known + extra, start=1):
        symbols = per.get(engine, {})
        every = [row for rows in symbols.values() for row in rows]
        label, tf = labels.get(engine, (engine, ""))
        block = plan_block(every)
        cards.append({
            "id": f"B{i}", "group": "B", "name": f"Desk lane · {label.split(' ', 1)[-1]}", "engine": engine,
            "extra": engine not in known,
            "technical": f"engine {engine}" + (f" · {tf} bars" if tf else "") + " · counted by plans (lane-cells-v2)",
            "born": f"this platform's own desk lane, engine {engine}, at every closed {tf or ''} bar".replace("  ", " "),
            "decides": "nobody — a paper plan is recorded and scored by fixed rules; it is never sent anywhere",
            "login": PAPER, "costs": COSTS_B, "record": RECORD_B, **block,
            "twin_note": (("v7 trades this lane's idea on the demo account under "
                           + " and ".join(f"{e} (card {INDEPENDENT_SLOTS[e]})" for e in LIVE_TWINS[engine])
                           + ". A paper plan and a demo order are two records: paper fills at the level with a "
                             "limit, is closed at its horizon and pays no cost; the demo order is filled by a "
                             "broker at the market's price. Neither is a forecast of the other.")
                          if engine in LIVE_TWINS else ""),
            "proposed": proposed.get(engine), "last_written": last_written.get(engine),
            "symbols": [{"symbol": s, **plan_block(rows)} for s, rows in
                        sorted(symbols.items(), key=lambda kv: kv[0])]})
    if session_caller and session_caller["proposed"]:
        cards.append({**session_caller, "id": f"B{len(cards) + 1}", "group": "B"})
    return {"cards": [complete(c) for c in cards]}


def _session_caller(db: Session) -> dict | None:
    """The brain's paper session caller, if its rows are mirrored here. The mirror holds win / loss, not
    R, so its net and its break-even are UNKNOWN on this platform — said, never filled in."""
    from app.models.trading import Signal
    from app.services.routes import _is_session_caller

    rows = [(outcome, created) for outcome, created, rp in
            db.query(Signal.outcome, Signal.created_at, Signal.raw_payload)
            .filter(Signal.system == "v18").order_by(Signal.id.asc()).yield_per(2000)
            if _is_session_caller(rp if isinstance(rp, dict) else {})]
    if not rows:
        return None
    done = [(o or "").lower() for o, _ts in rows if (o or "").lower() in ("win", "loss", "be")]
    wins, n = done.count("win"), len(done)
    times = sorted(_iso(ts) for _o, ts in rows if ts is not None)
    # the SAME builder as a lane card, on an empty list, so the shape is the shared one; then only what
    # the mirror really holds is filled in. It holds win / loss / be for a call — not its R.
    return {**plan_block([]),
            "name": "Brain · session caller", "engine": "session_caller", "extra": False, "login": PAPER,
            "technical": "session_caller rows under system v18 (not a Pine alert) · counted by posted calls",
            "born": "the brain's session caller, three times a day", "decides": "nobody — paper",
            "costs": "UNKNOWN — the mirror carries a call's win or loss, not what it cost",
            "record": "a forward paper record kept by the brain; mirrored here",
            "n": n, "wins": wins, "losses": done.count("loss"), "flat": done.count("be"),
            "win_rate": round(wins / n * 100, 1) if n else None, "ci": list(wilson_ci(wins, n)) if n else None,
            "evidence": evidence_word(n),
            "reading": ("the mirror stores win / loss for a call, not its R — net and break-even are UNKNOWN "
                        "here, so the win rate cannot be read against anything on this page"),
            "days": len({t[:10] for t in times}), "bars": None,
            "first": times[0] if times else None, "last": times[-1] if times else None,
            "proposed": len(rows), "last_written": times[-1] if times else None, "symbols": []}


# ── GROUP C — not a source ───────────────────────────────────────────

def _group_c(db: Session) -> list[dict]:
    from app.models.trading import MT5Account, Trade

    acc = db.query(MT5Account).filter(MT5Account.login == REAL_LOGIN).all()
    rows = (db.query(func.count(Trade.id)).filter(Trade.account_id.in_([a.id for a in acc])).scalar()
            if acc else 0)
    return [
        {"id": "C1", "name": "Evidence layer",
         "what": ("The bot side's research layer. It reads this platform's read-only routes and writes SHADOW "
                  "verdicts beside v7's decisions."),
         "why_not": ("It places no order and nothing reads its verdicts: no gate, no engine, no lot size. It "
                     "has no trades and no plans of its own, so it has no win rate. It is a notebook about "
                     "the sources above, not one more of them."),
         "stored": "this platform stores no row of it"},
        {"id": "C2", "name": f"Real account {REAL_LOGIN}",
         "what": "Shyam's real-money MT5 account. Other expert advisers run there.",
         "why_not": ("Its EAs are not this system's: no card above sends anything to it, and this system does "
                     "not measure what trades there. It is not a seventh demo source and its results are "
                     "not compared with any card on this page. One EA does post its own plans here — the NQ-EA "
                     "(GROUP S), which names its account mode as real on its rows; whether its account is this "
                     "login is not stated on them, and its card holds its own words about its plans, no money."),
         "stored": (f"{len(acc)} account row(s) and {int(rows or 0)} trade row(s) are stored here under this "
                    f"login — a count of rows, not a result" if acc else
                    "no account row for this login is stored on this platform")},
    ]


# ── the snapshot (off the request path) ──────────────────────────────

def compute(db: Session, v7_login: str | None = None, v18_login: str = V18_LOGIN) -> dict:
    """Everything on the page that changes only when a trade closes or the resolver sweeps."""
    from app.models.trading import LaneObservation as L
    from app.services.v7_view import status as v7_status

    hb_login = ((v7_status(db).get("account") or {}).get("login"))
    login_source = "set by the caller" if v7_login else (
        "the v7 heartbeat's account_login" if hb_login else
        "a configured label — the v7 heartbeat names no account login")
    v7_login = str(v7_login or hb_login or V7_LOGIN)
    v7_trades, v7_info = _account_trades(db, v7_login)
    v18_trades, v18_info = _account_trades(db, v18_login)
    v7_info["login_source"] = login_source
    v7_info["label_differs"] = bool(hb_login) and str(hb_login) != V7_LOGIN and login_source.startswith("the v7")
    v18_info["login_source"] = "a configured label, checked against the brain mirror's executor_account on each link"
    v18_info["label_differs"] = False
    orders, v7_cells = _v7_rows(db)
    v18_signals = _v18_signal_cells(db, [t["signal_row"] for t in v18_trades if t["signal_row"]])
    a = build_group_a(v7_trades, v7_info, v18_trades, v18_info, orders, v7_cells, v18_signals,
                      _mt5_sensor_rows(db))
    last_written = {e: _iso(ts) for e, ts in
                    db.query(L.engine, func.max(L.created_at)).filter(L.engine.notin_(V2_LANE_ENGINES))
                    .group_by(L.engine).all()}
    b = build_group_b([tuple(r) for r in _plan_rows(db)], _plans_proposed(db), last_written, _session_caller(db))
    # v5.230 — GROUP S, the signal senders (Pine v18, the MT5 EA sensor, the NQ-EA): what each SENT and what
    # became of it. Its own module and its own rule; it joins nothing above and adds to nothing above.
    from app.services import signal_senders as SS

    return {"rule": RULE, "join_rule": JOIN_RULE, "group_a": a["cards"], "ledgers": a["ledgers"],
            "group_b": b["cards"], "group_c": _group_c(db), "orders_seen": len(orders),
            "senders": a["senders"], "group_s": SS.compute(db)}


CARDS = S.get_or_create("source-cards", compute, ttl_s=TTL_S, warm_in_sweep=True)


# ── v5.220 — the sender of a trade, for `GET /api/v1/trades` ──────────
#
# The Terminal was asked to name the sender on v7's trades and could not: a v7 trade carries no stored
# signal link (0 of 121), and no `/api/v1` route serves v7's decision rows. This hands out, per trade row,
# what the read-time ticket join of this module already knows — append-only, nothing stored.
#
# ONE WORD PER FACT. A bare `sender: null` would have carried four facts, so the row also says which:
#   JOINED       a v7 decision row carries this ticket; `sender` is what that row says (a key the row
#                did not carry is null — e.g. a trade decided before v7 wrote a route)
#   NOT_JOINED   a trade of the covered account that no row names (or whose two keys disagree); see /sources
#   NOT_COVERED  a trade of another account — the join is v7's account only; the council's trades keep
#                their stored `signal_id`
#   NOT_LOADED   the join has not been computed yet (a deploy, a restart), or the trade is newer than the
#                last compute (ten minutes) — NOT a statement about the trade
SENDER_STATES = ("JOINED", "NOT_JOINED", "NOT_COVERED", "NOT_LOADED")


def sender_lookup(db: Session):
    """→ a function (account_login, ticket) → (sender | None, state). Never raises: a fault here must not
    take the trades route down, it reads NOT_LOADED."""
    try:
        snap = CARDS.cached(db)
    except Exception:                                # noqa: BLE001 — the route's old keys must still answer
        snap = None
    s = (snap or {}).get("senders") or {}
    login, joined, unjoined = str(s.get("login") or ""), s.get("joined") or {}, set(s.get("unjoined") or [])

    def look(account_login, ticket):
        if snap is None or not login:
            return None, "NOT_LOADED"
        if str(account_login or "") != login:
            return None, "NOT_COVERED"
        t = str(ticket or "").strip()
        if t and t in joined:
            return {**joined[t], "rule": JOIN_RULE}, "JOINED"
        if not t or t in unjoined:
            return None, "NOT_JOINED"
        return None, "NOT_LOADED"                    # a ticket the last compute has not seen yet

    return look


# ── the page (request time: only the clocks) ─────────────────────────

def _age_label(seconds) -> str:
    if seconds is None:
        return UNKNOWN
    s = int(max(0, seconds))
    if s < 120:
        return f"{s} s"
    if s < 7200:
        return f"{s // 60} min"
    if s < 172800:
        return f"{s / 3600:.1f} h"
    return f"{s // 86400} d"


def _day(iso) -> str:
    ts = _parse(iso)
    return ts.strftime("%d %b %Y") if ts else UNKNOWN


def _span(card: dict, now: datetime) -> None:
    first, last = _parse(card.get("first")), _parse(card.get("last"))
    card["first_label"], card["last_label"] = _day(card.get("first")), _day(card.get("last"))
    card["days_spanned"] = (last - first).days + 1 if first and last else None
    card["last_age"] = _age_label((now - last).total_seconds()) if last else UNKNOWN


def engine_state(card: dict, engines, arm) -> dict:
    """An engine behind `independent_bot`. Two facts, two words: is it REGISTERED at the gate (the
    heartbeat's list), and is it ARMED or DRY (the heartbeat's `engine_arm`, when the bot sends it).
    With no measured arm the page prints what was DECLARED — who, when — marked NOT MEASURED, and
    withdraws a declared pause if a decision row from the engine arrived after it."""
    engine = card.get("engine") or ""
    src = "the v7 heartbeat's independent_engines"
    if not isinstance(engines, list):
        return {"state": UNKNOWN, "state_from": src,
                "state_note": "the heartbeat does not list its independent engines"}
    listed = f"the heartbeat lists as registered: {', '.join(engines) or 'none'}"
    if engine not in engines:
        return {"state": "REFUSED BY THE GATE", "state_from": src, "state_note": listed}
    word = str(arm.get(engine) or "").strip().lower() if isinstance(arm, dict) else ""
    if word in ("armed", "live", "1", "true"):
        return {"state": "ARMED", "state_from": f"the v7 heartbeat's {ARM_KEY}", "state_note": listed}
    if word in ("dry", "paused", "0", "false"):
        return {"state": "PAUSED (DRY RUN)", "state_from": f"the v7 heartbeat's {ARM_KEY}",
                "state_note": listed + "; registered at the gate, and the engine itself runs dry and places nothing"}
    said = DECLARED_ARM.get(engine)
    if said is None:
        return {"state": REGISTERED_ONLY, "state_from": src,
                "state_note": listed + f"; whether the engine is armed or dry is not in the heartbeat ({ARM_KEY} absent)"}
    # a NEW ORDER after the pause contradicts it (a traded decision row); a row that only closes an old
    # position does not
    last_row = _parse((card.get("decisions") or {}).get("traded_last"))
    when = _parse(said["at"])
    if said["word"] == "PAUSED" and last_row is not None and when is not None and last_row > when:
        return {"state": UNKNOWN, "state_from": "a declaration the stored rows contradict",
                "state_note": (f"declared PAUSED on {when:%d %b %Y %H:%M} UTC, but this engine's decision row of "
                               f"{last_row:%d %b %Y %H:%M} UTC placed an order — a dry engine places nothing, so "
                               f"the declaration no longer holds")}
    return {"state": f"{said['word']} — DECLARED, NOT MEASURED",
            "state_from": f"{said['source']} — recorded {when:%d %b %Y %H:%M} UTC",
            "state_note": listed + f". The heartbeat says REGISTERED only; it does not report an engine's arm "
                                   f"({ARM_KEY} absent), so this word is a quotation and can be out of date"}


def pine_mirror_state(gate: dict) -> tuple[str, str]:
    """Card A4 once the gate says `pine`: (state, note) from the heartbeat's PULLBACK switch and pause.
    ARMED only when a LIST names Pine's sender. Nothing here is inferred from a trade, a clock or a document."""
    systems, pause = gate.get(PULLBACK_KEY, NOT_REPORTED), gate.get(PAUSE_KEY, NOT_REPORTED)
    head = "the heartbeat reports source_gate=pine"
    if isinstance(systems, str) and systems == NOT_REPORTED:
        return ("GATE OPEN — PULLBACK SWITCH NOT REPORTED",
                f"{head} and does not carry {PULLBACK_KEY}: whether v7 trades Pine's PULLBACK is not known — "
                "not OFF and not ARMED (a bot from before v7 6becc8f, 8 Dec 2026 15:11 UTC)")
    if not isinstance(systems, list):
        return ("GATE OPEN — PULLBACK SWITCH UNKNOWN",
                f"{head}, {PULLBACK_KEY}={systems!r}: the bot did not give a list, so the switch is not known")
    listed = sorted(str(s).upper() for s in systems)
    said = f"{head}, {PULLBACK_KEY}={listed}"
    if SENSOR_PINE.upper() not in listed:
        return ("GATE OPEN — PULLBACK OFF",
                said + (": v7 trades nobody's PULLBACK" if not listed else f": {SENSOR_PINE.upper()} is not among them")
                + " — the door is open and nothing of Pine's is taken through it")
    if isinstance(pause, str) and pause == NOT_REPORTED:
        return "ARMED", said + "; the heartbeat carries no `paused` key, so a pause is not known"
    if pause is True or str(pause).strip().lower() in ("true", "1", "yes"):
        return "ARMED — STOPPED BY v7's PAUSE", said + f", paused={pause!r}: the switch is on and v7's own pause stops it"
    return "ARMED", said + f", paused={pause!r}"


def gate_words(card: dict, gate: dict, brain: dict) -> dict:
    """STATE NOW. For a v7 door: the heartbeat's `source_gate`, inside its staleness window — ARMED or
    REFUSED BY THE GATE; anything but a fresh, named word is UNKNOWN. The brain's own executor is not
    behind the v7 heartbeat, so its card reads the brain's own status post and says so."""
    hb_age = _age_label(gate.get("age_s")) if gate.get("at") else "no heartbeat received"
    v7_hb = f"v7 heartbeat · {hb_age} old" if gate.get("at") else "v7 heartbeat · none received"
    slot, measured, mode = card["slot"], gate.get("state") == "MEASURED", gate.get("mode")
    engines = gate.get("independent_engines")
    if slot == "A1":
        b_age = f"{brain['age_min']} min" if brain.get("age_min") is not None else None
        state = {"RUNNING": "COUNCIL RUNNING", "PAUSED": "COUNCIL PAUSED"}.get(brain.get("state"), UNKNOWN)
        return {"state": state, "state_from": "the brain's own status post — the v7 heartbeat does not speak for the council's executor",
                "heartbeat": f"brain status post · {b_age} old" if b_age else "brain status post · none received",
                "state_note": brain.get("note", "")}
    if not measured:
        return {"state": UNKNOWN, "state_from": "the v7 heartbeat's source_gate", "heartbeat": v7_hb,
                "state_note": gate.get("note", "")}
    if slot == "A2":
        state = "ARMED" if mode == "council" else "REFUSED BY THE GATE"
    elif slot == "A4":
        if mode != "pine":
            state = "REFUSED BY THE GATE"
        else:                                     # 5.265 — the gate is open; the PULLBACK switch decides the word
            state, note = pine_mirror_state(gate)
            return {"state": state, "state_from": f"the v7 heartbeat's source_gate and {PULLBACK_KEY}",
                    "heartbeat": v7_hb, "state_note": note}
    elif card.get("route") == "independent_bot":
        return {**engine_state(card, engines, gate.get(ARM_KEY)), "heartbeat": v7_hb}
    elif slot == "A5":
        state = "HISTORY ONLY"
    else:                                         # A6 — a v7 cell of the MT5 sensor follows its route's word
        state = ("ARMED" if (card.get("route"), mode) in (("council_forward", "council"), ("pine_mirror", "pine"))
                 else "REFUSED BY THE GATE" if card.get("route") in ("council_forward", "pine_mirror") else UNKNOWN)
    note = {"A5": "a closed population: these rows predate the route field, so no door on the heartbeat is theirs"}.get(
        slot, f"the heartbeat reports source_gate={mode}")
    return {"state": state, "state_from": "the v7 heartbeat's source_gate", "heartbeat": v7_hb, "state_note": note}


def page(db: Session, now: datetime) -> dict:
    """The snapshot plus the clocks. A cold snapshot is COMPUTING — never a page of zeros."""
    from app.services.brain_status import latest_status
    from app.services.routes import gate_state

    snap = CARDS.cached(db)
    ctx = S.page_context(snap, CARDS.status(), TTL_S)
    from app.services.v7_view import status as v7_status

    gate = gate_state(db)
    if gate.get("state") == "MEASURED":           # the same fresh heartbeat, more of its keys; stale stays UNKNOWN
        hb = v7_status(db).get("payload") or {}
        gate = {**gate, ARM_KEY: hb.get(ARM_KEY), PULLBACK_KEY: hb.get(PULLBACK_KEY, NOT_REPORTED),
                PAUSE_KEY: hb.get(PAUSE_KEY, NOT_REPORTED)}
    out = {"rule": RULE, "join_rule": JOIN_RULE, "now": now, "gate": gate, "law": EVIDENCE_LAW,
           "ready": bool(ctx.get("snap_ready")), "snap_state": ctx.get("snap_state"),
           "snap_error": ctx.get("snap_error", ""), "snap_age": _age_label(ctx.get("snap_age_s")),
           "group_a": [], "group_b": [], "group_c": [], "ledgers": [], "autolive": AUTOLIVE_QUOTE,
           "lanelive": LANELIVE_QUOTE, "group_s": [], "senders_rule": "signal-senders-v1", "senders_fault": "",
           "senders_loaded": False}
    if snap is None:
        return out
    brain = latest_status(db)
    snap["group_a"] = [complete(c) for c in snap["group_a"]]
    snap["group_b"] = [complete(c) for c in snap["group_b"]]
    for card in snap["group_a"]:
        _span(card, now)
        card.update(gate_words(card, gate, brain))
        if card["slot"] == "A6":
            rows = card.get("sensor_rows") or {}
            last = _parse(rows.get("last"))
            if not rows.get("signals"):
                card.update({"state": "NEVER POSTED", "state_from": "this platform's own signal rows",
                             "state_note": "the MT5 EA sensor has never posted a row to this platform — "
                                           "the door exists and is silent",
                             "heartbeat": "no row from this sensor has ever arrived"})
            elif card.get("arm") != "v7":
                card.update({"state": "POSTED", "state_from": "this platform's own signal rows",
                             "state_note": f"{rows['signals']} row(s) posted by the sensor",
                             "heartbeat": f"last sensor row · {_age_label((now - last).total_seconds()) if last else UNKNOWN} old"})
        if card.get("decisions"):
            d = card["decisions"]
            d["refused_first_label"], d["refused_last_label"] = _day(d.get("refused_first")), _day(d.get("refused_last"))
    for card in snap["group_b"]:
        _span(card, now)
        written = _parse(card.get("last_written"))
        card.update({"state": PAPER, "state_from": "the platform's constitution — a lane places nothing, ever",
                     "state_note": "not behind the v7 heartbeat: no gate can arm a paper lane",
                     "heartbeat": ("no heartbeat — paper; its recorder last wrote a row "
                                   f"{_age_label((now - written).total_seconds())} ago" if written else
                                   "no heartbeat — paper; its recorder has written no row")})
        for s in card.get("symbols") or []:
            _span(s, now)
    for led in snap["ledgers"]:
        # the same rule as a card: every key the page reads exists, and what nobody gave is UNKNOWN
        led["account"] = {**ACCOUNT_SHAPE, **(led.get("account") or {})}
        for k, v in (("copies_set_aside", 0), ("comment_checks", {}), ("witness", None), ("unmatched", [])):
            led.setdefault(k, v)
        for t in led["unmatched"]:
            t["opened_label"], t["closed_label"] = _day(t.get("opened")), _day(t.get("closed"))
        led["cards"] = [{"id": c["id"], "technical": c["technical"], "trades": c["trades"], "extra": c["extra"]}
                        for c in snap["group_a"] if c.get("login") == led["login"] and c["arm"] == led["arm"]]
        led["in_cards"] = sum(c["trades"] for c in led["cards"])
    out.update({"group_a": snap["group_a"], "group_b": snap["group_b"], "group_c": snap["group_c"],
                "ledgers": snap["ledgers"], "orders_seen": snap.get("orders_seen")})
    # GROUP S. A snapshot computed before 5.230 has no such key: that is "not loaded yet", said so — never
    # an empty group that reads as "no sender has ever posted".
    from app.services import signal_senders as SS

    gs = snap.get("group_s")
    if isinstance(gs, dict):
        cards = [SS.complete(c) for c in gs.get("cards") or []]
        for card in cards:
            _span(card, now)
        out.update({"group_s": cards, "senders_fault": str(gs.get("fault") or ""), "senders_loaded": True,
                    "senders_rule": gs.get("rule") or out["senders_rule"]})
    return out
