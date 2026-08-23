from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CHRONICLE_",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8765
    provider: str = "mock"
    model: str = "chronicle-demo"
    ollama_base_url: str = "http://127.0.0.1:11434"
    request_timeout_seconds: float = 180.0


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
