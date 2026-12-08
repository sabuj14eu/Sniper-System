"""🪙 CRYPTO ANALYSIS — the NRTR crypto EA as a DATA WITNESS (v5.107,
rule `crypto-analysis-v1`).

Shyam, 2026-10-03, after the metal page: "you need to make another 4 page
for BTC, ETH, LTCUSD and any best altcoin". One page, every coin that
reports as a tab: `NRTR_QML_CryptoScalper.mq5` (the metal EA's derived
twin, on the Windows box; DEMO or LIVE is its own `account_mode`, 5.264) POSTs the same snapshot the metal EA
sends — plus `asset_class: crypto` and `coin: BTC | ETH | LTC | ALT` —
to `POST /webhooks/crypto/telemetry`. Stored VERBATIM in the same
`metal_telemetry` table under a canonical coin ticker (BTC, ETH, LTC,
XRP, SOL …) and rule `crypto-analysis-v1`; the metal namespace (GOLD /
SILVER) and the crypto namespace never meet, and each door refuses the
other's asset class rather than reinterpreting it.

Everything that makes the metal page safe applies unchanged, because
this module IS the metal read model with a different canonical symbol
and one extra section (COIN PROFILE / BTC LEAD): not a signal, not a
gate, not a threshold, not cross-asset (a BTC snapshot says nothing
about ETH, and the EA's own BTC-lead reading is shown as the EA's word,
never used by the platform). Freshness, the two clocks and the account-mode
flag are `metal_analysis.quality`, untouched.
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

RULE = "crypto-analysis-v1"
SOURCE = "NRTR_QML_CryptoScalper"
MAJORS = ("BTC", "ETH", "LTC")           # always shown as tabs, reporting or not
_QUOTES = ("USDT", "USDC", "BUSD", "USD")
# tickers that are not coins however the body is labelled: fiat and the metals (an explicit list, never a guess)
_NOT_A_COIN = {"EUR", "GBP", "JPY", "CHF", "AUD", "CAD", "NZD", "USD", "XAU", "XAG", "GOLD", "SILVER", "XPT", "XPD"}


def canonical_crypto(payload: dict) -> str:
    """BTC | ETH | LTC | <ticker> | '' — the EA's own `coin` word for the
    majors, else the ticker spelled in the broker symbol (#XRPUSD.m ->
    XRP, SOLUSDT -> SOL). Only an `asset_class: crypto` snapshot is
    accepted: a metal, a forex pair or an unlabelled body is '' and the
    door refuses it. Never a guess."""
    if str(payload.get("asset_class") or "").lower() != "crypto":
        return ""
    coin = str(payload.get("coin") or "").upper()
    if coin in MAJORS:
        return coin
    s = str(payload.get("symbol") or "").upper()
    a = 0
    while a < len(s) and not s[a].isalpha():
        a += 1
    body = s[a:]
    for q in _QUOTES:
        i = body.find(q)
        if i > 0:
            ticker = body[:i]
            if ticker.isalpha() and 2 <= len(ticker) <= 8 and ticker not in _NOT_A_COIN:
                return ticker
    return ""


def store(db: Session, payload: dict, received_at: datetime) -> dict:
    """The crypto door: the shared envelope checks, then the coin namespace."""
    check_envelope(payload)
    symbol = canonical_crypto(payload)
    if not symbol:
        raise ValueError("symbol must be a crypto snapshot (asset_class: crypto with coin BTC / ETH / LTC / ALT and a <COIN>USD symbol)")
    return store_row(db, payload, received_at, symbol, RULE)


def symbols_reporting(db: Session) -> list[str]:
    """Every coin that has ever reported under the crypto rule, majors
    first (whether or not they have reported), then the rest by name."""
    seen = {r[0] for r in db.query(MetalTelemetry.symbol).filter(MetalTelemetry.rule == RULE).distinct().all()}
    return list(MAJORS) + sorted(s for s in seen if s not in MAJORS)


def _lead_text(p: dict) -> str:
    sym = p.get("lead_symbol")
    if sym is None:
        return UNKNOWN
    if sym == "":
        return "none (BTC itself, or no BTC symbol at the broker)"
    d = str(p.get("lead_dir") or "")
    return f"{sym} · M15 NRTR {d or 'NO DATA - no lead filter'} (the EA's reading; the platform does not use it)"


def coin_section(p: dict) -> dict:
    """COIN PROFILE / BTC LEAD — the specialist layer the crypto EA applies
    to itself (risk x <= 1, buffers x >= 1, spread cap in ATR, radar
    permission, BTC-lead reading). UNKNOWN on EA 1.1.2 and older, which
    sent only `coin`."""
    return {"key": "coin", "title": "COIN PROFILE / BTC LEAD (crypto EA)",
            "note": "the class profile the EA applies to ITSELF and its BTC-lead read — observed, never a platform rule",
            "rows": _rows([("coin class", _sec(p, "coin")), ("specialist profile on", _sec(p, "specialist")),
                           ("risk multiplier", _sec(p, "prof_risk", "x")), ("SL buffer multiplier", _sec(p, "prof_buf", "x")),
                           ("min impulse multiplier", _sec(p, "prof_imp", "x")), ("spread cap", _sec(p, "prof_spread_atr", " x ATR(M5)")),
                           ("radar (breakout) plans", _sec(p, "prof_radar")), ("BTC lead", _lead_text(p))])}


def view_crypto(row: MetalTelemetry | None, symbol: str, now: datetime) -> dict:
    v = view(row, symbol, now)
    p = (row.payload if row is not None and isinstance(row.payload, dict) else {}) or {}
    v["rule"] = RULE
    v["source"] = SOURCE
    v["sections"] = [coin_section(p)] + v["sections"]
    return v


def board(db: Session, selected: str = "", now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    symbols = symbols_reporting(db)
    selected = selected.upper() if selected.upper() in symbols else symbols[0]
    views = {s: view_crypto(latest_row(db, s), s, now) for s in symbols}
    acct = views[selected]["account"]            # 5.264: the account is what the newest snapshot says it is
    return {"rule": RULE, "label": acct["label"], "account": acct, "source": SOURCE, "symbols": symbols,
            "selected": selected,
            "view": views[selected], "views": views,
            "counts": {s: count_rows(db, s) for s in symbols}, "now": now,
            "swing_cards": swing_cards(db, now),
            "title": "🪙 CRYPTO ANALYSIS", "path": "/crypto", "door": "/webhooks/crypto/telemetry",
            "witness": f"The NRTR crypto EA (BTC / ETH / LTC / altcoins) on {acct['on']}",
            "tabs": [{"symbol": s, "label": f"{(views[s]['broker_symbol'] or (s + 'USD'))} · {s}"} for s in symbols],
            "authority": (f"{acct['whose']} own observed state, stored verbatim and displayed — it creates, confirms and "
                          "modifies nothing: no signal, no level, no gate, no threshold; the lanes, council, planner "
                          "and executor never read it, and a coin's snapshot says nothing about any other coin")}
