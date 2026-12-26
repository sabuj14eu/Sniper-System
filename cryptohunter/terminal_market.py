"""CRYPTO HUNTER TERMINAL — the market overview (v5.301). A read model and nothing else.

Shyam, 26 Dec 2026: three layers ("Core Markets · Active Markets · Early Movers: detect unusual volume, volatility
and price acceleration") and "can get full market overview". Everything here is read from ONE stored thing: the
eligibility lists the scanner already writes (`ch_universe`: every USDT pair it considered, with the numbers that
admitted or excluded it, rebuilt every few hours). No new request to the exchange, no new table, nothing stored,
and no rule of the scanner reads this module.

WHAT IT SAYS
- every pair of the NEWEST list with the rule's own reason, word for word, and a LAYER label;
- EARLY MOVERS as MEASUREMENTS: a pair's 24 h volume, 24 h range and 24 h trade count against the MEDIAN of its own
  earlier stored lists, and the stored price against the list of about 24 hours earlier;
- an overview: BTC, the total stored volume, how many pairs are up and down, the share of volume, six short lists.

WHAT IT IS NOT
- NOT LIVE. A list is rebuilt every few hours; its age is printed, and a list older than twice that is STALE.
- NOT A SIGNAL and NOT A GATE. The layer line and the two display numbers below decide only what this screen
  labels and lists. They do not change which pair is scanned, and no entry, stop, target, score or verdict is here.
- NOT A RATIO FROM TWO POINTS. Fewer than `MIN_HISTORY` earlier lists with a stored number = no ratio, with the reason.
- NOT futures data. Funding, open interest, long/short accounts, liquidations and taker flow are not in this store;
  a fear-and-greed total would be a sum of untested weights. Both are named in `not_built` and left out.

THE NUMBERS, each written once, here:
- `CORE_MIN_QUOTE_VOLUME_24H` (500M USDT): the LABEL "CORE". It is the group the paper results of 26 Dec 2026
  separated (one falling market, almost only BTC and ETH: a hypothesis). A label for reading results, not a gate.
- `UNUSUAL_X` (3): a pair is listed as "unusual volume" at three times its own median or more. A DISPLAY
  threshold, UNTESTED.
- `LIST_MIN_QUOTE_VOLUME_24H` (1M USDT): a pair under it enters no list, so a dust pair cannot top one. A DISPLAY
  floor, UNTESTED, not a gate.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import median

from sqlalchemy import func
from sqlalchemy.orm import Session

from cryptohunter.clock import aware
from cryptohunter.models import ChUniverse
from cryptohunter.readmodel import rejection_key

RULE = "crypto_hunter-terminal-market-v1"
CORE, ACTIVE, NOT_SCANNED, EXCLUDED = "CORE", "ACTIVE", "NOT SCANNED", "EXCLUDED"
LAYERS = (CORE, ACTIVE, NOT_SCANNED, EXCLUDED)
CORE_MIN_QUOTE_VOLUME_24H = 500_000_000.0     # a LABEL for reading results, not a gate
UNUSUAL_X = 3.0                               # DISPLAY threshold, UNTESTED
LIST_MIN_QUOTE_VOLUME_24H = 1_000_000.0       # DISPLAY floor, UNTESTED, not a gate
MIN_HISTORY = 8                               # earlier lists with a stored number, or no ratio
LOOKBACK_DAYS = 30
COMPARE_H, COMPARE_TOL_H = 24.0, 4.0          # the price change: against the list nearest to 24 h earlier, 20 to 28 h
STALE_FACTOR = 2.0                            # a list older than twice its rebuild time is STALE
LIST_ROWS = (5, 10, 15)
LIST_ROWS_DEFAULT = 10
MAX_SNAPSHOTS = 150                           # the most earlier lists read (30 days at four a day is 120)
MAX_HISTORY_ROWS = 200_000                    # the most earlier rows read in the one pass
MAX_ROWS = 3000
# the rules of universe.py that exclude a pair BY NAME or BY EXCHANGE STATUS, as readmodel.rejection_key names them
NAME_RULES = ("stablecoin / fiat / wrapped twin", "tokenized stock", "leveraged token", "symbol on the exclusion list", "symbol outside Binance")
STATUS_RULES = ("status not TRADING", "spot trading not allowed")

LAYER_NOTE = ("CORE = admitted by the scanner's own rule AND a stored 24h quote volume of 500M USDT or more; ACTIVE = admitted below that. "
              "The 500M line is a LABEL for reading results, not a gate: it changes nothing that is scanned and hides no signal. "
              "NOT SCANNED = the scanner's rule did not admit the pair (its reason is printed word for word); EXCLUDED = left out by name or by exchange status.")
LIST_RULE = ("A pair enters a list only when the exchange status is TRADING, no name rule of the scanner excludes it (stablecoin / fiat / wrapped twin, "
             "leveraged token, tokenized stock, the exclusion list) and its stored 24h quote volume is 1M USDT or more. "
             "The 1M is a DISPLAY floor, UNTESTED, not a gate: it changes nothing that is scanned.")
UNUSUAL_NOTE = ("vol × = the pair's stored 24h quote volume divided by the MEDIAN of its own stored 24h volume in the earlier lists of the last 30 days. "
                "Listed as unusual at 3× or more with at least 8 earlier lists: a DISPLAY threshold, UNTESTED. A measurement, not a signal: no entry.")
NOT_LIVE = "a list rebuilt every {h:g} hours, not live"
NOT_BUILT = [
    "funding, open interest, long/short accounts, liquidations, taker flow: futures data this store does not hold (a new request to the exchange, not made without the owner's word)",
    "a fear-and-greed total: a sum of untested weights — not built, by the rule that gives Chart Read no total",
    "price acceleration: NOT AVAILABLE for a pair that is not scanned (no candles are stored for it); for a scanned pair the Details tab shows the stored closes",
]


# ── the rules (pure, each in one place) ─────────────────────────────────

def excluded_by(status: str | None, reason: str | None) -> str:
    """The name rule or status rule that left a pair out, read ONCE from the scanner's own stored reason; '' when
    none did. A status other than TRADING counts even when the reason is not recognised."""
    key = rejection_key(reason or "")
    if key in NAME_RULES or key in STATUS_RULES:
        return key
    return "status not TRADING" if (status or "") != "TRADING" else ""


def layer_of(admitted: bool, quote_volume_24h: float | None, status: str | None = "TRADING", reason: str | None = "") -> str:
    """THE layer rule. It reads `admitted`; it never decides it."""
    if admitted:
        return CORE if quote_volume_24h is not None and quote_volume_24h >= CORE_MIN_QUOTE_VOLUME_24H else ACTIVE
    return EXCLUDED if excluded_by(status, reason) else NOT_SCANNED


def listable(status: str | None, reason: str | None, quote_volume_24h: float | None) -> bool:
    """THE rule for the short lists and the breadth count (worded in LIST_RULE)."""
    if (status or "") != "TRADING" or excluded_by(status, reason):
        return False
    return quote_volume_24h is not None and quote_volume_24h >= LIST_MIN_QUOTE_VOLUME_24H


def ratio_to_own_median(value: float | None, earlier: list[float]) -> tuple[float | None, float | None, str]:
    """(ratio, median, why not). `earlier` = the pair's stored numbers in the earlier lists (None already left out)."""
    if value is None:
        return None, None, "no number stored in this list"
    if len(earlier) < MIN_HISTORY:
        return None, None, f"only {len(earlier)} earlier lists hold a number for this pair (at least {MIN_HISTORY} are needed)"
    med = median(earlier)
    if not med > 0:
        return None, med, "the pair's own median is 0"
    return round(value / med, 3), med, ""


def freshness(built_at: datetime | None, now: datetime, rebuilt_every_h: float) -> dict:
    if built_at is None:
        return {"state": "NO LIST", "age_h": None, "stale_after_h": rebuilt_every_h * STALE_FACTOR, "rebuilt_every_h": rebuilt_every_h}
    age = (aware(now) - aware(built_at)).total_seconds() / 3600
    limit = rebuilt_every_h * STALE_FACTOR
    return {"state": "STALE" if age > limit else "LIST", "age_h": round(age, 2), "stale_after_h": limit, "rebuilt_every_h": rebuilt_every_h}


def _pct(new: float | None, old: float | None) -> float | None:
    return None if new is None or old is None or not old > 0 else round((new - old) / old * 100, 3)


def _clamp_rows(n) -> int:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return LIST_ROWS_DEFAULT
    return n if n in LIST_ROWS else min(LIST_ROWS, key=lambda x: abs(x - n))


# ── the reading ─────────────────────────────────────────────────────────

def _newest(db: Session):
    r = db.query(ChUniverse.snapshot_id, ChUniverse.built_at, ChUniverse.rule, ChUniverse.rule_version).order_by(ChUniverse.built_at.desc(), ChUniverse.id.desc()).first()
    return (r[0], aware(r[1]), r[2], r[3]) if r else None


def _snapshot_block(new, now: datetime, rebuilt_every_h: float) -> dict:
    f = freshness(new[1] if new else None, now, rebuilt_every_h)
    words = NOT_LIVE.format(h=rebuilt_every_h)
    if new is None:
        note = "NO LIST — the scanner has stored no eligibility list yet"
    elif f["state"] == "STALE":
        note = f"STALE — the newest list is {f['age_h']:.1f} h old (more than {f['stale_after_h']:g} h): not the market now · {words}"
    else:
        note = f"list of {new[1]:%Y-%m-%d %H:%M}Z, {f['age_h']:.1f} h old · {words}"
    return {"snapshot_id": new[0] if new else None, "built_at": new[1].isoformat() if new else None, "built_by": new[2] if new else "",
            "rule_version": new[3] if new else "", "note": note, "not_live": words, "test_data": bool(new) and "@synthetic@" in (new[2] or ""), **f}


def layers(db: Session, now: datetime, rebuilt_every_h: float = 6.0) -> dict:
    """The small answer for Market Watch's tags: the layer of each ADMITTED pair of the newest list. Two queries."""
    new = _newest(db)
    out = {"rule": RULE, "as_of": aware(now).isoformat(), "snapshot": _snapshot_block(new, now, rebuilt_every_h), "layer_note": LAYER_NOTE,
           "core_min_quote_volume_24h": CORE_MIN_QUOTE_VOLUME_24H, "layers": {}}
    if new:
        for sym, qv, status, reason in (db.query(ChUniverse.symbol, ChUniverse.quote_volume_24h, ChUniverse.status, ChUniverse.reason)
                                        .filter(ChUniverse.snapshot_id == new[0], ChUniverse.admitted.is_(True)).all()):
            out["layers"][sym] = layer_of(True, qv, status, reason)
    return out


def market(db: Session, now: datetime, limit: int = 1000, layer: str = "", q: str = "", rows: int = LIST_ROWS_DEFAULT,
           rebuilt_every_h: float = 6.0) -> dict:
    """The newest list, every pair, with its layer and its measurements against the pair's own earlier lists, and
    the overview cards. FOUR queries whatever the number of pairs: the newest list's id, the earlier lists' ids, the
    newest rows, and ONE pass over the earlier rows."""
    now = aware(now)
    n_rows = _clamp_rows(rows)
    new = _newest(db)
    snap = _snapshot_block(new, now, rebuilt_every_h)
    out = {"rule": RULE, "as_of": now.isoformat(), "executable": False, "snapshot": snap, "layer_note": LAYER_NOTE, "list_rule": LIST_RULE,
           "unusual_note": UNUSUAL_NOTE, "not_built": list(NOT_BUILT),
           "numbers": {"core_min_quote_volume_24h": CORE_MIN_QUOTE_VOLUME_24H, "unusual_x": UNUSUAL_X, "list_min_quote_volume_24h": LIST_MIN_QUOTE_VOLUME_24H,
                       "min_history": MIN_HISTORY, "lookback_days": LOOKBACK_DAYS, "compare_h": COMPARE_H, "compare_tolerance_h": COMPARE_TOL_H,
                       "status": "the 500M line is a label; 3× and 1M are display numbers — all UNTESTED, none is a gate"},
           "counts": {**{k: 0 for k in LAYERS}, "UNUSUAL": 0, "total": 0}, "rows": [], "total": 0, "shown": 0, "history": None, "compare": None, "overview": None}
    if new is None:
        return out
    sid, built = new[0], new[1]

    # the earlier lists of the last 30 days, newest first, whole lists only
    snaps = (db.query(ChUniverse.snapshot_id, func.max(ChUniverse.built_at), func.count(ChUniverse.id))
             .filter(ChUniverse.built_at >= built - timedelta(days=LOOKBACK_DAYS), ChUniverse.built_at <= built)
             .group_by(ChUniverse.snapshot_id).order_by(func.max(ChUniverse.built_at).desc()).limit(MAX_SNAPSHOTS + 2).all())
    earlier = [(s, aware(b), n) for s, b, n in snaps if s != sid and aware(b) < built]
    cut = []
    if len(earlier) > MAX_SNAPSHOTS:
        cut.append(f"more than {MAX_SNAPSHOTS} earlier lists lie in the last {LOOKBACK_DAYS} days: only the newest {MAX_SNAPSHOTS} were read")
        earlier = earlier[:MAX_SNAPSHOTS]
    keep, total_rows = [], 0
    for s, b, n in earlier:
        if total_rows + n > MAX_HISTORY_ROWS:
            cut.append(f"the read stops at {MAX_HISTORY_ROWS} earlier rows: lists older than {b:%Y-%m-%d %H:%M}Z were not read")
            break
        keep.append((s, b))
        total_rows += n
    when = dict(keep)

    cur = (db.query(ChUniverse.symbol, ChUniverse.base, ChUniverse.status, ChUniverse.last_price, ChUniverse.quote_volume_24h, ChUniverse.n_trades_24h,
                    ChUniverse.spread_bps, ChUniverse.volatility_24h_pct, ChUniverse.history_days, ChUniverse.data_quality, ChUniverse.admitted, ChUniverse.reason)
           .filter(ChUniverse.snapshot_id == sid).all())

    # the comparison list: the earlier one nearest to 24 h before, or none
    target = built - timedelta(hours=COMPARE_H)
    near = min(keep, key=lambda x: abs((x[1] - target).total_seconds())) if keep else None
    if near is not None and abs((near[1] - target).total_seconds()) > COMPARE_TOL_H * 3600:
        near = None
    if near is None:
        compare = {"available": False, "snapshot_id": None, "built_at": None, "hours": None,
                   "why": ("NOT AVAILABLE — no earlier list is stored" if not keep else
                           f"NOT AVAILABLE — no stored list lies {COMPARE_H - COMPARE_TOL_H:g} to {COMPARE_H + COMPARE_TOL_H:g} hours before this one")}
    else:
        compare = {"available": True, "snapshot_id": near[0], "built_at": near[1].isoformat(), "hours": round((built - near[1]).total_seconds() / 3600, 2), "why": ""}

    # ONE pass over the earlier rows
    hist_v: dict[str, list[float]] = {}
    hist_r: dict[str, list[float]] = {}
    hist_t: dict[str, list[float]] = {}
    then: dict[str, tuple] = {}
    if keep:
        for sym, s, st, qv, rng, nt, lp in (db.query(ChUniverse.symbol, ChUniverse.snapshot_id, ChUniverse.status, ChUniverse.quote_volume_24h,
                                                     ChUniverse.volatility_24h_pct, ChUniverse.n_trades_24h, ChUniverse.last_price)
                                            .filter(ChUniverse.snapshot_id.in_([k[0] for k in keep])).all()):
            if qv is not None:
                hist_v.setdefault(sym, []).append(qv)
            if rng is not None:
                hist_r.setdefault(sym, []).append(rng)
            if nt is not None:
                hist_t.setdefault(sym, []).append(float(nt))
            if near is not None and s == near[0]:
                then[sym] = (lp, qv, st)
    out["history"] = {"earlier_lists": len(keep), "earlier_rows": total_rows, "oldest": min(when.values()).isoformat() if when else None,
                      "lookback_days": LOOKBACK_DAYS, "min_history": MIN_HISTORY, "cut": cut,
                      "note": "each stored 24h number is the exchange's rolling 24 hours at the moment a list was built; lists a few hours apart overlap"}
    out["compare"] = compare

    table = []
    for sym, base, status, last, qv, nt, spread, rng, hist_days, dq, admitted, reason in cur:
        lay = layer_of(bool(admitted), qv, status, reason)
        vol_x, vol_med, vol_why = ratio_to_own_median(qv, hist_v.get(sym, []))
        range_x, _, range_why = ratio_to_own_median(rng, hist_r.get(sym, []))
        trades_x, _, trades_why = ratio_to_own_median(float(nt) if nt is not None else None, hist_t.get(sym, []))
        chg, chg_why = None, ""
        if near is None:
            chg_why = compare["why"]
        elif sym not in then or then[sym][0] is None:
            chg_why = "NOT AVAILABLE — no stored price for this pair in the list of " + near[1].strftime("%Y-%m-%d %H:%M") + "Z"
        elif last is None:
            chg_why = "NOT AVAILABLE — no stored price in this list"
        else:
            chg = _pct(last, then[sym][0])
            if chg is None:
                chg_why = "NOT AVAILABLE — the earlier stored price is not above 0"
        can_list = listable(status, reason, qv)
        why = {k: v for k, v in (("vol_x", vol_why), ("range_x", range_why), ("trades_x", trades_why), ("chg_24h_pct", chg_why)) if v}
        table.append({"symbol": sym, "base": base, "status": status, "layer": lay, "admitted": bool(admitted), "reason": reason or "",
                      "excluded_by": excluded_by(status, reason) if not admitted else "", "last": last, "quote_volume_24h": qv, "n_trades_24h": nt,
                      "spread_bps": spread, "range_24h_pct": rng, "history_days": hist_days, "data_quality": dq,
                      "vol_x": vol_x, "vol_median": vol_med, "vol_n": len(hist_v.get(sym, [])), "range_x": range_x, "trades_x": trades_x,
                      "chg_24h_pct": chg, "listable": can_list, "unusual": bool(can_list and vol_x is not None and vol_x >= UNUSUAL_X), "why": why})
    order = {k: i for i, k in enumerate(LAYERS)}
    table.sort(key=lambda r: (order[r["layer"]], -(r["quote_volume_24h"] or 0.0), r["symbol"]))
    for r in table:
        out["counts"][r["layer"]] += 1
        out["counts"]["UNUSUAL"] += 1 if r["unusual"] else 0
    out["counts"]["total"] = len(table)
    out["overview"] = _overview(table, then, built, compare, snap, n_rows)

    want, text = (layer or "").strip().upper(), (q or "").strip().upper()[:24]
    shown = [r for r in table if (not want or want == "ALL" or r["layer"] == want or (want == "UNUSUAL" and r["unusual"]) or (want == "SCANNED" and r["admitted"]))
             and (not text or text in r["symbol"])]
    limit = max(1, min(int(limit or 1), MAX_ROWS))
    out["total"], out["shown"], out["rows"] = len(shown), min(len(shown), limit), shown[:limit]
    return out


def _overview(table: list[dict], then: dict, built: datetime, compare: dict, snap: dict, n_rows: int) -> dict:
    """The cards. Every number is from the newest list; a change is against the comparison list or NOT AVAILABLE."""
    cards_at = {"list": built.isoformat(), "compared_with": compare["built_at"], "compare_hours": compare["hours"], "state": snap["state"], "not_live": snap["not_live"]}
    na = compare["why"]
    by = {r["symbol"]: r for r in table}

    def tag(r: dict, **extra) -> dict:
        return {"symbol": r["symbol"], "layer": r["layer"], "admitted": r["admitted"], "reason": "" if r["admitted"] else r["reason"], "last": r["last"],
                "quote_volume_24h": r["quote_volume_24h"], "chg_24h_pct": r["chg_24h_pct"], **extra}

    # 1 — header
    btc = by.get("BTCUSDT")
    head_btc = {"symbol": "BTCUSDT", "last": btc["last"] if btc else None, "chg_24h_pct": btc["chg_24h_pct"] if btc else None,
                "why": "" if (btc and btc["chg_24h_pct"] is not None) else ("NOT AVAILABLE — BTCUSDT is not in this list" if not btc else btc["why"].get("chg_24h_pct", na))}
    with_vol = [r for r in table if r["status"] == "TRADING" and r["quote_volume_24h"] is not None]
    total_now = sum(r["quote_volume_24h"] for r in with_vol)
    total_then, n_then = None, 0
    if compare["available"]:
        vals = [v[1] for v in then.values() if v[2] == "TRADING" and v[1] is not None]
        total_then, n_then = (sum(vals), len(vals)) if vals else (None, 0)
    volume = {"total_quote_volume_24h": total_now, "pairs": len(with_vol), "then": total_then, "pairs_then": n_then, "chg_pct": _pct(total_now, total_then),
              "why": "" if total_then is not None else (na or "NOT AVAILABLE — the comparison list stores no volume"),
              "note": "the sum over pairs with exchange status TRADING that this list stores a volume for; a pair excluded by name carries no stored volume and is not in the sum"}
    in_lists = [r for r in table if r["listable"]]
    moved = [r for r in in_lists if r["chg_24h_pct"] is not None]
    chgs = [r["chg_24h_pct"] for r in moved]
    breadth = {"up": sum(1 for c in chgs if c > 0), "down": sum(1 for c in chgs if c < 0), "unchanged": sum(1 for c in chgs if c == 0),
               "compared": len(chgs), "not_compared": len(in_lists) - len(chgs), "average_pct": round(sum(chgs) / len(chgs), 3) if chgs else None,
               "median_pct": round(median(chgs), 3) if chgs else None, "why": "" if chgs else (na or "NOT AVAILABLE — no pair has a stored price in both lists"),
               "note": "pairs that pass the list rule, by the stored price against the comparison list"}

    # 2 — share of the same total
    def share(sym: str):
        r = by.get(sym)
        v = r["quote_volume_24h"] if (r and r["status"] == "TRADING") else None
        return None if v is None or not total_now > 0 else round(v / total_now * 100, 2)

    sb, se = share("BTCUSDT"), share("ETHUSDT")
    shares = {"btc_pct": sb, "eth_pct": se, "others_pct": None if not total_now > 0 else round(100 - (sb or 0.0) - (se or 0.0), 2),
              "of": total_now, "note": "share of the total above (stored 24h quote volume, USDT pairs on Binance spot)"}

    # 3 — the short lists
    def top(rows: list[dict], key: str, reverse: bool = True, extra: tuple = ()) -> list[dict]:
        rows = sorted(rows, key=lambda r: (-r[key] if reverse else r[key], r["symbol"]))[:n_rows]
        return [tag(r, **{k: r[k] for k in extra}) for r in rows]

    lists = {
        "gainers": {"title": "Top gainers", "value": "chg_24h_pct", "basis": "stored price against the comparison list (about 24 hours)", "why": "" if moved else na,
                    "rows": top([r for r in moved if r["chg_24h_pct"] > 0], "chg_24h_pct")},
        "losers": {"title": "Top losers", "value": "chg_24h_pct", "basis": "stored price against the comparison list (about 24 hours)", "why": "" if moved else na,
                   "rows": top([r for r in moved if r["chg_24h_pct"] < 0], "chg_24h_pct", reverse=False)},
        "volume": {"title": "Volume leaders", "value": "quote_volume_24h", "basis": "stored 24h quote volume (USDT)", "why": "",
                   "rows": top(in_lists, "quote_volume_24h")},
        "volatile": {"title": "Most volatile", "value": "range_24h_pct", "basis": "the 24h range (high − low) / last of the exchange's 24h ticker — not a 5-minute measure", "why": "",
                     "rows": top([r for r in in_lists if r["range_24h_pct"] is not None], "range_24h_pct", extra=("range_24h_pct",))},
        "unusual": {"title": "Unusual volume", "value": "vol_x", "basis": f"24h volume at {UNUSUAL_X:g}× the pair's own median or more (at least {MIN_HISTORY} earlier lists) — display threshold, UNTESTED", "why": "",
                    "rows": top([r for r in in_lists if r["unusual"]], "vol_x", extra=("vol_x", "vol_n"))},
        "trades": {"title": "Trade surge", "value": "trades_x", "basis": f"24h trade count above the pair's own median (at least {MIN_HISTORY} earlier lists), largest ratio first", "why": "",
                   "rows": top([r for r in in_lists if r["trades_x"] is not None and r["trades_x"] > 1], "trades_x", extra=("trades_x", "n_trades_24h"))},
    }
    for v in lists.values():
        v.update(cards_at)
    return {"at": cards_at, "rows": n_rows, "rows_choices": list(LIST_ROWS), "btc": head_btc, "volume": volume, "breadth": breadth, "share": shares,
            "lists": lists, "list_rule": LIST_RULE, "listable": len(in_lists),
            "note": "measurements read from the scanner's stored lists — not a signal, not live, no entry"}
