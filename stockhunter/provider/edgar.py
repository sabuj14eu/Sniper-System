"""SEC EDGAR — official filings, free, read-only (5.179; approved in principle by Shyam 2026-10-21).

Fair-access policy: a User-Agent that names a person or company AND a contact e-mail
("Brother Bot you@example.com"), at most 10 requests per second. Without the header the
host answers 403, so an empty `BB_STOCKHUNTER_SEC_USER_AGENT` makes this adapter NOT
CONFIGURED and every filing check reads UNAVAILABLE — never "no filings".

Endpoints: https://www.sec.gov/files/company_tickers.json (ticker → CIK, cached a day)
and https://data.sec.gov/submissions/CIK##########.json (the recent filings with form,
items, filingDate, acceptanceDateTime, accessionNumber, primaryDocument). A filing's link
is https://www.sec.gov/Archives/edgar/data/<cik>/<accession-without-dashes>/<primaryDocument>.
EDGAR has no UPCOMING earnings dates; it has the 8-K Item 2.02 that announces results.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import httpx

from stockhunter.provider.base import ProviderError

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
RELEVANT_FORMS = ("8-K", "8-K/A", "10-Q", "10-K", "6-K", "10-Q/A", "10-K/A")
ITEM_WORDS = {"2.02": "Results of Operations (earnings release)", "1.01": "Material definitive agreement",
              "2.01": "Completion of acquisition or disposition", "5.02": "Officer/director change",
              "7.01": "Regulation FD disclosure", "8.01": "Other events", "2.05": "Exit or disposal costs",
              "4.02": "Non-reliance on prior financials", "3.01": "Delisting notice"}
MIN_INTERVAL_S = 0.11   # under 10 requests per second


class EdgarClient:
    name = "sec-edgar"

    def __init__(self, user_agent: str, client: httpx.Client | None = None, timeout: float = 15.0, sleep=time.sleep):
        self.user_agent = (user_agent or "").strip()
        self._client = client or httpx.Client(timeout=timeout, follow_redirects=True)
        self._sleep = sleep
        self._last = 0.0
        self._tickers: dict[str, dict] = {}
        self._tickers_at: datetime | None = None
        self.calls = 0

    @property
    def configured(self) -> bool:
        return bool(self.user_agent) and "@" in self.user_agent

    def _get(self, url: str) -> dict:
        if not self.configured:
            raise ProviderError("CONFIG", "SEC EDGAR NOT CONFIGURED — BB_STOCKHUNTER_SEC_USER_AGENT must name a person "
                                          "and a contact e-mail (the SEC fair-access policy)", url)
        gap = MIN_INTERVAL_S - (time.monotonic() - self._last)
        if gap > 0:
            self._sleep(gap)
        self._last = time.monotonic()
        self.calls += 1
        try:
            r = self._client.get(url, headers={"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate",
                                               "Accept": "application/json"})
        except httpx.TimeoutException as exc:
            raise ProviderError("TIMEOUT", type(exc).__name__, url)
        except httpx.HTTPError as exc:
            raise ProviderError("HTTP_ERROR", f"{type(exc).__name__}: {str(exc)[:120]}", url)
        if r.status_code in (401, 403):
            raise ProviderError("AUTH", f"EDGAR refused ({r.status_code}) — the User-Agent must carry a name and an e-mail", url, r.status_code)
        if r.status_code == 429:
            raise ProviderError("RATE_LIMIT", "429 from EDGAR", url, 429)
        if r.status_code == 404:
            raise ProviderError("NOT_FOUND", "404 from EDGAR", url, 404)
        if r.status_code != 200:
            raise ProviderError("HTTP_ERROR", f"{r.status_code} from EDGAR", url, r.status_code)
        try:
            return r.json()
        except ValueError:
            raise ProviderError("PARSE", "non-JSON body from EDGAR", url, r.status_code)

    def cik_of(self, symbol: str) -> int | None:
        now = datetime.now(timezone.utc)
        if not self._tickers or self._tickers_at is None or now - self._tickers_at > timedelta(hours=24):
            j = self._get(TICKERS_URL)
            self._tickers = {str(v.get("ticker", "")).upper(): v for v in (j or {}).values() if isinstance(v, dict)}
            self._tickers_at = now
        row = self._tickers.get(symbol.upper().replace(".", "-"))
        return int(row["cik_str"]) if row else None

    def recent_filings(self, symbol: str, since: datetime, forms: tuple = RELEVANT_FORMS) -> list[dict]:
        """Relevant filings accepted since `since` — FACTS with the regulator's own timestamps and links."""
        cik = self.cik_of(symbol)
        if cik is None:
            raise ProviderError("NOT_FOUND", f"{symbol} is not in the SEC ticker list (no CIK)", TICKERS_URL, 404)
        j = self._get(SUBMISSIONS_URL.format(cik=cik))
        rec = ((j or {}).get("filings") or {}).get("recent") or {}
        out = []
        n = len(rec.get("accessionNumber") or [])
        for i in range(n):
            form = (rec.get("form") or [""] * n)[i]
            if form not in forms:
                continue
            acc_raw = (rec.get("acceptanceDateTime") or [""] * n)[i] or ""
            try:
                accepted = datetime.fromisoformat(acc_raw.replace("Z", "+00:00")) if acc_raw else None
                if accepted and accepted.tzinfo is None:
                    accepted = accepted.replace(tzinfo=timezone.utc)
            except ValueError:
                accepted = None
            filed = (rec.get("filingDate") or [""] * n)[i]
            ref = accepted or (datetime.fromisoformat(filed).replace(tzinfo=timezone.utc) if filed else None)
            if ref is None or ref < since:
                continue
            acc = (rec.get("accessionNumber") or [""] * n)[i]
            items = [x.strip() for x in ((rec.get("items") or [""] * n)[i] or "").split(",") if x.strip()]
            out.append({"form": form, "items": items, "item_words": [ITEM_WORDS.get(x, x) for x in items],
                        "filed": filed, "accepted_at": accepted.isoformat() if accepted else None,
                        "accession": acc, "cik": cik,
                        "url": ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", ""), doc=(rec.get("primaryDocument") or [""] * n)[i]),
                        "source": "sec-edgar", "evidence_kind": "FACT"})
        return out
