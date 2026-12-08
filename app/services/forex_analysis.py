"""💱 FOREX ANALYSIS — the NRTR forex EA as a DATA WITNESS (v5.115,
rule `forex-analysis-v1`).

Shyam, 2026-10-08: "you did not update forex, metal and crypto page".
`NRTR_QML_ForexScalper.mq5` (the forex EA built on the metal engine with
its own asset layer — currency strength, oil / gold / bond / DXY
witnesses, the MT5 calendar news guard, home sessions, session tilt,
smart exit, a portfolio cap with same-currency exposure; on the
Windows box, DEMO or LIVE by its own `account_mode`, 5.264) POSTs the same snapshot the metal EA sends — plus
`asset_class: forex`, `pair_class: MAJOR | CROSS | EXOTIC`, `base`,
`quote`, `pip`, the class profile and a `strength` block — to
`POST /webhooks/forex/telemetry`. Stored VERBATIM in the same
`metal_telemetry` table under the canonical six-letter pair (EURUSD,
GBPJPY …) and rule `forex-analysis-v1`; the metal, crypto and forex
namespaces never meet, and each door refuses the other two asset
classes rather than reinterpreting them.

Everything that makes the metal page safe applies unchanged, because
this module IS the metal read model with a different canonical symbol
and two extra sections (PAIR PROFILE, CURRENCY STRENGTH): not a signal,
not a gate, not a threshold, not cross-asset (a EURUSD snapshot says
nothing about GBPUSD; the EA's own strength and witness readings are
shown as the EA's words, never used by the platform). Freshness, the
two clocks and the account-mode flag are `metal_analysis.quality`, untouched.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.trading import MetalTelemetry
from app.services.market_time import aware
from app.services.metal_analysis import (
    UNKNOWN,
    _rows,
    _sec,
    check_envelope,
    count_rows,
    latest_row,
    store_row,
    swing_cards,
    view,
)

RULE = "forex-analysis-v1"
SOURCE = "NRTR_QML_ForexScalper"
MAJORS = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD")   # always shown as tabs, reporting or not
# ISO currency codes a pair may be made of — an explicit list, never a guess; metals and coins are not in it
_CURRENCIES = frozenset((
    "USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "TRY", "ZAR",
    "MXN", "SGD", "HKD", "CNH", "CNY", "THB", "ILS", "RUB", "INR", "KRW", "BRL", "CLP", "COP", "RON", "ISK", "IDR",
    "MYR", "PHP", "TWD", "SAR", "AED", "KWD",
))


def canonical_pair(payload: dict) -> str:
    """EURUSD | GBPJPY | … | '' — the EA's own `base` + `quote` words when
    both are ISO currencies, else the first six letters of the broker
    symbol after any prefix (#EURUSD.m -> EURUSD, mGBPJPY -> GBPJPY)
    when both halves are ISO currencies. Only an `asset_class: forex`
    snapshot is accepted: a metal, a coin or an unlabelled body is ''
    and the door refuses it. Never a guess."""
    if str(payload.get("asset_class") or "").lower() != "forex":
        return ""
    base, quote = str(payload.get("base") or "").upper(), str(payload.get("quote") or "").upper()
    if base in _CURRENCIES and quote in _CURRENCIES and base != quote:
        return base + quote
    letters = "".join(ch for ch in str(payload.get("symbol") or "").upper() if ch.isalpha())   # #EUR/USD.m -> EURUSDM
    for i in range(0, max(0, len(letters) - 5)):
        b, q = letters[i:i + 3], letters[i + 3:i + 6]
        if b in _CURRENCIES and q in _CURRENCIES and b != q:
            return b + q
    return ""


def store(db: Session, payload: dict, received_at: datetime) -> dict:
    """The forex door: the shared envelope checks, then the pair namespace."""
    check_envelope(payload)
    symbol = canonical_pair(payload)
    if not symbol:
        raise ValueError("symbol must be a forex snapshot (asset_class: forex with base / quote ISO currencies or a <BASE><QUOTE> symbol)")
    return store_row(db, payload, received_at, symbol, RULE)


def symbols_reporting(db: Session) -> list[str]:
    """Every pair that has ever reported under the forex rule, the USD
    majors first (whether or not they have reported), then the rest."""
    seen = {r[0] for r in db.query(MetalTelemetry.symbol).filter(MetalTelemetry.rule == RULE).distinct().all()}
    return list(MAJORS) + sorted(s for s in seen if s not in MAJORS)


def _grade_word(v) -> str:
    try:
        g = int(v)
    except (TypeError, ValueError):
        return UNKNOWN
    return {0: "0 - flat (no vote)", 1: "1 - weak (votes 1)", 2: "2 - strong (votes 2)"}.get(g, str(g))


def pair_section(p: dict) -> dict:
    """PAIR PROFILE — the class the EA gave this pair and the profile it
    applies to itself (risk x <= 1, buffers x >= 1, spread cap in ATR,
    radar / scalp permission). UNKNOWN when the EA did not send it."""
    return {"key": "pair", "title": "PAIR PROFILE (forex EA)",
            "note": "the class profile the EA applies to ITSELF for this pair — observed, never a platform rule",
            "rows": _rows([("pair class", _sec(p, "pair_class")), ("base / quote", f"{_sec(p, 'base')} / {_sec(p, 'quote')}"),
                           ("pip", _sec(p, "pip")), ("specialist profile on", _sec(p, "specialist")),
                           ("risk multiplier", _sec(p, "prof_risk", "x")), ("SL buffer multiplier", _sec(p, "prof_buf", "x")),
                           ("min impulse multiplier", _sec(p, "prof_imp", "x")), ("spread cap", _sec(p, "prof_spread_atr", " x ATR(M5)")),
                           ("radar (breakout) plans", _sec(p, "prof_radar")), ("M1 scalps", _sec(p, "prof_scalp"))])}


def strength_section(p: dict) -> dict:
    """CURRENCY STRENGTH — the EA's own reading of each currency against
    the basket (ATR units over its window, from the broker's USD majors),
    its base-minus-quote difference and the grade it votes with. The
    EA's numbers, repeated; the platform ranks nothing by them."""
    st = p.get("strength") if isinstance(p.get("strength"), dict) else {}
    basket = st.get("basket") if isinstance(st.get("basket"), dict) else None
    if basket is None:
        basket_rows = [("basket", UNKNOWN)]
    elif not basket:
        basket_rows = [("basket", "none - no major answered")]
    else:
        basket_rows = [(f"  {k}", _sec(basket, k)) for k in sorted(basket)]
    return {"key": "strength", "title": "CURRENCY STRENGTH (forex EA)",
            "note": "each currency against the basket in ATR units, read by the EA from its broker's USD majors — its reading, shown, not a platform bias",
            "rows": _rows([("reading ok", _sec(st, "ok")), ("base strength", _sec(st, "base")), ("quote strength", _sec(st, "quote")),
                           ("base - quote", _sec(st, "diff")), ("grade (EA)", _grade_word(st.get("grade")) if "grade" in st else UNKNOWN),
                           ("majors read / bars", f"{_sec(st, 'pairs')} / {_sec(st, 'bars')}")] + basket_rows)}


def view_forex(row: MetalTelemetry | None, symbol: str, now: datetime) -> dict:
    v = view(row, symbol, now)
    p = (row.payload if row is not None and isinstance(row.payload, dict) else {}) or {}
    v["rule"] = RULE
    v["source"] = SOURCE
    v["sections"] = [pair_section(p), strength_section(p)] + v["sections"]
    return v


def board(db: Session, selected: str = "", now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    symbols = symbols_reporting(db)
    selected = selected.upper() if selected.upper() in symbols else symbols[0]
    views = {s: view_forex(latest_row(db, s), s, now) for s in symbols}
    acct = views[selected]["account"]            # 5.264: the account is what the newest snapshot says it is
    return {"rule": RULE, "label": acct["label"], "account": acct, "source": SOURCE, "symbols": symbols,
            "selected": selected,
            "view": views[selected], "views": views,
            "counts": {s: count_rows(db, s) for s in symbols}, "now": now,
            "swing_cards": swing_cards(db, now),
            "title": "💱 FOREX ANALYSIS", "path": "/forex", "door": "/webhooks/forex/telemetry",
            "witness": f"The NRTR forex EA (any currency pair) on {acct['on']}",
            "tabs": [{"symbol": s, "label": f"{(views[s]['broker_symbol'] or s)} · {s}"} for s in symbols],
            "authority": (f"{acct['whose']} own observed state, stored verbatim and displayed — it creates, confirms and "
                          "modifies nothing: no signal, no level, no gate, no threshold; the lanes, council, planner "
                          "and executor never read it, and a pair's snapshot says nothing about any other pair")}
