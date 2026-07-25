from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BB_", env_file=".env", extra="ignore")

    secret_key: str = "dev-only-secret-change-me"
    database_url: str = "sqlite:///./brotherbot.db"
    base_url: str = "http://127.0.0.1:8000"
    env: str = "development"

    sms_provider: str = "console"
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_from: str = ""

    brain_webhook_secret: str = "dev-brain-secret"

    session_ttl_hours: int = 24 * 14
    otp_ttl_minutes: int = 10
    otp_max_attempts: int = 5

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
