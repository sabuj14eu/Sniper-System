import numpy as np
import pytest

from p1.common import SEARCH_START
from p1.data import M1


def make_m1(o, h, l, c, t0=SEARCH_START, symbol="TEST"):
    o, h, l, c = (np.asarray(x, dtype=np.float64) for x in (o, h, l, c))
    return M1(symbol, "spot", t0, o, h, l, c, np.ones_like(c), np.ones_like(c))


def flat_m1(n, price=100.0, t0=SEARCH_START):
    """n flat minutes at `price` (o=h=l=c) — tests then edit single bars."""
    a = np.full(n, float(price))
    return make_m1(a.copy(), a.copy(), a.copy(), a.copy(), t0)


def setbar(m1, i, o, h, l, c):
    m1.o[i], m1.h[i], m1.l[i], m1.c[i] = o, h, l, c


def random_walk_m1(n, seed=7, vol=0.0006, t0=SEARCH_START, price=100.0):
    rng = np.random.default_rng(seed)
    c = price * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([price], c[:-1]))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, n)))
    return make_m1(o, h, l, c, t0)


def random_bars(seed, n=6000, vol=0.004):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1])) * (1 + rng.normal(0, vol / 10, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, n)))
    return o, h, l, c


@pytest.fixture
def cfg():
    from p1.common import load_config
    return load_config()
