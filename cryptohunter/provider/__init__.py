from __future__ import annotations

from cryptohunter.provider.base import ProviderError


def make_provider(settings, kind: str | None = None, **kw):
    kind = kind or settings.provider
    if kind == "synthetic":
        from cryptohunter.provider.synthetic import SyntheticProvider

        return SyntheticProvider(**kw)
    if kind == "fixture":
        from cryptohunter.provider.fixture import FixtureProvider

        if not settings.fixture_dir and not kw.get("directory"):
            raise ProviderError("NOT_CONFIGURED", "BB_CRYPTOHUNTER_FIXTURE_DIR is empty")
        return FixtureProvider(kw.get("directory") or settings.fixture_dir, **{k: v for k, v in kw.items() if k != "directory"})
    if kind == "binance":
        from cryptohunter.provider.binance import BinanceProvider

        return BinanceProvider(base_url=settings.binance_base_url, fallback_url=settings.binance_fallback_url,
                               timeout_s=settings.http_timeout_s, weight_budget=settings.weight_budget_per_min, **kw)
    raise ProviderError("NOT_CONFIGURED", f"unknown provider kind {kind!r}")
