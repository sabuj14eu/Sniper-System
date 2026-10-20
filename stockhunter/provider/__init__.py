"""Provider adapters. The scanner speaks only the normalized shapes in
`base.py`; which vendor is behind them is one setting."""
from __future__ import annotations


def make_provider(settings=None, **kw):
    from stockhunter.settings import get_sh_settings

    s = settings or get_sh_settings()
    kind = (kw.pop("kind", None) or s.provider).lower()
    if kind == "synthetic":
        from stockhunter.provider.synthetic import SyntheticProvider

        return SyntheticProvider(delay_min=s.provider_delay_min, **kw)
    if kind == "fixture":
        from stockhunter.provider.fixture import FixtureProvider

        return FixtureProvider(s.fixture_dir, delay_min=s.provider_delay_min, **kw)
    if kind == "alpaca":
        from stockhunter.provider.alpaca import AlpacaProvider

        return AlpacaProvider(key=s.alpaca_key, secret=s.alpaca_secret, feed=s.alpaca_feed,
                              data_url=s.alpaca_data_url, trading_url=s.alpaca_trading_url, **kw)
    if kind == "massive":
        from stockhunter.provider.massive import MassiveProvider

        return MassiveProvider(api_key=s.massive_api_key, base_url=s.massive_base_url,
                               delay_min=s.provider_delay_min, **kw)
    raise ValueError(f"unknown provider kind {kind!r}")
