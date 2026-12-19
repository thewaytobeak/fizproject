"""Application configuration (env-driven, no hardcoded secrets)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    database_url: str = "sqlite:///./data/app.db"

    jwt_secret_key: str = "change-me-in-production-9f2c1a7d4e6b8f0a1c3e5d7b9f1a2c4e-dont-use-this-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14

    # thresholds (env override -> YAML configs)
    calc_deviation_threshold_percent: float = 5.0
    conclusion_similarity_threshold_percent: int = 80
    reference_similarity_threshold: float = 0.7
    lab1_outlier_limit_percent: float = 0.05

    autosave_interval_seconds: int = 60
    upload_dir: str = "./data/uploads"
    max_upload_size_mb: int = 10
    static_dir: str | None = None

    ml_service_url: str = "http://localhost:8001"
    ml_call_timeout_seconds: float = 30.0
    llm_provider: str = "mock"

    calc_check_enabled: bool = True

    labs_dir: str = "./labs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
