"""Подключение к PostgreSQL с транзакцией на блок with."""

from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.config import Settings, get_settings


def connect(
    settings: Settings | None = None, *, autocommit: bool = False
) -> psycopg.Connection[dict[str, Any]]:
    """Используйте with connect(): успех фиксирует изменения, ошибка откатывает их."""
    config = settings if settings is not None else get_settings()
    return psycopg.connect(
        host=config.postgres_host,
        port=config.postgres_port,
        dbname=config.postgres_db,
        user=config.postgres_user,
        password=config.postgres_password.get_secret_value(),
        connect_timeout=config.postgres_connect_timeout,
        application_name="workout_tracker",
        options="-c timezone=UTC -c search_path=public",
        row_factory=dict_row,
        autocommit=autocommit,
    )
