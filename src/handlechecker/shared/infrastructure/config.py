"""handlechecker konfiguratsiyasi (.env)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_api_id: int = Field(default=0, validation_alias="TELEGRAM_API_ID")
    telegram_api_hash: str = Field(default="", validation_alias="TELEGRAM_API_HASH")

    # HC_SESSION_1, HC_SESSION_2, ... — cheksiz slot (.env da HC_SESSION_N)
    hc_session_1: str = Field(default="", validation_alias="HC_SESSION_1")
    hc_session_2: str = Field(default="", validation_alias="HC_SESSION_2")
    hc_session_3: str = Field(default="", validation_alias="HC_SESSION_3")
    hc_session_4: str = Field(default="", validation_alias="HC_SESSION_4")
    hc_session_5: str = Field(default="", validation_alias="HC_SESSION_5")

    @field_validator("telegram_api_hash", mode="before")
    @classmethod
    def _strip_hash(cls, v: object) -> str:
        return str(v or "").strip()

    @property
    def telegram_configured(self) -> bool:
        return self.telegram_api_id > 0 and bool(self.telegram_api_hash)

    def session_strings(self) -> list[str]:
        from handlechecker.modules.telegram.infrastructure.session_store import (
            load_all_session_strings,
        )

        return load_all_session_strings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
