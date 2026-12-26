# Fill-engine null check (synthetic random walk — NOT market data)

Generated 2026-12-25T23:29:34Z by `p1/null_check.py` in 40.8 s. 300,000 synthetic minutes, driftless Gaussian log-returns (0.0008 per minute), built from 30 or 240 ticks per minute, seed 20261225. Each study's first declared variant, the same detect → fill → baseline code as the real runs.

A random walk has no edge. A gross mean R away from zero here is the fill model: the order is filled at exactly its trigger price although the path has already stepped past it (favourable for a STOP entry and for a stop-loss exit, unfavourable for a LIMIT entry and a target). The step shrinks as the path gets finer.

| ticks / minute | tf | study | entry | n | AMBIGUOUS | gross mean R [95 %] | random twins' gross R | real − twins GROSS [95 %] |
|---|---|---|---|---|---|---|---|---|
| 30 | M1 | zigzag 2.0 | LIMIT | 5647 | 2 | -0.021 [-0.051, +0.009] | -0.032 | +0.011 [-0.020, +0.042] |
| 30 | M1 | fib 5 | STOP | 5034 | 1 | +0.051 [+0.019, +0.085] | +0.028 | +0.023 [-0.010, +0.058] |
| 30 | M1 | swing 5 | MARKET | 15026 | 8 | +0.007 [-0.015, +0.029] | +0.014 | -0.007 [-0.031, +0.016] |
| 30 | M5 | zigzag 2.0 | LIMIT | 1077 | 0 | -0.035 [-0.102, +0.028] | -0.013 | -0.022 [-0.091, +0.044] |
| 30 | M5 | fib 5 | STOP | 1018 | 0 | +0.020 [-0.032, +0.076] | +0.025 | -0.004 [-0.057, +0.047] |
| 30 | M5 | swing 5 | MARKET | 2994 | 0 | +0.008 [-0.033, +0.053] | -0.003 | +0.011 [-0.032, +0.058] |
| 30 | M15 | zigzag 2.0 | LIMIT | 367 | 0 | +0.062 [-0.055, +0.173] | -0.017 | +0.079 [-0.028, +0.195] |
| 30 | M15 | fib 5 | STOP | 339 | 0 | +0.041 [-0.134, +0.218] | -0.012 | +0.053 [-0.117, +0.228] |
| 30 | M15 | swing 5 | MARKET | 968 | 0 | -0.068 [-0.134, +0.007] | +0.018 | -0.086 [-0.155, -0.012] |
| 240 | M1 | zigzag 2.0 | LIMIT | 5442 | 2 | -0.036 [-0.061, -0.009] | -0.016 | -0.020 [-0.048, +0.009] |
| 240 | M1 | fib 5 | STOP | 5066 | 4 | +0.004 [-0.032, +0.041] | +0.002 | +0.002 [-0.036, +0.038] |
| 240 | M1 | swing 5 | MARKET | 14884 | 2 | +0.003 [-0.017, +0.022] | +0.004 | -0.001 [-0.020, +0.017] |
| 240 | M5 | zigzag 2.0 | LIMIT | 1076 | 0 | +0.025 [-0.048, +0.101] | -0.010 | +0.035 [-0.049, +0.113] |
| 240 | M5 | fib 5 | STOP | 1025 | 0 | +0.012 [-0.062, +0.088] | +0.009 | +0.003 [-0.067, +0.073] |
| 240 | M5 | swing 5 | MARKET | 2916 | 0 | -0.003 [-0.052, +0.044] | +0.005 | -0.009 [-0.060, +0.037] |
| 240 | M15 | zigzag 2.0 | LIMIT | 365 | 0 | -0.033 [-0.114, +0.048] | -0.016 | -0.017 [-0.101, +0.067] |
| 240 | M15 | fib 5 | STOP | 337 | 0 | -0.048 [-0.162, +0.068] | +0.020 | -0.068 [-0.177, +0.045] |
| 240 | M15 | swing 5 | MARKET | 1009 | 0 | -0.090 [-0.157, -0.024] | +0.020 | -0.109 [-0.186, -0.025] |

What this run shows, and what it does not: STOP entry on M1 — gross +0.051 at 30 ticks/minute and +0.004 at 240 (twins +0.028 and +0.002). LIMIT entry on M1 — real plans -0.021 and -0.036, twins -0.032 and -0.016. One path per row: it shows the SIGN of the fill-model step for each entry type; it does not measure its size.

## Part 2 — swing setups on more paths (is a below-zero row a harness bias or chance?)

On a random walk no row may differ from zero except by chance. Eight more paths (seeds 100–107, 30 ticks/minute), swing setups:

| tf | paths | trades pooled | real gross R (pooled) | twins' gross R (pooled) | paths whose own 95 % interval excluded zero |
|---|---|---|---|---|---|
| M15 | 8 | 7813 | -0.0032 | -0.0020 | 0 |
| H1 | 8 | 1851 | -0.0457 | -0.0031 | 2 |

A path here is about 30 UTC weeks, so its cluster-bootstrap interval rests on about 30 clusters and is rough; the pooled row is the better read.

## Part 3 — H1 and H4, every study, 60 independent paths (seeds 200–259, 10 ticks/minute)

| tf | study | paths | trades pooled | gross R pooled | mean of the 60 path means | its standard error |
|---|---|---|---|---|---|---|
| H1 | fib | 60 | 4990 | +0.0259 | +0.0233 | 0.0157 |
| H1 | swing | 60 | 14282 | -0.0052 | -0.0045 | 0.0097 |
| H1 | zigzag | 60 | 5165 | +0.0148 | +0.0099 | 0.0194 |
| H4 | fib | 60 | 1173 | -0.0010 | -0.0044 | 0.0448 |
| H4 | swing | 60 | 3150 | +0.0264 | +0.0291 | 0.0209 |
| H4 | zigzag | 60 | 1121 | -0.0535 | -0.0639 | 0.0380 |

The standard error here comes from independent paths, not from a bootstrap. A mean within about two standard errors of zero is what no bias looks like.


Reading: the sign and size of the gross R of real plans and of their twins on REAL bars (reports, table 5.3b) must be read against this table. What the real market's own step past a trigger is, is NOT KNOWN from 1m bars; the cost model charges 5 bps slippage for it.
