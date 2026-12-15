"""Настройки приложения из переменных окружения и локального .env."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Port = Annotated[int, Field(ge=1, le=65535)]
NonEmptyString = Annotated[str, Field(min_length=1)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: NonEmptyString = "Система учета тренировок"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    postgres_host: NonEmptyString = "localhost"
    postgres_port: Port = 5432
    postgres_connect_timeout: Annotated[int, Field(ge=1, le=60)] = 5
    postgres_db: NonEmptyString = "workout_tracker"
    postgres_user: NonEmptyString = "workout"
    postgres_password: SecretStr = SecretStr("")

    clickhouse_host: NonEmptyString = "localhost"
    clickhouse_port: Port = 8123
    clickhouse_timeout: Annotated[int, Field(ge=1, le=300)] = 30
    clickhouse_db: NonEmptyString = "workout_analytics"
    clickhouse_user: NonEmptyString = "workout"
    clickhouse_password: SecretStr = SecretStr("")


@lru_cache
def get_settings() -> Settings:
    return Settings()
