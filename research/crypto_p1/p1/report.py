"""Markdown report of one study from its JSON. Every number printed here is read from the JSON a run wrote; the text
blocks describe the method and never state a result."""
from __future__ import annotations

from . import detectors as D
from . import detectors2 as D2
from . import waves as W

HOLDOUT_SENTENCE = "FINAL HOLDOUT 2025-09..2026-11 NOT READ"

TITLE = {"zigzag": "ZigZag pullback plan (plan 5.1)", "fib": "Fibonacci extension + Fibonacci plan (plan 5.2)", "swing": "Swing setups (plan 5.7)",
         "forecast": "Forecast: the fade of a full average daily range (plan 5.10)",
         "wolfe": "Wolfe wave (plan 5.5)", "elliott": "Elliott wave: the two recorded setups (plan 5.6)",
         "trend_pullback": "Strategy trend-pullback-v1 (plan 5.11)", "asia_sweep": "Strategy asia-sweep-v1 (plan 5.11)", "break_retest": "Strategy break-retest-v1 (plan 5.11)",
         "smc_ob_v1": "Strategy smc-ob-v1, the order block after a break of structure (plan 5.11)",
         "smc_ob_v2": "Strategy smc-ob-v2, the order block entered after a rejection and a confirmation (plan 5.11)",
         "range_revert_v2": "Strategy range-revert, NEW VERSION v2 for a 24/7 market (plan 5.11)"}

STRAT_COMMON = "Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them."

METHOD = {
    "zigzag": f"""Ported from the SignalMesh Terminal `zigzag.py` (zigzag-v2, commit ae89d33); a test compares the port with the Terminal's own code bar for bar.

- **Pivot:** a high is a pivot when it is above the {D.ZZ_LOOKBACK} bars before it and price then falls `reversal` x ATR below it before trading above it (a low: the mirror). ATR here is the Terminal's own: the plain 14-bar mean of true range. The pivot EXISTS only from the bar that confirmed it; the search for that bar stops after {D.ZZ_MAX_SCAN} bars.
- **Confirmed vs developing:** confirmed pivots go into an append-only log. The newest leg (from the last confirmed pivot to the extreme since) is returned apart as `UNCONFIRMED — can move` and makes no plan.
- **Labels:** HH / LH against the previous confirmed high, HL / LL against the previous confirmed low.
- **Plan:** after a confirmed HH whose leg started at a HL: BUY LIMIT in the zone {D.ZZ_ZONE[0]:.0%}–{D.ZZ_ZONE[1]:.1%} of the leg back from the HH; SL = that HL − {D.ZZ_SL_ATR} ATR; TP1 = the HH; TP2 = HL + {D.ZZ_TP2_EXT} x leg. Mirror for a LL from a LH. Not made when the confirming bar already closed beyond the far edge of the zone. Not recorded in the first {D.ZZ_WARMUP} bars of a continuous run or before {D.ZZ_MIN_PIVOTS_BEFORE} pivots.
- **Entry price judged here:** ONE limit at the NEAR edge of the zone (50 % back). That is the price the Terminal's own scorer fills at when price comes into the zone; here it must be traded THROUGH.
- **Cancelled before entry:** a close of the study timeframe beyond the SL (the Terminal's rule). **Horizon:** {D.ZZ_HORIZON} bars of the study timeframe from the confirming bar, for entry and result together.
- **Tested family:** reversal 2.0 (start value), 1.5, 2.5, 3.0 ATR.""",
    "fib": f"""Ported from the SignalMesh Terminal `fibplan.py` (fib-plan-v1) on the A-B-C of `studies.fib_extension` (commit ae89d33); a test compares the port with the Terminal's own code.

- **Swings:** confirmed pivots of strength L (a high strictly above the L bars before it and at or above the L bars after it; known L bars later). Alternating list: a more extreme pivot of the same kind replaces the newest.
- **A-B-C:** the three newest pivots, C strictly between A and B (a pullback that holds inside the first leg). Direction = the A→B leg.
- **Extension levels (the study):** C + ratio x (B − A), ratios {", ".join(str(r) for r in D.FIB_RATIOS)} — FIXED, never searched.
- **Plan:** made at the close of the bar that confirms C. STOP entry at B; SL = C; TP1 = C + {D.FIB_TP1} x leg; TP2 = C + {D.FIB_TP2} x leg. Not recorded when price already traded at or through B between C and the confirming bar ("entry already passed"), nor before the pivot list has settled (the Terminal's `settled` rule).
- **Cancelled before entry:** a close of the study timeframe beyond C. **Horizon:** {D.FIB_HORIZON} bars from the confirming bar.
- **Tested family:** pivot strength 5 (start value), 3, 8.""",
    "swing": f"""Ported from the SignalMesh Terminal `swingsetups.py` (swing-setups-v1, commit ae89d33); a test compares the port with the Terminal's own code.

- **Swing:** confirmed pivot of strength {D.SW_L}, known {D.SW_L} bars later; HH / LH / HL / LL against the previous confirmed swing of its kind.
- **Pattern, on the swing bar itself:** at a swing low: hammer (lower wick > body, upper wick < body), inverted hammer, bullish engulfing → BUY; at a swing high: shooting star, hanging man, bearish engulfing → SELL.
- **Plan:** entry = the close of the confirming bar; SL = swing extreme ∓ {D.SW_SL_ATR} ATR(14, Wilder); TP1 = 1R; TP2 = the newest confirmed opposite swing when it lies beyond TP1, else 2R. Recorded only past the first {D.SW_WARMUP} bars of a continuous run and when the previous same-kind and opposite swings are within {D.SW_NEAR} bars (the Terminal's `trusted` rule). Horizon {D.SW_HORIZON} bars.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the confirming bar closed (the brief: no entry on the bar that made the setup). Levels stay as planned from the close; R = |close − SL|.
- **One variant only** (strength {D.SW_L}): plan 5.7 declares no family.""",
    "forecast": f"""Ported from the SignalMesh Terminal `forecast.py` (daily-forecast-v1's own fade rule, commit ae89d33) with the UTC day in place of the broker's MT5 day; a test compares the port with the Terminal's `fade_scenarios` day by day.

- **ADR:** the mean high − low of the last {D2.ADR_LEN} completed UTC days before the day (daily bars from the 1m bars that exist; a day with no minute at all breaks the average: no forecast, never a shorter mean).
- **The scored part:** on the first closed bar of the study timeframe on which the UTC day's range reaches ADR, FADE the extreme that bar made (a new high = SELL, a new low = BUY; both in one bar: by the bar's colour). Entry = that bar's close; stop {D2.FADE_STOP_ADR} ADR beyond the day's extreme; TP1 {D2.FADE_TP1_ADR} ADR and TP2 {D2.FADE_TP2_ADR} ADR back; the plan ends with the UTC day; it needs {D2.FADE_MIN_BARS} or more bars left; at most one a day.
- **Not ported (declared):** the snap of top / bottom to a 4h swing or yesterday's extreme and the rotation ranking are DISPLAY parts with no entry; they are not scored here.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **Tested family (both declared in plan 5.10 before any result):** `all` = every day together (start value); `split` = weekdays and weekend days averaged apart (the last {D2.ADR_LEN} completed days of the day's own kind).""",
    "wolfe": f"""Ported from the SignalMesh Terminal `studies.py` (`wolfe`, and the recording rule of `WolfeModule`, commit ae89d33); a test compares every recorded plan with the Terminal's own module.

- **Pattern:** five alternating confirmed pivots (a pivot is confirmed `strength` bars after it) meeting fixed inequalities (a falling wedge for a buy: 3 below 1, 5 below 3, 4 below 2 and above 1, line 2-4 steeper than line 1-3, point 5 within {W.WW_TOL_PCT:.0f} % of the pattern height of line 1-3); the two lines must meet after point 5 and within {W.WW_MAX_APEX:g} pattern length.
- **Plan:** entry = the close of the detecting bar; stop = point 5 ∓ {W.WW_SL_ATR} ATR(14, Wilder); TP1 / TP2 = the nearer / further of point 4 and the 1-4 line at the apex; the plan lives until one pattern length after the apex. Four points only = DEVELOPING: no levels, never recorded.
- **Not a setup, counted and left out:** a detection whose entry is not between its stop and TP1 (the Terminal's journal refuses it), and the first {W.JOURNAL_WARMUP} bars of a run.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the detecting bar closed.
- **Tested family (plan 5.5, declared before any result):** strength 5, 8, 10 (10 is the Terminal's).""",
    "elliott": f"""Ported from the SignalMesh Terminal `studies.py` (`elliott`, and the recording rule of `ElliottModule` / elliott-setups-v2, commit ae89d33); a test compares every recorded plan and the count of every event with the Terminal's own.

- **A strict rule set, not the full theory:** counts on confirmed pivots only (strength {W.EW_L}); wave 1 at least {W.EW_MIN_ATR:g} ATR; wave 2 inside wave 1 and retracing at least {W.EW_MIN_W2} %; wave 3 beyond wave 1; wave 4 above wave 1's end; wave 3 not the shortest.
- **Setup A, wave-3 TRIGGER (with the impulse):** the first close beyond the wave-1 end while a 1-2 count is alive. Stop = the wave-2 end; targets 1.0 and 1.618 x wave 1 from the wave-2 end.
- **Setup B, FIVE WAVES DONE (against the impulse):** on the bar that confirms the fifth wave. Stop = the wave-5 end; targets 38.2 % and 61.8 % of the whole move.
- **Horizon:** {W.EW_HORIZON_X} x the bars the count took (10 to 2000). A trigger whose close is already beyond the first target is not a setup. Wave-4 and wave-5 stages are not setups and are not scored.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **One variant** (the Terminal's values): plan 5.6 declares no family. The two setups are pooled in the verdict, as the Terminal's journal pools them; section 5.4 shows them apart.""",
    "trend_pullback": STRAT_COMMON + """

- **Setup:** a zigzag-v2 leg that ends in a HH from a HL (or a LL from a LH), with the daily EMA 50 above (below) the daily EMA 200 on UTC-day closes completed before the bar, and a pivot the leg broke lying within 0.5 ATR of the leg's 61.8 % retracement.
- **Plan:** zone = the 61.8 % level and 0.1 ATR beyond it; stop = the leg's start ∓ 0.5 ATR; TP1 = the leg's end; TP2 = 127.2 % of the leg; 60 bars. Skipped when the bar already closed through the zone.
- **Declared difference:** the Terminal's daily bars are the broker's days; here they are UTC days, and the EMA has run since 2020-09-01, so no plan exists before 200 UTC days are closed (2021-03).""",
    "asia_sweep": STRAT_COMMON + """

- **Setup:** the range of 00:00–06:00 UTC (at least 80 % of its bars present, not wider than 1.2 x the 14-day ATR of UTC days); between 07:00 and 10:00 UTC a bar trades at least 0.2 ATR beyond that range and closes back inside it. The first such bar of the day only.
- **Plan:** zone = the middle of that bar and 0.05 ATR beyond; stop = the bar's extreme ∓ 0.3 ATR; TP1 = the other side of the Asian range; TP2 = the previous UTC day's high / low when it lies beyond TP1, else 2R; 12 hours.
- **Its premise is a forex one** (a quiet Asian session swept by London); crypto trades through those hours. Tested, not assumed.""",
    "break_retest": STRAT_COMMON + """

- **Setup:** a bar whose body is over 60 % of its range and whose RSI(14, simple-mean form) is in (55, 72] for a buy / [28, 45) for a sell closes through a confirmed swing (strength 5, within 100 bars) that at least one other swing of its kind touched within 0.25 ATR; the same level not again within 50 bars.
- **Plan:** zone = the broken level and 0.1 ATR beyond; stop = the level ∓ 1 ATR; TP1 = 1.5R; TP2 = the next swing beyond TP1, else 2.5R; 30 bars.""",
    "smc_ob_v1": STRAT_COMMON + """

- **Setup:** on the bar whose CLOSE breaks an external swing (strength 5), reading the 300 bars before it only: the break before it went the same way (a BOS, not a CHoCH), and the leg's order block (the last opposite-coloured candle within 10 bars before the leg's origin) exists and was not the block of an earlier break.
- **Plan:** zone = the block's low..high; stop = its far edge ∓ 0.5 ATR; TP1 = the broken level (no plan when that is under 1R from the middle of the block); TP2 = 127.2 % of the leg; 60 bars.
- smc-ob-v2 (the same block, entered only after a rejection and a confirmation) is a separate study: `reports/smc_ob_v2.md`.""",
    "smc_ob_v2": """Ported from the SignalMesh Terminal `strategies.py` (`smc_order_block_v2`, commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on 15m and 1h only, and so does this study. **One variant: tested as it is, nothing searched.**

- **Setup:** smc-ob-v1's block (same swings, same break of structure, same block; v1's own 1R filter is not applied). From the bar after the break, for at most 60 bars: price trades into the block; a REJECTION candle forms in it (it closes away from the block and its wick on the block's side is at least 35 % of its range); within 2 bars a bar CLOSES beyond the rejection candle's far end. A bar that closes beyond the block's far edge first ends the setup.
- **Plan:** entry at the close of the confirmation bar (judged here as a MARKET fill at the next 1m open: taker fee and slippage); stop = the block's far edge, or the extreme since the touch when that is farther, ∓ 0.5 ATR; TP1 = 1.6R; TP2 = the leg's 127.2 % extension when it lies beyond TP1, else 2.5R; 60 bars from the entry.
- **Declared:** a plan is recordable when its BREAK lies at least 300 bars into a contiguous run of complete bars (the Terminal's rule on its loaded series).""",
    "range_revert_v2": """A NEW VERSION, declared in plan 5.11 before any result: range-revert-v1 finds the week by a gap of 24 hours, which a 24/7 market never has (it could never fire), and weights by tick volume. **v2 changes two things and nothing else:** the week's anchor is Monday 00:00 UTC, and the VWAP weights are the exchange's base volume (a bar with no trade weighs nothing). A test shows v2 gives v1's plans exactly on bars whose only 24-hour gap ends on a Monday 00:00. **One variant, nothing searched.** 1h only, as v1.

- **Setup:** from the tenth bar of the UTC week, with the 4h ADX(14, simple-mean form) of the last CLOSED 4h bar under 22: the previous bar traded at or beyond the ±2 SD band of the week's anchored VWAP with RSI(14) under 30 / over 70, and this bar closed back inside the band.
- **Plan:** entry at that close (judged as a MARKET fill at the next 1m open); stop = the two bars' extreme ∓ 0.75 ATR; TP1 = the VWAP; TP2 = the VWAP ± 1 SD; 24 bars.
- **Declared:** the VWAP is v1's arithmetic (typical price of the 1h bar x volume), not the exact quote / base sum; `reports/volume.md` measures the difference (median under 1 bp on a UTC week). A week whose Monday 00:00 bar is not in a contiguous run of complete bars has no anchor and no plan.""",
}

DATA_SRC = ("Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), "
            "2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, "
            "so every timeframe is the same trades. One venue: a result here is Binance spot's, not \"the market's\". See `DATA_MANIFEST.md` for files, checksums and holes.")

COMMON_LIMITS = [
    "**Spread is an ASSUMPTION** (BTC 1 bp, ETH 1 bp, SOL 2 bps), not a measurement: the kline archive holds no order book. Fees are the published standard 0.10 % maker / 0.10 % taker; the owner's real tier is NOT KNOWN. Slippage 5 bps per round trip is an assumption too.",
    "**Fills are simulated from 1m OHLC.** A LIMIT needs a trade strictly through it (the scanner asks for one tick; no historical tick table exists here); a STOP fills on a touch, at the open when the minute opened beyond it. Queue position, partial fills and the real book are NOT modelled.",
    "**Exit rule = the scanner's own (cryptohunter/signals.py):** TP1 is a marker only; the whole position leaves at TP2 or at the stop; the stop is never moved; a trade still open at the horizon is marked to the last 1m close (EXPIRED, counted in R). No half-off at TP1.",
    "**AMBIGUOUS** (the entry bar also reached the stop; or stop and a target inside one 1m bar) is counted and excluded from R, as the scanner does. In the bar that fills a LIMIT / STOP a target does not count.",
    "**Intervals are a CLUSTER bootstrap by UTC week** of the setup (2000 resamples, seeded), chosen because plans overlap in time; this is the stricter reading of \"bootstrap 95 % interval\". Dependence longer than a week (H4 horizons run for days) is NOT removed, so H4 intervals are still too narrow by an unknown amount.",
    "**Baseline:** 20 random bars per real trade from the same asset, timeframe, segment (TRAIN or VALIDATE) and regime cell, same direction / entry type / horizon, same distances in ATR(14, Wilder) units. Random plans that do not fill are dropped, as unfilled real plans are. The baseline does not hold the HOUR of day fixed.",
    "**\"real − baseline\" in net R is not purely directional.** The random twin's stop is scaled by the ATR at its own bar; setups that cluster at high-ATR moments pay fewer R of cost than their twins. Table 5.3b shows the difference before costs. The selection statistic (declared before any result) is the NET difference and was not changed after this was seen.",
    "**The fill model itself moves gross R a little** on the smallest timeframes: an order is filled at exactly its trigger price although price has already stepped past it. `reports/fill_engine_null_check.md` runs the same code on a synthetic random walk (no edge by construction) and shows the sign: positive for STOP entries, negative for LIMIT entries. A gross R that the random twins share is that, not an edge.",
    "**Segment rule (stricter than the brief):** a plan whose horizon runs past the end of its segment is CENSORED — no TRAIN result uses VALIDATE prices and no VALIDATE result needs the holdout.",
    "**Volatility regime is UNKNOWN for the first 378 days** (2020-09-01 .. 2021-09-13: a year of daily ATR % does not exist yet) and trend for the first 31 days; those trades are their own cell. Daily bars for the regime labels use the minutes that exist on days with an exchange halt (labels only; no study bar is built across a missing minute).",
    "**Holes:** a timeframe bar containing a missing minute is incomplete; detectors restart after it (with their warm-up) and a plan alive across a missing minute is a BREAK (no result).",
    "**n under 100 is THIN** (Evidence Law); under 20 is CANNOT SEPARATE. A PROVISIONAL verdict is from VALIDATE only and is not a statement about the holdout.",
]

PERP_LIMITS = [
    "**PERP is another market than SPOT**: its own prices, its own volume, its own fees. No SPOT number is used here and none of these belongs in a SPOT table.",
    "**Perpetual fees are an ASSUMPTION**: Binance's published standard USD-M rates (maker 0.02 %, taker 0.05 %); the owner's real tier is NOT KNOWN.",
    "**Funding** is charged at the archive's own settlement timestamps (a position filled in an earlier minute and still open at the settlement pays or receives rate x notional). The notional is the 1m OPEN of the settlement minute: the archive holds no mark price, so this differs from Binance's own figure by (mark − last) at that second. Funding is charged once (not doubled in the x2 column).",
    "**Liquidation, margin and leverage are NOT modelled**: R is the price distance to the stop, as on SPOT.",
    "**SOL perpetual:** first bar 2020-09-14 and two holes of whole days (2022-02-26, 3 days; 2022-04-01, 2 days) in the archive; bars across them are incomplete and plans alive across them are BREAK.",
]

STUDY_LIMITS = {
    "zigzag": ["A pivot is always known late (the lag table below is measured on TRAIN). In a fast move price has left the zone before the plan exists: those plans are skipped, not chased.",
               "The Terminal's zone is 50–61.8 %; this harness judges a single limit at the 50 % edge. A deeper limit (61.8 %) is a different plan and was NOT tested.",
               "The zigzag's own ATR is the Terminal's 14-bar mean of true range; the baseline distances use Wilder ATR(14). Both are stated; neither was tuned."],
    "fib": ["The stop at C can be far from B: R is large in price, so cost in R is small on big legs and large on small ones.",
            "An outside bar can be both a pivot high and a pivot low; the Terminal's list then takes the low first and the high second, so two of A, B, C can be ONE bar whose inner order is unknown. Such plans are kept (the Terminal makes them) and counted in the JSON (`same_bar_pivots`).",
            "Only TP1 = 1.0 and TP2 = 1.618 are scored as a plan. The other four fixed ratios are levels of the study, not targets of a tested plan."],
    "swing": ["Entry is at the close: there is no waiting state, so every recordable setup becomes a trade.",
              "With-structure (BUY at HL, SELL at LH) and against-structure setups are shown apart below; the verdict is for all setups together, as the Terminal records them.",
              "1R on M1–M5 is often smaller than the round-trip cost; see `median cost in R`."],
    "forecast": ["One plan a day at most, so n is small: about 1,090 days in TRAIN and 730 in VALIDATE before any day without a signal is taken off. On H4 the day has six bars and only its first two can make a plan.",
                 "The stop is a quarter of ADR beyond the extreme and TP2 half an ADR back: reward to risk depends on where the bar closed, and is below 1 when it closed far from the extreme.",
                 "The random twin has the same distances and the same number of bars left, but NOT the same hour of day and NOT the condition \"the day's range is full\".",
                 "The Terminal's forecast uses the broker's day; this is the UTC day, so no result here says anything about the MT5 version."],
    "wolfe": ["The Terminal's own measured test of this detector ran on synthetic shapes, \"not a market\"; this is its first run on market bars.",
              "**Always late:** a pattern is detected `strength` bars after point 5 at the earliest; the report's entry is the close of that bar.",
              "A rare pattern: cells under 20 plans are CANNOT SEPARATE and cells under 100 are THIN; three strengths were tried, so the selected one is a best of 3 on TRAIN.",
              "The apex is a bar count from two lines through four pivots; a small change in a pivot moves the target (the 1-4 line at the apex) a long way."],
    "elliott": ["My expectation before the run, written in plan 5.6: the weakest of the twelve.",
                "Two different setups are pooled (one with the impulse, one against it); 5.4 splits them, and each half is a smaller sample.",
                "Setup A's stop is the wave-2 end, which can be far: R is large in price, so costs in R are small and the target (1.0 x wave 1 from wave 2) can be under 1R.",
                "**A mean in R can be ruled by a handful of plans.** Setup B's stop is the wave-5 end and its entry is the close of the bar that confirms it, so the two can lie within a tick of each other: measured on BTC M1 SPOT VALIDATE, 59 of 12,892 plans have a stop under 1 basis point from the entry (58 of them setup B), 9 under 0.1 bp. Fees over such a risk are hundreds of R; that is why that cell's mean net R and its interval are so wide. The plans are the Terminal's own and are not filtered here (a filter chosen after seeing this would be tuning).",
                "Plan 5.6: if it does not beat the random baseline out of sample, it is drawn as a label with NO plan lines, or not shipped."],
    **{k: ["**None of the Terminal's strategies is validated even on MT5 data** (its own code says NOT PROVEN); this is their first test with fees.",
           "One variant and the Terminal's own timeframes: 3 assets x the timeframes shown. Nothing was selected, so TRAIN is a second sample rather than a training set; the verdict still reads VALIDATE only.",
           "A plan the Terminal marks not recordable (made in the first bars of a loaded series) is left out here too; here \"loaded series\" is a contiguous run of complete bars.",
           "Daily and 4h context is built on the UTC grid from Binance bars; the Terminal's is the broker's. No result here says anything about the MT5 version."]
       for k in ("trend_pullback", "asia_sweep", "break_retest", "smc_ob_v1", "smc_ob_v2", "range_revert_v2")},
}


def f(x, nd=3):
    return "—" if x is None else f"{x:+.{nd}f}"


def ci(t, nd=3):
    if not t or t[0] is None:
        return "—"
    if t[1] is None:
        return f"{t[0]:+.{nd}f} [no interval]"
    return f"{t[0]:+.{nd}f} [{t[1]:+.{nd}f}, {t[2]:+.{nd}f}]"


def pct(x):
    return "—" if x is None else f"{100 * x:.1f} %"


def _row(sym, tf, val, r, extra=""):
    amb = r["status_counts"]["AMBIGUOUS"]
    b = r["baseline"]
    t = r.get("t_diff1")
    return (f"| {sym[:3]} | {tf} | {val} | {r['n']} | {amb} | {pct(r['tp1_rate'])} | {ci(r['gross'])} | {ci(r['net1'])} | {ci(r['net2'])} | "
            f"{f(b.get('mean_net1_matched'))} | {ci(r['diff1'])} | {'—' if t is None else f'{t:+.2f}'} |{extra}")


HEAD = ("| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|")


def write_report(rep: dict, path: str) -> None:
    study = rep["study"]
    cfg = rep["config"]
    combos = [c for c in rep["combos"] if not c.get("error")]
    failed = [c for c in rep["combos"] if c.get("error")]
    values = cfg["variants"][study]["values"]
    param = cfg["variants"][study]["param"]
    n_combo = len(rep["combos"])
    L = []
    A = L.append
    market = rep.get("market", "SPOT")
    name = rep.get("name", study)
    perp = market == "PERP"
    ccfg = {**cfg, **cfg.get("perp_costs", {})} if perp else cfg
    A(f"# {TITLE[study]} — P1 offline report" + (" — USD-M PERPETUAL" if perp else "") + "\n")
    A(f"Generated {rep['generated_utc']} · version `{rep['version']}` · run wall-clock {rep['wall_seconds']} s · market {market} · venue Binance · source data.binance.vision "
      + ("USD-M futures 1m klines + fundingRate." if perp else "1m klines."))
    A(f"Search period {rep['search_period']}. TRAIN {rep['train']} · VALIDATE {rep['validate']}. **{HOLDOUT_SENTENCE}.**")
    A("RESEARCH — NON-EXECUTABLE. Every number below was read from `" + f"reports/{name}.json" + "`, written by the run named above.\n")
    verd = {}
    for c in combos:
        verd[c["verdict"]["verdict"]] = verd.get(c["verdict"]["verdict"], 0) + 1
    A("## 1. Suitable for crypto?\n")
    A("**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike "
      "(no symbol table, no session, no broker hours).")
    A(f"**As a plan to trade: decided by the test, not by this sentence.** Of {n_combo} asset x timeframe combinations the PROVISIONAL verdicts are: "
      + (", ".join(f"{k}: {v}" for k, v in sorted(verd.items())) or "none") + (f"; FAILED TO RUN: {len(failed)}" if failed else "") + ". See section 7.\n")
    A("## 2. Required data source\n")
    A((DATA_SRC.replace("Binance SPOT 1m klines", "Binance USD-M PERPETUAL 1m klines and the funding-rate history").replace("Binance spot's", "Binance's USD-M perpetual's") if perp else DATA_SRC) + "\n")
    A("## 3. Calculation method\n")
    A(METHOD[study] + "\n")
    A("**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch "
      "(at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. "
      "Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. "
      f"R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|" + (" − funding" if perp else "") + f"; cost = fee in ({ccfg['maker_fee_bps']} bps maker for a limit, {ccfg['taker_fee_bps']} bps taker for a stop / market) "
      f"+ fee out (maker at the target, taker at the stop or at expiry) + {cfg['slippage_bps_round_trip']} bps slippage + the ASSUMED spread ({', '.join(f'{k[:3]} {v} bp' for k, v in cfg['spread_bps'].items())}) "
      f"per market-order crossing; everything again at cost x{cfg['cost_multipliers'][1]}. "
      f"Baseline K = {cfg['baseline_k']}, base RNG seed {cfg['base_seed']} (the full seed of every cell is in the JSON), bootstrap {cfg['bootstrap_resamples']} resamples.\n")
    A("## 4. Recommended starting values (from TRAIN selection only)\n")
    A("\"Start value\" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); "
      "never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.\n")
    A(f"| asset | tf | selected `{param}` | why |\n|---|---|---|---|")
    for c in combos:
        A(f"| {c['symbol'][:3]} | {c['tf']} | {c['selected_value']} | {c['selection_reason']} |")
    A("")
    A("## 5. Historical results\n")
    tot_var = sum(len(c["variants"]) for c in combos)
    A(f"**Selection bias disclosed:** variants tried per combination: {len(values)} ({', '.join(str(v) for v in values)}); combinations (asset x timeframe) tested: {n_combo}; "
      f"variant runs in total: {tot_var}. If nothing here had any edge, a 5 % test over {n_combo} combinations would still pass about **{0.05 * n_combo:.2f}** of them by chance alone.\n")
    A("### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant\n")
    A(HEAD)
    for c in combos:
        for i, v in enumerate(c["variants"]):
            mark = " **selected**" if i == c["selected_index"] else ""
            A(_row(c["symbol"], c["tf"], f"{v['value']}{mark}", v["TRAIN"]))
    A("")
    A("### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)\n")
    A(HEAD)
    for c in combos:
        A(_row(c["symbol"], c["tf"], c["selected_value"], c["VALIDATE"]))
    A("")
    A("### 5.3 What happened to every plan (selected variant)\n")
    A("| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in combos:
        for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
            s = r["status_counts"]
            mc, mr = r.get("median_cost_r1"), r.get("median_risk_atr")
            A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {r['n_plans_judged']} | {s['UNFILLED']} | {s['INVALIDATED']} | {s['AMBIGUOUS']} | {s['SL']} | {s['TP2']} | {s['EXPIRED']} | {s['BREAK']} | {s['CENSORED']} | "
              f"{'—' if mc is None else f'{mc:.3f}'} | {'—' if mr is None else f'{mr:.2f}'} |")
    A("")
    A("### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)\n")
    A("AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the "
      "same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "
      "\"certain\" adds those; \"all\" reads every AMBIGUOUS plan as its stop (the worst case).\n")
    A("| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in combos:
        for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
            a = r.get("ambiguous_sensitivity")
            if not a:
                continue
            ce, al = a["certain_losses_counted"], a["all_ambiguous_as_stop"]
            A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {r['n']} | {al['n_added']} | {ce['n_added']} | {f(r['gross'][0])} | {f(ce['gross'])} | {f(al['gross'])} | {f(r['net1'][0])} | {f(ce['net1'])} | {f(al['net1'])} |")
    A("")
    if perp:
        A("### 5.3f Funding (selected variant): the holding cost inside net R\n")
        A("| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |\n|---|---|---|---|---|---|")
        for c in combos:
            for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
                fu = r.get("funding")
                if fu:
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {fu['mean_funding_r']:+.4f} | {fu['mean_settlements_per_trade']:.2f} | {pct(fu['share_of_trades_with_a_settlement'])} |")
        A("")
    A("### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)\n")
    A("A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in "
      "price and the same fee is fewer R: \"real − baseline\" in NET R then contains a cost term that is not a directional edge. The gross column removes it.\n")
    A("| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |\n|---|---|---|---|---|---|---|---|")
    for c in combos:
        for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
            bb = r["baseline"]
            A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {f(r['gross'][0])} | {f(bb.get('mean_gross_matched'))} | {ci(r.get('diff_gross'))} | {f(r.get('mean_cost_r1'))} | {f(bb.get('mean_cost_r1_matched'))} |")
    A("")
    if study == "zigzag":
        A("### 5.4 How late a pivot is confirmed (TRAIN, bars of the timeframe) and pivot stability on real bars\n")
        A("| asset | tf | variant | pivots | median lag | mean lag | 90th pct | max |\n|---|---|---|---|---|---|---|---|")
        for c in combos:
            for v in c["variants"]:
                g = v.get("pivot_lag_bars_TRAIN")
                if g:
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {v['value']} | {g['n_pivots']} | {g['median']:.0f} | {g['mean']:.1f} | {g['p90']:.0f} | {g['max']:.0f} |")
        A("")
    if study in ("swing", "elliott"):
        A("### 5.4 With the structure / against it (descriptive split of the same trades; no verdict)\n" if study == "swing" else
          "### 5.4 The two setups apart: \"with\" = setup A, the wave-3 trigger; \"against\" = setup B, five waves done (descriptive split; no verdict)\n")
        A("| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |\n|---|---|---|---|---|---|---|---|---|")
        for c in combos:
            for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
                sp = r.get("structure_split")
                if sp:
                    w, a = sp["with_structure"], sp["against_structure"]
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {w['n']} | {f(w['mean_net1'])} | {f(w['mean_diff1'])} | {a['n']} | {f(a['mean_net1'])} | {f(a['mean_diff1'])} |")
        A("")
    A("### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)\n")
    A("| asset | tf | prefix N | added M | plans compared | plans that differ |" + (" pivots compared | pivots that differ |" if study == "zigzag" else "") + "\n|---|---|---|---|---|---|" + ("---|---|" if study == "zigzag" else ""))
    for c in combos:
        p = c["prefix_check_real_bars"]
        A(f"| {c['symbol'][:3]} | {c['tf']} | {p['N']} | {p['M']} | {p['plans_compared']} | {p['plans_differ']} |" + (f" {p['pivots_compared']} | {p['pivots_differ']} |" if study == "zigzag" else ""))
    A("")
    A("### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)\n")
    A("Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.\n")
    A("| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |\n|---|---|---|---|---|---|---|---|---|")
    for c in combos:
        for name, r in sorted(c["VALIDATE"]["cells"].items()):
            iv = r.get("net1_ci")
            A(f"| {c['symbol'][:3]} | {c['tf']} | {name} | {r['n']} | {f(r['mean_gross'])} | {f(r['mean_net1'])} | "
              f"{'—' if not iv or iv[0] is None else f'[{iv[0]:+.3f}, {iv[1]:+.3f}]'} | {f(r['mean_diff1'])} | {r['read']} |")
    A("")
    A("## 6. Known limits\n")
    for x in STUDY_LIMITS[study] + (PERP_LIMITS if perp else []) + [y.replace("Fees are the published standard 0.10 % maker / 0.10 % taker", "Fees: see the perpetual's own line above") if perp else y for y in COMMON_LIMITS]:
        A(f"- {x}")
    if failed:
        A("- **FAILED TO RUN (NOT DONE):** " + "; ".join(f"{c['symbol']} {c['tf']}: {c['error']}" for c in failed))
    A("")
    A("## 7. PROVISIONAL verdict per asset × timeframe\n")
    A("From VALIDATE only, for the TRAIN-selected variant. ROBUST (provisional) needs ALL of: net mean R > 0 with its 95 % lower bound > 0 at cost x1; net mean R > 0 at cost x2; "
      "real − baseline lower bound > 0. NOT WORTH THE COST: gross lower bound > 0 but net x1 ≤ 0. n < 20: CANNOT SEPARATE. 20 ≤ n < 100: THIN — under 100, not enough to judge.\n")
    A(f"| asset | tf | `{param}` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |\n|---|---|---|---|---|---|---|---|")
    n_nwc_shared = 0
    for c in combos:
        v = c["verdict"]
        dg = c["VALIDATE"].get("diff_gross") or [None, None, None]
        if dg[0] is None or dg[1] is None:
            note = "—"
        elif dg[1] > 0:
            note = f"real gross above the twins' ({dg[0]:+.3f}, lower bound {dg[1]:+.3f})"
        elif dg[2] < 0:
            note = f"real gross BELOW the twins' ({dg[0]:+.3f}, upper bound {dg[2]:+.3f})"
        else:
            note = f"not different from the twins' ({dg[0]:+.3f} [{dg[1]:+.3f}, {dg[2]:+.3f}])"
        if v["verdict"] == "NOT WORTH THE COST" and not dg[1] > 0:
            n_nwc_shared += 1
        A(f"| {c['symbol'][:3]} | {c['tf']} | {c['selected_value']} | {c['VALIDATE']['n']} | **{v['verdict']}** | {'THIN: under 100, not enough to judge' if v['thin'] else ''} | {v['why']} | {note} |")
    for c in failed:
        A(f"| {c['symbol'][:3]} | {c['tf']} | — | — | **NOT DONE** | | {c['error']} | |")
    n_nwc = sum(1 for c in combos if c["verdict"]["verdict"] == "NOT WORTH THE COST")
    if n_nwc:
        A("")
        A(f"**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In {n_nwc_shared} of the {n_nwc} such rows the real gross R "
          "is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; "
          "see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. "
          f"In the other {n_nwc - n_nwc_shared} it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.")
    A("")
    A(f"Chance alone at 5 % over {n_combo} combinations: about {0.05 * n_combo:.2f} passes. A \"no edge\" row is a valid result.\n")
    A(f"**{HOLDOUT_SENTENCE}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":                 # re-write a report's markdown from its JSON (no computation): python -m p1.report <name>
    import json
    import os
    import sys

    from .common import REPORTS
    for _study in sys.argv[1:]:
        with open(os.path.join(REPORTS, f"{_study}.json")) as _f:
            write_report(json.load(_f), os.path.join(REPORTS, f"{_study}.md"))
        print("written", _study)
