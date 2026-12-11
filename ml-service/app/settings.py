"""ml-service configuration (env-driven)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # openai | local(ollama) | mock
    llm_provider: str = "mock"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    llm_timeout_seconds: float = 30.0
    allow_typos: bool = True

    # ANN
    ann_enable_ocr: bool = False
    weights_dir: str = "./weights"

    # thresholds mirrored from the portal env (backend overrides win for its calls)
    similarity_threshold_percent: int = 80
    reference_similarity_threshold: float = 0.7


@lru_cache
def get_settings() -> Settings:
    return Settings()
