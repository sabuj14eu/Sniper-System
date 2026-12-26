"""Checks on the stored SEARCH-period grids. Skipped when the data has not been built on this machine."""
import glob
import json
import os
import re

import numpy as np
import pytest

from p1.bars import aggregate
from p1.common import HOLDOUT_START, N_MINUTES, NPY, RAW, SEARCH_START, SYMBOLS
from p1.data import load_1m

pytestmark = pytest.mark.skipif(not os.path.exists(os.path.join(NPY, "spot", "BTCUSDT", "meta.json")), reason="spot grid not built")


@pytest.mark.parametrize("sym", SYMBOLS)
def test_grid_is_the_search_period_and_holes_are_nan(sym):
    m1 = load_1m(sym)
    assert m1.t0 == SEARCH_START and m1.n == N_MINUTES and m1.t0 + 60 * m1.n == HOLDOUT_START
    meta = json.load(open(os.path.join(NPY, "spot", sym, "meta.json")))
    assert int((~m1.present).sum()) == meta["missing_between_first_and_last"] + meta["minutes_before_first_bar"] + meta["minutes_after_last_bar"]
    for start, n in meta["holes"]:
        i = (start - SEARCH_START) // 60
        assert not m1.present[i:i + n].any() and m1.present[i - 1] and m1.present[i + n]
    p = m1.present
    assert (m1.h[p] >= np.maximum(m1.o[p], m1.c[p])).all() and (m1.l[p] <= np.minimum(m1.o[p], m1.c[p])).all() and (m1.l[p] > 0).all()
    # a bar that contains a missing minute is incomplete on every timeframe
    start, n = meta["holes"][0]
    for tf, sec in (("M5", 300), ("H1", 3600), ("H4", 14400)):
        b = aggregate(m1, tf)
        k = (start - SEARCH_START) // sec
        assert not b.complete[k] and np.isnan(b.c[k])
        assert int((~b.complete).sum()) >= 1


def test_no_file_of_the_holdout_period_exists_on_disk():
    names = [os.path.basename(p) for p in glob.glob(os.path.join(RAW, "*", "*", "*.zip"))]
    assert len(names) >= 180
    for nm in names:
        # monthly files end YYYY-MM.zip; the daily aggTrades sample (volume study, 2026-12-26) ends YYYY-MM-DD.zip. The same bound holds for both.
        y, m = map(int, re.search(r"(\d{4})-(\d{2})(?:-\d{2})?\.zip$", nm).groups())
        assert (2020, 9) <= (y, m) <= (2025, 8), nm
