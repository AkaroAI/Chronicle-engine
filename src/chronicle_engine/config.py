from functools import lru_cache
from typing import Literal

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
    ollama_keep_alive: str = "10m"
    ollama_context_window: int = 32768
    ollama_think: bool = False
    ollama_max_output_tokens: int = 768
    ollama_preload_model: bool = False
    ollama_unload_on_shutdown: bool = True
    lorekeeper_repair_attempts: int = 1
    output_mode: Literal["structured", "text"] = "structured"
    director_player_name: str = ""
    director_narrative_style: Literal["cinematic", "literary", "balanced", "concise"] = (
        "cinematic"
    )
    director_dm_commentary: Literal["off", "rare", "balanced", "frequent"] = "balanced"
    director_romance_intensity: Literal[
        "off", "fade_to_black", "mature", "explicit_adults"
    ] = "mature"
    director_all_intimate_characters_are_adults: bool = False
    debug_transcript_log: bool = False
    debug_transcript_path: str = ".debug/transcripts.jsonl"
    debug_transcript_max_bytes: int = 5_000_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
