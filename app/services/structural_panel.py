"""📐 STRUCTURAL PANEL (v5.86, Shyam 2026-09-22, rule `structural-panel-v1`).

"This is my Pine. I want something like this — this page is for trade."
The TradingView STRUCTURAL BRAIN box, re-read by the platform from its own
closed candles, every minute, for every tracked asset: BOTH sides of the
structural range as pending limit orders, the breakout stop orders, the
distance from price, an estimated lot size, and the gate word per side.

THE ARITHMETIC IS PINE'S, TRANSCRIBED AND DISCLOSED (v18.6 pending box):
    range  hi / lo   = the lane's structural high / low (desk.tf_candidate:
                       closed 15m bars, 12-bar window for the scalp lane)
    FORMING          = (hi − lo) < MIN_RANGE_ATR × ATR  (Pine pendInvalid)
    SELL LMT  entry  = hi − pipZone      SL = hi + ATR×1.5 (+0.05 ATR buffer)
              TP1    = hi − 0.5×range (+0.10 ATR pull-in)   TP2 = lo (+0.10 ATR)
    BUY LMT   entry  = lo + pipZone      SL = lo − ATR×1.5 (−0.05 ATR buffer)
              TP1    = lo + 0.5×range (−0.10 ATR pull-in)   TP2 = hi (−0.10 ATR)
    Lots (est)       = (balance × risk% / 100) / |entry − SL|   — Pine's
                       estimate assumes $1 per price point per lot; labelled
                       EST, never a sizing instruction
    R:R (ladder)     = |TP2 − entry| / |entry − SL|, one decimal
    STOP ORDERS      BUY STOP trigger = hi + pipZone · SELL STOP trigger = lo − pipZone
                     (Pine v18.6 shows triggers only; the ATR ladder beside them
                     is the validated v7 design: stop 1.5 ATR, TP 1.0 / 1.8 ATR)
    RANGE BROKEN     close beyond the range edge · LIMIT BELOW/ABOVE MKT: price
                     already past the limit entry (Pine's own two warnings)

WHAT THE PLATFORM ADDS, AND KEEPS APART: a GATE WORD per side from the
existing deterministic gates (candles LIVE, structure with the side, no
validated-bias conflict, news ≠ HIGH) — VALID / WATCH with the failing
gate named — and the desk's distance vocabulary. Pine stays the sensor;
this is the platform's own read of the same idea beside it. Nothing here
places, sizes or sends.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.user import utcnow
from app.services.instrument_specs import size_lots, specs_for
from app.services.precision import px, px_round

RULE = "structural-panel-v1"
ATR_SL_MULT = 1.5          # Pine atrMult default — the validated 1.5×ATR stop
TP_BUF_ATR = 0.10          # Pine tpBufAtr
SL_BUF_ATR = 0.05          # Pine slBufAtr
MIN_RANGE_ATR = 1.0        # Pine pendInvalid threshold
STOP_TP1_ATR, STOP_TP2_ATR = 1.0, 1.8   # validated v7 ladder (CLAUDE.md evidence)
PIP_ZONE = {"GOLD": 1.0, "SILVER": 0.10, "EURUSD": 0.0010, "USDJPY": 0.10, "DXY": 0.10,
            "OIL": 0.10, "US30": 10.0}            # Pine's per-symbol buffers (lines 465-479)
PIP_ZONE_DEFAULT = 0.15
# v5.93 — value of a 1.00 price move per 1.0 lot, standard metal CFD contract sizes
# (GOLD 100 oz, SILVER 5000 oz). Disclosed on the row; VERIFY in MT5's symbol specification.
# v5.98 — CONTRACT SIZES ARE WITNESSED, NEVER REMEMBERED. The constant that
# stood here (GOLD 100, SILVER 5000) was wrong for SILVER on the broker's
# own specification (XAGUSD 1000 on ICMarketsEU-Demo, read by the bot
# session 2026-09-23): a five-times lot error. Lots (real) now reads
# `instrument_specs` (services/instrument_specs.py) and refuses a symbol
# with no row.
LANE_KEY = "scalp"                                # 15m · 12-bar window · fastest decay
PANEL_RISK_PCT = 1.0                              # Pine "Risk Per Trade (%)" default; a setting, disclosed
# v5.97 — the panels the trade page always renders (explicit user decision,
# 2026-09-23: "gold, silver and usa100 keep how was"); every other tracked
# asset renders on request (?focus=SYM) so a slow asset cannot time the page out.
PANEL_CORE = ["GOLD", "SILVER", "US100"]


def _lots_real_note(symbol: str, spec: dict | None, risk_usd: float | None, risk_pct: float, sized: dict) -> str:
    """The Lots (real) provenance line: contract size, WHO witnessed it and
    WHEN, the lot floor/step, the risk budget, and the refusal when the
    budget cannot buy the minimum lot."""
    if not risk_usd:
        return "UNKNOWN — no account balance on record"
    if not spec:
        return "no contract size on record for this symbol — use the est row with care"
    w = spec.get("witnessed_at")
    wtxt = w.strftime("%Y-%m-%d") if hasattr(w, "strftime") else str(w or "?")
    head = (f"real · contract {spec['contract_size']:g} {spec.get('quote_ccy') or ''} per lot on {spec.get('server') or 'server ?'} "
            f"(witnessed {wtxt}, {spec.get('source') or 'source ?'}) · min {spec.get('volume_min') or '?'} step {spec.get('volume_step') or '?'} "
            f"· risk {risk_usd:.2f} = {risk_pct:g}% of balance")
    if sized.get("lots") is None:
        return head + f" · NOT SIZED: {sized.get('why')}"
    return head + f" · {sized.get('why')} · VERIFY in MT5 symbol specification before the first real order"


def _gate_word(side: str, structure: str | None, bias: str | None, news: str | None, fresh: bool,
               bias_age_h: float | None = None) -> tuple[str, list[str]]:
    fails = []
    if not fresh:
        fails.append("candles not LIVE")
    if structure not in ("HH/HL", "LH/LL"):
        fails.append(f"structure {structure or 'UNKNOWN'}")
    elif (side == "BUY" and structure != "HH/HL") or (side == "SELL" and structure != "LH/LL"):
        fails.append(f"against structure {structure}")
    if bias and ((side == "BUY" and bias == "bearish") or (side == "SELL" and bias == "bullish")):
        fails.append(f"bias {bias}" + (f" (council {bias_age_h:.1f}h old, valid ≤ 24h)" if bias_age_h is not None else ""))
    if news == "HIGH":
        fails.append("news HIGH")
    return ("VALID" if not fails else "WATCH"), fails


def compute(symbol: str, hi: float, lo: float, atr: float, close: float, *, structure: str | None,
            bias: str | None, news: str | None, fresh: bool, balance: float | None,
            risk_pct: float = PANEL_RISK_PCT, bias_age_h: float | None = None,
            spec: dict | None = None) -> dict:
    """Pure. Every number from the five inputs and the disclosed constants."""
    from app.services.desk import distance_note

    pip = PIP_ZONE.get(symbol, PIP_ZONE_DEFAULT)
    rng = hi - lo
    rng_atr = round(rng / atr, 2) if atr else None
    forming = rng_atr is not None and rng_atr < MIN_RANGE_ATR
    risk_usd = (balance * risk_pct / 100.0) if balance else None

    def side(name: str) -> dict:
        if name == "SELL":
            entry = hi - pip
            sl = hi + ATR_SL_MULT * atr + SL_BUF_ATR * atr
            tp1 = hi - 0.5 * rng + TP_BUF_ATR * atr
            tp2 = lo + TP_BUF_ATR * atr
            broken = close > hi
            at_mkt = close >= entry
            warn = "RANGE BROKEN" if broken else ("LIMIT BELOW MKT" if at_mkt else "")
            ot = "SELL LIMIT"
        else:
            entry = lo + pip
            sl = lo - ATR_SL_MULT * atr - SL_BUF_ATR * atr
            tp1 = lo + 0.5 * rng - TP_BUF_ATR * atr
            tp2 = hi - TP_BUF_ATR * atr
            broken = close < lo
            at_mkt = close <= entry
            warn = "RANGE BROKEN" if broken else ("LIMIT ABOVE MKT" if at_mkt else "")
            ot = "BUY LIMIT"
        risk = abs(entry - sl)
        lots = round(risk_usd / risk, 2) if (risk_usd and risk > 0.001) else None
        lots_real = size_lots(symbol, risk_usd, risk, spec, price=entry)["lots"]
        rr = round(abs(tp2 - entry) / risk, 1) if risk > 0.001 else None
        r_tp1 = round(abs(tp1 - entry) / risk, 2) if risk > 0.001 else None
        r_tp2 = round(abs(tp2 - entry) / risk, 2) if risk > 0.001 else None
        d = distance_note(close, entry, atr, ot)
        word, fails = _gate_word(name, structure, bias, news, fresh, bias_age_h)
        if warn:
            word = "WATCH"
            fails = [warn.lower()] + fails
        return {"side": name, "symbol": symbol, "order_type": ot, "entry": px_round(entry, symbol), "sl": px_round(sl, symbol),
                "tp1": px_round(tp1, symbol), "tp2": px_round(tp2, symbol),
                "entry_txt": px(entry, symbol), "sl_txt": px(sl, symbol), "tp1_txt": px(tp1, symbol), "tp2_txt": px(tp2, symbol),
                "lots": lots, "lots_real": lots_real, "rr": rr, "r_tp1": r_tp1, "r_tp2": r_tp2, "risk": px_round(risk, symbol),
                "direction": name, "mt5": None,
                "distance": px_round(abs(close - entry), symbol), "distance_txt": px(abs(close - entry), symbol),
                "atr_away": d["atr_away"], "dist_state": d["state"], "warn": warn,
                "gate": word, "gate_fails": fails}

    sell, buy = side("SELL"), side("BUY")

    def stop(name: str) -> dict:
        """v5.87 — a stop order is a full row like a limit: trigger, SL, TP1/TP2
        with their R multiples, lots, ladder, distance, gate, armed state."""
        sign = 1 if name == "BUY" else -1
        trig = hi + pip if name == "BUY" else lo - pip
        sl = trig - sign * ATR_SL_MULT * atr
        tp1 = trig + sign * STOP_TP1_ATR * atr
        tp2 = trig + sign * STOP_TP2_ATR * atr
        risk = abs(trig - sl)
        lots = round(risk_usd / risk, 2) if (risk_usd and risk > 0.001) else None
        lots_real = size_lots(symbol, risk_usd, risk, spec, price=trig)["lots"]
        ot = f"{name} STOP"
        beyond = close > trig if name == "BUY" else close < trig
        warn = "PRICE BEYOND TRIGGER" if beyond else ""
        word, fails = _gate_word(name, structure, bias, news, fresh, bias_age_h)
        if warn:
            word, fails = "WATCH", [warn.lower()] + fails
        d = distance_note(close, trig, atr, ot)
        return {"side": name, "symbol": symbol, "order_type": ot, "direction": name,
                "trigger": px_round(trig, symbol), "trigger_txt": px(trig, symbol),
                "sl": px_round(sl, symbol), "sl_txt": px(sl, symbol),
                "tp1": px_round(tp1, symbol), "tp1_txt": px(tp1, symbol),
                "tp2": px_round(tp2, symbol), "tp2_txt": px(tp2, symbol),
                "r_tp1": round(STOP_TP1_ATR / ATR_SL_MULT, 2), "r_tp2": round(STOP_TP2_ATR / ATR_SL_MULT, 2),
                "lots": lots, "lots_real": lots_real, "rr": round(STOP_TP2_ATR / ATR_SL_MULT, 1), "risk": px_round(risk, symbol),
                "distance": px_round(abs(close - trig), symbol), "distance_txt": px(abs(close - trig), symbol),
                "atr_away": d["atr_away"], "dist_state": d["state"], "warn": warn,
                "gate": word, "gate_fails": fails, "mt5": None}

    stops = {"BUY STOP": stop("BUY"), "SELL STOP": stop("SELL")}
    title = (f"⚠ FORMING {rng_atr}/{MIN_RANGE_ATR:.1f} ATR — stops live below" if forming else "STRUCTURAL PANEL")
    return {"rule": RULE, "symbol": symbol, "hi": px_round(hi, symbol), "lo": px_round(lo, symbol),
            "hi_txt": px(hi, symbol), "lo_txt": px(lo, symbol), "atr": px_round(atr, symbol), "atr_txt": px(atr, symbol),
            "close": px_round(close, symbol), "close_txt": px(close, symbol),
            "range_atr": rng_atr, "forming": forming, "title": title, "pip_zone": pip,
            "sell": sell, "buy": buy, "stops": stops,
            "risk_usd": round(risk_usd, 2) if risk_usd else None, "risk_pct": risk_pct, "balance": balance,
            "lots_note": ("est · (balance × risk%) / |entry − SL| · Pine's $1-per-point-per-lot assumption — not a sizing instruction"
                          if risk_usd else "UNKNOWN — no account balance on record"),
            "contract_value": (spec or {}).get("contract_size"), "spec": spec,
            "lots_real_note": _lots_real_note(symbol, spec, risk_usd, risk_pct,
                                              size_lots(symbol, risk_usd, sell["risk"], spec, price=sell["entry"])),
            "structure": structure, "bias": bias, "news": news, "fresh": fresh}


def annotate_exposure(p: dict, rows: list, heartbeat_min) -> dict:
    """v5.87 — what MT5 already holds in this symbol, on the panel and per
    side: the same read the live board uses (live_opps._annotate_mt5), so
    a SELL side beside a BUY pending says OPPOSITE and the BUY side says
    PENDING EXISTS, each with the existing entry. Absence under a stale
    heartbeat is UNKNOWN."""
    from app.services.live_opps import _annotate_mt5

    sym = p["symbol"]
    for key in ("sell", "buy"):
        _annotate_mt5(p[key], rows, heartbeat_min)
    for key in ("BUY STOP", "SELL STOP"):
        _annotate_mt5(p["stops"][key], rows, heartbeat_min)
    # v5.159 — rows absent from the broker's live set are records, not exposure
    absent_rows = [r for r in rows if r.get("absent")]
    rows = [r for r in rows if not r.get("absent")]
    fresh_rows = [r for r in rows if r.get("fresh")]
    if rows and not fresh_rows:
        oldest = max((r.get("heartbeat_min") or 0) for r in rows)
        p["mt5"] = {"state": "UNKNOWN",
                    "rows": [f"stale record ({oldest} min old heartbeat): " + f"{r['status'].upper()} {r['direction']} {px(r['entry'], sym)}"
                             + (f" · {r['lots']} lots" if r.get("lots") else "") + f" · {r['account']}" for r in rows]
                    + ["a stale record is not a position — verify in MT5"]}
    elif rows:
        rows = fresh_rows
        p["mt5"] = {"state": "POSITION OPEN" if any(r["status"] == "open" for r in rows) else "PENDING",
                    "rows": [f"{r['status'].upper()} {r['direction']} {px(r['entry'], sym)}"
                             + (f" · {r['lots']} lots" if r.get("lots") else "") + f" · {r['account']}"
                             + ("" if r["fresh"] else f" · heartbeat {r['heartbeat_min'] if r['heartbeat_min'] is not None else '?'} min old")
                             for r in rows]}
    elif heartbeat_min is not None and heartbeat_min <= 10:
        p["mt5"] = {"state": "NONE", "rows": [f"no exposure in {sym} (heartbeat {heartbeat_min} min)"]}
    else:
        p["mt5"] = {"state": "UNKNOWN", "rows": [f"no fresh MT5 heartbeat ({heartbeat_min if heartbeat_min is not None else 'never'} min) — absence is not a fact"]}
    if absent_rows:
        p["mt5"]["rows"] += [f"STALE RECORD (ignored): {r['status'].upper()} {r['direction']} {px(r['entry'], sym)}"
                             + (f" · {r['lots']} lots" if r.get("lots") else "") + f" · {r['account']} · {r.get('why', '')}"
                             for r in absent_rows]
        p["mt5"]["stale_records"] = len(absent_rows)
    return p


def htf_levels(db: Session, symbol: str, close: float, atr15: float | None) -> dict:
    """v5.91 — the higher-timeframe structural references the scalp window
    cannot see: the session lane's 1h range, the swing lane's 4h range and
    the prior closed day's high/low, each from stored closed bars, with the
    nearest level above and below price in 15m-ATR units. References for
    the reader, never entries — an LLM's "daily supply block" is this row,
    measured instead of asserted."""
    from app.models.trading import Candle
    from app.services.desk import HORIZONS, tf_candidate
    from app.services.market_time import closed_only

    levels: list[tuple[str, float]] = []
    ranges = {}
    for h in HORIZONS:
        if h["key"] == LANE_KEY:
            continue
        try:
            c = tf_candidate(db, symbol, h["tf"], h["lookback"], h["engine"])
            if c.get("retired"):
                continue                      # v5.157 — a retired instrument's range is not a reference
            if c.get("recent_high") is not None and c.get("recent_low") is not None:
                ranges[h["tf"]] = {"hi": c["recent_high"], "lo": c["recent_low"], "bars": h["lookback"],
                                   "fresh": c.get("freshness"), "structure": c.get("structure")}
                levels += [(f"{h['tf']} high", float(c["recent_high"])), (f"{h['tf']} low", float(c["recent_low"]))]
        except Exception:  # noqa: BLE001
            continue
    try:
        days = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d")
                .order_by(Candle.ts.desc()).limit(3).all())
        days.reverse()
        closed = closed_only(days, "1d")
        # v5.157 — the prior-day bar must be the SAME instrument as `close`
        # (US10Y: a 5.19 par-yield day beside a 108.5 note-price close is
        # not a level 103 points away, it is another series)
        from app.services.series_identity import bar_kind as _kind

        closed = [d for d in closed if _kind(symbol, d.close, d.source) == _kind(symbol, close)]
        if closed:
            d = closed[-1]
            ranges["1d"] = {"hi": float(d.high), "lo": float(d.low), "bars": 1, "fresh": "closed", "structure": None,
                            "ts": d.ts}
            levels += [("prior day high", float(d.high)), ("prior day low", float(d.low))]
    except Exception:  # noqa: BLE001
        pass
    above = sorted([(n, v) for n, v in levels if v > close], key=lambda kv: kv[1])
    below = sorted([(n, v) for n, v in levels if v < close], key=lambda kv: -kv[1])

    def _d(v):
        return round(abs(v - close) / atr15, 2) if atr15 else None

    return {"ranges": {tf: {**r, "hi_txt": px(r["hi"], symbol), "lo_txt": px(r["lo"], symbol),
                            "pos": (round((close - r["lo"]) / (r["hi"] - r["lo"]), 2) if r["hi"] > r["lo"] else None)}
                       for tf, r in ranges.items()},
            "above": [{"name": n, "level": px(v, symbol), "atr_away": _d(v)} for n, v in above[:2]],
            "below": [{"name": n, "level": px(v, symbol), "atr_away": _d(v)} for n, v in below[:2]],
            "note": "references from stored closed bars — not entries; the LIMIT rows above use the 12-bar window only"}


def _master(db: Session, user_id: int | None):
    from app.models.trading import MT5Account

    q = db.query(MT5Account)
    if user_id is not None:
        q = q.filter(MT5Account.user_id == user_id)
    accs = q.all()
    if not accs:
        return None
    return next((a for a in accs if a.is_master), None) or accs[0]


def _balance(db: Session, user_id: int | None) -> float | None:
    m = _master(db, user_id)
    return (float(m.balance or m.equity or 0) or None) if m is not None else None


def trade_status(code: str, why_text: str, verdicts: dict) -> dict:
    """v5.124 — ONE word for the headline, consistent with the side verdicts.
    The structural gate's VALID SETUP used to print TRADE STATUS: VALID while
    both sides read AGAINST — do not place (LTC, 2026-10-10: HH/HL structure
    says buy, a bearish liquidity sweep says against). A headline that
    contradicts its own rows is two words for one fact. VALID only when the
    gate passes AND at least one side is ALLOWED; otherwise BLOCKED, with
    the sides' own reasons."""
    allowed = [s for s, v in (verdicts or {}).items() if v.get("word") == "ALLOWED"]
    if code == "VALID SETUP" and allowed:
        return {"trade": "VALID", "reason": "", "allowed_sides": allowed}
    if code == "VALID SETUP":
        sides = "; ".join(f"{s} {v.get('word')}: {v.get('text')}" for s, v in (verdicts or {}).items())
        return {"trade": "BLOCKED", "allowed_sides": [],
                "reason": f"structural gate passes but no side is allowed — {sides}"}
    return {"trade": "BLOCKED", "allowed_sides": [],
            "reason": (why_text or "").replace("NO NEW TRADE — ", "").replace("NO TRADE — ", "")}


def panels(db: Session, snapshots: dict, now: datetime | None = None, user_id: int | None = None,
           symbols: list[str] | None = None, exposure: dict | None = None) -> list[dict]:
    """One panel per symbol from the scalp lane's own structural read
    (tf_candidate: the same bars, ATR and window the desk shows)."""
    from app.services.desk import HORIZONS, tf_candidate

    now = now or utcnow()
    h = next(x for x in HORIZONS if x["key"] == LANE_KEY)
    master = _master(db, user_id)
    balance = (float(master.balance or master.equity or 0) or None) if master is not None else None
    # v5.98 — the witnessed contract sizes, the master account's server first
    try:
        specs = specs_for(db, list(symbols or snapshots), server=(master.server if master is not None else None))
    except Exception:  # noqa: BLE001 — no spec is "not sized", never a blank page
        specs = {}
    out = []
    for sym in (symbols or list(snapshots)):
        ds = snapshots.get(sym)
        base = {"rule": RULE, "symbol": sym, "as_of": now, "lane": f"{h['tf']} · {h['lookback']}-bar structure · {h['engine']}",
                "ok": False, "why": "", "snapshot": (ds.get("fingerprint") or "")[:8] if ds else None,
                "candle_ts": ds["market"].get("last_bar_ts") if ds else None,
                "age_min": (ds["freshness"]["candles"].get("age_min") if ds else None),
                "market_data": (ds["freshness"]["candles"].get("state") if ds else "UNKNOWN")}
        try:
            c = tf_candidate(db, sym, h["tf"], h["lookback"], h["engine"])
            hi, lo, atr, close = c.get("recent_high"), c.get("recent_low"), c.get("atr"), c.get("last_close")
            if hi is None or lo is None or not atr or close is None:
                base["why"] = f"no structural read — {', '.join(c.get('reasons') or [c.get('note') or 'no bars'])}"
                out.append(base)
                continue
            if c.get("retired"):
                # v5.157 — the box arithmetic is not run on an instrument that
                # no longer exists; its last bars are history, not a market
                base["why"] = (f"not built — {sym} is RETIRED since {c['retired']['since']}: "
                               f"{c['retired']['why']}")
                base["retired"] = c["retired"]
                out.append(base)
                continue
            fresh = (c.get("freshness") == "LIVE") and (ds is None or ds["freshness"]["candles"]["state"] == "LIVE")
            bias_age_min = (ds["freshness"].get("bias") or {}).get("age_min") if ds else None
            p = compute(sym, hi, lo, atr, close, structure=c.get("structure"),
                        bias=(ds["market"].get("validated_bias") if ds else None),
                        news=(ds["news"].get("risk") if ds else None), fresh=fresh, balance=balance,
                        bias_age_h=(round(bias_age_min / 60, 1) if bias_age_min is not None else None),
                        spec=specs.get(sym))
            base.update(p, ok=True, bars=c.get("bars"), lane_age_min=c.get("age_min"))
            exp = exposure or {}
            annotate_exposure(base, exp.get(sym) or [], exp.get("_heartbeat_min"))
            try:
                base["htf"] = htf_levels(db, sym, close, atr)
            except Exception:  # noqa: BLE001
                base["htf"] = None
            # v5.88 — the behaviour layer beside the structure line, per asset, with its own evidence
            try:
                from app.services.combined_context import why_no_trade
                from app.services.market_behaviour import behaviour as _behaviour, evidence as _evidence

                b = _behaviour(db, sym, now, structure=c.get("structure"))
                ev = _evidence(db, sym, b["state"])
                valid = next((x["order_type"] for x in (base["sell"], base["buy"]) if x["gate"] == "VALID"), None)
                from app.services.market_behaviour import fast_read

                base["behaviour"] = {"state": b["state"], "direction": b.get("direction"), "why": b.get("why"),
                                     "volatility": b.get("volatility"), "session_regime": b.get("session_regime"),
                                     "model": b.get("model"), "model_rule": b.get("model_rule"), "model_row": b.get("model_row"),
                                     "evidence": ev, "checks": b.get("checks") or [],
                                     "forming": b.get("forming"), "next_steps": b.get("next_steps") or [],
                                     "fast": fast_read(db, sym, now, atr15=atr)}
                base["why_no_trade"] = why_no_trade(
                    fresh=fresh, news_risk=(ds["news"].get("risk") if ds else None),
                    event_open=bool((b.get("event_window") or {}).get("open")),
                    mt5_state=base["mt5"]["state"], behaviour=b["state"], structure=c.get("structure"),
                    valid_setup=(f"{valid} (structural gate)" if valid else None))
            except Exception as exc:  # noqa: BLE001
                base["behaviour"] = {"state": "UNKNOWN", "why": f"fault: {type(exc).__name__}", "evidence": {"status": "INSUFFICIENT", "n": 0},
                                     "model": "none", "model_rule": "", "volatility": "UNKNOWN", "session_regime": "", "checks": []}
                base["why_no_trade"] = {"code": "UNKNOWN", "text": "NO TRADE — behaviour read failed"}
            # v5.92 — TWO WITNESSES: when the 1m feed is arriving and the 15m feed is stale for the
            # same asset, the 15m SERIES stopped — a reporter/ingest fault, not a market break.
            fast = (base.get("behaviour") or {}).get("fast") or {}
            # v5.95 — the CURRENT price beside the 15m close: the newest closed sub-15m bar, with its age
            base["now_price"] = ({"price": px(fast["last"], sym), "tf": fast.get("tf"), "age_min": fast.get("age_min"),
                                  "vs_close": px_round(float(fast["last"]) - float(close), sym)}
                                 if fast.get("last") is not None else None)
            base["feed_fault"] = None
            if base["market_data"] != "LIVE" and fast.get("state") in ("QUIET", "DIRECT MOVE IN PROGRESS") \
                    and fast.get("age_min") is not None and fast["age_min"] <= 5:
                base["feed_fault"] = (f"15m feed stale ({int(base['age_min'] or 0)} min) while {fast.get('tf')} bars arrive "
                                      f"({fast['age_min']} min) — the 15m series stopped: a reporter / ingest fault, not a market "
                                      f"break; every level above is from the old series")
            # v5.93 — SIDE VERDICTS for a reader who cannot watch candles: per direction,
            #   AGAINST  the side opposes the structure or the behaviour's direction — never place
            #   BLOCKED  with the market, but a gate fails (stale, news, bias age, MT5) — reasons named
            #   ALLOWED  every gate passes and MT5 holds nothing against it
            bhv = base.get("behaviour") or {}
            b_dir = bhv.get("direction")
            struct = c.get("structure")
            verdicts = {}
            for side_name, row_ in (("BUY", base["buy"]), ("SELL", base["sell"])):
                against = []
                if struct in ("HH/HL", "LH/LL") and ((side_name == "BUY") != (struct == "HH/HL")):
                    against.append(f"structure {struct}")
                if b_dir in ("BULLISH", "BEARISH") and ((side_name == "BUY") != (b_dir == "BULLISH")):
                    against.append(f"behaviour {bhv.get('state')} {b_dir}")
                blocks = [f for f in row_["gate_fails"] if not f.startswith("against structure")]
                mt5s = (row_.get("mt5") or {}).get("state")
                if mt5s in ("OPPOSITE", "POSITION OPEN", "UNKNOWN"):
                    blocks.append(f"MT5 {mt5s}")
                if base.get("feed_fault"):
                    blocks.append("feed fault")
                if against:
                    word = "AGAINST"
                elif blocks:
                    word = "BLOCKED"
                elif mt5s == "PENDING EXISTS":
                    word = "ALREADY PLACED"
                else:
                    word = "ALLOWED"
                verdicts[side_name] = {"word": word, "against": against, "blocks": blocks,
                                       "text": (", ".join(against) if against else ", ".join(blocks) if blocks else
                                                ("a same-direction pending already exists" if word == "ALREADY PLACED" else "every gate passes"))}
            base["sides"] = verdicts
            # v5.154 — Layer B: the platform's own setup grade per LIMIT side (setup-grade-v1),
            # beside the verdict, never instead of it. FAULT-not-raise.
            try:
                from app.services.setup_grade import from_panel, sensor_sources

                srcs = sensor_sources(db, sym, now, behaviour=bhv)
                base["grades"] = {sd: from_panel(db, base, sd, now, sources=srcs) for sd in ("BUY", "SELL")}
            except Exception as exc:  # noqa: BLE001
                base["grades"] = {sd: {"grade": "UNKNOWN", "why": f"grade fault: {type(exc).__name__}", "rule": "setup-grade-v1"}
                                  for sd in ("BUY", "SELL")}
            # v5.89 — the hierarchy, explicit, so AT ZONE is never read as "sell now":
            # PROXIMITY (the nearest row's distance) · TRADE STATUS (VALID / BLOCKED) · BLOCK REASON
            rows_ = [("SELL LMT", base["sell"]), ("BUY LMT", base["buy"]),
                     ("SELL STOP", base["stops"]["SELL STOP"]), ("BUY STOP", base["stops"]["BUY STOP"])]
            name, near = min(rows_, key=lambda kv: kv[1]["atr_away"] if kv[1]["atr_away"] is not None else 99)
            code = base["why_no_trade"]["code"]
            base["status"] = {"proximity": near["dist_state"], "proximity_row": name, "atr_away": near["atr_away"],
                              **trade_status(code, base["why_no_trade"]["text"], verdicts)}
        except Exception as exc:  # noqa: BLE001 — a panel, never a blank page
            base["why"] = f"fault: {type(exc).__name__}: {str(exc)[:100]}"
        out.append(base)
    return out
