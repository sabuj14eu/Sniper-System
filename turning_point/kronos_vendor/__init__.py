"""Kronos (github.com/shiyu-coder/Kronos), MIT, vendored at commit 67b630e (2026-11-05).

A FROZEN SENSOR: the model code changes only by a new vendored commit, recorded here
and on every stored call as part of the population key. One deliberate edit to
`kronos.py`: `auto_regressive_inference(..., return_paths=True)` returns every sampled
path instead of their mean (`np.mean(preds, axis=1)`), because a probability needs the
paths and the mean path is not a probability (spec §1 caveat).

Imported ONLY by `turning_point.sampler.KronosSampler` — torch never enters the app image.
"""
KRONOS_COMMIT = "67b630e"
