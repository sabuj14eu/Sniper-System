# COMEX silver warehouse stocks — source report, 9 Dec 2026 (findings before any code)

Asked by Shyam on 9 Dec 2026 ("COMEX Silver Inventory — implementation task"): an official CME connection, a
historical backfill, a table, validation, and a `COLLECTING_HISTORY` state in the Stress Monitor; "provide a
report showing historical coverage, missing dates, download success rate and source reliability before
deployment". This is that report for what could be reached. **Nothing is built and nothing is deployed.**

## 1. The official CME file — REFUSED, and CME says why

`https://www.cmegroup.com/delivery_reports/Silver_stocks.xls`, asked from the development container on 9 Dec 2026
(12:38 UTC), one plain request:

- DNS and TLS: fine (the request reached CME and was answered in 0.42 s). Redirects: 0.
- **HTTP 403, 602 bytes of JSON, CME's own words:** "This IP address is blocked due to suspected web scraping
  activity associated with it on this CMEgroup.com page. **Use of scripts, software, spiders, robots, avatars,
  agents, tools or other scraping mechanisms is strictly prohibited by CME Group's website Data Terms of Use.** If
  you are attempting to access data or content from the website via automated means or for commercial purposes,
  CME has numerous other methods to deliver the content you require. Please contact CME Group's Global Command
  Center (GCC) at gcc@cmegroup.com".
- Download success rate from here: **0 of 2 requests** (the first, earlier today, was stopped by this container's
  own proxy before it reached CME; the second is the answer above). The file itself: NOT SEEN. Its layout, its
  sheet names, whether it carries received / withdrawn / adjustment columns: NOT KNOWN here.
- From the production box: NOT TESTED. Block C1 (`docs/BLOCKS_2026-12-08_WINDOW_S.md`) asks once, by hand.

**What this means for "download once per business day":** even if the box's address is not blocked today, a
scheduled script against that page is what CME's terms forbid, and a block like the one above can arrive any day
without notice — the source would fail silently in exactly the way the Freshness Law exists for. **A scheduled
CME downloader is therefore NOT proposed.** The ways to hold the official daily numbers that CME's answer leaves
open: (a) ask CME (the address above) for a permitted delivery — his action; (b) a person downloads the daily file
in a browser and hands it to the platform, which keeps every original and never fills a missed day.

## 2. MetalCharts' free weekly CSV — reached, read, kept

`https://metalcharts.org/data/comex-gold-silver-registered-eligible-weekly.csv`, downloaded 9 Dec 2026 12:39 UTC,
14,928 bytes, sha256 `e7559f7608e5e34db067e27761c8d670b3440646e42bba0269fee111328c675d`. The original is kept, byte
for byte, as `docs/data/metalcharts-comex-gold-silver-registered-eligible-weekly_2026-12-09.csv`.

| | silver | gold |
|---|---|---|
| rows | 168 | 44 |
| first / last report date | 22 Sep 2023 / 7 Dec 2026 | 2 Feb 2026 / 7 Dec 2026 |
| cadence | one row per ISO week (`week_start` always a Monday) | the same |
| day of the week reported | Fri 160, Thu 6, Wed 1, Mon 1 (the Monday is the current, unfinished week) | Fri 39, Thu 3, Mon 2 |
| missing weeks | **1: the week of 1 Dec 2025** | 1: the week of 9 Feb 2026 |
| duplicate dates | 0 | 0 |
| registered + eligible = total | on all 168 rows | on all 44 |
| zero or negative values | 0 | 0 |
| range of total | 265.9 M – 531.5 M oz | 22.2 M – 35.6 M oz |
| largest weekly move in total | 21.5 M oz (week to 7 Mar 2025) | 4.0 M oz (week to 25 Sep 2026) |

- **Columns:** `week_start, metal, report_date, registered_oz, eligible_oz, total_oz`. Units: troy ounces, three
  decimals. **No received, withdrawn or adjustment column**: this file cannot say whether registered fell because
  metal left the warehouse or because it was moved to eligible. It can only show the two stocks moving.
- **Provenance:** the page names "CME Group daily metal warehouse stocks reports (COMEX)" as its source. It is a
  third party's copy: **not verified against CME** (see 1). Licence, their words: free to use "as long as you
  include a visible credit link to metalcharts.org". The file "regenerates daily" and its newest row is the
  unfinished week — a row that changes until its week is over.
- **Reliability, as far as one download can say:** internally consistent (sums, order, no duplicates), one hole.
  One download is one witness; whether a past row is ever revised is NOT KNOWN.
- **Depth:** silver from Sep 2023 only. 168 weekly observations.

## 3. Daily history

- MetalCharts sells daily inventory through an API (their "Pro" plan; a key). Their own pages disagree on depth:
  the methodology page says daily warehouse figures are held from February 2026; a mirror says "back to the early
  2000s". NOT VERIFIED either way; nothing was bought or called.
- CME's own archive of past daily files: NOT SEEN (same refusal).
- No free, official, daily history was found.

## 4. What follows for the Stress Monitor (nothing changed)

- His rule: 250 earlier DAILY observations before a percentile, `COLLECTING_HISTORY` until then. With no daily
  source the count of daily observations is 0 and stays 0.
- The weekly file is a different series. Ranking a weekly reading with the daily rule, or counting 168 weeks as
  168 days, would be mixing the two silently — exactly what he ruled out. If it is shown, it is shown as WEEKLY,
  by its own name, with its report date and its credit link, and with no word.
- COMEX stays `NO_SOURCE` in 5.270. That is still the true state.

## 5. The decision that is his

1. **Weekly, now:** store MetalCharts' weekly rows in their own table (his ten fields; the three flow fields
   empty because the source has none), validate them (duplicates, missing weeks, sums), show the newest weekly
   reading on `/stress` as a WEEKLY descriptive reading with the credit link. No percentile, no word.
2. **Official daily, by hand:** a place to hand over the CME file he downloads in his browser; originals kept;
   250 business days (about a year) of `COLLECTING_HISTORY` before a first percentile; a missed day stays missed.
3. **Ask CME** for a permitted delivery (his message to the address in 1).
4. **Daily, bought:** MetalCharts' API key — depth unverified before paying.
5. Leave it `NO_SOURCE`.

Recommended: 1 and 3 together. And every one of them is an update: his word of the same day is "no update until
4 weeks" (6 Jan 2027), so none is deployed before then unless he lifts that.
