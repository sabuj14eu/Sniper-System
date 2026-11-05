"""Turning-point settings — prefix BB_TURNING_POINT_*, the same .env.

The MODEL IS A FROZEN SENSOR: `model_revision` is the Hugging Face commit to load; the
sampler records the commit it actually resolved on every row, and a different commit is
a different population. "main" is allowed only until the first real run has printed a
commit to pin.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class TurningPointSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BB_TURNING_POINT_", env_file=".env", extra="ignore")

    model_repo: str = "NeoQuasar/Kronos-small"
    tokenizer_repo: str = "NeoQuasar/Kronos-Tokenizer-base"
    model_revision: str = "main"
    tokenizer_revision: str = "main"
    device: str = "cpu"
    # torch threads for the research container (the box also runs v7, the brain, the dashboard).
    threads: int = 2
    # The universe is the Trade Desk's (CORE_UNIVERSE); override only to shrink a run.
    symbols: str = ""
    timeframes: str = "15m,1h"

    def symbol_list(self) -> list[str]:
        if self.symbols.strip():
            return [s.strip().upper() for s in self.symbols.split(",") if s.strip()]
        from app.routers.scanner_page import CORE_UNIVERSE
        return list(CORE_UNIVERSE)

    def tf_list(self) -> list[str]:
        return [t.strip() for t in self.timeframes.split(",") if t.strip()]


@lru_cache
def get_tp_settings() -> TurningPointSettings:
    return TurningPointSettings()
