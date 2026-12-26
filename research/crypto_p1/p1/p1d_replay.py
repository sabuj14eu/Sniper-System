"""P1d step 2 (P1D_PROTOCOL.md): the Crypto Hunter engine's OWN replay over 2020-09..2025-08, in pieces.

What runs is `cryptohunter.replay.replay` — the scanner's families, levels, cost estimate, market context and fill judge exactly as
the repository holds them, with the committed thresholds. Nothing of the engine is edited, copied or re-implemented here. This
file only
  1. cuts the period into pieces the function can walk (one call over five years is not possible: at every step it re-filters and
     re-computes over everything it has loaded, so its cost grows with the square of the range),
  2. gives each piece its own throw-away in-memory database, filled through the engine's own `upsert_candles` (which REFUSES a
     candle it would refuse live) and judged by the engine's own `validate_coverage` (a series with a gap is GAPPED and the
     function then answers NOT_RUNNABLE itself),
  3. WATCHES the call: every plan object the function builds is kept as it stands when the function returns, with the market
     context and the pair's metrics the function had computed at that step. Watching changes nothing: after every call the
     function's own summary of its plans is compared with the same summary of the watched plans, and a difference stops the run.

The function's own 80 % / 20 % rule is never asked to spend anything (`spend_holdout=False` in every call): each call is given a
range of which the first 80 % is the piece to walk. No file at or after 2025-09-01 exists on disk and the store refuses such a row.

Runs under the application's interpreter (SQLAlchemy, no numpy): everything here is standard library plus the engine.
"""
from __future__ import annotations

import bisect
import csv
import hashlib
import json
import os
import random
import sys
import time
from array import array
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # research/crypto_p1
REPO = os.path.dirname(os.path.dirname(ROOT))      # the repository
BARS_DIR = os.path.join(ROOT, "data", "p1d", "bars")
OUT_DIR = os.path.join(ROOT, "results", "p1d")

SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
TFS = ("4h", "1h", "15m", "5m")
TF_SEC = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
SOURCE = "binance-archive-p1"
UTC = timezone.utc
SEARCH_START = datetime(2020, 9, 1, tzinfo=UTC)
HOLDOUT_START = datetime(2025, 9, 1, tzinfo=UTC)
TRAIN_END = datetime(2023, 9, 1, tzinfo=UTC)

WARMUP_DAYS = 10        # the function's own: it loads candles from (start - 10 days) and demands coverage from there
LEAD_DAYS = 1           # walked before the owned days, so that plans still open at their first minute hold their place
OWN_DAYS = 5            # the days whose plans this piece is the owner of
SAMPLE_STEP = 2         # this pass runs the even-numbered pieces only (P1D_PROTOCOL.md, section 4)
RUNOUT_DAYS = 1         # walked after the owned days, so that every owned plan reaches its end (longest life: 4 h + 12 h)
ENGINE_FILES = ("replay.py", "families.py", "indicators.py", "levels.py", "costs.py", "market.py", "candles.py", "clock.py", "config.py",
                "models.py", "__init__.py")


# ── the pieces ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def schedule(first: datetime = SEARCH_START, last: datetime = HOLDOUT_START, own_days: int = OWN_DAYS, lead_days: int = LEAD_DAYS,
             runout_days: int = RUNOUT_DAYS, warmup_days: int = WARMUP_DAYS) -> list[dict]:
    """Consecutive owned intervals [a, a + own). For each: start = a - lead; the walked window is [start, start + lead + own +
    runout); the range given to the function is that window divided by 0.8 (its own rule walks the first 80 %). A piece exists
    only when (start - warmup) is not before `first` and the range end is not after `last`."""
    out = []
    a = first + timedelta(days=warmup_days + lead_days)
    walk_min = (lead_days + own_days + runout_days) * 1440
    if walk_min % 4:
        raise ValueError("the walked window must be a multiple of four minutes so that it is exactly 80 % of the range")
    while True:
        start = a - timedelta(days=lead_days)
        end = start + timedelta(minutes=walk_min * 5 // 4)
        if end > last:
            break
        out.append({"i": len(out), "own_from": a, "own_to": a + timedelta(days=own_days), "start": start, "walk_to": start + timedelta(minutes=walk_min),
                    "end": end, "data_from": start - timedelta(days=warmup_days)})
        a += timedelta(days=own_days)
    return out


# ── the candle store (plain CSV written by p1d_bars) ───────────────────────────────────────────────────────────────────────────
class Store:
    COLS = ("o", "h", "l", "c", "v", "qv", "tbb", "tbq")

    def __init__(self):
        self.t: dict[tuple[str, str], array] = {}
        self.cols: dict[tuple[str, str], dict[str, array]] = {}
        self.nt: dict[tuple[str, str], array] = {}

    def add(self, symbol: str, tf: str, rows) -> None:
        """rows: iterable of (t, o, h, l, c, v, qv, nt, tbb, tbq), oldest first."""
        t, nt = array("q"), array("q")
        cols = {k: array("d") for k in self.COLS}
        limit = int(HOLDOUT_START.timestamp())
        for r in rows:
            ts = int(r[0])
            if ts >= limit:
                raise RuntimeError(f"{symbol} {tf}: a candle at {ts} is at or after the FINAL HOLDOUT start (2025-09-01 UTC) — refused")
            if t and ts <= t[-1]:
                raise RuntimeError(f"{symbol} {tf}: candles not strictly increasing at {ts}")
            t.append(ts)
            for k, v in zip(("o", "h", "l", "c", "v", "qv"), r[1:7]):
                cols[k].append(float(v))
            nt.append(int(r[7]))
            cols["tbb"].append(float(r[8]))
            cols["tbq"].append(float(r[9]))
        self.t[(symbol, tf)], self.cols[(symbol, tf)], self.nt[(symbol, tf)] = t, cols, nt

    @classmethod
    def from_csv(cls, bars_dir: str = BARS_DIR, symbols=SYMBOLS) -> "Store":
        s = cls()
        for sym in symbols:
            for tf in TF_SEC:
                with open(os.path.join(bars_dir, f"{sym}_{tf}.csv"), newline="") as f:
                    rd = csv.reader(f)
                    next(rd)
                    s.add(sym, tf, rd)
        return s

    def candles(self, symbol: str, tf: str, lo: datetime, hi: datetime) -> list:
        """The engine's own Candle objects with open time in [lo, hi)."""
        from cryptohunter.provider.base import Candle

        t = self.t[(symbol, tf)]
        c = self.cols[(symbol, tf)]
        nt = self.nt[(symbol, tf)]
        i, j = bisect.bisect_left(t, int(lo.timestamp())), bisect.bisect_left(t, int(hi.timestamp()))
        step = timedelta(seconds=TF_SEC[tf])
        out = []
        for k in range(i, j):
            ot = datetime.fromtimestamp(t[k], tz=UTC)
            out.append(Candle(symbol, tf, ot, ot + step, c["o"][k], c["h"][k], c["l"][k], c["c"][k], c["v"][k], c["qv"][k], nt[k], c["tbb"][k], c["tbq"][k]))
        return out


def synthetic_store(days: int, seed: int = 7, first: datetime = SEARCH_START, symbols=SYMBOLS, vol: float = 0.0016) -> Store:
    """MADE-UP random-walk candles (for the timing run and the tests only; never a result): 5m candles, aggregated upwards."""
    s = Store()
    t0 = int(first.timestamp())
    n5 = days * 288
    for si, sym in enumerate(symbols):
        rng = random.Random(seed * 1000 + si)
        price = 100.0 * (si + 1)
        five = []
        for k in range(n5):
            o = price
            c = o * (1 + rng.gauss(0, vol))
            h = max(o, c) * (1 + abs(rng.gauss(0, vol / 2)))
            lo = min(o, c) * (1 - abs(rng.gauss(0, vol / 2)))
            v = 1000.0 * (0.5 + rng.random())
            qv = v * c
            tb = rng.random()
            five.append((t0 + 300 * k, o, h, lo, c, v, qv, 100, v * tb, qv * tb))
            price = c
        s.add(sym, "5m", five)
        for tf in ("15m", "1h", "4h", "1d"):
            k = TF_SEC[tf] // 300
            rows = []
            for a in range(0, n5 - n5 % k, k):
                g = five[a:a + k]
                rows.append((g[0][0], g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4], sum(x[5] for x in g), sum(x[6] for x in g),
                             sum(x[7] for x in g), sum(x[8] for x in g), sum(x[9] for x in g)))
            s.add(sym, tf, rows)
    return s


# ── watching the function ─────────────────────────────────────────────────────────────────────────────────────────────────────
class Watch:
    def __init__(self):
        self.plans: list = []
        self.side: list[dict] = []
        self.ctx: dict | None = None
        self.metrics: dict = {}

    def created(self, pl) -> None:
        m = self.metrics.get(pl.symbol)
        ctx = self.ctx or {}
        self.plans.append(pl)
        self.side.append({"regime": ctx.get("regime"), "sudden": ctx.get("sudden"), "high_volatility": ctx.get("high_volatility"),
                          "ctx_at_step": ctx.get("as_of") == pl.created.isoformat(),
                          "metrics_at_step": bool(m is not None and m.data_ts is not None and timedelta(0) <= pl.created - m.data_ts <= timedelta(minutes=5)),
                          "trend_4h": getattr(m, "trend_4h", None), "trend_1h": getattr(m, "trend_1h", None),
                          "structure_15m": getattr(m, "structure_15m", None), "rvol": getattr(m, "rvol", None),
                          "atr_1h": getattr(m, "atr_1h", None), "price": getattr(m, "price", None),
                          "prevday_quote_volume": getattr(m, "quote_volume_24h", None), "n": dict(getattr(m, "n", {}) or {})})


@contextmanager
def watched(rp):
    """Wrap three names of the replay module for the length of one call. Each wrapper calls the original and returns its value
    untouched; the plan class is the original with one line after its own constructor."""
    w = Watch()
    o_plan, o_cm, o_mc = rp.Plan, rp.compute_metrics, rp.market_context

    class WatchedPlan(o_plan):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            w.created(self)

    def cm(symbol, *a, **k):
        m = o_cm(symbol, *a, **k)
        w.metrics[symbol] = m
        return m

    def mc(*a, **k):
        c = o_mc(*a, **k)
        w.ctx = c
        return c

    rp.Plan, rp.compute_metrics, rp.market_context = WatchedPlan, cm, mc
    try:
        yield w
    finally:
        rp.Plan, rp.compute_metrics, rp.market_context = o_plan, o_cm, o_mc


def plan_row(pl, side: dict, piece: dict) -> dict:
    iso = lambda d: d.isoformat() if d is not None else None  # noqa: E731
    return {"piece": piece["i"], "owned": bool(piece["own_from"] <= pl.created < piece["own_to"]), "symbol": pl.symbol, "family": pl.family,
            "direction": pl.direction, "order_type": pl.order_type, "created": iso(pl.created), "entry": pl.entry, "sl": pl.sl, "tp1": pl.tp1,
            "tp2": pl.tp2, "r": pl.r, "cost_r": pl.cost_r, "session": pl.session, "state": pl.state, "status": pl.status, "exit_kind": pl.exit_kind,
            "fill": pl.fill, "triggered_at": iso(pl.triggered_at), "closed_at": iso(pl.closed_at), "result_r": pl.result_r, "mae": pl.mae,
            "mfe": pl.mfe, "tp1_reached": pl.tp1_reached, "window": (pl.extra or {}).get("window"), **side}


# ── one piece ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def new_db():
    """A fresh in-memory database holding only the three tables the replay touches."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    from cryptohunter.models import ChBacktestRun, ChCandle, ChCoverage

    eng = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ChCandle.metadata.create_all(eng, tables=[ChCandle.__table__, ChCoverage.__table__, ChBacktestRun.__table__])
    return eng


def fill_db(db, piece: dict, store: Store, now: datetime, symbols=SYMBOLS) -> tuple[dict, dict, dict]:
    """Candles of the piece through the engine's own ingest (it refuses what it would refuse live), then the engine's own
    coverage verdict per pair and timeframe. Returns (refused, coverage, {pair: every timeframe VALIDATED})."""
    from cryptohunter.candles import upsert_candles, validate_coverage

    refused, coverage, ok = {}, {}, {}
    for sym in symbols:
        for tf in TFS + ("1d",):
            lo = piece["data_from"] - timedelta(days=1) if tf != "1d" else piece["start"] - timedelta(days=4)
            rep = upsert_candles(db, store.candles(sym, tf, lo, piece["end"]), SOURCE, now)
            if rep["refused"]:
                refused[f"{sym}:{tf}"] = {"n": rep["refused"], "first": rep["problems"][:2]}
    db.commit()
    for sym in symbols:
        for tf in TFS:
            cov = validate_coverage(db, sym, tf, SOURCE, now)
            coverage[f"{sym}:{tf}"] = {"status": cov.status, "n": cov.n_candles, "gaps": cov.n_gaps}
            ok[sym] = ok.get(sym, True) and cov.status == "VALIDATED"
    db.commit()
    return refused, coverage, ok


def run_piece(piece: dict, store: Store, cfg: dict, urule: dict, now: datetime, symbols=SYMBOLS, split_calls: bool | None = None) -> dict:
    """Fill a fresh in-memory database for this piece, let the engine judge its coverage, call the engine's replay (one call for
    all pairs when every series is VALIDATED, otherwise one call for the witnesses' pairs and one per other pair, so that a gap in
    one pair's candles does not take the others with it), and return everything it produced."""
    from sqlalchemy.orm import Session

    import cryptohunter.replay as rp
    from cryptohunter import WITNESSES

    t_begin = time.time()
    eng = new_db()
    out = {"i": piece["i"], "own_from": piece["own_from"].isoformat(), "own_to": piece["own_to"].isoformat(), "start": piece["start"].isoformat(),
           "end": piece["end"].isoformat(), "data_from": piece["data_from"].isoformat(), "calls": [], "plans": [], "refused": {}, "coverage": {}}
    with Session(eng) as db:
        out["refused"], out["coverage"], ok = fill_db(db, piece, store, now, symbols)
        wit = [s for s in symbols if s in WITNESSES]
        rest = [s for s in symbols if s not in WITNESSES]
        if split_calls is None:
            split_calls = not all(ok.values())
        groups = [list(symbols)] if not split_calls else ([wit] if wit else []) + [[s] for s in rest]
        for group in groups:
            with watched(rp) as w:
                run = rp.replay(db, group, piece["start"], piece["end"], cfg, urule, now, spend_holdout=False)
            call = {"symbols": group, "run_status": run.status, "reason": run.reason, "split": run.split, "assumptions": run.assumptions,
                    "steps": (run.results or {}).get("steps"), "function_search": (run.results or {}).get("search"), "n_watched": len(w.plans)}
            if run.status == "COMPLETE":
                mine = rp._stats([p for p in w.plans if (p.extra or {}).get("window") == "search"])
                call["watch_agrees"] = mine == run.results["search"] and (run.split or {}).get("holdout_spent") is False \
                    and all((p.extra or {}).get("window") == "search" for p in w.plans)
                if not call["watch_agrees"]:
                    raise RuntimeError(f"piece {piece['i']} {group}: the watched plans do not give the function's own summary — stopped")
                out["plans"] += [plan_row(p, s, piece) for p, s in zip(w.plans, w.side)]
            out["calls"].append(call)
    eng.dispose()
    out["seconds"] = round(time.time() - t_begin, 1)
    return out


# ── the engine and its thresholds, as read ────────────────────────────────────────────────────────────────────────────────────
def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def engine_fingerprint() -> dict:
    files = {f"cryptohunter/{n}": sha256_file(os.path.join(REPO, "cryptohunter", n)) for n in ENGINE_FILES}
    files["config/crypto_hunter.yaml"] = sha256_file(os.path.join(REPO, "config", "crypto_hunter.yaml"))
    files["config/crypto_universe.yaml"] = sha256_file(os.path.join(REPO, "config", "crypto_universe.yaml"))
    return files


def load_engine_config() -> tuple[dict, dict]:
    from cryptohunter.config import load_thresholds, load_universe_rule

    return (load_thresholds(os.path.join(REPO, "config", "crypto_hunter.yaml")),
            load_universe_rule(os.path.join(REPO, "config", "crypto_universe.yaml")))


# ── the run ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
_G: dict = {}


def _work(i: int) -> int:
    piece = _G["pieces"][i]
    res = run_piece(piece, _G["store"], _G["cfg"], _G["urule"], _G["now"])
    tmp = os.path.join(_G["out"], f"piece_{i:04d}.json.tmp")
    with open(tmp, "w") as f:
        json.dump(res, f)
    os.replace(tmp, os.path.join(_G["out"], f"piece_{i:04d}.json"))
    return i


def main(argv=None) -> int:
    import argparse
    import multiprocessing as mp

    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--timing", action="store_true", help="one piece on MADE-UP candles; prints seconds only")
    ap.add_argument("--only", type=str, default="", help="comma list of piece numbers")
    a = ap.parse_args(argv)
    sys.path.insert(0, REPO)
    import cryptohunter.replay  # noqa: F401 — imported before the workers start, so every worker runs the same loaded engine

    cfg, urule = load_engine_config()
    now = datetime.now(UTC)
    if a.timing:
        piece = schedule()[0]
        t0 = time.time()
        store = synthetic_store(days=21)
        t1 = time.time()
        res = run_piece(piece, store, cfg, urule, now)
        sys.stdout.write(f"TIMING on made-up candles: store {t1 - t0:.1f} s, one piece {time.time() - t1:.1f} s, calls {[c['run_status'] for c in res['calls']]}, "
                         f"steps {[c['steps'] for c in res['calls']]}\n")
        return 0
    os.makedirs(OUT_DIR, exist_ok=True)
    pieces = schedule()
    todo = [p["i"] for p in pieces if p["i"] % SAMPLE_STEP == 0 and not os.path.exists(os.path.join(OUT_DIR, f"piece_{p['i']:04d}.json"))]
    if a.only:
        want = {int(x) for x in a.only.split(",")}
        todo = [i for i in todo if i in want]
    fp0 = engine_fingerprint()
    meta_path = os.path.join(OUT_DIR, "run.json")
    meta = {"started": now.isoformat(), "pieces": len(pieces), "engine_files_sha256": fp0, "config_version": cfg.get("version"),
            "universe_rule_version": urule.get("version"), "min_quote_volume_24h": urule.get("min_quote_volume_24h"),
            "own_days": OWN_DAYS, "lead_days": LEAD_DAYS, "runout_days": RUNOUT_DAYS, "warmup_days": WARMUP_DAYS, "symbols": list(SYMBOLS),
            "first_own": pieces[0]["own_from"].isoformat(), "last_own_to": pieces[-1]["own_to"].isoformat(), "procs": a.procs}
    t0 = time.time()
    _G.update({"pieces": pieces, "store": Store.from_csv(), "cfg": cfg, "urule": urule, "now": now, "out": OUT_DIR})
    sys.stdout.write(f"store loaded in {time.time() - t0:.0f} s; {len(todo)} of {len(pieces)} pieces to run on {a.procs} processes\n")
    sys.stdout.flush()
    done = 0
    with mp.get_context("fork").Pool(a.procs) as pool:
        for i in pool.imap_unordered(_work, todo):
            done += 1
            if done % 10 == 0 or done == len(todo):
                sys.stdout.write(f"{datetime.now(UTC):%H:%M:%S} pieces done {done}/{len(todo)} ({time.time() - t0:.0f} s)\n")
                sys.stdout.flush()
    fp1 = engine_fingerprint()
    meta.update({"finished": datetime.now(UTC).isoformat(), "seconds": round(time.time() - t0), "engine_files_unchanged_during_run": fp0 == fp1,
                 "engine_files_changed": sorted(k for k in fp0 if fp0[k] != fp1[k])})
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
