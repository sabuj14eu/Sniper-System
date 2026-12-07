"""Alpaca Market Data adapter — the FREE provider (Basic plan, 5.165).

Why this one (docs/STOCK_HUNTER_FREE_DATA.md): the Basic plan costs
nothing and serves the consolidated SIP tape for anything older than
15 minutes. HOW THE DELAY WORKS ON THIS PLAN (learned on the box,
5.168): there is no `delayed_sip` feed value — the data host answers
`400 invalid feed` — the delay is enforced by REFUSING SIP requests that
reach into the last 15 minutes. So this adapter asks for `feed=sip`
with every request's `end` clipped to now − 16 min, and builds the
snapshot from bars (today's partial daily bar, plus closed 5-minute
bars for the witnesses) instead of from the latest-trade endpoint,
which the plan withholds. The IEX feed is real time but IEX-only volume
(a small share of the tape); `BB_STOCKHUNTER_ALPACA_FEED=iex` allows it
and every row then says so. 200 calls per minute; this adapter counts
its calls and sleeps before the limit.

Endpoints (all GET):
  data   https://data.alpaca.markets/v2/stocks/snapshots?symbols=…&feed=…
         https://data.alpaca.markets/v2/stocks/bars?symbols=…&timeframe=5Min|1Day&start&end&limit=10000&feed=…&adjustment=split&sort=asc
  trading https://paper-api.alpaca.markets/v2/assets?status=active&asset_class=us_equity
          https://paper-api.alpaca.markets/v2/clock

Credentials travel in the APCA-API-KEY-ID / APCA-API-SECRET-KEY headers,
never on a URL (Iron Rule 4). Alpaca's asset list has no ETF field, so
a fund is recognised by its NAME (heuristic) and the universe row says
so; the witnesses SPY and QQQ are named explicitly.
"""
from __future__ import annotations

import re
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone

import httpx

from stockhunter.clock import ET, session_bounds
from stockhunter.provider.base import Bar, MarketStatus, ProviderError, Snapshot, TickerRef

DATA_URL = "https://data.alpaca.markets"
TRADING_URL = "https://paper-api.alpaca.markets"
FEEDS = ("sip", "iex")
# sip on the Basic plan = the consolidated tape with the last 15 minutes
# withheld; requests are clipped to now − CLIP_MIN so none is refused.
FEED_DELAY = {"sip": 15, "iex": 0}
CLIP_MIN = {"sip": 16, "iex": 0}
FEED_NOTE = {"sip": "consolidated SIP tape, DELAYED — the Basic plan withholds the last 15 min (requests end at now − 16 min); not real time",
             "iex": "IEX only — real time, but IEX volume is a small share of the tape; not the consolidated tape"}
EXCHANGE_MIC = {"NYSE": "XNYS", "NASDAQ": "XNAS", "ARCA": "ARCX", "AMEX": "XASE", "BATS": "BATS", "OTC": "OTC"}

# ── instrument type from the NAME (Alpaca's asset list has no type field) ──
# 5.171 audit of the 6,042 "fund" exclusions: one regex treated an ISSUER
# word as proof of a fund, so "Invesco Ltd", "WisdomTree, Inc." and "Ark
# Restaurants Corp" — common stocks — were refused. Now: a word that only
# a fund's name carries (ETF, Fund, Trust Series…) decides alone; an
# issuer word decides only when nothing in the name says it is a company
# (a corporate suffix, or "Common Stock"). Warrants, units, rights,
# preferreds, notes and royalty trusts — the types the rule lists as OUT
# — are recognised too, so their rows say their type instead of passing
# as CS. The matched word travels in `TickerRef.note` and into the
# universe row's reason, so every exclusion shows its evidence.
FUND_STRICT = re.compile(r"\b(ETF|ETFs|ETN|ETNs|Fund|Funds|Trust,? Series|Series Trust|Shares Trust|Strategy Trust|"
                         r"Closed[- ]End|Unit Investment Trust)\b"
                         r"|\b(Bitcoin|Ether|Ethereum|Solana|XRP|Litecoin|Crypto|Gold|Silver|Platinum|Palladium)\b[^,;]{0,40}\bTrust\b",
                         re.I)
FUND_ISSUER = re.compile(r"\b(iShares|SPDR|Vanguard|ProShares|Direxion|Invesco|WisdomTree|VanEck|Global X|ARK|Index|"
                         r"Leveraged|Inverse|2X|3X|UltraShort|UltraPro)\b", re.I)
COMPANY_WORDS = re.compile(r"\b(Inc|Incorporated|Corp|Corporation|Ltd|Limited|plc|Co|Company|Holdings?|Group|"
                           r"N\.?V|S\.?A|AG|SE|LLC|L\.?P|Bancorp|Bank)\b\.?", re.I)
COMMON_WORDS = re.compile(r"\b(Common Stock|Common Shares|Ordinary Shares|Capital Stock|Common Units|"
                          r"Class [A-Z] (Common|Ordinary|Shares)|American Depositary Shares|Depositary Receipts)\b", re.I)
WARRANT_RE = re.compile(r"\bWarrants?\b", re.I)
RIGHT_RE = re.compile(r"\b(Subscription Rights?|Rights?)\b(?! of)", re.I)
UNIT_RE = re.compile(r"\bUnits?\b", re.I)
PFD_RE = re.compile(r"\b(Preferred|Preference|Pfd)\b", re.I)
NOTE_RE = re.compile(r"\b(Notes? due|Senior Notes?|Subordinated|Debentures?|Trust Preferred)\b", re.I)
ROYALTY_RE = re.compile(r"\bRoyalty Trust\b", re.I)
SYMBOL_SUFFIX = (("WARRANT?", re.compile(r"\.WS[A-Z]?$")), ("UNIT?", re.compile(r"\.U$")),
                 ("RIGHT?", re.compile(r"\.R$")), ("PFD?", re.compile(r"\.P[R]?[A-Z]$")))


def classify_name(symbol: str, name: str) -> tuple[str, str]:
    """(type, note) — CS, or a questioned non-CS type with the evidence
    word. The '?' says the type came from the name, not from a type field."""
    n = name or ""
    m = WARRANT_RE.search(n)
    if m:
        return "WARRANT?", f"name says '{m.group(0)}'"
    m = RIGHT_RE.search(n)
    if m and not COMMON_WORDS.search(n):
        return "RIGHT?", f"name says '{m.group(0)}'"
    common = COMMON_WORDS.search(n)
    if not common:
        for kind, rx in (("UNIT?", UNIT_RE), ("PFD?", PFD_RE), ("NOTE?", NOTE_RE), ("TRUST?", ROYALTY_RE)):
            m = rx.search(n)
            if m:
                return kind, f"name says '{m.group(0)}'"
        for kind, rx in SYMBOL_SUFFIX:
            if rx.search(symbol or ""):
                return kind, f"symbol suffix '{symbol[symbol.rfind('.'):]}'"
    m = FUND_STRICT.search(n)
    if m:
        return "ETF?", f"name says '{m.group(0)}'"
    m = FUND_ISSUER.search(n)
    if m and not common and not COMPANY_WORDS.search(n):
        return "ETF?", f"name says '{m.group(0)}' and nothing says it is a company"
    return "CS", ""
SNAPSHOT_BATCH = 100
BARS_BATCH = 200
PAGE_LIMIT = 10000
RATE_PER_MIN = 190
RECENT_MIN = 15      # "recent" as the data host defines it: inside the last 15 minutes


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def _bar(symbol: str, tf: str, r: dict) -> Bar | None:
    ts = _ts(r.get("t"))
    if ts is None:
        return None
    if tf == "1d":
        # Alpaca stamps a daily bar at 04:00 New York; the store keys daily bars at the session open.
        ts = session_bounds(ts.astimezone(ET).date())[0]
    return Bar(symbol, tf, ts, r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0), r.get("vw"), r.get("n"))


class AlpacaProvider:
    name = "alpaca"
    prefers_many = True

    def __init__(self, key: str, secret: str, feed: str = "sip", data_url: str = DATA_URL,
                 trading_url: str = TRADING_URL, timeout: float = 20.0, client: httpx.Client | None = None,
                 sleep=time.sleep):
        if not key or not secret:
            raise ProviderError("CONFIG", "BB_STOCKHUNTER_ALPACA_KEY / _SECRET are empty — provider NOT CONFIGURED")
        if feed not in FEEDS:
            raise ProviderError("CONFIG", f"BB_STOCKHUNTER_ALPACA_FEED must be one of {FEEDS}, not {feed!r}")
        self.feed = feed
        self.delay_min = FEED_DELAY[feed]
        self.clip_min = CLIP_MIN[feed]
        self.feed_note = FEED_NOTE[feed]
        self.data_url = data_url.rstrip("/")
        self.trading_url = trading_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout)
        self._client.headers["APCA-API-KEY-ID"] = key
        self._client.headers["APCA-API-SECRET-KEY"] = secret
        self._calls = 0
        self._stamps: deque = deque()
        self._sleep = sleep

    def calls_made(self) -> int:
        return self._calls

    # ── transport ────────────────────────────────────────────────────────
    def _throttle(self) -> None:
        now = time.monotonic()
        while self._stamps and now - self._stamps[0] > 60:
            self._stamps.popleft()
        if len(self._stamps) >= RATE_PER_MIN:
            self._sleep(max(0.0, 60 - (now - self._stamps[0]) + 0.2))
        self._stamps.append(time.monotonic())

    def _get(self, url: str, params: dict | None = None) -> dict | list:
        endpoint = url.replace(self.data_url, "").replace(self.trading_url, "").split("?")[0]
        last: ProviderError | None = None
        for wait in (0.0, 1.0, 3.0, 8.0):
            if wait:
                self._sleep(wait)
            self._throttle()
            self._calls += 1
            try:
                r = self._client.get(url, params=params)
            except httpx.TimeoutException as exc:
                last = ProviderError("TIMEOUT", type(exc).__name__, endpoint)
                continue
            except httpx.HTTPError as exc:
                last = ProviderError("HTTP_ERROR", f"{type(exc).__name__}: {str(exc)[:120]}", endpoint)
                continue
            if r.status_code in (401, 403):
                msg = ""
                try:
                    msg = str((r.json() or {}).get("message", ""))[:160]
                except ValueError:
                    pass
                raise ProviderError("AUTH", f"Alpaca refused ({r.status_code}){': ' + msg if msg else ''} — "
                                            "a wrong BB_STOCKHUNTER_ALPACA_KEY / _SECRET, or data this plan withholds",
                                    endpoint, r.status_code)
            if r.status_code == 429:
                last = ProviderError("RATE_LIMIT", "429 from Alpaca", endpoint, 429)
                continue
            if r.status_code >= 500:
                last = ProviderError("HTTP_ERROR", f"{r.status_code} from Alpaca", endpoint, r.status_code)
                continue
            if r.status_code != 200:
                detail = ""
                try:
                    detail = str(r.json().get("message", ""))[:160]
                except ValueError:
                    pass
                raise ProviderError("HTTP_ERROR", f"{r.status_code} from Alpaca {detail}", endpoint, r.status_code)
            try:
                return r.json()
            except ValueError:
                raise ProviderError("PARSE", "non-JSON body", endpoint, r.status_code)
        assert last is not None
        raise last

    # ── contract ─────────────────────────────────────────────────────────
    def market_status(self) -> MarketStatus:
        try:
            j = self._get(f"{self.trading_url}/v2/clock")
        except ProviderError:
            return MarketStatus(None, None, raw={"error": "unavailable"})
        is_open = bool(j.get("is_open"))
        # Alpaca's clock knows open/closed only. "closed-or-extended" lets the
        # calendar name the extended tier while still contradicting a
        # calendar that claims REGULAR.
        return MarketStatus("open" if is_open else "closed-or-extended", _ts(j.get("timestamp")), raw=j)

    def tickers(self) -> list[TickerRef]:
        j = self._get(f"{self.trading_url}/v2/assets", {"status": "active", "asset_class": "us_equity"})
        out: list[TickerRef] = []
        for a in j or []:
            sym = a.get("symbol", "")
            name = a.get("name", "") or ""
            if not sym or not a.get("tradable", False):
                continue
            kind, note = classify_name(sym, name)
            out.append(TickerRef(sym, name, kind, EXCHANGE_MIC.get(a.get("exchange", ""), a.get("exchange", "")), True, note))
        return out

    def entitlement_probe(self) -> dict:
        """What the plan actually serves, measured — one deliberately
        UNCLIPPED bars request (end = now) beside the clipped one every
        other call makes. On the Basic plan the data host refuses recent
        SIP data; that refusal, with its status and sentence, is the
        evidence that the feed is DELAYED and consolidated. A 200 with a
        bar newer than 15 minutes would be the only ground for calling
        the feed real time — and nothing here says so without it."""
        now = datetime.now(timezone.utc)
        params = {"symbols": "SPY", "timeframe": "5Min", "start": _iso(now - timedelta(hours=6)), "end": _iso(now),
                  "limit": 1000, "feed": self.feed, "sort": "asc"}
        out = {"feed": self.feed, "clip_min": self.clip_min, "delay_min": self.delay_min, "request_at": _iso(now),
               "unclipped_end": params["end"]}
        try:
            j = self._get(f"{self.data_url}/v2/stocks/bars", params)
            rows = ((j or {}).get("bars") or {}).get("SPY") or []
            newest = max((_ts(r.get("t")) for r in rows if _ts(r.get("t"))), default=None)
            out.update({"http_status": 200, "bars": len(rows), "newest_bar_start": _iso(newest) if newest else None})
            age = (now - newest).total_seconds() / 60 if newest else None
            out["newest_bar_age_min"] = round(age, 1) if age is not None else None
            if age is not None and age < RECENT_MIN:
                out["classification"] = (f"REAL-TIME {'consolidated SIP' if self.feed == 'sip' else 'IEX-only'} — the plan served a bar "
                                         f"{age:.1f} min old on an unclipped request")
            else:
                out["classification"] = (f"UNPROVEN — the unclipped request returned no bar newer than {RECENT_MIN} min "
                                         f"(market closed, or the plan serves nothing recent); treated as DELAYED")
        except ProviderError as exc:
            out.update({"http_status": exc.http_status, "kind": exc.kind, "detail": exc.detail[:200]})
            out["classification"] = (f"DELAYED ≥{self.delay_min} min — the data host REFUSED recent {self.feed.upper()} data "
                                     f"(HTTP {exc.http_status}); every scanner request is clipped to now − {self.clip_min} min and accepted")
        return out

    def grouped_daily(self, d: date) -> list[Bar]:
        """One day for every tradable symbol — many batched calls. The
        universe builder prefers aggregates_many over this."""
        syms = [t.symbol for t in self.tickers()]
        lo, hi = session_bounds(d)
        out: list[Bar] = []
        for sym, bars in self.aggregates_many(syms, "1d", lo, hi).items():
            out.extend(bars)
        return out

    def _clip(self, end: datetime) -> datetime:
        limit = datetime.now(timezone.utc) - timedelta(minutes=self.clip_min)
        return min(end, limit) if self.clip_min else end

    def snapshot_all(self, symbols: list[str] | None = None) -> list[Snapshot]:
        """Built from BARS, not from the latest-trade endpoint the Basic
        plan withholds: today's partial daily bar (open, high, low, last
        close, volume so far) and yesterday's daily bar (prev close,
        prev volume). For the witnesses (SPY, QQQ) the closed 5-minute
        bars give a real `price_ts`; for every other symbol `price_ts`
        is None and the scanner measures freshness from the survivor's
        own 5-minute bars, never from this snapshot."""
        from stockhunter import WITNESSES
        from stockhunter.clock import previous_trading_day, to_et

        syms = symbols if symbols is not None else [t.symbol for t in self.tickers()]
        now = datetime.now(timezone.utc)
        end = self._clip(now)
        today = to_et(end).date()
        prev = previous_trading_day(today)
        start = datetime(prev.year, prev.month, prev.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
        daily = self.aggregates_many(syms, "1d", start, end)
        wit = [w for w in WITNESSES if w in syms]
        wit_bars = self.aggregates_many(wit, "5m", end - timedelta(hours=8), end) if wit else {}
        out: list[Snapshot] = []
        for sym in syms:
            bars = sorted(daily.get(sym, []), key=lambda b: b.ts)
            today_bar = next((b for b in bars if to_et(b.ts).date() == today), None)
            prev_bar = next((b for b in reversed(bars) if to_et(b.ts).date() < today), None)
            price = today_bar.close if today_bar else None
            pts = None
            wb = wit_bars.get(sym) or []
            if wb:
                price = wb[-1].close
                pts = wb[-1].ts + timedelta(minutes=5)
            out.append(Snapshot(sym, price, pts, today_bar.open if today_bar else None, today_bar.high if today_bar else None,
                                today_bar.low if today_bar else None, today_bar.volume if today_bar else None,
                                prev_bar.close if prev_bar else None, prev_bar.volume if prev_bar else None))
        return out

    def news(self, symbols: list[str], start: datetime, end: datetime, limit: int = 50, pages: int = 3) -> list[dict]:
        """Articles mentioning any of `symbols` between start and end, newest first — the FREE Alpaca News
        API (Benzinga and others). Raises ProviderError on refusal; never returns an empty list for an error."""
        out: list[dict] = []
        for i in range(0, len(symbols), 50):
            params = {"symbols": ",".join(symbols[i:i + 50]), "start": _iso(start), "end": _iso(end), "limit": limit,
                      "sort": "desc", "include_content": "false"}
            token = None
            for _page in range(pages):
                if token:
                    params["page_token"] = token
                j = self._get(f"{self.data_url}/v1beta1/news", params)
                out.extend((j or {}).get("news") or [])
                token = (j or {}).get("next_page_token")
                if not token:
                    break
        return out

    def catalyst_probe(self) -> dict:
        """The CATALYST audit (docs/STOCK_HUNTER_CATALYSTS_AUDIT.md §6): what
        this account serves for news and corporate actions, measured —
        read-only, two GETs, no purchase. Earnings data has no endpoint on
        this provider and is reported as UNAVAILABLE in words, never
        inferred from anything else."""
        now = datetime.now(timezone.utc)
        out: dict = {"request_at": _iso(now), "earnings": "EARNINGS DATA UNAVAILABLE — Alpaca Market Data has no earnings "
                                                            "calendar, results, estimates, guidance or fundamentals endpoint"}
        try:
            j = self._get(f"{self.data_url}/v1beta1/news", {"symbols": "SPY,AAPL", "limit": 5, "sort": "desc",
                                                            "include_content": "false"})
            arts = (j or {}).get("news") or []
            newest = max((_ts(a.get("created_at")) for a in arts if _ts(a.get("created_at"))), default=None)
            out["news"] = {"http_status": 200, "articles": len(arts), "fields": sorted(arts[0].keys()) if arts else [],
                           "sources": sorted({str(a.get("source", "")) for a in arts}),
                           "newest_created_at": _iso(newest) if newest else None,
                           "newest_age_min": round((now - newest).total_seconds() / 60, 1) if newest else None,
                           "next_page_token": bool((j or {}).get("next_page_token")),
                           "verdict": "AVAILABLE on this plan" if arts else "endpoint answered 200 but returned no article"}
        except ProviderError as exc:
            out["news"] = {"http_status": exc.http_status, "kind": exc.kind, "detail": exc.detail[:160],
                           "verdict": "NOT on this plan (or refused)" if exc.kind == "AUTH" else f"{exc.kind}"}
        try:
            start = now - timedelta(days=90)
            j = self._get(f"{self.data_url}/v1/corporate-actions", {"symbols": "AAPL,MSFT,NVDA", "types": "cash_dividend,forward_split",
                                                                    "start": start.strftime("%Y-%m-%d"),
                                                                    "end": now.strftime("%Y-%m-%d"), "limit": 100})
            ca = (j or {}).get("corporate_actions") or {}
            counts = {k: len(v or []) for k, v in ca.items()} if isinstance(ca, dict) else {}
            out["corporate_actions"] = {"http_status": 200, "types_seen": counts,
                                        "verdict": "AVAILABLE on this plan" if counts else "endpoint answered 200, no record in 90 days"}
        except ProviderError as exc:
            out["corporate_actions"] = {"http_status": exc.http_status, "kind": exc.kind, "detail": exc.detail[:160],
                                        "verdict": "NOT on this plan (or refused)" if exc.kind == "AUTH" else f"{exc.kind}"}
        return out

    def aggregates_many(self, symbols: list[str], tf: str, start: datetime, end: datetime,
                        max_bars: int | None = None) -> dict[str, list[Bar]]:
        """`max_bars` (5.260, used by the daily backfill only; None = the scanner's unchanged behaviour): stop the
        call with TOO_MANY_BARS once more bars arrived than the request can hold, or PAGE_LOOP when a page token
        comes back a second time. On 2026-12-07 one backfill call grew to 3.0 GB and the kernel killed it and a
        live service; a call that returns the impossible is refused while it is still small."""
        timeframe = {"5m": "5Min", "1d": "1Day"}[tf]
        end = self._clip(end)
        if tf == "1d":
            # Alpaca stamps a daily bar at 04:00 New York. A request that
            # starts at the session open misses the FIRST day's bar every
            # time (5.170: 7,099 symbols refused for "only 19 daily bars").
            from stockhunter.clock import to_et

            d0 = to_et(start).date()
            start = datetime(d0.year, d0.month, d0.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
        if end <= start:
            return {s: [] for s in symbols}
        out: dict[str, list[Bar]] = {s: [] for s in symbols}
        for i in range(0, len(symbols), BARS_BATCH):
            batch = symbols[i:i + BARS_BATCH]
            params = {"symbols": ",".join(batch), "timeframe": timeframe, "start": _iso(start), "end": _iso(end),
                      "limit": PAGE_LIMIT, "feed": self.feed, "adjustment": "split", "sort": "asc"}
            token = None
            seen_tokens: set[str] = set()
            got = 0
            for _page in range(200):
                if token:
                    params["page_token"] = token
                j = self._get(f"{self.data_url}/v2/stocks/bars", params)
                for sym, rows in ((j or {}).get("bars") or {}).items():
                    for r in rows or []:
                        b = _bar(sym, tf, r)
                        if b is not None:
                            out.setdefault(sym, []).append(b)
                            got += 1
                token = (j or {}).get("next_page_token")
                if max_bars is not None:
                    if got > max_bars:
                        heavy = sorted(((len(v), k) for k, v in out.items() if k in batch), reverse=True)[:3]
                        raise ProviderError("TOO_MANY_BARS", f"{got} bars after {_page + 1} pages > {max_bars} possible for {len(batch)} "
                                            f"symbols; most: {', '.join(f'{k} {n}' for n, k in heavy)}", "/v2/stocks/bars")
                    if token and token in seen_tokens:
                        raise ProviderError("PAGE_LOOP", f"page token returned twice after {_page + 1} pages, {got} bars", "/v2/stocks/bars")
                    if token:
                        seen_tokens.add(token)
                if not token:
                    break
        return out

    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]:
        return self.aggregates_many([symbol], tf, start, end).get(symbol, [])
